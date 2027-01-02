# -*- coding: utf-8 -*-
"""gap_lib.py — gap fidelity, coverage ledger & multilingual excerpt core (v2.6.0).

Shared by gap_fidelity_check.py, render.py, sync_excerpts.py, and check_urls.py.
Zero network, Python 3.8+ standard library only.
"""
import datetime
import json
import re
import urllib.parse

CARRIER_RE = re.compile(r"^(financial\.blocks\[(\d+)\]|basic_info:(.+)|mechanisms:(.+)|directions:(.+)|text:(.+))$")
SOURCE_ID_RE = re.compile(r"^E\d+$")
DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}")
ISO_DATE_EXACT_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
ZERO_RESULT_HINTS = ("检索未见", "公开渠道", "零结果", "not indexed", "no public", "zero-result")
BASIC_INFO_GAP_MARKERS = ("未公开披露", "环境限制不可达", "未公开", "未查到")
_LATIN_WORD_RE = re.compile(r"[A-Za-z]{2,}")

# ---------- v2.6.0 coverage ledger definitions (M5) ----------
PLATFORMS = frozenset([
    "company_site", "icp_beian", "gsxt", "biz_aggregator", "ccgp", "procurement_local",
    "tender_corporate", "jobs_official", "jobs_platform", "patents",
    "cninfo", "hkexnews", "edgar_sec", "sse_szse_interactive",
    "github_org", "huggingface", "pypi_npm", "arxiv", "tech_benchmarks",
    "pr_newswire", "wantedly", "x_twitter", "linkedin",
])
PROFILES = ("cn_listed", "cn_unlisted", "cn_soe", "tech_ai", "overseas")
COMMON_CORE = frozenset(["company_site", "gsxt", "patents", "ccgp", "procurement_local"])
JOBS_ANY = frozenset(["jobs_official", "jobs_platform"])
PROFILE_CORES = {
    "cn_listed": frozenset(["cninfo", "sse_szse_interactive", "gsxt", "ccgp", "procurement_local", "jobs_official", "patents", "company_site"]),
    "cn_unlisted": frozenset(["gsxt", "icp_beian", "company_site", "ccgp", "procurement_local", "jobs_official", "jobs_platform", "patents"]),
    "cn_soe": frozenset(["gsxt", "company_site", "ccgp", "procurement_local", "tender_corporate", "jobs_official", "patents"]),
    "tech_ai": frozenset(["company_site", "github_org", "huggingface", "pypi_npm", "arxiv", "tech_benchmarks", "gsxt", "jobs_official"]),
    "overseas": frozenset(["company_site", "linkedin", "x_twitter", "github_org", "arxiv"]),
}
TECH_HOSTS = frozenset(["github.com", "huggingface.co", "arxiv.org", "pypi.org", "npmjs.com"])

# Module-level last-run diagnostics for callers keeping the 4-tuple run_gap_check API
LAST_GAP_REVIEWS = []
LAST_COVERAGE_INFO = {}


class GapInputError(ValueError):
    """Raised on exit-2 structural conflicts (e.g., both gaps and items, duplicate platform)."""


def _real_iso_date(s):
    if not (isinstance(s, str) and ISO_DATE_EXACT_RE.match(s)):
        return False
    try:
        return datetime.date.fromisoformat(s).isoformat() == s
    except ValueError:
        return False


