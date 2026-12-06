"""Gallery scanning and index persistence.

A photo is identified by its filename stem, which satisfies the "unique ID that
stays the same when photos are added or the gallery is reloaded" requirement.

The embedding matrix is written next to the manifest, so reloading reproduces the
same ranking without re-encoding anything. :func:`build_index` regenerates both
from the photo folder, which is what a fresh Colab session relies on.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from .config import EMBEDDING_DIM, IMAGE_SUFFIXES, INDEX_DIR, PHOTO_DIR, ROOT

#: Name of the matrix file written by :func:`save_index`.
EMBEDDING_FILE = "embeddings.npy"
#: Name of the ID -> path mapping written by :func:`save_manifest`.
MANIFEST_FILE = "manifest.json"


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


def _manifest_entry(path: Path) -> str:
    """Return the path relative to the repo, or absolute when the photo lives outside it.

    Photos added by the extras part of the project may sit under `data/extra/` or
    even in a folder outside the repo; `Path.relative_to` raises for those, so
    store an absolute path instead and let :func:`load_manifest` resolve it.
    """
    try:
        return path.relative_to(ROOT).as_posix()
    except ValueError:
        return path.as_posix()


def _manifest_path(entry: str) -> Path:
    """Resolve a manifest entry back to a photo path (absolute entries stay absolute)."""
    path = Path(entry)
    return path if path.is_absolute() else (ROOT / path).resolve()


def save_manifest(photos: list[Photo], out_dir: Path = INDEX_DIR) -> Path:
    """Write the ID -> path mapping next to the embedding matrix."""
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest = out_dir / MANIFEST_FILE
    payload = [{"id": p.photo_id, "path": _manifest_entry(p.path)} for p in photos]
    manifest.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return manifest


def load_manifest(path: Path = INDEX_DIR / MANIFEST_FILE) -> list[Photo]:
    """Read the ID -> path mapping saved by :func:`save_manifest`."""
    entries = json.loads(path.read_text(encoding="utf-8"))
    return [Photo(e["id"], _manifest_path(e["path"])) for e in entries]


def build_index(
    photos: list[Photo] | None = None,
    encoder: object | None = None,
    batch_size: int = 32,
) -> tuple[list[Photo], np.ndarray]:
    """Encode every photo and return ``(photos, matrix)`` with rows in ``photos`` order.

    The matrix is L2-normalised, so a dot product is already the cosine
    similarity. Rows line up with ``photos``: row ``i`` is ``photos[i]``.
    """
    from .embed import encode_images, load_encoder
    from .search import normalize

    photos = scan_gallery() if photos is None else photos
    if not photos:
        return [], np.zeros((0, EMBEDDING_DIM), dtype=np.float32)
    encoder = load_encoder() if encoder is None else encoder
    matrix = normalize(encode_images(encoder, [p.path for p in photos], batch_size))
    return photos, matrix


def save_index(photos: list[Photo], matrix: np.ndarray, out_dir: Path = INDEX_DIR) -> Path:
    """Write the matrix and its manifest together; return the matrix path."""
    if len(photos) != matrix.shape[0]:
        raise ValueError(f"{len(photos)} photos but {matrix.shape[0]} embedding rows")
    out_dir.mkdir(parents=True, exist_ok=True)
    save_manifest(photos, out_dir)
    path = out_dir / EMBEDDING_FILE
    np.save(path, np.asarray(matrix, dtype=np.float32))
    return path


def load_index(out_dir: Path = INDEX_DIR) -> tuple[list[Photo], np.ndarray]:
    """Reload the pair written by :func:`save_index`; raise if they disagree."""
    photos = load_manifest(out_dir / MANIFEST_FILE)
    matrix = np.load(out_dir / EMBEDDING_FILE)
    if matrix.ndim != 2 or matrix.shape[0] != len(photos):
        raise ValueError(
            f"{out_dir} is inconsistent: {len(photos)} photos, {matrix.shape} matrix"
        )
    if matrix.shape[1] != EMBEDDING_DIM:
        raise ValueError(
            f"{out_dir} holds {matrix.shape[1]}-dimensional vectors but the model "
            f"produces {EMBEDDING_DIM}; rebuild the index"
        )
    norms = np.linalg.norm(matrix, axis=1)
    if norms.size and not np.allclose(norms, 1.0, atol=1e-3):
        raise ValueError(
            f"{out_dir} matrix rows are not unit length "
            f"(min {norms.min():.3f}, max {norms.max():.3f}); rebuild the index"
        )
    return photos, matrix
