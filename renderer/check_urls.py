# -*- coding: utf-8 -*-
"""
来源 URL 可达性检查（D-57 交付前检查单配套工具，零第三方依赖）
用法: python check_urls.py <report.json> [--timeout 12] [--insecure] [--json] [--recheck] [--fact-cards fact-cards.json]
说明:
 - GET 探测 sources.items[].url/url2，输出 编号/状态/URL/原因 清单；
 - 默认校验 TLS 证书；证书异常单列为 SSL（--insecure 关闭校验，仅作对照）；
 - 跟随重定向，但最终地址与原 URL 不同（跨域或落到首页）时标 ⚠ REDIRECT 供人工复核；
   落到站点根路径（跳首页）直接判 SUSPECT-REDIRECT 计失败——真实文章页不会跳首页（编造 URL 强特征）；
 - 404/410 判 SUSPECT-DEAD 计失败（死链＝编造嫌疑），不进降级链；
   唯一降级通道为来源的结构化 recheck_evidence 三要素（method/result/date），齐全则降 WARN 并保留原链接；
 - 失败细分：DNS／TIMEOUT／REFUSED／SSL-CERT（证书问题）／TLS-EOF（握手被中断，多为代理或出口网络）／NET；http:// 失败时自动用
   https:// 复试一次，以区分"链接失效"与"所在网络禁止明文 http"等环境限制；
 - 403/202/超时/重定向 不必然等于死链（反爬/JS 渲染页浏览器可开），需人工复核；
 - --recheck（默认关闭，关闭时输出与旧版一致）：对非 200 条目按显式降级链自动复核——
   L2 严格 TLS＋浏览器 UA（反爬/412/429/TLS-EOF）→ L3 忽略证书＋浏览器 UA（SSL-CERT/TLS-EOF）
   → L4 github.com 主站失败时改试 api.github.com 对应接口。
   某级通过后判定为 OK-DEGRADED（不计 FAIL、不影响退出码），输出记录实际通过方式（access_path），
   供写作段回写来源列；工具不回写 report.json。全部失败则维持 FAIL（需人工/WebFetch 复核）。
   每一级降级均显式记录，绝不静默降级。
 - 状态标记为 ASCII（OK/OK-DEGRADED/WARN/FAIL/SUSPECT-DEAD/SUSPECT-REDIRECT），GBK 控制台与重定向输出均可运行。
 - --fact-cards（交付前必带）：底稿校验——来源 URL 须在 fact-cards.json 有出处、raw_path 必须位于 raw/ 内且归档非空、
   excerpt 为 raw 内容子串，且报告 excerpt 与 source_ids 对应卡片归一后一致；任一不过计失败并影响退出码。
"""
import json, sys, ssl, socket, argparse, urllib.request, urllib.error, urllib.parse, os
import pathlib, re, html as _html, unicodedata
import datetime
import concurrent.futures as cf

WARN_CODES = (403, 202, 401, 429)
_MAX_BODY_BYTES = 131072  # v2.5.0-P0: 顺路读前 128 KB 响应体用于软 404 识别与回源内容核验
_SOFT404_TITLE_RE = re.compile(
    r"404\s*(?:not\s*found|error|页面|错误)|页面不存在|文章已删除|内容已下线|抱歉[，,\s]*您访问的页面不存在",
    re.I,
)
_META_CHARSET_RE = re.compile(rb'charset\s*=\s*["\']?\s*([A-Za-z0-9_-]+)', re.I)
_TITLE_RE = re.compile(r"<title[^>]*>(.*?)</title>", re.I | re.S)
_URL_IN_TEXT_RE = re.compile(r'https?://[^\s"\'<>）)；;，,]+', re.I)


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
    if "UNSUPPORTED-REDIRECT-SCHEME" in str(r):
        return "UNSUPPORTED-REDIRECT-SCHEME"
    if isinstance(r, socket.timeout) or isinstance(e, socket.timeout) or "timed out" in str(r):
        return "TIMEOUT"
    if isinstance(r, ssl.SSLCertVerificationError) or isinstance(e, ssl.SSLCertVerificationError):
        return "SSL-CERT"          # 证书无效/过期/域名不符：链接本身的问题
    if isinstance(r, ssl.SSLError) or isinstance(e, ssl.SSLError):
        return "TLS-EOF"           # 握手被中断：常见于代理/防火墙/出口网络，不必然是死链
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


