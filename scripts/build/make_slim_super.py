#!/usr/bin/env python3
"""Build a compact super raw image for the slim TF image.

The final LP metadata still describes the full-size logical partitions, but
ext4 partitions with large free tails are shipped as two extents:

  [data extent: shrunk ext4 image][tail extent: unwritten zero space]

All data extents are packed at the start of super, all tail extents follow
them. The returned raw image stops after the last data extent, so a raw
write to the TF card does not contain the tail space. On first boot the
first-stage init (normal boot) or recovery (before install) grows each ext4
filesystem back to its full dm-linear device size with resize2fs.
"""
from __future__ import annotations

import argparse
import hashlib
import os
import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

SECTOR_SIZE = 512
LP_PARTITION_RESERVED_BYTES = 4096
LP_GEOMETRY_SIZE = 4096
LP_METADATA_MAX_SIZE = 65536
LP_METADATA_SLOTS = 2
ALIGN_SECTORS = 2048  # 1 MiB
GROUP_MAX_SECTORS = 4290772992 // SECTOR_SIZE

LP_TARGET_TYPE_LINEAR = 0
LP_PARTITION_ATTR_READONLY = 1


def align_up(value: int, alignment: int) -> int:
    return (value + alignment - 1) // alignment * alignment


def read_exact(f, offset: int, size: int) -> bytes:
    f.seek(offset)
    data = f.read(size)
    if len(data) != size:
        raise ValueError(f"short read at {offset}: {len(data)} != {size}")
    return data


def le32(data: bytes, offset: int) -> int:
    return struct.unpack_from("<I", data, offset)[0]


def parse_lp_metadata(path: Path):
    with path.open("rb") as f:
        geometry = read_exact(f, LP_PARTITION_RESERVED_BYTES, 52)
        magic, struct_size = struct.unpack_from("<II", geometry, 0)
        if magic != 0x616C4467 or struct_size != 52:
            raise ValueError("invalid LP geometry")
        metadata_max_size, slot_count, logical_block_size = struct.unpack_from(
            "<III", geometry, 40
        )
        if metadata_max_size != LP_METADATA_MAX_SIZE or slot_count != LP_METADATA_SLOTS:
            raise ValueError(
                f"unexpected LP geometry max={metadata_max_size} slots={slot_count}"
            )
        header_off = LP_PARTITION_RESERVED_BYTES + LP_GEOMETRY_SIZE * 2
        header = read_exact(f, header_off, 128)
        magic, major, minor, header_size = struct.unpack_from("<IHHI", header, 0)
        if magic != 0x414C5030 or major != 10 or minor != 0 or header_size != 128:
            raise ValueError("unsupported LP metadata header")
        tables_size = struct.unpack_from("<I", header, 44)[0]
        descs = []
        for i in range(4):
            off, num, entry_size = struct.unpack_from("<III", header, 80 + 12 * i)
            descs.append((off, num, entry_size))
        tables = read_exact(f, header_off + 128, tables_size)

    (p_off, p_num, p_es), (e_off, e_num, e_es), (g_off, g_num, g_es), (
        b_off,
        b_num,
        b_es,
    ) = descs
    if (p_es, e_es, g_es, b_es) != (52, 24, 48, 64):
        raise ValueError(f"unexpected table entry sizes {descs}")

    partitions = []
    for i in range(p_num):
        raw = tables[p_off + i * p_es : p_off + (i + 1) * p_es]
        name = raw[:36].split(b"\0", 1)[0].decode()
        attrs, first_extent, num_extents, group_index = struct.unpack_from(
            "<IIII", raw, 36
        )
        partitions.append(
            {
                "name": name,
                "attrs": attrs,
                "first_extent": first_extent,
                "num_extents": num_extents,
                "group_index": group_index,
            }
        )

    extents = []
    for i in range(e_num):
        raw = tables[e_off + i * e_es : e_off + (i + 1) * e_es]
        num_sectors, target_type, target_data, target_source = struct.unpack_from(
            "<QIQI", raw, 0
        )
        extents.append(
            {
                "num_sectors": num_sectors,
                "target_type": target_type,
                "target_data": target_data,
                "target_source": target_source,
            }
        )

    groups = []
    for i in range(g_num):
        raw = tables[g_off + i * g_es : g_off + (i + 1) * g_es]
        name = raw[:36].split(b"\0", 1)[0].decode()
        flags, max_size = struct.unpack_from("<IQ", raw, 36)
        groups.append({"name": name, "flags": flags, "max_size": max_size})

    block_devices = []
    for i in range(b_num):
        raw = tables[b_off + i * b_es : b_off + (i + 1) * b_es]
        first_sector, alignment, alignment_offset, size = struct.unpack_from(
            "<QIIQ", raw, 0
        )
        name = raw[24:60].split(b"\0", 1)[0].decode()
        flags = struct.unpack_from("<I", raw, 60)[0]
        block_devices.append(
            {
                "name": name,
                "first_sector": first_sector,
                "alignment": alignment,
                "alignment_offset": alignment_offset,
                "size": size,
                "flags": flags,
            }
        )

    return {
        "partitions": partitions,
        "extents": extents,
        "groups": groups,
        "block_devices": block_devices,
    }


