"""Tests for the local manual-label review workflow."""

from __future__ import annotations

import csv
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from gallery.decider import TAG_DEFINITIONS
from gallery.manual_label_review import LABEL_COLUMNS, ManualLabelStore


class ManualLabelStoreTests(unittest.TestCase):
    """Verify incomplete-image navigation and immediate CSV persistence."""

    def setUp(self) -> None:
        """Create a small temporary review dataset."""
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.csv_path = self.root / "artifacts" / "manual_labels_50.csv"
        self.csv_path.parent.mkdir()
        photo_directory = self.root / "data" / "photos"
        photo_directory.mkdir(parents=True)

        self.rows: list[dict[str, str]] = []
        for index in range(3):
            relative_path = Path("data") / "photos" / f"photo-{index}.jpg"
            (self.root / relative_path).write_bytes(b"test image")
            labels = {column: ("y" if index == 0 else "") for column in LABEL_COLUMNS}
            if index == 1:
                labels[LABEL_COLUMNS[0]] = "n"
            self.rows.append(
                {
                    "photo_id": f"photo-{index}",
                    "relative_path": str(relative_path),
                    **labels,
                }
            )

        self.fieldnames = ("photo_id", "relative_path", *LABEL_COLUMNS)
        with self.csv_path.open("w", encoding="utf-8-sig", newline="") as csv_file:
            writer = csv.DictWriter(csv_file, fieldnames=self.fieldnames)
            writer.writeheader()
            writer.writerows(self.rows)

        self.store = ManualLabelStore(self.csv_path, self.root)

    def tearDown(self) -> None:
        """Remove the temporary dataset."""
        self.temporary.cleanup()

    def test_csv_schema_matches_the_decider_tags(self) -> None:
        """The review UI labels stay aligned with the Decider tag definitions."""
        self.assertEqual(LABEL_COLUMNS, tuple(tag.label for tag in TAG_DEFINITIONS))
        self.assertEqual(len(LABEL_COLUMNS), 10)

    def test_next_incomplete_follows_csv_order_and_wraps(self) -> None:
        """Navigation visits pending rows in order and wraps around."""
        self.assertEqual(self.store.next_incomplete(), 1)
        self.assertEqual(self.store.next_incomplete(1), 2)
        self.assertEqual(self.store.next_incomplete(2), 1)

    def test_each_label_selection_is_persisted_immediately(self) -> None:
        """A selected code is written to the source CSV immediately."""
        self.store.save_label(1, LABEL_COLUMNS[1], " U ")

        with self.csv_path.open(encoding="utf-8-sig", newline="") as csv_file:
            saved_rows = list(csv.DictReader(csv_file))
        self.assertEqual(saved_rows[1][LABEL_COLUMNS[1]], "u")
        self.assertEqual(saved_rows[1]["photo_id"], "photo-1")
        self.assertEqual(saved_rows[1]["relative_path"], self.rows[1]["relative_path"])
        self.assertEqual(tuple(saved_rows[0]), self.fieldnames)

    def test_concurrent_label_updates_do_not_overwrite_each_other(self) -> None:
        """Parallel radio changes preserve every selected label value."""
        with ThreadPoolExecutor(max_workers=len(LABEL_COLUMNS)) as executor:
            futures = [
                executor.submit(self.store.save_label, 1, column, "y")
                for column in LABEL_COLUMNS
            ]
            for future in futures:
                future.result()

        self.assertEqual(self.store.values_for(1), ("y",) * len(LABEL_COLUMNS))

    def test_completing_a_row_removes_it_from_pending_navigation(self) -> None:
        """A fully labeled row is skipped on the next search."""
        self.store.save_row(1, ("y",) * len(LABEL_COLUMNS))

        self.assertEqual(self.store.next_incomplete(1), 2)
        self.assertEqual(self.store.completed_count(), 2)

    def test_invalid_manual_code_is_rejected_without_saving(self) -> None:
        """Invalid values leave both the file and in-memory row untouched."""
        original = self.csv_path.read_bytes()

        with self.assertRaises(ValueError):
            self.store.save_label(1, LABEL_COLUMNS[0], "yes")

        self.assertEqual(self.csv_path.read_bytes(), original)


if __name__ == "__main__":
    unittest.main()
