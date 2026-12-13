"""Unpack ``data/videos/videos.zip`` into ``data/videos/``.

``data/videos/sources.csv`` records the public URL of every clip and ``videos.zip``
holds the same eight MP4s, so a clone can play a clip without downloading anything.
Only the archive is versioned: the unpacked MP4s are git-ignored, the same way
``data/sample.zip`` works for the photos.

Usage
-----
    python tools/unpack_videos.py
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from gallery.config import ROOT  # noqa: E402
from gallery.video import CLIPS_ARCHIVE_FILE, VIDEO_DIR, extract_clips  # noqa: E402


def main() -> int:
    """Extract the archive and report any clip that is still missing."""
    target = VIDEO_DIR.relative_to(ROOT).as_posix()
    try:
        written, absent = extract_clips()
    except FileNotFoundError as error:
        print(f"[ERROR] {error}")
        print(f"        {CLIPS_ARCHIVE_FILE} is versioned; restore it with:")
        print(f"        git checkout -- {target}/{CLIPS_ARCHIVE_FILE}")
        return 1

    print(f"extracted {len(written)} files -> {target}/ ({len(written)} clips)")
    for row in absent:
        print(f"[WARN] {row['file']} is still absent; notebook 6.8.0 will download it from")
        print(f"       {row['url']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())