"""Local review tool for the stored quality ratings.

This is not part of the submitted notebook: the notebook may only run one Gradio
app at a time, and this tool exists so a person can compare the Decider's rating
for each photo with their own judgement and leave a verdict behind.

Run it with ``python -m gallery.review``; verdicts are written to
``artifacts/quality_marks.csv`` (git-ignored, one row per photo).
"""

from __future__ import annotations

import csv
from collections import Counter
from datetime import datetime
from pathlib import Path

import gradio as gr

from . import labels
from .config import ARTIFACT_DIR, EXTRA_DIR, PHOTO_DIR
from .index import scan_gallery

MARKS_FILE = Path(ARTIFACT_DIR) / "quality_marks.csv"
FIELDS = ("photo_id", "model_score", "verdict", "marked_at")
#: Verdicts that mean "my judgement differs from the stored rating".
DISAGREE = ("應更好", "應更差")
VERDICTS = ("同意", "應更好", "應更差")
FILTERS = ("全部", "3 級", "2 級", "1 級", "未標記", "已標記")
UNRATED = "未評級"


def load_marks(path: Path | str = MARKS_FILE) -> dict[str, str]:
    """Return the verdict already recorded for each photo id."""
    try:
        with open(path, encoding="utf-8", newline="") as handle:
            return {
                row["photo_id"]: row["verdict"]
                for row in csv.DictReader(handle)
                if row.get("photo_id") and row.get("verdict")
            }
    except (OSError, KeyError):
        return {}


def load_scores(path: Path | str = MARKS_FILE) -> dict[str, str]:
    """Return the model score stored next to each verdict."""
    try:
        with open(path, encoding="utf-8", newline="") as handle:
            return {
                row["photo_id"]: row.get("model_score", "")
                for row in csv.DictReader(handle)
                if row.get("photo_id")
            }
    except (OSError, KeyError):
        return {}


def _stamps(path: Path) -> dict[str, str]:
    """Keep the original timestamp of verdicts that are not being rewritten."""
    try:
        with open(path, encoding="utf-8", newline="") as handle:
            return {row["photo_id"]: row.get("marked_at", "") for row in csv.DictReader(handle)}
    except (OSError, KeyError):
        return {}


def record_mark(
    photo_id: str,
    score: int | None,
    verdict: str,
    path: Path | str = MARKS_FILE,
) -> dict[str, str]:
    """Store one verdict, replacing any earlier verdict for the same photo."""
    if verdict not in VERDICTS:
        raise ValueError(f"unknown verdict {verdict!r}")
    path = Path(path)
    marks = load_marks(path)
    stamps = _stamps(path)
    scores = load_scores(path)
    marks[photo_id] = verdict
    scores[photo_id] = "" if score is None else str(score)
    stamps[photo_id] = datetime.now().isoformat(timespec="seconds")
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(FIELDS)
        for pid in marks:
            writer.writerow([pid, scores.get(pid, ""), marks[pid], stamps.get(pid, "")])
    return marks


def select_rows(score_filter: str = "全部", marks: dict[str, str] | None = None) -> list[dict]:
    """Return the photos that pass the filter, in photo-id order."""
    score_filter = score_filter or "全部"
    if score_filter not in FILTERS:
        raise ValueError(f"unknown filter {score_filter!r}")
    marks = load_marks() if marks is None else marks
    rows = []
    for photo in scan_gallery(PHOTO_DIR, EXTRA_DIR):
        score = labels.quality(photo.photo_id)
        if score_filter.endswith("級") and score != int(score_filter[0]):
            continue
        if score_filter == "未標記" and photo.photo_id in marks:
            continue
        if score_filter == "已標記" and photo.photo_id not in marks:
            continue
        rows.append(
            {
                "photo_id": photo.photo_id,
                "score": score,
                "path": photo.path,
                "mark": marks.get(photo.photo_id),
            }
        )
    return rows


def rating_text(photo_id: str) -> str:
    """Return the model rating for one photo, e.g. ``2：部分細節流失``."""
    score = labels.quality(photo_id)
    found = labels.quality_label(photo_id)
    if score is None:
        return UNRATED
    if not found:
        return str(score)
    # The stored label already starts with the score ("3：清晰"), so do not repeat it.
    return found if found.startswith(str(score)) else f"{score}：{found}"


