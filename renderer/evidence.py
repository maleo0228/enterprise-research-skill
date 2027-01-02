#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""evidence.py — Content-addressed evidence archival & manifest verifier (v0.1.0, skill v2.6.0).

Python 3.8+ standard library only. Enforces invariants I1–I8:
  I1  `save` strictly rejects `direct` (and alias `fetch`); `direct` is written only by `fetch`.
      In `search-only` / `offline` network_mode, `fetch` exits 3 and `save` accepts only
      `search-snapshot` | `host-summary`.
  I2  Wire bytes written with binary `wb` verbatim; sha256 computed on exact wire bytes
      (no transcoding, no BOM strip, no newline rewrite).
  I3  Filename `raw/<safe_domain>__<sha256[:12]>.<ext>` (Windows reserved names prefixed `_`).
  I4  Self-verifying filename hash prefix == actual file sha256[:12] == manifest sha256.
  I5  All manifest paths are strictly POSIX relative under `raw/` (no absolute / `..` / drive).
  I6  `pdf-text-extracted` requires dual archive: `%PDF-` binary + extracted text, both hashed.
  I7  Idempotent on same URL + same sha256; same URL + new content appends immutable entry.
  I8  `tls_verified=false` only under `--allow-insecure-tls`; `ua_mode` & `fetched_at` mandatory.

Exit codes:
  0  success
  1  integrity / verification failure (tampered raw, bad %PDF-, >max-bytes, missing manifest under --strict)
  2  invalid usage / malformed input / forbidden method / unsafe path / non-UTF8 or BOM/CRLF manifest
  3  network failure (`fetch` only, or `fetch` called under search-only/offline mode)
