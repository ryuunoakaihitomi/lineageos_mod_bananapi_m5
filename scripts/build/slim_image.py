#!/usr/bin/env python3
"""Helpers for package_tf_image.sh: inspect slim layout and mark first-boot flags."""
from __future__ import annotations

import argparse
import struct

SECTOR_SIZE = 512
MBR_PART_OFFSET = 446
MBR_PART_ENTRY_SIZE = 16
MBR_PART_COUNT = 4
MBR_SIGNATURE_OFFSET = 510
MBR_DISK_SIGNATURE_OFFSET = 440
MBR_SIGNATURE = b"\x55\xaa"
M5FB_MARKER = b"M5FB"

MBR_TYPE_LINUX = 0x83
MBR_TYPE_EXTENDED = (0x05, 0x0F)


def read_part_entry(sector: bytes, index: int) -> tuple[int, int, int]:
    entry = sector[MBR_PART_OFFSET + 16 * index : MBR_PART_OFFSET + 16 * (index + 1)]
    start, size = struct.unpack_from("<II", entry, 8)
    return entry[4], start, size


def cmd_layout(args: argparse.Namespace) -> int:
    with open(args.full_image, "rb") as f:
        mbr = f.read(SECTOR_SIZE)
        assert mbr[MBR_SIGNATURE_OFFSET:512] == MBR_SIGNATURE, "bad MBR signature"
        parts = [read_part_entry(mbr, i) for i in range(MBR_PART_COUNT)]
        ext = next((p for p in parts if p[0] in MBR_TYPE_EXTENDED), None)
        p3 = parts[2]
        assert p3[0] == MBR_TYPE_LINUX and ext is not None, "unexpected MBR layout"
        f.seek(ext[1] * SECTOR_SIZE)
        ebr = f.read(SECTOR_SIZE)
        assert ebr[MBR_SIGNATURE_OFFSET:512] == MBR_SIGNATURE, "bad EBR signature"
        for i in range(MBR_PART_COUNT):
            ptype, rel, size = read_part_entry(ebr, i)
            if ptype == 0 or ptype in MBR_TYPE_EXTENDED:
                continue
            print(p3[1], ext[1], ext[1] + rel, size)
            return 0
    raise SystemExit("no logical data partition in EBR")


def cmd_mark_fresh(args: argparse.Namespace) -> int:
    with open(args.slim_image, "r+b") as f:
        f.seek(MBR_DISK_SIGNATURE_OFFSET)
        f.write(M5FB_MARKER)
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)

    p_layout = sub.add_parser("layout")
    p_layout.add_argument("full_image")
    p_layout.set_defaults(func=cmd_layout)

    p_mark = sub.add_parser("mark-fresh")
    p_mark.add_argument("slim_image")
    p_mark.set_defaults(func=cmd_mark_fresh)

    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
