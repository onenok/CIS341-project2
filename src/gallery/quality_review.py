"""Local Gradio interface for checking the stored quality ratings one photo at a time."""

from __future__ import annotations

import csv
import os
import tempfile
import time
from pathlib import Path
from threading import RLock

import gradio as gr

from . import labels
from .config import EXTRA_DIR, PHOTO_DIR
from .index import scan_gallery

MARK_COLUMNS = ("photo_id", "model_score", "verdict", "marked_at")
#: Verdicts that mean "my judgement differs from the stored rating".
DISAGREE = ("應更好", "應更差")
VERDICTS = ("同意", "應更好", "應更差")
UNREVIEWED = "未審核"
REPLACE_ATTEMPTS = 5
REPLACE_BACKOFF_SECONDS = 0.05


class QualityStore:
    """Read the stored ratings and persist one verdict per photo."""

    def __init__(self, marks_path: Path, photos: list | None = None) -> None:
        """Load the photo list, the model ratings and any verdicts written earlier."""
        self.marks_path = Path(marks_path).resolve()
        self._lock = RLock()
        self.photos = list(photos) if photos is not None else scan_gallery(PHOTO_DIR, EXTRA_DIR)
        if not self.photos:
            raise ValueError("找不到任何相片；請先執行 tools/unpack_sample.py。")
        self._by_id = {photo.photo_id: photo for photo in self.photos}
        self.verdicts = self._read_marks()
        if not self.marks_path.exists():
            self._write_marks({})

    def reload(self) -> None:
        """Re-read the verdict file so edits made outside this tool become visible."""
        with self._lock:
            self.verdicts = self._read_marks()

    def _read_marks(self) -> dict[str, str]:
        """Read the verdict file, ignoring rows without a known verdict."""
        if not self.marks_path.exists():
            return {}
        with self.marks_path.open(encoding="utf-8-sig", newline="") as csv_file:
            reader = csv.DictReader(csv_file)
            if tuple(reader.fieldnames or ()) != MARK_COLUMNS:
                raise ValueError(f"審核檔欄位不符合預期：{self.marks_path}")
            return {
                row["photo_id"].strip(): row["verdict"].strip()
                for row in reader
                if row.get("photo_id") and row.get("verdict") in VERDICTS
            }

    def verdict_for(self, index: int) -> str:
        """Return the saved verdict for a photo, or ``未審核``."""
        with self._lock:
            return self.verdicts.get(self.photos[index].photo_id, UNREVIEWED)

    def is_complete(self, index: int) -> bool:
        """Return whether this photo already has a verdict."""
        return self.verdict_for(index) != UNREVIEWED

    def completed_count(self) -> int:
        """Count the photos that already have a verdict."""
        with self._lock:
            return sum(1 for photo in self.photos if photo.photo_id in self.verdicts)

    def next_incomplete(self, current_index: int | None = None) -> int | None:
        """Find the next photo without a verdict, wrapping at the end."""
        with self._lock:
            start = -1 if current_index is None else current_index
            for offset in range(1, len(self.photos) + 1):
                index = (start + offset) % len(self.photos)
                if self.photos[index].photo_id not in self.verdicts:
                    return index
            return None

    def next_index(self, current_index: int) -> int:
        """Return the next photo, wrapping at the end."""
        return (current_index + 1) % len(self.photos)

    def previous_index(self, current_index: int) -> int:
        """Return the previous photo, wrapping at the start."""
        return (current_index - 1) % len(self.photos)

    def image_for(self, index: int) -> str:
        """Return the absolute image path for a photo."""
        return str(self._by_id[self.photos[index].photo_id].path)

    def rating_for(self, index: int) -> str:
        """Return the stored rating, for example ``2：部分細節流失``."""
        photo_id = self.photos[index].photo_id
        score = labels.quality(photo_id)
        if score is None:
            return "未評級"
        found = labels.quality_label(photo_id)
        if not found:
            return str(score)
        # The stored label already starts with the score for rated photos.
        return found if found.startswith(str(score)) else f"{score}：{found}"

    def tags_for(self, index: int) -> str:
        """Return the stored tags of a photo as one comma-separated line."""
        found = sorted(labels.tags(self.photos[index].photo_id))
        return "、".join(found) if found else "無標籤"

    def describe(self, index: int) -> str:
        """Return a Markdown summary of the photo and its stored answers."""
        photo = self.photos[index]
        score = labels.quality(photo.photo_id)
        lines = [
            f"### `{photo.photo_id}`",
            "",
            f"- 模型評級：**{self.rating_for(index)}**",
            f"- 標籤：{self.tags_for(index)}",
            f"- 我的判斷：**{self.verdict_for(index)}**",
        ]
        if score is None:
            lines.append("- 這張沒有評級，只會出現在「未評級」的情況。")
        return "\n".join(lines)

    def save_verdict(self, index: int, verdict: str | None) -> None:
        """Persist one verdict, or clear it when the value is ``未審核``."""
        if not 0 <= index < len(self.photos):
            raise IndexError(f"無效的相片索引：{index}")
        photo_id = self.photos[index].photo_id
        with self._lock:
            updated = dict(self.verdicts)
            stamps = self._read_stamps()
            if verdict in VERDICTS:
                updated[photo_id] = verdict
                stamps[photo_id] = time.strftime("%Y-%m-%dT%H:%M:%S")
            else:
                updated.pop(photo_id, None)
                stamps.pop(photo_id, None)
            self._write_marks(updated, stamps)
            self.verdicts = updated

    def _write_marks(self, verdicts: dict[str, str], stamps: dict[str, str] | None = None) -> None:
        """Write every photo in gallery order, then atomically replace the file."""
        stamps = self._read_stamps() if stamps is None else stamps
        rows = []
        for photo in self.photos:
            verdict = verdicts.get(photo.photo_id)
            if not verdict:
                continue
            score = labels.quality(photo.photo_id)
            rows.append(
                {
                    "photo_id": photo.photo_id,
                    "model_score": "" if score is None else score,
                    "verdict": verdict,
                    "marked_at": stamps.get(photo.photo_id, ""),
                }
            )

        temporary_path: Path | None = None
        try:
            self.marks_path.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                newline="",
                dir=self.marks_path.parent,
                prefix=f".{self.marks_path.name}.",
                suffix=".tmp",
                delete=False,
            ) as temporary_file:
                temporary_path = Path(temporary_file.name)
                writer = csv.DictWriter(temporary_file, fieldnames=MARK_COLUMNS)
                writer.writeheader()
                writer.writerows(rows)
            self._replace_with_retries(temporary_path)
        finally:
            if temporary_path is not None:
                temporary_path.unlink(missing_ok=True)

    def _read_stamps(self) -> dict[str, str]:
        """Return the timestamp already recorded for each verdict."""
        if not self.marks_path.exists():
            return {}
        with self.marks_path.open(encoding="utf-8-sig", newline="") as csv_file:
            return {
                row["photo_id"].strip(): row.get("marked_at", "")
                for row in csv.DictReader(csv_file)
                if row.get("photo_id")
            }

    def _replace_with_retries(self, source: Path) -> None:
        """Retry the atomic replace; Windows may briefly lock the target file."""
        delay = REPLACE_BACKOFF_SECONDS
        for attempt in range(1, REPLACE_ATTEMPTS + 1):
            try:
                os.replace(source, self.marks_path)
                return
            except PermissionError:
                if attempt == REPLACE_ATTEMPTS:
                    raise
                time.sleep(delay)
                delay *= 2


