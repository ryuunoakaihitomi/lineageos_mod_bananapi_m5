#!/usr/bin/env python3
"""Split a file into parts with SHA256 metadata.

Outputs inside --output-dir:
  <file>.part-000 ... <file>.part-NNN   binary chunks, concatenate in order
  <file>.parts.json                     sizes, per-part hashes, full file hash
  SHA256SUMS                            sha256sum-compatible list of part hashes

Usage:
  python3 split_file.py FILE --output-dir DIR
  python3 split_file.py FILE --output-dir DIR --chunk-size-bytes 2146009088 --force
  python3 split_file.py FILE --output-dir DIR --chunk-size-mib 1024 --force
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from pathlib import Path

DEFAULT_CHUNK_MIB = 1900
BUFSIZE = 8 * 1024 * 1024


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument(
        "file",
        type=Path,
        help="file to split",
    )
    ap.add_argument(
        "--output-dir",
        type=Path,
        required=True,
        help="directory for parts and metadata",
    )
    chunk_group = ap.add_mutually_exclusive_group()
    chunk_group.add_argument(
        "--chunk-size-bytes",
        type=int,
        default=None,
        help="part size in bytes",
    )
    chunk_group.add_argument(
        "--chunk-size-mib",
        type=int,
        default=None,
        help=f"part size in MiB (default: {DEFAULT_CHUNK_MIB})",
    )
    ap.add_argument(
        "--sha256",
        help="expected SHA256 of the whole file; fail if it does not match",
    )
    ap.add_argument(
        "--force",
        action="store_true",
        help="replace existing parts and metadata for this file",
    )
    args = ap.parse_args()

    input_path = args.file.resolve()
    if not input_path.is_file():
        print(f"file not found: {input_path}", file=sys.stderr)
        return 2

    if args.chunk_size_bytes is not None:
        chunk_bytes = args.chunk_size_bytes
        chunk_label = f"{chunk_bytes} bytes"
    elif args.chunk_size_mib is not None:
        chunk_bytes = args.chunk_size_mib * 1024 * 1024
        chunk_label = f"{args.chunk_size_mib} MiB"
    else:
        chunk_bytes = DEFAULT_CHUNK_MIB * 1024 * 1024
        chunk_label = f"{DEFAULT_CHUNK_MIB} MiB"
    if chunk_bytes <= 0:
        print(
            f"invalid part size {chunk_bytes}: part size must be > 0",
            file=sys.stderr,
        )
        return 2

    out_dir = args.output_dir.resolve()
    meta_path = out_dir / f"{input_path.name}.parts.json"
    sums_path = out_dir / "SHA256SUMS"
    existing = sorted(out_dir.glob(f"{input_path.name}.part-*"))
    if (existing or meta_path.exists() or sums_path.exists()) and not args.force:
        print(
            f"output already contains split files in {out_dir}; "
            "use --force to replace them",
            file=sys.stderr,
        )
        return 2

    out_dir.mkdir(parents=True, exist_ok=True)
    if args.force:
        for path in out_dir.glob(f"{input_path.name}.part-*"):
            path.unlink()
        for path in (meta_path, sums_path):
            if path.exists():
                path.unlink()

    input_size = input_path.stat().st_size
    if input_size == 0:
        print(f"file is empty: {input_path}", file=sys.stderr)
        return 2
    part_count = (input_size + chunk_bytes - 1) // chunk_bytes
    width = max(3, len(str(part_count - 1)))

    full_hash = hashlib.sha256()
    parts: list[dict[str, object]] = []
    written: list[Path] = []

    try:
        with input_path.open("rb") as src:
            remaining = input_size
            for idx in range(part_count):
                wanted = min(chunk_bytes, remaining)
                name = f"{input_path.name}.part-{idx:0{width}d}"
                dest = out_dir / name
                part_hash = hashlib.sha256()
                got = 0
                with dest.open("wb") as dst:
                    while got < wanted:
                        buf = src.read(min(BUFSIZE, wanted - got))
                        if not buf:
                            raise RuntimeError("unexpected end of file while splitting")
                        dst.write(buf)
                        part_hash.update(buf)
                        full_hash.update(buf)
                        got += len(buf)
                written.append(dest)
                parts.append({"name": name, "size": wanted, "sha256": part_hash.hexdigest()})
                remaining -= wanted
                print(f"[{idx + 1}/{part_count}] {name} {wanted} bytes")
            if src.read(1):
                raise RuntimeError("file changed size while splitting")

        input_sha256 = full_hash.hexdigest()
        if args.sha256 and input_sha256.lower() != args.sha256.lower():
            raise RuntimeError(
                f"file sha256 mismatch: got {input_sha256}, expected {args.sha256.lower()}"
            )
        if sum(int(p["size"]) for p in parts) != input_size:
            raise RuntimeError("internal size check failed")

        metadata = {
            "schema": 1,
            "archive_name": input_path.name,
            "archive_size": input_size,
            "archive_sha256": input_sha256,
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

    print(f"file:    {input_path}")
    print(f"size:    {input_size} bytes")
    print(f"sha256:  {input_sha256}")
    print(f"parts:   {part_count} x <= {chunk_bytes} bytes ({chunk_label})")
    print(f"output:  {out_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