def ext4_fs_size(path: Path) -> int:
    with path.open("rb") as f:
        sb = read_exact(f, 1024, 1024)
    if sb[56:58] != b"\x53\xef":
        raise ValueError(f"{path}: not an ext4 filesystem")
    blocks_lo = struct.unpack_from("<I", sb, 4)[0]
    log_block_size = struct.unpack_from("<I", sb, 24)[0]
    incompat = struct.unpack_from("<I", sb, 96)[0]
    blocks_hi = struct.unpack_from("<I", sb, 336)[0] if (incompat & 0x80) else 0
    block_size = 1024 << log_block_size
    return ((blocks_hi << 32) | blocks_lo) * block_size


def copy_sparse(src: Path, src_offset: int, dst, dst_offset: int, length: int):
    chunk_size = 16 * 1024 * 1024
    with src.open("rb") as sf:
        sf.seek(src_offset)
        pos = 0
        while pos < length:
            n = min(chunk_size, length - pos)
            data = sf.read(n)
            if len(data) != n:
                raise ValueError(f"short read from {src} at {src_offset + pos}")
            if data != b"\0" * n:
                dst.seek(dst_offset + pos)
                dst.write(data)
            pos += n


def extract_sparse_range(src: Path, offset: int, length: int, dst: Path):
    with dst.open("wb") as df:
        df.truncate(length)
        copy_sparse(src, offset, df, 0, length)


