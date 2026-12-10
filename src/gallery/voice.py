"""Voice search: turn a short English recording into a text query.

The transcript is handed to the same text search the Text Search tab uses, so the
two tabs cannot drift apart. Nothing here knows about photos; the caller supplies
the search function.

The audio decoder comes from PyAV, which ``faster-whisper`` installs, so no system
``ffmpeg`` is required.
"""

from __future__ import annotations

import os
import threading
import time
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

DEFAULT_MODEL_SIZE = "small"
"""Whisper size that keeps the download near 460 MB while staying usable."""

NO_SPEECH_MESSAGE = "No usable words were recognised; please record again."
NO_AUDIO_MESSAGE = "Record something first, then press Search."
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

    Set ``GALLERY_ASR_DEVICE=cpu`` to force the CPU backend. One run took 148 s for
    a 1.6 s clip while the same call on the same machine took 2 s a minute later, so
    a slow run needs a way to tell "this GPU is contended" from "Whisper is bad at
    this clip" without editing code.
    """
    forced = os.environ.get("GALLERY_ASR_DEVICE", "").strip().lower()
    if forced == "cpu":
        return "cpu", "int8"
    if forced == "cuda":
        return "cuda", "float16"
    try:
        import torch
    except ImportError:
        return "cpu", "int8"
    if torch.cuda.is_available():
        return "cuda", "float16"
    return "cpu", "int8"


class Heartbeat:
    """Print a reminder every few seconds while a slow call is still running.

    ``faster-whisper`` gives no progress at all between the call and the first
    segment, so a stalled GPU and a merely slow one look identical in the console.
    A repeating timer keeps printing on a separate thread, which is the only way to
    say "still alive" without splitting the inference across threads.
    """

    def __init__(self, every: float = 5.0, hint: str = "", hint_after: float = 15.0) -> None:
        self.every = every
        self.hint = hint
        self.hint_after = hint_after
        self.started = time.perf_counter()
        self._stop = threading.Event()
        self._timer: threading.Timer | None = None

    def _tick(self) -> None:
        if self._stop.is_set():
            return
        waited = time.perf_counter() - self.started
        note = f" — {self.hint}" if self.hint and waited >= self.hint_after else ""
        print(f"[voice]   still running, waited {waited:.0f}s{note}", flush=True)
        self._schedule()

    def _schedule(self) -> None:
        self._timer = threading.Timer(self.every, self._tick)
        self._timer.daemon = True
        self._timer.start()

    def __enter__(self) -> Heartbeat:
        """Start ticking and hand the object back for the ``as`` clause."""
        self._schedule()
        return self

    def __exit__(self, *exc_info: object) -> None:
        """Stop ticking so nothing prints after the guarded block finished."""
        self._stop.set()
        if self._timer is not None:
            self._timer.cancel()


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
    started = log_step(
        f"Loading model {size} ({device}/{compute_type}); first run downloads ~460 MB"
    )
    model = WhisperModel(
        size,
        device=device,
        compute_type=compute_type,
        download_root=str(ASR_MODEL_DIR),
    )
    log_step("Model loaded", started)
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
        log_step("No audio received (audio_path is empty)")
        return Transcript("", language, 0.0)
    path = Path(audio_path)
    if not path.is_file():
        log_step(f"Audio file not found: {path}")
        return Transcript("", language, 0.0)

    size_kb = path.stat().st_size / 1024
    length = probe_duration(path)
    started = log_step(
        f"Received audio {path.name} ({size_kb:.1f} KB, {length:.2f}s); loading the model"
    )
    if length > MAX_RECOMMENDED_SECONDS:
        log_step(
            f"This recording is {length:.1f}s, much longer than the recommended "
            f"{MAX_RECOMMENDED_SECONDS:.0f}s; transcription time grows with the length"
        )

    model = model or load_model()
    device, compute_type = pick_backend()
    log_step(f"Whisper backend {device}/{compute_type}")
    segments, info = model.transcribe(
        str(path), language=language, beam_size=5, vad_filter=True
    )
    # transcribe() is lazy: the work happens while this loop consumes segments, so the
    # first iteration is where a long clip actually starts costing time.
    pieces: list[str] = []
    first_segment: float | None = None
    hint = (
        "If this never finishes, the GPU is probably busy with another program; "
        "try setting GALLERY_ASR_DEVICE=cpu first"
        if device == "cuda"
        else "The CPU backend runs at roughly 0.3x real time, so long recordings are slow"
    )
    # The clock starts after the backend line, so the timing below covers only this call.
    started = log_step("Starting decode and transcription (VAD filtering on)")
    with Heartbeat(hint=hint):
        for number, segment in enumerate(segments, 1):
            if first_segment is None:
                first_segment = time.perf_counter()
                log_step(
                    "First segment is out; the time before this point went to "
                    "decoding, VAD, and the first inference",
                    started,
                )
            pieces.append(segment.text.strip())
            window = f"{segment.start:6.2f}-{segment.end:6.2f}s"
            print(f"[voice]   segment {number}: {window} {segment.text.strip()!r}", flush=True)
    text = " ".join(piece for piece in pieces if piece).strip()
    spoken = float(getattr(info, "duration", 0.0) or 0.0)
    after_vad = float(getattr(info, "duration_after_vad", 0.0) or 0.0)
    log_step(
        f"Transcription done: {len(pieces)} segments, audio {spoken:.2f}s, "
        f"{after_vad:.2f}s after VAD",
        started,
    )
    if first_segment is not None and spoken > 0:
        ratio = (first_segment - started) / spoken
        log_step(
            f"First segment took {first_segment - started:.2f}s, {ratio:.2f}x the audio length",
        )
    return Transcript(
        text=text,
        language=getattr(info, "language", None) or language,
        duration=float(getattr(info, "duration", 0.0) or 0.0),
    )