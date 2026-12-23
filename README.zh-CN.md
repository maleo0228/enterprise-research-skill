# Enterprise Research Skill｜企业深度研究 Skill

**基于公开证据的企业研究 → 单文件离线 HTML 报告。**
**当前版本：v2.4.0** ·[更新日志](https://github.com/maleo0228/enterprise-research-skill/releases) · [English README](README.md)

对指定企业做公开信息研究（按冻结规范 [`research-discipline-spec.md`](research-discipline-spec.md)），把结论整理成一个 JSON 文件，本 skill 将其变成一份**经校验、可导航、全链路可溯源的报告**——单个 HTML 文件，任何浏览器直接打开、离线可用、可原样转发。本 skill 覆盖两个阶段：研究与渲染。v2.0 是对 [v1.x（已归档）](https://github.com/maleo0228/enterprise-research-skill/releases) 的完全重写。

> **v2.4.0 新特性**——Agent 入口工程化重构、P3 引用闭环封口与门禁合一。在新增 `<SKILL_DIR>`/`<WORK_DIR>` 路径隔离、Track B 受控通道、URL 决策表与隐私护栏的前提下，`SKILL.md` 磁盘体积仍净降约 7%（18.4 KB → 17.1 KB，18,436 → 17,147 字节），并加入中英口语触发词与负向排他边界、规范分阶段加载表与递归抓取预算；维护者流程独立至 [`MAINTAINING.md`](MAINTAINING.md)。新增 `renderer/sync_excerpts.py` 机械同步事实卡片原文摘录，告别 LLM 手抄返工。渲染器 v0.13 封堵未渲染引用槽位绕过（清理死字段 `text_sources`、拒绝 `missing` 块挂 `caption_sources` 与任意越位 `sources`，增加 HTML 产物层 `data-e` 双向集合相等硬断言），并打通 `--gap-list` 缺口警告打印与 `--strict` 阻断。`gap_lib.py` 在 `basic_info:<label>` 放行「环境限制不可达」（解除规范 §1.8.8 与 §7.3 的措辞死锁）；`check_urls.py` 拆分退出码 `3`（纯网络 FAIL）与 `1`（编造嫌疑或底稿失配）；双出厂示例与成品样张同步升级至 §7.1 五词表；`test_renderer.py` 修复 Python 3.8–3.11 语法兼容并新增 Python 3.8 AST 静态语法门禁。规范 v0.10。
>
> **v2.3.12 新特性**——发布与出处门禁加固。新增 `skill.yml` 与双 README 当前版本一致性回归；事实卡片 `raw_path` 必须真实解析到 `raw/` 内（拒绝绝对路径、目录穿越、自引用与符号链接逃逸）；报告 excerpt 归一后必须与对应卡片一致。新增 `templates/fact-cards-skeleton.json`。184 项回归套件、种子化模糊零缺陷。
>
> **v2.3.11 新特性**——证据出处变为机械可验。研究纪律要求每跑留下 `fact-cards.json` 与 `raw/` 归档；每个来源 URL 必须出现在事实卡片中，每个来源须带 ≥30 字且不与 caliber 重复的原文 excerpt，并能逐字匹配卡片 raw 归档。交付前运行 `check_urls.py report.json --fact-cards fact-cards.json`。404/410 判 SUSPECT-DEAD 并计失败（真实误伤可凭结构化 recheck_evidence 三要素降 WARN，不逼迫换成更弱来源）；文章链接跳站点首页判 SUSPECT-REDIRECT 并计失败。删除 access_path 的装饰性 enum——它只记录实际路径，不承担放行功能。规范 v0.9。178 项回归套件、种子化模糊零缺陷。
>
> **v2.3.10 新特性**——URL 复核降级链与证据结构化打底。`renderer/check_urls.py --recheck` 对非 200 来源按显式降级链自动复核（浏览器 UA → 证书问题走忽略证书 → github.com 改试 api.github.com），通过者判 OK-DEGRADED 并记录 access_path 供回写来源行——在一份真实 54 来源交付物上实测：6 条交付期 FAIL 中 5 条环境误报全部机械复核通过。来源新增三个可选字段：`tier`（第一层/第二层）、`access_path`、`origin_group`；validate 对「tier=second＋已核实事实」组合给出警告（合法例外在 caliber 注明）。缺口 `text:<子串>` 承载收紧——子串 <15 字或全文多次出现即警告（对 12-07 考拉悠然产物实测零误报）。SKILL.md 坑位 5–6（gap carrier 语法；来源只收被引用项、预检在写作段跑）。规范 v0.8。170 项回归套件、种子化模糊零缺陷。
>
> **v2.3.9 新特性**——规范 v0.7 消除阅读顺序歧义：平台覆盖纪律（§1.2/§1.3——清单逐项直查、命中与未命中均留痕）是动作下限而非来源数量配额；来源清单只收命中项（§1.3 第 3 条现明示各类痕迹去向）；证据强度仍按 §3.6 以独立信源构成表述——转载媒体数不计入。未引入任何来源数量下限，未新增交付物类型。渲染器无改动（v0.12）；170 项回归套件、种子化模糊零缺陷。
>
> **v2.3.8 新特性**——契约坑位与写作前预检：SKILL.md 文档化四类高频返工坑位（basic_info 前八项顺序、年度与中期数据不混排、禁手写 [E#] 引用标记、URL 可达性失败标准处置），配套秒级预检 `python renderer/render.py <report.json> --check-only`（复用交付期同一校验器）。显式缺口门禁：交付渲染须带 `--gap-list gap-list.json`（取代目录自动探测）；非交付重渲打印自解释提示 `GAP-GATE-SKIPPED`。`templates/` 新增全占位骨架模板与 gap-list 骨架。规范 v0.6 新增 §8.1 run-log 全程计时（四段操作定义＋墙钟/动作数双单位）；`benchmarks/` 目录承载版本发布基准。零结果缺口可附结构化 `zero_result_evidence` 举证。158 项回归套件、种子化模糊零缺陷。
>
> **v2.3.7 新特性**——规范 v0.4：研究纪律规范新增 §10 采集维度表（把契约全部必填节点映射到来源分档与证据等级，由新回归 R24 机械防漂移）与 §11 中立默认决策树（零用户参数也可端到端执行至第一版，反问 ≤2 且均阻塞，不写死任何部署方专属场景默认）；§7.3 缺口清单新增机器可读 `gap-list.json` 格式与承载位置语法；新增 `renderer/gap_fidelity_check.py`，把缺口↔承载对应变成渲染前机械门禁（R23）。137 项回归套件、种子化模糊零缺陷。
>
> **v2.3.6 新特性**——两阶段定位明确化：SKILL.md、`skill.yml` 与本 README 现在 upfront 声明 skill 覆盖**研究段**（由 research-discipline-spec.md 管辖，开工前必读）与**渲染段**两个阶段，删除了与正文研究清单自相矛盾的表述——此前部分 agent 读到这些声明会误判"skill 只做渲染"。`skill.yml` 触发词扩充（"企业研究 / analyze company"等）；新增回归 R22 锁定该框架防回退。131 项回归套件、种子化模糊零缺陷。
>
> **v2.3.5 新特性**——手机阅读与校验加固：手机端侧栏精简为一行可换行的标签（375px 下侧栏高 876→292px，首屏即可见正文）；点引用 [En] 自动记录阅读位置，浏览器返回键或点来源表编号格即回原处；加宽画布柱图（8 类目×4 序列）桌面端字号保底 11px（原为 3–6px）；正文搜索命中图内文字不再吞字；拼错的字段名（如 `caption_source`）给出"是否应为"提示，不再静默丢引用；s4 零结果方向整条无来源改为 §1.5 三要素提示，`--strict` 不再误拦；年度/中期混排告警扩展到"期间排在行上"的形态；`check_urls` 新增 `--user-agent`（SEC EDGAR 403 问题解决）；锦浪示例完全对齐 §5.2.1。129 项回归套件、种子化模糊零缺陷。
>
> **v2.3.4 新特性**——财报中期数据展示规则：年度表/图只放完整会计年度（不再把 H1、前三季度列与经审计年度数据并排——一季报、半年报、三季报统一进单列的「最新报告期」表，规范 §5.2.1）；渲染器对年度列与中期列混排给出警告，`--strict` 时阻断。另有：「导出全文 MD」按钮移入边栏标题区，手机与桌面都不再压住正文。121 项回归套件、种子化模糊零缺陷。
>
> **v2.3.3 新特性**——图表正确性与可读性全面修复：柱状图不再静默丢弃超过 4 个类目的数据；数值标签、图例、坐标轴不再互相重叠（按经浏览器标定的保守字宽估计计算布局）；手机与窄窗口下表格在卡片内横向滚动、图上文字不小于可读的 11px。另有：手写引用编号被拒绝、4.0 方向逐条"未挂来源"警告、链接检查重写（默认校验 TLS、失败给原因、重定向标 WARN、GBK 安全、`--json`）、规范补充中国非上市企业来源平台、两个示例 4.0 全部挂来源、MD 导出附图表数据表。119 项回归套件、种子化模糊零缺陷。≥1000px 桌面下，不含柱状图的报告与 v2.3.1 逐像素一致；柱状图按新布局重排（画布高 250→255、标签居中、整数序列不补 .00），含图报告在图表区域不同、页面高 5px。
>
> **v2.3.1 新特性**——研究段纪律规范（[见下文](#研究纪律渲染之前的那一段-v231-新增)），以及渲染器加固：跨平台逐字节确定性输出（统一 UTF-8/LF）、测试套件 GBK 控制台环境可用、封堵一处校验缺口。**合规数据产出零变化。**

## 一分钟看懂

直接打开成品样张——无需服务器、无需安装：

- **锦浪科技（Ginlong/Solis）**——[ginlong-solis_2026-10-19.html](https://maleo0228.github.io/enterprise-research-skill/samples/ginlong-solis_2026-10-19.html)
- **鸣石投资（Mingshi）**——[mingshi-investment_2026-10-14.html](https://maleo0228.github.io/enterprise-research-skill/samples/mingshi-investment_2026-10-14.html)

然后渲染你自己的数据：

```bash
python renderer/render.py report.json renderer/skeleton.html report.html
```

这就是全部流程：一条命令，**仅需 Python 3.8+ 标准库**——零第三方依赖、零网络、零构建。

## 你会得到什么

一个自包含 HTML 报告，五个模块：

- **1.0 企业概览**——基础信息、股权与融资、完整财务数据与图表；
- **2.0 经营事件与信号**——有来源的经营事件与分级信号；
- **3.0 业务及技术解析**——按机制逐条拆解，"已确认／未确认"显式分离；
- **4.0 IT 关注方向及跟进**——按证据强度分级的 IT 方向与跟进建议；
- **5.0 来源索引与证据链**——每个关键结论可回溯到编号来源（含原始链接）。

另含：侧边导航、全文搜索、SVG 图表（支持负值）、可点击跳转来源表的 `[E#]` 锚点、按模块与全文导出 Markdown。

## 研究纪律——渲染之前的那一段（v2.3.1 新增）

报告的可信度取决于背后的研究。[`research-discipline-spec.md`](research-discipline-spec.md)——冻结版 v0.10、工具中立——定义了"规范的研究产物"长什么样，让研究记录**可核验、不再是自由散文**：

- **研究段三格式**：来源清单／事实卡片／缺口清单——每个数字挂编号来源，每个缺口声明原因与影响；
- **检索动作纪律**：先锁定准确法人人名并建立名称映射链（给定名→品牌→域名→平台命名空间）；按标的类型平台直查；官网一跳扩散；从平台页线索递归；公司自述主张先找反方复核；不作无据否定——零结果须留举证三要素（渠道／动作／日期）；公司口径与第三方实测并排呈现、口径标注；
- **交付前自检清单**（规范 §8）。

`SKILL.md` 载有同一套纪律的 11 点浓缩清单。本 skill 覆盖研究段本身：规范是内置研究段遵循的纪律，渲染器负责校验并渲染其产物。

## 工作原理

```
你的研究  →  report.json（按数据契约填写）  →  render.py  →  成品 HTML
```

**1. 准备数据集。** 把研究结论结构化为一个符合 [`data-contract/report-data.schema.json`](data-contract/report-data.schema.json) 的 `report.json`。[`examples/`](examples/) 内有两个通过校验的实例（鸣石／锦浪）展示完整形态。契约三条硬规则：

- **来源闭环**——每条结论以 `[E#]` 引用，每个 `[E#]` 在来源表声明，每个声明的来源都被实际引用；
- **引用标记由渲染器生成，禁止手写**——数据只提供 `sources` 数组，手写引用标记会被拒绝；
- **财务块命名制**——财务内容按类型分块（`table`／`chart_bar`／`timeline`／`text`／`missing`），每块带 `表N｜` 或 `图N｜` 命名行；缺项用 `missing` 显式声明，不静默丢弃。

数据不合契约时，改数据迁就契约——不要改渲染器迁就数据。

**2. 渲染。** `render.py` **先校验后渲染**——结构完整性、来源闭环、导航锚点唯一、命名齐全、图表数据合法性——任何问题都以逐条列出的"校验失败"清单中止，**不出半成品**；通过后填充冻结的 `skeleton.html`，产出完全自包含的页面。

**3. 交付前核验。**

```bash
python renderer/check_urls.py report.json --fact-cards fact-cards.json   # URL 出处＋raw/excerpt 匹配＋可达性；WARN 需人工复核，SUSPECT-DEAD/SUSPECT-REDIRECT 计失败
```

然后在浏览器中打开一次（导航、搜索、MD 导出、图表），确认无**渲染器残留**的 `{{...}}` 令牌——数据值里的字面模板令牌按设计原样保留（渲染器 v0.10+ 单趟替换），不属于缺陷。

## 目录结构

| 路径 | 内容 |
|---|---|
| `SKILL.md` | Skill 入口文件（两阶段：研究纪律＋校验渲染）、`<SKILL_DIR>`/`<WORK_DIR>` 隔离、分阶段加载与交付门禁 |
| `MAINTAINING.md` | 维护者专用发版门禁、等价比对、骨架冻结与回归锁约定 |
| `research-discipline-spec.md` | 冻结版（v0.10）研究段纪律、输出格式、采集维度表（§10）与中立默认（§11） |
| `data-contract/` | `report-data.schema.json` 数据契约 |
| `examples/` | 两个通过校验的数据实例（鸣石／锦浪） |
| `renderer/` | `render.py`、`sync_excerpts.py`、冻结骨架 `skeleton.html`、`compare.py`、`check_urls.py`、`gap_fidelity_check.py`、测试与模糊闸门；`make_skeleton.py`（仅维护者——公开环境缺内部基线样张会拒绝运行） |
| `samples/` | 成品单文件 HTML 样张（离线可开、可自由分享） |

## 安装

本仓库是标准 agent skill 包（入口：`SKILL.md`）。克隆或复制到您所用 agent 的技能目录即可：

```bash
git clone https://github.com/maleo0228/enterprise-research-skill.git
```

- **Codex**：复制到 `~/.agents/skills/enterprise-research-skill/`（或 `~/.codex/skills/`）
- **Claude Code**：复制到 `~/.claude/skills/enterprise-research-skill/`
- **WorkBuddy**：复制到 `~/.workbuddy/skills/enterprise-research-skill/`（用户级）或 `{workspace}/.workbuddy/skills/enterprise-research-skill/`（项目级）
- **Kimi 及其他 agent**：将技能搜索路径指向本目录；平台不支持自动发现时，直接阅读 `SKILL.md` 并手动执行渲染命令——渲染器是零依赖 CLI（仅需 Python 3.8+ 标准库），独立可用。

安装后重启或刷新 agent 使其重新发现技能。

**范围**：本 skill 覆盖两个阶段——研究段（遵循 [`research-discipline-spec.md`](research-discipline-spec.md)，产出符合数据契约的数据集）与报告生成段（合规 JSON → 校验过的 HTML 报告）。

## 维护者专用

详见 [`MAINTAINING.md`](MAINTAINING.md)：仅改版渲染器/骨架/脚本时运行 `python renderer/test_renderer.py` 攻击面与回归套件，并必须跑 `python renderer/fuzz_renderer.py` 种子化模糊（4 种子×2000 用例零缺陷）——全部通过才可发版；`python renderer/compare.py <渲染产物.html> <基线样张.html>` 与冻结基线做等价比对。

## 路线图

- **非 IT 行业示例**——v2.3.1 发布后 3 个月内，补充一个制造业或消费类上市公司的完整示例（真实研究后按契约实例化），随后续版本（拟 v2.4.0）发布；进展见更新日志。

## 协议

[MIT](LICENSE)

---

**说明**：本公开仓库发布报告渲染器、数据契约、研究纪律规范（v0.10）与成品样张；方法论文背后的分析框架——模块划分论证、机制分析视角、方向状态机判据、收录阈值与内部案例库——不在公开范围内。