def fetch(url, timeout, ctx=None, ua=None, read_body=True):
    if not isinstance(url, str) or urllib.parse.urlsplit(url).scheme.lower() not in ("http", "https"):
        return "FAIL", str(url), "UNSUPPORTED-SCHEME", "", ""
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
                return "FAIL", str(final_url), "UNSUPPORTED-REDIRECT-SCHEME", "", ""
            body_text, ctype = "", ""
            if read_body and r.status == 200:
                try:
                    hdrs = getattr(r, "headers", None)
                    ctype = (hdrs.get("Content-Type") or "") if hdrs else ""
                    low = ctype.lower()
                    is_text = (not low) or any(t in low for t in ("text/", "html", "json", "xml", "javascript", "markdown"))
                    if is_text:
                        ch = None
                        if hdrs and hasattr(hdrs, "get_content_charset"):
                            ch = hdrs.get_content_charset()
                        raw_b = r.read(_MAX_BODY_BYTES)
                        if isinstance(raw_b, bytes):
                            body_text = _decode_bytes(raw_b, header_charset=ch)
                except Exception:
                    body_text = ""
            return r.status, final_url, "", body_text, ctype
    except urllib.error.HTTPError as e:
        return e.code, url, "", "", ""
    except Exception as e:  # noqa: BLE001 — 网络层异常全部归类，不裸崩
        return "FAIL", url, _reason(e), "", ""

def probe(eid, url, timeout, ctx):
    st, final, why, body_text, ctype = fetch(url, timeout, ctx)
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
        # v2.3.11：真实文章页不会跳站点首页——302→根路径是编造 URL 的强特征（2026-12-20 实测：
        # thepaper 编造 ID 即 302→首页 200；83 条真实来源回归 0 误报，跨子域/补 www/m→www 均不命中）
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
            "content_type": ctype, "_body": body_text}

def classify(r):
    if r.get("soft_404"):
        return "SUSPECT-SOFT404"    # 200 软 404 死页标题：编造/失效 URL 强特征，默认计失败（v2.5.0-P0）
    if r["status"] == 200 and not r["redirect"]:
        return "OK"
    if r.get("root_redirect"):
        return "SUSPECT-REDIRECT"   # 302→站点首页：编造 URL 强特征，一律计失败（v2.3.11）
    if r["status"] in (404, 410):
        return "SUSPECT-DEAD"       # 死链＝编造嫌疑：默认计失败；唯一降级通道为结构化 recheck_evidence（v2.3.11）
    if r["status"] == 200 or r["status"] in WARN_CODES or r["reason"] in ("TIMEOUT", "TLS-EOF") or "https 复试=200" in r["reason"]:
        return "WARN"
    return "FAIL"

_RECHECK_METHODS = ("browser-ua", "mirror", "webfetch", "aggregator", "other")

def _real_iso_date(s):
    try:
        return isinstance(s, str) and datetime.date.fromisoformat(s).isoformat() == s
    except ValueError:
        return False


def _recheck_evidence_ok(it):
    """SUSPECT-DEAD 的唯一降级通道：结构化复核证据三要素（方式/具体结果/日期）。
    与 gap 清单 zero_result_evidence 同构；自由文本一句「可打开」不算数。"""
    ev = it.get("recheck_evidence") if isinstance(it, dict) else None
    if not isinstance(ev, dict):
        return False
    m, res, dt = ev.get("method"), ev.get("result"), ev.get("date")
    return (m in _RECHECK_METHODS
            and isinstance(res, str) and re.search(r"(?<![0-9])[1-5][0-9]{2}(?![0-9])|https?://", res)
            and _real_iso_date(dt))

_MD_LINK_RE = re.compile(r"\[([^\]]+)\]\([^)]+\)")
_MD_SYNTAX_RE = re.compile(r"(?:^|\n)\s*#{1,6}\s+|\*\*|__|~~|`|\|")


def _norm(s):
    t = unicodedata.normalize("NFKC", _html.unescape(s or ""))
    t = t.replace("。", ".").replace("“", '"').replace("”", '"').replace("‘", "'").replace("’", "'")
    return re.sub(r"\s+", "", t)


