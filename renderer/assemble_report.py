#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""assemble_report.py — Minimal pure top-level JSON merger for chunked report authoring (skill v2.6.0).

Usage:
  python -X utf8 renderer/assemble_report.py <part1.json> <part2.json> ... -o <report.json>

Rules (deliberately minimal; all semantic validation stays in render.py --strict):
  1. Each input part must be a UTF-8 JSON object (BOM tolerated via utf-8-sig).
  2. Duplicate top-level keys across parts are rejected (exit 1).
  3. If `sources.items` is present, duplicate `id` values are rejected (exit 1).
  4. Writes merged JSON atomically as UTF-8 with LF newlines (exit 0).
"""
import argparse
import json
import os
import pathlib
import sys


def _fail(msg, code=2):
    print("assemble_report: " + msg, file=sys.stderr)
    sys.exit(code)


def main():
    for s in (sys.stdout, sys.stderr):
        if hasattr(s, "reconfigure"):
            try:
                s.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass
    ap = argparse.ArgumentParser(prog="assemble_report.py", description="Merge chunked report.json parts.")
    ap.add_argument("parts", nargs="+", help="Two or more partial JSON object files")
    ap.add_argument("-o", "--output", required=True, help="Output merged report.json path")
    a = ap.parse_args()

    merged = {}
    owners = {}
    for p_str in a.parts:
        p = pathlib.Path(p_str)
        try:
            obj = json.loads(p.read_text(encoding="utf-8-sig"))
        except (OSError, ValueError) as e:
            _fail("cannot read part '%s': %s" % (p_str, e), 2)
        if not isinstance(obj, dict):
            _fail("part '%s' top level must be a JSON object" % p_str, 2)
        for k, v in obj.items():
            if k in merged:
                _fail("duplicate top-level key %r in '%s' (already defined in '%s')"
                      % (k, p_str, owners[k]), 1)
            merged[k] = v
            owners[k] = p_str

    src = merged.get("sources")
    if isinstance(src, dict) and isinstance(src.get("items"), list):
        seen = set()
        for i, it in enumerate(src["items"]):
            sid = it.get("id") if isinstance(it, dict) else None
            if isinstance(sid, str):
                if sid in seen:
                    _fail("duplicate source id %r at sources.items[%d]" % (sid, i), 1)
                seen.add(sid)

    out_p = pathlib.Path(a.output)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    tmp = out_p.with_name(out_p.name + ".tmp")
    raw = (json.dumps(merged, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    try:
        tmp.write_bytes(raw)
        os.replace(str(tmp), str(out_p))
    except OSError as e:
        try:
            tmp.unlink()
        except OSError:
            pass
        _fail("cannot write '%s': %s" % (a.output, e), 2)
    print("ASSEMBLED: %s (%d parts, %d keys, %d bytes)"
          % (a.output, len(a.parts), len(merged), len(raw)))


if __name__ == "__main__":
    main()
