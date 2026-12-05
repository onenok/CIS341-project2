"""Tests for the gallery UI helpers that do not need Gradio to render."""

from __future__ import annotations

import unittest
from pathlib import Path

import numpy as np

from gallery import labels
from gallery.albums import group_albums
from gallery.duplicates import find_duplicates
from gallery.index import Photo
from gallery.ui import (
    BLANK_NAME_MESSAGE,
    NO_ALBUMS_MESSAGE,
    NO_DUPLICATES_MESSAGE,
    PICK_ALBUM_MESSAGE,
    UNRATED_LABEL,
    album_choices,
    album_summary,
    duplicate_report,
    format_album_covers,
    format_album_members,
    format_duplicate_pairs,
    format_results,
    rename_and_rerender,
)


def photos(count: int) -> list[Photo]:
    """Return count dummy photos."""
    return [Photo(photo_id=f"p{i}", path=Path(f"p{i}.jpeg")) for i in range(count)]


class FormatResultsTests(unittest.TestCase):
    """Step 4's caption rule: the ID, the score and the quality rating must be visible."""

    def test_scores_are_rendered_with_four_decimals(self) -> None:
        """A score is shown as text, not hidden in the widget."""
        items, status = format_results([(Path("a/b.jpeg"), 0.8333333)])
        self.assertEqual(items, [("a\\b.jpeg", "b — similarity: 0.8333｜Unrated")])
        self.assertIn("1 result", status)

    def test_photos_without_a_stored_rating_say_unrated(self) -> None:
        """A photo with no Decider answer is labelled, not silently omitted."""
        labels.reset_cache()
        items, _ = format_results([(Path("data/photos/definitely-not-cached.jpeg"), 0.5)])
        self.assertTrue(items[0][1].endswith(f"｜{UNRATED_LABEL}"))


class AlbumsTabTests(unittest.TestCase):
    """The Albums tab must show covers, open members, and rename safely."""

    def setUp(self) -> None:
        """Build two clearly separated clusters so the grouping is deterministic."""
        rows = np.vstack([np.tile([1.0, 0.0, 0.0], (4, 1)), np.tile([0.0, 1.0, 0.0], (3, 1))])
        self.albums = group_albums(photos(7), rows, k=2)

    def test_empty_gallery_has_an_explicit_message(self) -> None:
        """An empty index explains itself instead of showing a blank table."""
        self.assertEqual(album_summary([]), NO_ALBUMS_MESSAGE)

    def test_summary_lists_every_album_with_its_cover(self) -> None:
        """Each row carries the name, the size and the cover photo ID."""
        summary = album_summary(self.albums)
        for album in self.albums:
            self.assertIn(f"| {album.name} | {len(album)} | {album.cover.photo_id} |", summary)

    def test_covers_and_choices_cover_all_albums(self) -> None:
        """The cover gallery and the selector stay in sync with the album list."""
        self.assertEqual(len(format_album_covers(self.albums)), len(self.albums))
        self.assertEqual([value for _, value in album_choices(self.albums)], ["album-1", "album-2"])

    def test_members_include_the_cover_first(self) -> None:
        """Opening an album lists all its members, cover included and first."""
        album = self.albums[0]
        items, status = format_album_members(album)
        self.assertEqual(len(items), len(album))
        self.assertEqual(items[0][0], str(album.cover.path))
        self.assertIn(album.name, status)

    def test_rename_changes_the_name_but_never_the_members(self) -> None:
        """Renaming is cosmetic: the same photo IDs come back in the same order."""
        before = [photo.photo_id for photo in self.albums[0].members]
        state, covers, choices, members, status = rename_and_rerender(
            list(self.albums), "album-1", "  Seaside  "
        )
        self.assertEqual(state[0].name, "Seaside")
        self.assertEqual([photo.photo_id for photo in state[0].members], before)
        self.assertEqual(len(choices), len(self.albums))
        self.assertTrue(any("Seaside" in label for label, _ in choices))
        self.assertEqual(len(covers), len(self.albums))
        self.assertEqual(len(members), len(before))
        self.assertIn("Seaside", status)

    def test_blank_name_is_rejected_and_the_album_keeps_its_name(self) -> None:
        """An empty rename is refused instead of producing an unnamed album."""
        original = self.albums[0].name
        state, _, _, members, status = rename_and_rerender(list(self.albums), "album-1", "   ")
        self.assertEqual(state[0].name, original)
        self.assertEqual(members, [])
        self.assertEqual(status, BLANK_NAME_MESSAGE)

    def test_no_selection_asks_for_one(self) -> None:
        """Pressing rename before choosing an album explains what to do."""
        state, _, _, members, status = rename_and_rerender(list(self.albums), None, "X")
        self.assertEqual(members, [])
        self.assertEqual(status, PICK_ALBUM_MESSAGE)


class DuplicatesTabTests(unittest.TestCase):
    """The Duplicates tab must state the threshold and justify the keep choice."""

    def setUp(self) -> None:
        """Build one duplicated pair and one unrelated photo."""
        rows = np.vstack([np.array([1.0, 0.0, 0.0]), np.array([1.0, 0.0, 0.0]), [0.0, 1.0, 0.0]])
        self.groups = find_duplicates(photos(3), rows, threshold=0.95)

    def test_pairs_are_laid_out_two_per_group(self) -> None:
        """Each group contributes exactly two gallery items, side by side."""
        items = format_duplicate_pairs(self.groups)
        self.assertEqual(len(items), 2 * len(self.groups))
        self.assertIn("1.0000", items[0][1])

    def test_report_states_the_threshold_and_the_keep_reason(self) -> None:
        """The rule is printed, and every group carries a keep choice with a reason."""
        report = duplicate_report(self.groups, 0.95)
        self.assertIn("0.95", report)
        keep, reason = self.groups[0].keep()
        self.assertIn(keep.photo_id, report)
        self.assertIn(reason, report)

    def test_no_groups_explains_the_threshold_instead_of_showing_nothing(self) -> None:
        """Zero groups is a result worth explaining, not an empty table."""
        report = duplicate_report([], 0.95)
        self.assertIn(NO_DUPLICATES_MESSAGE, report)


if __name__ == "__main__":
    unittest.main()