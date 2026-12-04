"""Local Gradio interface for reviewing the 50-image manual-label CSV."""

from __future__ import annotations

import csv
import os
import tempfile
from pathlib import Path
from threading import RLock
from typing import Sequence

import gradio as gr

from .decider import MANUAL_LABEL_VALUES, TAG_DEFINITIONS, normalize_manual_label

METADATA_COLUMNS = ("photo_id", "relative_path")
LABEL_COLUMNS = tuple(tag.label for tag in TAG_DEFINITIONS)
LABEL_CHOICES = [("未標記", "")] + [
    (f"{label}（{code}）", code) for code, label in MANUAL_LABEL_VALUES.items()
]


class ManualLabelStore:
    """Load, validate, and atomically save manual labels without changing the CSV schema."""

    def __init__(self, csv_path: Path, image_root: Path) -> None:
        """Validate the CSV, its labels, and each referenced image."""
        self.csv_path = Path(csv_path).resolve()
        self.image_root = Path(image_root).resolve()
        self._lock = RLock()

        with self.csv_path.open(encoding="utf-8-sig", newline="") as csv_file:
            reader = csv.DictReader(csv_file)
            self.fieldnames = tuple(reader.fieldnames or ())
            if self.fieldnames != (*METADATA_COLUMNS, *LABEL_COLUMNS):
                raise ValueError(
                    "人工標記 CSV 欄位不符合預期；請勿更改 photo_id、relative_path "
                    "或 10 個標籤欄位。"
                )
            self.rows = list(reader)

        if not self.rows:
            raise ValueError(f"人工標記 CSV 沒有資料列：{self.csv_path}")

        seen_ids: set[str] = set()
        for line_number, row in enumerate(self.rows, start=2):
            if None in row or any(row.get(name) is None for name in self.fieldnames):
                raise ValueError(f"CSV 第 {line_number} 列欄位數不正確。")

            photo_id = row["photo_id"].strip()
            if not photo_id or photo_id in seen_ids:
                raise ValueError(f"CSV 第 {line_number} 列的 Photo ID 空白或重複。")
            seen_ids.add(photo_id)

            image_path = (self.image_root / row["relative_path"]).resolve()
            try:
                image_path.relative_to(self.image_root)
            except ValueError as exc:
                raise ValueError(f"{photo_id} 的圖片路徑超出專案資料夾。") from exc
            if not image_path.is_file():
                raise FileNotFoundError(f"{photo_id} 找不到圖片：{image_path}")

            for column in LABEL_COLUMNS:
                value = row[column].strip()
                if value:
                    normalize_manual_label(value)
                    row[column] = value.casefold()

    def is_complete(self, index: int) -> bool:
        """Return whether all ten labels in a row contain valid codes."""
        with self._lock:
            return all(
                self.rows[index][column] in MANUAL_LABEL_VALUES for column in LABEL_COLUMNS
            )

    def completed_count(self) -> int:
        """Count rows with all ten labels completed."""
        with self._lock:
            return sum(self.is_complete(index) for index in range(len(self.rows)))

    def next_incomplete(self, current_index: int | None = None) -> int | None:
        """Find the next incomplete row after the current row, wrapping at the end."""
        with self._lock:
            start = -1 if current_index is None else current_index
            for offset in range(1, len(self.rows) + 1):
                index = (start + offset) % len(self.rows)
                if not self.is_complete(index):
                    return index
            return None

    def image_for(self, index: int) -> str:
        """Return the validated absolute image path for a row."""
        return str((self.image_root / self.rows[index]["relative_path"]).resolve())

    def values_for(self, index: int) -> tuple[str, ...]:
        """Return the row's label codes in CSV column order."""
        with self._lock:
            return tuple(self.rows[index][column] for column in LABEL_COLUMNS)

    def save_label(self, index: int, column: str, value: str | None) -> None:
        """Persist one label immediately, preserving all other CSV values."""
        if column not in LABEL_COLUMNS:
            raise ValueError(f"未知的標籤欄位：{column}")
        if not 0 <= index < len(self.rows):
            raise IndexError(f"無效的 CSV 資料列索引：{index}")
        normalized = self._normalize_value(value)
        with self._lock:
            updated_rows = [row.copy() for row in self.rows]
            updated_rows[index][column] = normalized
            self._write_rows(updated_rows)
            self.rows = updated_rows

    def save_row(self, index: int, values: Sequence[str | None]) -> None:
        """Persist all ten current selections as one atomic CSV replacement."""
        if not 0 <= index < len(self.rows):
            raise IndexError(f"無效的 CSV 資料列索引：{index}")
        if len(values) != len(LABEL_COLUMNS):
            raise ValueError(f"每張圖片必須有 {len(LABEL_COLUMNS)} 個標籤值。")

        normalized: list[str] = []
        for value in values:
            normalized.append(self._normalize_value(value))

        with self._lock:
            updated_rows = [row.copy() for row in self.rows]
            updated_rows[index].update(zip(LABEL_COLUMNS, normalized, strict=True))
            self._write_rows(updated_rows)
            self.rows = updated_rows

    @staticmethod
    def _normalize_value(value: str | None) -> str:
        """Return a canonical label code or the empty value for an unmarked choice."""
        if value is None or not value.strip():
            return ""
        normalized = value.strip().casefold()
        normalize_manual_label(normalized)
        return normalized

    def _write_rows(self, rows: list[dict[str, str]]) -> None:
        """Write a complete CSV beside the original, then atomically replace it."""
        temporary_path: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8-sig",
                newline="",
                dir=self.csv_path.parent,
                prefix=f".{self.csv_path.name}.",
                suffix=".tmp",
                delete=False,
            ) as temporary_file:
                temporary_path = Path(temporary_file.name)
                writer = csv.DictWriter(temporary_file, fieldnames=self.fieldnames)
                writer.writeheader()
                writer.writerows(rows)
            os.replace(temporary_path, self.csv_path)
        finally:
            if temporary_path is not None:
                temporary_path.unlink(missing_ok=True)


