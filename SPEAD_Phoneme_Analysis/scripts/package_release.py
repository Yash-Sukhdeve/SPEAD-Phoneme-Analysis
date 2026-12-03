#!/usr/bin/env python3
"""Create the clean reproducible release archive."""

from __future__ import annotations

import argparse
import zipfile
from pathlib import Path


EXCLUDED_PARTS = {".venv", "__pycache__", "node_modules", "qa", "tmp"}
EXCLUDED_SUFFIXES = {".pyc", ".pyo"}
EXCLUDED_NAMES = {".DS_Store"}
ARCHIVE_NAME = "SPEAD_Phoneme_Analysis_Reproducible_Package.zip"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path.cwd())
    args = parser.parse_args()
    root = args.root.resolve()
    output = root / "outputs" / ARCHIVE_NAME
    entries = []
    for path in root.rglob("*"):
        if not path.is_file() or path == output:
            continue
        relative = path.relative_to(root)
        if any(part in EXCLUDED_PARTS for part in relative.parts):
            continue
        if path.name in EXCLUDED_NAMES or path.suffix in EXCLUDED_SUFFIXES:
            continue
        entries.append((relative.as_posix(), path))
    prefix = root.name
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for relative, path in sorted(entries):
            archive.write(path, f"{prefix}/{relative}")
    print(output)


if __name__ == "__main__":
    main()