def gallery_items(rows: list[dict]) -> list[tuple[str, str]]:
    """Turn review rows into ``(file path, caption)`` pairs for ``gr.Gallery``."""
    items = []
    for row in rows:
        suffix = f"｜已標記：{row['mark']}" if row["mark"] else ""
        caption = f"{row['photo_id']}｜{rating_text(row['photo_id'])}{suffix}"
        items.append((str(row["path"]), caption))
    return items


def stats_text(marks: dict[str, str] | None = None) -> str:
    """Describe the ratings on disk and how much of them has been reviewed."""
    marks = load_marks() if marks is None else marks
    rated: Counter = Counter()
    total = 0
    for photo in scan_gallery(PHOTO_DIR, EXTRA_DIR):
        total += 1
        rated[labels.quality(photo.photo_id)] += 1
    parts = "、".join(f"{score} 級 {rated[score]}" for score in (3, 2, 1) if rated[score])
    if rated[None]:
        parts += f"、{UNRATED} {rated[None]}"
    verdicts = Counter(marks.values())
    disagreed = sum(verdicts[verdict] for verdict in DISAGREE)
    return (
        f"共 **{total}** 張相片，已評級 {total - rated[None]} 張（{parts}）。\n\n"
        f"已檢視 **{len(marks)}** 張，其中 **{disagreed}** 張與模型不一致"
        f"（同意 {verdicts['同意']}、應更好 {verdicts['應更好']}、應更差 {verdicts['應更差']}）。"
    )


def build_review():
    """Build the review app; returns the ``gr.Blocks`` without launching it."""
    def reload(score_filter_value: str) -> tuple[list, list[str], str]:
        marks = load_marks()
        rows = select_rows(score_filter_value, marks)
        return gallery_items(rows), [row["photo_id"] for row in rows], stats_text(marks)

    def show(ids: list[str], evt: gr.SelectData) -> tuple[str | None, str, str]:
        if not isinstance(evt.index, int) or not 0 <= evt.index < len(ids):
            return None, "尚未選擇相片。", ""
        photo_id = ids[evt.index]
        tags = "、".join(sorted(labels.tags(photo_id))) or "無標籤"
        text = f"### {photo_id}\n\n- 模型評級：**{rating_text(photo_id)}**\n- 標籤：{tags}"
        return str(_photo_path(photo_id)), text, photo_id

    def mark(photo_id: str, verdict: str) -> tuple[str, str]:
        if not photo_id:
            return "請先點選一張相片。", stats_text()
        record_mark(photo_id, labels.quality(photo_id), verdict)
        return f"`{photo_id}` 已記為「{verdict}」。", stats_text()

    initial_marks = load_marks()
    initial_rows = select_rows("全部", initial_marks)

    with gr.Blocks(title="Quality rating review") as app:
        gr.Markdown(
            "# 品質評級檢視\n\n"
            "點選縮圖看大圖，再用下方按鈕記下你自己的判斷。"
            "三個按鈕的分別是：**同意**（與模型一致）、**應更好**、**應更差**。"
            "判斷寫進 `artifacts/quality_marks.csv`，與模型的評級分開保存。"
        )
        stats = gr.Markdown(stats_text())
        with gr.Row():
            score_filter = gr.Radio(FILTERS, value="全部", label="篩選")
            refresh = gr.Button("重新整理")
        gallery = gr.Gallery(
            value=gallery_items(initial_rows),
            height=520,
            columns=8,
            label="相片（caption 為模型的評級）",
            allow_preview=False,
        )
        ids = gr.State([row["photo_id"] for row in initial_rows])
        current = gr.State("")
        with gr.Row():
            image = gr.Image(type="filepath", height=430, label="大圖", interactive=False)
            with gr.Column():
                detail = gr.Markdown("尚未選擇相片。")
                with gr.Row():
                    for verdict in VERDICTS:
                        gr.Button(verdict).click(
                            lambda pid, chosen=verdict: mark(pid, chosen), current, [detail, stats]
                        )

        score_filter.change(reload, score_filter, [gallery, ids, stats])
        refresh.click(reload, score_filter, [gallery, ids, stats])
        gallery.select(show, ids, [image, detail, current], queue=False)
    return app


def _photo_path(photo_id: str) -> Path:
    """Return the file path for one photo id."""
    for photo in scan_gallery(PHOTO_DIR, EXTRA_DIR):
        if photo.photo_id == photo_id:
            return photo.path
    raise KeyError(f"unknown photo id {photo_id!r}")


if __name__ == "__main__":
    build_review().launch()
