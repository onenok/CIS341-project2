"""Tests for near-duplicate detection over saved embeddings."""

from __future__ import annotations

import unittest
from pathlib import Path
from unittest import mock

import numpy as np

from gallery.duplicates import (
    DEFAULT_THRESHOLD,
    find_duplicates,
    similarity_matrix,
    suggest_keep,
)
from gallery.index import Photo


def make_photos(count: int) -> list[Photo]:
    """Return count dummy photos whose ids sort in the order given."""
    return [
        Photo(photo_id=f"photo-{i:03d}", path=Path(f"photo-{i:03d}.jpeg"))
        for i in range(count)
    ]


def unit(*values: float) -> np.ndarray:
    """Return one L2-normalised row."""
    row = np.asarray(values, dtype=np.float32)
    return row / np.linalg.norm(row)


class FindDuplicatesTests(unittest.TestCase):
    """Grouping rules: one group per cluster of copies, not one per pair."""

    def test_three_copies_become_one_group_not_three_pairs(self) -> None:
        """Three copies of one photo are one group, not three pairs."""
        photos = make_photos(4)
        matrix = np.vstack([unit(1, 0, 0), unit(1, 0.01, 0), unit(1, 0, 0.01), unit(0, 1, 0)])
        groups = find_duplicates(photos, matrix)
        self.assertEqual(len(groups), 1)
        self.assertEqual(len(groups[0].members), 3)
        self.assertEqual(len(groups[0].pairs), 3)

    def test_copies_are_not_flagged_below_the_threshold(self) -> None:
        """A merely similar pair stays below the default threshold."""
        photos = make_photos(2)
        matrix = np.vstack([unit(1, 0), unit(1, 1)])
        self.assertGreater(similarity_matrix(matrix)[0, 1], 0.6)
        self.assertEqual(find_duplicates(photos, matrix), [])

    def test_threshold_is_inclusive_and_configurable(self) -> None:
        """The threshold is a >= comparison and can be overridden."""
        photos = make_photos(2)
        similarity = 0.9
        matrix = np.vstack([unit(1, 0), unit(cos := similarity, np.sqrt(1 - cos**2))])
        self.assertEqual(find_duplicates(photos, matrix, threshold=0.95), [])
        self.assertEqual(len(find_duplicates(photos, matrix, threshold=0.89)), 1)

    def test_default_threshold_matches_the_documented_value(self) -> None:
        """The published default is what the code uses."""
        self.assertEqual(DEFAULT_THRESHOLD, 0.95)

    def test_strongest_group_comes_first_and_best_pair_is_the_top_score(self) -> None:
        """Groups are ordered by their strongest pair."""
        photos = make_photos(4)
        matrix = np.vstack(
            [unit(1, 0, 0), unit(0.97, 0.24, 0), unit(0, 1, 0), unit(0.01, 0.9999, 0)]
        )
        groups = find_duplicates(photos, matrix)
        self.assertEqual(len(groups), 2)
        self.assertGreaterEqual(groups[0].score, groups[1].score)
        self.assertEqual(groups[0].best_pair[2], max(pair[2] for pair in groups[0].pairs))

    def test_too_few_photos_is_not_an_error(self) -> None:
        """Fewer than two photos is an empty result, not an error."""
        self.assertEqual(find_duplicates([], np.zeros((0, 8), dtype=np.float32)), [])
        self.assertEqual(find_duplicates(make_photos(1), np.zeros((1, 8), dtype=np.float32)), [])

    def test_row_count_mismatch_is_rejected(self) -> None:
        """A matrix that is not one row per photo is a caller bug."""
        with self.assertRaises(ValueError):
            find_duplicates(make_photos(3), np.zeros((2, 8), dtype=np.float32))


class SuggestKeepTests(unittest.TestCase):
    """The keep rule must explain itself, and prefer a stored quality rating."""

    def test_pixel_count_decides_when_no_quality_rating_exists(self) -> None:
        """Without a rating, the larger image is kept."""
        with mock.patch("gallery.duplicates._quality", return_value=None):
            with mock.patch(
                "gallery.duplicates._pixels", side_effect=[4_000_000, 1_000_000]
            ):
                winner, reason = suggest_keep(make_photos(2)[0], make_photos(2)[1])
        self.assertEqual(winner.photo_id, "photo-000")
        self.assertIn("4.0 MP", reason)

    def test_quality_rating_wins_over_pixel_count(self) -> None:
        """A stored quality rating outranks pixel count."""
        def rating(photo_id: str) -> int:
            return 1 if photo_id.endswith("000") else 3

        with mock.patch("gallery.duplicates._quality", side_effect=rating):
            winner, reason = suggest_keep(make_photos(2)[1], make_photos(2)[0])
        self.assertEqual(winner.photo_id, "photo-001")
        self.assertIn("quality", reason)


if __name__ == "__main__":
    unittest.main()
