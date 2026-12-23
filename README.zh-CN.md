# Enterprise Research Skill｜企业深度研究 Skill

**基于公开证据的企业研究 → 经机械校验的单文件离线交互式 HTML 报告。**

**当前版本：v2.4.0** · [English README](README.md) · [版本与更新日志](https://github.com/maleo0228/enterprise-research-skill/releases) · [MIT 协议](LICENSE)

![Python 3.8+](https://img.shields.io/badge/Python-3.8%2B%20%E4%BB%85%E6%A0%87%E5%87%86%E5%BA%93-3776ab?logo=python&logoColor=white)
![零第三方依赖](https://img.shields.io/badge/%E4%BE%9D%E8%B5%96-%E9%9B%B6%E7%AC%AC%E4%B8%89%E6%96%B9%E5%BA%93-2ea44f)
![离线 HTML](https://img.shields.io/badge/%E4%BA%A4%E4%BB%98%E7%89%A9-%E5%8D%95%E6%96%87%E4%BB%B6%E7%A6%BB%E7%BA%BF%20HTML-1a56a0)
![规范 v0.10](https://img.shields.io/badge/%E7%A0%94%E7%A9%B6%E8%A7%84%E8%8C%83-v0.10%20%E5%B7%B2%E5%86%BB%E7%BB%93-6b7280)

本仓库是一套面向 AI Agent 的标准 Skill 包与零依赖确定性校验管线，完整覆盖企业公开研究的**两个阶段**：
1. **研究段**——遵循冻结规范 [`research-discipline-spec.md`](research-discipline-spec.md)（v0.10），将公开检索、事实核验与缺口记录固化为可审计的结构化产物（`raw/`、`fact-cards.json`、`gap-list.json`、`report.json`）；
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
| 成品网页排版错乱、手机不可读或依赖外网 | 基于冻结骨架 `skeleton.html` 与纯 Python 3.8+ 标准库生成离线单文件 HTML，经 195 项回归测试与 8,000 例种子化模糊测试零缺陷验证。 |

---

## 一分钟看成品样张

无需安装、无需服务器，点击即在浏览器中体验完整离线报告：

| 标的企业 | 主体形态 | 财务展示形态 | 线上样张 | 对应数据集 |
|---|---|---|---|---|
| **锦浪科技（Ginlong/Solis）** | A 股上市（光伏逆变器与储能） | 完整年度表、SVG 柱状图、单列最新报告期表 | [打开 HTML 样张](https://maleo0228.github.io/enterprise-research-skill/samples/ginlong-solis_2026-10-19.html) | [`ginlong-solis_report-data_v0.1.json`](examples/ginlong-solis_report-data_v0.1.json) |
| **鸣石投资（Mingshi）** | 非上市私募量化管理人 | 经营画像、里程碑时间线、显式 `missing` 缺项框 | [打开 HTML 样张](https://maleo0228.github.io/enterprise-research-skill/samples/mingshi-investment_2026-10-14.html) | [`mingshi-investment_report-data_v0.1.json`](examples/mingshi-investment_report-data_v0.1.json) |
| **成都考拉悠然（Koala Youran）** | 非上市 AI 企业（多模态大模型／世界模型） | 年度表＋营收柱状图、融资时间线、2 个显式 `missing` 块 | [打开 HTML 样张](https://maleo0228.github.io/enterprise-research-skill/samples/kaolauyr-youran_2026-12-22.html) | [`kaolauyr-youran_report-data_v0.1.json`](examples/kaolauyr-youran_report-data_v0.1.json) |

> 数据时点说明：**考拉悠然**为 **v2.4.0 于 2026-12-22 全流程新做研究**；锦浪科技与鸣石投资为 2026-10 历史研究数据集，经最新渲染器重新渲染并迁移至五词身份词表。三份数据集均在 `examples/` 中并纳入等价比对回归测试。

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

想直接拿仓库自带的示例数据集（无 `gap-list.json` 的历史示例）试跑一次渲染：

```bash
python renderer/render.py examples/ginlong-solis_report-data_v0.1.json renderer/skeleton.html out.html --no-gap-list
```

---

## 报告包含什么？

产出的单文件 HTML 约 60–120 KB，不引用任何外部 CDN 或字体，固定包含五个模块：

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
| `research-discipline-spec.md` | 冻结版 v0.10 研究段纪律、三格式产物、§10 采集维度表与 §11 中立默认 |
| `skill.yml` | Skill 清单、版本号与中英文触发词配置 |
| `MAINTAINING.md` | 维护者专用发版门禁、等价比对、骨架冻结规则与回归锁说明 |
| `data-contract/` | `report-data.schema.json` —— `report.json` 数据契约（JSON Schema draft 2020-12） |
| `templates/` | 起手占位骨架（`report-skeleton.json`、`fact-cards-skeleton.json`、`gap-list-skeleton.json`）与回归夹具 |
| `renderer/` | `render.py`（v0.13）、`sync_excerpts.py`、`check_urls.py`、`gap_lib.py`、`gap_fidelity_check.py`、冻结骨架 `skeleton.html`、`compare.py`、`test_renderer.py`、`fuzz_renderer.py` 及维护者专用 `make_skeleton.py` |
| `examples/` | 三份通过契约校验并对齐 §7.1 五词表的示例数据（锦浪科技／鸣石投资／考拉悠然） |
| `samples/` | 由 `examples/` 生成的成品单文件离线 HTML 样张 |
| `benchmarks/` | 版本机械段跑批基线与执行脚本 |

---

## v2.4.0 核心更新

- **Agent 入口工程化与安全护栏（`SKILL.md`、`MAINTAINING.md`、`skill.yml`）**：新增 `<SKILL_DIR>`/`<WORK_DIR>` 隔离、中英口语触发词与负向排他边界、规范分阶段加载表、递归抓取预算、用户自带 JSON 的副本受控渲染通道与个人信息隐私边界；在功能大幅增强的同时 `SKILL.md` 磁盘体积仍净降约 7%（`18,436 → 17,147` 字节），维护者流程独立至 `MAINTAINING.md`。
- **机械同步原文摘录（`renderer/sync_excerpts.py`）**：按全有或全无原子语义从 `fact-cards.json` 同步 `excerpt` 至 `report.json`（任一来源缺可用卡时 `exit 1` 且不修改原文件）。
- **渲染器与门禁加固（`render.py` v0.13、`gap_lib.py`、`check_urls.py`）**：封堵未渲染引用槽位绕过并增加 HTML 正文双向 `data-e` 闭环硬断言；打通 `--gap-list` 缺口警告打印与 `--strict` 阻断；`basic_info` 缺口标记统一收口为精确 4 词（`未公开披露 / 环境限制不可达 / 未公开 / 未查到`）；`check_urls.py` 拆分纯网络失败退出码 `3` 与编造/底稿失配退出码 `1`、输入结构异常退出码 `2`。
- **规范 v0.10、示例对齐与兼容恢复**：双示例与样张全面升级至 §7.1 五词表；`run-log.json`（§8.1）收窄为仅跑批基准必填；`.gitattributes` 显式锁定 `eol=lf`；修复 `test_renderer.py` 在 Python 3.8–3.11 下的语法兼容并新增 Python 3.8 AST 静态语法门禁。

更早版本（`v1.x`–`v2.3.12`）演进记录请见 [GitHub Releases](https://github.com/maleo0228/enterprise-research-skill/releases)。

---

## 范围边界、维护与路线图

- **适用范围**：本 Skill 覆盖**两个阶段**——研究段（遵循 [`research-discipline-spec.md`](research-discipline-spec.md) 产出可核验的数据集）与报告生成段（校验 `report.json` 并渲染为单文件离线 HTML 报告）。
- **公开边界说明**：本公开仓库发布研究纪律规范（v0.10）、数据契约、校验与渲染工具链、模板及成品样张；方法论背后的私有分析框架——领域机制视角、方向定级判据、厂商产品目录与内部案例库——不在公开范围内。
- **维护者须知**：修改渲染器、脚本或骨架前请先阅读 [`MAINTAINING.md`](MAINTAINING.md)，发布前须全绿通过 `python renderer/test_renderer.py`（195 项套件）与 `python renderer/fuzz_renderer.py`（4 种子×2,000 例零缺陷）。
- **路线图**：补充一家非 IT 制造业或消费类上市公司的完整真实研究示例（拟随后续 `v2.5.x` 版本发布）。

## 协议

[MIT](LICENSE)
