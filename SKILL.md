---
name: enterprise-research-skill
description: >-
  Research ONE specific company from public sources and deliver a source-traced, offline single-file interactive HTML report (overview, events & signals, business/tech analysis, IT follow-ups, source index, Markdown export), or render an existing contract-conformant report.json into that report. Use for 公司调研 / 企业尽调 / 摸底 / 企业画像 / "research this company" / "due diligence on X" / "turn this company data into an HTML report". Do NOT use for stock-price or market-move questions, single-fact lookups (CEO, revenue), industry or multi-company comparison reports, background checks on private individuals, or generic JSON-to-HTML / charting tasks.
---

# Enterprise Research Skill

Research one company from public sources into a contract-conformant dataset, then render it into a single-file, offline-capable HTML report.

## Paths and environment

- `<SKILL_DIR>` = absolute directory of this SKILL.md. `renderer/`, `templates/`, `data-contract/`, `examples/` and `research-discipline-spec.md` live there. Never write inside it.
- `<WORK_DIR>` = user-specified absolute directory, or `<cwd>/enterprise-research/<company-slug>/` (create it; normalize `<company-slug>` to lowercase ASCII `[a-z0-9-]+` such as pinyin/English or a short hash suffix so macOS NFD and Windows/Linux NFC paths never diverge, while `meta.company_name` keeps the exact legal name). If `<WORK_DIR>` does not exist (or uses another OS path format), create it or map to an equivalent writable local directory automatically without asking the user, and disclose any path mapping on line 1 of the handoff (non-blocking). All run artifacts go here: `raw/` (with `raw/manifest.json`), `fact-cards.json`, `gap-list.json`, `report.json`, `report.html`.
- Substitute absolute, quoted paths in every command below (they may contain spaces or non-ASCII characters). Use whichever of `python` / `python3` / `py -3` (Windows launcher) is Python 3.8+, invoked with **`-X utf8`** (works identically in Bash, Zsh, Windows CMD and PowerShell; no shell-specific `PYTHONUTF8=1` syntax needed).
- Preflight & network-mode self-check, once per run: `python -X utf8 <SKILL_DIR>/renderer/render.py --help` must exit 0. Determine network mode (`direct` / `search-only` / `offline`) via one lightweight probe and record it in `raw/manifest.json` (`network_mode`) and handoff. If no Python 3.8+ runtime is available in the host environment (e.g. a restricted desktop sandbox without Python), do not fabricate verification: either stop and ask, or explicitly degrade to a research-data-only delivery (`report.json`, `fact-cards.json`, `gap-list.json`, `raw/` plus manual §8 self-check) and state on line 1 of the handoff: 「当前宿主无 Python 3.8+ 运行环境，本次仅交付研究底稿与契约 JSON，未执行本地机械门禁与 HTML 渲染（可在任一 Python 3.8+ 环境运行渲染命令生成离线 HTML）」.
- If `report.json` or `report.html` already exists in `<WORK_DIR>`, write a `-v2` name instead of overwriting, unless the user asked to replace it.

## Two-stage workflow

1. **Research stage** — collect and verify sources per [`research-discipline-spec.md`](research-discipline-spec.md), then assemble a contract-conformant `report.json`. **Every run starts here.** A company name, a topic, or loose pasted figures are not a `report.json`.
2. **Rendering stage** — validate the dataset against the contract and render it into the single-file HTML report.

The only exception: the user explicitly provides an existing `.json` file as the report data. Then follow "Rendering a user-supplied JSON" below instead of the research stage.

## What this skill does

- Validates `report.json` against business rules (source closure: every citation declared and used; unique navigation anchors; required naming; no hand-written citation marks). **Validation failure aborts rendering — no broken report is emitted.**
- Renders five modules (Company Overview / Events & Signals / Business & Technology Analysis / IT Focus & Follow-up / Source Index & Evidence Chain) with sidebar navigation, full-text search, charts, per-section and full-report Markdown export.
- The renderer uses only the Python 3.8+ standard library: no third-party packages, no network, no build step. Only `check_urls.py` touches the network.

## Input contract

