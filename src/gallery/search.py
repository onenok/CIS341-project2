"""Cosine-similarity ranking.

Encoding (CLIP) is added in Baseline Step 2/3; the ranking maths lives here so
the notebook and the app share one implementation.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np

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
    """TODO(Step 3): return ``(path, score)`` pairs, best first.

    Skeleton behaviour: normalises the query, takes the dot product with every
    row of ``matrix`` and returns the top ``k``. ``k`` larger than the gallery
    returns the whole gallery; an empty gallery returns ``[]``.
    """
    raise NotImplementedError("Implement in Baseline Step 3")