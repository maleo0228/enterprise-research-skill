# -*- coding: utf-8 -*-
"""rules_v26.py — Modular v2.6.0 validation helpers imported by render.py (Python 3.8+ stdlib).

Implements:
  - H1 / M2: offline/search-only identity cap (`meta.online_verification.zero_online` & manifest.method)
  - H2 / H3: expanded L2/L3 prose gates (standalone bare assertion REVIEW, expanded PATCH + structural
             markers, cross-field same-module ASSERT∧PATCH REVIEW, English ASSERT/PATCH, extra vendor frames)
  - H4: s1 entity anchor builder (adds Latin brand first word + official website second-level domain)
  - H5: unattributed superlative / forward-looking / vague change-condition REVIEW
  - H6: host tool name leak scanner across report.json
"""
import html
import re
import unicodedata
import urllib.parse

_ATTR_MARKER_RE = re.compile(
    r"据[^。！？!?；;\n]{0,28}(?:称|报道|公告|披露|表示|口径|显示|统计)"
    r"|(?:年报|半年报|季报|招股书|募集说明书|问询回复|结果公告|公示|公告|官网|媒体|报道)(?:披露|显示|称|明确|记载|确认|发布)"
    r"|\b(?:according\s+to|reported\s+by|disclosed\s+in|per\s+(?:the\s+)?(?:filing|announcement|press\s+release|report))\b",
    re.I,
)
_BARE_ASSERT_ZH_RE = re.compile(
    r"扩容需求真实存在|窗口(?:已)?开放|进入可跟进窗口|已锁定采购|必然采购"
    r"|(?:预计|必将|即将|下季度|半年内)[^。！？!?；;\n]{0,22}(?:启动|落地|招标|采购|扩容)"
)
_BARE_ASSERT_EN_RE = re.compile(
    r"\b(?:demand\s+is\s+real|window\s+is\s+open|is\s+certain\s+to\s+(?:procure|purchase|expand))\b"
    r"|\b(?:will|plans?\s+to|is\s+expected\s+to|set\s+to)\b[^.!?;,\n]{0,40}\b(?:expand|procure|purchase|deploy|upgrade|scale\s+up)\b",
    re.I,
)
_PATCH_DISCLAIMER_ZH_RE = re.compile(
    r"不代表(?:公司|企业|本次)?(?:已|实际|真实)?采购"
    r"|未经(?:官方|公司|公开)?(?:核实|审核|确认)"
    r"|非(?:该|本)?公司已(?:公开)?(?:披露|采购|购买|购)"
    r"|不构成(?:实际|采购)?(?:采购|承诺)|并非(?:采购|实际)?承诺"
    r"|仅为(?:行业)?(?:推测|猜测)|仅供参考|最终?以[^。！？；\n]{0,16}为准"
    r"|有待确认|尚需核实|尚未证实|尚不确定|无法确认|非最终|可能变化|不代表将"
)
_PATCH_DISCLAIMER_EN_RE = re.compile(
    r"\b(?:does\s+not\s+constitute|not\s+confirmed|unverified|may\s+change"
    r"|for\s+reference\s+only|subject\s+to\s+verification|no\s+guarantee|not\s+a\s+(?:purchase|procurement)\s+commitment)\b",
    re.I,
)
_PATCH_STRUCT_RE = re.compile(r"(?:^|[。！？!?；;\n])\s*(?:注|提示|边界|需说明的是)[：:]")
_VENDOR_FRAME_RE = re.compile(
    r"话题(?:切入|进入)|切入点(?:是|为)|(?:^|若)从[^。！？!?；;，,\n]{1,36}切入|可切入"
    r"|可跟进窗口|窗口(?:已)?开放|分包机会|分包切入|服务协同空间|协同空间"
    r"|替代机会|参与空间"
    r"|对\s*IT\s*(?:供应商|合作方|厂商|服务商)而言"
    r"|(?:升级为|转为|列为|形成|锁定)机会假设|破冰|销售话术|推动签单"
)
_QUOTED_SPEECH_RE = re.compile(
    r"(?:称|表示|指出|写道|披露|记载|宣称|自述|原文)[：:，,\s]*[“「\"][^”」\"]{1,120}[”」\"]"
)
_NEG_GUARD_RE = re.compile(r"不得|禁止|切勿|严禁|不宜|不构成对|并非面向")
_CONFIRMED_SPEC_RE = re.compile(r"预计|或许|推测|有望|或将")
_SUPERLATIVE_RE = re.compile(r"(?:最大体量|最大规模|最高水平|行业第一|全国第一|唯一(?:一家|供应商|指定))")
_FORWARD_RE = re.compile(r"正值[^。！？；;\n]{0,18}(?:兑现期|搬迁|放量期|窗口期|高峰期)|届时将|即将启动")
_VAGUE_CHANGE_RE = re.compile(r"升级为\s*s[1-4]\s*以上|调至\s*s[1-4]\s*以上|升至更高档|视情况调整档位", re.I)
_HOST_TOOL_RE = re.compile(
    r"\b(?:search_web|WebSearch|WebFetch|read_url|Bash|read_file|write_file|edit_file|run_command|TaskCreate|TaskUpdate|AskUserQuestion)\b"
)
_CORP_SUFFIXES = frozenset([
    "technologies", "technology", "tech", "ltd", "limited", "inc", "incorporated",
    "corp", "corporation", "co", "company", "llc", "gmbh", "ag", "sa", "plc", "holdings", "group",
])