JSON conforming to [`data-contract/report-data.schema.json`](data-contract/report-data.schema.json). Validated examples: `examples/midea-group_report-data.json`, `examples/ginlong-solis_report-data_v0.1.json`, `examples/modelbest_report-data.json`, `examples/kaolauyr-youran_report-data_v0.1.json` (these demonstrate structural conformance on high-disclosure targets — they are not source-count or length quotas; low-disclosure targets may legitimately be much shorter and have zero `s1`, and all analytical claims must follow spec §10.3).

- Non-conformant data is reshaped, not accommodated: never patch the renderer to accept it.
- Starting from scratch: [`templates/report-skeleton.json`](templates/report-skeleton.json) (all placeholders; keep the first 8 `basic_info` labels untouched; set `meta.sample_version` when preparing a public sample), [`templates/gap-list-skeleton.json`](templates/gap-list-skeleton.json) (`{gaps, coverage}` ledger; `coverage` is required under `--strict`), [`templates/fact-cards-skeleton.json`](templates/fact-cards-skeleton.json). `templates/report-filled-fixture.json` is for regression testing only (fictional 占位- values): never copy from it. If authoring a large `report.json` in module chunks, merge the partial JSON objects with `python -X utf8 <SKILL_DIR>/renderer/assemble_report.py <part1.json> <part2.json> ... -o <WORK_DIR>/report.json`. Never write host tool names (`search_web`, `WebSearch`, `Bash`, etc.) into `report.json`: use neutral terms such as 「检索快照」 or 「页面直抓」.
- Identity vocabulary is fixed (spec §7.1): 已核实事实 / 来源说法 / 推断 / 观点 / 存疑. Keep `sources.legend` consistent with the words you use.

## Contract pitfalls (the seven that cause rework)

Nearly all first-pass rework falls into these seven. The pre-check below reuses the renderer's own `validate()`, so what it reports is exactly what delivery-time validation enforces.

1. **basic_info core order.** The first 8 items of `overview.basic_info` are a closed core list in exact order: 公司全称 / 官网 / 成立时间 / 注册地／经营地 / 所有制／资本状态 / 高管背景 / 员工规模 / 组织结构. Extensions (registered capital, credit code, …) are appended after item 8 only.
2. **No mixing annual and interim figures** in one table or chart. Annual tables/charts carry complete fiscal years only; interim/cumulative periods (2026H1, Q3, TTM, …) go in a separate "latest reporting period (cumulative)" table (spec §5.2.1).
3. **Never hand-write citation marks.** Do not type `[E1]` or `(E2)` in any text or note field. Citations are generated from `sources` arrays; hand-written marks are rejected tree-wide (`scan_sup`).
4. **URL reachability has one standard path:** Delivery checklist item 2. Do not improvise another. Environment limits are never written into identity fields and never reported as "undisclosed".
5. **`gap-list.json` carriers use exactly five forms:** `financial.blocks[N]` / `basic_info:<label>` / `mechanisms:<substring>` / `directions:<substring>` / `text:<substring>`, e.g. `basic_info:员工规模`. JSON paths such as `overview.basic_info[6]` fail with `carrier syntax not recognized`, and only at the gate. Keep `text:` substrings ≥15 chars and unique in the report. A gap caused by the environment is written "环境限制不可达（channel, date）", never "未披露" / "未公开披露" (those assert the company did not disclose).
6. **The source list takes cited sources only; pre-check while writing, not at delivery.** Every declared source must be referenced by at least one `sources` array in the body (validator: `来源 E# 从未被引用`). Run `--check-only` right after writing `report.json` and after every edit round.
7. **Settle links before prose; HTTP 200 does not prove correct content.** Every source URL must come from a `fact-cards.json` card, never from a guessed URL pattern (SPA pages return 200 for fabricated paths). Every source needs an `excerpt` (weighted length ≥30: CJK/Kana/digits = 1, Latin/other non-whitespace = 0.5, i.e. ≥60 English chars; not a copy of `caliber`) that is copied from its card by `sync_excerpts.py`, never retyped.

Pre-check (seconds; no rendering, no gap gate):

```bash
python <SKILL_DIR>/renderer/render.py <WORK_DIR>/report.json --check-only
```

## How to render (research stage → deliverable)

Single entry point; the gap/coverage gate and all warnings run inside it (pass `--manifest <WORK_DIR>/raw/manifest.json` when using `evidence.py`):

