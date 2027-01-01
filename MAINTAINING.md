# Maintaining enterprise-research-skill

Read this only when you change the renderer, the skeleton, the scripts, the spec or `SKILL.md`. Routine report deliveries never need it.

## 1. Release gates (any renderer, skeleton or script change)

```bash
python renderer/test_renderer.py                       # attack-surface + structure self-check; exit 0 = all pass
python renderer/test_renderer.py <baseline1.html> ...  # plus equivalence regression against baselines
for S in 20261022 1 777 42; do python renderer/fuzz_renderer.py --cases 2000 --seed $S; done   # zero defects each
```

Do not copy item counts into this file or into `SKILL.md`; they go stale. The suite's own exit code is the gate.

## 2. Equivalence comparison

```bash
python renderer/compare.py <rendered.html> <baseline.html>
```

Compares verbatim text, source sets per page, chart labels (not coordinates) and the registered baseline normalizations. It has no argparse: `--help` is read as a file path and fails. Always pass two file paths.

## 3. Skeleton freezing

`renderer/skeleton.html` is the single frozen HTML template source in the public repository, guarded by `R20` in `test_renderer.py` (LF-normalized SHA-256 hash, exact 6-token set `COMPANY_NAME / SHORT / ANCHOR_DATE / SEARCH_HINT / SIDENAV / BODY`, and the 4 context-escaped sentinel anchors). After any authorized template update, update the `R20` SHA-256 lock in the same commit, re-render `samples/*.html`, and audit every `compare.py` diff before committing.

## 4. Strings in `SKILL.md` that `test_renderer.py` checks (do not break)

- **R22.** `SKILL.md` must contain, verbatim: `## Two-stage workflow`, `research-discipline-spec.md`, `Research-stage checklist (mandatory)` (full heading text), `Two-stage scope`. It must not contain any of: `performs no research`, `performs **no research**`, `report generation stage only`, `user's own research workflow`, `upstream of this skill`, `reference material only`, `不做研究`, `只做渲染`, `仅覆盖"报告生成段"`, `使用者自己的研究工作流`.
- **R27.** The heading `## Contract pitfalls (the seven that cause rework)` must keep its form, and the English number word in it must equal the number of `1. **...**` style entries under it. Currently seven.
- After editing `SKILL.md`, run `python renderer/test_renderer.py` before committing. Keep the default entry "every run starts at the research stage" above and apart from the render-only branch: putting render-only first has made cold-start models skip research.

## 5. Code-side state that `SKILL.md` assumes

`SKILL.md` is written for the post-fix state below. If one item is not yet true in the code, adjust `SKILL.md` in the same commit rather than leaving it ahead of the code.

| Assumption | Where it shows up in `SKILL.md` |
|---|---|
| `gap_lib.py`: a `basic_info:<label>` carrier accepts "未公开披露", "环境限制不可达", "未公开" or "未查到" in `value_html` (exact 4-marker set; bare "未披露" is not accepted) | pitfall 5 (environment-limited wording; no `text:` workaround) |
| `render.py --gap-list` prints gap warnings and, under `--strict`, fails on them | "How to render" single entry point; Delivery item 3 |
| `render.py` enforces §7.1 five-word `identity` vocabulary, `points[].label` four-word enum + `--strict` required label pairs (`s1–s3`: `{怎么跟进, 改变条件}`; `s4`: `改变条件 + (说明|为什么值得关注)`), paragraph-level unattributed-assertion + disclaimer-patch co-occurrence block under `--strict`, tightened `s1` evidence predicate (`已核实事实` or `tier=first + 来源说法`), future-date gate (`≤ today+1d`, event `time ≤ anchor_date`), weighted excerpt length (`CJK=1, other=0.5`), distinct non-blocking `REVIEW:` prefix, `<details>` collapsible source excerpts, and `--smoke <report.html>` | Input contract; Research rules; Delivery items 1, 3 & 4 |
| `check_urls.py` restricts probes/redirects to `http(s)` schemes; supports `--recheck`, `--fact-cards`, `--offline`, `--user-agent`, `--json`; reads up to 128 KB body for `SUSPECT-SOFT404` and live `content_check`, verifies mirror URLs in `recheck_evidence`, decodes UTF-8/UTF-16/GB18030 + NFKC/Markdown archives with weighted excerpt length, and exits `3` when zero URLs verify online (`ENV-ZERO-ONLINE-VERIFIED`) | Delivery item 2 |
| `examples/` and `samples/` use the five-word identity vocabulary (已核实事实 / 来源说法 / 推断 / 观点 / 存疑) | Input contract |
| Spec §8.1: `run-log.json` is required only for benchmark runs | Delivery item 6 |
| `renderer/sync_excerpts.py` exists (exit 0 in sync, 1 missing or out of sync — never writes when any source lacks a usable card, 2 invalid input) | pitfall 7; Research rules; Delivery item 1 |

## 6. Regression cases for `sync_excerpts.py`

- `source_ids` given as the string `"E10"` must not match source `E1` (card ignored, warning on stderr).
- An excerpt that is shorter than 30 chars after `strip()`, missing, or non-string is unusable.
- An excerpt equal to the source's `caliber` after `strip()` is unusable, and another card for the same source is still tried.
- Non-object card, non-object source item, and a top-level scalar all exit 2 with no traceback.
- Output contains no CR bytes on Windows (explicit `newline="\n"`).
- `--check` exits 1 when `changed > 0` or any source lacks a usable card, and exits 0 only when fully in sync.
- All-or-nothing atomic semantics: when any source lacks a usable card (`problems` non-empty), default mode also exits 1 without writing, leaving the original `report.json` byte-for-byte unchanged (same fail-without-writing principle as `render.py`).

## 7. Future backlog (not required by `SKILL.md`)

- `render.py`: optionally merge >3 repeated identical warnings when running non-strict interactive checks.
- `compare.py`, `test_renderer.py`: add argparse so `--help` does not traceback or start the whole suite.
