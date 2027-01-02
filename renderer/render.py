# -*- coding: utf-8 -*-
"""
渲染器 v0.18（无第三方依赖，Python 3.8+ 标准库）
用法: python -X utf8 render.py <report.json> <skeleton.html> <输出.html> [--check-only | --gap-list <file> | --no-gap-list] [--manifest <manifest.json>] [--strict]
      python -X utf8 render.py --smoke <report.html>
规则依据：data-contract/report-data.schema.json 与 research-discipline-spec.md（v0.13）
v0.18 变更（2027-01-02，v2.6.1 独立验收 P1 收口）：
- P1-1（H1 闭环）：--strict 交付强制要求填写 meta.online_verification（{ok, degraded, total, zero_online}），杜绝省略字段绕过离线身份上限；配合 check_urls.py 实测比对声明真伪
- P1-2：gap_lib.infer_profile 上市判定不再受海外注册/英文名抑制，港交所/港股/联交所/.HK 归入 cn_listed，境外注册作 overseas 叠加层
- P2-1/P2-2：rules_v26 工具名词表补入 read_url，且排除逐字 excerpt 字段避免正文技术词误报
v0.17 变更（2027-01-02，v2.6.0 证据链闭环、离线快照上限、文风补强与 coverage 账本）：
- H1/M2：支持 meta.online_verification.zero_online 与 --manifest <manifest.json>；离线/仅搜索模式及 host-summary/search-snapshot 禁止标「已核实事实」且禁止支撑 s1
- H2–H6（模块化迁入 rules_v26.py）：裸断言独立 REVIEW、扩充 PATCH 词表与结构标记、同模块跨字段共现 REVIEW、英文 ASSERT/PATCH、增补框架语（替代机会/参与空间/协同空间/可切入/分包）、最高级/前瞻/含糊改判条件 REVIEW、交付物宿主工具名泄漏扫描、s1 拉丁品牌首词与官网二级域主体锚点
- M5/M6：接通 gap_lib v2.6.0 {gaps, coverage} 账本（--strict 强制 coverage，GapInputError 退出 2，打印 profile_inferred 与 REVIEW:）与真正 CJK/假名/数字加权摘录计数
v0.16 变更（2027-01-01，v2.5.2 去左右互搏门禁、摘录可见与脱敏加固）：
- 强制校验 directions.items[].points[].label 四词枚举与非空 points；--strict 要求 s1–s3 含 {怎么跟进, 改变条件}、s4 含 改变条件+(说明|为什么值得关注)
- 三层文风门禁：作者口吻字段同段「无归因裸采购/扩容断言 ∧ 免责补丁」共现 → --strict 阻断；面向供应方框架语及软复核统一迁入独立 REVIEW: 前缀（exit 0，消除前缀疲劳）
- s1 硬证据谓词收紧为「已核实事实 ∨ (tier=first ∧ 来源说法)」，硬来源均未命中目标主体名/简称时输出 REVIEW:
- 新增未来日期与日历合法性校验（fetched/anchor_date ≤ today+1d，纯事件 time ≤ anchor_date）；共享中英加权摘录长度（英文自然语言 ≥60 字符）
- 5.0 来源表口径栏原生输出 <details class="src-excerpt"> 折叠原文摘录（搜索自动展开、MD 导出行内分隔）
v0.15 变更（2026-12-24，v2.5.0-P0 跨平台加固与反偷懒硬门禁）：
- 跨平台输出自愈：入口自动将 stdout/stderr 重设为 UTF-8（errors=replace），避免 Windows cp1252 控制台裸崩
- 新增 --smoke <report.html>：零依赖跨平台无浏览器冒烟测试（替代 Unix grep），检查残余模板令牌、
  五模块锚点、引用双向闭环与 UTF-8/LF 编码，并输出证据体检摘要（来源数/缺项数/引用数）
- --strict 下反偷懒加固：① 标「已核实事实」的来源必须显式声明 tier（first/second），防省略 tier 绕过二层警告；
  ② 4.0 方向 state=s1 必须关联 ≥1 条第一层或「已核实事实」来源；③ 全篇所有方向均为 s4 且 0 引用时警告阻断
v0.14 变更（2026-12-23，v2.4.1 交付门禁收口与诊断精度升级）：
- P0-1a 来源身份词表门禁：sources.items[].identity 不在规范 §7.1 五词表时发校验警告
  （--strict 下阻断）；历史旧称（企业事实/待核线索）给出迁移映射警告（兼容非 strict 历史渲染）
- P0-1b 模板占位与空正文门禁（仅 --strict 交付模式生效，不破 R4 夹具无参冒烟）：
  全树拦截未替换的「占位-／｜占位／^占位$」模板残留，以及核心正文字段（五模块 lead、
  value_html、td_html、text_html、basis、lead_note、机制三档位、missing.note）为空串
- P0-2a 序列不合规报错精确到「下标＋实际值＋期望值」：basic_info 核心 8 项、mechanisms
  固定 7 行、signals.key 固定 3 段失配时直接报出首个错误位置与期望字面量（如全角／）
- P0-2b 单轮合并暴露错误＋财务块按 type 专属字段自查：结构错误退出前同轮合并输出越位引用槽位、
  手写引用标记、固定序列失配与未知/错位字段，避免分批报错耗尽 3 轮修复上限；schema_key_check
  按 financial.blocks[].type 校验合法字段集并给出跨块字段建议（如 chart_note/timeline_note）
v0.13 变更（2026-12-22，v2.4.0 出处闭环加固与缺口警告接通）：
- P3 产物层引用闭环彻底封口：校验期仅允许在实际渲染引用标记的宿主槽位挂载引用源数组，
  财务块死字段 text_sources、missing 块的 caption_sources 及任意越位 sources/basis_sources
  一律显式拒绝，渲染期另加 HTML 级 data-e 双向集合相等兜底断言
- --gap-list 门禁接通 gap_lib 警告（_gw）：默认打印校验警告（gap），--strict 下阻断交付
- 输入文件不可读或非合法 JSON 时干净报错（exit 2，带路径提示），不再抛裸 FileNotFoundError
v0.12 变更（2026-11-20，v2.3.8 渲染器变更补记＋纯冒号 label 边缘修复，D-96）：
- 补记 v2.3.8 已交付但未记入本 changelog 的渲染器变更：CLI 改 argparse 显式解析
  （--check-only 写作前预检／--gap-list 交付门禁／--no-gap-list 显式跳过／两参同传
  exit 2；取值型参数消费其值，旗标与位置参数顺序无关——杜绝「过滤旗标＋按位索引」
  把参数值当位置参数打开的裸 KeyError 类缺陷）；gap 校验逻辑抽至 gap_lib.py 双入口
  复用；无参渲染 stderr 打 GAP-GATE-SKIPPED（--check-only 除外）；chain label_bold
  冒号归一化；missing 块 note 的 
→<br>；zero_result_evidence 分级校验
- 新增修复：label_bold 分支判真条件原先用原始 label，归一化后为空的纯冒号 label
  （「：」「::」）仍拼接冒号，输出孤独 <b>：</b>——判真改用归一后标签，纯冒号回落
  无标签渲染路径
- 对 v0.11 全部合法输入输出逐字节兼容（既有样例 non-bold 分支与基线不受影响；
  等价比对回归锁定；套件 158→159 项＋4 种子 fuzz 全绿）
v0.11 变更（2026-10-23，第四轮外部审计 G 系列，验证为真修复，D-95）：
- G8：business.heading 置换为真值非对象时渲染期 AttributeError 裸崩（审计方
  fuzz 种子 777/31337 共 4 用例同源此路径）——校验期拦截：heading 须为对象、
  id/title 必填（渲染期直接索引）、nav 可选须字符串；套件 3 例类型置换回归
- G3：precise 锚点（JS 串/徽章）对骨架文案隐式耦合——锚点失配时此前静默退化
  为 HTML 语境替换，JS 串 esc_js 失效（短名含引号可未转义直通）。改 fail-fast：
  锚点缺失＝骨架/渲染器版本 skew，干净报错不出半成品（冻结产物须同源交付）
- G1：sentinel 保留序列（_SENT 提升为模块级常量）与数据值域隔离——meta 三字段
  含保留序列干净拒绝，防徽章污染/精确替换错位（自伤型输入纵深防御）
- 附带修复 _dbg_md_test.js：argv 差一（读脚本自身不读骨架）＋提取正则未随
  inline(el, depth) 签名更新（第三轮 F10 判定的遗留低危项）
- 对 v0.10 及以前全部合法输入输出逐字节兼容（三样张等价比对回归锁定，套件 95→99 项）
v0.10 变更（2026-10-23，红队 M4 收尾，D-94）：
- 令牌单次扫描替换（红队 A8）：原逐次 str.replace 链中，先插入产物里的 meta 值
  会被后续 replace 二次扫描——company_name 含 {{SHORT}}、短名含 {{BODY}} 等
  "数据撞令牌"会被交叉替换、数据遭篡改。改为 re.sub 单次扫描＋sentinel 保护
  精确语境目标（JS 串/徽章），插入值一律不参与扫描，数据令牌字面量原样留产物；
  基线数据不含令牌，输出与 v0.9 逐字节一致（三样张等价比对锁定，套件 84→95 项）
- 骨架导出 JS 畸形 DOM 桩纵深防御（红队 A9，配套 node stub 测试）：inline 深度
  护栏 40（循环引用）、childNodes/children/querySelectorAll 缺省兜底、
  SVGAnimatedString 类 className、导出按钮 try/catch 不抛裸错；
  真实 DOM 路径输出与 v0.9 逐字一致
- 等价比对盲区登记（红队 A10）：compare.py 文档化六类盲区及逐项处置，
  其中锚点闭环/[E#] 行闭环/导出按钮 data-name 三项并入套件独立断言
v0.9 变更（2026-10-22，红队 M3 fuzz_renderer.py 驱动，8000 用例 4 种子，D-93）：
- 容器字段置换全面兜底：validate 逐项循环统一走 lst()（仅确认为数组才迭代），
  数值/布尔置换的容器字段不再裸崩 TypeError（fuzz 发现：dynamic/key/items/outline_items）
- 财务块 type 非字符串显式报错（原 unhashable 裸崩）；业务校验段同款加固
- 引用源编号非字符串（嵌套数组/对象置换）干净拒绝（原 re.match 裸崩）；
  引用源字段（sources/caption_sources 等）被置换成非数组/对象时显式报错（原静默漏检），
  根节点 sources 节容器除外（对象合法，按路径豁免）
- 来源表/导航 id 非字符串显式报错（原 set() 裸崩）；
  导航 id 字符集收窄为 ^[A-Za-z0-9_-]+$（属性位/锚点防脏污）
- directions.state 枚举校验（渲染期 STATE_LABEL KeyError 裸崩；数组/对象置换使
  校验 in 判重自身 unhashable，先判 str）
- sources 记录全字段字符串校验（url re.match / url_display 子串判断裸崩）；
  url2 与 url2_display 成对校验（KeyError 裸崩）；legend 数组校验
- 财务块结构校验补全：caption 非字符串（re.match 裸崩）、table 行须非空数组（r[0]
  下标裸崩）、chart_bar series/categories 须数组且序列元素须对象（迭代/下标裸崩）、
  series name/unit 字符串与 color 枚举（拼接裸崩 / COLORS KeyError，color 先判 str）、
  timeline nodes 与 text blocks 数组校验
- note_sources 宿主一致性（P3 产物层引用闭环）：table 须有 note、timeline 须有
  timeline_note、chart_bar/text/missing 不支持 note_sources——校验计为已引用而渲染
  不输出的字段一律拒绝（fuzz 发现：删 note 后 E19/E20 产物层断链）
- basic_info label 非字符串显式报错（set 判重 unhashable）
- sups()/kn_field() 纵深防御：非数组 sources 静默返回空（进程内直调 render 函数时
  绕过 main 校验的最后一道兜底）
- 对 v0.8 及以前全部合法输入输出逐字节兼容（双样张等价比对回归锁定）
v0.8 变更（2026-10-22，红队 M2 修复，D-91）：
- 结构容器类型校验（need_list：sections/rows/points 等容器字段非数组显式报错，红队 A6）
- meta 根类型校验（非对象干净拒绝）
- 图表数值有限性校验（NaN/Inf 干净拒绝，红队 A7）
- 对 v0.7 及以前全部合法输入输出逐字节兼容（双样张等价比对回归锁定）
v0.7 变更（2026-10-22，红队 M1 修复，D-88）：
- meta 令牌按语境转义（红队 A4 发现：company_name/anchor_date/search_hint 等
  原先无转义直通 HTML 文本/属性/JS 字符串三种语境）：
  JS 串语境（下载文件名/MD 导出头）用 esc_js 转义（防 </script> 突破与串内注入），
  HTML 属性语境 esc_attr，HTML 文本语境 esc
- URL scheme 大小写兼容（HTTPS:// 不再降级为纯文本；红队 A5）
- 对 v0.6 及以前全部合法输入输出逐字节兼容（双样张等价比对回归锁定）
v0.6 变更（2026-10-22，第三轮审计 6 项修复 F13/F1/F2/F3/F8，D-86，契约/测试/代码同源交付）：
- validate() 新增结构完整性自查（schema 无人执行，渲染器兜底）：渲染所需全部必填路径
  缺失时统一"校验失败"干净报错，不再裸 traceback（F3，七类场景回归锁定）
- esc_attr() 属性位转义双引号：aria-label/data-t/id/href 等属性插值防突破（F2）
- rich() 白名单 a 标签兼容单引号 href，输出统一双引号（F8）
- 命名行/扩展项校验口径与 schema v0.3 对齐（table 强制 表N｜；basic_info 核心 8 项后放行扩展）
- 对 v0.5 及以前全部合法输入输出逐字节兼容（双样张等价比对回归锁定）
v0.5 变更（2026-10-22，{{SHORT}} 全局兜净修复＋令牌残留测试，D-82/D-83）：
- v0.4 变更（2026-10-21，外部审计二次实测 N1/N2/N8 修复，D-76）：
 - directions 支持挂来源：basis_sources 与 points[].sources 渲染 [E#] 标记
 - basic_info 允许 8 项核心之后追加尽调扩展项（注册资本/信用代码等）
 - signals.dynamic 支持可选 date 字段（日期不再塞进 id）
v0.3 变更（2026-10-21，D-75）：
 - Logo 徽章短名超 2 字自适应缩字号（4 字如"词元无限"不再裁切；两字输出与 v0.1/v0.2 逐字节一致）
v0.2 变更（2026-10-21，外部审计 14 项修复，D-72）：
 - rich() 白名单真实落地（b/br/a[href http(s)]，其余标签转义；a 仅放行 https?://）
 - chart_bar 支持负值（含零线；非负数据路径与 v0.1 输出逐字节一致）
 - validate() 增补：meta 必填、块类型枚举、图表 categories 非空/数值/长度一致
 - sources.url/url2 仅 http(s) 生成链接，其余降级为纯文本
 - 结构缺失统一走"校验失败"干净报错，不再裸 traceback
"""
import json, re, sys, html, pathlib, math, difflib, os

