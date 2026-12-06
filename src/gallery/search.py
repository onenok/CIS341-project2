"""Cosine-similarity ranking and the lazy search entry point.

The maths lives here so the notebook and the Gradio app share one
implementation. :class:`SearchEngine` owns the model and the matrix: it loads a
saved index when one exists and rebuilds it from the photo folder when it does
not, which is exactly what a fresh Colab session needs.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np

from .config import CLIP_MODEL_NAME, EMBEDDING_DIM, INDEX_DIR
from .index import Photo


def normalize(vectors: np.ndarray) -> np.ndarray:
    """Scale each row to unit length so a dot product equals cosine similarity."""
    vectors = np.atleast_2d(np.asarray(vectors, dtype=np.float32))
    norms = np.linalg.norm(vectors, axis=1, keepdims=True)
    return vectors / np.clip(norms, 1e-12, None)


def rank(
    query_vector: np.ndarray,
    matrix: np.ndarray,
    photos: list[Photo],
    k: int = 5,
) -> list[tuple[Path, float]]:
    """Return ``(path, score)`` pairs, best first.

    The query is normalised and dotted with every row of ``matrix``; rows are
    assumed to line up with ``photos``. A ``k`` larger than the gallery returns
    the whole gallery, and an empty gallery returns ``[]``.
    """
    if not photos or k <= 0:
        return []
    scores = np.asarray(matrix, dtype=np.float32) @ normalize(query_vector)[0]
    k = min(k, len(photos))
    order = np.argsort(-scores, kind="stable")[:k]
    return [(photos[int(i)].path, float(scores[int(i)])) for i in order]


@dataclass(frozen=True)
class Hit:
    """One row of the mixed ranking: a photo or a video frame, plus its cosine score."""

    kind: str
    score: float
    photo: Photo | None = None
    frame: object | None = None

    @property
    def label(self) -> str:
        """Return the photo ID or the frame ID, whichever this hit carries."""
        if self.photo is not None:
            return self.photo.photo_id
        return getattr(self.frame, "frame_id", "")

    @property
    def thumbnail(self) -> Path:
        """Return the image to show in the result grid."""
        if self.photo is not None:
            return self.photo.path
        return Path(getattr(self.frame, "thumbnail"))


def rank_mixed(
    query_vector: np.ndarray,
    photos: list[Photo],
    photo_matrix: np.ndarray,
    frames: list,
    frame_matrix: np.ndarray,
    k: int = 5,
    *,
    one_frame_per_clip: bool = True,
) -> list[Hit]:
    """Score photos and video frames with one query and return a single ranked list.

    Both matrices must already be L2-normalised and built with the same encoder, so
    the two dot products are on the same scale and can be compared directly. A
    clip that contributes several similar frames keeps only its best frame: the
    result list should show different moments, not eight rows of the same shot.
    """
    hits: list[Hit] = []
    if photos and len(photo_matrix):
        scores = np.asarray(photo_matrix, dtype=np.float32) @ normalize(query_vector)[0]
        hits.extend(
            Hit("photo", float(score), photo=photo)
            for photo, score in zip(photos, scores, strict=True)
        )
    if frames and len(frame_matrix):
        scores = np.asarray(frame_matrix, dtype=np.float32) @ normalize(query_vector)[0]
        hits.extend(
            Hit("frame", float(score), frame=frame)
            for frame, score in zip(frames, scores, strict=True)
        )
    if not hits or k <= 0:
        return []
    hits.sort(key=lambda hit: -hit.score)
    if one_frame_per_clip:
        seen: set[str] = set()
        kept: list[Hit] = []
        for hit in hits:
            if hit.kind == "frame":
                video_id = str(getattr(hit.frame, "video_id", ""))
                if video_id in seen:
                    continue
                seen.add(video_id)
            kept.append(hit)
        hits = kept
    return hits[:k]


class SearchEngine:
    """Text-to-photo search over an index that loads or rebuilds itself on demand."""

    def __init__(
        self,
        model_name: str = CLIP_MODEL_NAME,
        device: str | None = None,
        index_dir: Path | None = None,
        batch_size: int = 32,
    ) -> None:
        self.model_name = model_name
        self.device = device
        self.index_dir = INDEX_DIR if index_dir is None else index_dir
        self.batch_size = batch_size
        self._encoder: object | None = None
        self._photos: list[Photo] = []
        self._matrix = np.zeros((0, EMBEDDING_DIM), dtype=np.float32)
        self._ready = False

    @property
    def photos(self) -> list[Photo]:
        """Return the photos in matrix order."""
        return self._photos

    @property
    def matrix(self) -> np.ndarray:
        """Return the embedding matrix, one normalised row per photo."""
        return self._matrix

    def encoder(self) -> object:
        """Load the CLIP model on first use and keep it."""
        if self._encoder is None:
            from .embed import load_encoder

            self._encoder = load_encoder(self.model_name, self.device)
        return self._encoder

    def build(self, photos: list[Photo] | None = None) -> int:
        """Encode the gallery (or ``photos``) and return how many rows were built."""
        from .index import build_index

        self._photos, self._matrix = build_index(photos, self.encoder(), self.batch_size)
        self._ready = True
        return len(self._photos)

    def save(self) -> Path:
        """Persist the current matrix and manifest; return the matrix path."""
        from .index import save_index

        return save_index(self._photos, self._matrix, self.index_dir)

    def load(self) -> bool:
        """Load a previously saved index; return ``False`` when there is none."""
        from .index import load_index

        try:
            self._photos, self._matrix = load_index(self.index_dir)
        except (FileNotFoundError, OSError, ValueError):
            return False
        self._ready = True
        return True

    def ensure(self) -> int:
        """Make the engine usable, rebuilding and saving the index if needed."""
        if not self._ready:
            if not self.load():
                self.build()
                self.save()
        return len(self._photos)

    def search(self, query: str, k: int = 5) -> list[tuple[Path, float]]:
        """Return up to ``k`` ``(path, score)`` pairs for an English description."""
        if not query or not query.strip():
            return []
        self.ensure()
        if not self._photos:
            return []
        from .embed import encode_texts

        return rank(encode_texts(self.encoder(), [query]), self._matrix, self._photos, k)
