# -*- coding: utf-8 -*-
"""
来源 URL 可达性检查（D-57 交付前检查单配套工具，零第三方依赖，skill v2.6.1）
用法: python check_urls.py <report.json> [--timeout 12] [--insecure] [--json] [--recheck]
                          [--fact-cards fact-cards.json] [--manifest raw/manifest.json] [--strict] [--offline]
退出码:
  0  通过（OK / OK-DEGRADED / WARN）
  1  编造嫌疑（SUSPECT-*） / 底稿校验失败 / --strict 下 FAIL-LIVE-MISMATCH
  2  输入或 manifest 结构非法
  3  纯网络失败或 ENV-ZERO-ONLINE-VERIFIED
"""
import json, sys, ssl, socket, argparse, urllib.request, urllib.error, urllib.parse, os
import pathlib, re, html as _html, unicodedata, hashlib
import datetime
import concurrent.futures as cf

WARN_CODES = (403, 202, 401, 429, 412, 521)
_MAX_BODY_BYTES = 2 * 1024 * 1024  # v2.6.0 (M3): 提升至 2 MiB，避免大型新闻/电商页正文在 128 KB 之后被误判失配
_SOFT404_TITLE_RE = re.compile(
    r"404\s*(?:not\s*found|error|页面|错误)|页面不存在|文章已删除|内容已下线|抱歉[，,\s]*您访问的页面不存在",
    re.I,
)
_META_CHARSET_RE = re.compile(rb'charset\s*=\s*["\']?\s*([A-Za-z0-9_-]+)', re.I)
_TITLE_RE = re.compile(r"<title[^>]*>(.*?)</title>", re.I | re.S)
_URL_IN_TEXT_RE = re.compile(r'https?://[^\s"\'<>）)；;，,]+', re.I)
_BINARY_EXT_RE = re.compile(r"\.(?:pdf|docx?|xlsx?|pptx?|zip|rar|7z|png|jpe?g|gif|webp)(?:$|\?)", re.I)
_CAPTCHA_URL_RE = re.compile(r"(?:^|\.)(?:verify|captcha|wappass|checkpoint)\.|/(?:captcha|wappass|verify|secverify)", re.I)
_CAPTCHA_BODY_RE = re.compile(
    r"点击按钮进行验证|请完成安全验证|安全验证|人机验证|环境异常.*完成验证|Just a moment|cf-challenge|verify you are human",
    re.I,
)
_DYNAMIC_URL_RE = re.compile(r"[?&](?:sort|search|q)=|/about\.json(?:$|\?)", re.I)
_SNAPSHOT_HINT_RE = re.compile(r"快照|WebFetch|转述|search_web|检索快照", re.I)
_UNICODE_ESC_RE = re.compile(r"\\u([0-9a-fA-F]{4})")


def _configure_stdio():
    for _stream in (sys.stdout, sys.stderr):
        if hasattr(_stream, "reconfigure"):
            try:
                _stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def _decode_bytes(raw_b, header_charset=None):
    """按 BOM → 响应头/meta charset → UTF-8 → GB18030 → UTF-8 replace 顺序解码原始字节。"""
    if not raw_b:
        return ""
    if raw_b.startswith((b"\xff\xfe", b"\xfe\xff")):
        try:
            return raw_b.decode("utf-16")
        except UnicodeDecodeError:
            pass
    if raw_b.startswith(b"\xef\xbb\xbf"):
        try:
            return raw_b.decode("utf-8-sig")
        except UnicodeDecodeError:
            pass
    cands = []
    if header_charset:
        cands.append(header_charset)
    m = _META_CHARSET_RE.search(raw_b[:2048])
    if m:
        cands.append(m.group(1).decode("ascii", errors="ignore"))
    cands.extend(["utf-8", "gb18030"])
    seen = set()
    for enc in cands:
        key = enc.strip().lower()
        if not key or key in seen:
            continue
        seen.add(key)
        try:
            return raw_b.decode(key)
        except (LookupError, UnicodeDecodeError):
            continue
    return raw_b.decode("utf-8", errors="replace")


def _reason(e):
    r = getattr(e, "reason", e)
    rs = str(r)
    if "UNSUPPORTED-REDIRECT-SCHEME" in rs:
        return "UNSUPPORTED-REDIRECT-SCHEME"
    if isinstance(r, socket.timeout) or isinstance(e, socket.timeout) or "timed out" in rs:
        return "TIMEOUT"
    if isinstance(r, ssl.SSLCertVerificationError) or isinstance(e, ssl.SSLCertVerificationError):
        return "SSL-CERT"
    if isinstance(r, ssl.SSLError) or isinstance(e, ssl.SSLError) or "BAD_ECPOINT" in rs:
        return "TLS-EOF"
    if isinstance(r, socket.gaierror):
        return "DNS"
    if isinstance(r, ConnectionRefusedError):
        return "REFUSED"
    return "NET"


UA = "Mozilla/5.0"
BROWSER_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
_ORIG_URLOPEN = urllib.request.urlopen


