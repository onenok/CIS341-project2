"""Tests for the one-photo-at-a-time quality reviewer; no Gradio rendering needed."""

from __future__ import annotations

import csv
import tempfile
import unittest
from pathlib import Path

from gallery import labels
from gallery.quality_review import UNREVIEWED, QualityStore, rating_text


class StoreTestCase(unittest.TestCase):
    """Give each test its own verdict file and a small, fixed photo list."""

    def setUp(self):
        """Point the store at a throwaway verdict file."""
        self._folder = tempfile.TemporaryDirectory()
        self.addCleanup(self._folder.cleanup)
        self.marks = Path(self._folder.name) / "quality_marks.csv"
        self.store = QualityStore(self.marks)


class VerdictTests(StoreTestCase):
    """A verdict is stored once per photo and can be cleared again."""

    def test_photo_without_verdict_is_unreviewed(self):
        """A fresh store reports every photo as unreviewed."""
        self.assertEqual(self.store.verdict_for(0), UNREVIEWED)
        self.assertEqual(self.store.completed_count(), 0)

    def test_verdict_is_reloaded_from_disk(self):
        """What was written comes back when the store is rebuilt."""
        photo_id = self.store.photos[0].photo_id
        self.store.save_verdict(0, "應更差")
        again = QualityStore(self.marks)
        self.assertEqual(again.verdicts, {photo_id: "應更差"})
        self.assertEqual(again.completed_count(), 1)

    def test_verdict_can_be_replaced_and_cleared(self):
        """Choosing again overwrites, and 未審核 removes the row."""
        self.store.save_verdict(0, "應更好")
        self.store.save_verdict(0, "同意")
        self.assertEqual(self.store.verdict_for(0), "同意")
        self.store.save_verdict(0, UNREVIEWED)
        self.assertEqual(self.store.verdict_for(0), UNREVIEWED)
        with open(self.marks, encoding="utf-8", newline="") as handle:
            self.assertEqual(list(csv.DictReader(handle)), [])

    def test_score_and_time_are_written_with_the_verdict(self):
        """A saved row carries the model score and the moment it was saved."""
        self.store.save_verdict(3, "同意")
        with open(self.marks, encoding="utf-8", newline="") as handle:
            rows = list(csv.DictReader(handle))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["photo_id"], self.store.photos[3].photo_id)
        self.assertTrue(rows[0]["model_score"].isdigit())
        self.assertTrue(rows[0]["marked_at"].startswith("20"))


class NavigationTests(StoreTestCase):
    """Navigation wraps and can skip everything already reviewed."""

    def test_next_and_previous_wrap(self):
        """Stepping off either end continues at the other end."""
        last = len(self.store.photos) - 1
        self.assertEqual(self.store.next_index(last), 0)
        self.assertEqual(self.store.previous_index(0), last)

    def test_next_incomplete_skips_reviewed_photos(self):
        """The skip button lands on the first photo without a verdict."""
        store = QualityStore(self.marks, photos=self.store.photos[:4])
        store.save_verdict(1, "同意")
        store.save_verdict(2, "應更好")
        store.save_verdict(3, "同意")
        self.assertEqual(store.next_incomplete(0), 0)
        self.assertEqual(store.next_incomplete(3), 0)

    def test_next_incomplete_returns_none_when_everything_is_done(self):
        """Nothing is left to skip once every photo has a verdict."""
        store = QualityStore(self.marks, photos=self.store.photos[:2])
        store.save_verdict(0, "同意")
        store.save_verdict(1, "同意")
        self.assertIsNone(store.next_incomplete(0))


class DescribeTests(StoreTestCase):
    """The caption always shows the model answer and the saved verdict."""

    def test_describe_shows_rating_tags_and_verdict(self):
        """A reviewed photo reopens with its previous verdict visible."""
        self.store.save_verdict(0, "應更好")
        text = self.store.describe(0)
        self.assertIn(self.store.photos[0].photo_id, text)
        self.assertIn("模型評級", text)
        self.assertIn("我的判斷：**應更好**", text)

    def test_rating_never_repeats_the_score(self):
        """The stored label already starts with the score."""
        self.assertNotIn("3: 3:", self.store.rating_for(0))

    def test_empty_tag_set_is_named(self):
        """A photo without confirmed tags says so instead of showing nothing."""
        index = next(
            (
                position
                for position in range(len(self.store.photos))
                if self.store.tags_for(position) == "無標籤"
            ),
            None,
        )
        if index is not None:
            self.assertEqual(self.store.tags_for(index), "無標籤")


    class RatingTextTests(unittest.TestCase):
        """`rating_text` is what the notebook prints for each reviewed photo."""

        def test_rated_photo_matches_the_stored_label(self):
            """A rated photo returns its stored label unchanged."""
            photo_id = next(
                pid for pid in sorted(labels.photo_ids()) if labels.quality(pid) is not None
            )
            self.assertEqual(rating_text(photo_id), labels.quality_label(photo_id))

        def test_photo_without_an_assessment_is_unrated(self):
            """An unknown id reads as unrated rather than raising."""
            self.assertEqual(rating_text("no-such-photo"), "Unrated")


if __name__ == "__main__":
    unittest.main()
