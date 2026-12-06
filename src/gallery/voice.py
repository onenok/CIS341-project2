"""Voice search: turn a short English recording into a text query.

The transcript is handed to the same text search the Text Search tab uses, so the
two tabs cannot drift apart. Nothing here knows about photos; the caller supplies
the search function.

The audio decoder comes from PyAV, which ``faster-whisper`` installs, so no system
``ffmpeg`` is required.
"""

from __future__ import annotations

import os
import time
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

DEFAULT_MODEL_SIZE = "small"
"""Whisper size that keeps the download near 460 MB while staying usable."""

NO_SPEECH_MESSAGE = "沒有辨識到可用的詞，請再錄一次。"
NO_AUDIO_MESSAGE = "請先錄音，再按 Search。"
MAX_RECOMMENDED_SECONDS = 60.0
"""Longer recordings still work, but the wait grows with the length of the clip."""


def log_step(step: str, started: float | None = None) -> float:
    """Print one stage of the voice path to the kernel console and return a new clock.

    A transcription that takes minutes gives no clue where the time went, because
    Gradio only shows a spinner. Every stage therefore announces itself with the
    seconds elapsed since the previous stage, so the console shows which call is
    still running. ``flush=True`` matters: without it the output stays in the
    buffer and looks like a hang too.
    """
    now = time.perf_counter()
    elapsed = "" if started is None else f"  [{now - started:6.2f}s]"
    print(f"[voice] {step}{elapsed}", flush=True)
    return now


@dataclass(frozen=True)
class Transcript:
    """What Whisper heard, plus the facts needed to explain a bad result."""

    text: str
    language: str
    duration: float

    @property
    def usable(self) -> bool:
        """Return whether the transcript holds at least one word."""
        return bool(self.text.strip())


def pick_backend() -> tuple[str, str]:
    """Return ``(device, compute_type)`` for the current machine.

    CUDA is preferred because CPU int8 measured slower than real time on the
    development machine (0.8x), while CUDA float16 reached 3.0x. Falling back to
    CPU still works, only slower.
    """
    try:
        import torch
    except ImportError:
        return "cpu", "int8"
    if torch.cuda.is_available():
        return "cuda", "float16"
    return "cpu", "int8"


@lru_cache(maxsize=2)
def load_model(size: str = DEFAULT_MODEL_SIZE) -> object:
    """Load and cache a Whisper model with the backend this machine supports.

    The download is kept inside ``artifacts/whisper`` instead of the shared
    HuggingFace cache so a clone carries its own copy and grading does not depend
    on what else is cached on the machine.
    """
    from faster_whisper import WhisperModel

    from .config import ASR_MODEL_DIR

    # Windows without Developer Mode cannot symlink, and huggingface_hub prints a
    # multi-line warning about it on every first download. It is harmless noise.
    os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")

    device, compute_type = pick_backend()
    ASR_MODEL_DIR.mkdir(parents=True, exist_ok=True)
    started = log_step(f"載入模型 {size}（{device}/{compute_type}），第一次會下載約 460 MB")
    model = WhisperModel(
        size,
        device=device,
        compute_type=compute_type,
        download_root=str(ASR_MODEL_DIR),
    )
    log_step("模型載入完成", started)
    return model


def probe_duration(audio_path: str | Path) -> float:
    """Return the length of an audio file in seconds, or 0.0 when it cannot be read.

    Knowing the length before decoding separates "the recording is 3 seconds and it
    still takes minutes" from "the recording is 4 minutes", which is the first thing
    a slow transcription needs to rule out. PyAV only reads the container header, so
    this costs milliseconds.
    """
    try:
        import av
    except ImportError:
        return 0.0
    try:
        with av.open(str(audio_path)) as container:
            if not container.duration:
                return 0.0
            return float(container.duration) / av.time_base
    except (OSError, ValueError):
        return 0.0


def transcribe(
    audio_path: str | Path | None,
    *,
    model: object | None = None,
    language: str = "en",
) -> Transcript:
    """Transcribe one recording, returning an empty transcript when there is no speech.

    Silence is a normal outcome, not an error: the caller shows
    :data:`NO_SPEECH_MESSAGE` and asks for another recording.
    """
    if not audio_path:
        log_step("沒有收到音訊（audio_path 為空）")
        return Transcript("", language, 0.0)
    path = Path(audio_path)
    if not path.is_file():
        log_step(f"找不到音訊檔：{path}")
        return Transcript("", language, 0.0)

    size_kb = path.stat().st_size / 1024
    length = probe_duration(path)
    started = log_step(
        f"收到音訊 {path.name}（{size_kb:.1f} KB、{length:.2f} 秒），準備載入模型"
    )
    if length > MAX_RECOMMENDED_SECONDS:
        log_step(
            f"這段錄音 {length:.1f} 秒，比建議的 {MAX_RECOMMENDED_SECONDS:.0f} 秒長很多；"
            "轉錄時間大致與長度成正比"
        )

    model = model or load_model()
    started = log_step("開始解碼與辨識（VAD 過濾開啟）", started or time.perf_counter())
    segments, info = model.transcribe(
        str(path), language=language, beam_size=5, vad_filter=True
    )
    # transcribe() is lazy: the work happens while this loop consumes segments, so the
    # first iteration is where a long clip actually starts costing time.
    pieces: list[str] = []
    for number, segment in enumerate(segments, 1):
        pieces.append(segment.text.strip())
        window = f"{segment.start:6.2f}-{segment.end:6.2f}s"
        print(f"[voice]   片段 {number}: {window} {segment.text.strip()!r}", flush=True)
    text = " ".join(piece for piece in pieces if piece).strip()
    spoken = float(getattr(info, "duration", 0.0) or 0.0)
    log_step(f"辨識完成，{len(pieces)} 個片段、音訊長度 {spoken:.2f}s", started)
    return Transcript(
        text=text,
        language=getattr(info, "language", None) or language,
        duration=float(getattr(info, "duration", 0.0) or 0.0),
    )