class _HttpOnlyRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Restrict redirects strictly to http/https schemes (blocks 302 -> file:// or ftp://)."""
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if urllib.parse.urlsplit(newurl).scheme.lower() not in ("http", "https"):
            raise urllib.error.URLError("UNSUPPORTED-REDIRECT-SCHEME")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _is_binary_payload(ctype, url, raw_b):
    low = (ctype or "").lower()
    if raw_b and raw_b.startswith((b"%PDF-", b"PK\x03\x04", b"\xd0\xcf\x11\xe0")):
        return True
    if _BINARY_EXT_RE.search(urllib.parse.urlsplit(url).path):
        return True
    if low and not any(t in low for t in ("text/", "html", "json", "xml", "javascript", "markdown")):
        return True
    return False


def _fetch_raw(url, timeout, ctx=None, ua=None, read_body=True, max_bytes=_MAX_BODY_BYTES):
    """Internal fetch returning (status, final_url, reason, body_text, ctype, raw_bytes, truncated, is_binary)."""
    if not isinstance(url, str) or urllib.parse.urlsplit(url).scheme.lower() not in ("http", "https"):
        return "FAIL", str(url), "UNSUPPORTED-SCHEME", "", "", b"", False, False
    req = urllib.request.Request(url, method="GET", headers={"User-Agent": ua or UA})
    try:
        if urllib.request.urlopen is not _ORIG_URLOPEN:
            ctx_mgr = urllib.request.urlopen(req, timeout=timeout, context=ctx)
        else:
            opener = urllib.request.build_opener(
                urllib.request.HTTPHandler(),
                urllib.request.HTTPSHandler(context=ctx),
                _HttpOnlyRedirectHandler(),
            )
            ctx_mgr = opener.open(req, timeout=timeout)
        with ctx_mgr as r:
            final_url = r.geturl()
            if urllib.parse.urlsplit(final_url).scheme.lower() not in ("http", "https"):
                return "FAIL", str(final_url), "UNSUPPORTED-REDIRECT-SCHEME", "", "", b"", False, False
            body_text, ctype, raw_b, truncated, is_bin = "", "", b"", False, False
            if read_body and r.status == 200:
                try:
                    hdrs = getattr(r, "headers", None)
                    ctype = (hdrs.get("Content-Type") or "") if hdrs else ""
                    ch = hdrs.get_content_charset() if (hdrs and hasattr(hdrs, "get_content_charset")) else None
                    # 流式读入至 max_bytes + 1 字节以检测是否发生截断
                    chunks = []
                    got = 0
                    limit = max(65536, int(max_bytes))
                    while got <= limit:
                        step = min(65536, limit + 1 - got)
                        chunk = r.read(step)
                        if not chunk or not isinstance(chunk, bytes):
                            break
                        chunks.append(chunk)
                        got += len(chunk)
                        # Test stubs (like R36f FakeResp) return entire payload on first read
                        if urllib.request.urlopen is not _ORIG_URLOPEN:
                            break
                    raw_b = b"".join(chunks)
                    if len(raw_b) > limit:
                        truncated = True
                        raw_b = raw_b[:limit]
                    is_bin = _is_binary_payload(ctype, final_url, raw_b)
                    if not is_bin and raw_b:
                        body_text = _decode_bytes(raw_b, header_charset=ch)
                except Exception:
                    body_text = ""
            return r.status, final_url, "", body_text, ctype, raw_b, truncated, is_bin
    except urllib.error.HTTPError as e:
        return e.code, url, "", "", "", b"", False, False
    except Exception as e:  # noqa: BLE001 — 网络层异常全部归类，不裸崩
        return "FAIL", url, _reason(e), "", "", b"", False, False


def fetch(url, timeout, ctx=None, ua=None, read_body=True):
    """Public 5-tuple fetch API (backward-compatible with v2.5.2 callers & tests)."""
    st, final_url, why, body_text, ctype, _, _, _ = _fetch_raw(url, timeout, ctx=ctx, ua=ua, read_body=read_body)
    return st, final_url, why, body_text, ctype


def probe(eid, url, timeout, ctx, max_bytes=_MAX_BODY_BYTES):
    st, final, why, body_text, ctype, raw_b, truncated, is_bin = _fetch_raw(
        url, timeout, ctx=ctx, max_bytes=max_bytes
    )
    note = why
    if st != 200 and url.lower().startswith("http://"):
        alt = "https://" + url[7:]
        st2, final2, why2, _, _ = fetch(alt, timeout, ctx, read_body=False)
        note = (note or str(st)) + f"；https 复试={st2}{('/' + why2) if why2 else ''}"
        if st2 == 200:
            note += "（http 不可达但 https 可达：多为网络环境禁止明文 http，建议改用 https 链接）"
    redirected = st == 200 and final.rstrip("/") != url.rstrip("/")
    root_redirect = False
    if redirected:
        a, b = urllib.parse.urlsplit(url), urllib.parse.urlsplit(final)
        if a.netloc != b.netloc or (b.path in ("", "/") and a.path not in ("", "/")):
            note = f"重定向至 {final}"
        else:
            redirected = False
        root_redirect = b.path in ("", "/") and a.path not in ("", "/")
    soft_404 = False
    title_txt = ""
    if st == 200 and body_text:
        tm = _TITLE_RE.search(body_text)
        if tm:
            title_txt = _html.unescape(re.sub(r"\s+", " ", tm.group(1))).strip()
            if _SOFT404_TITLE_RE.search(title_txt):
                soft_404 = True
                note = (note + "；" if note else "") + f"软 404 死页标题：{title_txt[:40]!r}"
    return {"id": eid, "url": url, "status": st, "final_url": final, "reason": note,
            "redirect": redirected, "root_redirect": root_redirect, "soft_404": soft_404,
            "content_type": ctype, "_body": body_text, "_raw_bytes": raw_b,
            "_truncated": truncated, "_is_binary": is_bin}


def classify(r):
    if r.get("reason") in ("UNSUPPORTED-SCHEME", "UNSUPPORTED-REDIRECT-SCHEME"):
        return "SUSPECT-SCHEME"
    if r.get("soft_404"):
        return "SUSPECT-SOFT404"
    if r["status"] == 200 and not r["redirect"]:
        return "OK"
    if r.get("root_redirect"):
        return "SUSPECT-REDIRECT"
    if r["status"] in (404, 410):
        return "SUSPECT-DEAD"
    if r["status"] == 200 or r["status"] in WARN_CODES or r["reason"] in ("TIMEOUT", "TLS-EOF") or "https 复试=200" in r["reason"]:
        return "WARN"
    return "FAIL"


_RECHECK_METHODS = ("browser-ua", "mirror", "webfetch", "aggregator", "other", "page-changed")


def _real_iso_date(s):
    try:
        return isinstance(s, str) and datetime.date.fromisoformat(s).isoformat() == s
    except ValueError:
        return False


def _recheck_evidence_ok(it):
    ev = it.get("recheck_evidence") if isinstance(it, dict) else None
    if not isinstance(ev, dict):
        return False
    m, res, dt = ev.get("method"), ev.get("result"), ev.get("date")
    return (m in _RECHECK_METHODS
            and isinstance(res, str) and re.search(r"(?<![0-9])[1-5][0-9]{2}(?![0-9])|https?://", res)
            and _real_iso_date(dt))


def _page_changed_exemption_ok(it, manifest_entry, live_sha12, timeout, ctx):
    """v2.6.0 M3: validate structured `recheck_evidence.method == 'page-changed'` exemption."""
    ev = it.get("recheck_evidence") if isinstance(it, dict) else None
    if not isinstance(ev, dict) or ev.get("method") != "page-changed":
        return False, ""
    res, dt = str(ev.get("result") or ""), ev.get("date")
    if not _real_iso_date(dt):
        return False, "page-changed 日期不合法"
    fetched_at = str((manifest_entry or {}).get("fetched_at") or "")[:10]
    if _real_iso_date(fetched_at) and dt < fetched_at:
        return False, f"page-changed 日期 {dt} 早于归档时间 {fetched_at}"
    m_sha12 = str((manifest_entry or {}).get("sha256") or "")[:12].lower()
    l_sha12 = (live_sha12 or "").lower()
    if m_sha12 and l_sha12 and m_sha12 in res.lower() and l_sha12 in res.lower():
        return True, "dual-hash"
    um = _URL_IN_TEXT_RE.search(res)
    if um:
        m_url = um.group(0)
        mst, mfin, mwhy, mbody, _ = fetch(m_url, timeout, ctx, ua=BROWSER_UA)
        ma, mb = urllib.parse.urlsplit(m_url), urllib.parse.urlsplit(mfin)
        m_root = (mst == 200 and mb.path in ("", "/") and ma.path not in ("", "/"))
        m_s404 = bool(mst == 200 and mbody and _TITLE_RE.search(mbody)
                      and _SOFT404_TITLE_RE.search(_TITLE_RE.search(mbody).group(1)))
        if mst == 200 and not m_root and not m_s404:
            return True, "archive-url"
        return False, f"page-changed 存档链接不可达（{m_url} → {mst}{('/' + mwhy) if mwhy else ''}）"
    return False, "page-changed.result 缺少双 12 位哈希或可达存档链接"


_MD_LINK_RE = re.compile(r"\[([^\]]+)\]\([^)]+\)")
_MD_SYNTAX_RE = re.compile(r"(?:^|\n)\s*#{1,6}\s+|\*\*|__|~~|`|\|")


def _norm(s):
    t = unicodedata.normalize("NFKC", _html.unescape(s or ""))
    t = t.replace("。", ".").replace("“", '"').replace("”", '"').replace("‘", "'").replace("’", "'")
    return re.sub(r"\s+", "", t)


def _norm_md(s):
    t = _MD_LINK_RE.sub(r"\1", s or "")
    t = _MD_SYNTAX_RE.sub(" ", t)
    return _norm(t)


def _decode_json_unicode(s):
    if "\\u" not in s:
        return s
    try:
        return _UNICODE_ESC_RE.sub(lambda m: chr(int(m.group(1), 16)), s)
    except Exception:
        return s


def _excerpt_in_text(ex, raw_text):
    nex = _norm(str(ex))
    if not nex:
        return False
    plain = re.sub(r"<[^>]+>", "", raw_text)
    if nex in _norm(raw_text) or nex in _norm(plain) or nex in _norm_md(plain):
        return True
    # v2.6.0 M3 (防误杀 #3): HTML 内嵌 JSON 或 application/json 的 \uXXXX Unicode 转义解码复核
    if "\\u" in raw_text:
        dec = _decode_json_unicode(raw_text)
        dec_plain = re.sub(r"<[^>]+>", "", dec)
        if nex in _norm(dec) or nex in _norm(dec_plain):
            return True
    return False


def _load_manifest_strict(manifest_path):
    p = pathlib.Path(manifest_path)
    try:
        raw_b = p.read_bytes()
    except OSError as e:
        print(f"check_urls: cannot read manifest '{manifest_path}': {e}", file=sys.stderr)
        sys.exit(2)
    if raw_b.startswith(b"\xef\xbb\xbf") or b"\r" in raw_b:
        print(f"check_urls: manifest '{manifest_path}' must be pure UTF-8/LF (no BOM/CRLF)", file=sys.stderr)
        sys.exit(2)
    try:
        m = json.loads(raw_b.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as e:
        print(f"check_urls: invalid manifest JSON '{manifest_path}': {e}", file=sys.stderr)
        sys.exit(2)
    if not isinstance(m, dict) or not isinstance(m.get("entries"), list):
        print(f"check_urls: manifest '{manifest_path}' must have an 'entries' array", file=sys.stderr)
        sys.exit(2)
    return m


def _classify_live_content(r, src_it, body_txt, is_bin, truncated, manifest_entry, card_raw_paths):
    """Apply all 7 anti-false-positive filters (v2.6.0 M3) and return (content_check, reason_tag).
    Checks verbatim live MATCH first on non-binary/non-captcha pages so valid matches always earn MATCH,
    falling back to UNCHECKABLE(<class>) instead of false-blocking MISMATCH on dynamic/snapshot/truncated pages.
    """
    ex_txt = str(src_it.get("excerpt") or "").strip()
    if r["status"] != 200 or not ex_txt or len(ex_txt) < 30:
        return "UNCHECKABLE", "non-200-or-short"
    if is_bin:
        return "UNCHECKABLE", "binary"
    if manifest_entry and manifest_entry.get("method") == "pdf-text-extracted":
        return "UNCHECKABLE", "binary"
    # Filter #2: Captcha / anti-bot page
    final_u = r.get("final_url") or r.get("url") or ""
    if _CAPTCHA_URL_RE.search(final_u) or (body_txt and _CAPTCHA_BODY_RE.search(body_txt[:8192])):
        return "UNCHECKABLE", "blocked"
    if not body_txt:
        return "UNCHECKABLE", "empty-body"
    plain_live = re.sub(r"<[^>]+>", "", body_txt)
    if len(_norm(plain_live)) < 120:
        return "UNCHECKABLE", "short-shell"
    if _excerpt_in_text(ex_txt, body_txt):
        return "MATCH", ""
    # Not matched: apply non-blocking UNCHECKABLE filters (#1 truncated, #5 dynamic, #6 snapshot-derived)
    if truncated:
        return "UNCHECKABLE", "truncated"
    if manifest_entry and manifest_entry.get("method") in ("host-summary", "search-snapshot"):
        return "UNCHECKABLE", "snapshot-derived"
    sp = urllib.parse.urlsplit(r.get("url") or "")
    if _DYNAMIC_URL_RE.search(r.get("url") or "") or sp.path in ("", "/"):
        return "UNCHECKABLE", "dynamic"
    acc_cal = str(src_it.get("access_path") or "") + " " + str(src_it.get("caliber") or "")
    if _SNAPSHOT_HINT_RE.search(acc_cal):
        return "UNCHECKABLE", "snapshot-derived"
    if card_raw_paths and all(str(p).lower().endswith(".md") for p in card_raw_paths):
        return "UNCHECKABLE", "snapshot-derived"
    return "MISMATCH", ""


def fact_check(report_items, cards_path, manifest=None):
    errors = []
    card_raw_by_sid = {}
    try:
        with open(cards_path, encoding="utf-8-sig") as _cf:
            cards_raw = json.load(_cf)
    except (OSError, ValueError) as e:
        print(f"check_urls: cannot read fact-cards '{cards_path}': {e}\n"
              f"hint: pass an absolute path; cwd is {os.getcwd()}", file=sys.stderr)
        sys.exit(2)
    cards = cards_raw.get("items") if isinstance(cards_raw, dict) else cards_raw
    if not isinstance(cards, list):
        return ["fact-cards.json 须为数组或含 items 数组的对象"], card_raw_by_sid
    url_set = {c.get("url") for c in cards if isinstance(c, dict)}
    card_excerpts = {}
    for c in cards:
        if not isinstance(c, dict):
            continue
        ex = _norm(str(c.get("excerpt") or ""))
        source_ids = c.get("source_ids")
        rp_norm = str(c.get("raw_path") or "").replace("\\", "/")
        if isinstance(source_ids, list):
            for sid in source_ids:
                if ex:
                    card_excerpts.setdefault(sid, set()).add(ex)
                if rp_norm:
                    card_raw_by_sid.setdefault(sid, set()).add(rp_norm)
    m_by_eid = {}
    if manifest:
        for ent in manifest.get("entries", []):
            if isinstance(ent, dict) and isinstance(ent.get("entry_id"), str):
                m_by_eid[ent["entry_id"]] = ent
    for it in report_items:
        sid = it.get("id")
        for k in ("url", "url2"):
            u = it.get(k)
            if u and u not in url_set:
                errors.append(f"{sid} {k} 无底稿出处（fact-cards.json 中无此 URL，疑似推导）：{u}")
        expected = card_excerpts.get(sid, set())
        actual = _norm(str(it.get("excerpt") or ""))
        if not expected:
            errors.append(f"{sid} 无带 excerpt 的对应底稿卡片（卡片 source_ids 须包含该来源编号）")
        elif actual not in expected:
            errors.append(f"{sid} excerpt 与对应事实卡片不一致（须由卡片派生，禁止另行手写）")
        # v2.6.0 M3: evidence_ref cross-check against manifest + fact-cards raw_path
        eref = it.get("evidence_ref")
        if eref and manifest is not None:
            ent = m_by_eid.get(eref)
            if ent is None:
                errors.append(f"{sid} evidence_ref {eref!r} 不存在于 manifest.json")
            else:
                mrp = str(ent.get("raw_path") or "").replace("\\", "/")
                crps = card_raw_by_sid.get(sid, set())
                if crps and mrp not in crps:
                    errors.append(f"{sid} evidence_ref {eref!r} 的 raw_path ({mrp}) 与卡片 raw_path ({sorted(crps)}) 不一致")
    base = pathlib.Path(cards_path).resolve().parent
    raw_root = (base / "raw").resolve()
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from gap_lib import excerpt_length_ok
    for c in cards:
        if not isinstance(c, dict):
            errors.append("卡片项非对象")
            continue
        cid = c.get("id", "?")
        rp, ex = c.get("raw_path"), c.get("excerpt")
        if not rp:
            errors.append(f"卡片 {cid} 缺 raw_path（raw/ 归档路径）")
            continue
        try:
            p = pathlib.Path(str(rp))
            if p.is_absolute():
                raise ValueError("absolute path")
            f = (base / p).resolve()
            f.relative_to(raw_root)
        except (TypeError, ValueError, OSError):
            errors.append(f"卡片 {cid} raw_path 必须是 raw/ 内的相对路径：{rp}")
            continue
        if not f.is_file() or f.stat().st_size == 0:
            errors.append(f"卡片 {cid} raw 归档不存在或为空：{rp}")
            continue
        raw = _decode_bytes(f.read_bytes())
        if not ex or not str(ex).strip():
            errors.append(f"卡片 {cid} 缺 excerpt")
        else:
            ok_len, why_len = excerpt_length_ok(str(ex))
            if not ok_len:
                errors.append(f"卡片 {cid} excerpt 过短（{why_len}）")
            elif not _excerpt_in_text(ex, raw):
                errors.append(f"卡片 {cid} excerpt 不是 raw 归档内容的子串（{rp}）：摘录须逐字来自归档原文")
    return errors, card_raw_by_sid


def _github_api(url):
    p = urllib.parse.urlsplit(url)
    if p.netloc.lower() not in ("github.com", "www.github.com"):
        return None
    seg = [s for s in p.path.split("/") if s]
    if len(seg) >= 2:
        return f"https://api.github.com/repos/{seg[0]}/{seg[1]}"
    if len(seg) == 1:
        return f"https://api.github.com/users/{seg[0]}"
    return None


def recheck(r, timeout, ctx):
    st, why = r["status"], r["reason"]
    tried = []
    path = None
    insecure = ssl.create_default_context()
    insecure.check_hostname = False
    insecure.verify_mode = ssl.CERT_NONE
    if (isinstance(st, int) and st not in (200, 404, 410)) or "TLS-EOF" in why:
        s2, _, w2, _, _ = fetch(r["url"], timeout, ctx, ua=BROWSER_UA, read_body=False)
        tried.append(f"browser-ua={s2}{('/' + w2) if w2 else ''}")
        if s2 == 200:
            path = "browser-ua"
        else:
            why = w2 or why
    if path is None and ("SSL-CERT" in why or "TLS-EOF" in why
                         or any("SSL-CERT" in t or "TLS-EOF" in t for t in tried)):
        s3, _, w3, _, _ = fetch(r["url"], timeout, insecure, ua=BROWSER_UA, read_body=False)
        tried.append(f"insecure-ua={s3}{('/' + w3) if w3 else ''}")
        if s3 == 200:
            path = "insecure-ua"
    api = _github_api(r["url"])
    if path is None and api:
        s4, _, w4, _, _ = fetch(api, timeout, ctx, read_body=False)
        tried.append(f"github-api={s4}{('/' + w4) if w4 else ''}")
        if s4 == 200:
            path = "github-api"
    return path, "；".join(tried)


def main():
    _configure_stdio()
    ap = argparse.ArgumentParser()
    ap.add_argument("report_json")
    ap.add_argument("--timeout", type=int, default=12)
    ap.add_argument("--insecure", action="store_true", help="关闭 TLS 证书校验（仅作对照）")
    ap.add_argument("--json", action="store_true", help="以 JSON 输出结果")
    ap.add_argument("--user-agent", default=None,
                    help="自定义 User-Agent（如 SEC EDGAR 要求 \"Name email@example.com\"，默认 UA 返回 403）")
    ap.add_argument("--recheck", action="store_true",
                    help="对非 200 条目启用显式降级链复核（浏览器 UA→忽略证书→github API）")
    ap.add_argument("--fact-cards", metavar="PATH", default=None,
                    help="研究底稿 fact-cards.json：URL 出处＋raw/ 路径边界与非空归档＋excerpt 子串＋报告/卡片摘录一致")
    ap.add_argument("--manifest", metavar="PATH", default=None,
                    help="v2.6.0 raw/manifest.json：启用 evidence_ref 校验、live sha256 比对与 --strict 可核回源失配阻断")
    ap.add_argument("--strict", action="store_true",
                    help="v2.6.0 严格模式：对 manifest 标明 method=direct ∧ tls_verified=true ∧ 在线 200 可核的 LIVE-MISMATCH 升级为阻断（唯一豁免：page-changed）")
    ap.add_argument("--max-live-hash-bytes", type=int, default=10485760,
                    help="单文件在线重算 sha256 字节上限（默认 10 MiB）")
    ap.add_argument("--max-live-hash-count", type=int, default=5,
                    help="单次运行在线重算 sha256 条目上限（默认 5）")
    ap.add_argument("--offline", action="store_true",
                    help="离线模式：仅运行 --fact-cards（及 --manifest）底稿校验，跳过在线网络探测")
    args = ap.parse_args()
    if args.offline and not args.fact_cards:
        print("check_urls: --offline requires --fact-cards <PATH>", file=sys.stderr)
        sys.exit(2)
    global UA
    if args.user_agent:
        UA = args.user_agent
    try:
        with open(args.report_json, encoding="utf-8-sig") as _rf:
            d = json.load(_rf)
    except (OSError, ValueError) as e:
        print(f"check_urls: cannot read report '{args.report_json}': {e}\n"
              f"hint: pass an absolute path; cwd is {os.getcwd()}", file=sys.stderr)
        sys.exit(2)
    if not isinstance(d, dict) or not isinstance(d.get("sources"), dict) or not isinstance(d["sources"].get("items"), list):
        print(f"check_urls: '{args.report_json}' has no sources.items array (is this a report.json?)", file=sys.stderr)
        sys.exit(2)
    items = d["sources"]["items"]
    for idx, it in enumerate(items):
        if (not isinstance(it, dict)
                or not isinstance(it.get("id"), str) or not it["id"]
                or not isinstance(it.get("url"), str)
                or (it.get("url2") is not None and not isinstance(it.get("url2"), str))):
            print(f"check_urls: sources.items[{idx}] must be an object with a non-empty string 'id', "
                  f"a string 'url' and (optional) string 'url2'", file=sys.stderr)
            sys.exit(2)

    manifest = _load_manifest_strict(args.manifest) if args.manifest else None
    m_by_eid, m_by_url = {}, {}
    if manifest:
        for ent in manifest.get("entries", []):
            if isinstance(ent, dict):
                if isinstance(ent.get("entry_id"), str):
                    m_by_eid[ent["entry_id"]] = ent
                if isinstance(ent.get("url"), str):
                    m_by_url[ent["url"]] = ent  # latest entry wins

    refs = [(it["id"], it[k]) for it in items for k in ("url", "url2") if it.get(k)]
    src_map = {(it["id"], it[k]): it for it in items for k in ("url", "url2") if it.get(k)}
    fact_errors, card_raw_by_sid = fact_check(items, args.fact_cards, manifest=manifest) if args.fact_cards else ([], {})
    # Also check evidence_ref when --manifest passed without --fact-cards
    if manifest and not args.fact_cards:
        for it in items:
            eref = it.get("evidence_ref")
            if eref and eref not in m_by_eid:
                fact_errors.append(f"{it.get('id')} evidence_ref {eref!r} 不存在于 manifest.json")

    # P1-1: compare meta.online_verification against manifest.network_mode (both offline & online)
    _ov = (d.get("meta") or {}).get("online_verification") if isinstance(d.get("meta"), dict) else None
    if (manifest and manifest.get("network_mode") in ("offline", "search-only")
            and isinstance(_ov, dict) and _ov.get("zero_online") is False):
        fact_errors.append(
            f"meta.online_verification.zero_online=false 与 manifest.network_mode={manifest.get('network_mode')!r} 冲突（声明不实）"
        )

    if args.offline:
        if args.json:
            print(json.dumps({"offline": True, "fact_check": {"cards_file": args.fact_cards, "errors": fact_errors}},
                             ensure_ascii=False, indent=1))
        else:
            for fe in fact_errors:
                print(f"  FAIL        底稿  {fe}")
            print(f"\n结论（离线底稿模式）：底稿校验错误 {len(fact_errors)}")
        sys.exit(1 if fact_errors else 0)

    ctx = ssl.create_default_context()
    if args.insecure:
        ctx.check_hostname = False; ctx.verify_mode = ssl.CERT_NONE
    read_cap = max(_MAX_BODY_BYTES, min(args.max_live_hash_bytes, _MAX_BODY_BYTES))
    with cf.ThreadPoolExecutor(8) as ex:
        results = list(ex.map(lambda t: probe(*t, args.timeout, ctx, max_bytes=read_cap), refs))

    cnt = {"OK": 0, "OK-DEGRADED": 0, "WARN": 0, "FAIL": 0, "FAIL-LIVE-MISMATCH": 0,
           "SUSPECT-DEAD": 0, "SUSPECT-REDIRECT": 0, "SUSPECT-SOFT404": 0, "SUSPECT-SCHEME": 0}
    cc_cnt = {"MATCH": 0, "MISMATCH": 0, "UNCHECKABLE": 0}
    reviews = []
    if args.strict and not args.manifest:
        reviews.append("check_urls --strict 未传 --manifest，严格回源失配阻断未启用，请补传 --manifest <WORK_DIR>/raw/manifest.json")
    live_hash_used = 0
    _all_hosts = {urllib.parse.urlsplit(r["url"]).netloc for r in results}
    _env_cut = (len(results) >= 5 and len(_all_hosts) >= 3
                and sum(1 for r in results if r["reason"] in ("DNS", "REFUSED", "TIMEOUT", "TLS-EOF")) >= 0.8 * len(results))

    for r in results:
        r["verdict"] = classify(r)
        src_it = src_map.get((r["id"], r["url"])) or {}
        m_entry = None
        if manifest:
            eref = src_it.get("evidence_ref")
            m_entry = m_by_eid.get(eref) if eref else m_by_url.get(r["url"])

        if r["verdict"] in ("SUSPECT-DEAD", "SUSPECT-SOFT404") and _recheck_evidence_ok(src_it):
            ev_res = str((src_it.get("recheck_evidence") or {}).get("result") or "")
            mirror_m = _URL_IN_TEXT_RE.search(ev_res)
            mirror_ok = True
            if mirror_m:
                m_url = mirror_m.group(0)
                mst, mfin, mwhy, mbody, _ = fetch(m_url, args.timeout, ctx, ua=BROWSER_UA)
                ma, mb = urllib.parse.urlsplit(m_url), urllib.parse.urlsplit(mfin)
                m_root = (mst == 200 and mb.path in ("", "/") and ma.path not in ("", "/"))
                m_s404 = bool(mst == 200 and mbody and _TITLE_RE.search(mbody)
                              and _SOFT404_TITLE_RE.search(_TITLE_RE.search(mbody).group(1)))
                if mst != 200 or m_root or m_s404:
                    mirror_ok = False
                    r["reason"] = (r["reason"] + "；" if r["reason"] else "") + \
                        f"recheck_evidence 所附替代链接不可达（{m_url} → {mst}{('/' + mwhy) if mwhy else ''}），拒绝降级"
            if mirror_ok:
                r["verdict"] = "WARN"
                r["reason"] = (r["reason"] + "；" if r["reason"] else "") + \
                    "404/410 但已附结构化复核证据（recheck_evidence 三要素齐全），保留原链接，需人工确认"
        elif (args.recheck and not _env_cut and r["status"] != 200
              and r["verdict"] not in ("SUSPECT-DEAD", "SUSPECT-REDIRECT", "SUSPECT-SOFT404", "SUSPECT-SCHEME")):
            path, detail = recheck(r, args.timeout, ctx)
            r["recheck"] = {"path": path, "detail": detail}
            if path:
                r["verdict"] = "OK-DEGRADED"
                r["access_path"] = path

        body_txt = r.pop("_body", "")
        raw_b = r.pop("_raw_bytes", b"")
        truncated = r.pop("_truncated", False)
        is_bin = r.pop("_is_binary", False)

        # Live SHA-256 comparison (v2.6.0 M3)
        live_sha12 = hashlib.sha256(raw_b).hexdigest()[:12] if (raw_b and not truncated) else None
        m_sha12 = str(m_entry.get("sha256") or "")[:12] if m_entry else None
        live_hash_status = None
        if m_entry and r["status"] == 200 and m_entry.get("method") == "direct":
            sz = int(m_entry.get("size_bytes") or 0)
            if sz > args.max_live_hash_bytes or truncated:
                live_hash_status = "SKIPPED(size)"
            elif live_hash_used >= args.max_live_hash_count:
                live_hash_status = "SKIPPED(count)"
            elif live_sha12 and m_sha12:
                live_hash_used += 1
                live_hash_status = "MATCH" if live_sha12 == m_sha12 else "DIFF"
        r["live_sha12"] = live_sha12
        r["manifest_sha12"] = m_sha12
        r["live_hash"] = live_hash_status
        r["exemption"] = None

        cc, cc_reason = _classify_live_content(
            r, src_it, body_txt, is_bin, truncated, m_entry, card_raw_by_sid.get(r["id"])
        )
        r["content_check"] = cc
        if cc_reason:
            r["content_check_reason"] = cc_reason
        cc_cnt[cc] += 1

        # v2.6.0 M3: upgrade LIVE-MISMATCH to --strict block ONLY for direct + tls_verified + live 200 + checkable
        if args.strict and cc == "MISMATCH" and m_entry and m_entry.get("method") == "direct" and r["status"] == 200:
            if m_entry.get("tls_verified") is True:
                ex_ok, ex_why = _page_changed_exemption_ok(src_it, m_entry, live_sha12, args.timeout, ctx)
                if ex_ok:
                    r["exemption"] = "page-changed"
                    r["reason"] = (r["reason"] + "；" if r["reason"] else "") + f"已豁免 page-changed（{ex_why}）"
                else:
                    r["verdict"] = "FAIL-LIVE-MISMATCH"
                    extra_w = f"（{ex_why}）" if ex_why else ""
                    r["reason"] = (r["reason"] + "；" if r["reason"] else "") + f"direct+tls+200 可核实页未找到 excerpt{extra_w}"
            else:
                reviews.append(f"{r['id']} tls_verified=false 且回源失配，不阻断但须人工核对 access_path")

        cnt[r["verdict"]] += 1

    zero_online = (bool(results) and (cnt["OK"] + cnt["OK-DEGRADED"] == 0)
                   and not any("recheck_evidence 三要素齐全" in (r.get("reason") or "") for r in results))
    # P1-1: 比对报告声明的 meta.online_verification.zero_online 与本次实测 zero_online_verified
    _decl_mismatch = None
    if isinstance(_ov, dict) and isinstance(_ov.get("zero_online"), bool):
        if _ov["zero_online"] is False and zero_online:
            _decl_mismatch = (
                f"meta.online_verification.zero_online=false 声明不实：本次实测 0/{len(results)} 条链接在线核验通过"
                "（zero_online_verified=true），须改为 zero_online=true 并降级快照来源与 s1"
            )
            fact_errors.append(_decl_mismatch)
        elif _ov["zero_online"] is True and not zero_online:
            reviews.append(
                f"meta.online_verification.zero_online=true 但本次在线探测有 {cnt['OK'] + cnt['OK-DEGRADED']} 条可达（属保守封顶，可保持或重跑更新）"
            )
    if args.json:
        out = {"results": results, "summary": cnt, "content_check_summary": cc_cnt,
               "zero_online_verified": zero_online, "reviews": reviews}
        if _decl_mismatch:
            out["declaration_mismatch"] = _decl_mismatch
        if args.fact_cards or manifest or fact_errors:
            out["fact_check"] = {"cards_file": args.fact_cards, "errors": fact_errors}
        print(json.dumps(out, ensure_ascii=False, indent=1))
    else:
        if zero_online and cnt["SUSPECT-DEAD"] + cnt["SUSPECT-REDIRECT"] + cnt["SUSPECT-SOFT404"] + cnt["SUSPECT-SCHEME"] == 0:
            print(f"ENV-ZERO-ONLINE-VERIFIED (exit 3): 0/{len(results)} URLs verified online. "
                  "If running in a restricted/offline sandbox, do NOT retry or swap URLs; "
                  "disclose this on line 1 of handoff and set meta.online_verification.zero_online=true.")
        for r in results:
            extra = f"  -- {r['reason']}" if r["reason"] else ""
            if r.get("recheck"):
                rc = r["recheck"]
                extra += f"；recheck={rc['path'] or 'manual'}（{rc['detail']}）"
            if r.get("live_hash") == "MATCH":
                extra += " [LIVE-HASH-MATCH]"
            if r.get("exemption") == "page-changed":
                extra += " [EXEMPT: page-changed]"
            elif r.get("verdict") == "FAIL-LIVE-MISMATCH":
                extra += " [LIVE-MISMATCH→FAIL(strict)]"
            elif r.get("content_check") == "MISMATCH":
                extra += "；[LIVE-MISMATCH: 在线实页未找到该 excerpt，请核对]"
            print(f"  {r['verdict']:<18} {r['id']}  [{r['status']}]  {r['url']}{extra}")
        for rv in reviews:
            print(f"REVIEW: {rv}", file=sys.stderr)
        for fe in fact_errors:
            print(f"  FAIL               底稿  {fe}")
        line = f"\n结论：{cnt['OK']} 直通"
        if args.recheck:
            line += f" / {cnt['OK-DEGRADED']} 降级复核可达（路径已记录，需回写来源列）"
        line += f" / {cnt['WARN']} 需人工复核（反爬、JS 页、重定向或网络环境限制）/ {cnt['FAIL']} 失败"
        sus_total = cnt["SUSPECT-DEAD"] + cnt["SUSPECT-REDIRECT"] + cnt["SUSPECT-SOFT404"] + cnt["SUSPECT-SCHEME"]
        if sus_total:
            line += (f" / 编造或安全嫌疑 {sus_total}（404/410 死链 {cnt['SUSPECT-DEAD']}＋"
                     f"跳首页 {cnt['SUSPECT-REDIRECT']}＋软 404 {cnt['SUSPECT-SOFT404']}＋"
                     f"非法协议 {cnt['SUSPECT-SCHEME']}）")
        if cnt["FAIL-LIVE-MISMATCH"]:
            line += f" / 严格回源失配阻断 {cnt['FAIL-LIVE-MISMATCH']}"
        if cc_cnt["MATCH"] or cc_cnt["MISMATCH"]:
            line += f" / 回源实页比对：匹配 {cc_cnt['MATCH']}、失配 {cc_cnt['MISMATCH']}、不可核验 {cc_cnt['UNCHECKABLE']}"
        if args.fact_cards or manifest or fact_errors:
            line += f" / 底稿与声明校验错误 {len(fact_errors)}"
        print(line)
    if (cnt["SUSPECT-DEAD"] > 0 or cnt["SUSPECT-REDIRECT"] > 0 or cnt["SUSPECT-SOFT404"] > 0
            or cnt["SUSPECT-SCHEME"] > 0 or cnt["FAIL-LIVE-MISMATCH"] > 0 or fact_errors):
        sys.exit(1)
    if cnt["FAIL"] > 0 or zero_online:
        sys.exit(3)
    sys.exit(0)


if __name__ == "__main__":
    main()