def excerpt_length_ok(s):
    """Shared weighted excerpt length check (spec §7.1/§7.2 v0.13 / M6):
    - CJK ideographs, Japanese Kana (U+3040–30FF), Hangul, fullwidth CJK punct, and digits count as 1.0;
    - All other non-whitespace characters (Latin letters, ASCII punctuation) count as 0.5;
    - Weighted score must be >= 30.0 (with tabular numeric exception: >=30 non-ws, >=12 digits, <=2 Latin words).
    Returns (ok: bool, reason: str).
    """
    if not isinstance(s, str):
        return False, "非字符串"
    clean = s.strip()
    non_ws = 0
    digits = 0
    weighted = 0.0
    for ch in clean:
        if ch.isspace():
            continue
        non_ws += 1
        cp = ord(ch)
        if "0" <= ch <= "9":
            digits += 1
            weighted += 1.0
        elif (0x2E80 <= cp <= 0x9FFF
              or 0x3040 <= cp <= 0x30FF
              or 0xAC00 <= cp <= 0xD7AF
              or 0xF900 <= cp <= 0xFAFF
              or 0xFE30 <= cp <= 0xFE4F
              or 0xFF00 <= cp <= 0xFFEF
              or 0x20000 <= cp <= 0x2FA1F):
            weighted += 1.0
        else:
            weighted += 0.5
    if non_ws < 30:
        return False, "去空白后仅 %d 字符（<30）" % non_ws
    if weighted >= 30.0:
        return True, ""
    latin_words = _LATIN_WORD_RE.findall(clean)
    if digits >= 12 and len(latin_words) <= 2:
        return True, ""
    return False, "加权有效长度仅 %.1f（<30.0；CJK/假名/数字计 1，拉丁等计 0.5）" % weighted


def load_json(path, label, errors):
    try:
        with open(path, encoding="utf-8-sig") as f:
            return json.load(f)
    except Exception as e:  # noqa: BLE001 - gate reports any read/parse error
        errors.append("%s unreadable/invalid: %s" % (label, e))
        return None


def section_json(report, name):
    return json.dumps(report.get(name, {}), ensure_ascii=False)


def normalize_gap_input(raw):
    """Accept legacy list, {'gaps': [...]}, {'items': [...]}, or {'gaps': [...], 'coverage': {...}}.
    Returns (gaps_list_or_None, coverage_or_None, legacy_warnings).
    Raises GapInputError (exit 2) if both 'gaps' and 'items' are supplied.
    """
    warns = []
    if isinstance(raw, list):
        return raw, None, warns
    if isinstance(raw, dict):
        has_gaps = "gaps" in raw
        has_items = "items" in raw
        if has_gaps and has_items:
            raise GapInputError("gap-list.json cannot contain both 'gaps' and 'items' keys")
        if has_items:
            warns.append("gap-list.json uses deprecated key 'items'; migrate to 'gaps'")
            return raw.get("items"), raw.get("coverage"), warns
        return raw.get("gaps"), raw.get("coverage"), warns
    return None, None, warns


