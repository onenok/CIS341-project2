"""Tests for the 6.3.4 disagreement explanation store."""

from __future__ import annotations

import csv
import tempfile
import unittest
from pathlib import Path

from gallery.decider import TAG_DEFINITIONS
from gallery.disagreement_review import NOTES_COLUMNS, DisagreementStore

DISAGREEMENT_COLUMNS = (
    "photo_id",
    "tag",
    "manual",
    "decider",
    "probability",
    "comparable",
    "agree",
)


def write_csv(path: Path, fieldnames: tuple[str, ...], rows: list[dict[str, str]]) -> None:
    """Write a CSV the same way the notebook does, including the BOM."""
    with path.open("w", encoding="utf-8-sig", newline="") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def disagreement_row(
    photo_id: str, tag: str, manual: str, decider: str, probability: str
) -> dict[str, str]:
    """Build one 6.3.4 disagreement row."""
    return {
        "photo_id": photo_id,
        "tag": tag,
        "manual": manual,
        "decider": decider,
        "probability": probability,
        "comparable": "True",
        "agree": "False",
    }


class DisagreementStoreTests(unittest.TestCase):
    """Cover loading, persistence, and navigation of the notes file."""

    def setUp(self) -> None:
        """Create a temporary project with two photos and three disagreement rows."""
        self._temporary = tempfile.TemporaryDirectory()
        self.root = Path(self._temporary.name)
        (self.root / "data" / "photos").mkdir(parents=True)

        self.photos = {
            "pexels-photo-1": "data/photos/one.jpeg",
            "pexels-photo-2": "data/photos/two.jpeg",
        }
        for relative in self.photos.values():
            (self.root / relative).write_bytes(b"not-a-real-image")

        self.labels = tuple(tag.label for tag in TAG_DEFINITIONS)
        write_csv(
            self.root / "manual_labels_50.csv",
            ("photo_id", "relative_path", *self.labels),
            [
                {
                    "photo_id": photo_id,
                    "relative_path": relative,
                    **{
                        label: ("n" if label == "人物" else "y")
                        for label in self.labels
                    },
                }
                for photo_id, relative in self.photos.items()
            ],
        )
        write_csv(
            self.root / "tag_disagreements_50.csv",
            DISAGREEMENT_COLUMNS,
            [
                disagreement_row("pexels-photo-1", "人物", "否", "是", "0.7842"),
                disagreement_row("pexels-photo-1", "植物", "是", "否", "0.1234"),
                disagreement_row("pexels-photo-2", "交通工具", "否", "是", "0.9610"),
            ],
        )
        self.notes_path = self.root / "tag_disagreement_notes.csv"

    def tearDown(self) -> None:
        """Remove the temporary project."""
        self._temporary.cleanup()

    def make_store(self) -> DisagreementStore:
        """Build a store over the temporary project."""
        return DisagreementStore(
            self.root / "tag_disagreements_50.csv",
            self.root / "manual_labels_50.csv",
            self.notes_path,
            self.root,
        )

    def test_starts_with_every_row_unexplained(self) -> None:
        """A fresh run creates the notes file with the expected header."""
        store = self.make_store()

        self.assertEqual(len(store.rows), 3)
        self.assertEqual(store.completed_count(), 0)
        self.assertEqual(store.next_incomplete(), 0)
        self.assertTrue(self.notes_path.is_file())
        with self.notes_path.open(encoding="utf-8-sig", newline="") as csv_file:
            header = tuple(csv.DictReader(csv_file).fieldnames or ())
        self.assertEqual(header, NOTES_COLUMNS)

    def test_same_photo_with_two_tags_is_tracked_separately(self) -> None:
        """Two disagreements on one photo must not overwrite each other."""
        store = self.make_store()

        store.save_note(0, "只有海報上的人臉")
        store.save_note(1, "盆栽在遠處，不構成主體")

        self.assertEqual(store.note_for(0), "只有海報上的人臉")
        self.assertEqual(store.note_for(1), "盆栽在遠處，不構成主體")
        self.assertEqual(store.completed_count(), 2)

    def test_notes_survive_reload(self) -> None:
        """Written reasons are read back from the notes file."""
        self.make_store().save_note(2, "車只是背景一角")

        reloaded = self.make_store()

        self.assertEqual(reloaded.note_for(2), "車只是背景一角")
        self.assertEqual(reloaded.completed_count(), 1)

    def test_reason_survives_row_leaving_the_disagreement_list(self) -> None:
        """A row that stops disagreeing keeps its reason instead of dropping it."""
        store = self.make_store()
        store.save_note(2, "車只是背景一角")

        write_csv(
            self.root / "tag_disagreements_50.csv",
            DISAGREEMENT_COLUMNS,
            [
                disagreement_row("pexels-photo-1", "人物", "否", "是", "0.7842"),
                disagreement_row("pexels-photo-1", "植物", "是", "否", "0.1234"),
            ],
        )
        store.reload()
        store.save_note(0, "只有海報上的人臉")

        with self.notes_path.open(encoding="utf-8-sig", newline="") as csv_file:
            saved = {
                (row["photo_id"], row["tag"]): row
                for row in csv.DictReader(csv_file)
            }
        self.assertEqual(len(saved), 3)
        orphan = saved[("pexels-photo-2", "交通工具")]
        self.assertEqual(orphan["reason"], "車只是背景一角")
        self.assertEqual(orphan["manual"], "")
        self.assertEqual(saved[("pexels-photo-1", "人物")]["manual"], "否")

    def test_blank_reason_is_treated_as_unfinished(self) -> None:
        """Clearing a box makes the row unfinished again and it reappears later."""
        store = self.make_store()
        store.save_note(0, "先寫一點")
        self.assertEqual(store.completed_count(), 1)

        store.save_note(0, "   ")

        self.assertEqual(store.completed_count(), 0)
        self.assertEqual(store.next_incomplete(2), 0)

    def test_next_incomplete_skips_explained_rows_and_wraps(self) -> None:
        """Navigation only lands on rows without a reason."""
        store = self.make_store()
        store.save_note(0, "a")
        store.save_note(1, "b")

        self.assertEqual(store.next_incomplete(0), 2)

        store.save_note(2, "c")

        self.assertIsNone(store.next_incomplete(2))

    def test_describe_includes_manual_model_and_criteria(self) -> None:
        """The panel shows both verdicts, the probability, and the tag criteria."""
        store = self.make_store()

        text = store.describe(0)

        self.assertIn("pexels-photo-1", text)
        self.assertIn("人工標記：**否**", text)
        self.assertIn("模型判定：**是**", text)
        self.assertIn("0.7842", text)
        self.assertIn("算「是」", text)

    def test_save_label_writes_the_manual_csv_and_updates_the_row(self) -> None:
        """Editing a label persists to the 50-image CSV and refreshes the row verdict."""
        store = self.make_store()
        self.assertIn("人工標記：**否**", store.describe(0))

        store.save_label(0, "人物", "y")

        self.assertIn("人工標記：**是**", store.describe(0))
        self.assertEqual(store.label_values_for(0)[self.labels.index("人物")], "y")
        reloaded = self.make_store()
        self.assertIn("人工標記：**是**", reloaded.describe(0))

    def test_agrees_now_tracks_the_current_manual_code(self) -> None:
        """A row stops being a disagreement once the manual code matches the model."""
        store = self.make_store()
        self.assertFalse(store.agrees_now(0))
        self.assertIn("仍不一致", store.label_hint(0))

        store.save_label(0, "人物", "y")

        self.assertTrue(store.agrees_now(0))
        self.assertIn("一致", store.label_hint(0))
        self.assertIn("不再是分歧", store.label_hint(0))

    def test_label_hint_reports_an_unmarked_tag(self) -> None:
        """Clearing the tag of the current row asks for a value instead of guessing."""
        store = self.make_store()

        store.save_label(0, "人物", "")

        self.assertIn("未標記", store.label_hint(0))
        self.assertFalse(store.agrees_now(0))

    def test_uncertain_label_is_reported_as_excluded_from_the_rate(self) -> None:
        """An uncertain manual label is neither agreement nor a row to explain."""
        store = self.make_store()

        store.save_label(0, "人物", "u")

        hint = store.label_hint(0)
        self.assertIn("不確定", hint)
        self.assertIn("不計入一致率分母", hint)
        self.assertFalse(store.agrees_now(0))

    def test_reload_picks_up_a_regenerated_disagreement_list(self) -> None:
        """Reload re-reads the 6.3.4 CSV so resolved rows disappear without a restart."""
        store = self.make_store()
        store.save_note(0, "只有海報上的人臉")
        store.save_note(1, "盆栽在遠處，不構成主體")
        self.assertEqual(store.completed_count(), 2)

        write_csv(
            self.root / "tag_disagreements_50.csv",
            DISAGREEMENT_COLUMNS,
            [
                disagreement_row("pexels-photo-1", "植物", "是", "否", "0.1234"),
                disagreement_row("pexels-photo-2", "交通工具", "否", "是", "0.9610"),
            ],
        )
        store.reload()

        self.assertEqual(len(store.rows), 2)
        self.assertEqual(store.rows[0]["tag"], "植物")
        self.assertEqual(store.note_for(0), "盆栽在遠處，不構成主體")
        self.assertEqual(store.completed_count(), 1)


if __name__ == "__main__":
    unittest.main()