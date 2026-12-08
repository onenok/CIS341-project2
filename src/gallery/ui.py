"""Gradio interface for the gallery.

Kept separate from the notebook so Baseline Step 4 can be developed and tested
without re-running the embedding cells.

The search function is injected instead of imported: the notebook owns ``search``,
and injecting it keeps this module free of import cycles and easy to test with a
stub. The album list and duplicate groups are injected for the same reason: the
notebook owns the 300-photo index, this module only renders what it is handed.

A mixed search function may be injected too. When it is, the Text Search tab ranks
photos and video frames in one list, keeps the frame's timestamp in the caption and
plays the source clip under the enlarged view.
"""

from __future__ import annotations

from pathlib import Path
from typing import Callable, Sequence

import gradio as gr

from . import labels, voice
from .albums import Album, find_album, rename_album
from .config import ARTIFACT_DIR, EXTRA_DIR, PHOTO_DIR, UPLOAD_DIR, VIDEO_DIR
from .duplicates import DEFAULT_THRESHOLD, DuplicateGroup
from .search import Hit
from .video import FRAME_DIR

#: ``(query, k) -> [(path, score), ...]``, best match first.
SearchFn = Callable[[str, int], Sequence[tuple[Path, float]]]
#: ``(query, k) -> [Hit, ...]``, photos and video frames in one ranked list.
MixedSearchFn = Callable[[str, int], Sequence[Hit]]
#: ``photo_id -> (rating text, tag summary)``; ``None`` means the photo was never rated.
LabelLookup = Callable[[str], "tuple[str, str] | None"]
#: ``(tab label, builder)``; the builder fills a tab that already exists.
ExtraTab = tuple[str, Callable[[], None]]

EMPTY_QUERY_MESSAGE = "請輸入描述再按 Search；空白查詢會清除結果。"
MIXED_HINT = "點選任一縮圖，這裡會顯示放大圖或匹配幀；影片結果會在下方載入來源片段。"
VIDEO_MISSING_MESSAGE = "本機沒有這個影片檔；`data/videos/sources.csv` 有原始網址。"
NO_ALBUMS_MESSAGE = "索引為空，尚未分群；請先執行建立索引的儲存格。"
NO_DUPLICATES_MESSAGE = (
    "在目前閾值下沒有偵測到近乎相同的相片。"
    " 300 張裡相似度最高的非重複組合約 0.93，因此 0.95 這個門檻不會誤判。"
)
BLANK_NAME_MESSAGE = "相簿名稱不能空白。"
PICK_ALBUM_MESSAGE = "請從上方選一個相簿。"
#: Shown in a caption when the Decider cache holds no answer for that photo.
UNRATED_LABEL = "Unrated"
#: Shown when the Decider looked at the photo and confirmed no tag above the threshold.
NO_TAGS_LABEL = "無標籤"
#: Shown when the photo was never sent to the Decider at all.
NOT_LABELLED_LABEL = "未標註"
#: Shown in the enlarged view before any thumbnail is clicked.
PREVIEW_HINT = "點選任一縮圖，這裡會顯示放大圖與該張的評級、標籤。"


def serve_paths() -> list[str]:
    """Return every folder Gradio has to be allowed to hand to the browser.

    Gradio only serves files that live under the process working directory, the
    temp folder, or ``allowed_paths``. A kernel started inside ``notebooks/``
    therefore throws ``InvalidPathError`` on the first photo outside it, so the
    data folders are listed explicitly here instead of being spelled out in the
    notebook.

    The list has to cover every folder whose files can end up in a widget: the
    photo folders, the artefact folder (album covers), the clip folder (the video
    player), :data:`gallery.video.FRAME_DIR` (the thumbnails of video hits) and
    :data:`gallery.config.UPLOAD_DIR` (the previews of photos just added through
    the Add Photos tab). Missing one only fails when a query happens to hit that
    folder, which is why it looks like "some queries work, some do not".

    ``allowed_paths`` takes folders, not globs, so each folder is listed by name.
    ``UPLOAD_DIR`` does not exist until the first upload, and Gradio warns about a
    missing entry, so it is created here.
    """
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    return [
        str(PHOTO_DIR),
        str(EXTRA_DIR),
        str(ARTIFACT_DIR),
        str(VIDEO_DIR),
        str(FRAME_DIR),
        str(UPLOAD_DIR),
    ]


