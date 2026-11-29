"""Gallery scanning and index persistence.

A photo is identified by its filename stem, which satisfies the "unique ID that
stays the same when photos are added or the gallery is reloaded" requirement.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from .config import IMAGE_SUFFIXES, INDEX_DIR, PHOTO_DIR, ROOT


@dataclass(frozen=True)
class Photo:
    """One gallery photo: stable ID plus the file it lives in."""

    photo_id: str
    path: Path


def photo_id_for(path: Path) -> str:
    """Return the stable ID for a photo file (its filename without extension)."""
    return path.stem


def scan_gallery(*folders: Path) -> list[Photo]:
    """Return every image in ``folders`` (default: the supplied photo folder), sorted by ID."""
    roots = folders or (PHOTO_DIR,)
    photos: list[Photo] = []
    for root in roots:
        if not root.is_dir():
            continue
        for path in sorted(root.iterdir()):
            if path.is_file() and path.suffix.lower() in IMAGE_SUFFIXES:
                photos.append(Photo(photo_id_for(path), path))
    photos.sort(key=lambda p: p.photo_id)
    return photos


def save_manifest(photos: list[Photo], out_dir: Path = INDEX_DIR) -> Path:
    """Write the ID -> path mapping next to the embedding matrix."""
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest = out_dir / "manifest.json"
    payload = [{"id": p.photo_id, "path": p.path.relative_to(ROOT).as_posix()} for p in photos]
    manifest.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return manifest


def load_manifest(path: Path = INDEX_DIR / "manifest.json") -> list[Photo]:
    """Read the ID -> path mapping saved by :func:`save_manifest`."""
    entries = json.loads(path.read_text(encoding="utf-8"))
    return [Photo(e["id"], (ROOT / e["path"]).resolve()) for e in entries]