def clean_prose_text(val):
    s = re.sub(r"<br\s*/?>", "。", val, flags=re.I)
    s = re.sub(r"</?(?:b|a)(?:\s+[^>]*)?>", "", s, flags=re.I)
    return unicodedata.normalize("NFKC", html.unescape(s))


def build_entity_anchors(company_name, company_short, basic_info):
    """H4: collect target entity anchors including Chinese name/short, Latin first brand word,
    and official website second-level domain."""
    anchors = []
    for x in (company_name, company_short):
        if isinstance(x, str) and len(x.strip()) >= 2:
            anchors.append(x.strip())
    # Latin first brand word (e.g. "Hailo Technologies Ltd." -> "Hailo")
    if isinstance(company_name, str):
        for tok in re.findall(r"[A-Za-z][A-Za-z0-9-]{2,}", company_name):
            if tok.lower() not in _CORP_SUFFIXES:
                anchors.append(tok)
                break
    # Official website second-level domain from basic_info[1]
    if isinstance(basic_info, list) and len(basic_info) > 1 and isinstance(basic_info[1], dict):
        v = str(basic_info[1].get("value_html") or "")
        for um in re.findall(r"https?://[^\s\"'<>）)，,]+|(?:www\.)?[a-z0-9-]+\.[a-z]{2,}", v, re.I):
            u = um if um.startswith("http") else ("https://" + um)
            host = (urllib.parse.urlsplit(u).hostname or "").lower()
            parts = [p for p in host.split(".") if p and p != "www"]
            if len(parts) >= 2:
                sld = parts[-2]
                if sld in ("com", "co", "org", "gov", "net", "edu") and len(parts) >= 3:
                    sld = parts[-3]
                if len(sld) >= 3 and sld not in ("example", "localhost"):
                    anchors.append(sld)
                    break
    # Deduplicate preserving order
    seen, out = set(), []
    for a in anchors:
        k = a.lower()
        if k not in seen:
            seen.add(k)
            out.append(a)
    return out


def anchor_matches(anchors, text):
    low = text.lower()
    for a in anchors:
        if a.isascii():
            if re.search(r"(?<![a-z0-9])" + re.escape(a.lower()) + r"(?![a-z0-9])", low):
                return True
        elif a in text:
            return True
    return False


def _has_bare_assert(sent):
    if _ATTR_MARKER_RE.search(sent) or _NEG_GUARD_RE.search(sent):
        return False
    return bool(_BARE_ASSERT_ZH_RE.search(sent) or _BARE_ASSERT_EN_RE.search(sent))


def _has_patch(text, has_assert=False):
    if _PATCH_DISCLAIMER_ZH_RE.search(text) or _PATCH_DISCLAIMER_EN_RE.search(text):
        return True
    if has_assert and _PATCH_STRUCT_RE.search(text):
        return True
    return False