def describe_labels(photo_id: str) -> tuple[str, str] | None:
    """Return ``(rating, tag summary)`` for a photo, or None when it has no stored answer.

    Rating and tags are resolved independently: a photo can carry a quality rating and
    still have no confirmed tag, and that case has to read as "checked, none found"
    rather than being confused with "never checked".
    """
    if labels.assessment(photo_id) is None:
        return None
    rating = labels.quality_label(photo_id) or UNRATED_LABEL
    confirmed = sorted(labels.tags(photo_id))
    return rating, "、".join(confirmed) if confirmed else NO_TAGS_LABEL


def format_results(
    results: Sequence[tuple[Path, float]],
    *,
    lookup: LabelLookup = describe_labels,
) -> tuple[list[tuple[str, str]], str]:
    """Turn ``(path, score)`` pairs into gallery items plus a status line.

    Each gallery item is ``(image_path, caption)``. The caption carries the photo ID,
    the similarity score, the stored quality rating and the stored tags: Step 4 needs
    the ID and the score visible, and both extras require the saved answer to appear
    beside ordinary results instead of only inside their own tab. A photo with no
    stored answer still appears, labelled ``Unrated``, so a missing cache is visible
    rather than silent.

    ``lookup`` is injectable so tests can pin the caption without touching the shared
    Decider cache; production callers use :func:`describe_labels`.
    """
    items = []
    for path, score in results:
        found = lookup(path.stem)
        rating, tag_summary = found if found else (UNRATED_LABEL, NOT_LABELLED_LABEL)
        caption = f"{path.stem} — similarity: {score:.4f}｜{rating}｜{tag_summary}"
        items.append((str(path), caption))
    status = f"Showing {len(items)} result(s)." if items else EMPTY_QUERY_MESSAGE
    return items, status


def preview_of(
    items: Sequence[tuple[str, str]] | None, index: int | None
) -> tuple[str | None, str]:
    """Return ``(image_path, caption)`` for one clicked gallery item.

    Gradio hands the whole gallery value back together with a ``SelectData`` index, so
    the lookup happens here and stays testable without a browser. An out-of-range index
    (Gradio sends ``None`` when the selection is cleared) returns no image and the hint,
    instead of raising inside the event handler.
    """
    items = items or []
    if not isinstance(index, int) or not 0 <= index < len(items):
        return None, PREVIEW_HINT
    item = items[index]
    if isinstance(item, (list, tuple)) and len(item) == 2:
        path, caption = item
    else:
        path, caption = item, ""
    return str(path), str(caption) or PREVIEW_HINT


def format_mixed(
    hits: Sequence[Hit],
    *,
    lookup: LabelLookup = describe_labels,
) -> tuple[list[tuple[str, str]], str]:
    """Turn ranked :class:`gallery.search.Hit` objects into gallery items plus a status line.

    Photo captions keep the ID, score, rating and tags of :func:`format_results`. A
    frame caption carries the clip name, the matched frame's timestamp and the score,
    so the viewer knows where in the clip to look without opening anything.
    """
    items: list[tuple[str, str]] = []
    photos = frames = 0
    for hit in hits:
        if hit.kind == "photo" and hit.photo is not None:
            photos += 1
            found = lookup(hit.photo.photo_id)
            rating, tag_summary = found if found else (UNRATED_LABEL, NOT_LABELLED_LABEL)
            caption = f"{hit.photo.photo_id} — similarity: {hit.score:.4f}｜{rating}｜{tag_summary}"
            items.append((str(hit.photo.path), caption))
        elif hit.frame is not None:
            frames += 1
            caption = (
                f"{hit.frame.video_id} @ {hit.frame.timestamp} — similarity: {hit.score:.4f}"
                f"｜frame {hit.frame.frame_id}"
            )
            items.append((str(hit.frame.thumbnail), caption))
    if not items:
        return [], EMPTY_QUERY_MESSAGE
    status = f"Showing {len(items)} result(s): {photos} photo(s), {frames} video frame(s)."
    return items, status


def preview_of_hit(
    hits: Sequence[Hit] | None, index: int | None
) -> tuple[str | None, str, str | None]:
    """Return ``(image_path, caption, video_path)`` for a clicked mixed result.

    A photo result opens the photo and clears the player. A frame result shows the
    matched frame beside the clip name and timestamp, and loads the source clip so it
    can be played; when the clip is not on this machine the caption says so instead of
    handing Gradio a path that does not exist.
    """
    hits = list(hits or [])
    if not isinstance(index, int) or not 0 <= index < len(hits):
        return None, MIXED_HINT, None
    hit = hits[index]
    if hit.kind == "photo" and hit.photo is not None:
        found = describe_labels(hit.photo.photo_id)
        suffix = f"｜{found[0]}｜{found[1]}" if found else ""
        caption = f"{hit.photo.photo_id} — similarity: {hit.score:.4f}{suffix}"
        return str(hit.photo.path), caption, None
    frame = hit.frame
    if frame is None:
        return None, MIXED_HINT, None
    clip = Path(frame.video_path)
    caption = (
        f"匹配幀：`{frame.frame_id}`\n\n"
        f"- 來源片段：**{frame.video_id}.mp4**\n"
        f"- 時間：**{frame.timestamp}**\n"
        f"- similarity：{hit.score:.4f}"
    )
    if not clip.exists():
        return str(frame.thumbnail), f"{caption}\n\n{VIDEO_MISSING_MESSAGE}", None
    return str(frame.thumbnail), caption, str(clip)