# ---------- 基础工具 ----------
def esc(t):
    return html.escape(str(t), quote=False)

def esc_attr(t):  # 属性位转义：双引号一并转义（F2：aria-label/data-t 等属性注入防护）
    return html.escape(str(t), quote=True)

def esc_js(t):  # JS 字符串字面量转义（红队 A4：下载文件名/MD 导出头，防串内注入与 </script> 突破）
    return (str(t).replace("\\", "\\\\").replace('"', '\\"')
            .replace("\n", "\\n").replace("\r", "\\r")
            .replace("<", "\\u003c").replace(">", "\\u003e"))

def esc_href(t):  # 与基线一致：& 不转义（浏览器兼容，基线即为 raw &）
    return str(t).replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")

# 令牌替换 sentinel（v0.11 提升为模块级常量）：validate 与 main 共用，
# 数据侧拒绝含该保留序列的输入（第四轮审计 G1），替换侧检测骨架锚点失配（G3）
_SENT = "\x00G5TOK%d\x00"

def sups(sources):
    # 红队 M3 fuzz 纵深防御：validate 已保证合法输入为字符串数组；
    # 进程内直调 render 函数（绕过 main 校验）时不让非数组裸崩
    if not isinstance(sources, list):
        return ""
    return "".join(f'<sup class="src" data-e="{e}">[{e}]</sup>' for e in sources)

# 纯文本引用标记：[E9]、［E9］、（E9）、(E9, E10)、（E9／E10）
_PLAIN_CITE_RE = re.compile(r"[\[［（(]\s*E\d+(?:\s*[、,，/／;；]\s*E\d+)*\s*[\]］）)]")

_TAG_RE = re.compile(r'<(/?)(b|br|a)(?:\s+href\s*=\s*(?:"([^"]*)"|\'([^\']*)\'))?\s*(/?)>', re.I)

def rich(t):  # _html 字段白名单：仅 <b> <br> <a href="http(s)://...">（单引号 href 亦认，F8），其余标签一律转义
    s = str(t)
    out, last = [], 0
    for m in _TAG_RE.finditer(s):
        seg = s[last:m.start()]
        out.append(seg.replace("<", "&lt;").replace(">", "&gt;"))
        tag = m.group(2).lower()
        if tag == "a":
            if m.group(1):
                out.append("</a>")
            else:
                href = m.group(3) if m.group(3) is not None else (m.group(4) or "")
                out.append(f'<a href="{esc_href(href)}" target="_blank">' if re.match(r"^https?://", href, re.I) else "<a>")
        else:
            out.append(f"<{m.group(1) or ''}{tag}>")
        last = m.end()
    out.append(s[last:].replace("<", "&lt;").replace(">", "&gt;"))
    return "".join(out)

def kn_field(v):  # 机制档位：str 或 {text, sources}
    if isinstance(v, dict):
        return esc(v.get("text", "")) + sups(v.get("sources"))
    return esc(v)

STATE_LABEL = {"s1": "优先跟进", "s2": "值得研究", "s3": "持续观察", "s4": "暂缓"}
COLORS = {"blue": "#1a56a0", "orange": "#c2410c", "green": "#4d7c0f", "gray": "#6b7280"}
PAGES = [("p1", "1.0", "企业概览", "1.0企业概览"),
         ("p2", "2.0", "经营事件与信号", "2.0经营事件与信号"),
         ("p3", "3.0", "业务及技术解析", "3.0业务及技术解析"),
         ("p4", "4.0", "IT关注方向及跟进", "4.0IT关注方向及跟进"),
         ("p5", "5.0", "来源索引与证据链", "5.0来源索引与证据链")]

# ---------- 契约字段名自查（以仓库内 schema 为准，零依赖） ----------
# 渲染器按字段名取值：拼错的可选字段（caption_source、url_2、note_source……）会被静默忽略，
# 来源引用随之丢失且 --strict 也拦不住。这里只执行 schema 的 additionalProperties:false 与 required，
# 其余约束（类型/模式/条件分支）仍由下方 validate() 负责。找不到 schema（渲染器被单独拷走）时跳过。
_SCHEMA_P = pathlib.Path(__file__).resolve().parent.parent / "data-contract" / "report-data.schema.json"
_FIN_BLOCK_KEYS = {
    "table": {"type", "caption", "caption_sources", "header", "rows", "note", "note_sources"},
    "chart_bar": {"type", "caption", "caption_sources", "categories", "series", "chart_note"},
    "timeline": {"type", "caption", "caption_sources", "nodes", "timeline_note", "note_sources"},
    "text": {"type", "caption", "caption_sources", "blocks"},
    "missing": {"type", "note"},
}
_FIN_NOTE_HINT = {
    ("chart_bar", "note"): "chart_note",
    ("timeline", "note"): "timeline_note",
    ("table", "chart_note"): "note",
    ("table", "timeline_note"): "note",
    ("missing", "chart_note"): "note",
    ("missing", "timeline_note"): "note",
}
_FIN_PATH_RE = re.compile(r"^\$\.overview\.financial\.blocks\[\d+\]$")