def build_interface(marks_path: Path, photos: list | None = None) -> gr.Blocks:
    """Build the one-photo-at-a-time review interface."""
    store = QualityStore(marks_path, photos)
    initial_index = store.next_incomplete()
    if initial_index is None:
        initial_index = 0

    def status_for(index: int | None, message: str | None = None) -> str:
        total = len(store.photos)
        done = store.completed_count()
        if index is None:
            return message or f"全部完成！已審核 {done}/{total} 張。"
        photo_id = store.photos[index].photo_id
        details = (
            f"第 {index + 1}/{total} 張　·　`{photo_id}`　"
            f"·　已審核 {done}/{total}　·　未審核 {total - done}"
        )
        return f"{details}\n\n{message}" if message else details

    with gr.Blocks(title="CIS341 品質評級審核") as demo:
        gr.Markdown("# 品質評級審核")
        gr.Markdown(
            "一次一張。選一個判斷就會立即寫入檔案，換頁再回來仍會顯示上次的判斷。"
            f"存檔位置：`{store.marks_path.name}`（與模型答案分開保存）。\n\n"
            "**同意**＝與模型相同；**應更好／應更差**＝你會給更高或更低的分數。"
        )
        status = gr.Markdown(status_for(initial_index))
        current_index = gr.State(initial_index)

        with gr.Row():
            with gr.Column(scale=1):
                gr.Markdown("")
            with gr.Column(scale=4):
                image = gr.Image(
                    value=store.image_for(initial_index),
                    show_label=False,
                    type="filepath",
                    interactive=False,
                    height=460,
                )
            with gr.Column(scale=1):
                gr.Markdown("")

        detail = gr.Markdown(store.describe(initial_index))
        verdict = gr.Radio(
            list(VERDICTS) + [UNREVIEWED],
            value=store.verdict_for(initial_index),
            label="我的判斷",
            info="選了就立即儲存；選「未審核」會把這一張的判斷清除。",
        )

        with gr.Row():
            previous_button = gr.Button("← 上一張")
            next_button = gr.Button("下一張（不儲存）")
            next_unreviewed = gr.Button("下一張未審核 →", variant="primary")
            reload_button = gr.Button("🔄 重新載入審核檔", size="sm")

        def render(index: int, message: str | None = None) -> tuple[object, ...]:
            return (
                index,
                store.image_for(index),
                store.describe(index),
                store.verdict_for(index),
                status_for(index, message),
            )

        def move(index: int, step: str) -> tuple[object, ...]:
            if step == "next":
                return render(store.next_index(index))
            if step == "previous":
                return render(store.previous_index(index))
            target = store.next_incomplete(index)
            if target is None:
                return render(index, "全部相片都審核過了。")
            return render(target)

        outputs = [current_index, image, detail, verdict, status]

        def step_previous(index: int) -> tuple[object, ...]:
            return move(index, "previous")

        def step_next(index: int) -> tuple[object, ...]:
            return move(index, "next")

        def step_incomplete(index: int) -> tuple[object, ...]:
            return move(index, "incomplete")

        previous_button.click(fn=step_previous, inputs=current_index, outputs=outputs)
        next_button.click(fn=step_next, inputs=current_index, outputs=outputs)
        next_unreviewed.click(fn=step_incomplete, inputs=current_index, outputs=outputs)

        def save(index: int, chosen: str | None) -> tuple[str, str]:
            store.save_verdict(index, chosen)
            return store.describe(index), status_for(index, f"已記錄：**{chosen or UNREVIEWED}**。")

        verdict.change(fn=save, inputs=[current_index, verdict], outputs=[detail, status])

        def reload_all(index: int) -> tuple[object, ...]:
            store.reload()
            return render(index, "已重新載入審核檔。")

        reload_button.click(fn=reload_all, inputs=current_index, outputs=outputs)

    return demo


def main() -> None:
    """Launch the quality reviewer on localhost."""
    project_root = Path(__file__).resolve().parents[2]
    demo = build_interface(
        # Under data/ so the hand-made verdicts are versioned: artifacts/ is ignored.
        project_root / "data" / "annotations" / "quality_marks.csv"
    )
    # Pinned so it never lands on 7860, which the tag reviewer already uses.
    demo.launch(
        server_name="127.0.0.1",
        server_port=7875,
        inbrowser=True,
        share=False,
        show_api=False,
    )


if __name__ == "__main__":
    main()