```bash
python -X utf8 <SKILL_DIR>/renderer/render.py <WORK_DIR>/report.json <SKILL_DIR>/renderer/skeleton.html <WORK_DIR>/report.html --gap-list <WORK_DIR>/gap-list.json --manifest <WORK_DIR>/raw/manifest.json --strict
```

Never use `--no-gap-list` or drop `--strict` for a research-stage delivery. On failure no output file is produced: fix the data, do not bypass the gate. The output opens in any browser, works offline and can be shared as one file.

## Rendering a user-supplied JSON (only when a `.json` file is explicitly provided)

1. Copy it to `<WORK_DIR>/report.working.json`. Never modify the original.
2. Render with `--no-gap-list` and without `--strict`:
   `python <SKILL_DIR>/renderer/render.py <WORK_DIR>/report.working.json <SKILL_DIR>/renderer/skeleton.html <WORK_DIR>/report.html --no-gap-list`
   Structural errors must be cleared to zero. Warnings about missing `excerpt` are expected for historical data and are tolerated; fix any other warning that the data itself supports, and list the rest verbatim in the handoff.
3. Missing or non-conformant fields go into a `missing` block or an annotated gap. **Never invent values to satisfy the schema, and never create `fact-cards.json` or `raw/` content to make a gate pass.**
4. Link check: `python <SKILL_DIR>/renderer/check_urls.py <WORK_DIR>/report.working.json --recheck` (no `--fact-cards`). Handle verdicts as in Delivery checklist item 2, except the `底稿` rows, which do not apply.
5. The first line of the handoff must read: 「本次基于既有 JSON 渲染，仅核验契约闭环与链接在线可达性，未附带 raw/fact-cards 原文溯源包」. If the user wants full traceability, offer to run the research stage for the factual claims.

## Financial block types (overview.financial.blocks)

| type | use for | caption |
|---|---|---|
| `table` | structured figures | required, `表N｜…` |
| `chart_bar` | year/period series (negatives supported since renderer v0.2) | required, `图N｜…` |
| `timeline` | dated event sequences (financing rounds, milestones) | required, `图N｜…` |
| `text` | free-form multi-paragraph blocks | no numbering |
| `missing` | explicit data-gap placeholder | — |

A `missing` note is a one-line summary plus a `\n`-separated compact enumeration (≤6 lines, one sentence per item); long reasons and impacts go to `gap-list.json`.

## Research-stage checklist (mandatory)

Every run starts here (unless "Rendering a user-supplied JSON" applies). The full frozen spec is [`research-discipline-spec.md`](research-discipline-spec.md). Do not read it in full up front: read by phase, and skip §9 (changelog) and §7.4 (example); open appendix A only on a network failure.

| Phase | Read |
|---|---|
| Subject lock, name mapping, platform-direct checks, official-site diffusion | §1.1–1.4 |
| Zero results, recursion, counter-evidence | §1.5–1.7 |
| Network failures | §1.8, appendix A |
| Source tiers, citations, identity, calibers, same-origin | §2–§6 |
| Output formats (source list / fact cards / gap list) | §7 |
| Mapping to the contract; defaults for unspecified parameters | §10, §11 |
| Pre-delivery self-check | §8 |

Rules that always apply (details in the spec sections above):