def infer_profile(report):
    """Code-inferred target profile & adjacent overlays (v2.6.0 M5; Agent cannot self-select).
    Returns (profile_inferred, overlays_list, basis_str).
    """
    bi = report.get("overview", {}).get("basic_info", []) if isinstance(report, dict) else []
    bi4 = str(bi[4].get("value_html", "")) if len(bi) > 4 and isinstance(bi[4], dict) else ""
    bi_all = " ".join(str(r.get("value_html", "")) for r in bi if isinstance(r, dict))
    cname = str((report.get("meta") or {}).get("company_name", "")) if isinstance(report, dict) else ""
    items = (report.get("sources") or {}).get("items", []) if isinstance(report, dict) else []

    hosts = []
    for it in items:
        if isinstance(it, dict) and isinstance(it.get("url"), str):
            h = (urllib.parse.urlsplit(it["url"]).hostname or "").lower()
            if h:
                hosts.append(h)

    non_cn = sum(1 for h in hosts if not (h.endswith(".cn") or h.endswith(".com.cn") or "gov.cn" in h))
    tech_hits = sum(1 for h in hosts if any(h == th or h.endswith("." + th) for th in TECH_HOSTS))

    bi3 = str(bi[3].get("value_html", "")) if len(bi) > 3 and isinstance(bi[3], dict) else ""
    dom_reg = bool(re.search(r"中国|北京|上海|深圳|广州|杭州|宁波|成都|温岭|浙江|广东|江苏|四川|吉林|云南|香港|澳门|省|市", bi3))
    overseas_name = bool(re.search(r"\b(?:Inc|Ltd|Corp|LLC|GmbH|PLC|Limited)\b\.?", cname))
    overseas_reg = bool(re.search(
        r"以色列|美国|日本|加拿大|英国|德国|新加坡|开曼|维尔京|法国|韩国|瑞士|瑞典|荷兰|澳大利亚|特拉维夫|多伦多|Delaware|California|Israel|Japan|USA|UK|Cayman|BVI",
        bi3, re.I
    ))
    overseas_pure_reg = (not dom_reg) and overseas_reg
    overseas_kw = overseas_name or overseas_pure_reg
    bi4_pos = re.sub(r"(?:未|非|暂未|尚未|并非|不属|非独立|拟)[^，。；;\n]{0,6}上市|A\s*股\s*(?:IPO\s*)?辅导", "", bi4, flags=re.I)
    # v2.6.1 P1-2: 上市判定不再受 overseas_kw 抑制；港交所/港股/联交所/.HK 归 cn_listed，境外注册只作叠加层
    listed_kw = re.search(
        r"(?:A\s*股|创业板|科创板|主板|深交所|上交所|北交所|港交所|港股|联交所|深市|沪市|已上市|上市公司|股票代码\s*[：:]?\s*\d{4,6}|[036]\d{5}\.(?:SZ|SH|BJ)|\d{4,5}\.HK)",
        bi4_pos, re.I
    )
    soe_kw = (not overseas_pure_reg) and re.search(r"国有|央企|国企|国资|全民所有制|集团全资|电网", bi4 + " " + cname)

    if listed_kw:
        prof, basis = "cn_listed", "basic_info[4] 命中上市标识: %s" % listed_kw.group(0)
    elif soe_kw:
        prof, basis = "cn_soe", "basic_info[4]/主体名命中央国企标识: %s" % soe_kw.group(0)
    elif overseas_kw or (hosts and non_cn / float(len(hosts)) >= 0.6 and not dom_reg):
        prof, basis = "overseas", "海外主体/注册地（非 .cn 域名占比 %d/%d）" % (non_cn, len(hosts))
    elif tech_hits >= 3:
        prof, basis = "tech_ai", "技术开发平台来源命中 %d 条" % tech_hits
    else:
        prof, basis = "cn_unlisted", "默认国内非上市企业"

    overlays = []
    if prof != "tech_ai" and tech_hits >= 2:
        overlays.append("tech_ai")
    if prof != "overseas" and overseas_reg:
        overlays.append("overseas")
    return prof, overlays, basis