def build_metadata(partitions, extents, groups, block_devices) -> bytes:
    p_blob = b"".join(
        p["name"].encode().ljust(36, b"\0")
        + struct.pack(
            "<IIII",
            p["attrs"],
            p["first_extent"],
            p["num_extents"],
            p["group_index"],
        )
        for p in partitions
    )
    e_blob = b"".join(
        struct.pack(
            "<QIQI",
            e["num_sectors"],
            e["target_type"],
            e["target_data"],
            e["target_source"],
        )
        for e in extents
    )
    g_blob = b"".join(
        g["name"].encode().ljust(36, b"\0") + struct.pack("<IQ", g["flags"], g["max_size"])
        for g in groups
    )
    b_blob = b"".join(
        struct.pack(
            "<QIIQ36sI",
            b["first_sector"],
            b["alignment"],
            b["alignment_offset"],
            b["size"],
            b["name"].encode().ljust(36, b"\0"),
            b["flags"],
        )
        for b in block_devices
    )
    tables = p_blob + e_blob + g_blob + b_blob
    descs = [
        (0, len(partitions), 52),
        (len(p_blob), len(extents), 24),
        (len(p_blob) + len(e_blob), len(groups), 48),
        (len(p_blob) + len(e_blob) + len(g_blob), len(block_devices), 64),
    ]

    header = bytearray(128)
    struct.pack_into("<IHHI", header, 0, 0x414C5030, 10, 0, 128)
    struct.pack_into("<I", header, 44, len(tables))
    header[48:80] = hashlib.sha256(tables).digest()
    for i, (off, num, size) in enumerate(descs):
        struct.pack_into("<III", header, 80 + 12 * i, off, num, size)
    header[12:44] = hashlib.sha256(header).digest()

    geometry = bytearray(52)
    struct.pack_into(
        "<II",
        geometry,
        0,
        0x616C4467,
        52,
    )
    struct.pack_into(
        "<III",
        geometry,
        40,
        LP_METADATA_MAX_SIZE,
        LP_METADATA_SLOTS,
        4096,
    )
    geometry[8:40] = hashlib.sha256(geometry).digest()
    geometry_blob = bytes(geometry).ljust(LP_GEOMETRY_SIZE, b"\0")
    return geometry_blob, bytes(header) + tables


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("input", type=Path, help="full raw super image")
    ap.add_argument("output", type=Path, help="slim raw super image")
    ap.add_argument(
        "--shrink",
        default="product,system_ext",
        help="comma-separated ext4 logical partitions to shrink (default product,system_ext)",
    )
    ap.add_argument("--resize2fs", default="resize2fs")
    ap.add_argument("--e2fsck", default="e2fsck")
    ap.add_argument("--workdir", type=Path, default=None)
    args = ap.parse_args()

    shrink_names = [x.strip() for x in args.shrink.split(",") if x.strip()]
    super_size = args.input.stat().st_size
    if super_size % SECTOR_SIZE != 0:
        raise ValueError(f"super image size {super_size} is not sector aligned")
    meta = parse_lp_metadata(args.input)

    partitions = meta["partitions"]
    old_extents = meta["extents"]
    groups = meta["groups"]
    block_devices = meta["block_devices"]

    workdir = args.workdir
    if workdir is None:
        workdir = Path(tempfile.mkdtemp(prefix="slim-super-"))
        cleanup_workdir = True
    else:
        workdir.mkdir(parents=True, exist_ok=True)
        cleanup_workdir = False

    try:
        shrink_info = {}
        for name in shrink_names:
            matches = [p for p in partitions if p["name"] == name]
            if len(matches) != 1:
                raise ValueError(f"partition {name} not found exactly once")
            part = matches[0]
            if part["num_extents"] != 1:
                raise ValueError(f"partition {name} is not single-extent")
            ext = old_extents[part["first_extent"]]
            if ext["target_type"] != LP_TARGET_TYPE_LINEAR:
                raise ValueError(f"partition {name} is not a linear extent")
            start_bytes = ext["target_data"] * SECTOR_SIZE
            length_bytes = ext["num_sectors"] * SECTOR_SIZE
            if start_bytes + length_bytes > super_size:
                raise ValueError(f"partition {name} extent outside super image")
            tmp = workdir / f"{name}.img"
            extract_sparse_range(args.input, start_bytes, length_bytes, tmp)
            cmd = [args.resize2fs, "-M", str(tmp)]
            print("+", " ".join(cmd), flush=True)
            subprocess.run(cmd, check=True)
            check = [args.e2fsck, "-fn", str(tmp)]
            print("+", " ".join(check), flush=True)
            subprocess.run(check, check=True)
            fs_bytes = os.path.getsize(tmp)
            info_fs_bytes = ext4_fs_size(tmp)
            if fs_bytes < info_fs_bytes:
                raise ValueError(
                    f"{name}: resize2fs file {fs_bytes} < fs size {info_fs_bytes}"
                )
            data_len_sectors = align_up(info_fs_bytes, 1 << 20) // SECTOR_SIZE
            total_sectors = ext["num_sectors"]
            if data_len_sectors >= total_sectors:
                print(
                    f"{name}: no tail to split (data {data_len_sectors} >= total {total_sectors})"
                )
                continue
            shrink_info[name] = {
                "tmp": tmp,
                "fs_bytes": info_fs_bytes,
                "data_len_sectors": data_len_sectors,
                "tail_len_sectors": total_sectors - data_len_sectors,
                "orig_start_sector": ext["target_data"],
                "total_sectors": total_sectors,
            }
            print(
                f"{name}: {length_bytes} -> {info_fs_bytes} bytes "
                f"({info_fs_bytes / 1048576:.2f} MiB), data extent {data_len_sectors} "
                f"sectors, tail {total_sectors - data_len_sectors} sectors",
                flush=True,
            )

        # Data extents first: unchanged partitions in their existing order, then
        # the shrunken partitions' data extents. Tail extents are placed after
        # all data, so the raw image can end before them.
        plan = {}
        pos = ALIGN_SECTORS
        ordered_for_data = [
            p for p in partitions if p["name"] not in shrink_info
        ] + [p for p in partitions if p["name"] in shrink_info]
        for p in ordered_for_data:
            name = p["name"]
            if name in shrink_info:
                info = shrink_info[name]
                start = align_up(pos, ALIGN_SECTORS)
                data_len = info["data_len_sectors"]
                info["data_start"] = start
                pos = start + data_len
                print(
                    f"data {name:12s} sector {start} + {data_len} "
                    f"({data_len * 512 / 1048576:.2f} MiB)",
                    flush=True,
                )
            else:
                if p["num_extents"] != 1:
                    raise ValueError(f"unexpected multi-extent partition {name}")
                ext = old_extents[p["first_extent"]]
                start = align_up(pos, ALIGN_SECTORS)
                length = ext["num_sectors"]
                plan[name] = {
                    "kind": "orig",
                    "start": start,
                    "length": length,
                    "src": ext["target_data"],
                }
                pos = start + length
                print(
                    f"data {name:12s} sector {start} + {length} "
                    f"({length * 512 / 1048576:.2f} MiB, moved from {ext['target_data']})",
                    flush=True,
                )

        data_end_sectors = align_up(pos, ALIGN_SECTORS)
        # Tail extents after all data.
        tail_pos = data_end_sectors
        for p in ordered_for_data:
            name = p["name"]
            if name not in shrink_info:
                continue
            info = shrink_info[name]
            start = align_up(tail_pos, ALIGN_SECTORS)
            tail_len = info["tail_len_sectors"]
            info["tail_start"] = start
            tail_pos = start + tail_len
            print(
                f"tail {name:12s} sector {start} + {tail_len} "
                f"({tail_len * 512 / 1048576:.2f} MiB)",
                flush=True,
            )

        if tail_pos > GROUP_MAX_SECTORS or tail_pos > super_size // SECTOR_SIZE:
            raise ValueError(
                f"new layout ends at sector {tail_pos}, beyond the "
                f"{min(GROUP_MAX_SECTORS, super_size // SECTOR_SIZE)} sector super"
            )

        # Rebuild the extent table grouped by the original partition order.
        extent_table = []
        new_parts = []
        for p in partitions:
            name = p["name"]
            first = len(extent_table)
            if name in shrink_info:
                info = shrink_info[name]
                extent_table.append(
                    {
                        "num_sectors": info["data_len_sectors"],
                        "target_type": LP_TARGET_TYPE_LINEAR,
                        "target_data": info["data_start"],
                        "target_source": 0,
                    }
                )
                extent_table.append(
                    {
                        "num_sectors": info["tail_len_sectors"],
                        "target_type": LP_TARGET_TYPE_LINEAR,
                        "target_data": info["tail_start"],
                        "target_source": 0,
                    }
                )
                num = 2
            else:
                pp = plan[name]
                extent_table.append(
                    {
                        "num_sectors": pp["length"],
                        "target_type": LP_TARGET_TYPE_LINEAR,
                        "target_data": pp["start"],
                        "target_source": 0,
                    }
                )
                num = 1
            new_parts.append(
                {
                    "name": name,
                    "attrs": p["attrs"],
                    "first_extent": first,
                    "num_extents": num,
                    "group_index": p["group_index"],
                }
            )

        geometry_blob, metadata_blob = build_metadata(
            new_parts, extent_table, groups, block_devices
        )
        slim_bytes = data_end_sectors * SECTOR_SIZE
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.unlink(missing_ok=True)
        with args.output.open("wb") as out:
            out.truncate(slim_bytes)
            out.seek(LP_PARTITION_RESERVED_BYTES)
            out.write(geometry_blob)
            out.seek(LP_PARTITION_RESERVED_BYTES + LP_GEOMETRY_SIZE)
            out.write(geometry_blob)
            primary0 = LP_PARTITION_RESERVED_BYTES + LP_GEOMETRY_SIZE * 2
            primary1 = primary0 + LP_METADATA_MAX_SIZE
            backup0 = primary0 + LP_METADATA_MAX_SIZE * LP_METADATA_SLOTS
            backup1 = backup0 + LP_METADATA_MAX_SIZE
            for off in (primary0, primary1, backup0, backup1):
                out.seek(off)
                out.write(metadata_blob)
            for p in partitions:
                name = p["name"]
                if name in shrink_info:
                    info = shrink_info[name]
                    copy_sparse(
                        info["tmp"],
                        0,
                        out,
                        info["data_start"] * SECTOR_SIZE,
                        info["fs_bytes"],
                    )
                else:
                    pp = plan[name]
                    copy_sparse(
                        args.input,
                        pp["src"] * SECTOR_SIZE,
                        out,
                        pp["start"] * SECTOR_SIZE,
                        pp["length"] * SECTOR_SIZE,
                    )
        print(
            f"wrote {args.output}: {slim_bytes} B ({slim_bytes / 1048576:.2f} MiB), "
            f"data end sector {data_end_sectors}, tails end sector {tail_pos}, "
            f"saved {super_size - slim_bytes} B "
            f"({(super_size - slim_bytes) / 1048576:.2f} MiB) vs {super_size}",
            flush=True,
        )
    finally:
        if cleanup_workdir:
            shutil.rmtree(workdir, ignore_errors=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