def build_interface(csv_path: Path, image_root: Path) -> gr.Blocks:
    """Build the local one-photo-at-a-time review interface."""
    store = ManualLabelStore(csv_path, image_root)
    initial_index = store.next_incomplete()
    initial_image = store.image_for(initial_index) if initial_index is not None else None
    initial_values = store.values_for(initial_index) if initial_index is not None else ("",) * 10

    def status_for(index: int | None, message: str | None = None) -> str:
        completed = store.completed_count()
        total = len(store.rows)
        if index is None:
            return message or f"全部完成！已標記 {completed}/{total} 張。"
        photo_id = store.rows[index]["photo_id"]
        details = (
            f"目前：`{photo_id}`　·　已完成 {completed}/{total} 張　"
            f"·　待完成 {total - completed} 張"
        )
        return f"{details}\n\n{message}" if message else details

    initial_status = status_for(initial_index)

    with gr.Blocks(title="CIS341 手動標記審核") as demo:
        gr.Markdown("# 手動標記審核")
        status = gr.Markdown(initial_status)
        current_index = gr.State(initial_index)

        with gr.Row():
            with gr.Column(scale=1):
                gr.Markdown("")
            with gr.Column(scale=4):
                image = gr.Image(
                    value=initial_image,
                    label="目前圖片",
                    type="filepath",
                    interactive=False,
                    height=360,
                )
            with gr.Column(scale=1):
                gr.Markdown("")

        radio_components: list[gr.Radio] = []
        with gr.Row():
            for start in (0, 5):
                with gr.Column():
                    for label_index in range(start, start + 5):
                        column = LABEL_COLUMNS[label_index]
                        radio = gr.Radio(
                            choices=LABEL_CHOICES,
                            value=initial_values[label_index],
                            label=column,
                            interactive=True,
                        )
                        radio_components.append(radio)

        next_button = gr.Button("下一張未完成 →", variant="primary")

        def make_save_choice(label_column: str):
            def save_choice(index: int | None, value: str | None) -> str:
                if index is None:
                    return status_for(None)
                store.save_label(index, label_column, value)
                return status_for(index, "已即時儲存。")

            return save_choice

        for column, radio in zip(LABEL_COLUMNS, radio_components, strict=True):
            radio.change(
                fn=make_save_choice(column),
                inputs=[current_index, radio],
                outputs=status,
            )

        def advance(index: int | None, *values: str | None) -> tuple[object, ...]:
            if index is None:
                return (None, None, *("",) * len(LABEL_COLUMNS), status_for(None))

            store.save_row(index, values)
            next_index = store.next_incomplete(index)
            if next_index is None:
                return (None, None, *("",) * len(LABEL_COLUMNS), status_for(None))

            message = None
            if next_index == index:
                message = "目前只剩這張未完成；請補齊所有標籤。"
            return (
                next_index,
                store.image_for(next_index),
                *store.values_for(next_index),
                status_for(next_index, message),
            )

        next_button.click(
            fn=advance,
            inputs=[current_index, *radio_components],
            outputs=[current_index, image, *radio_components, status],
        )

    return demo


def main() -> None:
    """Launch the reviewer on localhost using the project CSV and photo folder."""
    project_root = Path(__file__).resolve().parents[2]
    demo = build_interface(
        project_root / "artifacts" / "manual_labels_50.csv",
        project_root,
    )
    demo.launch(
        server_name="127.0.0.1",
        inbrowser=True,
        share=False,
        show_api=False,
    )


if __name__ == "__main__":
    main()
