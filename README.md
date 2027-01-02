# Enterprise Research Skill

**Evidence-grounded company research → a validated, single-file, offline interactive HTML report.**

**Current version: v2.6.1** · [中文版 README](README.zh-CN.md) · [Releases & Changelog](https://github.com/maleo0228/enterprise-research-skill/releases) · [MIT License](LICENSE)

![Python 3.8+](https://img.shields.io/badge/Python-3.8%2B%20stdlib%20only-3776ab?logo=python&logoColor=white)
![Zero Dependencies](https://img.shields.io/badge/Dependencies-Zero-2ea44f)
![Offline HTML](https://img.shields.io/badge/Output-Single--File%20Offline%20HTML-1a56a0)
![Spec v0.13](https://img.shields.io/badge/Discipline%20Spec-v0.13%20Frozen-6b7280)

An agent skill and zero-dependency verification pipeline covering **both stages** of public-source company research:
1. **Research stage** — governed by [`research-discipline-spec.md`](research-discipline-spec.md) (frozen v0.13), turning web investigation into structured, auditable artifacts (`raw/` + `raw/manifest.json`, `fact-cards.json`, `gap-list.json`, `report.json`).
2. **Rendering stage** — fail-closed contract validation and deterministic compilation into one self-contained HTML report that opens in any browser, works completely offline, and can be shared as-is.

---

## Why This Skill Exists

Standard LLM company-research prompts routinely break down in four predictable ways: **hallucinated or soft-404 URLs**, **mixing audited annual financials with unaudited interim periods**, **treating five reposts of one press release as "multi-source proof"**, and **silently dropping missing facts instead of declaring gaps**.

This skill replaces "please be careful" prompting with **mechanically enforced gates**:

| Common LLM Research Failure | How This Skill Blocks It Mechanically |
|---|---|
| Fabricated URLs, guessed IDs, or SPA soft-404s | Every URL must trace to `fact-cards.json` + a non-empty archive inside `raw/`; every source carries a ≥30-char verbatim `excerpt` synced by `sync_excerpts.py` and matched against `raw/`; `check_urls.py` flags 404/410 (`SUSPECT-DEAD`) and article-to-homepage redirects (`SUSPECT-REDIRECT`). |
| Uncited claims or dangling footnotes | **Bidirectional source closure**: every body `[E#]` citation is generated from `sources` arrays (hand-written `[E#]` rejected tree-wide), and `render.py` enforces HTML-level equality between cited markers and declared source rows. |
| Mixing FY annual data with H1/Q3/TTM columns | `render.py` detects annual/interim period mixing across both columns and rows (§5.2.1) and blocks delivery under `--strict`. |
| Silently omitting missing disclosures | Every unresolved research gap in `gap-list.json` must map to a concrete report carrier (`missing` block, annotated `basic_info` row, or unique on-report declaration), enforced pre-render via `--gap-list --strict`. |
| Fragile HTML/JS output or broken mobile views | Single-file HTML generated from a frozen `skeleton.html` using Python 3.8+ standard library only; hardened by a 220+-item regression suite and 8,000-case seeded fuzzing. |

---

## Live Interactive Samples

Open any of the four finished reports directly in your browser — no server, no build step, works offline:

All four samples are generated from the same frozen specification and zero-dependency renderer, covering information-density scenarios from a listed group with RMB 100B+ revenue to unlisted tech startups and low-disclosure SMEs.

| Sample | Company Tier & Industry | Contract Features Demonstrated | Live Preview & JSON Source |
|---|---|---|---|
| **Midea Group 美的集团** | A+H listed group with RMB 100B+ revenue (home appliances & commercial/industrial solutions; 2025 revenue RMB 456.452B) | Brand-new neutral v2.4 research on 2026-12-23 (24 sources): strict separation of FY2023–2025 annual tables and 2026 9M latest-period tables, segment gross-margin table, operating revenue vs. total operating revenue & FX accounting caliber analysis, counter-evidence and goodwill risk side by side, 2 `missing` blocks | [Live HTML](https://maleo0228.github.io/enterprise-research-skill/samples/midea-group_2026-12-23.html) · [JSON](examples/midea-group_report-data.json) |
| **Ginlong (Solis) 锦浪科技** | ChiNext-listed (solar inverters & energy storage; 2025 revenue RMB 6.952B) | Full-gate v2.4 upgrade (re-verified 2026-12-23, 31 sources): retains 2026H1 latest-period table separation and adds `excerpt`, `tier`, `origin_group`, `access_path`, and gap-fidelity gating (31/31 URLs OK on recheck) | [Live HTML](https://maleo0228.github.io/enterprise-research-skill/samples/ginlong-solis_2026-12-23.html) · [JSON](examples/ginlong-solis_report-data_v0.1.json) |
| **ModelBest 面壁智能** | Unlisted on-device LLM startup (joint-stock reform completed, A-share IPO tutoring filed; high-valuation financings) | Brand-new v2.4 research on 2026-12-23 (24 sources): financing timeline + round-by-round table + downloads bar chart, multi-date registered-capital and burn-rate calibers, "300k-vehicle target ≠ delivered" correction, RMB 20B valuation source-concentration and counter-views, 8 open gaps anchored | [Live HTML](https://maleo0228.github.io/enterprise-research-skill/samples/modelbest_2026-12-23.html) · [JSON](examples/modelbest_report-data.json) |
| **Koala Youran 成都考拉悠然** | Unlisted low-disclosure SME (multimodal LLMs / world models) | Original low-disclosure v2.4.0 sample (2026-12-22 anchor, 32 sources): annual table + revenue bar chart, financing timeline, 2 explicit `missing` blocks, explicit gap labeling under low information density and §7.1 five-word identity vocabulary | [Live HTML](https://maleo0228.github.io/enterprise-research-skill/samples/kaolauyr-youran_2026-12-22.html) · [JSON](examples/kaolauyr-youran_report-data_v0.1.json) |

> Provenance note: **Midea Group**, the upgraded **Ginlong** version, and **ModelBest** were completed or re-verified under the full **v2.4.0** gate on **2026-12-23**; **Koala Youran** is an original **v2.4.0** sample researched end-to-end on **2026-12-22**. All four datasets ship in `examples/` and are covered by equivalence regression tests; internal `gap-list.json` and `raw/` archives stay on the research side and are not published to the repository.

---

## Quickstart

### Option 1: Install as an AI Agent Skill (Recommended)

Clone the repository into your agent's skill directory (`SKILL.md` is the standard entry point):

```bash
git clone https://github.com/maleo0228/enterprise-research-skill.git
```

| Agent Platform | Target Skill Directory |
|---|---|
| **Claude Code** | `~/.claude/skills/enterprise-research-skill/` |
| **Codex** | `~/.agents/skills/enterprise-research-skill/` (or `~/.codex/skills/`) |
| **WorkBuddy** | `~/.workbuddy/skills/enterprise-research-skill/` (user) or `{workspace}/.workbuddy/skills/enterprise-research-skill/` (project) |
| **Kimi / Other Agents** | Point your skill search path at the cloned directory, or have the agent read `SKILL.md` directly |

Restart or refresh your agent, then invoke it in natural language:

- *"Research Ginlong Technologies from public sources and generate an offline HTML report."*
- *"帮我深度调研一下某科技公司，输出可溯源的离线 HTML 报告。"*
- *"Render my existing `report.json` into the interactive HTML report."* *(enters the controlled user-supplied JSON branch without fabricating research archives)*

### Option 2: Run the CLI Pipeline Standalone

Everything runs on the **Python 3.8+ standard library** — zero `pip install`, zero Node build step, no network required except `check_urls.py`.

```text
Public Research  ──▶  raw/ + fact-cards.json + gap-list.json + report.json
                           │
                           ├─ 1. sync_excerpts.py          (derive verbatim excerpts from cards)
                           ├─ 2. render.py --check-only    (instant contract & closure pre-check)
                           ├─ 3. check_urls.py --fact-cards --recheck  (provenance + reachability)
                           └─ 4. render.py --gap-list --strict         (gap gate + offline HTML)
```

```bash
# 1. Sync verbatim excerpts from fact-cards.json into report.json (all-or-nothing)
python renderer/sync_excerpts.py fact-cards.json report.json

# 2. Fast pre-check while editing (no rendering)
python renderer/render.py report.json --check-only

# 3. Verify URL provenance, raw/ archive match, and live reachability
python renderer/check_urls.py report.json --fact-cards fact-cards.json --recheck

# 4. Validate, enforce gap fidelity, and emit the single-file offline HTML
python renderer/render.py report.json renderer/skeleton.html report.html \
  --gap-list gap-list.json --strict
```

Want to test rendering immediately on a bundled example? (All `examples/*.json` include `excerpt`; internal `gap-list.json` files are not shipped in the public repo, so `--no-gap-list` explicitly skips the gap gate.)

```bash
python renderer/render.py examples/ginlong-solis_report-data_v0.1.json renderer/skeleton.html out.html --no-gap-list
```

---

## What You Get in Every Report

Each output is a single self-contained HTML file (~85–120 KB, zero external CDNs or fonts) organized into five modules:

- **1.0 Company Overview** — closed 8-field core profile (extensible for due diligence), business structure, value-chain position, competitive advantages & moat, and typed financial blocks (`table`, `chart_bar`, `timeline`, `text`, `missing`).
- **2.0 Events & Signals** — key business signals (evidence → why it matters → directional impact) and concise dynamic events.
- **3.0 Business & Technology Analysis** — mechanism-by-mechanism breakdown with **Confirmed** and **Unconfirmed** facts explicitly separated.
- **4.0 IT Focus & Follow-up** — prioritized directions (`s1`–`s4`) with evidence basis, rationale, and change conditions.
- **5.0 Source Index & Evidence Chain** — numbered source ledger (`E1`…`En`) with entity, period, caliber, tier, full URL, fetch date, identity label, and same-origin grouping notes.

**Built-in offline interactivity:**
- Responsive sidebar tree navigation (collapses to single-row chips on phones);
- Full-text search across prose, tables, and inline SVG chart text (`<tspan>` highlighting);
- Clickable `[E#]` superscripts jumping to the source row with browser-Back / ID-cell return to your exact scroll position;
- Pure-SVG bar charts (negative values, CJK width-calibrated non-overlapping labels, 11px readability floor) and horizontal timelines;
- Per-section and full-report **Markdown export** (including chart data tables) with UTF-8 BOM.

---

## Research Discipline & Verification Architecture

[`research-discipline-spec.md`](research-discipline-spec.md) (frozen v0.10, tool-neutral) defines the verifiable research standard behind the data contract:

- **Retrieval discipline (§1)**: exact legal-entity lock and name-mapping chain (given name → brand → domain → platform namespaces); direct platform queries by subject type; one-hop official-site diffusion; bounded clue recursion; mandatory counter-evidence search; zero-result evidence trio (`channels / actions / date`); explicit network degradation and `"环境限制不可达"` terminal rules (never mislabeled as `"未披露"`).
- **Evidence & caliber hygiene (§2–§6)**: orthogonal source tier (Tier 1 vs. Tier 2) and content identity (`已核实事实 / 来源说法 / 推断 / 观点 / 存疑`); strict separation of audited annual tables and latest interim periods (§5.2.1); same-origin repost grouping so syndicated press releases never inflate independent source counts.
- **Structured research artifacts (§7, §10–§11)**: machine-readable `fact-cards.json` (`raw/` archives), `gap-list.json` (carrier mapping), collection-dimension-to-schema mapping (§10), and neutral zero-parameter defaults (§11).

`SKILL.md` loads these sections by research phase (rather than duplicating the spec upfront) and enforces `<SKILL_DIR>` / `<WORK_DIR>` isolation so run artifacts never pollute the installed skill directory.

---

## Repository Layout

| Path | Description |
|---|---|
| `SKILL.md` | Agent skill entry point (two-stage workflow, path isolation, phase-based spec loading, delivery gates, and controlled user-JSON fallback) |
| `research-discipline-spec.md` | Frozen v0.13 research-stage discipline, output formats, §10 dimension map & §10.3 neutral baseline, and §11 neutral defaults |
| `skill.yml` | Machine-readable skill manifest, version, and multilingual triggers |
| `MAINTAINING.md` | Maintainer release gates, equivalence testing, skeleton freezing rules, and regression-lock notes |
| `data-contract/` | `report-data.schema.json` & `manifest.schema.json` — JSON Schemas (draft 2020-12) for `report.json` and `raw/manifest.json` |
| `templates/` | Starter skeletons (`report-skeleton.json`, `fact-cards-skeleton.json`, `gap-list-skeleton.json` with `{gaps, coverage}`) and regression fixture |
| `renderer/` | `render.py` (v0.17), `rules_v26.py`, `evidence.py`, `assemble_report.py`, `sync_excerpts.py`, `check_urls.py`, `gap_lib.py`, `gap_fidelity_check.py`, frozen `skeleton.html`, `compare.py`, `test_renderer.py`, and `fuzz_renderer.py` |
| `examples/` | Four contract-conformant example datasets (Midea Group / Ginlong / ModelBest / Koala Youran) aligned with §7.1 five-word identities, §10.3 claim boundaries, and complete `excerpt` fields |
| `samples/` | Finished single-file offline HTML reports generated from `examples/` (with expandable `<details>` source excerpts) |
| `benchmarks/` | Release mechanical baselines and runner script |

---

## What's New in v2.6.0

- **Content-addressed evidence ledger (`renderer/evidence.py`, `data-contract/manifest.schema.json`)**: enforces invariants I1–I8 (`save` forbids `direct`, raw wire-byte `wb` SHA-256 hashing, `<domain>__<sha12>.<ext>` self-verifying names, POSIX relative paths, `pdf-text-extracted` dual archive with `%PDF-` binary + text hashes, top-level `network_mode: direct|search-only|offline`).
- **Offline/snapshot identity cap & manifest-backed `s1` predicate (`render.py` v0.17, `rules_v26.py`)**: under `meta.online_verification.zero_online=true` or `search-snapshot`/`host-summary`, blocks `已核实事实` and `s1` under `--strict`; adds `--manifest` support to `render.py` and `check_urls.py`.
- **Anti-false-positive live verification (`check_urls.py --strict --manifest`)**: streams up to 2 MiB, decodes JSON `\uXXXX` escapes, classifies binary/captcha/dynamic/snapshot/short-shell/truncated responses as `UNCHECKABLE(<class>)`, and upgrades `LIVE-MISMATCH` to `--strict` blocking only for `direct + tls_verified + live 200` (exempted only by verified `recheck_evidence.method="page-changed"`). Verified with **0 false blocks** across all 33 Pilot-6 live-mismatch cases.
- **Channel coverage ledger & chunked report assembly (`gap_lib.py`, `renderer/assemble_report.py`)**: upgrades `gap-list.json` to `{gaps, coverage}` (`--strict` mandatory) with code-inferred `profile_inferred` + adjacent overlays (`required = (common ∪ profile_core ∪ overlays) − excluded`); adds minimal ≤60-line pure top-level JSON merger `assemble_report.py`.
- **Prose, multilingual & hygiene hardening (`rules_v26.py`, `gap_lib.py`, `test_renderer.py`)**: expands L2/L3 prose gates (standalone bare assertion, expanded PATCH + structural markers, cross-field same-module co-occurrence, English ASSERT/PATCH, superlatives, forward-looking claims, vague change conditions, host tool-name leak scan, Latin brand & domain `s1` anchors), implements true CJK/Kana/digit weighted excerpt length (`>= 30.0`), and expands `R37g` Chinese n-gram scan window to `2..8` chars.

---

## What's New in v2.5.2

- **Anti-"claim-then-disclaim" gates & Spec v0.12 (`render.py` v0.16, `research-discipline-spec.md`)**: enforces `points[].label` four-word enum and `--strict` required label pairs (`s1–s3`: `{怎么跟进, 改变条件}`; `s4`: `改变条件 + (说明|为什么值得关注)`); blocks paragraph-level co-occurrence of unattributed purchase/expansion assertions and disclaimer patches under `--strict`; scans author-voice fields for vendor-pitch framing via a distinct non-blocking `REVIEW:` prefix (migrating `soft` prompts out of `校验警告：`).
- **Tightened `s1`, date & multilingual excerpt checks**: fixes `s1` hard-evidence predicate to require `已核实事实` or `tier=first + 来源说法` (blocking `tier=first + 存疑` and flagging `REVIEW:` when no hard source names the target entity); adds future-date validation (`≤ today+1d`, event `time ≤ anchor_date`); unifies excerpt length across `render.py`, `sync_excerpts.py` and `check_urls.py` using CJK-weighted counting (`CJK=1, non-CJK=0.5`, i.e. ≥60 ASCII chars for English sources); restricts `check_urls.py` to `http(s)` schemes.
- **In-report collapsible excerpts & neutral template**: renders verbatim `excerpt` inside a native `<details class="src-excerpt">` toggle in Module 5.0 (auto-expanding on in-page search hits and exporting cleanly to Markdown); neutralizes `<title>` in `skeleton.html` (6-token contract locked by LF-normalized SHA-256 `R20`), removes legacy `make_skeleton.py` from the public repo, cleans all 4 showcase datasets/samples under §10.3, and adds Python 3.8 stdlib-API and secret/path hygiene gates in `test_renderer.py` + `.gitignore`.

---

## What's New in v2.5.1

- **Spec v0.11 — neutral analysis and direction-priority baseline**: adds §10.3, covering one-business-question mechanisms, bounded seven-row causal reasoning, separation of product / usage / operations / procurement-acceptance responsibilities, exclusion-first `s4 → s1 → s2 → s3` rating, evidence requirements, and non-IT due-diligence safeguards.
- **Example contract fixes**: corrects all 16 out-of-enum `directions.items[].points[].label` values in the Midea Group and ModelBest examples to the contract vocabulary and re-renders both corresponding HTML samples.

---

## What's New in v2.5.0

- **Windows & cross-host encoding immunity (`render.py` v0.15, `check_urls.py`, `gap_lib.py`, etc.)**: `gap_lib.load_json()` accepts UTF-8 BOM (`utf-8-sig`); all four entry scripts reconfigure `stdout/stderr` to UTF-8 with `errors="replace"`, eliminating `cp1252` console `UnicodeEncodeError`; `check_urls.fact_check()` reads `raw/` archives via ordered encoding detection (`UTF-16 BOM → UTF-8 BOM → HTML meta charset → UTF-8 → GB18030`), with NFKC width normalization and Markdown inline-syntax stripping in `_norm()`; `SKILL.md` standardizes on cross-platform `python -X utf8`, and browser-less smoke checks now use `render.py --smoke <report.html>`.
- **Live source-content verification & unified offline exit codes in `check_urls.py`**: 200 text responses read the first 128 KB and `<title>`; soft-404 pages are flagged `SUSPECT-SOFT404` (`exit 1`); static pages get an online `excerpt` content comparison (`content_check: MATCH / MISMATCH / UNCHECKABLE`, reported as `[LIVE-MISMATCH]` only, no false kills this stage); mirror URLs inside `recheck_evidence` are actually probed and rejected when unreachable/soft-404 (stays `SUSPECT-DEAD`); `OK + OK-DEGRADED == 0` uniformly returns `exit 3` with `ENV-ZERO-ONLINE-VERIFIED` no-retry guidance, multi-domain ≥80% network failure auto-circuit-breaks, and `--offline` enables instant mid-writing provenance checks.
- **Anti-"test-passing lazy agent" hard gates (no rigid source-count quotas)**: under `--strict`, (1) sources labeled `已核实事实` must explicitly declare `tier`; (2) every `state=s1` direction must cite at least one `tier=first` or `已核实事实` source; (3) an all-sourceless-`s4` direction set warns and blocks; `gap_lib.py` adds reverse orphan claiming for `basic_info` rows carrying gap markers (warns by default, blocks under `--strict`). Two `s1` directions in the Ginlong and Midea samples were accordingly re-anchored to their first-tier annual-report sources.
- **Tests & docs sync**: 6 new cross-platform regression locks `R36a–R36f` (208-item suite), `tier` fields completed in `R11/R29b/R34` isolation fixtures, `MAINTAINING.md` updated, and `skill.yml` plus both READMEs bumped to `2.5.0`.

---

## What's New in v2.4.1

- **Delivery-gate sealing (`render.py` v0.14, P0-1)**: closes two `--strict` escapes. `sources.items[].identity` now enforces the §7.1 five-word vocabulary (legacy aliases `企业事实 / 待核线索` emit a migration warning for non-strict Track B rendering and block under `--strict`; arbitrary values warn and block under `--strict`). `--strict` also rejects unreplaced `占位` template tokens tree-wide and empty required prose fields across all five modules (scoped to top-level module `lead` only, preserving optional `business.outline_items[].lead` empty strings and the `R4` zero-warning non-strict fixture smoke test). `SKILL.md` Delivery item 1 pre-check is tightened to `--check-only --strict`.
- **Diagnostics precision & single-pass error reporting (P0-2)**: mismatches in `basic_info` core 8 labels, `mechanisms` fixed 7 rows, and `signals.key` fixed 3 sections report exact index, actual value, and expected literal. Structural errors exit after harvesting citation-slot misuse, handwritten citations, sequence mismatches, and unknown/misplaced fields in one pass; `schema_key_check` validates financial-block fields by `type` with `chart_note` / `timeline_note` hints. Also hardens `business.chain[].label` against non-string crashes (`R34c`) and ships four full-gate v2.4 samples in `examples/` and `samples/`.
- **Tests & version sync**: added 5 regression assertions (`R34a`, `R34b`, `R35a`, `R35b`, `R35c`) for a 202-item suite; updated `MAINTAINING.md` and bumped `skill.yml` and both READMEs to `2.4.1`.

---

## What's New in v2.4.0

- **Agent ergonomics & safety (`SKILL.md`, `MAINTAINING.md`, `skill.yml`)**: explicit `<SKILL_DIR>`/`<WORK_DIR>` isolation, bilingual + negative trigger boundaries, phase-based spec loading, bounded recursion budgets, a copy-based fallback for user-supplied JSON (no fabricated evidence packs), and PII/privacy guardrails — while trimming `SKILL.md` on-disk size by ~7% (`18,436 → 17,224` bytes) and moving maintainer gates to `MAINTAINING.md`.
- **Mechanical excerpt sync (`renderer/sync_excerpts.py`)**: all-or-nothing deterministic copy of verbatim `excerpt` values from `fact-cards.json` to `report.json` (never writes partial updates on exit 1).
- **Hardened gates (`render.py` v0.13, `gap_lib.py`, `check_urls.py`)**: closed unrendered citation-slot bypasses with HTML-level bidirectional `data-e` closure assertions; wired `--gap-list` warnings into stderr and `--strict`; unified `basic_info` gap markers to the exact 4-term set (`未公开披露 / 环境限制不可达 / 未公开 / 未查到`); separated `check_urls.py` exit code `3` (network-only `FAIL`) from `1` (`SUSPECT` / provenance error) and `2` (invalid input/structure).
- **Spec v0.10, examples & compatibility**: migrated `examples/` and `samples/` to the §7.1 five-word identity vocabulary; scoped `run-log.json` (§8.1) to benchmark runs; enforced LF via `.gitattributes`; restored full Python 3.8–3.11 syntax compatibility with an AST 3.8 gate.

For earlier versions (`v1.x`–`v2.3.12`), see [GitHub Releases](https://github.com/maleo0228/enterprise-research-skill/releases).

---

## Scope, Maintainers & Roadmap

- **Scope**: This skill covers **both stages** — the research stage (producing verifiable, contract-conformant datasets per [`research-discipline-spec.md`](research-discipline-spec.md)) and the report generation stage (validating and rendering `report.json` into a single-file offline HTML report).
- **Public boundary**: This open-source repository ships the research discipline specification (v0.13), JSON data contract, validation/rendering toolchain, templates, and finished samples. Proprietary analytical frameworks — domain-specific mechanism lenses, direction-rating playbooks, vendor product catalogs, and internal case libraries — are outside the public repository.
- **Maintainers**: Before any renderer, script, or skeleton change, read [`MAINTAINING.md`](MAINTAINING.md) and pass both `python -X utf8 renderer/test_renderer.py` and `python -X utf8 renderer/fuzz_renderer.py` (4 seeds × 2,000 cases, zero defects).
- **Roadmap**: Non-IT manufacturing / consumer-sector listed-group example delivered (Midea Group, see the sample table above); cross-border multi-currency or financial-sector listed-company examples are planned next.

## License

[MIT](LICENSE)
