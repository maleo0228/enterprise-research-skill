# Enterprise Research Skill

**Evidence-grounded company research → a single-file, offline HTML report.**
**Current version: v2.4.0** · [Changelog](https://github.com/maleo0228/enterprise-research-skill/releases) · [中文版 README](README.zh-CN.md)

Research a company from public sources under a frozen discipline spec, structure the findings as one JSON file, and this skill turns it into a **validated, navigable, fully source-traceable report** — a single HTML file that opens in any browser, works offline, and can be shared as-is. The skill covers both stages: research ([`research-discipline-spec.md`](research-discipline-spec.md)) and rendering. v2.0 is a complete rewrite of the archived [v1.x line](https://github.com/maleo0228/enterprise-research-skill/releases).

> **New in v2.4.0** — agent-ergonomics overhaul, P3 citation-closure sealing, and gate unification. `SKILL.md` is streamlined (~43% fewer resident tokens) with explicit `<SKILL_DIR>`/`<WORK_DIR>` isolation, bilingual + negative trigger boundaries, phase-based spec loading, bounded recursion budgets, a controlled fallback for user-supplied JSON, and PII/privacy guardrails; maintainer release procedures move to [`MAINTAINING.md`](MAINTAINING.md). Added `renderer/sync_excerpts.py` for mechanical card-to-report excerpt derivation (no LLM retyping). Renderer v0.13 closes unrendered citation-slot bypasses (`text_sources`, `missing.caption_sources`, misplaced `sources`) with bidirectional HTML `data-e` closure enforcement, and wires `--gap-list` warnings into stderr and `--strict`. `gap_lib.py` now accepts `"环境限制不可达"` on `basic_info:<label>` carriers (resolving the spec §1.8.8 vs §7.3 deadlock); `check_urls.py` separates exit code `3` (network-only FAIL) from `1` (SUSPECT / provenance failure); both shipped examples and samples migrate to the §7.1 five-word identity vocabulary; `test_renderer.py` restores full Python 3.8–3.11 syntax compatibility with an AST 3.8 gate. spec v0.10.
>
> **New in v2.3.12** — release and provenance-gate hardening. `skill.yml` and both README versions are now checked for consistency. Every fact-card `raw_path` must resolve inside `raw/` (absolute paths, traversal, self-reference, and symlink escapes are rejected), and each report excerpt must match its corresponding card after normalization. Added `templates/fact-cards-skeleton.json`. 184-item regression suite, zero-defect seeded fuzz.
>
> **New in v2.3.11** — evidence provenance becomes mechanically checkable. The research discipline now requires `fact-cards.json` plus `raw/` archives; every source URL must occur in a card, and every source carries an original-text `excerpt` (≥30 chars, distinct from `caliber`) that must occur verbatim in the card's raw archive. Run `check_urls.py report.json --fact-cards fact-cards.json` before delivery. 404/410 now fails as SUSPECT-DEAD (a structured `recheck_evidence` trio can downgrade a genuine false positive to WARN without forcing a weaker replacement source); article URLs redirected to a site root fail as SUSPECT-REDIRECT. The decorative `access_path` enum is removed; it records the actual route and grants no exemption. spec v0.9. 178-item regression suite, zero-defect seeded fuzz.
>
> **New in v2.3.10** — URL re-check degradation chain and evidence-structure groundwork. `renderer/check_urls.py --recheck` retries non-200 sources through an explicit, always-recorded chain (browser UA → insecure-UA for TLS-chain failures → api.github.com for github.com) and marks survivors OK-DEGRADED with an access_path for the source row — validated against a real 54-source delivery where it mechanically cleared 5 of 6 delivery-time FAILs (all environment false positives). Sources gain three optional fields: `tier` (first/second), `access_path`, `origin_group`; validate now warns when `tier=second` sits next to identity 已核实事实 (exception noted in caliber). Gap `text:<substr>` carriers tighten — shorter than 15 chars or non-uniquely occurring now warn. SKILL.md pitfalls 5–6 (gap carrier syntax; cite-only source list, pre-check while writing). spec v0.8. 170-item regression suite, zero-defect seeded fuzz.
>
> **New in v2.3.9** — spec v0.7 closes a reading-order ambiguity: platform-coverage discipline (§1.2/§1.3 — query every platform on the list, log hits *and* misses) is an action floor, not a source-count quota; the source list takes confirmed hits only (§1.3 item 3 now states where every trace goes), and evidence strength stays composition-based per §3.6 — reposted-media counts don't count. No source-count minimums introduced, no new artifact types. Renderer unchanged (v0.12); 170-item regression suite, zero-defect seeded fuzz.
>
> **New in v2.3.8** — contract pitfalls & pre-check: SKILL.md documents the four pitfalls that cause nearly all first-pass rework (basic_info core order, no annual/interim mixing, no hand-written citation marks, standard URL-reachability handling) with a seconds-fast pre-check — `python renderer/render.py <report.json> --check-only` reuses the delivery-time validator. Explicit gap gate: delivery renders carry `--gap-list gap-list.json` (replaces directory auto-detection); a self-explaining `GAP-GATE-SKIPPED` notice marks non-delivery re-renders. Starting templates in `templates/` (all-placeholder skeleton + gap-list skeleton). spec v0.6 adds §8.1 run-log (four-segment timing, wall-clock + action counts); `benchmarks/` holds release baselines. Zero-result gap entries gain optional structured `zero_result_evidence`. 158-item regression suite, zero-defect seeded fuzz.
>
> **New in v2.3.7** — spec v0.4: the research-discipline spec gains §10 (collection-dimension table mapping every required contract node to sources and evidence level, mechanically guarded by new regression R24) and §11 (neutral defaults: zero user parameters still executes end-to-end to a first version, at most 2 blocking questions, no deployment-specific defaults); §7.3 gap list gains a machine-readable `gap-list.json` form with carrier syntax; new `renderer/gap_fidelity_check.py` makes gap-to-carrier fidelity a mechanical pre-render gate (R23). 137-item regression suite, zero-defect seeded fuzz.
>
> **New in v2.3.6** — two-stage framing made explicit: SKILL.md, `skill.yml`, and this README now state up front that the skill covers **both** the research stage (governed by `research-discipline-spec.md`, read-before-start) and the rendering stage, removing the contradictory declarations that made some agents conclude the skill only renders HTML. `skill.yml` triggers extended ("企业研究 / analyze company"…); new regression R22 locks the framing against regression. 131-item regression suite, zero-defect seeded fuzz.
>
> **New in v2.3.5** — mobile reading & validation hardening: on phones the sidebar now collapses to a single row of chips so the report text is visible on the first screen (sidebar 876→292px at 375px); tapping a citation [En] records your reading position — the browser Back button or a tap on the source row's ID cell returns you there. Wide charts (8 categories × 4 series) keep text ≥11px on desktop instead of shrinking to 3–6px; searching no longer swallows chart labels; misspelled field names (e.g. `caption_source`) are flagged with a did-you-mean suggestion instead of silently dropping citations; s4 zero-result directions get a spec-§1.5 hint instead of a `--strict` failure; the annual/interim mixing check also catches periods laid out as rows; `check_urls` gains `--user-agent` for SEC EDGAR; the shipped ginlong example now fully follows spec §5.2.1. 129-item regression suite, zero-defect seeded fuzz.
>
> **New in v2.3.4** — interim-report layout rules: annual tables/charts now hold complete fiscal years only (no more H1/Q3 columns next to audited annual data — Q1, semi-annual, and Q3 reports go into a separate "latest reporting period" table, spec §5.2.1); the renderer warns on year/interim column mixing and `--strict` blocks it. Also: the "export full Markdown" button moved into the sidebar header so it no longer covers report text on phones or desktop. 121-item regression suite, zero-defect seeded fuzz.
>
> **New in v2.3.3** — chart correctness & readability overhaul: bar charts no longer silently drop data past 4 categories; value labels, legend, and axis can no longer overlap (layout computed from conservative, browser-calibrated text-width estimates); on phones and narrow windows tables scroll inside the card and chart text never shrinks below a readable 11px. Plus: hand-written citation marks are rejected, per-direction source warnings for section 4.0, a rewritten URL checker (TLS verified by default, failure reasons, redirect flags, GBK-safe, `--json`), China-unlisted-company source platforms added to the spec, both shipped examples fully cited, and Markdown export now includes chart data tables. 119-item regression suite, zero-defect seeded fuzz. At ≥1000px, reports without bar charts render pixel-identically to v2.3.1; bar charts are intentionally re-laid out (canvas height 250→255, centred labels, integer series without .00), so chart-bearing pages differ in the chart area and are 5px taller.
>
> **New in v2.3.1** — the research-stage discipline spec ([see below](#research-discipline--the-stage-before-rendering-new-in-v231)), plus renderer hardening: byte-exact deterministic output (UTF-8/LF on all platforms), GBK-console-safe test suite, one validation gap closed. **Zero output change for conformant data.**

## See it in one minute

Open a finished sample — no server, no install:

- **Ginlong (Solis) Technologies 锦浪科技** — [ginlong-solis_2026-10-19.html](https://maleo0228.github.io/enterprise-research-skill/samples/ginlong-solis_2026-10-19.html)
- **Mingshi Investment 鸣石投资** — [mingshi-investment_2026-10-14.html](https://maleo0228.github.io/enterprise-research-skill/samples/mingshi-investment_2026-10-14.html)

Then render your own:

```bash
python renderer/render.py report.json renderer/skeleton.html report.html
```

That is the whole pipeline: one command, **Python 3.8+ standard library only** — no third-party packages, no network, no build step.

## What you get

A single self-contained HTML report, five modules:

- **1.0 Company Overview** — profile, ownership & financing, full financials with charts;
- **2.0 Events & Signals** — sourced business events, ranked signals;
- **3.0 Business & Technology Analysis** — mechanism-by-mechanism breakdown, with *confirmed* and *unconfirmed* explicitly separated;
- **4.0 IT Focus & Follow-up** — IT-relevant directions graded by evidence strength;
- **5.0 Source Index & Evidence Chain** — every key claim traceable to a numbered source with its original link.

Plus sidebar navigation, full-text search, SVG charts (negative values supported), clickable `[E#]` anchors jumping to the source table, and per-section / full-report Markdown export.

## Research discipline — the stage before rendering (new in v2.3.1)

A report is only as trustworthy as the research behind it. [`research-discipline-spec.md`](research-discipline-spec.md) — frozen v0.10, tool-neutral — defines what disciplined research output looks like, so research notes are **auditable instead of free-form prose**:

- **Three output formats**: source list / fact card / gap list — every number carries a numbered source, every gap is declared with its reason and impact;
- **Retrieval discipline**: lock the exact legal entity first and build the name-mapping chain (given name → brand → domain → platform namespaces); check platforms directly by subject type; diffuse one hop from the official site; recurse from platform pages; seek counter-evidence before trusting self-reported claims; never assert "nothing exists" without the zero-result evidence trio (channels / actions / date); pair self-reported figures with third-party measurements, calibers labeled;
- **A pre-delivery self-check list** (spec §8).

`SKILL.md` carries a condensed 11-point checklist of the same discipline. This skill covers the research stage itself: the spec is the discipline the built-in research stage follows, and the renderer validates and renders its output.

## How it works

```
your research → report.json (conform to the data contract) → render.py → report.html
```

**1. Prepare the dataset.** Structure your findings into one `report.json` conforming to [`data-contract/report-data.schema.json`](data-contract/report-data.schema.json). Two validated examples in [`examples/`](examples/) show the full shape: five modules, a numbered source table, per-claim `sources` arrays. Three hard rules enforced by the contract:

- **Source closure** — every claim is cited as `[E#]`, every `[E#]` is declared in the source table, and every declared source is actually cited;
- **Citations are generated, never hand-written** — you supply `sources` arrays; the renderer emits the `[E#]` marks; hand-written citation markup is rejected;
- **Named financial blocks** — financial content is typed blocks (`table` / `chart_bar` / `timeline` / `text` / `missing`), each with a `表N｜` or `图N｜` caption; gaps are declared explicitly with `missing`, never silently dropped.

If your data doesn't fit the contract, reshape the data — do not patch the renderer to accept non-conformant input.

**2. Render.** `render.py` **validates first** — structural completeness, source closure, unique navigation anchors, naming, chart-data sanity — and aborts with a plain, itemized "validation failed" list instead of emitting a broken report. On success it fills the frozen `skeleton.html` and emits the fully self-contained page.

**3. Verify before delivery.**

```bash
python renderer/check_urls.py report.json --fact-cards fact-cards.json   # URL provenance + raw/excerpt match + reachability; manually re-check WARN; SUSPECT-DEAD/SUSPECT-REDIRECT fail
```

Then open the HTML once in a browser (navigation, search, MD export, charts) and confirm no *renderer-residual* `{{...}}` tokens — literal template tokens coming from your own data values are kept verbatim by design (single-pass substitution, renderer v0.10+) and are not a defect.

## Repository layout

| Path | Contents |
|---|---|
| `SKILL.md` | Skill entry point (two stages: research discipline + validated rendering), `<SKILL_DIR>`/`<WORK_DIR>` isolation, phase-based spec loading & delivery gates |
| `MAINTAINING.md` | Maintainer-only release gates, equivalence comparison, skeleton freezing & regression-lock rules |
| `research-discipline-spec.md` | Frozen v0.10 research-stage discipline, output formats, collection-dimension table (§10) & neutral defaults (§11) |
| `data-contract/` | `report-data.schema.json` — the JSON data contract |
| `examples/` | Two validated example datasets (Mingshi / Ginlong) |
| `renderer/` | `render.py`, `sync_excerpts.py`, frozen `skeleton.html`, `compare.py`, `check_urls.py`, `gap_fidelity_check.py`, test & fuzz gates; `make_skeleton.py` (maintainer-only — refuses to run in public checkouts without the internal baseline) |
| `samples/` | Finished single-file HTML report samples (open offline, share freely) |

## Installation

The repository is a standard agent skill package (entry: `SKILL.md`). Clone or copy it into your agent's skill directory:

```bash
git clone https://github.com/maleo0228/enterprise-research-skill.git
```

- **Codex**: copy to `~/.agents/skills/enterprise-research-skill/` (or `~/.codex/skills/`)
- **Claude Code**: copy to `~/.claude/skills/enterprise-research-skill/`
- **WorkBuddy**: copy to `~/.workbuddy/skills/enterprise-research-skill/` (user-level) or `{workspace}/.workbuddy/skills/enterprise-research-skill/` (project-level)
- **Kimi / other agents**: point the skill search path at this directory; if the platform does not auto-discover skills, read `SKILL.md` directly and run the render command manually — the renderer is a zero-dependency CLI (Python 3.8+ stdlib) and works standalone.

After installing, restart or refresh the agent so it re-discovers skills.

**Scope**: this skill covers both stages — the research stage (governed by [`research-discipline-spec.md`](research-discipline-spec.md), producing the contract-conformant dataset) and the report generation stage (contract-conformant JSON → validated HTML report).

## For maintainers

See [`MAINTAINING.md`](MAINTAINING.md) for the full release checklist: `python renderer/test_renderer.py` runs the attack-surface & regression suite, and a mandatory seeded fuzz run (`python renderer/fuzz_renderer.py`, 4 seeds × 2000 cases, zero defects required) — all green before any release; `python renderer/compare.py <rendered.html> <baseline.html>` checks equivalence against a frozen baseline sample.

## Roadmap

- **Non-IT industry example** — within 3 months of v2.3.1, a manufacturing or consumer-sector listed-company example (full real research, then instantiated to the contract) will be added, shipping with a follow-up release (planned v2.4.0). Progress is tracked in the changelog.

## License

[MIT](LICENSE)

---

**Note**: this repo ships the report renderer, the data contract, the research-discipline spec (v0.10), and finished samples. The analytical frameworks behind the methodology — module design rationale, mechanism-analysis perspectives, direction-rating criteria, inclusion thresholds, and the internal case library — are not part of this public repository.
