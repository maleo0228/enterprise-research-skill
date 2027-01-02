#!/usr/bin/env python3
"""sync_excerpts.py -- copy fact-card excerpts into report.json sources (spec 7.2).

Spec 7.2: `sources.items[].excerpt` must be DERIVED from the matching fact
card, never retyped. This script does the derivation mechanically, verbatim.

Usage:
    python sync_excerpts.py <fact-cards.json> <report.json> [--check]

Matching rules (aligned with render.py's excerpt validation):
  * a card matches a source when the source id is an element of the card's
    `source_ids` LIST (exact element equality; "E1" never matches "E10").
    A card whose `source_ids` is not a list is ignored and reported on stderr.
  * the card is usable when len(excerpt.strip()) >= 30 AND
    excerpt.strip() != source.caliber.strip().
  * several usable cards: the one whose `url` equals the source's url/url2
    wins, otherwise the first in file order.
The excerpt is written verbatim (not stripped).

Default: rewrite report.json in place (UTF-8, LF newlines, indent=2,
non-ASCII kept, key order kept; written atomically), ALL-OR-NOTHING: if any
source lacks a usable card, nothing is written and report.json stays untouched.
--check: change nothing; report whether report.json is in sync.

Exit codes:
  0  every source has an excerpt and report.json is in sync
  1  some source has no usable card (report.json left byte-identical, also
     without --check), or (--check) report.json is not in sync
  2  unreadable / structurally invalid input (clean message, no traceback)
Standard library only, no network.
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gap_lib import excerpt_length_ok  # noqa: E402

MIN_LEN = 30


def fail(msg):
    print(f"sync_excerpts: {msg}", file=sys.stderr)
    sys.exit(2)


def load(path, what):
    try:
        with open(path, encoding="utf-8-sig") as f:  # tolerate a Windows BOM
            return json.load(f)
    except (OSError, ValueError) as e:
        fail(f"cannot read {what} '{path}': {e}\n"
             "hint: pass absolute paths; relative paths resolve against the "
             f"current working directory ({os.getcwd()}).")


def text(x):
    """Return x if it is a str, else ''."""
    return x if isinstance(x, str) else ""


def normalize_cards(raw):
    if isinstance(raw, dict):
        raw = raw.get("items")
        if raw is None:
            fail("fact-cards object has no 'items' list")
    if not isinstance(raw, list):
        fail("fact-cards must be a JSON array or an object with an 'items' array")
    for i, c in enumerate(raw):
        if not isinstance(c, dict):
            fail(f"fact-cards[{i}] must be an object, got {type(c).__name__}")
    return raw


def get_sources(report):
    if not isinstance(report, dict):
        fail("report.json top level must be an object")
    src = report.get("sources")
    if not isinstance(src, dict) or not isinstance(src.get("items"), list):
        fail("report has no sources.items array (is this a report.json?)")
    for i, s in enumerate(src["items"]):
        if not isinstance(s, dict):
            fail(f"sources.items[{i}] must be an object, got {type(s).__name__}")
    return src["items"]


def write_atomic(path, obj):
    tmp = path + ".tmp"
    try:
        with open(tmp, "w", encoding="utf-8", newline="\n") as f:
            json.dump(obj, f, ensure_ascii=False, indent=2)
            f.write("\n")
        os.replace(tmp, path)
    except OSError as e:
        try:
            os.remove(tmp)
        except OSError:
            pass
        fail(f"cannot write '{path}': {e}")


def main():
    for _stream in (sys.stdout, sys.stderr):
        if hasattr(_stream, "reconfigure"):
            try:
                _stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("fact_cards")
    ap.add_argument("report_json")
    ap.add_argument("--check", action="store_true",
                    help="change nothing; exit 1 if report.json is not in sync")
    a = ap.parse_args()

    cards = normalize_cards(load(a.fact_cards, "fact-cards"))
    report = load(a.report_json, "report")
    items = get_sources(report)

    ignored = [str(c.get("id", f"#{i}")) for i, c in enumerate(cards)
               if "source_ids" in c and not isinstance(c["source_ids"], list)]
    if ignored:
        print("sync_excerpts: warning: source_ids is not a list, card ignored: "
              + ", ".join(ignored), file=sys.stderr)

    changed, problems = 0, []
    for i, s in enumerate(items):
        sid = s.get("id")
        if not isinstance(sid, str) or not sid:
            problems.append(f"sources.items[{i}]: missing string id")
            continue
        hits = [c for c in cards
                if isinstance(c.get("source_ids"), list) and sid in c["source_ids"]]
        if not hits:
            problems.append(f"{sid}: no card lists it in source_ids")
            continue
        caliber = text(s.get("caliber")).strip()
        usable = []
        for c in hits:
            ex = text(c.get("excerpt"))
            ok_len, _ = excerpt_length_ok(ex)
            if ok_len and ex.strip() != caliber:
                usable.append(c)
        if not usable:
            problems.append(f"{sid}: card(s) found but excerpt fails length check "
                            "(need >=30 non-whitespace chars, or >=60 chars for English prose), "
                            "missing, or equal to the source's caliber")
            continue
        urls = {u for u in (s.get("url"), s.get("url2")) if isinstance(u, str) and u}
        url_hits = [c for c in usable if text(c.get("url")) in urls]
        if url_hits:
            chosen = url_hits[0]
        elif len(usable) == 1:
            chosen = usable[0]
        else:
            prim = [c for c in usable if c.get("primary") is True]
            if len(prim) == 1:
                chosen = prim[0]
            else:
                problems.append(
                    f"{sid}: {len(usable)} usable cards match without URL match — "
                    "set '\"primary\": true' on exactly one card to disambiguate"
                )
                continue
        new = chosen["excerpt"]
        if s.get("excerpt") != new:
            s["excerpt"] = new
            changed += 1

    if changed and not a.check and not problems:
        write_atomic(a.report_json, report)

    if a.check:
        state = "in sync" if not changed else f"NOT in sync ({changed} source(s) differ)"
        print(f"sync_excerpts: --check: report.json is {state}; "
              f"{len(problems)} source(s) without a usable card")
    elif problems:
        print(f"sync_excerpts: NOT written (all-or-nothing); {changed} pending change(s) discarded; "
              f"{len(problems)} without a usable card")
    else:
        print(f"sync_excerpts: updated {changed} source(s); "
              f"{len(problems)} without a usable card")
    for p in problems:
        print(f"  - {p}", file=sys.stderr)

    sys.exit(1 if (problems or (a.check and changed)) else 0)


if __name__ == "__main__":
    main()
