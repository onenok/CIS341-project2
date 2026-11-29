"""Unpack ``data/sample.zip`` into ``data/photos/`` with flat filenames.

The archive stores the photos under a ``sample/`` folder; the gallery scans
``data/photos/`` for files, so the folder level is stripped here.

Usage
-----
    python tools/unpack_sample.py
"""

from __future__ import annotations

import zipfile
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[1]
ZIP = ROOT / "data" / "sample.zip"
DEST = ROOT / "data" / "photos"

SKIP_NAMES = {".DS_Store", "Thumbs.db"}


def main() -> None:
    """Extract every image entry to ``DEST``, flattening the archive's folder."""
    if not ZIP.exists():
        raise SystemExit(f"missing archive: {ZIP}")
    DEST.mkdir(parents=True, exist_ok=True)

    written = 0
    with zipfile.ZipFile(ZIP) as archive:
        for info in archive.infolist():
            name = PurePosixPath(info.filename).name
            if info.is_dir() or not name or name in SKIP_NAMES or name.startswith("."):
                continue
            with archive.open(info) as src, open(DEST / name, "wb") as out:
                out.write(src.read())
            written += 1

    photos = sorted(p for p in DEST.iterdir() if p.is_file() and p.name != ".gitkeep")
    print(f"extracted {written} files -> {DEST} ({len(photos)} photos)")


if __name__ == "__main__":
    main()