def schema_key_check(d):
    try:
        S = json.loads(_SCHEMA_P.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    defs = S.get("definitions", {}) if isinstance(S, dict) else {}
    out = []
    def res(sch):
        for _ in range(10):
            if isinstance(sch, dict) and "$ref" in sch:
                sch = defs.get(str(sch["$ref"]).split("/")[-1], {})
        return sch if isinstance(sch, dict) else {}
    def walk(x, sch, path, depth):
        sch = res(sch)
        if depth > 40 or not sch:
            return
        if isinstance(x, dict):
            props = sch.get("properties", {}) if isinstance(sch.get("properties"), dict) else {}
            bt = x.get("type") if (_FIN_PATH_RE.match(path) and isinstance(x.get("type"), str)) else None
            allowed = _FIN_BLOCK_KEYS[bt] if bt in _FIN_BLOCK_KEYS else set(props)
            if sch.get("additionalProperties") is False:
                for k in x:
                    if k not in allowed:
                        if bt in _FIN_BLOCK_KEYS and k in props:
                            hint = _FIN_NOTE_HINT.get((bt, k))
                            if not hint:
                                near = difflib.get_close_matches(str(k), sorted(allowed), n=1, cutoff=0.5)
                                hint = near[0] if near else None
                            out.append(f"未知字段 {path}.{k}（财务块 type={bt} 不支持此字段，内容会被忽略"
                                       + (f"；是否应为 {hint}" if hint else "") + "）")
                        else:
                            near = difflib.get_close_matches(str(k), sorted(allowed), n=1, cutoff=0.6)
                            out.append(f"未知字段 {path}.{k}（契约无此字段，内容会被忽略"
                                       + (f"；是否应为 {near[0]}" if near else "") + "）")
            for k in sch.get("required", []) if isinstance(sch.get("required"), list) else []:
                if k not in x:
                    out.append(f"缺少契约必填字段 {path}.{k}")
            for k, v in x.items():
                if k in props:
                    walk(v, props[k], f"{path}.{k}", depth + 1)
        elif isinstance(x, list) and isinstance(sch.get("items"), dict):
            for i, v in enumerate(x):
                walk(v, sch["items"], f"{path}[{i}]", depth + 1)
    walk(d, S, "$", 0)
    return out

# ---------- 业务校验（不过即失败，不出 HTML） ----------
WARNS = []    # 非阻断的契约警告（--strict 时升级为校验失败）
REVIEWS = []  # 独立软复核提示（--strict 下亦保持非阻断，输出 REVIEW: 前缀，消除前缀疲劳）

_ALLOWED_PT_LABELS = ("为什么值得关注", "怎么跟进", "说明", "改变条件")
_ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_SKIP_TIME_WORDS = ("读取", "快照", "归档", "复核")
_PURE_TIME_RE = re.compile(r"^(\d{4})(?:-(\d{2})(?:-(\d{2}))?)?$")
_ATTR_MARKER_RE = re.compile(
    r"据[^。！？!?；;\n]{0,28}(?:称|报道|公告|披露|表示|口径|显示|统计)"
    r"|(?:年报|半年报|季报|招股书|募集说明书|问询回复|结果公告|公示|公告)(?:披露|显示|称|明确|记载|确认)"
)
_BARE_ASSERT_RE = re.compile(
    r"扩容需求真实存在|窗口(?:已)?开放|进入可跟进窗口|已锁定采购|必然采购"
    r"|(?:预计|必将|即将|下季度|半年内)[^。！？!?；;\n]{0,22}(?:启动|落地|招标|采购|扩容)"
)
_PATCH_DISCLAIMER_RE = re.compile(
    r"不代表(?:公司|企业|本次)?(?:已|实际|真实)?采购"
    r"|未经(?:官方|公司|公开)?(?:核实|审核|确认)"
    r"|非(?:该|本)?公司已(?:公开)?(?:披露|采购|购买|购)"
    r"|不构成(?:实际)?采购|仅为(?:行业)?(?:推测|猜测)"
)
_VENDOR_FRAME_RE = re.compile(
    r"话题(?:切入|进入)|切入点(?:是|为)|(?:^|若)从[^。！？!?；;，,\n]{1,36}切入"
    r"|可跟进窗口|窗口(?:已)?开放|分包机会|服务协同空间"
    r"|对\s*IT\s*(?:供应商|合作方|厂商|服务商)而言"
    r"|(?:升级为|转为|列为|形成|锁定)机会假设|破冰|销售话术|推动签单"
)
_QUOTED_SPEECH_RE = re.compile(
    r"(?:称|表示|指出|写道|披露|记载|宣称|自述|原文)[：:，,\s]*[“「\"][^”」\"]{1,120}[”」\"]"
)
_NEG_GUARD_RE = re.compile(r"不得|禁止|切勿|严禁|不宜")
_CONFIRMED_SPEC_RE = re.compile(r"预计|或许|推测|有望|或将")


def _parse_iso_date(s):
    import datetime
    if not isinstance(s, str) or not _ISO_DATE_RE.match(s):
        return None
    try:
        y, m, d = (int(x) for x in s.split("-"))
        return datetime.date(y, m, d)
    except ValueError:
        return None


def _clean_prose_text(val):
    import unicodedata
    s = re.sub(r"<br\s*/?>", "。", val, flags=re.I)
    s = re.sub(r"</?(?:b|a)(?:\s+[^>]*)?>", "", s, flags=re.I)
    return unicodedata.normalize("NFKC", html.unescape(s))


def validate(d, strict=False, manifest=None):
    import datetime
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from gap_lib import excerpt_length_ok

    errs = []
    warns = []
    reviews = []  # 独立 REVIEW: 复核提示：--strict 下也不升级为失败

    # ---- 结构完整性自查（F3，2026-10-22 第三轮审计）----
    # schema 无人执行，渲染器兜底自检全部直接索引路径；结构缺失统一"校验失败"干净报错，不裸 traceback。
    def need(cond, msg):
        if not cond:
            errs.append(msg)
    def isd(x): return isinstance(x, dict)
    def isl(x): return isinstance(x, list)
    def iss(x): return isinstance(x, str)
    def req_item(obj, keys, loc):
        if not isd(obj):
            errs.append(f"{loc} 须为对象")
            return
        for k in keys:
            if k not in obj:
                errs.append(f"{loc} 缺字段 {k}")

    def req_kn(obj, key, loc):
        """机制档位字段：仅允许字符串或 {text, sources?} 对象（对齐 schema）。
        fuzz seed 777 实证：深度嵌套数组会被引用扫描计入、但渲染端不输出，
        造成"来源存在却未被引用"的孤儿行，必须在校验期干净拒绝。"""
        if not isd(obj) or key not in obj:
            return
        v = obj[key]
        if iss(v):
            return
        if isd(v):
            if not iss(v.get("text")):
                errs.append(f"{loc}.{key}.text 缺失或非字符串")
            return
        errs.append(f"{loc}.{key} 须为字符串或对象")

    def need_list(obj, key, loc):
        # 容器字段存在但类型非数组（红队 A6 结构破坏）：显式报错，防渲染期裸崩
        if isd(obj) and key in obj and not isl(obj[key]):
            errs.append(f"{loc}.{key} 须为数组")
            return False
        return True

    def lst(x):
        # 仅当确认为数组时才迭代（红队 M3 fuzz 发现：容器字段被置换成数值/布尔时
        # "x.get(k) or []" 仍会对真值非数组迭代，裸崩 TypeError）
        return x if isinstance(x, list) else []

    need(isd(d), "根节点须为 JSON 对象")
    if errs:
        raise SystemExit("校验失败：\n" + "\n".join(" - " + e for e in errs))
    ov, sg, mc, dr, so = (d.get(k) for k in ("overview", "signals", "mechanisms", "directions", "sources"))
    need(isd(d.get("meta")), "meta 缺失或非对象")
    need(isd(ov), "overview 缺失或非对象")
    need(isd(sg), "signals 缺失或非对象")
    need(isd(mc), "mechanisms 缺失或非对象")
    need(isd(dr), "directions 缺失或非对象")
    need(isd(so), "sources 缺失或非对象")
    bu = fi = None
    if isd(ov):
        need(iss(ov.get("lead")), "overview.lead 缺失或非字符串")
        need(isl(ov.get("basic_info")), "overview.basic_info 缺失或非数组")
        need(isd(ov.get("business")), "overview.business 缺失或非对象")
        need(isd(ov.get("financial")), "overview.financial 缺失或非对象")
        bu, fi = ov.get("business"), ov.get("financial")
    if isd(bu):
        need(iss(bu.get("outline_title")), "overview.business.outline_title 缺失或非字符串")
        need(iss(bu.get("strengths_title")), "overview.business.strengths_title 缺失或非字符串")
        for k in ("outline_items", "chain", "strength_items", "moat"):
            need(isl(bu.get(k)), f"overview.business.{k} 缺失或非数组")
        # 第四轮审计 G8：heading 置换为真值非对象时渲染期 bh.get AttributeError 裸崩
        #（fuzz 种子 777/31337 共 4 用例同源此路径）；存在时须为对象，
        # id/title 渲染期直接索引故必填，nav 可选但须字符串
        if "heading" in bu and bu.get("heading") is not None and not isd(bu["heading"]):
            errs.append(f"overview.business.heading 须为对象：{bu['heading']!r}")
        if isd(bu.get("heading")):
            req_item(bu["heading"], ("id", "title"), "overview.business.heading")
            if "nav" in bu["heading"] and not iss(bu["heading"]["nav"]):
                errs.append("overview.business.heading.nav 非字符串")
    if isd(fi):
        need(iss(fi.get("lead_note")), "overview.financial.lead_note 缺失或非字符串")
        need(isl(fi.get("blocks")), "overview.financial.blocks 缺失或非数组")
    if isd(sg):
        need(iss(sg.get("lead")), "signals.lead 缺失或非字符串")
        need(iss(sg.get("dynamic_title")), "signals.dynamic_title 缺失或非字符串")
        need(isl(sg.get("key")), "signals.key 缺失或非数组")
        need(isl(sg.get("dynamic")), "signals.dynamic 缺失或非数组")
    if isd(mc):
        need(iss(mc.get("lead")), "mechanisms.lead 缺失或非字符串")
        need(isl(mc.get("items")), "mechanisms.items 缺失或非数组")
    if isd(dr):
        need(iss(dr.get("lead")), "directions.lead 缺失或非字符串")
        need(isl(dr.get("items")), "directions.items 缺失或非数组")
    if isd(so):
        need(iss(so.get("lead")), "sources.lead 缺失或非字符串")
        need(iss(so.get("homology_note")), "sources.homology_note 缺失或非字符串")
        need(isl(so.get("items")), "sources.items 缺失或非数组")
    # 逐项必填（渲染直接索引的字段；缺任一即干净拒绝）
    if isd(ov) and isl(ov.get("basic_info")):
        for i, it in enumerate(ov["basic_info"]):
            req_item(it, ("label", "value_html", "sources"), f"basic_info[{i}]")
    if isd(bu):
        for k in ("outline_items", "strength_items"):
            for i, it in enumerate(lst(bu.get(k))):
                req_item(it, ("text_html", "sources"), f"business.{k}[{i}]")
        for i, it in enumerate(lst(bu.get("chain"))):
            req_item(it, ("label", "label_bold", "text_html", "sources"), f"business.chain[{i}]")
            # 红队 M3 fuzz（seed 1 case 295，锦浪升格样张基料）：label 置换为布尔时
            # render_p1 的 (it["label"] or "").rstrip("：:") 裸崩 AttributeError，校验期拦截
            if isd(it) and "label" in it and not iss(it["label"]):
                errs.append(f"business.chain[{i}].label 非字符串")
        for i, it in enumerate(lst(bu.get("moat"))):
            req_item(it, ("label", "text_html", "sources"), f"business.moat[{i}]")
    if isd(sg):
        for i, s in enumerate(lst(sg.get("key"))):
            req_item(s, ("id", "nav", "title", "sections"), f"signals.key[{i}]")
            if isd(s) and need_list(s, "sections", f"signals.key[{i}]"):
                for j, sec in enumerate(lst(s.get("sections"))):
                    req_item(sec, ("label", "text_html", "sources"), f"signals.key[{i}].sections[{j}]")
        for i, it in enumerate(lst(sg.get("dynamic"))):
            req_item(it, ("id", "text_html", "sources"), f"signals.dynamic[{i}]")
    if isd(mc):
        for i, m in enumerate(lst(mc.get("items"))):
            req_item(m, ("id", "nav", "title", "rows", "confirmed", "unconfirmed", "evidence"), f"mechanisms.items[{i}]")
            if isd(m):
                for kn in ("confirmed", "unconfirmed", "evidence"):
                    req_kn(m, kn, f"mechanisms.items[{i}]")
            if isd(m) and need_list(m, "rows", f"mechanisms.items[{i}]"):
                for j, r in enumerate(lst(m.get("rows"))):
                    req_item(r, ("th", "td_html", "sources"), f"mechanisms.items[{i}].rows[{j}]")
    if isd(dr):
        for i, it in enumerate(lst(dr.get("items"))):
            req_item(it, ("id", "state", "title", "basis", "points"), f"directions.items[{i}]")
            # 红队 M3 fuzz：state 非法值会在渲染期 KeyError 裸崩（STATE_LABEL 映射），校验期拦截；
            # 注意必须先判 str——数组/对象置换会使 "in" 集合判重自身 unhashable 裸崩
            st = it.get("state") if isd(it) else None
            if isd(it) and (not isinstance(st, str) or st not in STATE_LABEL):
                errs.append(f"directions.items[{i}].state 非法：{st!r}（合法：{'/'.join(STATE_LABEL)}）")
            if isd(it) and need_list(it, "points", f"directions.items[{i}]"):
                pts_raw = lst(it.get("points"))
                if not pts_raw:
                    errs.append(f"directions.items[{i}].points 不能为空")
                for j, p in enumerate(pts_raw):
                    req_item(p, ("label", "text_html"), f"directions.items[{i}].points[{j}]")
                    if isd(p) and "label" in p:
                        plab = p.get("label")
                        if not iss(plab) or plab not in _ALLOWED_PT_LABELS:
                            errs.append(f"directions.items[{i}].points[{j}].label {plab!r} 不在契约四词内"
                                        f"（允许：{'/'.join(_ALLOWED_PT_LABELS)}）")
    if isd(so):
        # 红队 M3 fuzz：legend 被置换成标量时渲染期 TypeError 裸崩
        if "legend" in so and not isl(so["legend"]):
            errs.append("sources.legend 须为数组")
        if isl(so.get("items")):
            # 红队 M3 fuzz：渲染期对 url 做 re.match、对 url_display 做 "…" in 判断，
            # 字段被置换成数值/布尔/对象时裸崩——校验期要求来源记录全字段为字符串
            for i, it in enumerate(so.get("items") or []):
                req_item(it, ("id", "entity", "time", "caliber", "source", "url", "url_display", "fetched", "identity"),
                         f"sources.items[{i}]")
                if isd(it):
                    for k in ("id", "entity", "time", "caliber", "source", "url", "url_display", "fetched", "identity"):
                        if k in it and not iss(it[k]):
                            errs.append(f"sources.items[{i}].{k} 非字符串")
                # 红队 M3 fuzz：url2 存在而 url2_display 缺失时渲染期 KeyError 裸崩
                if isd(it) and it.get("url2") and "url2_display" not in it:
                    errs.append(f"sources.items[{i}] 缺字段 url2_display")
                # 红队 M3 fuzz：url2/url2_display 被置换成数值/数组时渲染期 re.match 裸崩（与必填字段一致要求字符串）
                if isd(it):
                    for k in ("url2", "url2_display"):
                        if k in it and not iss(it[k]):
                            errs.append(f"sources.items[{i}].{k} 非字符串")
    if isd(fi) and isl(fi.get("blocks")):
        REQ = {"table": ("caption", "header", "rows"),
               "chart_bar": ("caption", "categories", "series"),
               "timeline": ("caption", "nodes"),
               "text": ("caption", "blocks"),
               "missing": ("note",)}
        for i, b in enumerate(fi["blocks"]):
            if not isd(b) or "type" not in b:
                errs.append(f"财务块#{i} 缺字段 type")
                continue
            bt = b["type"]
            if not iss(bt):
                errs.append(f"财务块#{i} type 非字符串")
                continue
            if bt not in REQ:
                continue  # 未知类型由业务校验段报"未知块类型"
            for k in REQ[bt]:
                if k not in b:
                    errs.append(f"财务块#{i}({bt}) 缺字段 {k}")
            if bt == "chart_bar":
                for j, sr in enumerate(lst(b.get("series"))):
                    req_item(sr, ("name", "values"), f"财务块#{i}.series[{j}]")
            if bt == "timeline":
                for j, nd in enumerate(lst(b.get("nodes"))):
                    req_item(nd, ("value", "date", "who", "sources"), f"财务块#{i}.nodes[{j}]")
            if bt == "text":
                for j, blk in enumerate(lst(b.get("blocks"))):
                    req_item(blk, ("text_html", "sources"), f"财务块#{i}.blocks[{j}]")
    SRC_KEYS = ("sources", "caption_sources", "note_sources", "text_sources", "basis_sources")
    _VALID_SRC_LOC_RE = re.compile(
        r"^\$\.(?:"
        r"overview\.basic_info\[\d+\]\.sources|"
        r"overview\.business\.(?:outline_items|chain|strength_items|moat)\[\d+\]\.sources|"
        r"overview\.financial\.blocks\[\d+\]\.(?:caption_sources|note_sources)|"
        r"overview\.financial\.blocks\[\d+\]\.(?:nodes|blocks)\[\d+\]\.sources|"
        r"signals\.key\[\d+\]\.sections\[\d+\]\.sources|"
        r"signals\.dynamic\[\d+\]\.sources|"
        r"mechanisms\.items\[\d+\]\.rows\[\d+\]\.sources|"
        r"mechanisms\.items\[\d+\]\.(?:confirmed|unconfirmed|evidence)\.sources|"
        r"directions\.items\[\d+\]\.basis_sources|"
        r"directions\.items\[\d+\]\.points\[\d+\]\.sources"
        r")$"
    )
    refs = []
    def walk(o, loc):
        if isinstance(o, dict):
            for k, v in o.items():
                if k in SRC_KEYS:
                    # 红队 M3 fuzz：引用源字段被置换成对象/标量时须显式报错——
                    # 此前 else 分支递归会把引用静默漏检（对象）或让 sups() 裸崩（标量）。
                    # 唯一合法的"对象形 sources"是根节点的 sources 节容器（$.sources，含 items 等）。
                    if loc == "$" and k == "sources":
                        if isinstance(v, dict):
                            walk(v, loc + "." + k)
                        else:
                            errs.append("$.sources 须为对象")
                    elif k == "text_sources" or not _VALID_SRC_LOC_RE.match(loc + "." + k):
                        errs.append(f"{loc}.{k} 不支持挂来源（该位置不渲染引用标记，请改挂实际渲染的正文字段）")
                    elif isinstance(v, list):
                        for e in v:
                            refs.append((loc + "." + k, e))
                    else:
                        errs.append(f"{loc}.{k} 须为数组")
                else:
                    walk(v, loc + "." + k)
        elif isinstance(o, list):
            for i, v in enumerate(o):
                walk(v, f"{loc}[{i}]")

    def scan_sup(o, loc):
        if isinstance(o, dict):
            for k, v in o.items():
                if isinstance(v, str) and ("_html" in k or k in ("text", "note", "timeline_note")) and "<sup" in v:
                    errs.append(f"手写 <sup> @ {loc}.{k}")
                elif isinstance(v, str) and _PLAIN_CITE_RE.search(v):
                    # 纯文本引用标记（[E9]／（E9）／(E9、E10)）不经 sources 数组，既不进闭环校验、
                    # 也不生成可点击锚点：读者看到点不动、来源表里可能也找不到的编号
                    errs.append(f"手写纯文本引用 {_PLAIN_CITE_RE.search(v).group(0)!r} @ {loc}.{k}"
                                "（改用对应字段的 sources 数组）")
                else:
                    scan_sup(v, loc + "." + k)
        elif isinstance(o, list):
            for i, v in enumerate(o):
                scan_sup(v, f"{loc}[{i}]")

    _EXP_BI = ["公司全称", "官网", "成立时间", "注册地／经营地", "所有制／资本状态", "高管背景", "员工规模", "组织结构"]
    _EXP_MECH = ["业务任务", "业务系统", "功能需求", "负载特性", "运行方式", "对业务结果的影响", "关联的 IT 能力"]
    _EXP_SIG = ["事实依据", "为什么重要", "对关注方向的影响"]

    def _seq_diff(actual, expected, slot_fmt, min_prefix_only=False):
        for idx, (got, want) in enumerate(zip(actual, expected)):
            if got != want:
                return f"第 {idx + 1} 项（{slot_fmt.format(idx)}）实际为 {got!r}，应为 {want!r}"
        if min_prefix_only:
            if len(actual) < len(expected):
                return f"仅 {len(actual)} 项，至少需前 {len(expected)} 项（缺：{' / '.join(expected[len(actual):])}）"
        elif len(actual) != len(expected):
            return f"共 {len(actual)} 项，应为 {len(expected)} 项（期望：{' / '.join(expected)}）"
        return ""

    if errs:
        # v0.14：结构错误发生时同轮补充无副作用的树级诊断（越位引用槽位、手写引用、固定序列失配、未知/错位字段），
        # 避免分批吐错提前耗尽 SKILL.md 规定的 3 轮修复上限。
        walk(d, "$")
        scan_sup(d, "$")
        if isd(ov) and isl(ov.get("basic_info")) and all(isd(x) and iss(x.get("label")) for x in ov["basic_info"]):
            _lbls = [x["label"] for x in ov["basic_info"]]
            if _lbls[:len(_EXP_BI)] != _EXP_BI:
                errs.append("basic_info 前 8 项核心清单不合规（须按序）："
                            + _seq_diff(_lbls, _EXP_BI, "basic_info[{}].label", min_prefix_only=True))
        if isd(mc) and isl(mc.get("items")):
            for _mi, _m in enumerate(mc["items"]):
                if isd(_m) and isl(_m.get("rows")) and all(isd(r) and iss(r.get("th")) for r in _m["rows"]):
                    _ths = [r["th"] for r in _m["rows"]]
                    if _ths != _EXP_MECH:
                        _mid = _m["id"] if iss(_m.get("id")) else f"mechanisms.items[{_mi}]"
                        errs.append(f"{_mid} 七行不合规：" + _seq_diff(_ths, _EXP_MECH, "rows[{}].th"))
        if isd(sg) and isl(sg.get("key")):
            for _si, _s in enumerate(sg["key"]):
                if isd(_s) and isl(_s.get("sections")) and all(isd(x) and iss(x.get("label")) for x in _s["sections"]):
                    _sls = [x["label"] for x in _s["sections"]]
                    if _sls != _EXP_SIG:
                        _sid = _s["id"] if iss(_s.get("id")) else f"signals.key[{_si}]"
                        errs.append(f"{_sid} 三段不合规：" + _seq_diff(_sls, _EXP_SIG, "sections[{}].label"))
        for _kw in schema_key_check(d):
            if _kw.startswith("未知字段 ") and _kw not in errs:
                errs.append(_kw)
        raise SystemExit("校验失败：\n" + "\n".join(" - " + e for e in errs))

    walk(d, "$")
    declared = [it["id"] for it in d["sources"]["items"]]
    if not all(isinstance(x, str) for x in declared):
        errs.append("来源表存在非字符串编号")
        declared = [x for x in declared if isinstance(x, str)]
    dset = set(declared)
    if len(declared) != len(dset):
        errs.append("来源表存在重复编号")
    for loc, e in refs:
        # 红队 M3 fuzz：引用元素非字符串（嵌套数组/对象置换）须干净拒绝，不裸崩 re.match
        if not isinstance(e, str) or not re.match(r"^E\d+$", e) or e not in dset:
            errs.append(f"引用未声明来源 {e!r} @ {loc}")
    for e in declared:
        if e not in {x for _, x in refs if isinstance(x, str)}:
            errs.append(f"来源 {e} 从未被引用（修复：删除该来源行，或在正文相应节点的 sources 数组中补挂；写完 report.json 立即 --check-only，不要攒到交付段）")
    navs = [s["id"] for s in d["signals"]["key"]] + [m["id"] for m in d["mechanisms"]["items"]]
    bh = d["overview"]["business"].get("heading")
    if bh and bh.get("id"):
        navs.append(bh["id"])
    # 红队 M3 fuzz：导航 id 非字符串时 set() 裸崩、含空格/引号时属性位与锚点脏污，
    # 先显式报错；合法 id 仅字母/数字/连字符/下划线（基线实例 s1-biz/sig-dyn/mech1 均满足）
    if not all(isinstance(x, str) for x in navs):
        errs.append("导航 id 存在非字符串值")
    elif not all(re.match(r"^[A-Za-z0-9_-]+$", x) for x in navs):
        errs.append("导航 id 含非法字符（仅字母/数字/-/_.）")
    elif len(navs) != len(set(navs)):
        errs.append("导航 id 重复")
    meta = d.get("meta") or {}
    for k in ("company_name", "company_short", "anchor_date"):
        if not (isinstance(meta.get(k), str) and meta[k].strip()):
            errs.append(f"meta.{k} 缺失或为空")
        # 第四轮审计 G1：数据含 sentinel 保留序列会污染徽章/精确替换（自伤型，正常研究不会出现）
        elif _SENT[:6] in meta[k]:
            errs.append(f"meta.{k} 含渲染器保留序列（非法控制字符）")
    BLOCK_TYPES = {"table", "chart_bar", "timeline", "text", "missing"}
    for i, b in enumerate(d["overview"]["financial"]["blocks"]):
        t = b.get("type")
        if not isinstance(t, str) or t not in BLOCK_TYPES:
            errs.append(f"财务块#{i} 未知块类型：{t!r}（合法：{'/'.join(sorted(BLOCK_TYPES))}）")
            continue
        if t in ("table", "chart_bar", "timeline"):
            cap = b.get("caption", "")
            pat = r"^表\d+｜" if t == "table" else r"^图\d+｜"
            # 红队 M3 fuzz：caption 置换成布尔/数值时 re.match 裸崩
            if not isinstance(cap, str):
                errs.append(f"财务块#{i}({t}) 命名行非字符串：{cap!r}")
            elif not re.match(pat, cap):
                errs.append(f"财务块#{i}({t}) 命名行不合规：{cap!r}")
        # 红队 M3 fuzz：table.rows 元素置换成标量时渲染期 r[0] 下标裸崩；
        # chart_bar series.name/unit 非字符串时拼接裸崩、color 非法时 COLORS 映射 KeyError；
        # note_sources 存在但其宿主字段（note/timeline_note）缺失或该类型不渲染它时，
        # 校验计为已引用而渲染不输出，引用闭环在产物层破坏（P3）
        if t == "table":
            if not isl(b.get("header")):
                errs.append(f"财务块#{i}(table) header 须为数组")
            if not isl(b.get("rows")):
                errs.append(f"财务块#{i}(table) rows 须为数组")
            else:
                for j, row in enumerate(b["rows"]):
                    if not isl(row):
                        errs.append(f"财务块#{i}(table) 行#{j} 须为数组")
                    elif not row:
                        errs.append(f"财务块#{i}(table) 行#{j} 为空数组（渲染期 r[0] 下标裸崩）")
            if "note_sources" in b and not b.get("note"):
                errs.append(f"财务块#{i}(table) 有 note_sources 但缺 note（引用不会被渲染）")
        if t == "chart_bar":
            if "note_sources" in b:
                errs.append(f"财务块#{i}(chart_bar) 不支持 note_sources（引用不会被渲染）")
            # 红队 M3 fuzz：series/categories 被置换成对象时渲染期迭代裸崩；元素非对象时 s["values"] 下标裸崩
            if not isl(b.get("series")):
                errs.append(f"财务块#{i}(chart_bar) series 须为数组")
            elif not b["series"]:
                errs.append(f"财务块#{i}(chart_bar) series 为空（至少 1 个序列；无数据请改用 missing 块）")
            if not isl(b.get("categories")):
                errs.append(f"财务块#{i}(chart_bar) categories 须为数组")
            for j, sr in enumerate(lst(b.get("series"))):
                if not isd(sr):
                    errs.append(f"财务块#{i} 序列#{j} 须为对象")
                    continue
                if not iss(sr.get("name")):
                    errs.append(f"财务块#{i} 序列#{j} name 非字符串")
                if "unit" in sr and not iss(sr["unit"]):
                    errs.append(f"财务块#{i} 序列#{j} unit 非字符串")
                # 先判 str——数组/对象置换会使 "in" 集合判重自身 unhashable 裸崩
                if "color" in sr and (not iss(sr["color"]) or sr["color"] not in COLORS):
                    errs.append(f"财务块#{i} 序列#{j} color 非法：{sr['color']!r}")
        if t == "timeline":
            if not isl(b.get("nodes")):
                errs.append(f"财务块#{i}(timeline) nodes 须为数组")
            if "note_sources" in b and not b.get("timeline_note"):
                errs.append(f"财务块#{i}(timeline) 有 note_sources 但缺 timeline_note（引用不会被渲染）")
        if t == "text" and not isl(b.get("blocks")):
            errs.append(f"财务块#{i}(text) blocks 须为数组")
        if t in ("text", "missing") and "note_sources" in b:
            errs.append(f"财务块#{i}({t}) 不支持 note_sources（引用不会被渲染）")
        if t == "missing" and "caption_sources" in b:
            errs.append(f"财务块#{i}(missing) 不支持 caption_sources（引用不会被渲染）")
        if t != "timeline" and "nodes" in b:
            errs.append(f"财务块#{i}({t}) 不支持 nodes（仅 timeline 支持）")
        if t != "text" and "blocks" in b:
            errs.append(f"财务块#{i}({t}) 不支持子块数组 blocks（仅 text 支持）")
        if t == "chart_bar":
            cats = b.get("categories")
            if not isinstance(cats, list) or not cats:
                errs.append(f"财务块#{i}(chart_bar) categories 缺失或为空")
                cats = []
            for j, sr in enumerate(lst(b.get("series"))):
                vals = sr.get("values") if isinstance(sr, dict) else None
                if not isinstance(vals, list) or not all(isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) for v in vals):
                    errs.append(f"财务块#{i} 序列#{j} values 非有限数值数组")
                elif cats and len(vals) != len(cats):
                    errs.append(f"财务块#{i} 序列#{j} 长度({len(vals)})与 categories({len(cats)})不一致")
    scan_sup(d, "$")
    # 契约字段格式（schema 有、渲染器此前未执行；默认警告，--strict 阻断）：日期格式、获取日期不晚于锚点、URL 须 http(s)
    # ——非 http(s) URL 此前会静默降级为不可点击文本，读者无法溯源
    _DATE = _ISO_DATE_RE
    _today_cap = datetime.date.today() + datetime.timedelta(days=1)
    anchor = d["meta"].get("anchor_date") if isd(d.get("meta")) else None
    anchor_dt = _parse_iso_date(anchor) if iss(anchor) else None
    if not (iss(anchor) and anchor_dt):
        warns.append(f"meta.anchor_date 须为 YYYY-MM-DD：{anchor!r}")
        anchor = None
    elif anchor_dt > _today_cap:
        warns.append(f"meta.anchor_date {anchor} 晚于当前日期上限 {_today_cap.isoformat()}（疑似未来日期幻觉）")
    for i, it in enumerate(lst(d["sources"].get("items")) if isd(d.get("sources")) else []):
        if not isd(it):
            continue
        f = it.get("fetched")
        f_dt = _parse_iso_date(f) if iss(f) else None
        if iss(f) and not f_dt:
            warns.append(f"sources.items[{i}].fetched 须为 YYYY-MM-DD：{f!r}")
        elif f_dt and f_dt > _today_cap:
            warns.append(f"sources.items[{i}]（{it.get('id')}）fetched {f} 晚于当前日期上限 {_today_cap.isoformat()}（疑似未来日期幻觉）")
        elif f_dt and anchor_dt and f_dt > anchor_dt:
            reviews.append(f"sources.items[{i}]（{it.get('id')}）fetched {f} 晚于锚点日期 {anchor}（请确认是否为锚点后死链复核补抓）")
        tm = it.get("time")
        if iss(tm) and anchor:
            tm_s = tm.strip()
            if tm_s and not any(kw in tm_s for kw in _SKIP_TIME_WORDS):
                m_tm = _PURE_TIME_RE.match(tm_s)
                if m_tm:
                    ty, tmo, tda = m_tm.group(1), m_tm.group(2), m_tm.group(3)
                    if tda:
                        tm_dt = _parse_iso_date(f"{ty}-{tmo}-{tda}")
                        if not tm_dt:
                            warns.append(f"sources.items[{i}]（{it.get('id')}）time 日期不合法：{tm!r}")
                        elif anchor_dt and tm_dt > anchor_dt:
                            warns.append(f"sources.items[{i}]（{it.get('id')}）time {tm!r} 晚于锚点日期 {anchor}")
                    elif tmo:
                        if not (1 <= int(tmo) <= 12):
                            warns.append(f"sources.items[{i}]（{it.get('id')}）time 月份不合法：{tm!r}")
                        elif f"{ty}-{tmo}" > anchor[:7]:
                            warns.append(f"sources.items[{i}]（{it.get('id')}）time {tm!r} 晚于锚点月份 {anchor[:7]}")
                    elif ty > anchor[:4]:
                        warns.append(f"sources.items[{i}]（{it.get('id')}）time {tm!r} 晚于锚点年份 {anchor[:4]}")
        for uk in ("url", "url2"):
            u = it.get(uk)
            if uk in it and not (iss(u) and re.match(r"^https?://\S+$", u, re.I)):
                warns.append(f"sources.items[{i}].{uk} 须为完整 http(s) URL：{u!r}")
        # 身份词表检查（v0.14，规范 §7.1 五词表）：旧称给明确迁移警告（非 strict 兼容历史数据，--strict 阻断），
        # 非词表乱填值一律警告并在 --strict 下阻断。
        _IDS = {"已核实事实", "来源说法", "推断", "观点", "存疑"}
        _LEGACY_IDS = {"企业事实": "已核实事实", "待核线索": "存疑"}
        ident = it.get("identity")
        if iss(ident):
            if ident in _LEGACY_IDS:
                warns.append(f"sources.items[{i}]（{it.get('id')}）identity 使用旧称 {ident!r}："
                             f"请改用 {_LEGACY_IDS[ident]!r}（规范 §7.1）")
            elif ident not in _IDS:
                warns.append(f"sources.items[{i}]（{it.get('id')}）identity {ident!r} 不在规范 §7.1 词表："
                             "已核实事实/来源说法/推断/观点/存疑")
        # 证据强度检查（v2.3.10，schema 可选字段 tier）：标「已核实事实」却只挂第二层来源 → 警告。
        # 合法例外（媒体全文转载公告原文、官方原文经聚合站快照等）在 caliber 注明即可——不要为消警告改 identity。
        # v0.15：--strict 下标「已核实事实」必须显式声明 tier（first/second），防省略 tier 绕过二层门禁（H6）。
        if it.get("tier") == "second" and it.get("identity") == "已核实事实":
            warns.append(f"sources.items[{i}]（{it.get('id')}）标「已核实事实」但 tier=second（第二层）："
                         f"按规范 §2.1 该身份需第一层来源支撑；若为合法例外请在 caliber 注明，不要改 identity")
        elif strict and it.get("identity") == "已核实事实" and it.get("tier") not in ("first", "second"):
            warns.append(f"sources.items[{i}]（{it.get('id')}）标「已核实事实」但缺 tier（first/second）："
                         f"--strict 交付须显式标注来源层级，防绕过二层核验（规范 §2.1）")
        # 原文摘录检查（v2.3.11，schema 可选字段 excerpt）：全量来源要求 ≥30 字且不与 caliber 重复。
        # 摘录是研究段真实打开该 URL 的证据——防推导占位链接与 SPA 伪 200（200 ≠ 内容正确）。
        # 合法形态：直接引语或原文数据片段；反爬/JS 页可摘录搜索快照原文（规范 §7.2）。
        # 内容真实性由 check_urls --fact-cards 的 raw 归档子串校验兜底，此处只管存在性/长度/重复。
        ex, cal = it.get("excerpt"), it.get("caliber")
        if ex is None:
            warns.append(f"sources.items[{i}]（{it.get('id')}）缺 excerpt 原文摘录"
                         f"（去空白 ≥30 字符、英文自然语言 ≥60 字符，取自研究段真实读到的原文，规范 §7.2）")
        elif iss(ex):
            ok_ex, why_ex = excerpt_length_ok(ex)
            if not ok_ex:
                warns.append(f"sources.items[{i}]（{it.get('id')}）excerpt 过短"
                             f"（{why_ex}）：摘录须为原文片段而非一句话转述")
            if iss(cal) and ex.strip() == cal.strip():
                warns.append(f"sources.items[{i}]（{it.get('id')}）excerpt 与 caliber 重复："
                             f"摘录须为原文，不得复制转述口径")
    warns += schema_key_check(d)
    # 4.0 引用覆盖、标签组合与 s1 硬证据护栏（含 H1/M2/H4）：
    import rules_v26
    _src_by_id = {it["id"]: it for it in lst(d["sources"].get("items")) if isd(it) and iss(it.get("id"))}
    _dir_items = [it for it in lst(d["directions"].get("items")) if isd(it)]
    _entry_for = rules_v26.check_offline_and_manifest_gates(
        d, _src_by_id, _dir_items, manifest, strict, warns, reviews
    )
    _bare_s4_cnt = 0
    _c_name = d["meta"]["company_name"].strip() if isd(d.get("meta")) and iss(d["meta"].get("company_name")) else ""
    _c_short = d["meta"]["company_short"].strip() if isd(d.get("meta")) and iss(d["meta"].get("company_short")) else ""
    _bi_list = d["overview"].get("basic_info") if isd(d.get("overview")) else []
    _anchors = rules_v26.build_entity_anchors(_c_name, _c_short, _bi_list)
    _ZERO_RES_WORDS = ("检索未见", "公开渠道", "零结果", "未查到", "不可得", "未见公开")
    for idx_d, it in enumerate(_dir_items):
        pts = [p for p in lst(it.get("points")) if isd(p)]
        pt_labels = {p["label"] for p in pts if iss(p.get("label")) and p["label"] in _ALLOWED_PT_LABELS}
        st_d = it.get("state")
        if strict and pts and len(pt_labels) > 0:
            if st_d in ("s1", "s2", "s3") and not ({"怎么跟进", "改变条件"} <= pt_labels):
                warns.append(f"4.0 {it.get('id')}（{st_d}）points 须同时包含「怎么跟进」与「改变条件」"
                             f"（当前：{sorted(pt_labels)}，规范 §10.3）")
            elif st_d == "s4" and ("改变条件" not in pt_labels or not (pt_labels & {"说明", "为什么值得关注"})):
                warns.append(f"4.0 {it.get('id')}（s4）points 须包含「改变条件」及「说明／为什么值得关注」之一"
                             f"（当前：{sorted(pt_labels)}，规范 §10.3）")
        bare = sum(1 for p in pts if not p.get("sources"))
        if st_d == "s4" and not it.get("basis_sources") and bare == len(pts):
            _bare_s4_cnt += 1
            _basis_txt = it.get("basis") if iss(it.get("basis")) else ""
            _extra_s4 = ("" if any(w in _basis_txt for w in _ZERO_RES_WORDS)
                         else "；若为有证据排除型 s4 请挂 basis_sources")
            reviews.append(f"4.0 {it.get('id')}（s4）：整条未挂来源——若为零结果判定，请在 basis 写明"
                           f"渠道／动作／时间三要素（规范 §1.5）{_extra_s4}")
            continue
        if not it.get("basis_sources") or bare:
            warns.append(f"4.0 {it.get('id')}：basis {'未' if not it.get('basis_sources') else '已'}挂来源，"
                         f"{bare}/{len(pts)} 条要点未挂来源（属推断请在措辞中标明并给依据）")
        # v0.17（M2 护栏收紧）：s1 优先跟进须至少引用 1 条合格硬来源；接入 manifest 时排除 host-summary/search-snapshot 及未核 PDF
        if strict and st_d == "s1":
            _drefs = list(lst(it.get("basis_sources")))
            for _pt in pts:
                _drefs.extend(lst(_pt.get("sources")))
            _hard_srcs = []
            for r in _drefs:
                if not iss(r) or r not in _src_by_id:
                    continue
                _sobj = _src_by_id[r]
                _ident_ok = (_sobj.get("identity") == "已核实事实"
                             or (_sobj.get("tier") == "first" and _sobj.get("identity") == "来源说法"))
                if not _ident_ok:
                    continue
                if manifest is not None:
                    _ent = _entry_for(_sobj)
                    if _ent is not None:
                        _mth = _ent.get("method")
                        if _mth in ("host-summary", "search-snapshot"):
                            continue
                        if _mth == "pdf-text-extracted" and not _ent.get("corr_channel"):
                            continue
                _hard_srcs.append(_sobj)
            if not _hard_srcs:
                warns.append(f"4.0 {it.get('id')}（s1 优先跟进）未关联任何合格硬证据来源（须「已核实事实」或「第一层＋来源说法」，"
                             "且若附 manifest 则不得为 host-summary/search-snapshot/未核 PDF；tier=first 但身份为存疑/推断/观点不满足），"
                             "请补充合格硬证据或降为 s2 值得研究")
            elif _anchors:
                _ent_hit = any(
                    rules_v26.anchor_matches(
                        _anchors,
                        " ".join(str(_s.get(k) or "") for k in ("entity", "caliber", "excerpt")),
                    )
                    for _s in _hard_srcs
                )
                if not _ent_hit:
                    reviews.append(f"4.0 {it.get('id')}（s1）：支撑硬来源均未出现目标主体名/简称（{_anchors[-1]}），"
                                   "请复核是否为甲方/监管公示或误引竞争对手材料")
    if strict and _dir_items and _bare_s4_cnt == len(_dir_items):
        warns.append("4.0 全部方向均为无来源 s4（暂缓）：请至少为有事实支撑的方向挂来源，或在非零结果场景补齐研究证据")

    # 三层文风门禁＋H2/H3/H5/H6（模块化迁入 rules_v26.py）
    rules_v26.run_prose_and_leak_checks(d, _dir_items, warns, reviews)
    # 期间口径混排（R19，规则见 spec「年度与最新报告期分开展示」）：同一张表的列头或同一张图的类目里，
    # 既有完整会计年度（2025、FY2025、2025年）又有中期/累计/滚动期间（2026H1、Q3、前三季度、1–9月、TTM……），
    # 读者会把半年或九个月累计数当成全年来比——默认警告，--strict 阻断。中期数据请单列"最新报告期"表。
    _YR = re.compile(r"^(?:FY\s*)?\d{4}\s*(?:年度?|A|E)?$", re.I)
    _INT = re.compile(r"\d{4}\s*(?:H[12]|Q[1-4])|\bH[12]\b|\bQ[1-4]\b|前三季|三季|一季|半年|中报|季报"
                      r"|\d+\s*[–\-~至]\s*\d+\s*月|TTM|LTM|近四季|近\s*12\s*个月|年初至", re.I)
    fin = d["overview"].get("financial") if isd(d.get("overview")) else None
    for i, b in enumerate(lst(fin.get("blocks")) if isd(fin) else []):
        if not isd(b):
            continue
        cols = lst(b.get("header"))[1:] if b.get("type") == "table" else lst(b.get("categories")) if b.get("type") == "chart_bar" else []
        # 期间也可能排在行上（首列为 2024/2025/2026H1……），同样检查表格首列
        axes = [("列", cols)]
        if b.get("type") == "table":
            axes.append(("行", [r[0] for r in lst(b.get("rows")) if isl(r) and r]))
        for ax, cells in axes:
            cells = [c for c in cells if iss(c)]
            yr = [c for c in cells if _YR.match(re.sub(r"[（(][^）)]*[）)]", "", c).strip())]
            it = [c for c in cells if _INT.search(c)]
            if yr and it:
                warns.append(f"财务块#{i}「{b.get('caption', '')[:24]}」年度{ax} {yr[-1]!r} 与中期/累计{ax} {it[0]!r} 混排"
                             "（中期数据请单列「最新报告期（累计）」表，年度表/图只放完整年度）")
    bi = d["overview"]["basic_info"]
    labels = [x["label"] for x in bi]
    # 红队 M3 fuzz：label 被置换成数组/对象时 set() 裸崩，先显式报错
    if not all(isinstance(x, str) for x in labels):
        errs.append("basic_info 存在非字符串 label")
        labels = [x for x in labels if isinstance(x, str)]
    if labels[:len(_EXP_BI)] != _EXP_BI:
        errs.append("basic_info 前 8 项核心清单不合规（须按序）："
                    + _seq_diff(labels, _EXP_BI, "basic_info[{}].label", min_prefix_only=True))
    if len(set(labels)) != len(labels):
        errs.append("basic_info 存在重复 label")
    for m in d["mechanisms"]["items"]:
        _ths = [r["th"] for r in m["rows"]]
        if _ths != _EXP_MECH:
            errs.append(f"{m['id']} 七行不合规：" + _seq_diff(_ths, _EXP_MECH, "rows[{}].th"))
    for s in d["signals"]["key"]:
        _sls = [x["label"] for x in s["sections"]]
        if _sls != _EXP_SIG:
            errs.append(f"{s['id']} 三段不合规：" + _seq_diff(_sls, _EXP_SIG, "sections[{}].label"))
    # 空内容与模板占位门禁（v0.14）：仅 --strict（交付渲染与严格预检）检查，保护 R4 填充夹具无参零警告冒烟
    _PH = re.compile(r"占位-|[｜：]占位$|^占位$")
    _MOD_ROOTS = {"$.overview", "$.signals", "$.mechanisms", "$.directions", "$.sources"}
    _PROSE_KEYS = {"value_html", "td_html", "text_html", "basis", "lead_note"}
    _MECH_TIER_LOC_RE = re.compile(r"^\$\.mechanisms\.items\[\d+\]\.(?:confirmed|unconfirmed|evidence)$")
    def scan_ph(o, loc):
        if isinstance(o, dict):
            is_missing_blk = (o.get("type") == "missing" and loc.startswith("$.overview.financial.blocks["))
            for k, v in o.items():
                if isinstance(v, str):
                    if _PH.search(v):
                        warns.append(f"模板占位未替换 @ {loc}.{k}：{v[:30]!r}")
                    elif not v.strip():
                        if ((k == "lead" and loc in _MOD_ROOTS)
                                or k in _PROSE_KEYS
                                or (k in ("confirmed", "unconfirmed", "evidence") and loc.startswith("$.mechanisms.items["))
                                or (k == "text" and _MECH_TIER_LOC_RE.match(loc))
                                or (k == "note" and is_missing_blk)):
                            warns.append(f"必填正文为空 @ {loc}.{k}")
                else:
                    scan_ph(v, f"{loc}.{k}")
        elif isinstance(o, list):
            for idx, v in enumerate(o):
                if isinstance(v, str) and _PH.search(v):
                    warns.append(f"模板占位未替换 @ {loc}[{idx}]：{v[:30]!r}")
                else:
                    scan_ph(v, f"{loc}[{idx}]")
    if strict:
        scan_ph(d, "$")
    if strict:
        errs += warns
        warns = []
    REVIEWS[:] = reviews
    if errs:
        raise SystemExit("校验失败：\n" + "\n".join(" - " + e for e in errs))
    WARNS[:] = warns
    return warns

