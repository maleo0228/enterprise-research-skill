# Enterprise Research Skill｜企业深度研究 Skill

**基于公开证据的企业研究 → 经机械校验的单文件离线交互式 HTML 报告。**

**当前版本：v2.6.1** · [English README](README.md) · [版本与更新日志](https://github.com/maleo0228/enterprise-research-skill/releases) · [MIT 协议](LICENSE)

![Python 3.8+](https://img.shields.io/badge/Python-3.8%2B%20%E4%BB%85%E6%A0%87%E5%87%86%E5%BA%93-3776ab?logo=python&logoColor=white)
![零第三方依赖](https://img.shields.io/badge/%E4%BE%9D%E8%B5%96-%E9%9B%B6%E7%AC%AC%E4%B8%89%E6%96%B9%E5%BA%93-2ea44f)
![离线 HTML](https://img.shields.io/badge/%E4%BA%A4%E4%BB%98%E7%89%A9-%E5%8D%95%E6%96%87%E4%BB%B6%E7%A6%BB%E7%BA%BF%20HTML-1a56a0)
![规范 v0.13](https://img.shields.io/badge/%E7%A0%94%E7%A9%B6%E8%A7%84%E8%8C%83-v0.13%20%E5%B7%B2%E5%86%BB%E7%BB%93-6b7280)

本仓库是一套面向 AI Agent 的标准 Skill 包与零依赖确定性校验管线，完整覆盖企业公开研究的**两个阶段**：
1. **研究段**——遵循冻结规范 [`research-discipline-spec.md`](research-discipline-spec.md)（v0.13），将公开检索、事实核验与缺口记录固化为可审计的结构化产物（`raw/`＋`raw/manifest.json`、`fact-cards.json`、`gap-list.json`、`report.json`）；
2. **渲染段**——先执行严格的契约与闭环门禁（不通过直接中止，绝不出半成品），再编译为**单个可离线打开、可导航搜索、全链路可溯源的交互式 HTML 报告**，可直接邮件/IM 原样转发。

---

## 为什么需要这个 Skill？

直接让大模型“帮我调研一家公司”几乎必然踩中四类暗坑：**编造链接或 SPA 软 404**、**把经审计年报与未审计季报/半年报混在一张表里**、**把同一篇通稿的五次转载当成“多源印证”**、以及**查不到的关键数据静默消失**。

本 Skill 不靠“请尽量准确”这类软提示词，而是用**可机械执行的硬门禁**把防线焊死：

| 常见大模型研究翻车点 | 本 Skill 的机械拦截机制 |
|---|---|
| 凭记忆推导 URL、死链或 SPA 伪 200 | 每个来源 URL 必须出自 `fact-cards.json` 并指向 `raw/` 内非空原文归档；每条来源的 ≥30 字原文 `excerpt` 由 `sync_excerpts.py` 机械同步并与 `raw/` 逐字匹配；`check_urls.py` 将 404/410 判 `SUSPECT-DEAD`、文章跳站点首页判 `SUSPECT-REDIRECT` 并阻断交付。 |
| 结论无出处或来源表有孤儿行 | **产物层双向引用闭环**：严禁在正文手写 `[E#]`，所有上标由 `sources` 数组统一生成；`render.py` 强制校验引用挂载槽位合法性，并在落盘前断言 HTML 正文 `<sup data-e>` 集合与来源表行集合完全相等。 |
| 年度数据与中期/累计期间混排 | `render.py` 同时扫描表格列头、首列及柱图类目（规范 §5.2.1），混排在 `--strict` 下直接阻断。 |
| 缺失数据静默省略或把断网写成“未披露” | `gap-list.json` 中每条未闭合缺口须精准映射到报告承载位（财务 `missing` 块、`basic_info` 标注行或正文唯一声明），渲染时通过 `--gap-list --strict` 统一把关；环境受限强制标注「环境限制不可达」。 |
| 成品网页排版错乱、手机不可读或依赖外网 | 基于冻结骨架 `skeleton.html` 与纯 Python 3.8+ 标准库生成离线单文件 HTML，经 220+ 项回归测试与 8,000 例种子化模糊测试零缺陷验证。 |

---

## 一分钟看成品样张

无需安装、无需服务器，点击即在浏览器中体验完整离线报告：

以下样张由同一套冻结规范与零依赖渲染器生成，覆盖从千亿上市集团到未上市技术初创、再到低披露中小企业的不同信息密度场景。

| 标的名称 | 企业级别与行业 | 展示的契约特性 | 在线预览 & JSON 源码 |
|---|---|---|---|
| **美的集团（Midea Group）** | 千亿级 A+H 上市集团（家电与商业及工业解决方案，2025 营收 4,564.52 亿元） | 2026-12-23 v2.4 中立视角全新研究（24 源）：2023–2025 年度表与 2026 前三季度最新报告期严格分表、分产品毛利率表、营业总收入 vs 营业收入与汇率会计口径辨析、反方证据与商誉风险并列、2 个 `missing` 块 | [在线预览](https://maleo0228.github.io/enterprise-research-skill/samples/midea-group_2026-12-23.html) · [JSON 源码](examples/midea-group_report-data.json) |
| **锦浪科技（Ginlong/Solis）** | A 股创业板上市（光伏逆变器与储能，2025 营收 69.52 亿元） | v2.4 满配升格版（2026-12-23 重归档核验，31 源）：保留 2026H1 最新报告期分表锚点，补齐 `excerpt`、`tier`、`origin_group`、`access_path` 与缺口保真门禁（URL 复核 31/31 全 OK） | [在线预览](https://maleo0228.github.io/enterprise-research-skill/samples/ginlong-solis_2026-12-23.html) · [JSON 源码](examples/ginlong-solis_report-data_v0.1.json) |
| **面壁智能（ModelBest）** | 未上市端侧大模型初创（已股改并启动 A 股辅导备案，高融资高估值） | 2026-12-23 v2.4 全新研究（24 源）：融资时间线＋分轮次表＋下载量柱状图，注册资本多时点与密度口径并列、「30 万辆目标≠已交付」纠偏、200 亿估值信源集中与反方观点、8 条 open 缺口锚定 | [在线预览](https://maleo0228.github.io/enterprise-research-skill/samples/modelbest_2026-12-23.html) · [JSON 源码](examples/modelbest_report-data.json) |
| **成都考拉悠然（Koala Youran）** | 未上市低披露中小企业（多模态大模型／世界模型） | v2.4.0 原研低披露样张（2026-12-22 锚点，32 源）：年度表＋营收柱状图、融资时间线、2 个显式 `missing` 块，低信息密度下的显式缺口标注与 §7.1 五词身份词表 | [在线预览](https://maleo0228.github.io/enterprise-research-skill/samples/kaolauyr-youran_2026-12-22.html) · [JSON 源码](examples/kaolauyr-youran_report-data_v0.1.json) |

> 数据时点说明：美的集团、锦浪科技升格版与面壁智能均于 **2026-12-23 按 v2.4.0 满配门禁**完成或重归档核验；考拉悠然为 **v2.4.0 于 2026-12-22 原研样张**。四份数据集均收录于 `examples/` 并全部纳入等价比对回归测试；内部 `gap-list.json` 与 `raw/` 底稿按仓库边界保留在研究侧，不随公开仓库发布。

---

## 快速上手

### 方式一：安装为 AI Agent Skill（推荐）

本仓库为标准 Agent Skill 包（入口文件：`SKILL.md`），克隆到对应平台的技能目录即可：

```bash
git clone https://github.com/maleo0228/enterprise-research-skill.git
```

| Agent 平台 | 技能安装目录 |
|---|---|
| **Claude Code** | `~/.claude/skills/enterprise-research-skill/` |
| **Codex** | `~/.agents/skills/enterprise-research-skill/`（或 `~/.codex/skills/`） |
| **WorkBuddy** | `~/.workbuddy/skills/enterprise-research-skill/`（用户级）或 `{workspace}/.workbuddy/skills/enterprise-research-skill/`（项目级） |
| **Kimi 及其他 Agent** | 将技能搜索路径指向本目录，或直接让 Agent 阅读 `SKILL.md` 执行 |

安装后重启或刷新 Agent，直接用自然语言触发即可：

- 「帮我深度调研一下锦浪科技，输出可溯源的离线 HTML 报告。」
- 「摸一下某公司的底，准备一份企业画像与尽调材料。」
- 「把这份现成的 `report.json` 渲染成可搜索的离线网页报告。」*（自动进入自带 JSON 受控渲染分支，保护原件且绝不伪造底稿）*

### 方式二：独立运行 CLI 校验与渲染管线

全链路仅需 **Python 3.8+ 标准库**——零 `pip install`、零前端构建步骤、除 `check_urls.py` 外全程离线。

```text
公开研究  ──▶  raw/ + fact-cards.json + gap-list.json + report.json
                    │
                    ├─ 1. sync_excerpts.py          （从事实卡片机械同步原文摘录，全有或全无）
                    ├─ 2. render.py --check-only    （秒级写作预检，提前暴露契约与闭环问题）
                    ├─ 3. check_urls.py --fact-cards --recheck  （URL 出处＋raw 匹配＋在线复核）
                    └─ 4. render.py --gap-list --strict         （缺口门禁＋生成离线 HTML）
```

```bash
# 1. 从 fact-cards.json 机械同步原文摘录至 report.json（任一缺卡则不落盘）
python renderer/sync_excerpts.py fact-cards.json report.json

# 2. 写作期秒级预检（只校验、不渲染）
python renderer/render.py report.json --check-only

# 3. 交付前出处校验与可达性复核
python renderer/check_urls.py report.json --fact-cards fact-cards.json --recheck

# 4. 单入口校验、执行缺口门禁并生成离线单文件 HTML
python renderer/render.py report.json renderer/skeleton.html report.html \
  --gap-list gap-list.json --strict
```

想直接拿仓库自带的示例数据集试跑一次渲染（仓库内 `examples/*.json` 均已含 `excerpt`；内部 `gap-list.json` 不随仓库发布，故用 `--no-gap-list` 显式跳过缺口门禁）：

```bash
python renderer/render.py examples/ginlong-solis_report-data_v0.1.json renderer/skeleton.html out.html --no-gap-list
```

---

## 报告包含什么？

产出的单文件 HTML 约 85–120 KB，不引用任何外部 CDN 或字体，固定包含五个模块：

- **1.0 企业概览**——前 8 项封闭核心基础信息（支持向后追加尽调扩展项）、业务轮廓、产业链位置、核心竞争力与护城河，以及分型财务块（`table` / `chart_bar` / `timeline` / `text` / `missing`）；
- **2.0 经营事件与信号**——展开式重点信号（事实依据 → 为什么重要 → 对关注方向的影响）与简讯式动态事件；
- **3.0 业务及技术解析**——按机制逐条拆解，“已确认”与“未确认”显式分离；
- **4.0 IT 关注方向及跟进**——按证据与时点分级的关注方向（`s1`–`s4`），含依据、要点与改变条件；
- **5.0 来源索引与证据链**——逐条编号来源表（`E1`…`En`），记录主体、时间、口径、层级、完整链接、获取日期、身份及同源归组说明。

**内置离线交互体验**：
- 响应式左侧树状导航（手机端自动折叠为单行标签，首屏直见正文）；
- 全文搜索，原生支持正文、表格与 SVG 图内文字（`<tspan>` 高亮不吞字）；
- 点击正文 `[E#]` 平滑跳转至来源表对应行并高亮，按浏览器返回键或点击来源编号格即回到原阅读位置；
- 零依赖内联 SVG 柱状图（支持负值、基于中文字宽标定防重叠、字号保底 11px）与横向时间线；
- 分模块与全文 **Markdown 导出**（图表自动附 Markdown 数据表，输出带 UTF-8 BOM）。

---

## 研究纪律与验证体系

[`research-discipline-spec.md`](research-discipline-spec.md)（冻结版 v0.10，工具中立）将研究段的可核验纪律固化为可执行规范：

- **检索动作纪律（§1）**：法人主体唯一锁定与名称映射链（给定名 → 品牌 → 域名 → 平台命名空间）；按标的类型直查对应平台；官网一跳扩散；有界线索递归；反方证据核查义务；零结果举证三要素（渠道／动作／日期）；网络降级与「环境限制不可达」终局规则（严禁标成「未披露」）。
- **来源与口径分离（§2–§6）**：严格区分来源层级（第一层／第二层）与内容身份（`已核实事实 / 来源说法 / 推断 / 观点 / 存疑`）；年度经审计主表与最新报告期分表呈现（§5.2.1）；同源转载归组计数，杜绝媒体转发虚增信源强度。
- **结构化产物与中立默认（§7、§10–§11）**：机器可读的 `fact-cards.json`（配 `raw/` 归档）与 `gap-list.json`、采集维度到契约节点的机械覆盖映射（§10），以及零用户参数下端到端执行的中立默认决策树（§11）。

`SKILL.md` 采用按阶段加载规范的方式降低上下文冗余，并通过 `<SKILL_DIR>`（只读）与 `<WORK_DIR>` 路径隔离避免污染已安装的技能目录。

---

## 目录结构

| 路径 | 内容说明 |
|---|---|
| `SKILL.md` | Skill 入口文件（两阶段工作流、路径隔离、分阶段规范加载、交付门禁与自带 JSON 受控通道） |
| `research-discipline-spec.md` | 冻结版 v0.13 研究段纪律、三格式产物、§10 采集维度表与 §10.3 中立推导基线、§11 中立默认 |
| `skill.yml` | Skill 清单、版本号与中英文触发词配置 |
| `MAINTAINING.md` | 维护者专用发版门禁、等价比对、骨架冻结规则与回归锁说明 |
| `data-contract/` | `report-data.schema.json` 与 `manifest.schema.json` —— `report.json` 及 `raw/manifest.json` 数据契约（JSON Schema draft 2020-12） |
| `templates/` | 起手占位骨架（`report-skeleton.json`、`fact-cards-skeleton.json`、含 `{gaps, coverage}` 的 `gap-list-skeleton.json`）与回归夹具 |
| `renderer/` | `render.py`（v0.17）、`rules_v26.py`、`evidence.py`、`assemble_report.py`、`sync_excerpts.py`、`check_urls.py`、`gap_lib.py`、`gap_fidelity_check.py`、冻结骨架 `skeleton.html`、`compare.py`、`test_renderer.py` 及 `fuzz_renderer.py` |
| `examples/` | 四份通过契约校验、对齐 §7.1 五词表与 §10.3 推理边界且含完整 `excerpt` 的示例数据（美的集团／锦浪科技／面壁智能／考拉悠然） |
| `samples/` | 由 `examples/` 生成的成品单文件离线 HTML 样张（含 5.0 折叠原文摘录） |
| `benchmarks/` | 版本机械段跑批基线与执行脚本 |

---

## v2.6.0 核心更新

- **内容寻址取证账本（`renderer/evidence.py`、`data-contract/manifest.schema.json`）**：落地八条不变量 I1–I8（`save` 严禁 `direct`、`wb` 原字节 SHA-256 哈希、`<domain>__<sha12>.<ext>` 文件名哈希自证、纯 POSIX 相对路径、`pdf-text-extracted` 双归档校验 `%PDF-` 原件＋提取文本双哈希、顶层 `network_mode: direct|search-only|offline` 留痕）。
- **离线/快照身份上限与 manifest 联动 `s1` 谓词（`render.py` v0.17、`rules_v26.py`）**：在 `meta.online_verification.zero_online=true` 或 `search-snapshot`/`host-summary` 模式下，`--strict` 直接禁止标「已核实事实」与定级 `s1`；`render.py` 与 `check_urls.py` 均新增 `--manifest` 联动。
- **7 类防误杀前置的严格回源阻断（`check_urls.py --strict --manifest`）**：正文流式读取上限提至 2 MiB，自动解码 JSON `\uXXXX` Unicode 转义，将二进制、验证码页、动态端点、快照 raw、短 JS 壳与超限截断归入 `UNCHECKABLE(<class>)`，仅在 `direct ∧ tls_verified ∧ 在线 200` 可核失配时升级阻断（唯一豁免：`recheck_evidence.method="page-changed"`），已在 Pilot-6 全部 33 例 `LIVE-MISMATCH` 上实现 **0 误杀回放**。
- **渠道覆盖账本与极简分片合并（`gap_lib.py`、`renderer/assemble_report.py`）**：`gap-list.json` 升级为 `{gaps, coverage}`（`--strict` 必填），由代码从 `report.json` 自动推断 `profile_inferred` 与邻近画像叠加（`required = (通用 ∪ 画像核心 ∪ 邻近叠加) − excluded`）；新增 ≤60 行纯顶层合并脚本 `assemble_report.py` 解决长 JSON 分段写需求。
- **文风补强、多语种真加权与脱敏窗口升级（`rules_v26.py`、`gap_lib.py`、`test_renderer.py`）**：补齐裸断言独立 `REVIEW:`、扩充 PATCH 词表与结构标记、同模块跨字段共现、英文 ASSERT/PATCH、最高级／前瞻／含糊改判条件、宿主工具名防泄露与 `s1` 拉丁品牌首词／官网二级域锚点；实现 CJK／日文假名／数字 = 1、拉丁 = 0.5 真加权摘录计数；`R37g` 中文脱敏窗口扩至 `2..8` 字。

---

## v2.5.2 核心更新

- **去“左右互搏”三层文风门禁与规范 v0.12（`render.py` v0.16、`research-discipline-spec.md`）**：强制校验 `points[].label` 四词枚举及 `--strict` 必填标签组合（`s1–s3` 必含 `{怎么跟进, 改变条件}`，`s4` 必含 `改变条件＋(说明|为什么值得关注)`）；作者口吻字段同段内「无归因裸采购断言 ∧ 免责补丁」共现在 `--strict` 下直接阻断；全篇作者口吻字段扫描面向供应方推进话术，并将全部软复核统一迁入独立 `REVIEW:` 前缀（与阻断级 `校验警告：` 彻底分离）。
- **`s1` 硬证据谓词、未来日期与中英加权摘录**：修复 `s1` 硬证据判定为「`已核实事实` 或 `第一层＋来源说法`」（封堵 `第一层＋存疑` 穿透，并在硬来源均未命中目标主体名／简称时输出 `REVIEW:`）；新增未来日期拦截（`≤ today+1d`、纯事件日期 `≤ anchor_date`）；三处摘录长度统一为中日韩加权计数（`CJK=1, 其他=0.5`，英文等效 ≥60 字符）；`check_urls.py` 限制仅探测 `http(s)` 协议。
- **5.0 原文摘录展开可见与骨架／全仓脱敏净身**：在 5.0 来源表口径栏原生渲染 `<details class="src-excerpt">` 折叠原文摘录（页内搜索跳至命中项自动展开、Markdown 导出行内分隔不破表）；`skeleton.html` `<title>` 中性化（6 令牌契约由 LF 归一化 SHA-256 `R20` 锁死）并移除公开仓不可运行的 `make_skeleton.py`；按 §10.3 清理 4 份公开示例与样张，并在 `test_renderer.py` 与 `.gitignore` 内置 Python 3.8 禁用 API 扫描及密钥／路径／哈希敏感词防泄密门禁。

---

## v2.5.1 核心更新

- **规范 v0.11：中立分析与方向定级基线**：新增 §10.3，覆盖单一业务问题成机制、七行逐环因果限界、产品／使用／运营／采购验收职责分离、先排除再分档的 `s4 → s1 → s2 → s3` 定级顺序、证据要求与非 IT 通用尽调缓释。
- **示例契约修复**：将美的集团与面壁智能示例中全部 16 处超出契约枚举的 `directions.items[].points[].label` 修正为四词表取值，并重新渲染对应两份 HTML 样张。

---

## v2.5.0 核心更新

- **Windows 与跨宿主编码彻底免疫（`render.py` v0.15、`check_urls.py`、`gap_lib.py` 等）**：`gap_lib.load_json()` 支持 UTF-8 BOM（`utf-8-sig`）；四个入口脚本统一将 `stdout/stderr` 重设为 UTF-8（`errors="replace"`），根除 `cp1252` 控制台 `UnicodeEncodeError`；`check_urls.fact_check()` 读取 `raw/` 按 `UTF-16 BOM → UTF-8 BOM → HTML meta charset → UTF-8 → GB18030` 多编码探测，`_norm()` 加入 NFKC 全半角归一与 Markdown 行内语法剥离；`SKILL.md` 统一改用跨平台 `python -X utf8`，无浏览器冒烟改用 `render.py --smoke <report.html>`。
- **`check_urls.py` 在线回源比对与禁网退出码统一**：200 文本响应读取前 128 KB 与 `<title>`，软 404 死页判 `SUSPECT-SOFT404`（`exit 1`）；静态正文执行 `excerpt` 在线回源比对（`content_check: MATCH / MISMATCH / UNCHECKABLE`，本阶段仅报告 `[LIVE-MISMATCH]` 不误杀）；`recheck_evidence` 附镜像 URL 时实测不可达/软 404 拒绝降级（保持 `SUSPECT-DEAD`）；`OK + OK-DEGRADED == 0` 时统一 `exit 3` 并输出 `ENV-ZERO-ONLINE-VERIFIED` 不重试指引，多域名 ≥80% 网络失败自动熔断；新增 `--offline` 供写作中途秒检底稿。
- **反“应试型偷懒”硬门禁（不设来源数配额）**：`--strict` 下① 标「已核实事实」的来源必须显式声明 `tier`；② `state=s1` 方向须至少关联 1 条 `tier=first` 或「已核实事实」来源；③ 全篇所有方向均为无来源 `s4` 时告警阻断；`gap_lib.py` 补齐 `basic_info` 缺口标记词行的反向孤儿认领检查（默认告警、`--strict` 阻断）。配套将锦浪、美的样张中两个 `s1` 方向漏挂的一手来源（年报原件）补齐。
- **回归与文档同步**：新增 `R36a–R36f` 6 条跨平台回归锁（共 208 项套件），`R11/R29b/R34` 隔离夹具补全 `tier` 字段，`MAINTAINING.md` 假设表同步；`skill.yml` 与双语 README 版本号升至 `2.5.0`。

---

## v2.4.1 核心更新

- **交付门禁封口（`render.py` v0.14，P0-1）**：封堵两处 `--strict` 放行漏洞——`sources.items[].identity` 严格对齐 §7.1 五词表（旧称 `企业事实 / 待核线索` 给迁移警告兼容 Track B 非严格渲染，`--strict` 下阻断；非法值告警并在 `--strict` 阻断）；`--strict` 全树拦截未替换「占位」模板残留及五模块必填正文空串（限定顶层模块 `lead`，不误伤 `business.outline_items[].lead` 可选空串，保护 R4 无参零警告冒烟）。`SKILL.md` Delivery 第 1 条预检收紧为 `--check-only --strict`。
- **诊断精度与单轮合并吐错（P0-2）**：`basic_info` 核心 8 项、`mechanisms` 固定 7 行、`signals.key` 固定 3 段失配报错精确到「下标＋实际值＋期望值」；结构错误退出前同轮合并暴露越位引用槽位、手写引用、固定序列失配与未知字段；`schema_key_check` 按财务块 `type` 校验专属字段并提示 `chart_note` / `timeline_note`。同时加固了 `business.chain[].label` 非字符串类型崩溃（`R34c`）并将公开样张升级为 4 席 v2.4 满配原研/升格样张。
- **回归与版本同步**：新增 `R34a / R34b / R35a / R35b / R35c` 5 条回归断言（共 202 项套件），同步 `MAINTAINING.md` 门禁表与 `skill.yml`、双语 README 版本号至 `2.4.1`。

---

## v2.4.0 核心更新

- **Agent 入口工程化与安全护栏（`SKILL.md`、`MAINTAINING.md`、`skill.yml`）**：新增 `<SKILL_DIR>`/`<WORK_DIR>` 隔离、中英口语触发词与负向排他边界、规范分阶段加载表、递归抓取预算、用户自带 JSON 的副本受控渲染通道与个人信息隐私边界；在功能大幅增强的同时 `SKILL.md` 磁盘体积仍净降约 7%（`18,436 → 17,224` 字节），维护者流程独立至 `MAINTAINING.md`。
- **机械同步原文摘录（`renderer/sync_excerpts.py`）**：按全有或全无原子语义从 `fact-cards.json` 同步 `excerpt` 至 `report.json`（任一来源缺可用卡时 `exit 1` 且不修改原文件）。
- **渲染器与门禁加固（`render.py` v0.13、`gap_lib.py`、`check_urls.py`）**：封堵未渲染引用槽位绕过并增加 HTML 正文双向 `data-e` 闭环硬断言；打通 `--gap-list` 缺口警告打印与 `--strict` 阻断；`basic_info` 缺口标记统一收口为精确 4 词（`未公开披露 / 环境限制不可达 / 未公开 / 未查到`）；`check_urls.py` 拆分纯网络失败退出码 `3` 与编造/底稿失配退出码 `1`、输入结构异常退出码 `2`。
- **规范 v0.10、示例对齐与兼容恢复**：示例与样张全面升级至 §7.1 五词表；`run-log.json`（§8.1）收窄为仅跑批基准必填；`.gitattributes` 显式锁定 `eol=lf`；修复 `test_renderer.py` 在 Python 3.8–3.11 下的语法兼容并新增 Python 3.8 AST 静态语法门禁。

更早版本（`v1.x`–`v2.3.12`）演进记录请见 [GitHub Releases](https://github.com/maleo0228/enterprise-research-skill/releases)。

---

## 范围边界、维护与路线图

- **适用范围**：本 Skill 覆盖**两个阶段**——研究段（遵循 [`research-discipline-spec.md`](research-discipline-spec.md) 产出可核验的数据集）与报告生成段（校验 `report.json` 并渲染为单文件离线 HTML 报告）。
- **公开边界说明**：本公开仓库发布研究纪律规范（v0.13）、数据契约、校验与渲染工具链、模板及成品样张；方法论背后的私有分析框架——领域机制视角、方向定级判据、厂商产品目录与内部案例库——不在公开范围内。
- **维护者须知**：修改渲染器、脚本或骨架前请先阅读 [`MAINTAINING.md`](MAINTAINING.md)，发布前须全绿通过 `python -X utf8 renderer/test_renderer.py` 与 `python -X utf8 renderer/fuzz_renderer.py`（4 种子×2,000 例零缺陷）。
- **路线图**：非 IT 制造业／消费类上市集团完整真实研究示例已落地（美的集团，见上方样张表）；后续计划补充跨国多币种主体或金融行业上市公司示例。

## 协议

[MIT](LICENSE)