- **Subject.** Lock the exact legal entity first. Several candidates and no way to choose → list them and ask (§1.1.5). Otherwise at most 2 blocking questions; non-blocking choices follow the §11 neutral defaults and are stated on the report's first screen, matching what was actually executed. Never hard-code deployment-specific scenario defaults.
- **Direct fetch first.** Prefer direct page fetches over search-engine site filters. A homepage fetch alone is not "website checked".
- **Required checks, selective reporting (§1.2, §7.3).** Directly check and log the applicable platforms, including applicable procurement portals, even when the report omits empty results. Report only attributable, decision-relevant facts. No mandatory price, configuration, incumbent-share or contract-expiry slots. Preserve required gaps and material negative findings.
- **No exhaustive negatives.** A zero result carries the evidence trio (channels / actions / date), preferably as the structured `zero_result_evidence` in `gap-list.json`.
- **Environment limits.** After the §1.8.8 terminal steps, mark the point "环境限制不可达". Switch path once per failed attempt; never repeat the same channel and method. Exhaustion means every path in appendix A plus every live path found by the pre-check was tried once; no retry-count cap applies to §1.8 path switching alone, and the pre-check runs only on its §1.8.3 triggers.
- **Counter-evidence and caliber.** Seek third-party evidence for every self-reported claim; indirect evidence is labelled "not a direct test of this product". Present self-reported and third-party figures side by side, each labelled.
- **Claim boundaries (§10.3).** Apply the same evidence limit to every lead, signal, mechanism, direction title and follow-up. Grade a specific verification check, never a sales pitch. Name the public document, the field to verify and what would change the judgment. Mention compliance only when it changes an identified decision, with applicability established or left as the question. Never write an unsupported purchase/expansion claim and then patch it with a disclaimer ("不代表实际采购"): delete the unsupported claim.
- **Bounded recursion (§1.6).** The coverage floor (keyword matrix, platform list, official-site five steps) always runs in full. Recursion beyond it (not waived by path switching) stops at the first of: natural endpoint; 3 hops; 15 fetches in one dimension (50 fetches total across the run); 5 consecutive fetches with no new fact card. When a budget stops it, record "budget reached" as the breakpoint reason. Unverified leads are recorded as leads, never as facts.
- **Evidence on disk (§7.2).** Prefer `python -X utf8 <SKILL_DIR>/renderer/evidence.py fetch|save|verify` to write content-addressed wire bytes into `raw/<domain>__<sha12>.<ext>` and maintain `raw/manifest.json` (use `--method pdf-text-extracted --binary <pdf> --extractor <name> --page-hint <hint>` for PDFs; `save` forbids `direct`). Start cards from `templates/fact-cards-skeleton.json` (if multiple cards match one source without a URL match, set `"primary": true` on the canonical card). Run `python -X utf8 <SKILL_DIR>/renderer/sync_excerpts.py <WORK_DIR>/fact-cards.json <WORK_DIR>/report.json` (exit 1 lists sources without a usable card: fix the card, never the report). Always record `meta.online_verification` (`{ok, degraded, total, zero_online}`) honestly from `check_urls.py` (required under `--strict`; `check_urls.py` cross-checks the declaration and exits 1 on mismatch). In `search-only` / `offline` mode (or when `check_urls.py` returns `ENV-ZERO-ONLINE-VERIFIED`), set `zero_online=true`: snapshot sources are capped at `来源说法`/`存疑`, never `已核实事实`, and cannot back `s1`. `raw/` cache reuse needs one independent re-verification in the current run or an "inherited from cache (date)" note.

## Delivery checklist

Research-stage deliveries; run in order.

1. **Excerpts and validation.** Run `sync_excerpts.py` (again after any card change), then `--check-only --strict` until clean. After 3 fix-and-retry rounds, stop and show the user the remaining messages verbatim; never loosen or delete data to pass.
2. **URL gate.** `python -X utf8 <SKILL_DIR>/renderer/check_urls.py <WORK_DIR>/report.json --fact-cards <WORK_DIR>/fact-cards.json --manifest <WORK_DIR>/raw/manifest.json --recheck --strict` (for `sec.gov` / EDGAR, pass `--user-agent "Name email@example.com"` or SEC returns 403; `--json` is optional; `--insecure` is a comparison tool only, there is no `-k`).

   | verdict | action | blocks delivery |
   |---|---|---|
   | OK | none | no |
   | OK-DEGRADED (passed the `--recheck` chain) | keep the URL; copy the actual route into the source's `access_path` and `caliber` (the script does not write back) | no |
   | WARN (403/202/412/429/521, cross-site redirect, timeout, TLS/BAD_ECPOINT interrupted) | re-check once by a different method (WebFetch / mirror); pass → note the route; fail → list as "unverified" in the handoff | no |
   | FAIL / `ENV-ZERO-ONLINE-VERIFIED` (exit code 3 when network-only or 0 URLs verified online) | if `ENV-ZERO-ONLINE-VERIFIED` or every URL fails the same way (e.g. sandbox with no outbound network), **do NOT retry or swap URLs**: set `meta.online_verification.zero_online=true`, cap snapshot sources at `来源说法`/`存疑` (no `s1`), disclose on line 1 of handoff, and list unverified sources. A lone FAIL → re-check once as for WARN | no (when capped), must be handled |
   | SUSPECT-DEAD (404/410) / SUSPECT-SOFT404 (200 dead-page title) / SUSPECT-REDIRECT (article → site root) / `FAIL-LIVE-MISMATCH` (`--strict` on direct+tls+200 checkable mismatch) (exit code 1) | fabrication or live-content mismatch: re-find the URL from its research card; replace only when confirmed dead. Downgrade only via structured `recheck_evidence` (or `method: "page-changed"` with dual 12-hex hashes or a verifiable archive URL); any URL in `result` is probed live and rejected if unreachable | yes |
   | `底稿` FAIL rows (URL not in a card, raw missing/empty, excerpt mismatch, `evidence_ref` mismatch; exit code 1) | fix `fact-cards.json` / `raw/manifest.json`, rerun `sync_excerpts.py`; never edit around it | yes |

   Never swap a link on WARN alone. Environment limits go in the `caliber` column, never in `identity`. `tier=second` + `identity=已核实事实` raises a validation warning: explain a legitimate exception in `caliber`, do not re-label. `origin_group` groups same-origin reposts (§6); `access_path` records the actual route and never grants an exemption.