# ---------- body 生成 ----------
def render_financial_block(b):
    t = b["type"]
    if t == "table":
        out = [f'  <p style="margin-top:14px"><b>{esc(b["caption"])}</b>{sups(b.get("caption_sources"))}</p>',
               '  <table class="t">',
               "    <tr>" + "".join(f"<th>{esc(h)}</th>" for h in b["header"]) + "</tr>"]
        for r in b["rows"]:
            out.append("    <tr><th>" + esc(r[0]) + "</th>" + "".join(f"<td>{esc(c)}</td>" for c in r[1:]) + "</tr>")
        out.append("  </table>")
        if b.get("note"):
            out.append(f'  <p class="note">{esc(b["note"])}{sups(b.get("note_sources"))}</p>')
        return "\n".join(out)
    if t == "chart_bar":
        n = re.match(r"^图(\d+)｜", b["caption"]).group(1)
        return "\n".join([
            f'  <p style="margin-top:14px"><b>{esc(b["caption"])}</b>{sups(b.get("caption_sources"))}</p>',
            chart_scroll(chart_svg(n, b)),
            f'  <p class="note">{esc(b.get("chart_note", ""))}</p>'])
    if t == "timeline":
        nodes = []
        for nd in b["nodes"]:
            nodes.append('    <div class="tl-node"><div class="tl-dot"></div><div class="tl-card"><b>'
                         + esc(nd["value"]) + "</b>" + esc(nd["date"])
                         + f'<span class="who">{esc(nd["who"])}</span>{sups(nd["sources"])}</div></div>')
        out = [f'  <p style="margin-top:14px"><b>{esc(b["caption"])}</b>{sups(b.get("caption_sources"))}</p>',
               '  <div class="timeline">', "\n".join(nodes), "  </div>"]
        if b.get("timeline_note"):
            out.append(f'  <p class="note">{rich(b["timeline_note"])}{sups(b.get("note_sources"))}</p>')
        return "\n".join(out)
    if t == "text":
        out = [f'  <p style="margin-top:14px"><b>{esc(b["caption"])}</b>{sups(b.get("caption_sources"))}</p>']
        for blk in b["blocks"]:
            out.append(f'  <p>{rich(blk["text_html"])}{sups(blk["sources"])}</p>')
        return "\n".join(out)
    if t == "missing":
        # P1-3（v2.3.8）：note 支持「首行摘要＋\n 分隔紧凑枚举」（spec §7.3 写法约束），
        # \n 渲染为换行实现块内多行；不含 \n 的历史 note 输出逐字节不变。
        return f'  <div class="missing">{esc(b["note"]).replace(chr(10), "<br>")}</div>'
    raise ValueError("未知块类型 " + t)

