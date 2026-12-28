#!/usr/bin/env python3
"""Safely extract FirmwareData_ILCE6000V321.dat from Sony's official updater exe.

This script only reads the updater executable and writes the extracted DAT file
(and optionally unpacks it via fwtool.py). It contains no Sony firmware data.
"""

from __future__ import annotations

import argparse
import hashlib
import os
import struct
import subprocess
import sys
from pathlib import Path

DAT_MAGIC = b"\x89UFU\r\n\x1a\n"
DEFAULT_DAT_NAME = "FirmwareData_ILCE6000V321.dat"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def extract_dat(exe_path: Path, out_path: Path, dat_name: str = DEFAULT_DAT_NAME) -> tuple[int, int]:
    """Extract the embedded UFU firmware DAT payload from a Sony updater EXE.

    Returns (offset, size).
    """
    data = exe_path.read_bytes()
    name_bytes = dat_name.encode("utf-16-le")

    name_idx = data.find(name_bytes)
    if name_idx < 4:
        raise ValueError(f"Could not find UTF-16 entry name {dat_name!r} in {exe_path}")

    size = struct.unpack("<I", data[name_idx - 4 : name_idx])[0]
    offset = data.find(DAT_MAGIC)
    if offset < 0:
        raise ValueError(f"Could not find DAT magic {DAT_MAGIC!r} in {exe_path}")

    if size == 0 or offset + size > len(data):
        raise ValueError(
            f"Invalid payload bounds: offset={offset}, size={size}, file_size={len(data)}"
        )

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(data[offset : offset + size])
    return offset, size


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Extract FirmwareData_ILCE6000V321.dat from Sony Update_ILCE6000V321.exe"
    )
    parser.add_argument(
        "exe",
        nargs="?",
        default="firmware/Update_ILCE6000V321.exe",
        type=Path,
        help="Path to Update_ILCE6000V321.exe",
    )
    parser.add_argument(
        "-o",
        "--output",
        default=Path("firmware") / DEFAULT_DAT_NAME,
        type=Path,
        help="Destination path for extracted .dat file",
    )
    parser.add_argument(
        "--dat-name",
        default=DEFAULT_DAT_NAME,
        help="Embedded UTF-16-LE filename inside the updater archive table",
    )
    parser.add_argument(
        "--fwtool-dir",
        type=Path,
        default=None,
        help="Optional path to ma1co/fwtool.py checkout to automatically unpack the DAT",
    )
    parser.add_argument(
        "--unpack-dir",
        type=Path,
        default=Path("firmware/unpacked"),
        help="Output directory when --fwtool-dir is provided",
    )
    args = parser.parse_args()

    if not args.exe.is_file():
        print(f"Error: updater file not found: {args.exe}", file=sys.stderr)
        return 1

    try:
        offset, size = extract_dat(args.exe, args.output, dat_name=args.dat_name)
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    digest = sha256_file(args.output)
    print(f"Extracted {args.output}")
    print(f"  offset : {offset} (0x{offset:x})")
    print(f"  size   : {size} bytes")
    print(f"  sha256 : {digest}")

    if args.fwtool_dir is not None:
        fwtool_py = args.fwtool_dir / "fwtool.py"
        if not fwtool_py.is_file():
            print(f"Error: fwtool.py not found at {fwtool_py}", file=sys.stderr)
            return 1
        venv_py = args.fwtool_dir / ".venv" / "bin" / "python"
        py_bin = str(venv_py) if venv_py.is_file() else sys.executable
        cmd = [py_bin, str(fwtool_py), "unpack", "-f", str(args.output), "-o", str(args.unpack_dir)]
        print(f"Running: {' '.join(cmd)}")
        subprocess.run(cmd, check=True)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