3. **Deliverable render.** The command in "How to render". The gap gate (`--gap-list`) runs inside it after validation and before rendering. Zero validation errors/warnings (`校验失败` / `校验警告`): a validation warning means the data violates the spec and blocks `--strict`; never deliver a report that carries validation warnings. Non-blocking `REVIEW:` lines (`exit 0`) are content-audit prompts: inspect each one and either tighten the over-reaching claim or justify keeping it in the handoff — never delete valid facts or strip boundary notes merely to silence `REVIEW:`. Do not run `gap_fidelity_check.py` separately for deliveries (debug only: `gap_fidelity_check.py <gap-list.json> <report.json>`). `GAP-GATE-SKIPPED:` on stderr during `--check-only`, batch re-render or old-draft re-validation is expected, not an error.
4. **Smoke test.** With a browser tool: open the HTML and confirm navigation, search, Markdown export and charts. Without one: run `python -X utf8 <SKILL_DIR>/renderer/render.py --smoke <WORK_DIR>/report.html` (cross-platform; checks UTF-8/LF, zero residual renderer tokens, all five modules and bidirectional citation closure). Say in the handoff that the visual check was not performed.
5. **Handoff (≤10 lines).** Send the HTML file, then state: any `<WORK_DIR>` mapping on line 1; the locked legal entity, network mode (`direct`/`search-only`/`offline`) and §11 defaults applied; gate results (validation 0 warnings / `REVIEW:` responses / URL gate counts with access paths & unverified list / gap+coverage gate & `profile_inferred` / `manifest.json` sha256 & entry count if present); up to 5 top gaps from `gap-list.json`; anything not run and why.
6. **`run-log.json`** is required only for benchmark runs (spec §8.1). If produced, write `null` for any field you cannot measure; never estimate.

## Boundaries

- **Two-stage scope.** This skill covers the research stage (governed by `research-discipline-spec.md`) and the rendering stage. Research discipline is mandatory; the renderer validates and renders its output. When invoked without an existing `.json` file, start at the research stage — do not stop at rendering.
- `renderer/skeleton.html` is a frozen artifact guarded by `R20` (LF-normalized SHA-256 + 6-token contract + context-anchor checks). Layout-change requests are out of scope here: say so.
- Changing the renderer, skeleton or scripts: read [`MAINTAINING.md`](MAINTAINING.md) first (`test_renderer.py`, `fuzz_renderer.py` and `compare.py` gates). Routine report deliveries do not touch any of these.
- Do not commit or transmit internal research notes (`raw/`, `fact-cards.json`, `gap-list.json`, `run-log.json`); only the contract-conformant JSON enters the renderer.
- **People data.** The subject is the company as an entity. For executives and shareholders use public professional facts only (title, tenure, filings, published bios). Do not collect or report home addresses, personal phone/email, ID numbers, family details or unrelated social content, and do not use login-walled or paywall-bypassed sources. If the real target is a private individual or sole proprietor, stop and ask.
- **Outbound requests.** Verification scripts issue only GET requests for URLs already in the report. No authenticated or state-changing requests.