# ---- 柱图布局 v2（评审补丁 0010）：先算各元素包围盒、再定坐标，结构上保证不重叠 ----
# 根因（171e1bc 及更早版本均存在）：① 图例固定画在 y≈10–20，绘图区顶 y=32 与之只隔 12px，
#   且纵轴上限只把最大值向上取整到 10 的倍数，最高柱几乎顶到 y=32，数值标签（基线 y-6、字高约 9px）
#   落进图例行；② 数值标签左对齐于柱左缘，"1695.00"约 46px 宽而每柱槽位仅 36px（柱宽 30＋间距 6），
#   多序列时标签压到相邻柱和相邻标签；③ 图例按固定 150px 步进不换行，长名称互相覆盖；
#   ④ 负值标签画在柱底下方 13px，可压到 y=222 的类目文字。
_CH_FS, _CH_LH = 12, 13          # 数值标签字号与行高（字面高度约 9px，留 4px 余量）

def _tw(s, fs):
    """文本宽度保守估计（SVG 用户坐标）。系数按 headless Chrome＋Noto Sans/Noto CJK 实测 getBBox 标定并上浮，
    Windows（微软雅黑/Segoe UI）与 macOS（苹方）字形更窄，估计值只会偏大、不会偏小。"""
    w = 0.0
    for ch in str(s):
        o = ord(ch)
        if o >= 0x2E80 or 0xFF00 <= o <= 0xFFEF:
            w += 1.15
        elif ch in ".,:;'!|ij l":
            w += 0.36
        elif ch in "-()/":
            w += 0.45
        elif ch.isdigit():
            w += 0.66
        elif ch.isupper():
            w += 0.82
        else:
            w += 0.64
    return w * fs