def _norm_md(s):
    """剥离常见 Markdown 行内标记后再归一（兼容 WebFetch / Reader 转存的 Markdown 归档）。"""
    t = _MD_LINK_RE.sub(r"\1", s or "")
    t = _MD_SYNTAX_RE.sub(" ", t)
    return _norm(t)


def _excerpt_in_text(ex, raw_text):
    nex = _norm(str(ex))
    if not nex:
        return False
    plain = re.sub(r"<[^>]+>", "", raw_text)
    return nex in _norm(raw_text) or nex in _norm(plain) or nex in _norm_md(plain)

def fact_check(report_items, cards_path):
    """--fact-cards 底稿校验（v2.3.12）：
    ① report.json 每个来源 url/url2 必须在底稿卡片 url 集中（防凭记忆重建/推导占位）；
    ② 每张卡片 raw_path 必须解析到底稿目录 raw/ 内，归档存在且非空（§1.8.5）；
    ③ 每张卡片 excerpt 须为 raw 归档内容子串（去标签＋HTML 实体解码＋去空白后逐字匹配，
       JS/反爬页的 raw 可为研究段保存的搜索快照/API 响应）；
    ④ report.json 的来源 excerpt 经同一归一后，须等于 source_ids 对应卡片的 excerpt 之一。
    返回错误字符串列表（空=通过）。边界：raw 本身仍可伪造，本校验保证"凭记忆重建不可能"，
    系统性伪造由交付纪律的抽样联网复核覆盖。"""
    errors = []
    try:
        with open(cards_path, encoding="utf-8-sig") as _cf:
            cards_raw = json.load(_cf)
    except (OSError, ValueError) as e:
        print(f"check_urls: cannot read fact-cards '{cards_path}': {e}\n"
              f"hint: pass an absolute path; cwd is {os.getcwd()}", file=sys.stderr)
        sys.exit(2)
    cards = cards_raw.get("items") if isinstance(cards_raw, dict) else cards_raw
    if not isinstance(cards, list):
        return ["fact-cards.json 须为数组或含 items 数组的对象"]
    url_set = {c.get("url") for c in cards if isinstance(c, dict)}
    card_excerpts = {}
    for c in cards:
        if not isinstance(c, dict):
            continue
        ex = _norm(str(c.get("excerpt") or ""))
        source_ids = c.get("source_ids")
        if ex and isinstance(source_ids, list):
            for sid in source_ids:
                card_excerpts.setdefault(sid, set()).add(ex)
    for it in report_items:
        for k in ("url", "url2"):
            u = it.get(k)
            if u and u not in url_set:
                errors.append(f"{it.get('id')} {k} 无底稿出处（fact-cards.json 中无此 URL，疑似推导）：{u}")
        sid = it.get("id")
        expected = card_excerpts.get(sid, set())
        actual = _norm(str(it.get("excerpt") or ""))
        if not expected:
            errors.append(f"{sid} 无带 excerpt 的对应底稿卡片（卡片 source_ids 须包含该来源编号）")
        elif actual not in expected:
            errors.append(f"{sid} excerpt 与对应事实卡片不一致（须由卡片派生，禁止另行手写）")
    base = pathlib.Path(cards_path).resolve().parent
    raw_root = (base / "raw").resolve()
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
            f.relative_to(raw_root)  # Python 3.8 兼容；同时阻止 .. 与符号链接逃逸。
        except (TypeError, ValueError, OSError):
            errors.append(f"卡片 {cid} raw_path 必须是 raw/ 内的相对路径：{rp}")
            continue
        if not f.is_file() or f.stat().st_size == 0:
            errors.append(f"卡片 {cid} raw 归档不存在或为空：{rp}")
            continue
        raw = _decode_bytes(f.read_bytes())
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        from gap_lib import excerpt_length_ok
        if not ex or not str(ex).strip():
            errors.append(f"卡片 {cid} 缺 excerpt")
        else:
            ok_len, why_len = excerpt_length_ok(str(ex))
            if not ok_len:
                errors.append(f"卡片 {cid} excerpt 过短（{why_len}）")
            elif not _excerpt_in_text(ex, raw):
                errors.append(f"卡片 {cid} excerpt 不是 raw 归档内容的子串（{rp}）：摘录须逐字来自归档原文")
    return errors