def format_album_covers(albums: Sequence[Album]) -> list[tuple[str, str]]:
    """Return one item per album: its cover thumbnail and a name-plus-count caption."""
    return [
        (str(album.cover.path), f"{album.name} — {len(album)} photo(s)") for album in albums
    ]


def album_choices(albums: Sequence[Album]) -> list[tuple[str, str]]:
    """Return ``(label, album_id)`` pairs for the album selector."""
    return [(f"{album.name} ({album.album_id})", album.album_id) for album in albums]


def format_album_members(album: Album) -> tuple[list[tuple[str, str]], str]:
    """Return every member of one album as gallery items plus a status line.

    Member captions carry the same rating and tag summary as search results, because
    the extras require the saved answer to be visible in previews too.
    """
    items = []
    for photo in album.members:
        found = describe_labels(photo.photo_id)
        suffix = f"｜{found[0]}｜{found[1]}" if found else ""
        items.append((str(photo.path), f"{photo.photo_id}{suffix}"))
    status = (
        f"**{album.name}** 共 {len(album)} 張，"
        f"代表縮圖是離群心最近的成員（{album.cover.photo_id}）。"
    )
    return items, status


def album_summary(albums: Sequence[Album]) -> str:
    """Return a Markdown table listing every album, its size and its cover."""
    if not albums:
        return NO_ALBUMS_MESSAGE
    lines = ["| 相簿 | 張數 | 代表縮圖 |", "| --- | --- | --- |"]
    lines += [f"| {album.name} | {len(album)} | {album.cover.photo_id} |" for album in albums]
    return "\n".join(lines)


def format_duplicate_pairs(duplicates: Sequence[DuplicateGroup]) -> list[tuple[str, str]]:
    """Return the highest-scoring pair of every group, two items per group.

    Two items per group is what makes the side-by-side comparison the spec asks
    for: the pair sits adjacent in a two-column gallery, and each caption carries
    the ID and the similarity so the numbers are visible rather than implied.
    """
    items: list[tuple[str, str]] = []
    for number, group in enumerate(duplicates, start=1):
        first, second, score = group.best_pair
        items.append((str(first.path), f"#{number} {first.photo_id} — {score:.4f}"))
        items.append((str(second.path), f"#{number} {second.photo_id}"))
    return items


def duplicate_report(
    duplicates: Sequence[DuplicateGroup], threshold: float = DEFAULT_THRESHOLD
) -> str:
    """Return a Markdown table of every group with its score, keep choice and reason.

    The threshold is printed above the table because the spec asks for the rule to
    be explained, not just applied: a reader has to know what "0.95" was measured
    against before the grouping makes sense.
    """
    header = (
        f"閾值：cosine similarity ≥ **{threshold:.2f}**。"
        " 兩張相片在同一組代表相似度達到或超過這個門檻；"
        " 同一組只列一次，不會因為三張互為副本就重複三次。"
    )
    if not duplicates:
        return f"{header}\n\n{NO_DUPLICATES_MESSAGE}"
    lines = [
        header,
        "",
        "| 組 | 相片 | 相似度 | 建議保留 | 理由 |",
        "| --- | --- | --- | --- | --- |",
    ]
    for number, group in enumerate(duplicates, start=1):
        members = "、".join(photo.photo_id for photo in group.members)
        keep, reason = group.keep()
        lines.append(
            f"| #{number} | {members} | {group.score:.4f} | {keep.photo_id} | {reason} |"
        )
    return "\n".join(lines)


def rename_and_rerender(
    albums: list[Album], album_id: str | None, new_name: str
) -> tuple[list[Album], list[tuple[str, str]], list[tuple[str, str]], list, str]:
    """Apply a rename and return every output the Albums tab needs re-rendered.

    The members are deliberately not touched: the spec's second album point is
    that renaming must not change who is in the album.
    """
    if not album_id:
        return albums, format_album_covers(albums), album_choices(albums), [], PICK_ALBUM_MESSAGE
    try:
        rename_album(albums, album_id, new_name or "")
    except ValueError:
        return albums, format_album_covers(albums), album_choices(albums), [], BLANK_NAME_MESSAGE
    members, status = format_album_members(find_album(albums, album_id))
    return albums, format_album_covers(albums), album_choices(albums), members, status