def run_prose_and_leak_checks(d, dir_items, warns, reviews):
    """Run H2, H3, H5, H6 checks; appends warnings to `warns` and soft prompts to `reviews`."""
    author_fields = []
    for mname in ("overview", "signals", "mechanisms", "directions"):
        mobj = d.get(mname)
        if isinstance(mobj, dict) and isinstance(mobj.get("lead"), str):
            author_fields.append((mname, f"{mname}.lead", mobj["lead"], None))
    sigs = d.get("signals")
    if isinstance(sigs, dict) and isinstance(sigs.get("key"), list):
        for si, sig in enumerate(sigs["key"]):
            if not isinstance(sig, dict) or not isinstance(sig.get("sections"), list):
                continue
            for sj, sec in enumerate(sig["sections"]):
                if (isinstance(sec, dict)
                        and sec.get("label") in ("为什么重要", "对关注方向的影响")
                        and isinstance(sec.get("text_html"), str)):
                    author_fields.append((
                        f"signal_{si}",
                        f"signals.key[{si}].sections[{sj}]({sec.get('label')})",
                        sec["text_html"],
                        sec.get("label"),
                    ))
    for di, dit in enumerate(dir_items):
        grp = f"dir_{di}"
        for dk in ("title", "basis"):
            if isinstance(dit.get(dk), str):
                author_fields.append((grp, f"directions.items[{di}].{dk}", dit[dk], dk))
        pts = dit.get("points")
        if isinstance(pts, list):
            for pj, pt in enumerate(pts):
                if isinstance(pt, dict) and isinstance(pt.get("text_html"), str):
                    author_fields.append((
                        grp,
                        f"directions.items[{di}].points[{pj}]({pt.get('label')})",
                        pt["text_html"],
                        pt.get("label"),
                    ))

    # Track module-level ASSERT and PATCH locations for cross-field co-occurrence (H3)
    mod_assert = {}
    mod_patch = {}

    for grp, loc, raw_val, lbl in author_fields:
        clean = clean_prose_text(raw_val)
        unquoted = _QUOTED_SPEECH_RE.sub(" ", clean)
        sents = [s.strip() for s in re.split(r"[。！？!?；;\r\n]+", unquoted) if s.strip()]
        has_assert = False
        has_vendor = False
        has_super = False
        has_fwd = False
        for st in sents:
            if _has_bare_assert(st):
                has_assert = True
            if not has_vendor and _VENDOR_FRAME_RE.search(st) and not _NEG_GUARD_RE.search(st):
                has_vendor = True
            if not has_super and _SUPERLATIVE_RE.search(st) and not _ATTR_MARKER_RE.search(st) and not _NEG_GUARD_RE.search(st):
                has_super = True
            if not has_fwd and _FORWARD_RE.search(st) and not _ATTR_MARKER_RE.search(st) and not _NEG_GUARD_RE.search(st):
                has_fwd = True
        has_patch = _has_patch(unquoted, has_assert=has_assert)

        if has_assert:
            mod_assert.setdefault(grp, []).append(loc)
        if has_patch:
            mod_patch.setdefault(grp, []).append(loc)

        if has_assert and has_patch:
            warns.append(
                f"左右互搏（无归因采购/扩容裸断言与免责补丁同段共现）@ {loc}："
                "请删去缺乏证据的前半句确定性断言，仅保留待核查问题与边界（规范 §10.3）"
            )
        elif has_assert:
            reviews.append(
                f"未归因采购/扩容裸断言 @ {loc}：请补充来源归因或改写为待核查问题（规范 §10.3）"
            )
        if has_vendor:
            reviews.append(
                f"面向供应方推进框架语 @ {loc}：建议改为中立核查对象、公开文件字段与改判条件（规范 §10.3）"
            )
        if has_super:
            reviews.append(
                f"无归因最高级表述 @ {loc}：如属公开口径请注明来源归因，否则改为客观量化描述"
            )
        if has_fwd:
            reviews.append(
                f"无归因前瞻/时点断言 @ {loc}：请补充具体报道/公告归因或改为待核查条件句"
            )
        if lbl == "改变条件" and _VAGUE_CHANGE_RE.search(unquoted):
            reviews.append(
                f"改判条件目标档位含糊 @ {loc}：请明确写清具体升降目标档位（如「升至 s2」「降至 s4」）"
            )

    # H3: cross-field same-module ASSERT ∧ PATCH co-occurrence -> REVIEW
    for grp, alocs in mod_assert.items():
        plocs = mod_patch.get(grp) or []
        if plocs and not (set(alocs) & set(plocs)):
            reviews.append(
                f"同模块跨字段左右互搏（{alocs[0]} 含裸断言，{plocs[0]} 含免责补丁）：请核对并删去无依据断言"
            )

    # 3.0 confirmed speculative check
    mechs = d.get("mechanisms")
    if isinstance(mechs, dict) and isinstance(mechs.get("items"), list):
        for mit in mechs["items"]:
            if not isinstance(mit, dict):
                continue
            cf = mit.get("confirmed")
            cf_txt = cf.get("text") if isinstance(cf, dict) else (cf if isinstance(cf, str) else "")
            if isinstance(cf_txt, str) and cf_txt:
                cf_uq = re.sub(r"[“「\"][^”」\"]{1,80}[”」\"]", " ", clean_prose_text(cf_txt))
                if _CONFIRMED_SPEC_RE.search(cf_uq) and not _ATTR_MARKER_RE.search(cf_uq):
                    reviews.append(f"3.0 {mit.get('id')}.confirmed（已确认档）含推测措辞，请确认是否应移入 unconfirmed")

    # H6: Host tool name leak scanner across report.json (excludes access_path, recheck_evidence & verbatim excerpt)
    tool_hits = []

    def _walk_tools(obj, path, key_name=None):
        if isinstance(obj, dict):
            for k, v in obj.items():
                if k in ("access_path", "recheck_evidence", "excerpt"):
                    continue
                _walk_tools(v, f"{path}.{k}", k)
        elif isinstance(obj, list):
            for idx, v in enumerate(obj):
                _walk_tools(v, f"{path}[{idx}]", key_name)
        elif isinstance(obj, str):
            m = _HOST_TOOL_RE.search(obj)
            if m:
                tool_hits.append((path, m.group(0)))

    _walk_tools(d, "$")
    for tpath, tname in tool_hits[:5]:
        reviews.append(
            f"交付物泄露宿主工具名 {tname!r} @ {tpath}：请改用规范术语（如「检索快照」「页面直抓」）"
        )