def _github_api(url):
    """github.com/{owner}/{repo}[/...] → api.github.com/repos/{owner}/{repo}；
    github.com/{owner} → api.github.com/users/{owner}。其余路径返回 None。"""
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
    """显式降级链。返回 (path, detail)；path=None 表示全部失败需人工。
    每级尝试都记入 detail，通过级标注实际方式，绝不静默。"""
    st, why = r["status"], r["reason"]
    tried = []
    path = None
    insecure = ssl.create_default_context()
    insecure.check_hostname = False
    insecure.verify_mode = ssl.CERT_NONE
    # L2：严格 TLS＋浏览器 UA（反爬/限流/自定义拦截码/TLS 中断；404/410 为明确死链不试）
    if (isinstance(st, int) and st not in (200, 404, 410)) or "TLS-EOF" in why:
        s2, _, w2, _, _ = fetch(r["url"], timeout, ctx, ua=BROWSER_UA, read_body=False)
        tried.append(f"browser-ua={s2}{('/' + w2) if w2 else ''}")
        if s2 == 200:
            path = "browser-ua"
        else:
            why = w2 or why
    # L3：忽略证书＋浏览器 UA（仅证书链/握手问题）
    if path is None and ("SSL-CERT" in why or "TLS-EOF" in why
                         or any("SSL-CERT" in t or "TLS-EOF" in t for t in tried)):
        s3, _, w3, _, _ = fetch(r["url"], timeout, insecure, ua=BROWSER_UA, read_body=False)
        tried.append(f"insecure-ua={s3}{('/' + w3) if w3 else ''}")
        if s3 == 200:
            path = "insecure-ua"
    # L4：github.com 主站失败 → api.github.com 存在性确认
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
                    help="对非 200 条目启用显式降级链复核（浏览器 UA→忽略证书→github API）；"
                         "通过者判 OK-DEGRADED 并记录 access_path，不回写 report.json")
    ap.add_argument("--fact-cards", metavar="PATH", default=None,
                    help="研究底稿 fact-cards.json：URL 出处＋raw/ 路径边界与非空归档＋excerpt 子串＋报告/卡片摘录一致；"
                         "任一不过即 FAIL（交付前必带此旗标，SKILL.md 交付纪律）")
    ap.add_argument("--offline", action="store_true",
                    help="离线模式：仅运行 --fact-cards 底稿校验，跳过在线网络探测（供写作期或禁网环境秒检底稿）")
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
    refs = [(it["id"], it[k]) for it in items for k in ("url", "url2") if it.get(k)]
    src_map = {(it["id"], it[k]): it for it in items for k in ("url", "url2") if it.get(k)}
    fact_errors = fact_check(items, args.fact_cards) if args.fact_cards else []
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
    with cf.ThreadPoolExecutor(8) as ex:
        results = list(ex.map(lambda t: probe(*t, args.timeout, ctx), refs))
    cnt = {"OK": 0, "OK-DEGRADED": 0, "WARN": 0, "FAIL": 0,
           "SUSPECT-DEAD": 0, "SUSPECT-REDIRECT": 0, "SUSPECT-SOFT404": 0}
    cc_cnt = {"MATCH": 0, "MISMATCH": 0, "UNCHECKABLE": 0}
    # 环境断网快速熔断：若 ≥5 条跨 ≥3 个不同域名全部因网络层失败（DNS/REFUSED/TIMEOUT/TLS-EOF），跳过 --recheck 慢重试
    _net_hosts = {urllib.parse.urlsplit(r["url"]).netloc for r in results if r["reason"] in ("DNS", "REFUSED", "TIMEOUT", "TLS-EOF")}
    _all_hosts = {urllib.parse.urlsplit(r["url"]).netloc for r in results}
    _env_cut = (len(results) >= 5 and len(_all_hosts) >= 3
                and sum(1 for r in results if r["reason"] in ("DNS", "REFUSED", "TIMEOUT", "TLS-EOF")) >= 0.8 * len(results))
    for r in results:
        r["verdict"] = classify(r)
        src_it = src_map.get((r["id"], r["url"])) or {}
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
                # 结构化复核证据齐全（且所附镜像链接实测可达）：降 WARN，允许保留原链接
                r["verdict"] = "WARN"
                r["reason"] = (r["reason"] + "；" if r["reason"] else "") + \
                    "404/410 但已附结构化复核证据（recheck_evidence 三要素齐全），保留原链接，需人工确认"
        elif (args.recheck and not _env_cut and r["status"] != 200
              and r["verdict"] not in ("SUSPECT-DEAD", "SUSPECT-REDIRECT", "SUSPECT-SOFT404")):
            path, detail = recheck(r, args.timeout, ctx)
            r["recheck"] = {"path": path, "detail": detail}
            if path:
                r["verdict"] = "OK-DEGRADED"
                r["access_path"] = path  # 供写作段回写来源列；本工具不回写 report.json
        # v2.5.0-P0 回源实页内容比对（仅报告模式，不阻断；过滤短测试桩与空白 JS 壳）
        body_txt = r.pop("_body", "")
        ex_txt = str(src_it.get("excerpt") or "").strip()
        if r["status"] == 200 and body_txt and len(ex_txt) >= 30:
            plain_live = re.sub(r"<[^>]+>", "", body_txt)
            if len(_norm(plain_live)) >= 120:
                cc = "MATCH" if _excerpt_in_text(ex_txt, body_txt) else "MISMATCH"
            else:
                cc = "UNCHECKABLE"
        else:
            cc = "UNCHECKABLE"
        r["content_check"] = cc
        cc_cnt[cc] += 1
        cnt[r["verdict"]] += 1
    zero_online = (bool(results) and (cnt["OK"] + cnt["OK-DEGRADED"] == 0)
                   and not any("recheck_evidence 三要素齐全" in (r.get("reason") or "") for r in results))
    if args.json:
        out = {"results": results, "summary": cnt, "content_check_summary": cc_cnt,
               "zero_online_verified": zero_online}
        if args.fact_cards:
            out["fact_check"] = {"cards_file": args.fact_cards, "errors": fact_errors}
        print(json.dumps(out, ensure_ascii=False, indent=1))
    else:
        if zero_online and cnt["SUSPECT-DEAD"] + cnt["SUSPECT-REDIRECT"] + cnt["SUSPECT-SOFT404"] == 0:
            print(f"ENV-ZERO-ONLINE-VERIFIED (exit 3): 0/{len(results)} URLs verified online. "
                  "If running in a restricted/offline sandbox, do NOT retry or swap URLs; "
                  "disclose this on line 1 of handoff.")
        for r in results:
            extra = f"  -- {r['reason']}" if r["reason"] else ""
            if r.get("recheck"):
                rc = r["recheck"]
                extra += f"；recheck={rc['path'] or 'manual'}（{rc['detail']}）"
            if r.get("content_check") == "MISMATCH":
                extra += "；[LIVE-MISMATCH: 在线实页未找到该 excerpt，请核对]"
            print(f"  {r['verdict']:<16} {r['id']}  [{r['status']}]  {r['url']}{extra}")
        for fe in fact_errors:
            print(f"  FAIL             底稿  {fe}")
        line = f"\n结论：{cnt['OK']} 直通"
        if args.recheck:
            line += f" / {cnt['OK-DEGRADED']} 降级复核可达（路径已记录，需回写来源列）"
        line += f" / {cnt['WARN']} 需人工复核（反爬、JS 页、重定向或网络环境限制）/ {cnt['FAIL']} 失败"
        sus_total = cnt["SUSPECT-DEAD"] + cnt["SUSPECT-REDIRECT"] + cnt["SUSPECT-SOFT404"]
        if sus_total:
            line += (f" / 编造嫌疑 {sus_total}（404/410 死链 {cnt['SUSPECT-DEAD']}＋"
                     f"跳首页 {cnt['SUSPECT-REDIRECT']}＋软 404 {cnt['SUSPECT-SOFT404']}）")
        if cc_cnt["MATCH"] or cc_cnt["MISMATCH"]:
            line += f" / 回源实页比对：匹配 {cc_cnt['MATCH']}、失配 {cc_cnt['MISMATCH']}、不可核验 {cc_cnt['UNCHECKABLE']}"
        if args.fact_cards:
            line += f" / 底稿校验错误 {len(fact_errors)}"
        print(line)
    if cnt["SUSPECT-DEAD"] > 0 or cnt["SUSPECT-REDIRECT"] > 0 or cnt["SUSPECT-SOFT404"] > 0 or fact_errors:
        sys.exit(1)
    if cnt["FAIL"] > 0 or zero_online:
        sys.exit(3)
    sys.exit(0)

if __name__ == "__main__":
    main()
