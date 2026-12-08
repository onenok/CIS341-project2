"""Local Gradio interface for explaining the 6.3.4 manual/model disagreements."""

from __future__ import annotations

import csv
import os
import tempfile
import time
from pathlib import Path
from threading import RLock

import gradio as gr

from .config import MANUAL_LABELS
from .decider import MANUAL_LABEL_VALUES, TAG_DEFINITIONS
from .manual_label_review import LABEL_CHOICES, LABEL_COLUMNS, ManualLabelStore

DISAGREEMENT_COLUMNS = (
    "photo_id",
    "tag",
    "manual",
    "decider",
    "probability",
    "comparable",
    "agree",
)
NOTES_COLUMNS = ("photo_id", "tag", "manual", "decider", "probability", "reason")
REPLACE_ATTEMPTS = 5
REPLACE_BACKOFF_SECONDS = 0.05


class DisagreementStore:
    """Load the 6.3.4 disagreement list and persist one explanation per row."""

    def __init__(
        self,
        disagreements_path: Path,
        manual_labels_path: Path,
        notes_path: Path,
        image_root: Path,
    ) -> None:
        """Validate inputs and load any explanations written earlier."""
        self.disagreements_path = Path(disagreements_path).resolve()
        self.manual_labels_path = Path(manual_labels_path).resolve()
        self.notes_path = Path(notes_path).resolve()
        self.image_root = Path(image_root).resolve()
        self._lock = RLock()

        self.rows = self._read_disagreements()
        self.image_paths = self._read_image_paths()
        self.notes = self._read_notes()
        self.manual_store = ManualLabelStore(self.manual_labels_path, self.image_root)
        self._photo_rows = {
            row["photo_id"]: index for index, row in enumerate(self.manual_store.rows)
        }

        if not self.notes_path.exists():
            self._write_notes({})

    def reload(self) -> None:
        """Re-read every input file so edits made outside this tool become visible."""
        with self._lock:
            self.rows = self._read_disagreements()
            self.image_paths = self._read_image_paths()
            self.notes = self._read_notes()
            self.manual_store = ManualLabelStore(self.manual_labels_path, self.image_root)
            self._photo_rows = {
                row["photo_id"]: index for index, row in enumerate(self.manual_store.rows)
            }

    def _read_disagreements(self) -> list[dict[str, str]]:
        """Read the disagreement CSV produced by 6.3.4."""
        with self.disagreements_path.open(encoding="utf-8-sig", newline="") as csv_file:
            reader = csv.DictReader(csv_file)
            if tuple(reader.fieldnames or ()) != DISAGREEMENT_COLUMNS:
                raise ValueError(
                    "分歧 CSV 欄位不符合預期；請先執行 6.3.4 產生 "
                    f"{self.disagreements_path.name}。"
                )
            rows = list(reader)

        if not rows:
            raise ValueError(f"分歧 CSV 沒有資料列：{self.disagreements_path}")

        seen: set[tuple[str, str]] = set()
        for line_number, row in enumerate(rows, start=2):
            key = (row["photo_id"].strip(), row["tag"].strip())
            if not all(key) or key in seen:
                raise ValueError(f"分歧 CSV 第 {line_number} 列的 Photo ID／標籤空白或重複。")
            seen.add(key)
            row["photo_id"] = key[0]
            row["tag"] = key[1]
        return rows

    def _read_image_paths(self) -> dict[str, Path]:
        """Map each Photo ID to its validated absolute image path."""
        with self.manual_labels_path.open(encoding="utf-8-sig", newline="") as csv_file:
            reader = csv.DictReader(csv_file)
            if not {"photo_id", "relative_path"} <= set(reader.fieldnames or ()):
                raise ValueError("人工標記 CSV 缺少 photo_id 或 relative_path 欄位。")
            relative_paths = {row["photo_id"].strip(): row["relative_path"] for row in reader}

        resolved: dict[str, Path] = {}
        for row in self.rows:
            photo_id = row["photo_id"]
            if photo_id in resolved:
                continue
            if photo_id not in relative_paths:
                raise ValueError(f"{photo_id} 不在人工標記 CSV 中，無法定位圖片。")
            image_path = (self.image_root / relative_paths[photo_id]).resolve()
            try:
                image_path.relative_to(self.image_root)
            except ValueError as exc:
                raise ValueError(f"{photo_id} 的圖片路徑超出專案資料夾。") from exc
            if not image_path.is_file():
                raise FileNotFoundError(f"{photo_id} 找不到圖片：{image_path}")
            resolved[photo_id] = image_path
        return resolved

    def _read_notes(self) -> dict[tuple[str, str], str]:
        """Read previously written explanations, ignoring blank rows."""
        if not self.notes_path.exists():
            return {}
        with self.notes_path.open(encoding="utf-8-sig", newline="") as csv_file:
            reader = csv.DictReader(csv_file)
            if tuple(reader.fieldnames or ()) != NOTES_COLUMNS:
                raise ValueError(f"說明檔欄位不符合預期：{self.notes_path}")
            notes = {}
            for row in reader:
                reason = (row["reason"] or "").strip()
                if reason:
                    notes[(row["photo_id"], row["tag"])] = reason
            return notes

    @staticmethod
    def _key(index: int, rows: list[dict[str, str]]) -> tuple[str, str]:
        row = rows[index]
        return row["photo_id"], row["tag"]

    def is_complete(self, index: int) -> bool:
        """Return whether this row already has a non-blank explanation."""
        with self._lock:
            return bool(self.notes.get(self._key(index, self.rows)))

    def completed_count(self) -> int:
        """Count explained rows."""
        with self._lock:
            return sum(self.is_complete(index) for index in range(len(self.rows)))

    def next_incomplete(self, current_index: int | None = None) -> int | None:
        """Find the next unexplained row after the current row, wrapping at the end."""
        with self._lock:
            start = -1 if current_index is None else current_index
            for offset in range(1, len(self.rows) + 1):
                index = (start + offset) % len(self.rows)
                if not self.is_complete(index):
                    return index
            return None

    def previous_index(self, current_index: int) -> int:
        """Return the previous row, wrapping at the start."""
        return (current_index - 1) % len(self.rows)

    def image_for(self, index: int) -> str:
        """Return the absolute image path for a row."""
        return str(self.image_paths[self.rows[index]["photo_id"]])

    def note_for(self, index: int) -> str:
        """Return the saved explanation for a row, or an empty string."""
        with self._lock:
            return self.notes.get(self._key(index, self.rows), "")

    def describe(self, index: int) -> str:
        """Return a Markdown summary of the row plus the tag's grading criteria."""
        row = self.rows[index]
        definition = next(
            (item for item in TAG_DEFINITIONS if item.label == row["tag"]),
            None,
        )
        probability = float(row["probability"])
        lines = [
            f"### `{row['photo_id']}` · 標籤：**{row['tag']}**",
            "",
            f"- 人工標記：**{self.current_manual(index)}**"
            + (
                f"（6.3.4 執行當下為 {row['manual']}，已修改）"
                if self.current_manual(index) != row["manual"]
                else ""
            ),
            f"- 模型判定：**{row['decider']}**（機率 {probability:.4f}）",
        ]
        if definition is not None:
            lines += [
                "",
                f"**題目**：{definition.question}",
                f"- 算「是」：{definition.yes_criteria}",
                f"- 算「否」：{definition.no_criteria}",
                f"- 界線例子：{definition.boundary_example}",
            ]
        return "\n".join(lines)

    def save_note(self, index: int, reason: str | None) -> None:
        """Persist one explanation, preserving every other row."""
        if not 0 <= index < len(self.rows):
            raise IndexError(f"無效的分歧列索引：{index}")
        text = (reason or "").strip()
        with self._lock:
            updated = dict(self.notes)
            key = self._key(index, self.rows)
            if text:
                updated[key] = text
            else:
                updated.pop(key, None)
            self._write_notes(updated)
            self.notes = updated

    def label_values_for(self, index: int) -> tuple[str, ...]:
        """Return the ten manual label codes of the row's photo."""
        return self.manual_store.values_for(self._photo_rows[self.rows[index]["photo_id"]])

    def save_label(self, index: int, column: str, value: str | None) -> None:
        """Write one manual label to the 50-image CSV."""
        with self._lock:
            photo_id = self.rows[index]["photo_id"]
            self.manual_store.save_label(self._photo_rows[photo_id], column, value)

    def current_manual(self, index: int) -> str:
        """Return the live manual verdict for the row's tag from the labels CSV."""
        row = self.rows[index]
        code = self.label_values_for(index)[LABEL_COLUMNS.index(row["tag"])]
        if not code:
            return "未標記"
        return MANUAL_LABEL_VALUES[code]

    def agrees_now(self, index: int) -> bool:
        """Return whether the current manual code for the row's tag matches the model."""
        row = self.rows[index]
        code = self.label_values_for(index)[LABEL_COLUMNS.index(row["tag"])]
        return MANUAL_LABEL_VALUES.get(code) == row["decider"]

    def label_hint(self, index: int) -> str:
        """Return a short note on whether this row still counts as a disagreement."""
        row = self.rows[index]
        code = self.label_values_for(index)[LABEL_COLUMNS.index(row["tag"])]
        if not code:
            return f"這張的「{row['tag']}」目前是**未標記**，請選一個值。"
        if code == "u":
            return (
                "人工標記為**不確定**：不計入一致率分母，重跑 6.3.4 後這一列"
                "會從分歧清單消失（既不算認同模型，也不算分歧）。"
            )
        if self.agrees_now(index):
            return (
                f"目前人工（{MANUAL_LABEL_VALUES[code]}）與模型（{row['decider']}）"
                "**一致**；重跑 6.3.4 後這一列就不再是分歧。"
            )
        return (
            f"目前人工（{MANUAL_LABEL_VALUES[code]}）與模型（{row['decider']}）"
            "**仍不一致**；請保留並說明原因。"
        )

    def _write_notes(self, notes: dict[tuple[str, str], str]) -> None:
        """Write every row in disagreement order, then atomically replace the file."""
        rows = []
        listed: set[tuple[str, str]] = set()
        for row in self.rows:
            key = (row["photo_id"], row["tag"])
            listed.add(key)
            rows.append(
                {
                    "photo_id": row["photo_id"],
                    "tag": row["tag"],
                    "manual": row["manual"],
                    "decider": row["decider"],
                    "probability": row["probability"],
                    "reason": notes.get(key, ""),
                }
            )
        # Re-running 6.3.4 drops rows that stopped disagreeing (for example after a
        # manual label was corrected). Keep their reasons so text already typed is never
        # lost; the blank verdict columns mark them as no longer listed.
        for key, reason in sorted(notes.items()):
            if key in listed or not reason.strip():
                continue
            rows.append(
                {
                    "photo_id": key[0],
                    "tag": key[1],
                    "manual": "",
                    "decider": "",
                    "probability": "",
                    "reason": reason,
                }
            )

        temporary_path: Path | None = None
        try:
            self.notes_path.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8-sig",
                newline="",
                dir=self.notes_path.parent,
                prefix=f".{self.notes_path.name}.",
                suffix=".tmp",
                delete=False,
            ) as temporary_file:
                temporary_path = Path(temporary_file.name)
                writer = csv.DictWriter(temporary_file, fieldnames=NOTES_COLUMNS)
                writer.writeheader()
                writer.writerows(rows)
            self._replace_with_retries(temporary_path)
        finally:
            if temporary_path is not None:
                temporary_path.unlink(missing_ok=True)

    def _replace_with_retries(self, source: Path) -> None:
        """Retry the atomic replace; Windows may briefly lock the target file."""
        delay = REPLACE_BACKOFF_SECONDS
        for attempt in range(1, REPLACE_ATTEMPTS + 1):
            try:
                os.replace(source, self.notes_path)
                return
            except PermissionError:
                if attempt == REPLACE_ATTEMPTS:
                    raise
                time.sleep(delay)
                delay *= 2


