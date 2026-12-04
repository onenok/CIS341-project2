"""Near-duplicate detection over the saved embeddings (Finding duplicates extra).

Every pair of photos is compared by cosine similarity; pairs above a threshold the
project sets for itself are linked, and linked photos are collapsed into one group
with union-find so the UI shows each group once instead of once per pair.

"Nearly identical" is a property of the data, not a universal number, so the
threshold is a parameter with a documented default that the notebook justifies
against the measured score distribution.

The keep suggestion prefers, in order: a stored quality rating when the labels
module provides one, then pixel count, then file size. The rule is spelled out in
the returned reason so a human can disagree with it.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np

from .index import Photo

#: Similarity at or above this counts as a near-duplicate candidate. Calibrated on
#: the 300-photo gallery; the notebook cell records the measured gap between the
#: nearly identical pair and the highest-scoring similar-but-different pair.
DEFAULT_THRESHOLD = 0.95


@dataclass(frozen=True)
class DuplicateGroup:
    """One group of photos that all look like the same picture.

    pairs holds every above-threshold edge inside the group, so the UI can show
    two IDs and a score; best_pair is the highest-scoring one and is the natural
    pair to lay out side by side.
    """

    members: tuple[Photo, ...]
    pairs: tuple[tuple[Photo, Photo, float], ...]

    @property
    def best_pair(self) -> tuple[Photo, Photo, float]:
        """Return the highest-scoring pair in the group."""
        return self.pairs[0]

    @property
    def score(self) -> float:
        """Return the highest pairwise similarity in the group."""
        return self.pairs[0][2]

    def keep(self) -> tuple[Photo, str]:
        """Return the photo worth keeping and a one-line reason."""
        return suggest_keep(self.pairs[0][0], self.pairs[0][1])


def similarity_matrix(matrix: np.ndarray) -> np.ndarray:
    """Return the full pairwise cosine similarity matrix for unit rows."""
    rows = np.atleast_2d(np.asarray(matrix, dtype=np.float32))
    rows = rows / np.clip(np.linalg.norm(rows, axis=1, keepdims=True), 1e-12, None)
    return rows @ rows.T


def _union_find(n: int, edges: list[tuple[int, int]]) -> np.ndarray:
    """Link edge endpoints and return the component label of every index."""
    parent = list(range(n))

    def find(x: int) -> int:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for a, b in edges:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra
    return np.array([find(i) for i in range(n)], dtype=np.int64)


def find_duplicates(
    photos: list[Photo],
    matrix: np.ndarray,
    *,
    threshold: float = DEFAULT_THRESHOLD,
) -> list[DuplicateGroup]:
    """Return the near-duplicate groups, strongest group first.

    photos[i] must be row i of matrix. Only the upper triangle is compared, so
    (a, b) and (b, a) never both appear, and a group of three copies is reported
    once rather than as three pairs.
    """
    if len(photos) != len(matrix):
        raise ValueError(f"{len(photos)} photos but {len(matrix)} embedding rows")
    if len(photos) < 2:
        return []
    sims = similarity_matrix(matrix)
    rows, cols = np.triu_indices(len(photos), k=1)
    scores = sims[rows, cols]
    hit = scores >= threshold
    edges = [(int(r), int(c)) for r, c in zip(rows[hit], cols[hit])]
    if not edges:
        return []
    labels = _union_find(len(photos), edges)
    by_label: dict[int, list[tuple[Photo, Photo, float]]] = {}
    for r, c in edges:
        by_label.setdefault(int(labels[r]), []).append((photos[r], photos[c], float(sims[r, c])))
    groups: list[DuplicateGroup] = []
    for pairs in by_label.values():
        pairs.sort(key=lambda item: (-item[2], item[0].photo_id, item[1].photo_id))
        members: list[Photo] = []
        for a, b, _ in pairs:
            for photo in (a, b):
                if photo not in members:
                    members.append(photo)
        groups.append(DuplicateGroup(members=tuple(members), pairs=tuple(pairs)))
    groups.sort(key=lambda group: (-group.score, group.members[0].photo_id))
    return groups


def _quality(photo_id: str) -> int | None:
    """Return the stored quality rating for a photo, or None when there is none.

    The labels module belongs to the tagging work and may not exist yet, so the
    import is optional: duplicates still works, only with a weaker reason.
    """
    try:
        from .labels import quality
    except ImportError:
        return None
    except Exception:
        return None
    try:
        value = quality(photo_id)
    except Exception:
        return None
    return value if isinstance(value, int) else None


def _pixels(path: Path) -> int:
    """Return width * height, or 0 when the file cannot be read."""
    try:
        from PIL import Image

        with Image.open(path) as image:
            width, height = image.size
        return int(width) * int(height)
    except Exception:
        return 0


def _megapixels(pixels: int) -> str:
    return f"{pixels / 1_000_000:.1f} MP" if pixels else "unknown size"


def suggest_keep(first: Photo, second: Photo) -> tuple[Photo, str]:
    """Return which photo to keep and why, preferring a stored quality rating.

    Quality wins because it is a deliberate human judgement; resolution and file
    size only stand in for "more detail survived" when no rating exists yet.
    """
    qa, qb = _quality(first.photo_id), _quality(second.photo_id)
    if qa is not None or qb is not None:
        if (qa if qa is not None else -1) >= (qb if qb is not None else -1):
            winner, loser, wa, wb = first, second, qa, qb
        else:
            winner, loser, wa, wb = second, first, qb, qa
        reason = (
            f"{winner.photo_id} has stored quality {wa if wa is not None else 'Unrated'}"
            f" against {wb if wb is not None else 'Unrated'} for {loser.photo_id};"
            " the rated photo is the better copy to keep."
        )
        return winner, reason
    pa, pb = _pixels(first.path), _pixels(second.path)
    if pa != pb:
        winner, loser, wp, lp = (first, second, pa, pb) if pa > pb else (second, first, pb, pa)
        reason = (
            f"{winner.photo_id} is {_megapixels(wp)} against {_megapixels(lp)} for"
            f" {loser.photo_id}; the larger copy keeps more detail."
        )
        return winner, reason
    try:
        sa, sb = first.path.stat().st_size, second.path.stat().st_size
    except OSError:
        sa = sb = 0
    if sa != sb:
        winner, loser, ws, ls = (first, second, sa, sb) if sa > sb else (second, first, sb, sa)
        reason = (
            f"same pixel count, but {winner.photo_id} is {ws / 1024:.0f} KB against"
            f" {ls / 1024:.0f} KB for {loser.photo_id};"
            " the heavier file survived compression better."
        )
        return winner, reason
    winner, loser = first, second
    reason = (
        f"{winner.photo_id} and {loser.photo_id} are the same size and weight;"
        " keep either one, they carry the same information."
    )
    return winner, reason