def check_offline_and_manifest_gates(d, src_by_id, dir_items, manifest, strict, warns, reviews):
    """H1 + M2: enforce offline/search-only identity cap & manifest-backed s1 predicate."""
    meta = d.get("meta") if isinstance(d.get("meta"), dict) else {}
    ov = meta.get("online_verification")
    zero_online = False
    if ov is None:
        if strict:
            warns.append(
                "缺 meta.online_verification（--strict 交付必填：{ok, degraded, total, zero_online}，"
                "须按 check_urls.py 实测结果如实填写，防省略字段绕过离线身份上限，规范 §1.8/§7.2）"
            )
    else:
        if not isinstance(ov, dict):
            warns.append("meta.online_verification 须为对象 {ok, degraded, total, zero_online}")
        else:
            if not isinstance(ov.get("zero_online"), bool):
                warns.append("meta.online_verification.zero_online 须为布尔值")
            else:
                zero_online = ov["zero_online"]

    net_mode = manifest.get("network_mode") if isinstance(manifest, dict) else None
    is_offline_cap = zero_online or (net_mode in ("search-only", "offline"))

    m_by_eid, m_by_url = {}, {}
    if isinstance(manifest, dict) and isinstance(manifest.get("entries"), list):
        for ent in manifest["entries"]:
            if isinstance(ent, dict):
                if isinstance(ent.get("entry_id"), str):
                    m_by_eid[ent["entry_id"]] = ent
                if isinstance(ent.get("url"), str):
                    m_by_url[ent["url"]] = ent

    def _entry_for(sobj):
        if not isinstance(manifest, dict):
            return None
        eref = sobj.get("evidence_ref")
        if isinstance(eref, str) and eref in m_by_eid:
            return m_by_eid[eref]
        u = sobj.get("url")
        return m_by_url.get(u) if isinstance(u, str) else None

    # H1: Under zero_online / search-only / offline, forbid 已核实事实 and s1
    if is_offline_cap:
        for i, sit in enumerate((d.get("sources") or {}).get("items") or []):
            if isinstance(sit, dict) and sit.get("identity") == "已核实事实":
                warns.append(
                    f"sources.items[{i}]（{sit.get('id')}）在离线/零在线核验模式下不得标「已核实事实」"
                    "（身份上限为「来源说法」或「存疑」，规范 §1.8/§7.2）"
                )
        for dit in dir_items:
            if dit.get("state") == "s1":
                warns.append(
                    f"4.0 {dit.get('id')} 在离线/零在线核验模式下不得定级 s1（优先跟进）："
                    "全快照/未经在线核验来源不可单独支撑 s1，请降为 s2 或完成在线复核"
                )

    # M2: When manifest is provided, check per-source method eligibility
    if isinstance(manifest, dict):
        for i, sit in enumerate((d.get("sources") or {}).get("items") or []):
            if not isinstance(sit, dict):
                continue
            ent = _entry_for(sit)
            if not ent:
                continue
            meth = ent.get("method")
            if meth in ("host-summary", "search-snapshot") and sit.get("identity") == "已核实事实":
                warns.append(
                    f"sources.items[{i}]（{sit.get('id')}）manifest.method={meth!r} 不得标「已核实事实」"
                    "（仅 direct / api-response / 经核验 pdf-text-extracted 可标已核实事实）"
                )
            elif meth == "pdf-text-extracted" and not ent.get("corr_channel"):
                reviews.append(
                    f"sources.items[{i}]（{sit.get('id')}）PDF 文本提取尚未记录三通道核验（corr_channel 为空），"
                    "请在 handoff 中说明或补充直链哈希/指纹/独立来源互核"
                )
            if ent.get("tls_verified") is False:
                reviews.append(f"sources.items[{i}]（{sit.get('id')}）manifest.tls_verified=false，请确认 access_path 已留痕")
            if sit.get("tier") == "first" and ent.get("final_url") and ent.get("url"):
                h1 = (urllib.parse.urlsplit(ent["url"]).hostname or "").lower()
                h2 = (urllib.parse.urlsplit(ent["final_url"]).hostname or "").lower()
                if h1 and h2 and h1 != h2 and not (h1.endswith("." + h2) or h2.endswith("." + h1)):
                    reviews.append(f"sources.items[{i}]（{sit.get('id')}）tier=first 但重定向跨域（{h1} → {h2}），请复核主体归属")

    return _entry_for