def build_interface(
    disagreements_path: Path,
    manual_labels_path: Path,
    notes_path: Path,
    image_root: Path,
) -> gr.Blocks:
    """Build the one-row-at-a-time explanation interface."""
    store = DisagreementStore(
        disagreements_path, manual_labels_path, notes_path, image_root
    )
    initial_index = store.next_incomplete()

    def status_for(index: int | None, message: str | None = None) -> str:
        total = len(store.rows)
        done = store.completed_count()
        if index is None:
            return message or f"全部完成！已填寫 {done}/{total} 列說明。"
        row = store.rows[index]
        details = (
            f"第 {index + 1}/{total} 列　·　`{row['photo_id']}`／{row['tag']}　"
            f"·　已填 {done}/{total}　·　待填 {total - done}"
        )
        return f"{details}\n\n{message}" if message else details

    with gr.Blocks(title="CIS341 6.3.4 分歧說明") as demo:
        gr.Markdown("# 6.3.4 明確分歧說明")
        gr.Markdown(
            "一次一列。說明寫完按「儲存並下一張」；空白的列會被視為未完成，下次會再輪到。"
            f"存檔位置：`{store.notes_path.name}`。\n\n"
            "若重新看圖後發現自己原本標錯，按「✏️ 修正這張的人工標籤」即可當場改 "
            f"`{store.manual_labels_path.name}`；改完重跑 6.3.4，這一列若變成一致就會自動消失。"
        )
        status = gr.Markdown(
            status_for(initial_index)
            if initial_index is not None
            else status_for(None)
        )
        current_index = gr.State(initial_index)

        reload_button = gr.Button("🔄 重新載入 CSV（重跑 6.3.4 後按）", size="sm")

        with gr.Row():
            with gr.Column(scale=1):
                gr.Markdown("")
            with gr.Column(scale=4):
                image = gr.Image(
                    value=store.image_for(initial_index)
                    if initial_index is not None
                    else None,
                    show_label=False,
                    type="filepath",
                    interactive=False,
                    height=380,
                )
            with gr.Column(scale=1):
                gr.Markdown("")

        detail = gr.Markdown(
            store.describe(initial_index) if initial_index is not None else "全部分歧已填完。"
        )
        reason = gr.Textbox(
            value=store.note_for(initial_index) if initial_index is not None else "",
            label="為什麼人工與模型不同？（寫你自己的判斷，例如：相片中只有海報上的人臉，因此判否）",
            lines=3,
            placeholder="例：畫面主體是食物，手只是夾取動作的一部分，不構成可辨認的人物主體。",
        )

        with gr.Row():
            save_next = gr.Button("儲存並下一張 →", variant="primary")
            save_only = gr.Button("只儲存")
            previous_button = gr.Button("← 上一張")
            next_button = gr.Button("下一張（不儲存）")

        with gr.Accordion("✏️ 修正這張的人工標籤（點開即可改）", open=False):
            gr.Markdown(
                "#### 這張相片的 10 個人工標籤\n"
                                f"選取後立即寫回 `{store.manual_labels_path.name}`；"
                                "這張相片的所有分歧列共用同一組標籤。"
            )
            label_hint = gr.Markdown(
                store.label_hint(initial_index) if initial_index is not None else ""
            )
            radio_components: list[gr.Radio] = []
            with gr.Row():
                for start in (0, 5):
                    with gr.Column():
                        for column in LABEL_COLUMNS[start : start + 5]:
                            radio = gr.Radio(
                                choices=LABEL_CHOICES,
                                value=(
                                    store.label_values_for(initial_index)[
                                        LABEL_COLUMNS.index(column)
                                    ]
                                    if initial_index is not None
                                    else ""
                                ),
                                label=column,
                                interactive=True,
                            )
                            radio_components.append(radio)

        def render(
            index: int | None, message: str | None = None
        ) -> tuple[object, ...]:
            if index is None:
                return (
                    None,
                    None,
                    "全部分歧已填完。",
                    "",
                    status_for(None, message),
                    *("",) * len(LABEL_COLUMNS),
                    "",
                )
            return (
                index,
                store.image_for(index),
                store.describe(index),
                store.note_for(index),
                status_for(index, message),
                *store.label_values_for(index),
                store.label_hint(index),
            )

        def move(
            index: int | None, text: str, step: str, *, persist: bool
        ) -> tuple[object, ...]:
            if index is None:
                return render(None)

            if persist:
                store.save_note(index, text)

            message = None
            if step == "next":
                target = store.next_incomplete(index)
                if target is None:
                    if persist:
                        return render(None)
                    target = index
                    message = "這是唯一還沒填的列；寫完說明後按「儲存並下一張」。"
            elif step == "previous":
                target = store.previous_index(index)
            else:
                target = index
                message = "已儲存。" if persist else None

            return render(target, message)

        outputs = [
            current_index,
            image,
            detail,
            reason,
            status,
            *radio_components,
            label_hint,
        ]

        save_next.click(
            fn=lambda index, text: move(index, text, "next", persist=True),
            inputs=[current_index, reason],
            outputs=outputs,
        )
        save_only.click(
            fn=lambda index, text: move(index, text, "stay", persist=True),
            inputs=[current_index, reason],
            outputs=outputs,
        )
        previous_button.click(
            fn=lambda index, text: move(index, text, "previous", persist=True),
            inputs=[current_index, reason],
            outputs=outputs,
        )
        next_button.click(
            fn=lambda index, text: move(index, text, "next", persist=False),
            inputs=[current_index, reason],
            outputs=outputs,
        )

        def make_save_label(column: str):
            def save_label(
                index: int | None, value: str | None
            ) -> tuple[str, str, str]:
                if index is None:
                    return ("全部分歧已填完。", status_for(None), "")
                store.save_label(index, column, value)
                shown = value or "未標記"
                return (
                    store.describe(index),
                    status_for(index, f"已寫回 `{column}` = {shown}。"),
                    store.label_hint(index),
                )

            return save_label

        for column, radio in zip(LABEL_COLUMNS, radio_components, strict=True):
            radio.change(
                fn=make_save_label(column),
                inputs=[current_index, radio],
                outputs=[detail, status, label_hint],
            )

        def reload_all() -> tuple[object, ...]:
            store.reload()
            return render(store.next_incomplete(), "已重新載入所有 CSV。")

        reload_button.click(fn=reload_all, inputs=[], outputs=outputs)

    return demo


def main() -> None:
    """Launch the explanation reviewer on localhost."""
    project_root = Path(__file__).resolve().parents[2]
    artifacts = project_root / "artifacts"
    demo = build_interface(
        artifacts / "tag_disagreements_50.csv",
        MANUAL_LABELS,
        # Notes live under data/ so the hand-written explanations are versioned: the
        # artefacts folder is git-ignored and a fresh clone would lose them.
        project_root / "data" / "annotations" / "tag_disagreement_notes.csv",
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
