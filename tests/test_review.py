"""Tests for the quality-rating review tool; no Gradio rendering needed."""

from __future__ import annotations

import csv
import tempfile
import unittest
from pathlib import Path

from gallery import labels, review


class SelectRowsTests(unittest.TestCase):
    """The filter decides which photos the review page shows."""

    def test_score_filter_keeps_only_that_score(self):
        """A score filter never lets another score through."""
        rows = review.select_rows("2 級")
        self.assertTrue(rows)
        self.assertTrue(all(row["score"] == 2 for row in rows))
        every = review.select_rows("全部")
        self.assertEqual(len(rows), sum(1 for row in every if row["score"] == 2))

    def test_marked_filters_split_the_same_photo_set(self):
        """Marked and unmarked together cover every photo once."""
        marks = {"pexels-photo-10787150": "同意"}
        marked = review.select_rows("已標記", marks)
        unmarked = review.select_rows("未標記", marks)
        self.assertEqual([row["photo_id"] for row in marked], ["pexels-photo-10787150"])
        self.assertNotIn("pexels-photo-10787150", [row["photo_id"] for row in unmarked])
        self.assertEqual(len(marked) + len(unmarked), len(review.select_rows("全部", marks)))

    def test_unknown_filter_is_rejected(self):
        """A filter that is not offered is an error, not a silent no-op."""
        with self.assertRaises(ValueError):
            review.select_rows("9 級")

    def test_every_stored_photo_is_selectable(self):
        """The unfiltered page shows every photo the cache knows about."""
        self.assertEqual(len(review.select_rows("全部")), len(labels.photo_ids()))


class RecordMarkTests(unittest.TestCase):
    """Verdicts survive as one row per photo."""

    def test_records_and_then_replaces_one_row(self):
        """Recording twice for one photo leaves a single, updated row."""
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "marks.csv"
            review.record_mark("pexels-photo-10787150", 3, "應更差", path)
            review.record_mark("wikimedia-178802800", 1, "同意", path)
            review.record_mark("pexels-photo-10787150", 3, "同意", path)
            marks = review.load_marks(path)
            self.assertEqual(
                marks,
                {"pexels-photo-10787150": "同意", "wikimedia-178802800": "同意"},
            )
            with open(path, encoding="utf-8", newline="") as handle:
                rows = list(csv.DictReader(handle))
            self.assertEqual(len(rows), 2)
            self.assertEqual(rows[0]["model_score"], "3")
            self.assertTrue(rows[0]["marked_at"])

    def test_unknown_verdict_is_rejected(self):
        """Only the three offered verdicts can be stored."""
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "marks.csv"
            with self.assertRaises(ValueError):
                review.record_mark("pexels-photo-10787150", 3, "可能吧", path)
            self.assertFalse(path.exists())


class RenderTests(unittest.TestCase):
    """Captions and the summary line carry the numbers a reviewer needs."""

    def test_caption_does_not_repeat_the_score(self):
        """The stored label already carries the score, so it is not doubled."""
        caption = review.gallery_items(review.select_rows("3 級"))[0][1]
        self.assertNotIn("3：3：", caption)

    def test_caption_carries_id_and_rating(self):
        """A caption always names the photo and its rating."""
        items = review.gallery_items(review.select_rows("1 級"))
        self.assertEqual(len(items), 1)
        path, caption = items[0]
        self.assertTrue(Path(path).exists())
        self.assertIn("wikimedia-178802800", caption)
        self.assertIn("1：", caption)

    def test_marked_photo_is_flagged_in_the_caption(self):
        """An earlier verdict shows up next to the caption."""
        rows = review.select_rows("全部", {"pexels-photo-10787150": "應更好"})
        captions = dict(review.gallery_items(rows))
        self.assertTrue(any("已標記：應更好" in caption for caption in captions.values()))

    def test_stats_reports_totals_and_disagreements(self):
        """The summary separates agreements from disagreements."""
        text = review.stats_text({"pexels-photo-10787150": "應更好", "wikimedia-178802800": "同意"})
        self.assertIn(str(len(labels.photo_ids())), text)
        self.assertIn("已檢視 **2**", text)
        self.assertIn("**1** 張與模型不一致", text)


if __name__ == "__main__":
    unittest.main()