def build_interface(
    search: SearchFn,
    k: int = 5,
    *,
    albums: Sequence[Album] = (),
    duplicates: Sequence[DuplicateGroup] = (),
    threshold: float = DEFAULT_THRESHOLD,
    voice_search: bool = False,
    mixed_search: MixedSearchFn | None = None,
    extra_tabs: Sequence[ExtraTab] = (),
) -> gr.Blocks:
    """Build the tabbed interface, adding the extras that were supplied.

    Submitting the query box with Enter does the same thing as pressing Search. A
    blank query returns an empty gallery plus an explicit message, so the caller is
    told what happened rather than silently getting nothing.

    The Albums tab shows one cover per album, opens the full member list on
    selection, and renames in place without touching the members. The Duplicates
    tab lays each group's strongest pair out side by side and states the threshold
    and the keep rule, because a bare list of scores is not an explanation.

    ``voice_search`` adds a Voice Search tab that records a query, transcribes it
    with Whisper and runs the same text search, showing the transcript so a
    misheard word can be corrected and searched again.

    ``mixed_search`` switches the Text Search tab to the single ranking of photos and
    video frames, and adds a player under the enlarged view so a frame result can be
    checked against its clip at the displayed timestamp.

    ``extra_tabs`` adds tabs this module knows nothing about. Each entry is a label and
    a builder, and the builder is called inside ``with gr.Tab(label)`` so it must fill
    the tab rather than open its own ``gr.Blocks``. That keeps the notebook's extra
    tabs in the notebook while still leaving one Gradio app for the whole interface.
    """
    def run(query: str) -> tuple[list[tuple[str, str]], str]:
        if not query or not query.strip():
            return [], EMPTY_QUERY_MESSAGE
        return format_results(search(query, k))

    def run_mixed(
        query: str,
    ) -> tuple[list[tuple[str, str]], list[Hit], str]:
        if not query or not query.strip():
            return [], [], EMPTY_QUERY_MESSAGE
        hits = list(mixed_search(query, k))
        items, status = format_mixed(hits)
        return items, hits, status

    def run_voice(
        audio_path: str | None,
        progress=gr.Progress(),
    ) -> tuple[str, list[tuple[str, str]], str]:
        """Transcribe a recording and search with what was heard.

        The transcript is returned to the textbox so the user can see what the app
        heard, correct a misheard word, and press Search again without recording.
        Each stage prints its own timing to the kernel console, because a slow
        Gradio event only shows "processing" and gives no hint which call is busy;
        the progress bar names the stage that is running.
        """
        progress(0.05, desc="讀取錄音")
        started = voice.log_step(f"Voice Search：收到 {audio_path!r}")
        progress(0.2, desc="Whisper 轉錄中（第一次要先載入模型）")
        transcript = voice.transcribe(audio_path)
        if not transcript.usable:
            voice.log_step("沒有可用的轉錄文字，結束", started)
            progress(1.0, desc="沒有辨識到可用的詞")
            return "", [], voice.NO_SPEECH_MESSAGE
        progress(0.75, desc=f"搜尋「{transcript.text}」")
        voice.log_step(f"開始搜尋 {transcript.text!r}（k={k}）", started)
        items, status = format_results(search(transcript.text, k))
        voice.log_step(f"搜尋與繪製完成，{len(items)} 個結果", started)
        progress(1.0, desc="完成")
        return transcript.text, items, status

    def show_album(state: list[Album], album_id: str | None) -> tuple[list[tuple[str, str]], str]:
        if not album_id:
            return [], PICK_ALBUM_MESSAGE
        return format_album_members(find_album(state, album_id))

    def do_rename(
        state: list[Album], album_id: str | None, new_name: str
    ) -> tuple[list[Album], list[tuple[str, str]], gr.Dropdown, list, str]:
        albums, covers, choices, members, status = rename_and_rerender(
            state, album_id, new_name
        )
        # A raw list returned to a Dropdown updates its *value*; choices need an
        # update object, otherwise Gradio raises a value/type error in the browser.
        return albums, covers, gr.Dropdown(choices=choices, value=album_id), members, status

    with gr.Blocks(title="CIS341 Project 2 — Photo Gallery") as demo:
        with gr.Tab("Text Search"):
            with gr.Column():
                query_box = gr.Textbox(label="Query", placeholder="Enter a description...")
                search_button = gr.Button("Search", variant="primary")

            with gr.Column():
                gallery = gr.Gallery(height=320, columns=k)
                status = gr.Markdown()

                # Step 4 asks for a larger view; both extras ask for the saved rating
                # and tags to be visible in previews, so the enlarged copy carries the
                # same caption the thumbnail does. Kept below the gallery rather than
                # beside it so the thumbnail wall keeps the full width.
                with gr.Row():
                    preview_image = gr.Image(
                        label="放大檢視",
                        type="filepath",
                        height=380,
                        interactive=False,
                        scale=2,
                    )
                    with gr.Column(scale=1):
                        preview_text = gr.Markdown(PREVIEW_HINT)

                # Video results need somewhere to play: the matched frame above says
                # which moment, this player lets the viewer confirm it.
                player = None
                if mixed_search is not None:
                    player = gr.Video(
                        label="來源影片（選取影片結果後載入）",
                        height=260,
                        interactive=False,
                    )

            def show_preview(
                items: list[tuple[str, str]], evt: gr.SelectData
            ) -> tuple[str | None, str]:
                return preview_of(items, evt.index)

            if mixed_search is None:
                for trigger in (search_button.click, query_box.submit):
                    trigger(fn=run, inputs=query_box, outputs=[gallery, status])
                gallery.select(show_preview, gallery, [preview_image, preview_text])
            else:
                hits_state = gr.State([])

                def show_mixed(
                    hits: list[Hit], evt: gr.SelectData
                ) -> tuple[str | None, str, str | None]:
                    return preview_of_hit(hits, evt.index)

                for trigger in (search_button.click, query_box.submit):
                    trigger(
                        fn=run_mixed,
                        inputs=query_box,
                        outputs=[gallery, hits_state, status],
                    )
                gallery.select(
                    show_mixed,
                    hits_state,
                    [preview_image, preview_text, player],
                )

        if voice_search:
            with gr.Tab("Voice Search"):
                gr.Markdown(
                    "錄一段英文查詢，按 **Search** 後由 Whisper 轉成文字，"
                    "再交給與 Text Search 相同的搜尋。"
                    "轉錄結果會顯示在下方文字框，聽錯時可以直接改字再按一次 Search。"
                )
                with gr.Row():
                    microphone = gr.Audio(
                        sources=["microphone", "upload"],
                        type="filepath",
                        label="錄音（也可上傳音檔，用右下角的下載圖示保存）",
                        show_download_button=True,
                    )
                    with gr.Column():
                        heard_box = gr.Textbox(
                            label="聽到的內容",
                            interactive=True,
                            placeholder="按 Search 後會填入 Whisper 的轉錄結果",
                        )
                        voice_button = gr.Button("Search", variant="primary")

                voice_gallery = gr.Gallery(height=600, columns=k)
                voice_status = gr.Markdown()

                # 同一個框既顯示轉錄、也接受手改：改完按 Text Search 的 Search 即可比對。
                voice_button.click(
                    run_voice,
                    microphone,
                    [heard_box, voice_gallery, voice_status],
                )

        if albums:
            with gr.Tab("Albums"):
                albums_state = gr.State(list(albums))
                gr.Markdown(album_summary(albums))
                covers = gr.Gallery(
                    value=format_album_covers(albums),
                    label="相簿（代表縮圖）",
                    height=260,
                    columns=5,
                )
                with gr.Row():
                    album_picker = gr.Dropdown(
                        choices=album_choices(albums), label="選擇相簿", value=None, scale=3
                    )
                    name_box = gr.Textbox(label="新名稱", placeholder="例如 Seaside", scale=3)
                    rename_button = gr.Button("改名", variant="primary", scale=1)

                members = gr.Gallery(label="相簿成員", height=420, columns=6)
                album_status = gr.Markdown(PICK_ALBUM_MESSAGE)

                album_picker.change(
                    show_album, [albums_state, album_picker], [members, album_status]
                )
                rename_button.click(
                    do_rename,
                    [albums_state, album_picker, name_box],
                    [albums_state, covers, album_picker, members, album_status],
                )

        if duplicates:
            with gr.Tab("Duplicates"):
                gr.Markdown(duplicate_report(duplicates, threshold))
                gr.Gallery(
                    value=format_duplicate_pairs(duplicates),
                    label="每組最相似的一對（並排比較）",
                    height=420,
                    columns=2,
                    allow_preview=False,
                )

        for label, build_tab in extra_tabs:
            with gr.Tab(label):
                build_tab()

    return demo