"""
import argparse
import datetime
import hashlib
import json
import os
import pathlib
import re
import socket
import ssl
import sys
import urllib.error
import urllib.parse
import urllib.request

TOOL_VERSION = "v0.1.0"
VALID_METHODS = ("direct", "host-summary", "search-snapshot", "api-response", "pdf-text-extracted")
SAVE_METHODS = ("host-summary", "search-snapshot", "api-response", "pdf-text-extracted")
VALID_NET_MODES = ("direct", "search-only", "offline")
WIN_RESERVED = frozenset(
    ["con", "prn", "aux", "nul"]
    + ["com%d" % i for i in range(1, 10)]
    + ["lpt%d" % i for i in range(1, 10)]
)
RELPATH_RE = re.compile(r"^raw/[A-Za-z0-9._-]+(/[A-Za-z0-9._-]+)*$")
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
FNAME_HASH_RE = re.compile(r"__([0-9a-f]{12})(?:\.[A-Za-z0-9]+)?$")
PLAIN_UA = "Mozilla/5.0"
BROWSER_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)
_ORIG_URLOPEN = urllib.request.urlopen


def _configure_stdio():
    for s in (sys.stdout, sys.stderr):
        if hasattr(s, "reconfigure"):
            try:
                s.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def _fail(msg, code=2):
    print("evidence.py: " + msg, file=sys.stderr)
    sys.exit(code)


def _now_iso():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _safe_domain(url):
    sp = urllib.parse.urlsplit(url)
    host = (sp.hostname or "unknown").lower()
    safe = re.sub(r"[^a-z0-9.-]+", "-", host).strip(".-") or "unknown"
    first = safe.split(".", 1)[0]
    if first in WIN_RESERVED:
        safe = "_" + safe
    return safe


def _ext_from(content_type, url="", fallback="bin"):
    ct = (content_type or "").split(";", 1)[0].strip().lower()
    mapping = {
        "text/html": "html",
        "application/xhtml+xml": "html",
        "application/pdf": "pdf",
        "application/json": "json",
        "text/plain": "txt",
        "application/xml": "xml",
        "text/xml": "xml",
        "text/markdown": "md",
        "text/csv": "csv",
    }
    if ct in mapping:
        return mapping[ct]
    path_s = urllib.parse.urlsplit(url).path if url else ""
    suf = pathlib.Path(path_s).suffix.lower().lstrip(".")
    if suf in ("html", "htm", "pdf", "json", "txt", "xml", "md", "csv"):
        return "html" if suf == "htm" else suf
    return fallback


def _validate_http_url(url):
    if not isinstance(url, str):
        return False
    sp = urllib.parse.urlsplit(url)
    return sp.scheme.lower() in ("http", "https") and bool(sp.netloc)


def _is_safe_relpath(p):
    if not isinstance(p, str):
        return False
    if "\\" in p or ".." in p.split("/") or p.startswith("/") or ":" in p:
        return False
    return bool(RELPATH_RE.match(p))


def _atomic_write_json(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    raw = (json.dumps(obj, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    try:
        with open(tmp, "wb") as f:
            f.write(raw)
        os.replace(str(tmp), str(path))
    except OSError as e:
        try:
            os.remove(str(tmp))
        except OSError:
            pass
        _fail("cannot write '%s': %s" % (path, e), 2)


def _load_manifest(manifest_path, allow_missing=True):
    if not manifest_path.is_file():
        if allow_missing:
            return None
        return None
    try:
        raw_b = manifest_path.read_bytes()
    except OSError as e:
        _fail("cannot read manifest '%s': %s" % (manifest_path, e), 2)
    if raw_b.startswith(b"\xef\xbb\xbf"):
        _fail("manifest '%s' has UTF-8 BOM (forbidden; must be pure UTF-8/LF)" % manifest_path, 2)
    if b"\r\n" in raw_b or b"\r" in raw_b:
        _fail("manifest '%s' contains CR/CRLF (forbidden; must be pure LF)" % manifest_path, 2)
    try:
        obj = json.loads(raw_b.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as e:
        _fail("manifest '%s' is not valid UTF-8 JSON: %s" % (manifest_path, e), 2)
    if not isinstance(obj, dict) or not isinstance(obj.get("entries"), list):
        _fail("manifest '%s' must be an object with an 'entries' array" % manifest_path, 2)
    return obj


def _init_manifest(network_mode="direct"):
    return {
        "manifest_version": "1",
        "tool": "evidence.py",
        "tool_version": TOOL_VERSION,
        "network_mode": network_mode,
        "entries": [],
    }


def _write_blob_content_addressed(work_dir, domain, ext, data_bytes):
    sha = hashlib.sha256(data_bytes).hexdigest()
    rel = "raw/%s__%s.%s" % (domain, sha[:12], ext)
    if not _is_safe_relpath(rel):
        _fail("generated unsafe relative path: %r" % rel, 2)
    dst = work_dir / rel
    dst.parent.mkdir(parents=True, exist_ok=True)
    if not dst.exists():
        tmp = dst.with_name(dst.name + ".tmp")
        try:
            with open(tmp, "wb") as f:
                f.write(data_bytes)
            os.replace(str(tmp), str(dst))
        except OSError as e:
            try:
                os.remove(str(tmp))
            except OSError:
                pass
            _fail("cannot write raw blob '%s': %s" % (dst, e), 2)
    return rel, sha, len(data_bytes)


def _find_duplicate_entry(entries, url, sha, method, binary_sha=None):
    for e in entries:
        if (e.get("url") == url and e.get("sha256") == sha
                and e.get("method") == method and e.get("binary_sha256") == binary_sha):
            return e
    return None


def _next_entry_id(entries, url, sha, method):
    seed = "%s|%s|%s|%d" % (url, sha, method, len(entries))
    return "ev_" + hashlib.sha256(seed.encode("utf-8")).hexdigest()[:12]


class _HttpOnlyRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not _validate_http_url(newurl):
            raise urllib.error.URLError("UNSUPPORTED-REDIRECT-SCHEME")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _parse_ua_mode(raw_mode):
    if raw_mode == "browser":
        return "browser", BROWSER_UA
    if raw_mode == "plain":
        return "plain", PLAIN_UA
    if raw_mode.startswith("contact:") and len(raw_mode) > 8:
        return "contact", raw_mode[8:].strip()
    _fail("invalid --user-agent-mode %r (expected browser | plain | contact:<str>)" % raw_mode, 2)


def cmd_fetch(a):
    if not _validate_http_url(a.url):
        _fail("fetch requires an http(s) URL, got %r" % a.url, 2)
    if a.network_mode in ("search-only", "offline"):
        _fail("network_mode=%s forbids direct fetch (exit 3)" % a.network_mode, 3)
    if a.max_bytes <= 0:
        _fail("--max-bytes must be positive", 2)
    ua_mode, ua_str = _parse_ua_mode(a.user_agent_mode)
    work_dir = pathlib.Path(a.work_dir).resolve()
    manifest_p = work_dir / "raw" / "manifest.json"
    manifest = _load_manifest(manifest_p) or _init_manifest(a.network_mode)
    if manifest.get("network_mode") in ("search-only", "offline"):
        _fail("manifest network_mode=%s forbids direct fetch (exit 3)" % manifest.get("network_mode"), 3)

    if a.allow_insecure_tls:
        ctx = ssl._create_unverified_context()
        tls_verified = False
    else:
        ctx = ssl.create_default_context()
        tls_verified = True

    req = urllib.request.Request(a.url, method="GET", headers={"User-Agent": ua_str})
    try:
        if urllib.request.urlopen is not _ORIG_URLOPEN:
            mgr = urllib.request.urlopen(req, timeout=a.timeout, context=ctx)
        else:
            opener = urllib.request.build_opener(
                urllib.request.HTTPHandler(),
                urllib.request.HTTPSHandler(context=ctx),
                _HttpOnlyRedirect(),
            )
            mgr = opener.open(req, timeout=a.timeout)
        with mgr as r:
            final_url = r.geturl()
            if not _validate_http_url(final_url):
                _fail("redirected to forbidden scheme: %r" % final_url, 2)
            status = getattr(r, "status", 200)
            hdrs = getattr(r, "headers", None)
            ctype = (hdrs.get("Content-Type") or "") if hdrs else ""
            chunks = []
            total = 0
            while True:
                buf = r.read(65536)
                if not buf:
                    break
                total += len(buf)
                if total > a.max_bytes:
                    _fail("response exceeded --max-bytes (%d > %d); no partial file kept"
                          % (total, a.max_bytes), 1)
                chunks.append(buf)
            wire_bytes = b"".join(chunks)
    except urllib.error.HTTPError as e:
        _fail("HTTP error %s fetching %s" % (e.code, a.url), 3)
    except (urllib.error.URLError, ssl.SSLError, socket.timeout, OSError) as e:
        _fail("network error fetching %s: %s" % (a.url, e), 3)

    if not wire_bytes:
        _fail("empty response body from %s" % a.url, 1)

    domain = _safe_domain(final_url)
    ext = _ext_from(ctype, final_url, fallback="bin")
    sha_preview = hashlib.sha256(wire_bytes).hexdigest()
    dup = _find_duplicate_entry(manifest["entries"], a.url, sha_preview, "direct")
    if dup is not None and (work_dir / dup["raw_path"]).is_file():
        entry = dup
        reused = True
    else:
        rel, sha, sz = _write_blob_content_addressed(work_dir, domain, ext, wire_bytes)
        entry = {
            "entry_id": _next_entry_id(manifest["entries"], a.url, sha, "direct"),
            "url": a.url,
            "final_url": final_url,
            "method": "direct",
            "fetched_at": _now_iso(),
            "http_status": int(status),
            "content_type": ctype,
            "tls_verified": tls_verified,
            "ua_mode": ua_mode,
            "raw_path": rel,
            "sha256": sha,
            "size_bytes": sz,
            "corr_channel": None,
            "corr_ref": None,
            "parent_entry": None,
        }
        manifest["entries"].append(entry)
        _atomic_write_json(manifest_p, manifest)
        reused = False

    if a.as_json:
        print(json.dumps({"reused": reused, "entry": entry}, ensure_ascii=False, indent=2))
    else:
        print("%s %s -> %s (sha256=%s, %d B)"
              % ("REUSED" if reused else "FETCHED", entry["entry_id"], entry["raw_path"],
                 entry["sha256"][:12], entry["size_bytes"]))


def cmd_save(a):
    if a.method in ("direct", "fetch") or a.method not in SAVE_METHODS:
        _fail("save forbids --method %r (allowed: %s; 'direct' may only be created by fetch)"
              % (a.method, ", ".join(SAVE_METHODS)), 2)
    if not _validate_http_url(a.url):
        _fail("save requires an http(s) --url, got %r" % a.url, 2)
    work_dir = pathlib.Path(a.work_dir).resolve()
    manifest_p = work_dir / "raw" / "manifest.json"
    manifest = _load_manifest(manifest_p) or _init_manifest(a.network_mode)
    eff_mode = a.network_mode if a.network_mode != "direct" else manifest.get("network_mode", "direct")
    if eff_mode in ("search-only", "offline") and a.method not in ("search-snapshot", "host-summary"):
        _fail("network_mode=%s only allows --method search-snapshot|host-summary, got %r"
              % (eff_mode, a.method), 2)
    manifest["network_mode"] = eff_mode

    src_p = pathlib.Path(a.file)
    if not src_p.is_file():
        _fail("input file not found: %r" % a.file, 2)
    data_bytes = src_p.read_bytes()
    if not data_bytes:
        _fail("input file is empty: %r" % a.file, 1)

    domain = _safe_domain(a.url)
    in_ext = src_p.suffix.lower().lstrip(".")
    ext = in_ext if in_ext in ("html", "pdf", "json", "txt", "xml", "md", "csv") else "txt"

    bin_rel, bin_sha = None, None
    if a.method == "pdf-text-extracted":
        if not a.binary or not a.extractor or not a.page_hint:
            _fail("pdf-text-extracted requires --binary, --extractor, and --page-hint", 2)
        bin_p = pathlib.Path(a.binary)
        if not bin_p.is_file():
            _fail("binary PDF not found: %r" % a.binary, 2)
        bin_bytes = bin_p.read_bytes()
        if not bin_bytes.startswith(b"%PDF-"):
            _fail("binary file '%s' lacks %%PDF- header (I6 violation)" % a.binary, 1)
        bin_rel, bin_sha, _ = _write_blob_content_addressed(work_dir, domain, "pdf", bin_bytes)

    sha_preview = hashlib.sha256(data_bytes).hexdigest()
    dup = _find_duplicate_entry(manifest["entries"], a.url, sha_preview, a.method, bin_sha)
    if dup is not None and (work_dir / dup["raw_path"]).is_file():
        entry = dup
        reused = True
    else:
        rel, sha, sz = _write_blob_content_addressed(work_dir, domain, ext, data_bytes)
        entry = {
            "entry_id": _next_entry_id(manifest["entries"], a.url, sha, a.method),
            "url": a.url,
            "method": a.method,
            "fetched_at": _now_iso(),
            "http_status": None,
            "content_type": None,
            "tls_verified": None,
            "ua_mode": "plain",
            "raw_path": rel,
            "sha256": sha,
            "size_bytes": sz,
            "corr_channel": None,
            "corr_ref": None,
            "parent_entry": None,
        }
        if a.method == "pdf-text-extracted":
            entry["binary_path"] = bin_rel
            entry["binary_sha256"] = bin_sha
            entry["extractor"] = a.extractor.strip()[:60]
            entry["page_hint"] = a.page_hint.strip()[:80]
        manifest["entries"].append(entry)
        _atomic_write_json(manifest_p, manifest)
        reused = False

    if a.as_json:
        print(json.dumps({"reused": reused, "entry": entry}, ensure_ascii=False, indent=2))
    else:
        print("%s %s -> %s (method=%s, sha256=%s)"
              % ("REUSED" if reused else "SAVED", entry["entry_id"], entry["raw_path"],
                 entry["method"], entry["sha256"][:12]))


def verify_work_dir(work_dir, cards_path=None, strict=False):
    """Return (errors, warnings, summary_dict). Pure function reusable by check_urls/render."""
    work_dir = pathlib.Path(work_dir).resolve()
    manifest_p = work_dir / "raw" / "manifest.json"
    errors, warnings = [], []
    if not manifest_p.is_file():
        msg = "MANIFEST-MISSING: %s does not exist" % manifest_p.name
        if strict:
            errors.append(msg)
        else:
            warnings.append(msg)
        return errors, warnings, {"manifest_present": False, "entry_count": 0, "manifest_sha256": None}

    raw_b = manifest_p.read_bytes()
    if raw_b.startswith(b"\xef\xbb\xbf") or b"\r" in raw_b:
        return ["manifest.json has BOM or CR/CRLF (must be pure UTF-8/LF)"], warnings, {
            "manifest_present": True, "entry_count": 0, "manifest_sha256": None
        }
    try:
        m = json.loads(raw_b.decode("utf-8"))
    except Exception as e:
        return ["manifest.json invalid UTF-8/JSON: %s" % e], warnings, {
            "manifest_present": True, "entry_count": 0, "manifest_sha256": None
        }
    if not isinstance(m, dict) or not isinstance(m.get("entries"), list):
        return ["manifest.json must contain an 'entries' array"], warnings, {
            "manifest_present": True, "entry_count": 0, "manifest_sha256": None
        }

    m_sha = hashlib.sha256(raw_b).hexdigest()
    seen_eids = set()
    by_path = {}
    for i, e in enumerate(m["entries"]):
        if not isinstance(e, dict):
            errors.append("entries[%d] is not an object" % i)
            continue
        eid = e.get("entry_id")
        if not isinstance(eid, str) or eid in seen_eids:
            errors.append("entries[%d] invalid or duplicate entry_id: %r" % (i, eid))
        else:
            seen_eids.add(eid)
        if e.get("method") not in VALID_METHODS:
            errors.append("entries[%d](%s) invalid method: %r" % (i, eid, e.get("method")))
        if not _validate_http_url(e.get("url")):
            errors.append("entries[%d](%s) invalid http(s) url: %r" % (i, eid, e.get("url")))
        rp = e.get("raw_path")
        sha = e.get("sha256")
        if not _is_safe_relpath(rp):
            errors.append("entries[%d](%s) unsafe raw_path: %r" % (i, eid, rp))
            continue
        if not (isinstance(sha, str) and SHA256_RE.match(sha)):
            errors.append("entries[%d](%s) invalid sha256: %r" % (i, eid, sha))
            continue
        if rp in by_path and by_path[rp] != sha:
            errors.append("entries[%d](%s) manifest replay conflict on %s" % (i, eid, rp))
        by_path[rp] = sha
        fm = FNAME_HASH_RE.search(pathlib.Path(rp).name)
        if not fm or fm.group(1) != sha[:12]:
            errors.append("entries[%d](%s) filename hash prefix mismatch: %s vs %s" % (i, eid, rp, sha[:12]))
        disk = (work_dir / rp).resolve()
        try:
            disk.relative_to(work_dir)
        except ValueError:
            errors.append("entries[%d](%s) path escapes work_dir: %s" % (i, eid, rp))
            continue
        if not disk.is_file():
            errors.append("entries[%d](%s) missing raw file: %s" % (i, eid, rp))
        else:
            actual_b = disk.read_bytes()
            actual_sha = hashlib.sha256(actual_b).hexdigest()
            if actual_sha != sha:
                errors.append("entries[%d](%s) sha256 mismatch on %s (manifest=%s actual=%s)"
                              % (i, eid, rp, sha[:12], actual_sha[:12]))
            if e.get("size_bytes") != len(actual_b):
                errors.append("entries[%d](%s) size_bytes mismatch on %s" % (i, eid, rp))

        if e.get("method") == "pdf-text-extracted":
            bp, bsha = e.get("binary_path"), e.get("binary_sha256")
            if not (_is_safe_relpath(bp) and isinstance(bsha, str) and SHA256_RE.match(bsha)):
                errors.append("entries[%d](%s) pdf-text-extracted missing valid binary_path/binary_sha256" % (i, eid))
            else:
                bdisk = (work_dir / bp).resolve()
                if not bdisk.is_file():
                    errors.append("entries[%d](%s) missing PDF binary: %s" % (i, eid, bp))
                else:
                    bb = bdisk.read_bytes()
                    if not bb.startswith(b"%PDF-"):
                        errors.append("entries[%d](%s) binary_path lacks %%PDF- header: %s" % (i, eid, bp))
                    if hashlib.sha256(bb).hexdigest() != bsha:
                        errors.append("entries[%d](%s) binary_sha256 mismatch on %s" % (i, eid, bp))
            if not str(e.get("page_hint") or "").strip():
                errors.append("entries[%d](%s) pdf-text-extracted missing page_hint" % (i, eid))

    if cards_path:
        cp = pathlib.Path(cards_path)
        if not cp.is_file():
            errors.append("cards file not found: %s" % cards_path)
        else:
            try:
                cdata = json.loads(cp.read_text(encoding="utf-8-sig"))
                clist = cdata.get("items", []) if isinstance(cdata, dict) else cdata
                for ci, c in enumerate(clist if isinstance(clist, list) else []):
                    if not isinstance(c, dict):
                        continue
                    crp = str(c.get("raw_path") or "").replace("\\", "/")
                    if crp and crp not in by_path:
                        errors.append("fact-cards[%d](%s) raw_path %r not registered in manifest.json"
                                      % (ci, c.get("id", "?"), crp))
            except Exception as e:
                errors.append("cards unreadable: %s" % e)

    return errors, warnings, {
        "manifest_present": True,
        "network_mode": m.get("network_mode", "direct"),
        "entry_count": len(m["entries"]),
        "manifest_sha256": m_sha,
    }


def cmd_verify(a):
    work_dir = pathlib.Path(a.work_dir).resolve()
    mp = work_dir / "raw" / "manifest.json"
    if mp.is_file():
        # Enforce exit 2 on BOM/CRLF/invalid JSON directly
        _load_manifest(mp, allow_missing=False)
    errs, warns, info = verify_work_dir(work_dir, cards_path=a.cards, strict=a.strict)
    if a.as_json:
        print(json.dumps({"ok": not errs, "errors": errs, "warnings": warns, **info}, ensure_ascii=False, indent=2))
    else:
        for w in warns:
            print("WARN: " + w, file=sys.stderr)
        if errs:
            for e in errs:
                print("FAIL: " + e, file=sys.stderr)
        else:
            print("VERIFY-OK: %d entries, network_mode=%s, manifest_sha256=%s"
                  % (info["entry_count"], info.get("network_mode"), (info["manifest_sha256"] or "-")[:16]))
    sys.exit(0 if not errs else 1)


def main():
    _configure_stdio()
    ap = argparse.ArgumentParser(prog="evidence.py", description="Content-addressed evidence archive & manifest tool.")
    sub = ap.add_subparsers(dest="cmd", required=True)

    pf = sub.add_parser("fetch", help="Fetch URL directly, write wire bytes to raw/, update manifest.json")
    pf.add_argument("url")
    pf.add_argument("--work-dir", required=True)
    pf.add_argument("--user-agent-mode", default="browser")
    pf.add_argument("--allow-insecure-tls", action="store_true")
    pf.add_argument("--timeout", type=int, default=12)
    pf.add_argument("--max-bytes", type=int, default=31457280)
    pf.add_argument("--network-mode", default="direct", choices=VALID_NET_MODES)
    pf.add_argument("--json", dest="as_json", action="store_true")
    pf.set_defaults(func=cmd_fetch)

    ps = sub.add_parser("save", help="Save non-direct captured artifact into raw/ and register in manifest.json")
    ps.add_argument("file")
    ps.add_argument("--url", required=True)
    ps.add_argument("--work-dir", required=True)
    ps.add_argument("--method", required=True, help="host-summary | search-snapshot | api-response | pdf-text-extracted")
    ps.add_argument("--binary", help="Original PDF binary path (required for pdf-text-extracted)")
    ps.add_argument("--extractor", help="Extractor name (required for pdf-text-extracted)")
    ps.add_argument("--page-hint", help="Page/section hint (required for pdf-text-extracted)")
    ps.add_argument("--network-mode", default="direct", choices=VALID_NET_MODES)
    ps.add_argument("--json", dest="as_json", action="store_true")
    ps.set_defaults(func=cmd_save)

    pv = sub.add_parser("verify", help="Verify raw/ files against raw/manifest.json (and optional fact-cards.json)")
    pv.add_argument("work_dir")
    pv.add_argument("--cards", help="Optional fact-cards.json path")
    pv.add_argument("--strict", action="store_true")
    pv.add_argument("--json", dest="as_json", action="store_true")
    pv.set_defaults(func=cmd_verify)

    a = ap.parse_args()
    a.func(a)


if __name__ == "__main__":
    main()
