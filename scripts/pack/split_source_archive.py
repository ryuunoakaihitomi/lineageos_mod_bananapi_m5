#!/usr/bin/env python3
"""Split the source archive into GitHub Release-compatible parts.

GitHub Releases limits each uploaded asset to 2 GiB. The default chunk size is
1900 MiB (1,992,294,400 bytes), leaving a safety margin below that limit.

Outputs inside --output-dir:
  <archive>.part-000 ... <archive>.part-NNN   binary chunks, concatenate in order
  <archive>.parts.json                        sizes, per-part hashes, full archive hash
  SHA256SUMS                                  sha256sum-compatible list of part hashes

Usage (from anywhere; pass explicit arguments when needed):
  python scripts/pack/split_source_archive.py
  python scripts/pack/split_source_archive.py ARCHIVE --output-dir DIR
  python scripts/pack/split_source_archive.py --chunk-size-mib 1024 --force
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[2]
DEFAULT_ARCHIVE = (
    PROJECT / "out" / "source-archive" / "lineage-24.0-source-20261221.tar.xz"
)
DEFAULT_OUTPUT_DIR = PROJECT / "out" / "source-archive" / "parts"
GITHUB_MAX_BYTES = 2 * 1024**3
DEFAULT_CHUNK_MIB = 1900
BUFSIZE = 8 * 1024 * 1024


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument(
        "archive",
        nargs="?",
        type=Path,
        default=DEFAULT_ARCHIVE,
        help=f"source archive to split (default: {DEFAULT_ARCHIVE})",
    )
    ap.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
        help=f"directory for parts and metadata (default: {DEFAULT_OUTPUT_DIR})",
    )
    ap.add_argument(
        "--chunk-size-mib",
        type=int,
        default=DEFAULT_CHUNK_MIB,
        help="part size in MiB; must be below 2048 (default: 1900)",
    )
    ap.add_argument(
        "--sha256",
        help="expected SHA256 of the whole archive; fail if it does not match",
    )
    ap.add_argument(
        "--force",
        action="store_true",
        help="replace existing parts and metadata for this archive",
    )
    args = ap.parse_args()

    archive = args.archive.resolve()
    if not archive.is_file():
        print(f"source archive not found: {archive}", file=sys.stderr)
        return 2

    chunk_bytes = args.chunk_size_mib * 1024 * 1024
    if chunk_bytes <= 0 or chunk_bytes >= GITHUB_MAX_BYTES:
        print(
            f"invalid --chunk-size-mib {args.chunk_size_mib}: "
            "part size must be > 0 and strictly below 2 GiB",
            file=sys.stderr,
        )
        return 2

    out_dir = args.output_dir.resolve()
    meta_path = out_dir / f"{archive.name}.parts.json"
    sums_path = out_dir / "SHA256SUMS"
    existing = sorted(out_dir.glob(f"{archive.name}.part-*"))
    if (existing or meta_path.exists() or sums_path.exists()) and not args.force:
        print(
            f"output already contains split files in {out_dir}; "
            "use --force to replace them",
            file=sys.stderr,
        )
        return 2

    out_dir.mkdir(parents=True, exist_ok=True)
    if args.force:
        for path in out_dir.glob(f"{archive.name}.part-*"):
            path.unlink()
        for path in (meta_path, sums_path):
            if path.exists():
                path.unlink()

    archive_size = archive.stat().st_size
    if archive_size == 0:
        print(f"source archive is empty: {archive}", file=sys.stderr)
        return 2
    part_count = (archive_size + chunk_bytes - 1) // chunk_bytes
    width = max(3, len(str(part_count - 1)))

    full_hash = hashlib.sha256()
    parts: list[dict[str, object]] = []
    written: list[Path] = []

    try:
        with archive.open("rb") as src:
            remaining = archive_size
            for idx in range(part_count):
                wanted = min(chunk_bytes, remaining)
                name = f"{archive.name}.part-{idx:0{width}d}"
                dest = out_dir / name
                part_hash = hashlib.sha256()
                got = 0
                with dest.open("wb") as dst:
                    while got < wanted:
                        buf = src.read(min(BUFSIZE, wanted - got))
                        if not buf:
                            raise RuntimeError("unexpected end of archive while splitting")
                        dst.write(buf)
                        part_hash.update(buf)
                        full_hash.update(buf)
                        got += len(buf)
                written.append(dest)
                parts.append({"name": name, "size": wanted, "sha256": part_hash.hexdigest()})
                remaining -= wanted
                print(f"[{idx + 1}/{part_count}] {name} {wanted} bytes")
            if src.read(1):
                raise RuntimeError("archive changed size while splitting")

        archive_sha256 = full_hash.hexdigest()
        if args.sha256 and archive_sha256.lower() != args.sha256.lower():
            raise RuntimeError(
                f"archive sha256 mismatch: got {archive_sha256}, expected {args.sha256.lower()}"
            )
        if sum(int(p["size"]) for p in parts) != archive_size:
            raise RuntimeError("internal size check failed")

        metadata = {
            "schema": 1,
            "archive_name": archive.name,
            "archive_size": archive_size,
            "archive_sha256": archive_sha256,
            "chunk_size_bytes": chunk_bytes,
            "part_count": part_count,
            "parts": parts,
        }
        meta_tmp = meta_path.with_name(meta_path.name + ".tmp")
        meta_tmp.write_text(
            json.dumps(metadata, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
            newline="\n",
        )
        os.replace(meta_tmp, meta_path)
        sums_path.write_text(
            "".join(f"{p['sha256']}  {p['name']}\n" for p in parts),
            encoding="utf-8",
            newline="\n",
        )
    except BaseException:
        for path in written:
            path.unlink(missing_ok=True)
        for path in (meta_path, sums_path):
            path.unlink(missing_ok=True)
        raise

    print(f"archive: {archive}")
    print(f"size:    {archive_size} bytes")
    print(f"sha256:  {archive_sha256}")
    print(f"parts:   {part_count} x <= {chunk_bytes} bytes ({args.chunk_size_mib} MiB)")
    print(f"output:  {out_dir}")
    print("upload the part files, SHA256SUMS, and the .parts.json file to the release")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
