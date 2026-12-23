#!/usr/bin/env python3
"""Verify GitHub Release parts and merge them into the source archive.

The parts directory must contain all part files and the matching
<archive>.parts.json metadata written by split_source_archive.py. Every part
and the final merged archive are verified against the recorded SHA256 values.

Usage (from anywhere; pass explicit arguments when needed):
  python scripts/pack/merge_source_archive.py --verify-only
  python scripts/pack/merge_source_archive.py --output merged.tar.xz
  python scripts/pack/merge_source_archive.py --parts-dir /path/to/downloaded \
      --output /path/to/lineage-24.0-source-20261221.tar.xz
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from contextlib import nullcontext
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[2]
DEFAULT_PARTS_DIR = PROJECT / "out" / "source-archive" / "parts"
BUFSIZE = 8 * 1024 * 1024


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(BUFSIZE), b""):
            h.update(chunk)
    return h.hexdigest()


def find_metadata(parts_dir: Path, explicit: Path | None) -> Path:
    if explicit is not None:
        path = explicit.resolve()
        if not path.is_file():
            raise RuntimeError(f"metadata file not found: {path}")
        return path
    candidates = sorted(parts_dir.glob("*.parts.json"))
    if not candidates:
        raise RuntimeError(
            f"no *.parts.json metadata found in {parts_dir}; "
            "pass --metadata FILE or download the .parts.json release asset"
        )
    if len(candidates) > 1:
        names = ", ".join(p.name for p in candidates)
        raise RuntimeError(
            f"multiple *.parts.json files in {parts_dir} ({names}); pass --metadata FILE"
        )
    return candidates[0]


def load_metadata(meta_path: Path) -> dict:
    try:
        data = json.loads(meta_path.read_text(encoding="utf-8"))
    except Exception as exc:
        raise RuntimeError(f"cannot read metadata {meta_path}: {exc}") from exc
    if data.get("schema") != 1:
        raise RuntimeError(f"unsupported metadata schema in {meta_path}")
    for key in ("archive_name", "archive_size", "archive_sha256", "parts"):
        if key not in data:
            raise RuntimeError(f"metadata {meta_path} is missing {key!r}")
    if not data["parts"]:
        raise RuntimeError(f"metadata {meta_path} has no parts")
    return data


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument(
        "--parts-dir",
        type=Path,
        default=DEFAULT_PARTS_DIR,
        help=f"directory containing parts and *.parts.json (default: {DEFAULT_PARTS_DIR})",
    )
    ap.add_argument(
        "--metadata",
        type=Path,
        help="*.parts.json file (default: the only one in --parts-dir)",
    )
    ap.add_argument(
        "--output",
        type=Path,
        help="merged archive path (default: ./<archive_name>)",
    )
    ap.add_argument(
        "--force",
        action="store_true",
        help="overwrite --output if it exists with different content",
    )
    ap.add_argument(
        "--verify-only",
        action="store_true",
        help="verify parts and the combined SHA256 without writing an archive",
    )
    args = ap.parse_args()

    parts_dir = args.parts_dir.resolve()
    if not parts_dir.is_dir():
        print(f"parts directory not found: {parts_dir}", file=sys.stderr)
        return 2

    tmp: Path | None = None
    try:
        meta_path = find_metadata(parts_dir, args.metadata)
        meta = load_metadata(meta_path)
        archive_name = str(meta["archive_name"])
        expected_size = int(meta["archive_size"])
        expected_sha256 = str(meta["archive_sha256"]).lower()
        parts = meta["parts"]

        expected_names = {str(p["name"]) for p in parts}
        actual_names = {p.name for p in parts_dir.glob(f"{archive_name}.part-*")}
        extra = sorted(actual_names - expected_names)
        if extra:
            raise RuntimeError(
                "parts directory contains part files not listed in metadata: "
                + ", ".join(extra)
            )

        output = args.output.resolve() if args.output else (Path.cwd() / archive_name)
        if not args.verify_only and output.exists() and not args.force:
            if output.stat().st_size == expected_size and sha256_file(output) == expected_sha256:
                print(f"merged archive already exists and matches: {output}")
                return 0
            raise RuntimeError(
                f"output exists with different content: {output}; use --force to overwrite"
            )

        if not args.verify_only:
            output.parent.mkdir(parents=True, exist_ok=True)
            tmp = output.with_name(output.name + ".partial")
            tmp.unlink(missing_ok=True)

        full_hash = hashlib.sha256()
        total = 0
        with (tmp.open("wb") if tmp is not None else nullcontext()) as dst:
            for idx, part in enumerate(parts, 1):
                name = str(part["name"])
                expected_part_size = int(part["size"])
                expected_part_sha256 = str(part["sha256"]).lower()
                part_path = parts_dir / name
                if not part_path.is_file():
                    raise RuntimeError(f"missing part: {part_path}")
                if part_path.stat().st_size != expected_part_size:
                    raise RuntimeError(
                        f"size mismatch for {name}: "
                        f"{part_path.stat().st_size} != {expected_part_size}"
                    )
                part_hash = hashlib.sha256()
                with part_path.open("rb") as src:
                    while True:
                        buf = src.read(BUFSIZE)
                        if not buf:
                            break
                        part_hash.update(buf)
                        full_hash.update(buf)
                        total += len(buf)
                        if dst is not None:
                            dst.write(buf)
                got_sha256 = part_hash.hexdigest()
                if got_sha256 != expected_part_sha256:
                    raise RuntimeError(
                        f"sha256 mismatch for {name}: {got_sha256} != {expected_part_sha256}"
                    )
                print(f"[{idx}/{len(parts)}] {name} OK")

        if total != expected_size:
            raise RuntimeError(f"merged size mismatch: {total} != {expected_size}")
        merged_sha256 = full_hash.hexdigest()
        if merged_sha256 != expected_sha256:
            raise RuntimeError(
                f"merged sha256 mismatch: {merged_sha256} != {expected_sha256}"
            )

        if tmp is not None:
            os.replace(tmp, output)
            tmp = None
            print(f"merged: {output}")
            print(f"size:   {total} bytes")
            print(f"sha256: {merged_sha256}")
        else:
            print(f"verify-only OK: {total} bytes, sha256 {merged_sha256}")
        return 0
    except RuntimeError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        if tmp is not None:
            tmp.unlink(missing_ok=True)
        return 1
    except BaseException:
        if tmp is not None:
            tmp.unlink(missing_ok=True)
        raise


if __name__ == "__main__":
    raise SystemExit(main())
