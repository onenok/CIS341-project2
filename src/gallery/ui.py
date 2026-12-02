"""Gradio interface for the gallery.

Kept separate from the notebook so Baseline Step 4 can be developed and tested
without re-running the embedding cells.

The search function is injected instead of imported: the notebook owns ``search``,
and injecting it keeps this module free of import cycles and easy to test with a
stub.
"""

from __future__ import annotations

from pathlib import Path
from typing import Callable, Sequence

import gradio as gr

#: ``(query, k) -> [(path, score), ...]``, best match first.
SearchFn = Callable[[str, int], Sequence[tuple[Path, float]]]

EMPTY_QUERY_MESSAGE = "請輸入描述再按 Search；空白查詢會清除結果。"


def format_results(results: Sequence[tuple[Path, float]]) -> tuple[list[tuple[str, str]], str]:
    """Turn ``(path, score)`` pairs into gallery items plus a status line.

    Each gallery item is ``(image_path, caption)``; the caption shows the photo ID
    and the similarity score, which Step 4 requires to be visible as numbers.
    """
    items = [
        (str(path), f"{path.stem} — similarity: {score:.4f}") for path, score in results
    ]
    status = f"Showing {len(items)} result(s)." if items else EMPTY_QUERY_MESSAGE
    return items, status


def build_interface(search: SearchFn, k: int = 5) -> gr.Blocks:
    """Build the Text Search tab: query box, Search button and ranked gallery.

    Submitting the box with Enter does the same thing as pressing Search. A blank
    query returns an empty gallery plus an explicit message, so the caller is told
    what happened rather than silently getting nothing.
    """

    def run(query: str) -> tuple[list[tuple[str, str]], str]:
        if not query or not query.strip():
            return [], EMPTY_QUERY_MESSAGE
        return format_results(search(query, k))

    with gr.Blocks(title="CIS341 Project 2 — Photo Gallery") as demo:
        with gr.Tab("Text Search"):
            with gr.Column():
                query_box = gr.Textbox(label="Query", placeholder="Enter a description...")
                search_button = gr.Button("Search", variant="primary")

            with gr.Column():
                gallery = gr.Gallery(height=600, columns=k)
                status = gr.Markdown()

            for trigger in (search_button.click, query_box.submit):
                trigger(fn=run, inputs=query_box, outputs=[gallery, status])

    return demo