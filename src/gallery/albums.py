"""Group similar photos into albums for the Albums tab (Smart albums extra).

The grouping works on the embedding matrix that gallery.index already saves, so
it costs no extra encoding: one row per photo, already L2-normalised. The method
is spherical k-means (k-means on cosine distance), the same family as the
Assignment 2 exercise. The album count is chosen by silhouette score when the
caller does not pin it, so it follows the data instead of a magic number.

Nothing here touches Gradio: the module returns plain objects and the UI layer
decides how to show them.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from .index import Photo

#: Album names start here ("Album 1", "Album 2", ...), as the spec asks.
NAME_STEM = "Album"


@dataclass
class Album:
    """One group of similar photos plus the name the user sees."""

    album_id: str
    name: str
    members: list[Photo] = field(default_factory=list)

    @property
    def cover(self) -> Photo:
        """Return the member that best represents the album (closest to its centre)."""
        return self.members[0]

    def __len__(self) -> int:
        """Return how many photos the album holds."""
        return len(self.members)


def _rows(matrix: np.ndarray) -> np.ndarray:
    """Return float32 rows normalised so a dot product is cosine similarity."""
    rows = np.atleast_2d(np.asarray(matrix, dtype=np.float32))
    return rows / np.clip(np.linalg.norm(rows, axis=1, keepdims=True), 1e-12, None)


def _spherical_kmeans(
    matrix: np.ndarray,
    k: int,
    *,
    seed: int = 0,
    n_init: int = 4,
    max_iter: int = 60,
) -> tuple[np.ndarray, np.ndarray]:
    """Cluster unit rows into k groups; return (labels, centres).

    Similarity is the dot product, so a centre is the mean of its members pushed
    back onto the unit sphere. Several restarts are run and the one with the
    smallest inertia (1 - cosine to its own centre) wins, which keeps the result
    stable across runs for a fixed seed.
    """
    n = len(matrix)
    k = max(1, min(k, n))
    rng = np.random.default_rng(seed)
    best: tuple[float, np.ndarray, np.ndarray] | None = None
    for _ in range(n_init):
        centres = matrix[rng.choice(n, size=k, replace=False)].copy()
        labels = np.zeros(n, dtype=np.int64)
        for _ in range(max_iter):
            labels = (matrix @ centres.T).argmax(axis=1)
            updated = centres.copy()
            for c in range(k):
                mask = labels == c
                if not mask.any():
                    continue
                mean = matrix[mask].mean(axis=0)
                norm = float(np.linalg.norm(mean))
                if norm > 0:
                    updated[c] = mean / norm
            if np.allclose(updated, centres, atol=1e-6):
                centres = updated
                break
            centres = updated
        inertia = float((1.0 - np.einsum("ij,ij->i", matrix, centres[labels])).sum())
        if best is None or inertia < best[0]:
            best = (inertia, labels, centres)
    assert best is not None
    return best[1], best[2]


def silhouette(matrix: np.ndarray, labels: np.ndarray) -> float:
    """Return the mean silhouette score for cosine distance (-1..1, higher is better)."""
    matrix = _rows(matrix)
    n = len(matrix)
    groups = int(labels.max()) + 1 if n else 0
    if n < 3 or groups < 2:
        return -1.0
    sims = matrix @ matrix.T
    scores = np.zeros(n, dtype=np.float64)
    for i in range(n):
        own = labels == labels[i]
        own[i] = False
        if not own.any():
            continue
        a = 1.0 - float(sims[i, own].mean())
        b = np.inf
        for c in range(groups):
            if c == labels[i]:
                continue
            other = labels == c
            if other.any():
                b = min(b, 1.0 - float(sims[i, other].mean()))
        if not np.isfinite(b):
            continue
        denom = max(a, b)
        scores[i] = (b - a) / denom if denom > 0 else 0.0
    return float(scores.mean())


def select_k(
    matrix: np.ndarray,
    *,
    k_min: int = 4,
    k_max: int = 12,
    seed: int = 0,
) -> tuple[int, float]:
    """Pick the album count with the best silhouette score; return (k, score)."""
    n = len(matrix)
    k_max = max(1, min(k_max, n - 1 if n > 1 else 1))
    k_min = max(1, min(k_min, k_max))
    best_k, best_score = k_min, -1.0
    for k in range(k_min, k_max + 1):
        labels, _ = _spherical_kmeans(matrix, k, seed=seed)
        score = silhouette(matrix, labels)
        if score > best_score:
            best_k, best_score = k, score
    return best_k, best_score


def group_albums(
    photos: list[Photo],
    matrix: np.ndarray,
    *,
    k: int | None = None,
    seed: int = 0,
    k_min: int = 4,
    k_max: int = 12,
) -> list[Album]:
    """Group photos into albums using their embedding rows.

    photos[i] must be row i of matrix, which build_index and load_index both
    guarantee. When k is None the count is picked by silhouette score. Albums
    come back largest first, named "Album 1", "Album 2", ... and each album's
    members are ordered by closeness to the album centre, so album.cover is the
    thumbnail worth showing on the tab.
    """
    if len(photos) != len(matrix):
        raise ValueError(f"{len(photos)} photos but {len(matrix)} embedding rows")
    if not photos:
        return []
    rows = _rows(matrix)
    if k is None:
        k, _ = select_k(rows, k_min=k_min, k_max=k_max, seed=seed)
    labels, centres = _spherical_kmeans(rows, k, seed=seed)
    groups: dict[int, list[tuple[float, Photo]]] = {}
    for i, label in enumerate(labels):
        score = float(rows[i] @ centres[int(label)])
        groups.setdefault(int(label), []).append((score, photos[i]))
    ordered = sorted(groups.values(), key=lambda g: len(g), reverse=True)
    albums: list[Album] = []
    for index, group in enumerate(ordered, start=1):
        group.sort(key=lambda pair: (-pair[0], pair[1].photo_id))
        albums.append(
            Album(
                album_id=f"album-{index}",
                name=f"{NAME_STEM} {index}",
                members=[photo for _, photo in group],
            )
        )
    return albums


def find_album(albums: list[Album], album_id: str) -> Album:
    """Return the album with album_id; raise KeyError when it is unknown."""
    for album in albums:
        if album.album_id == album_id:
            return album
    raise KeyError(album_id)


def rename_album(albums: list[Album], album_id: str, new_name: str) -> list[Album]:
    """Rename one album in place; the members are untouched, as the spec requires."""
    name = new_name.strip()
    if not name:
        raise ValueError("album name must not be empty")
    find_album(albums, album_id).name = name
    return albums
