#!/usr/bin/env python3
"""Write PATCH-BASE-COMMITS.txt from a pinned `repo manifest -r` XML file."""
from __future__ import annotations

import argparse
import sys
import xml.etree.ElementTree as ET
from pathlib import Path


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("manifest", type=Path, help="XML output of `repo manifest -r`")
    ap.add_argument("output", type=Path, help="PATCH-BASE-COMMITS.txt path")
    ap.add_argument("--manifest-commit", required=True, help=".repo/manifests HEAD commit")
    ap.add_argument("--sync-time", required=True, help="sync time in UTC")
    args = ap.parse_args()

    root = ET.parse(args.manifest).getroot()
    lines = [
        f"sync_time_utc: {args.sync_time}",
        f"manifest_commit: {args.manifest_commit}",
        "",
    ]
    for project in root.findall("project"):
        path = project.get("path") or project.get("name")
        revision = project.get("revision")
        if not path or not revision:
            print(f"missing path/revision: {project.attrib}", file=sys.stderr)
            return 1
        lines.append(f"{path} {revision}")

    args.output.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
