"""Tests for the smart-albums grouping built on saved embeddings."""

from __future__ import annotations

import unittest
from pathlib import Path

import numpy as np

from gallery.albums import (
    Album,
    find_album,
    group_albums,
    rename_album,
    select_k,
    silhouette,
)
from gallery.index import Photo


def make_photos(count: int) -> list[Photo]:
    """Return count dummy photos whose ids sort in the order given."""
    return [
        Photo(photo_id=f"photo-{i:03d}", path=Path(f"photo-{i:03d}.jpeg"))
        for i in range(count)
    ]


def two_clusters(per_cluster: int = 6, dim: int = 8) -> np.ndarray:
    """Return unit rows in two tight, clearly separated clusters."""
    rng = np.random.default_rng(0)
    first = np.zeros((per_cluster, dim), dtype=np.float32)
    second = np.zeros((per_cluster, dim), dtype=np.float32)
    first[:, 0] = 1.0
    second[:, 1] = 1.0
    first += rng.normal(scale=0.01, size=first.shape).astype(np.float32)
    second += rng.normal(scale=0.01, size=second.shape).astype(np.float32)
    return np.vstack([first, second])


class GroupAlbumsTests(unittest.TestCase):
    """Grouping, naming and membership rules the notebook relies on."""

    def test_members_are_partitioned_and_all_used(self) -> None:
        """Every photo lands in exactly one album."""
        photos = make_photos(12)
        matrix = two_clusters()
        albums = group_albums(photos, matrix, k=2)
        seen = [photo.photo_id for album in albums for photo in album.members]
        self.assertEqual(sorted(seen), sorted(photo.photo_id for photo in photos))
        self.assertEqual(len(seen), len(set(seen)))

    def test_albums_are_named_and_ordered_largest_first(self) -> None:
        """Names start at Album 1 and the biggest group comes first."""
        albums = group_albums(make_photos(12), two_clusters(), k=2)
        self.assertEqual([album.name for album in albums], ["Album 1", "Album 2"])
        self.assertEqual([album.album_id for album in albums], ["album-1", "album-2"])
        self.assertGreaterEqual(len(albums[0]), len(albums[1]))

    def test_cover_is_the_member_closest_to_the_centre(self) -> None:
        """The cover is the member nearest the album centre."""
        photos = make_photos(12)
        matrix = two_clusters()
        album = group_albums(photos, matrix, k=2)[0]
        rows = matrix / np.linalg.norm(matrix, axis=1, keepdims=True)
        centre = rows[[photos.index(photo) for photo in album.members]].mean(axis=0)
        centre /= np.linalg.norm(centre)
        scores = {
            photo.photo_id: float(rows[photos.index(photo)] @ centre) for photo in album.members
        }
        self.assertEqual(album.cover.photo_id, max(scores, key=scores.get))

    def test_row_count_mismatch_is_rejected(self) -> None:
        """A matrix that is not one row per photo is a caller bug."""
        with self.assertRaises(ValueError):
            group_albums(make_photos(12), two_clusters()[:11])

    def test_empty_gallery_returns_no_albums(self) -> None:
        """An empty gallery produces no albums instead of raising."""
        self.assertEqual(group_albums([], np.zeros((0, 8), dtype=np.float32)), [])

    def test_rename_keeps_members_and_strips_whitespace(self) -> None:
        """Renaming changes only the name, and trims it."""
        albums = group_albums(make_photos(12), two_clusters(), k=2)
        before = [photo.photo_id for photo in albums[0].members]
        rename_album(albums, albums[0].album_id, "  風景  ")
        self.assertEqual(albums[0].name, "風景")
        self.assertEqual([photo.photo_id for photo in albums[0].members], before)

    def test_rename_rejects_blank_name(self) -> None:
        """A blank album name is rejected."""
        albums = [Album(album_id="album-1", name="Album 1")]
        with self.assertRaises(ValueError):
            rename_album(albums, "album-1", "   ")

    def test_unknown_album_raises_key_error(self) -> None:
        """Looking up an unknown album id raises KeyError."""
        with self.assertRaises(KeyError):
            find_album([Album(album_id="album-1", name="Album 1")], "album-9")


class SelectKTests(unittest.TestCase):
    """The automatic album count follows the data instead of a magic number."""

    def test_two_separated_clusters_score_higher_than_one(self) -> None:
        """Two real clusters outscore a single blob."""
        matrix = two_clusters()
        rows = matrix / np.linalg.norm(matrix, axis=1, keepdims=True)
        labels_one = np.zeros(len(rows), dtype=np.int64)
        labels_two = np.array([0] * 6 + [1] * 6, dtype=np.int64)
        self.assertGreater(silhouette(rows, labels_two), silhouette(rows, labels_one))

    def test_select_k_stays_within_the_requested_range(self) -> None:
        """The chosen k never leaves the requested range."""
        k, score = select_k(two_clusters(), k_min=2, k_max=3, seed=0)
        self.assertIn(k, (2, 3))
        self.assertGreater(score, 0.0)

    def test_silhouette_of_a_single_group_is_not_a_score(self) -> None:
        """One group has no silhouette, reported as -1."""
        rows = two_clusters()
        self.assertEqual(silhouette(rows, np.zeros(len(rows), dtype=np.int64)), -1.0)


if __name__ == "__main__":
    unittest.main()