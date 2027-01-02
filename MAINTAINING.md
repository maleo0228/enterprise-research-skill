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

`renderer/skeleton.html` is the single frozen HTML template source in the public repository, guarded by `R20` in `test_renderer.py` (LF-normalized SHA-256 hash, exact 6-token set `COMPANY_NAME / SHORT / ANCHOR_DATE / SEARCH_HINT / SIDENAV / BODY`, and the 5 exact context anchors including `<title>`). After any authorized template update, update the `R20` SHA-256 lock in the same commit, re-render `samples/*.html`, and audit every `compare.py` diff before committing.

Note for `R37g` desensitization hash scan: the Chinese n-gram scan window is `2..8` characters and the ASCII token window is `4..24` letters. Any private/internal term hashed into `_FORBIDDEN_SHA24` must have length within these windows.

## 4. Strings in `SKILL.md` that `test_renderer.py` checks (do not break)

- **R22.** `SKILL.md` must contain, verbatim: `## Two-stage workflow`, `research-discipline-spec.md`, `Research-stage checklist (mandatory)` (full heading text), `Two-stage scope`. It must not contain any of: `performs no research`, `performs **no research**`, `report generation stage only`, `user's own research workflow`, `upstream of this skill`, `reference material only`, `不做研究`, `只做渲染`, `仅覆盖"报告生成段"`, `使用者自己的研究工作流`.
- **R27.** The heading `## Contract pitfalls (the seven that cause rework)` must keep its form, and the English number word in it must equal the number of `1. **...**` style entries under it. Currently seven.
- After editing `SKILL.md`, run `python renderer/test_renderer.py` before committing. Keep the default entry "every run starts at the research stage" above and apart from the render-only branch: putting render-only first has made cold-start models skip research.

## 5. Code-side state that `SKILL.md` assumes

`SKILL.md` is written for the post-fix state below. If one item is not yet true in the code, adjust `SKILL.md` in the same commit rather than leaving it ahead of the code.

| Assumption | Where it shows up in `SKILL.md` |
|---|---|
| `gap_lib.py`: `basic_info:<label>` accepts exact 4-marker set ("未公开披露" / "环境限制不可达" / "未公开" / "未查到"); `{gaps, coverage}` ledger infers `profile_inferred` + adjacent overlays from `report.json` (`--strict` requires `coverage`, `gaps`+`items` conflict exits 2); weighted excerpt length counts CJK/Kana/digits = 1.0, Latin/other = 0.5 (`>= 30.0`) | pitfall 5 & 7; Input contract; Delivery item 3 |
| `render.py` (`v0.17` + `rules_v26.py`): enforces §7.1 five-word `identity`, `points[].label` four-word enum + `--strict` combinations, H1/M2 offline & manifest identity cap (`zero_online=true` or `search-snapshot`/`host-summary` forbids `已核实事实` and `s1`), H2–H6 prose/English ASSERT-PATCH/superlative/forward-looking/vague change-condition/host-tool-name gates, H4 Latin brand + domain `s1` anchors, future-date gate, distinct `REVIEW:` prefix, `<details>` source excerpts, `--manifest`, and `--smoke` | Input contract; Research rules; Delivery items 1, 3 & 4 |
| `check_urls.py`: restricts probes/redirects to `http(s)`; supports `--recheck`, `--fact-cards`, `--manifest`, `--strict`, `--offline`, `--user-agent`, `--json`; streams up to 2 MiB with 7 anti-false-positive filters (binary, captcha, dynamic URL, snapshot-derived, JSON `\uXXXX` decode, short shell, truncation), blocks `FAIL-LIVE-MISMATCH` under `--strict` only for `direct+tls+200` (exempted only by verified `page-changed`), computes `live_hash`, verifies `evidence_ref`, and exits `3` on `ENV-ZERO-ONLINE-VERIFIED` | Delivery item 2 |
| `renderer/evidence.py` (`fetch` / `save` / `verify`) maintains `raw/manifest.json` (invariants I1–I8, `network_mode`, `pdf-text-extracted` dual archive); `renderer/assemble_report.py` merges chunked top-level JSON parts cleanly | Input contract; Research rules |
| `examples/` and `samples/` use the five-word identity vocabulary (已核实事实 / 来源说法 / 推断 / 观点 / 存疑) | Input contract |
| Spec §8.1: `run-log.json` is required only for benchmark runs | Delivery item 6 |
| `renderer/sync_excerpts.py` exists (exit 0 in sync, 1 missing/ambiguous without `primary: true` or out of sync — all-or-nothing, 2 invalid input) | pitfall 7; Research rules; Delivery item 1 |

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