def check_coverage(coverage, report, sources, errors, warnings, reviews, strict=False):
    """Validate gap-list.json coverage ledger under revised M5 rules."""
    prof, overlays, basis = infer_profile(report)
    LAST_COVERAGE_INFO.clear()
    LAST_COVERAGE_INFO.update({
        "profile_inferred": prof,
        "overlays": overlays,
        "profile_basis": basis,
        "present": coverage is not None,
    })

    if coverage is None:
        msg = "缺 coverage 账本（v2.5.x 旧格式；推断画像 %s，依据：%s）" % (prof, basis)
        if strict:
            errors.append("--strict 交付须包含 coverage 账本：" + msg)
        else:
            reviews.append(msg)
        return

    if not isinstance(coverage, dict):
        errors.append("coverage must be an object {attempts[], excluded[]}")
        return

    hint = coverage.get("profile_hint")
    if hint is not None:
        if hint not in PROFILES:
            errors.append("coverage.profile_hint %r invalid (allowed: %s)" % (hint, ", ".join(PROFILES)))
        elif hint != prof:
            ov = str(coverage.get("profile_override_reason") or "").strip()
            if len(ov) < 30:
                msg = ("coverage.profile_hint=%r 与代码推断画像 %r（%s）不一致，"
                       "须补充 ≥30 字 profile_override_reason" % (hint, prof, basis))
                if strict:
                    errors.append(msg)
                else:
                    reviews.append(msg)

    attempts = coverage.get("attempts")
    excluded = coverage.get("excluded")
    if not isinstance(attempts, list) or not isinstance(excluded, list):
        errors.append("coverage must contain 'attempts' and 'excluded' arrays")
        return

    seen_att = set()
    for i, att in enumerate(attempts):
        if not isinstance(att, dict):
            errors.append("coverage.attempts[%d] must be an object" % i)
            continue
        pl = att.get("platform")
        if pl not in PLATFORMS:
            errors.append("coverage.attempts[%d] unknown platform %r" % (i, pl))
            continue
        if pl in seen_att:
            raise GapInputError("coverage.attempts has duplicate platform %r" % pl)
        seen_att.add(pl)
        st = att.get("status")
        if st not in ("hit", "miss", "blocked"):
            errors.append("coverage.attempts[%d](%s) status must be hit|miss|blocked, got %r" % (i, pl, st))
        dt = att.get("date")
        if not _real_iso_date(dt):
            errors.append("coverage.attempts[%d](%s) date must be valid YYYY-MM-DD, got %r" % (i, pl, dt))
        if st == "hit":
            eref = att.get("evidence_ref")
            if not (isinstance(eref, str) and SOURCE_ID_RE.match(eref)):
                errors.append("coverage.attempts[%d](%s) status=hit requires evidence_ref E<n>" % (i, pl))
            elif sources and eref not in sources:
                errors.append("coverage.attempts[%d](%s) evidence_ref %s not in sources.items" % (i, pl, eref))
        elif st == "blocked":
            if not str(att.get("second_method") or "").strip():
                warnings.append("coverage.attempts[%d](%s) status=blocked lacks second_method (§1.3.3)" % (i, pl))

    core_set = set(PROFILE_CORES[prof])
    for ov_p in overlays:
        core_set |= set(PROFILE_CORES[ov_p])
    # Overseas targets don't require domestic gsxt/ccgp/procurement_local in common core
    base_req = set(core_set) if prof == "overseas" else (set(COMMON_CORE) | core_set)

    seen_ex = set()
    for i, ex in enumerate(excluded):
        if not isinstance(ex, dict):
            errors.append("coverage.excluded[%d] must be an object" % i)
            continue
        pl = ex.get("platform")
        if pl not in PLATFORMS:
            errors.append("coverage.excluded[%d] unknown platform %r" % (i, pl))
            continue
        if pl in seen_ex:
            raise GapInputError("coverage.excluded has duplicate platform %r" % pl)
        seen_ex.add(pl)
        rsn = str(ex.get("reason") or "").strip()
        if len(rsn) < 15:
            errors.append("coverage.excluded[%d](%s) reason too short (<15 chars): %r" % (i, pl, rsn))
        if pl in core_set:
            eref = ex.get("evidence_ref")
            if not (isinstance(eref, str) and SOURCE_ID_RE.match(eref)):
                errors.append("coverage.excluded[%d](%s) excludes core platform of %s without evidence_ref E<n>"
                              % (i, pl, prof))
            elif sources and eref not in sources:
                errors.append("coverage.excluded[%d](%s) evidence_ref %s not in sources.items" % (i, pl, eref))

    # jobs_official OR jobs_platform satisfies the recruitment requirement
    req_effective = base_req - seen_ex
    missing = []
    for pl in sorted(req_effective):
        if pl in JOBS_ANY:
            if not ((seen_att | seen_ex) & JOBS_ANY):
                if "jobs_official/jobs_platform" not in missing:
                    missing.append("jobs_official/jobs_platform")
        elif pl == "gsxt" and "gsxt" not in seen_att and "biz_aggregator" in seen_att:
            warnings.append("coverage: gsxt 未直记尝试（仅见 biz_aggregator）；受阻时请同时记 gsxt status=blocked")
        elif pl not in seen_att:
            missing.append(pl)
    if missing:
        errors.append("coverage 缺少必查平台（画像 %s%s）：%s"
                      % (prof, ("+" + "+".join(overlays)) if overlays else "", ", ".join(missing)))


def check_gap_list_shape(gaps, errors):
    seen_ids = set()
    for i, g in enumerate(gaps):
        if not isinstance(g, dict):
            errors.append("gap[%d] is not an object" % i)
            continue
        for field in ("item", "reason", "impact"):
            if not str(g.get(field, "")).strip():
                errors.append("gap[%d] missing required field '%s'" % (i, field))
        gid = str(g.get("id") or "G%d" % (i + 1))
        if gid in seen_ids:
            errors.append("duplicate gap id %s" % gid)
        seen_ids.add(gid)
        if g.get("status", "open") not in ("open", "resolved"):
            errors.append("gap %s: status must be open|resolved" % gid)
        if g.get("status", "open") == "open" and not str(g.get("carrier", "")).strip():
            errors.append("gap %s is open but has no carrier" % gid)
        if g.get("status") == "resolved" and not str(g.get("resolution_evidence", "")).strip():
            errors.append("gap %s is resolved but has no resolution_evidence" % gid)