_CHART_MIN_PX = 11  # 屏幕上图内最小字号（CSS px），经用户确认取 11px

_CHART_BASE_W = 660  # 默认画布宽：此宽度的图在桌面版式下保持原样（≥1000px 截图逐像素不变）

def chart_scroll(svg):
    """把柱图 <svg> 包进 <div class="chart-scroll">（窄屏横向滚动）。
    按画布宽 W 与图内最小字号 fs 算出 --chart-minw = ceil(W*11/fs)：svg 被 max-width:100% 缩放后，
    渲染宽度不低于该值即可保证最小字号 ≥11px。min-width 只在单栏版式（≤920px，见骨架 CSS）生效，
    带侧栏的桌面版式不受影响（≥1000px 截图与此前逐像素一致）。W 取 0010 动态画布的 viewBox 宽。
    例外：画布被 0010 加宽（W>660，多类目/多序列）的图在桌面也会被 max-width:100% 压到 3–6px，
    这类图另带 --chart-minw-wide，所有宽度下都保底 11px、放不下就横滑；默认宽度的图不受影响。"""
    W = float(re.search(r'viewBox="0 0 ([\d.]+) ', svg).group(1))
    fs = min(float(x) for x in re.findall(r'font-size="([\d.]+)"', svg))
    minw = -(-int(W * _CHART_MIN_PX * 100) // int(fs * 100))  # 整数运算向上取整，避免浮点误差
    svg = svg.replace('style="margin:6px 0 4px; max-width:100%;"',
                      f'style="margin:6px 0 4px; max-width:100%; --chart-minw:{minw}px;'
                      + (f' --chart-minw-wide:{minw}px;' if W > _CHART_BASE_W else '') + '"', 1)
    return '<div class="chart-scroll">' + svg + '</div>'

def chart_svg(n, b):
    cats, series = b["categories"], b["series"]
    nc, ns = len(cats), len(series)
    ints = all(isinstance(v, int) for s in series for v in s["values"])
    def fmt(v):  # 计数类整数不补 .00；≥1 万加千分位（基线数据均 <1 万，文本不变）
        f = "{:,.0f}" if ints else "{:,.2f}"
        return (f if abs(v) >= 10000 else f.replace(",", "")).format(v)
    labels = [[fmt(v) for v in s["values"]] for s in series]
    maxv = max(max(s["values"]) for s in series)
    minv = min(min(s["values"]) for s in series)
    names = [s["name"] for s in series]
    aria = f"图{n} {'与'.join(names)}柱状图（{cats[0]}–{cats[-1]}）"
    # 水平：每柱槽位 ≥ 最宽数值标签＋4，标签居中于柱心 → 组内标签、相邻柱互不覆盖
    bw, x0 = 30, 70
    sw = max(36, max(_tw(t, _CH_FS) for row in labels for t in row) + 4)
    group_w = ns * sw
    catw = max(_tw(c, 12.5) for c in cats)
    need = max(group_w + 14, catw + 8)
    W = 660
    gw = max(need, min(140, (W - x0 - 20) / nc))
    W = max(W, int(x0 + gw * nc + 20 + 0.999))
    # 图例：按实际文字宽度排布，超出可用宽度自动换行
    items = [(s, esc(s["name"] + (f'（{s["unit"]}）' if s.get("unit") else "")),
              16 + _tw(s["name"] + (f'（{s["unit"]}）' if s.get("unit") else ""), 12) + 20) for s in series]
    rows, cur, cw = [], [], 0.0
    for it in items:
        if cur and x0 + cw + it[2] > W - 10:
            rows.append(cur); cur, cw = [], 0.0
        cur.append(it); cw += it[2]
    rows.append(cur)
    W = max(W, int(max(x0 + sum(i[2] for i in r) for r in rows) + 10.999))
    legend_end = 10 + 18 * len(rows)                 # 图例带底（最后一行色块底 y=legend_end-8）
    plot_top = legend_end + _CH_LH + 4               # 预留一行数值标签高度：最高柱标签必在图例带之下
    plot_h = 160
    neg = minv < 0
    base_y = plot_top + plot_h                       # 绘图区底
    cat_y = base_y + (_CH_LH + 6 if neg else 0) + 22 # 负值标签占用绘图区下方一行，类目文字再下移
    H = cat_y + 28
    # data-md：图表数据的 Markdown 表，供骨架"导出 MD"输出数值
    def _md(x):
        return str(x).replace("|", "\\|").replace("\n", " ")
    hdr = ["类目"] + [_md(s["name"] + (f'（{s["unit"]}）' if s.get("unit") else "")) for s in series]
    md_rows = ["| " + " | ".join(hdr) + " |", "|" + "---|" * len(hdr)]
    for i, c in enumerate(cats):
        md_rows.append("| " + " | ".join([_md(c)] + [labels[j][i] for j in range(ns)]) + " |")
    data_md = esc_attr("\n".join(md_rows))
    el = [f'<svg width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="{esc_attr(aria)}" data-md="{data_md}" style="margin:6px 0 4px; max-width:100%;">']
    for r_i, r in enumerate(rows):
        lx, ly = x0, 10 + 18 * r_i
        for s, txt, w in r:
            c = COLORS[s.get("color", "blue")]
            el.append(f'    <rect x="{round(lx, 1)}" y="{ly}" width="10" height="10" fill="{c}" rx="2"/>')
            el.append(f'    <text x="{round(lx + 16, 1)}" y="{ly + 9}" font-size="12" fill="#1f2733">{txt}</text>')
            lx += w
    hi = max(maxv, 0)
    lo = min(minv, 0)
    span = (hi - lo) or 1
    k = plot_h / span
    zero_y = plot_top + hi * k
    for i in range(nc):
        gx = x0 + gw * i + (gw - group_w) / 2
        for j, s in enumerate(series):
            v = s["values"][i]
            c = COLORS[s.get("color", "blue")]
            bx = gx + j * sw + (sw - bw) / 2
            cx = round(bx + bw / 2, 1)
            h = round(abs(v) * k, 1)
            if v >= 0:
                y = round(zero_y - h, 1)
                ly = int(y - 5)                      # 柱顶上方：基线距柱顶 5px，不触柱
            else:
                y = round(zero_y, 1)
                ly = int(y + h + _CH_LH + 3)         # 柱底下方一行（CJK 字体上伸部较高，留足 3px），落在预留的下方标签带内
            el.append(f'    <rect x="{round(bx, 1)}" y="{y}" width="{bw}" height="{h}" fill="{c}" rx="2"/>')
            el.append(f'    <text x="{cx}" y="{ly}" font-size="12" fill="{c}" text-anchor="middle">{labels[j][i]}</text>')
    zy = round(zero_y, 1)
    el.append(f'    <line x1="50" y1="{zy}" x2="{W - 20}" y2="{zy}" stroke="{"#1f2733" if neg else "#e3e8ef"}" stroke-width="1.5"/>')
    for i, c in enumerate(cats):
        el.append(f'    <text x="{round(x0 + gw * i + gw / 2, 1)}" y="{cat_y}" font-size="12.5" fill="#1f2733" text-anchor="middle">{esc(c)}</text>')
    el.append("  </svg>")
    return "\n".join(el)

def render_p1(d):
    o = d["overview"]; b = o["business"]
    L = ['<section class="page" id="p1">',
         '  <div class="page-title"><span class="no">1.0</span><span>企业概览</span></div>',
         f'  <div class="page-lead">{esc(o["lead"])}</div>',
         '  <h3 class="block-title" id="s1-base">基础信息</h3>',
         '  <table class="t kv">']
    for it in o["basic_info"]:
        L.append(f'    <tr><th>{esc(it["label"])}</th><td>{rich(it["value_html"])}{sups(it["sources"])}</td></tr>')
    L.append("  </table>")
    if b.get("heading"):
        h = b["heading"]
        L.append(f'  <h3 class="block-title" id="{esc_attr(h["id"])}">{esc(h["title"])}</h3>')
    if b.get("outline_heading"):
        L.append(f'  <h3 class="block-title">{esc(b["outline_heading"])}</h3>')
    if b.get("outline_title"):
        L.append(f'  <p><b>{esc(b["outline_title"])}</b></p>')
    for it in b["outline_items"]:
        L.append(f'  <p>{("<b>"+esc(it["lead"])+"</b>") if it.get("lead") else ""}{rich(it["text_html"])}{sups(it["sources"])}</p>')
    if b.get("chain_heading"):
        L.append(f'  <h3 class="block-title">{esc(b["chain_heading"])}</h3>')
    for it in b["chain"]:
        # P0-1（v2.3.8）：label_bold 分支原先无条件拼接全角冒号，label 自带冒号（分组
        # 标题模式「核心业务：」）时叠加成「：：」。改为归一化：先剥尾冒号再补恰好一个；
        # label_bold=True 但 label 为空串时回落无标签段渲染，不出孤独「：」；纯冒号
        # label（「：」「::」）归一后同样为空，v0.12 起判真条件改用归一后标签一并覆盖。
        # 非 label_bold 分支输出不动（既有样例该分支 label 自带冒号，逐字节基线保真）。
        _lab = (it["label"] or "").rstrip("：:").rstrip()
        if it["label_bold"] and _lab:
            L.append(f'  <p><b>{esc(_lab)}：</b>{rich(it["text_html"])}{sups(it["sources"])}</p>')
        elif it["label"]:
            L.append(f'  <p>{esc(it["label"])}{rich(it["text_html"])}{sups(it["sources"])}</p>')
        else:
            L.append(f'  <p>{rich(it["text_html"])}{sups(it["sources"])}</p>')
    if b.get("strengths_heading"):
        L.append(f'  <h3 class="block-title">{esc(b["strengths_heading"])}</h3>')
    if b.get("strengths_title"):
        L.append(f'  <p><b>{esc(b["strengths_title"])}</b></p>')
    for it in b["strength_items"]:
        L.append(f'  <p>{("<b>"+esc(it["lead"])+"</b>") if it.get("lead") else ""}{rich(it["text_html"])}{sups(it["sources"])}</p>')
    for it in b["moat"]:
        L.append(f'  <p><b>{esc(it["label"])}</b>{rich(it["text_html"])}{sups(it["sources"])}</p>')
    L += ['  <h3 class="block-title" id="s1-fin">财务数据</h3>',
          f'  <p class="note">{esc(o["financial"]["lead_note"])}</p>']
    for blk in o["financial"]["blocks"]:
        L.append(render_financial_block(blk))
    L.append('  <div class="export-row"><button class="export-btn" data-sec="p1" data-name="1.0企业概览" title="导出为 Markdown 文件">导出 MD</button></div>')
    L.append("</section>")
    return "\n".join(L)

def render_p2(d):
    s = d["signals"]
    L = ['<section class="page" id="p2">',
         '  <div class="page-title"><span class="no">2.0</span><span>经营事件与信号</span></div>',
         f'  <div class="page-lead">{esc(s["lead"])}</div>']
    for sig in s["key"]:
        L.append(f'  <div class="signal" id="{esc_attr(sig["id"])}">')
        L.append(f'    <h4>{esc(sig["title"])}</h4>')
        for sec in sig["sections"]:
            L.append(f'    <p><span class="lbl">{esc(sec["label"])}：</span>{rich(sec["text_html"])}{sups(sec["sources"])}</p>')
        L.append("  </div>")
    dyn_id = ' id="sig-dyn"' if s.get("dynamic_nav") else ""
    L.append(f'  <h3 class="block-title"{dyn_id}>{esc(s["dynamic_title"])}</h3>')
    L.append('  <ul class="dyn-list">')
    for it in s["dynamic"]:
        date = f'{esc(it["date"])}｜' if it.get("date") else ""
        L.append(f'    <li><b>{esc(it["id"])}</b>｜{date}{rich(it["text_html"])}{sups(it["sources"])}</li>')
    L.append("  </ul>")
    L.append('  <div class="export-row"><button class="export-btn" data-sec="p2" data-name="2.0经营事件与信号" title="导出为 Markdown 文件">导出 MD</button></div>')
    L.append("</section>")
    return "\n".join(L)

def render_p3(d):
    L = ['<section class="page" id="p3">',
         '  <div class="page-title"><span class="no">3.0</span><span>业务及技术解析</span></div>',
         f'  <div class="page-lead">{esc(d["mechanisms"]["lead"])}</div>']
    for m in d["mechanisms"]["items"]:
        L.append(f'  <div class="mech" id="{esc_attr(m["id"])}">')
        L.append(f'    <h4>{esc(m["title"])}</h4>')
        L.append('    <table class="t">')
        for r in m["rows"]:
            L.append(f'      <tr><th>{esc(r["th"])}</th><td>{rich(r["td_html"])}{sups(r["sources"])}</td></tr>')
        L.append("    </table>")
        L.append(f'    <p class="kn"><span class="k1">已确认：</span>{kn_field(m["confirmed"])}</p>')
        L.append(f'    <p class="kn"><span class="k2">未确认：</span>{kn_field(m["unconfirmed"])}</p>')
        L.append(f'    <p class="evi">{kn_field(m["evidence"])}</p>')
        L.append("  </div>")
    L.append('  <div class="export-row"><button class="export-btn" data-sec="p3" data-name="3.0业务及技术解析" title="导出为 Markdown 文件">导出 MD</button></div>')
    L.append("</section>")
    return "\n".join(L)

def render_p4(d):
    L = ['<section class="page" id="p4">',
         '  <div class="page-title"><span class="no">4.0</span><span>IT关注方向及跟进</span></div>',
         f'  <div class="page-lead">{esc(d["directions"]["lead"])}</div>']
    for it in d["directions"]["items"]:
        L.append('  <div class="dir">')
        L.append(f'    <div class="dir-head"><span class="tag {it["state"]}">{STATE_LABEL[it["state"]]}</span><h4>{esc(it["title"])}</h4></div>')
        L.append(f'    <div class="basis">{esc(it["basis"])}{sups(it.get("basis_sources"))}</div>')
        for p in it["points"]:
            L.append(f'    <p><span class="lbl">{esc(p["label"])}：</span>{rich(p["text_html"])}{sups(p.get("sources"))}</p>')
        L.append("  </div>")
    L.append('  <div class="export-row"><button class="export-btn" data-sec="p4" data-name="4.0IT关注方向及跟进" title="导出为 Markdown 文件">导出 MD</button></div>')
    L.append("</section>")
    return "\n".join(L)

def render_p5(d):
    s = d["sources"]
    L = ['<section class="page" id="p5">',
         '  <div class="page-title"><span class="no">5.0</span><span>来源索引与证据链</span></div>',
         f'  <div class="page-lead">{esc(s["lead"])}</div>',
         '  <h3 class="block-title">身份怎么读</h3>',
         '  <div class="legend">']
    for x in s.get("legend", []):
        L.append(f'    <span>{esc(x)}</span>')
    L += ["  </div>",
          '  <h3 class="block-title">来源记录（点击正文 [E#] 可跳到此表对应行）</h3>',
          '  <table class="t" id="src-table">',
          "    <tr><th>编号</th><th>主体</th><th>时间</th><th>口径</th><th>来源与层级</th><th>链接</th><th>获取日期</th><th>身份</th></tr>"]
    def src_link(url, display, title=""):
        if url and re.match(r"^https?://", url, re.I):
            return f'<a href="{esc_href(url)}" target="_blank"{title}>{esc(display)}</a>'
        return esc(display)
    for it in s["items"]:
        title = ' title="该来源链接在研究记录中不完整，溯源至网站首页"' \
            if ("…" in it["url_display"] and re.match(r"^https?://[^/?#]+/?$", it["url"])) else ""
        href = src_link(it["url"], it["url_display"], title)
        if it.get("url2"):
            href += src_link(it["url2"], it["url2_display"])
        _ex = it.get("excerpt")
        _details = ""
        if isinstance(_ex, str) and _ex.strip():
            _ex_safe = esc(_ex.strip().replace("\r\n", "\n").replace("\r", "\n"))
            _ex_safe = _ex_safe.replace("{", "&#123;").replace("}", "&#125;")
            _details = (f'<br><details class="src-excerpt"><summary>原文摘录</summary>'
                        f'<span class="ex-body">{_ex_safe}</span></details>')
        L.append(f'    <tr id="{esc_attr(it["id"])}"><td class="eid">{it["id"]}</td><td>{esc(it["entity"])}</td>'
                 f'<td>{esc(it["time"])}</td><td>{esc(it["caliber"])}{_details}</td><td>{esc(it["source"])}</td>'
                 f'<td class="url">{href}</td>'
                 f'<td>{esc(it["fetched"])}</td><td>{esc(it["identity"])}</td></tr>')
    L += ["  </table>",
          '  <h3 class="block-title">同源关系说明</h3>',
          f'  <p class="note">{esc(s["homology_note"])}</p>',
          '  <div class="export-row"><button class="export-btn" data-sec="p5" data-name="5.0来源索引与证据链" title="导出为 Markdown 文件">导出 MD</button></div>',
          "</section>"]
    return "\n".join(L)

def render_sidenav(d):
    o, s, m = d["overview"], d["signals"], d["mechanisms"]
    L = ['    <a class="grp" href="#p1" data-t="企业概览">企业概览</a>',
         '    <a class="sub" href="#s1-base" data-t="基础信息">基础信息</a>']
    bh = o["business"].get("heading")
    if bh and bh.get("nav"):
        L.append(f'    <a class="sub" href="#{esc_attr(bh["id"])}" data-t="{esc_attr(bh["nav"])}">{esc(bh["nav"])}</a>')
    L.append('    <a class="sub" href="#s1-fin" data-t="财务数据">财务数据</a>')
    L.append('    <a class="grp" href="#p2" data-t="经营事件与信号">经营事件与信号</a>')
    for sig in s["key"]:
        L.append(f'    <a class="sub" href="#{esc_attr(sig["id"])}" data-t="{esc_attr(sig["nav"])}">{esc(sig["nav"])}</a>')
    if s.get("dynamic_nav"):
        L.append(f'    <a class="sub" href="#sig-dyn" data-t="{esc_attr(s["dynamic_nav"])}">{esc(s["dynamic_nav"])}</a>')
    L.append('    <a class="grp" href="#p3" data-t="业务及技术解析">业务及技术解析</a>')
    for mech in m["items"]:
        L.append(f'    <a class="sub" href="#{esc_attr(mech["id"])}" data-t="{esc_attr(mech["nav"])}">{esc(mech["nav"])}</a>')
    L.append('    <a class="grp" href="#p4" data-t="IT关注方向及跟进">IT关注方向及跟进</a>')
    L.append('    <a class="grp" href="#p5" data-t="来源索引与证据链">来源索引与证据链</a>')
    return "\n".join(L)

# ---------- 跨平台无浏览器冒烟测试（v0.15，替代 Unix grep -n '{{'） ----------
_RENDER_TOKEN_RE = re.compile(r"\{\{(?:COMPANY_NAME|SAMPLE_VERSION|SHORT|ANCHOR_DATE|SEARCH_HINT|SIDENAV|BODY)\}\}")


def smoke_check_html(html_path):
    """跨平台 HTML 产物冒烟检查：零第三方依赖，可在 Windows/macOS/Linux 直接运行。"""
    p = pathlib.Path(html_path)
    try:
        raw = p.read_bytes()
    except OSError as e:
        print(f"render.py --smoke: 无法读取 HTML 文件 '{html_path}': {e}", file=sys.stderr)
        return 2
    try:
        txt = raw.decode("utf-8")
    except UnicodeDecodeError as e:
        print(f"render.py --smoke: 非合法 UTF-8 文件 '{html_path}': {e}", file=sys.stderr)
        return 1
    errs = []
    _crlf = raw.count(b"\r\n")
    if _crlf:
        errs.append(f"含 CRLF 换行（{_crlf} 处），应为纯 LF")
    res_toks = _RENDER_TOKEN_RE.findall(txt)
    if res_toks:
        errs.append(f"存在未替换的渲染器令牌：{sorted(set(res_toks))}")
    miss_p = [f"p{i}" for i in range(1, 6) if f'id="p{i}"' not in txt]
    if miss_p:
        errs.append(f"缺少模块容器：{miss_p}")
    sup_refs = set(re.findall(r'<sup class="src" data-e="(E\d+)"', txt))
    row_ids = set(re.findall(r'<tr id="(E\d+)">', txt))
    if not row_ids:
        errs.append("来源表无任何来源行（<tr id=\"E#\">）")
    if sup_refs != row_ids:
        errs.append(f"引用闭环失配：缺来源行={sorted(sup_refs - row_ids)}，未引用来源={sorted(row_ids - sup_refs)}")
    missing_cnt = txt.count('class="missing"')
    cite_marks = len(re.findall(r'<sup class="src" data-e="E\d+"', txt))
    if errs:
        print("SMOKE-FAIL:\n" + "\n".join(" - " + e for e in errs), file=sys.stderr)
        return 1
    print(f"SMOKE-OK: {html_path}（{len(raw)} 字节，UTF-8/LF，五模块完整，"
          f"来源 {len(row_ids)} 条，正文引用标记 {cite_marks} 处，缺项块 {missing_cnt} 个）")
    return 0


# ---------- 主流程 ----------
def main():
    for _stream in (sys.stdout, sys.stderr):
        if hasattr(_stream, "reconfigure"):
            try:
                _stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass
    # v2.3.8（P0-2/R3）：argparse 显式解析——取值型参数消费其值，旗标与位置参数
    # 顺序无关。旧「过滤旗标＋按位索引」写法会把 --gap-list 的值当位置参数打开，
    # 重演 v2.0.0 审计的裸 KeyError 类缺陷。组合矩阵（v3.5 定稿）：
    #   --check-only              只跑 validate（+--gap-list 时加 gap 校验），不渲染、不打 WARN
    #   --gap-list f              validate → gap 门禁 → 渲染；门禁失败不写文件 exit 1
    #   --no-gap-list             显式跳过，正常渲染，无 WARN
    #   --gap-list + --no-gap-list 冲突，exit 2
    #   无 gap 参数（纯渲染）      正常渲染，stderr 打 GAP-GATE-SKIPPED（--check-only 除外）
    #   --smoke <report.html>     跨平台无浏览器冒烟自检（v0.15，替代 grep）
    # 挂载点：validate 之后、渲染之前；两类错误并存时 validate 先报（其 SystemExit 在先）。
    import argparse
    ap = argparse.ArgumentParser(prog="render.py")
    ap.add_argument("in_json", nargs="?")
    ap.add_argument("skeleton", nargs="?")
    ap.add_argument("out", nargs="?")
    ap.add_argument("--strict", action="store_true")
    ap.add_argument("--check-only", action="store_true", help="只跑校验、不渲染")
    ap.add_argument("--smoke", metavar="HTML_FILE", help="跨平台无浏览器 HTML 冒烟自检（替代 grep）")
    ap.add_argument("--manifest", metavar="FILE", help="v2.6.0 raw/manifest.json：启用 s1 谓词 method 限制与离线模式硬门禁")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--gap-list", metavar="FILE")
    g.add_argument("--no-gap-list", action="store_true")
    a = ap.parse_args()
    if a.smoke:
        sys.exit(smoke_check_html(a.smoke))
    if not a.in_json:
        ap.error("请提供输入数据 <report.json>（或使用 --smoke <report.html> 做产物冒烟自检）")
    if not a.check_only and (not a.skeleton or not a.out):
        ap.error("渲染需要三个位置参数：<report.json> <skeleton.html> <out.html>"
                 "（写作前预检用 --check-only，只需 report.json）")

    try:
        with open(a.in_json, encoding="utf-8-sig") as _f:
            d = json.load(_f)
    except (OSError, ValueError) as e:
        print(f"render.py: 无法读取输入数据 '{a.in_json}': {e}\n"
              f"提示: 请传入绝对路径；当前工作目录为 {os.getcwd()}", file=sys.stderr)
        sys.exit(2)
    manifest = None
    if a.manifest:
        try:
            _mb = pathlib.Path(a.manifest).read_bytes()
            if _mb.startswith(b"\xef\xbb\xbf") or b"\r" in _mb:
                raise ValueError("manifest.json must be pure UTF-8/LF (no BOM/CRLF)")
            manifest = json.loads(_mb.decode("utf-8"))
            if not isinstance(manifest, dict) or not isinstance(manifest.get("entries"), list):
                raise ValueError("manifest.json must contain an 'entries' array")
        except (OSError, ValueError, UnicodeDecodeError) as e:
            print(f"render.py: 无法读取 manifest '{a.manifest}': {e}", file=sys.stderr)
            sys.exit(2)
    warns = validate(d, strict=a.strict, manifest=manifest)
    for w in warns:
        print(f"校验警告：{w}", file=sys.stderr)
    for rv in REVIEWS:
        print(f"REVIEW: {rv}", file=sys.stderr)

    if a.check_only:
        if a.gap_list:
            import gap_lib
            ge, gw, goks, gn = [], [], [], 0
            raw = gap_lib.load_json(a.gap_list, "gap-list", ge)
            if not ge:
                try:
                    ge, gw, goks, gn = gap_lib.run_gap_check(raw, d, strict=a.strict)
                except gap_lib.GapInputError as e:
                    print(f"校验失败（gap 输入冲突）：{e}", file=sys.stderr)
                    sys.exit(2)
            for line in goks:
                print("ok    " + line)
            cinfo = gap_lib.LAST_COVERAGE_INFO
            if cinfo:
                print(f"profile_inferred={cinfo.get('profile_inferred')} ({cinfo.get('profile_basis')})")
            for grv in gap_lib.LAST_GAP_REVIEWS:
                print(f"REVIEW: {grv}", file=sys.stderr)
            for w in gw:
                print(f"校验警告（gap）：{w}", file=sys.stderr)
            if ge or (a.strict and gw):
                reasons = ge + ([f"--strict 升级警告为失败：{w}" for w in gw] if (a.strict and gw and not ge) else [])
                print("校验失败（gap）：\n" + "\n".join(" - " + e for e in reasons), file=sys.stderr)
                sys.exit(1)
        return

    if a.gap_list:
        import gap_lib
        ge, gw = [], []
        raw = gap_lib.load_json(a.gap_list, "gap-list", ge)
        if not ge:
            try:
                ge, gw, _goks, _gn = gap_lib.run_gap_check(raw, d, strict=a.strict)
            except gap_lib.GapInputError as e:
                print(f"gap 校验失败（输入冲突）：{e}", file=sys.stderr)
                sys.exit(2)
        for grv in gap_lib.LAST_GAP_REVIEWS:
            print(f"REVIEW: {grv}", file=sys.stderr)
        for w in gw:
            print(f"校验警告（gap）：{w}", file=sys.stderr)
        if ge or (a.strict and gw):
            reasons = ge + ([f"--strict 升级警告为失败：{w}" for w in gw] if (a.strict and gw and not ge) else [])
            print("gap 校验失败（--gap-list 门禁）：\n" + "\n".join(" - " + e for e in reasons),
                  file=sys.stderr)
            sys.exit(1)
    elif not a.no_gap_list:
        print("GAP-GATE-SKIPPED: no gap gate applied (expected for batch re-render / "
              "re-validation / non-delivery use; not an error, do not rework)", file=sys.stderr)

    skel_p, out_p = a.skeleton, a.out
    data_p = a.in_json
    meta = d["meta"]
    try:
        skel = pathlib.Path(skel_p).read_text(encoding="utf-8")
    except OSError as e:
        print(f"render.py: 无法读取骨架文件 '{skel_p}': {e}", file=sys.stderr)
        sys.exit(2)
    body = "\n\n".join([render_p1(d), render_p2(d), render_p3(d), render_p4(d), render_p5(d)])
    # P3 产物层终局兜底断言：确保所有声明来源均在渲染出的 HTML 正文中实际生成 data-e
    _rendered_e = set(re.findall(r'<sup class="src" data-e="(E\d+)"', body))
    _declared_e = {it["id"] for it in d["sources"]["items"]}
    if _rendered_e != _declared_e:
        _orphan = sorted(_declared_e - _rendered_e)
        raise SystemExit("校验失败：\n - 产物层引用闭环不一致（已声明但未在 HTML 正文渲染）：" + "、".join(_orphan))
    # Logo 徽章：短名超 2 字时按行数自适应缩字号（两字输出与历史基线逐字节一致）
    short = meta["company_short"]
    lines = -(-len(short) // 2)  # 每行最多 2 字
    fs = min(20, max(9, int(40 // (1.15 * lines))))
    badge = (f'<div class="logo-badge" style="font-size:{fs}px; line-height:1.15;">{esc(short)}</div>'
             if fs < 20 else f'<div class="logo-badge">{esc(short)}</div>')
    # 红队 A4：骨架含 JS 字符串语境的令牌，先做精确替换（esc_js），其余按 HTML 语境转义
    # 红队 M4 A8：全部令牌改单次扫描替换——插入值不再参与后续扫描，数据中的
    # 令牌字面量原样留在产物（防二次替换/交叉污染，如 company_name 含 {{SHORT}}）；
    # 需特殊语境的精确替换目标（JS 串/徽章）先用 sentinel 保护，其插入值同样不参与扫描。
    # 基线数据不含令牌字面量，输出与逐次 replace 链逐字节一致（等价比对锁定）。
    precise = [("企业研究_{{SHORT}}_", "企业研究_" + esc_js(short) + "_"),
               ("企业研究报告：{{COMPANY_NAME}}", "企业研究报告：" + esc_js(meta["company_name"])),
               ("锚点日期 {{ANCHOR_DATE}}；", "锚点日期 " + esc_js(meta["anchor_date"]) + "；")]
    skel = skel.replace('<div class="logo-badge">{{SHORT}}</div>', _SENT % 0)
    for i, (tok, _) in enumerate(precise, start=1):
        skel = skel.replace(tok, _SENT % i)
    # 第四轮审计 G3：precise 锚点对骨架文案隐式耦合——锚点失配时此前静默退化为
    # HTML 语境替换，JS 串语境 esc 失效（短名含引号可未转义直通）。冻结产物原则：
    # 骨架与渲染器必须同源交付，锚点缺失＝版本 skew，干净报错不出半成品。
    miss_anchor = [_SENT % i for i in range(4) if (_SENT % i) not in skel]
    if miss_anchor:
        raise SystemExit("骨架与渲染器不匹配：精确语境锚点缺失（徽章 div/JS 串令牌），"
                         "skeleton.html 为冻结产物，改版须与渲染器同源改版并同步交付")
    mapping = {"COMPANY_NAME": esc(meta["company_name"]),
               "SAMPLE_VERSION": esc(meta.get("sample_version", "")),
               "SHORT": esc(short),
               "ANCHOR_DATE": esc(meta["anchor_date"]),
               "SEARCH_HINT": esc_attr(meta.get("search_hint", "输入关键词……")),
               "SIDENAV": render_sidenav(d),
               "BODY": body}
    out = re.sub(r"\{\{(COMPANY_NAME|SAMPLE_VERSION|SHORT|ANCHOR_DATE|SEARCH_HINT|SIDENAV|BODY)\}\}",
                 lambda mo: mapping[mo.group(1)], skel)
    out = out.replace(_SENT % 0, badge)
    for i, (_, val) in enumerate(precise, start=1):
        out = out.replace(_SENT % i, val)
    # 双臂验证工程复验缺陷 A：write_text 在 Windows 会把 \n 转成 CRLF，导致打印的
    # UTF-8 字节数与落盘字节数不一致，也破坏跨平台逐字节等价。按字节写盘固定 LF。
    pathlib.Path(out_p).write_bytes(out.encode("utf-8"))
    print(f"渲染完成：{out_p}（{len(out.encode('utf-8'))} 字节）")

if __name__ == "__main__":
    main()
