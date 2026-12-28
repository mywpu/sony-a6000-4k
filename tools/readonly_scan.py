#!/usr/bin/env python3
"""Read-only firmware and Backup.bin analysis toolkit for Sony ILCE-6000 (3.21).

Strictly read-only: never modifies input files or device nodes.
Uses only Python standard library modules.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import struct
import sys
from pathlib import Path

# Default VA load base for A6000 3.21 av-cam.bin (PA 0x83541000 -> VA 0x43541000)
DEFAULT_AVCAM_VA_BASE = 0x43541000

DEFAULT_KEYWORDS = [
    "2160",
    "3840",
    "4k",
    "4K",
    "QFHD",
    "XAVC",
    "AVCHD",
    "colorbar_reso",
    "hdmi_core",
    "VphUpdate",
    "Picture Profile",
    "S-Log",
    "S-Gamut",
    "Cine1",
    "Cine2",
    "Cine3",
    "Cine4",
    "RecLimit",
    "Movie",
]

# Known CXD90014 2160p timing signatures from RE_HDMI.md (active width=3840, height=2160,
# CEA-861 H-totals 4400/5280/5500, V-total 2242/2250).
DEFAULT_H_TOTALS = (4400, 5280, 5500)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def extract_ascii_context(data: bytes, start: int, end: int, pad: int = 24) -> str:
    lo = max(0, start - pad)
    hi = min(len(data), end + pad)
    snippet = data[lo:hi]
    return "".join(chr(b) if 32 <= b < 127 else "." for b in snippet)


def scan_strings(
    data: bytes,
    keywords: list[str],
    va_base: int | None = None,
    max_per_keyword: int = 50,
    ignore_case: bool = True,
) -> dict[str, list[dict[str, object]]]:
    """Scan binary data for ASCII and UTF-16-LE keyword occurrences."""
    results: dict[str, list[dict[str, object]]] = {}
    flags = re.IGNORECASE if ignore_case else 0

    for kw in keywords:
        matches: list[dict[str, object]] = []
        for enc_name, pattern_bytes in (
            ("ascii", kw.encode("ascii", errors="ignore")),
            ("utf-16le", kw.encode("utf-16-le", errors="ignore")),
        ):
            if not pattern_bytes:
                continue
            regex = re.compile(re.escape(pattern_bytes), flags)
            for m in regex.finditer(data):
                off = m.start()
                entry: dict[str, object] = {
                    "offset": f"0x{off:08x}",
                    "offset_int": off,
                    "encoding": enc_name,
                    "context": extract_ascii_context(data, m.start(), m.end()),
                }
                if va_base is not None:
                    entry["va"] = f"0x{va_base + off:08x}"
                matches.append(entry)
                if len(matches) >= max_per_keyword:
                    break
            if len(matches) >= max_per_keyword:
                break
        if matches:
            results[kw] = matches
    return results


def scan_timing_tables(
    data: bytes,
    width: int = 3840,
    height: int = 2160,
    h_totals: tuple[int, ...] = DEFAULT_H_TOTALS,
    window_bytes: int = 64,
    va_base: int | None = None,
) -> list[dict[str, object]]:
    """Search for little-endian u16/u32 pairs matching (width, height) near a CEA H-total."""
    hits: list[dict[str, object]] = []
    seen_offsets: set[int] = set()

    for fmt, size in (("<HH", 2), ("<II", 4)):
        pair = struct.pack(fmt, width, height)
        h_patterns = {ht: struct.pack("<H" if size == 2 else "<I", ht) for ht in h_totals}
        start = 0
        while True:
            idx = data.find(pair, start)
            if idx < 0:
                break
            start = idx + size
            if idx in seen_offsets:
                continue
            win_lo = max(0, idx - window_bytes)
            win_hi = min(len(data), idx + len(pair) + window_bytes)
            window = data[win_lo:win_hi]
            matched_ht = [ht for ht, pat in h_patterns.items() if pat in window]
            if matched_ht:
                seen_offsets.add(idx)
                hit: dict[str, object] = {
                    "offset": f"0x{idx:08x}",
                    "offset_int": idx,
                    "element_size": size,
                    "width": width,
                    "height": height,
                    "matched_h_totals": matched_ht,
                }
                if va_base is not None:
                    hit["va"] = f"0x{va_base + idx:08x}"
                hits.append(hit)
    return hits


def inspect_backup(data: bytes) -> dict[str, object]:
    """Return read-only summary metadata for a Backup.bin image (no raw PII dump)."""
    nonzero = sum(1 for b in data if b != 0)
    return {
        "size_bytes": len(data),
        "sha256": sha256_bytes(data),
        "nonzero_bytes": nonzero,
        "zero_ratio": round(1.0 - (nonzero / len(data)), 4) if data else 0.0,
        "has_bin_marker": b"BIN!" in data,
    }


def diff_backups(
    a: bytes,
    b: bytes,
    max_ranges: int = 200,
    show_bytes: bool = False,
) -> dict[str, object]:
    """Diff two Backup.bin dumps read-only. Raw byte values are hidden unless --show-bytes."""
    common = min(len(a), len(b))
    ranges: list[dict[str, object]] = []
    diff_count = 0
    in_run = False
    run_start = 0

    for i in range(common):
        if a[i] != b[i]:
            diff_count += 1
            if not in_run:
                in_run = True
                run_start = i
        elif in_run:
            in_run = False
            if len(ranges) < max_ranges:
                entry: dict[str, object] = {
                    "start": f"0x{run_start:08x}",
                    "end": f"0x{i:08x}",
                    "length": i - run_start,
                }
                if show_bytes:
                    entry["a_hex"] = a[run_start : min(i, run_start + 32)].hex()
                    entry["b_hex"] = b[run_start : min(i, run_start + 32)].hex()
                ranges.append(entry)

    if in_run and len(ranges) < max_ranges:
        entry = {
            "start": f"0x{run_start:08x}",
            "end": f"0x{common:08x}",
            "length": common - run_start,
        }
        if show_bytes:
            entry["a_hex"] = a[run_start : min(common, run_start + 32)].hex()
            entry["b_hex"] = b[run_start : min(common, run_start + 32)].hex()
        ranges.append(entry)

    return {
        "file_a_size": len(a),
        "file_b_size": len(b),
        "file_a_sha256": sha256_bytes(a),
        "file_b_sha256": sha256_bytes(b),
        "compared_bytes": common,
        "differing_bytes": diff_count,
        "diff_ranges_shown": len(ranges),
        "ranges": ranges,
    }


def _parse_int(value: str) -> int:
    return int(value, 0)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Read-only firmware & Backup.bin analysis toolkit for Sony a6000 (ILCE-6000)."
    )
    parser.add_argument("--json", action="store_true", help="Emit JSON output")
    sub = parser.add_subparsers(dest="command", required=True)

    p_str = sub.add_parser("strings", help="Scan a binary for 4K / video / HDMI / PP strings")
    p_str.add_argument("file", type=Path, help="Input binary file (read-only)")
    p_str.add_argument(
        "--base",
        type=_parse_int,
        default=DEFAULT_AVCAM_VA_BASE,
        help=f"Virtual address load base (default: 0x{DEFAULT_AVCAM_VA_BASE:x}; use 0 to disable)",
    )
    p_str.add_argument(
        "-k",
        "--keyword",
        action="append",
        dest="keywords",
        help="Custom keyword to search (can be repeated; overrides defaults)",
    )
    p_str.add_argument("--case-sensitive", action="store_true", help="Match case sensitively")
    p_str.add_argument("--max", type=int, default=50, help="Max matches per keyword")

    p_tim = sub.add_parser("timing", help="Search for 3840x2160 / CEA-861 timing table signatures")
    p_tim.add_argument("file", type=Path, help="Input binary file (read-only)")
    p_tim.add_argument("--width", type=int, default=3840)
    p_tim.add_argument("--height", type=int, default=2160)
    p_tim.add_argument(
        "--base",
        type=_parse_int,
        default=DEFAULT_AVCAM_VA_BASE,
        help=f"Virtual address load base (default: 0x{DEFAULT_AVCAM_VA_BASE:x}; use 0 to disable)",
    )
    p_tim.add_argument("--window", type=int, default=64, help="Byte window to search for H-totals")

    p_binfo = sub.add_parser("backup-info", help="Summarize a Backup.bin without dumping PII")
    p_binfo.add_argument("file", type=Path, help="Path to Backup.bin (read-only)")

    p_bdiff = sub.add_parser("backup-diff", help="Compare two Backup.bin dumps read-only")
    p_bdiff.add_argument("file_a", type=Path, help="First Backup.bin")
    p_bdiff.add_argument("file_b", type=Path, help="Second Backup.bin")
    p_bdiff.add_argument("--max-ranges", type=int, default=200)
    p_bdiff.add_argument(
        "--show-bytes",
        action="store_true",
        help="Include up to 32 hex bytes per differing range (keep output private!)",
    )

    args = parser.parse_args()

    if args.command == "strings":
        data = args.file.read_bytes()
        va_base = None if args.base == 0 else args.base
        kws = args.keywords if args.keywords else DEFAULT_KEYWORDS
        res = scan_strings(
            data,
            keywords=kws,
            va_base=va_base,
            max_per_keyword=args.max,
            ignore_case=not args.case_sensitive,
        )
        if args.json:
            print(json.dumps({"file": str(args.file), "sha256": sha256_bytes(data), "matches": res}, indent=2))
        else:
            print(f"File: {args.file} ({len(data)} bytes, sha256={sha256_bytes(data)[:16]}...)")
            if not res:
                print("No matches found.")
            for kw, hits in res.items():
                print(f"\n[{kw}] ({len(hits)} hit(s))")
                for h in hits:
                    va_part = f" VA={h['va']}" if "va" in h else ""
                    print(f"  {h['offset']}{va_part} ({h['encoding']}): {h['context']}")
        return 0

    if args.command == "timing":
        data = args.file.read_bytes()
        va_base = None if args.base == 0 else args.base
        hits = scan_timing_tables(
            data,
            width=args.width,
            height=args.height,
            window_bytes=args.window,
            va_base=va_base,
        )
        if args.json:
            print(json.dumps({"file": str(args.file), "hits": hits}, indent=2))
        else:
            print(f"File: {args.file} ({len(data)} bytes) — searching {args.width}x{args.height}")
            if not hits:
                print("No candidate timing table hits found.")
            for h in hits:
                va_part = f" VA={h['va']}" if "va" in h else ""
                print(
                    f"  {h['offset']}{va_part} (u{h['element_size']*8}): "
                    f"H-totals={h['matched_h_totals']}"
                )
        return 0

    if args.command == "backup-info":
        data = args.file.read_bytes()
        info = inspect_backup(data)
        if args.json:
            print(json.dumps(info, indent=2))
        else:
            print(f"File          : {args.file}")
            print(f"Size          : {info['size_bytes']} bytes")
            print(f"SHA-256       : {info['sha256']}")
            print(f"Non-zero      : {info['nonzero_bytes']} bytes (zero ratio: {info['zero_ratio']:.2%})")
            print(f"Has 'BIN!'    : {info['has_bin_marker']}")
        return 0

    if args.command == "backup-diff":
        a = args.file_a.read_bytes()
        b = args.file_b.read_bytes()
        diff = diff_backups(a, b, max_ranges=args.max_ranges, show_bytes=args.show_bytes)
        if args.json:
            print(json.dumps(diff, indent=2))
        else:
            print(f"Comparing {args.file_a} ({diff['file_a_size']} B) vs {args.file_b} ({diff['file_b_size']} B)")
            print(f"Differing bytes: {diff['differing_bytes']} / {diff['compared_bytes']}")
            for r in diff["ranges"]:
                extra = ""
                if args.show_bytes:
                    extra = f"  A={r['a_hex']}  B={r['b_hex']}"
                print(f"  {r['start']}..{r['end']} ({r['length']} B){extra}")
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