def resolve_carrier(gap, report, warnings):
    """Return (hard_errors, carrier_claims_financial_block_index_or_None)."""
    gid = gap.get("id") or "?"
    carrier = str(gap.get("carrier", "")).strip()
    errs, claimed = [], None
    m = CARRIER_RE.match(carrier)
    if not m:
        errs.append("gap %s: carrier syntax not recognized: %r "
                    "(expected financial.blocks[N] | basic_info:<label> | "
                    "mechanisms:<substr> | directions:<substr> | text:<substr>)"
                    % (gid, carrier))
        return errs, claimed
    blocks = report.get("overview", {}).get("financial", {}).get("blocks", [])
    if m.group(2) is not None:
        idx = int(m.group(2))
        if idx >= len(blocks):
            errs.append("gap %s: financial.blocks[%d] out of range (%d blocks)"
                        % (gid, idx, len(blocks)))
        else:
            claimed = idx
            if blocks[idx].get("type") != "missing":
                warnings.append("gap %s: carrier financial.blocks[%d] is type=%s, "
                                "not missing — prefer a missing block or a '—' cell note"
                                % (gid, idx, blocks[idx].get("type")))
    elif m.group(3) is not None:
        label, infos = m.group(3), report.get("overview", {}).get("basic_info", [])
        row = next((r for r in infos if r.get("label") == label), None)
        if row is None:
            errs.append("gap %s: basic_info has no row labelled %r" % (gid, label))
        elif not any(mk in row.get("value_html", "") for mk in BASIC_INFO_GAP_MARKERS):
            errs.append("gap %s: basic_info row %r does not carry a gap marker "
                        "('未公开披露' / '环境限制不可达' / '未公开' / '未查到') in value_html"
                        % (gid, label))
    else:
        kind = carrier.split(":", 1)[0]
        needle = carrier.split(":", 1)[1]
        hay = (section_json(report, "mechanisms") if kind == "mechanisms"
               else section_json(report, "directions") if kind == "directions"
               else json.dumps(report, ensure_ascii=False))
        if needle not in hay:
            errs.append("gap %s: carrier text %r not found in %s section"
                        % (gid, needle, kind))
        elif kind == "text":
            if len(needle) < 15:
                warnings.append("gap %s: text carrier %r is shorter than 15 chars — "
                                "readers cannot locate the gap; prefer a longer, "
                                "unique phrase or a more specific carrier"
                                % (gid, needle))
            if hay.count(needle) > 1:
                warnings.append("gap %s: text carrier %r appears %d times in the report — "
                                "not uniquely locatable; choose a longer phrase"
                                % (gid, needle, hay.count(needle)))
    return errs, claimed


def check_zero_result_evidence(g, gid, errors):
    zre = g.get("zero_result_evidence")
    if zre is None:
        return
    if not isinstance(zre, dict):
        errors.append("gap %s: zero_result_evidence must be an object "
                      "{channels[], actions[], date}, got %r" % (gid, type(zre).__name__))
        return
    for key in ("channels", "actions"):
        val = zre.get(key)
        if not (isinstance(val, list) and val
                and all(isinstance(x, str) and x.strip() for x in val)):
            errors.append("gap %s: zero_result_evidence.%s must be a non-empty "
                          "list of non-empty strings" % (gid, key))
    date = zre.get("date")
    if not (isinstance(date, str) and DATE_RE.search(date)):
        errors.append("gap %s: zero_result_evidence.date must be a string "
                      "containing YYYY-MM-DD" % gid)


def run_gap_check(raw, report, strict=False):
    """Run the full fidelity + coverage check.

    Returns (errors, warnings, oks, gap_count). Populates LAST_GAP_REVIEWS and LAST_COVERAGE_INFO.
    Raises GapInputError (caller maps to exit 2) on malformed container conflicts.
    """
    errors, warnings, oks = [], [], []
    LAST_GAP_REVIEWS.clear()
    if not isinstance(report, dict):
        return ["report.json is not a JSON object"], warnings, oks, 0
    gaps, coverage, norm_warns = normalize_gap_input(raw)
    warnings.extend(norm_warns)
    if not isinstance(gaps, list) or not gaps:
        return ["gap list is empty or not a list — §7.3 gap list is a mandatory "
                "research-stage output; nothing to check against"], warnings, oks, 0

    check_gap_list_shape(gaps, errors)
    sources = {s.get("id") for s in report.get("sources", {}).get("items", []) if isinstance(s, dict)}
    report_blob = json.dumps(report, ensure_ascii=False)
    blocks = report.get("overview", {}).get("financial", {}).get("blocks", [])

    claimed_blocks = set()
    claimed_basic_info = set()
    for i, g in enumerate(gaps):
        if not isinstance(g, dict):
            continue
        gid = str(g.get("id") or "G%d" % (i + 1))
        g["id"] = gid
        status = g.get("status", "open")
        reason = str(g.get("reason", ""))
        if status == "open":
            errs, claimed = resolve_carrier(g, report, warnings)
            errors.extend(errs)
            if claimed is not None:
                claimed_blocks.add(claimed)
            _cstr = str(g.get("carrier", "")).strip()
            if _cstr.startswith("basic_info:") and not errs:
                claimed_basic_info.add(_cstr.split(":", 1)[1])
            if not errs:
                oks.append("gap %s carried at %s" % (gid, g.get("carrier")))
        else:  # resolved
            ev = str(g.get("resolution_evidence", "")).strip()
            ids = [t for t in re.split(r"[,\s，、]+", ev) if t]
            if not ids or not all(SOURCE_ID_RE.match(t) for t in ids):
                errors.append("gap %s: resolution_evidence must cite source id(s) "
                              "E<n>, got %r" % (gid, ev))
            else:
                for sid in ids:
                    if sid not in sources:
                        errors.append("gap %s: resolved evidence %s not in "
                                      "sources.items" % (gid, sid))
                    elif report_blob.count('"%s"' % sid) < 2:
                        errors.append("gap %s: resolved evidence %s exists but is "
                                      "never cited in the report body" % (gid, sid))
                if not any(e.startswith("gap %s" % gid) for e in errors):
                    oks.append("gap %s resolved with evidence %s" % (gid, ", ".join(ids)))
        if any(h in reason for h in ZERO_RESULT_HINTS):
            if not DATE_RE.search(reason + str(g.get("impact", ""))):
                warnings.append("gap %s: zero-result reason lacks an execution "
                                "date (§1.5 evidence trio: channels / actions / date)" % gid)
            if len(reason.strip()) < 8:
                warnings.append("gap %s: zero-result reason is too thin to carry "
                                "the §1.5 evidence trio" % gid)
        check_zero_result_evidence(g, gid, errors)

    for idx, b in enumerate(blocks):
        if isinstance(b, dict) and b.get("type") == "missing" and idx not in claimed_blocks:
            warnings.append("financial.blocks[%d] (missing) is not claimed by any "
                            "open gap — add it to the §7.3 gap list or keep the "
                            "on-site note self-contained" % idx)
    for row in report.get("overview", {}).get("basic_info", []):
        if not isinstance(row, dict):
            continue
        lbl = row.get("label")
        val = str(row.get("value_html", ""))
        if lbl and any(mk in val for mk in BASIC_INFO_GAP_MARKERS) and lbl not in claimed_basic_info:
            warnings.append("basic_info:%s carries a gap marker (%s) but is not claimed "
                            "by any open gap — add an entry with carrier 'basic_info:%s' "
                            "to gap-list.json (§7.3)" % (lbl, val[:24], lbl))

    check_coverage(coverage, report, sources, errors, warnings, LAST_GAP_REVIEWS, strict=strict)
    return errors, warnings, oks, len(gaps)
