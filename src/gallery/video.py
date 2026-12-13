"""Scene-based frame sampling for the video part of the gallery.

PySceneDetect finds the cuts, one representative frame is taken from each detected
scene, and any scene longer than :data:`MAX_SPAN_SECONDS` is divided into equal
pieces so a single long take still contributes frames from different times. Each
selected frame keeps the timestamp that was actually decoded, so the number shown
in the interface points at the frame the viewer is looking at.

Frames are written as JPEG thumbnails and encoded with the same
:func:`gallery.embed.encode_images` call the photos use; that is what makes a photo
score and a frame score comparable in one ranking.
"""

from __future__ import annotations

import csv
import json
import shutil
import zipfile
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Sequence
from urllib.request import Request, urlopen

import numpy as np

from .config import ARTIFACT_DIR, DATA_DIR, ROOT, VIDEO_DIR

#: Frame thumbnails and the frame manifest. Committed: 31 JPEGs are small enough to
#: ship, and they let the notebook rebuild the frame vectors anywhere (the source
#: MP4s stay out of the repo as files and travel as the archive below).
FRAME_DIR = DATA_DIR / "video_frames"
#: The frame embedding matrix. Not committed: no embedding matrix belongs in the repo.
VECTOR_DIR = ARTIFACT_DIR / "video_index"
#: Name of the frame manifest and of the matching embedding matrix.
FRAME_MANIFEST_FILE = "frames.json"
FRAME_EMBEDDING_FILE = "embeddings.npy"
#: The clip list that makes the repository self-contained: file name, public URL and
#: expected size. The MP4s are shipped as one archive (the next constant) so a fresh
#: clone can play a clip offline, and a clip missing from the archive is still fetched
#: from its URL only when the machine has network access.
SOURCES_FILE = "sources.csv"
#: The committed archive of the eight MP4s. 70 MB packed against 77 MB unpacked: the
#: MP4s are already compressed, so the saving is small, but one entry keeps the working
#: tree free of eight files that git would otherwise have to store individually.
CLIPS_ARCHIVE_FILE = "videos.zip"
#: Archive entries that are noise on any platform and never belong in the folder.
SKIP_NAMES = {".DS_Store", "Thumbs.db"}
#: A download is accepted when the bytes on disk are within this fraction of the size
#: recorded in :data:`SOURCES_FILE`; Pexels re-encodes rarely, so a wider gap means a
#: truncated transfer rather than a new file.
SIZE_TOLERANCE = 0.10
#: Browser-like User-Agent so Pexels CDN does not reject ``Python-urllib`` with HTTP 403.
DOWNLOAD_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0.0.0 Safari/537.36"
)

#: ContentDetector threshold. PySceneDetect's default; lower values split on motion.
DEFAULT_THRESHOLD = 27.0
#: Scenes shorter than this are treated as a flash or a transition artefact.
MIN_SCENE_SECONDS = 1.0
#: A longer scene is divided into equal pieces, one frame each.
MAX_SPAN_SECONDS = 8.0
#: Thumbnails are stored at this width; CLIP resizes to 224 anyway.
THUMB_MAX_WIDTH = 480
JPEG_QUALITY = 88


@dataclass(frozen=True)
class VideoClip:
    """One source clip: stable ID plus the file it lives in."""

    video_id: str
    path: Path


@dataclass(frozen=True)
class Scene:
    """A half-open ``[start, end)`` interval in seconds."""

    start: float
    end: float

    @property
    def duration(self) -> float:
        """Length of the scene in seconds."""
        return self.end - self.start


@dataclass(frozen=True)
class VideoFrame:
    """One selected frame: where it came from, when, and the thumbnail that holds it."""

    frame_id: str
    video_id: str
    video_path: Path
    seconds: float
    thumbnail: Path

    @property
    def timestamp(self) -> str:
        """Return the timestamp as ``MM:SS.ss``, the form shown in results."""
        return format_timestamp(self.seconds)


def format_timestamp(seconds: float) -> str:
    """Return ``MM:SS.ss`` so a displayed time can be found in a player."""
    minutes, remainder = divmod(max(float(seconds), 0.0), 60.0)
    return f"{int(minutes):02d}:{remainder:05.2f}"


def scan_videos(folder: Path = VIDEO_DIR) -> list[VideoClip]:
    """Return every ``.mp4`` in ``folder``, sorted by ID."""
    if not folder.is_dir():
        return []
    clips = [VideoClip(path.stem, path) for path in sorted(folder.glob("*.mp4")) if path.is_file()]
    return sorted(clips, key=lambda clip: clip.video_id)


def read_video_sources(folder: Path = VIDEO_DIR) -> list[dict[str, str]]:
    """Read ``sources.csv``: one row per clip with ``file``, ``url`` and ``MB``.

    Returns an empty list when the sheet is absent, so a partially copied checkout
    degrades to "no clips known" rather than raising.
    """
    path = folder / SOURCES_FILE
    if not path.is_file():
        return []
    with path.open(encoding="utf-8", newline="") as handle:
        return [
            {key: (value or "").strip() for key, value in row.items()}
            for row in csv.DictReader(handle)
        ]


def missing_clips(folder: Path = VIDEO_DIR) -> list[dict[str, str]]:
    """Return the ``sources.csv`` rows whose ``file`` is not on disk yet."""
    return [
        row
        for row in read_video_sources(folder)
        if row.get("file") and not (folder / row["file"]).is_file()
    ]


def extract_clips(
    archive: Path | None = None,
    folder: Path = VIDEO_DIR,
) -> tuple[list[str], list[dict[str, str]]]:
    """Unpack the committed clip archive into ``folder``.

    ``videos.zip`` holds the same eight MP4s that :data:`SOURCES_FILE` lists, so a
    fresh clone can play a clip without a network round trip. Entries are written flat,
    because the gallery derives a clip's ID from its file name and a folder level in the
    archive would leak into that ID.

    Returns
    -------
    tuple[list[str], list[dict[str, str]]]
        The file names written, and the ``sources.csv`` rows that are still absent
        afterwards, so the caller can fall back to :func:`download_clips`.

    Raises
    ------
    FileNotFoundError
        When the archive is not on disk.
    """
    source = Path(archive) if archive is not None else folder / CLIPS_ARCHIVE_FILE
    if not source.is_file():
        raise FileNotFoundError(f"missing archive: {source}")
    folder.mkdir(parents=True, exist_ok=True)
    written: list[str] = []
    with zipfile.ZipFile(source) as bundle:
        for info in bundle.infolist():
            name = PurePosixPath(info.filename).name
            if info.is_dir() or not name or name in SKIP_NAMES or name.startswith("."):
                continue
            with bundle.open(info) as src, (folder / name).open("wb") as sink:
                shutil.copyfileobj(src, sink)
            written.append(name)
    return written, missing_clips(folder)


def download_clips(
    rows: Sequence[dict[str, str]],
    folder: Path = VIDEO_DIR,
    *,
    timeout: float = 60.0,
    size_tolerance: float = SIZE_TOLERANCE,
) -> tuple[list[str], list[tuple[dict[str, str], str]]]:
    """Fetch each row into ``folder``; return ``(downloaded, failed)``.

    A partial transfer is written to ``<file>.part`` and renamed only after the size
    matches the ``MB`` column, so an interrupted run cannot leave a truncated MP4 that
    PyAV would then fail to decode. ``failed`` pairs the original row with the reason,
    which the caller prints together with the URL so the clip can be fetched by hand.
    """
    downloaded: list[str] = []
    failed: list[tuple[dict[str, str], str]] = []
    folder.mkdir(parents=True, exist_ok=True)
    for row in rows:
        name = row["file"]
        target = folder / name
        partial = target.with_name(f"{name}.part")
        try:
            request = Request(row["url"], headers={"User-Agent": DOWNLOAD_USER_AGENT})
            with urlopen(request, timeout=timeout) as response, partial.open("wb") as sink:
                shutil.copyfileobj(response, sink)
            expected = float(row.get("MB") or 0.0) * 1024 * 1024
            actual = partial.stat().st_size
            if expected and abs(actual - expected) > expected * size_tolerance:
                raise ValueError(
                    f"Download size mismatch: expected about "
                    f"{expected / 1024 / 1024:.2f} MB, "
                    f"got {actual / 1024 / 1024:.2f} MB",
                )
            partial.replace(target)
            downloaded.append(name)
        except Exception as error:  # noqa: BLE001 - one bad clip must not stop the rest
            partial.unlink(missing_ok=True)
            failed.append((row, f"{type(error).__name__}: {error}"))
    return downloaded, failed


def probe(clip: VideoClip) -> tuple[float, float, int, int]:
    """Return ``(duration, fps, width, height)`` for a clip, read from its container."""
    import av

    with av.open(str(clip.path)) as container:
        stream = container.streams.video[0]
        if stream.duration is not None:
            duration = float(stream.duration * stream.time_base)
        else:
            duration = float(container.duration / 1_000_000)
        fps = float(stream.average_rate) if stream.average_rate else 30.0
        return duration, fps, stream.codec_context.width, stream.codec_context.height


def detect_scenes(
    clip: VideoClip,
    *,
    threshold: float = DEFAULT_THRESHOLD,
    min_scene_seconds: float = MIN_SCENE_SECONDS,
) -> list[Scene]:
    """Return the scenes PySceneDetect finds, dropping flashes and the closing sliver.

    A clip with no detectable cut still yields one scene spanning the whole clip, so
    the caller never has to special-case a single continuous shot.
    """
    from scenedetect import ContentDetector, SceneManager, open_video

    duration, fps, _, _ = probe(clip)
    manager = SceneManager()
    manager.add_detector(
        ContentDetector(threshold=threshold, min_scene_len=max(int(fps * min_scene_seconds), 1))
    )
    manager.detect_scenes(open_video(str(clip.path)), show_progress=False)
    scenes = [Scene(start.seconds, end.seconds) for start, end in manager.get_scene_list()]
    scenes = [scene for scene in scenes if scene.duration >= min_scene_seconds]
    if not scenes:
        return [Scene(0.0, duration)]
    first, last = scenes[0], scenes[-1]
    if last.duration < min_scene_seconds:
        scenes[-1] = Scene(last.start, min(last.end, duration))
        first, last = scenes[0], scenes[-1]
    # PySceneDetect starts the report at the first cut, not at 00:00.
    if first.start > min_scene_seconds:
        scenes.insert(0, Scene(0.0, first.start))
    return scenes


def split_scene(scene: Scene, max_span: float = MAX_SPAN_SECONDS) -> list[Scene]:
    """Divide a long scene into equal pieces no longer than ``max_span`` seconds."""
    if scene.duration <= max_span:
        return [scene]
    pieces = int(np.ceil(scene.duration / max_span))
    step = scene.duration / pieces
    return [Scene(scene.start + i * step, scene.start + (i + 1) * step) for i in range(pieces)]


def sampling_points(scene: Scene) -> float:
    """Return the middle of a piece: far enough from a cut to avoid a transition frame."""
    return round(scene.start + scene.duration / 2, 3)


def frame_times(
    clip: VideoClip,
    *,
    threshold: float = DEFAULT_THRESHOLD,
    min_scene_seconds: float = MIN_SCENE_SECONDS,
    max_span: float = MAX_SPAN_SECONDS,
) -> list[float]:
    """Return one timestamp per sampled piece, in playback order."""
    times: list[float] = []
    for scene in detect_scenes(clip, threshold=threshold, min_scene_seconds=min_scene_seconds):
        for piece in split_scene(scene, max_span):
            times.append(sampling_points(piece))
    return times


def frame_id_for(clip: VideoClip, seconds: float) -> str:
    """Return a stable ID built from the clip name and the millisecond of the frame."""
    return f"{clip.video_id}@{int(round(seconds * 1000)):07d}ms"


def save_frame(
    clip: VideoClip,
    seconds: float,
    out_path: Path,
    *,
    max_width: int = THUMB_MAX_WIDTH,
) -> float:
    """Decode the frame at ``seconds``, write it as JPEG and return the time it really was.

    Seeking lands on a keyframe, so the decoder walks forward until it reaches the
    requested moment; the timestamp returned is the frame's own, not the request.
    """
    import av

    out_path.parent.mkdir(parents=True, exist_ok=True)
    with av.open(str(clip.path)) as container:
        stream = container.streams.video[0]
        # With a stream passed in, PyAV reads the offset in that stream's time base,
        # not in AV_TIME_BASE; using microseconds here jumps to the wrong position.
        offset = int(seconds / float(stream.time_base))
        container.seek(offset, stream=stream, backward=True)
        chosen = None
        for frame in container.decode(stream):
            if frame.time is None:
                continue
            if frame.time + 1e-6 >= seconds:
                chosen = frame
                break
        if chosen is None:
            raise ValueError(f"{clip.video_id}: no decodable frame found at {seconds:.2f}s")
        image = chosen.to_image()
        actual = float(chosen.time)
    if image.width > max_width:
        height = round(image.height * max_width / image.width)
        image = image.resize((max_width, height))
    image.save(out_path, "JPEG", quality=JPEG_QUALITY)
    return actual


def extract_frames(
    clips: Sequence[VideoClip],
    thumb_dir: Path = FRAME_DIR,
    **kwargs: float,
) -> list[VideoFrame]:
    """Sample every clip and write one thumbnail per selected frame."""
    frames: list[VideoFrame] = []
    for clip in clips:
        for seconds in frame_times(clip, **kwargs):
            path = thumb_dir / f"{clip.video_id}-{int(round(seconds * 1000)):07d}.jpg"
            actual = save_frame(clip, seconds, path)
            frames.append(
                VideoFrame(
                    frame_id=frame_id_for(clip, actual),
                    video_id=clip.video_id,
                    video_path=clip.path,
                    seconds=actual,
                    thumbnail=path,
                )
            )
    return frames


def build_frame_index(
    frames: Sequence[VideoFrame],
    encoder: object | None = None,
    batch_size: int = 32,
) -> np.ndarray:
    """Encode the frame thumbnails with the photo pipeline and return normalised rows."""
    from .embed import encode_images, load_encoder
    from .search import normalize

    if not frames:
        return np.zeros((0, 0), dtype=np.float32)
    encoder = load_encoder() if encoder is None else encoder
    matrix = encode_images(encoder, [frame.thumbnail for frame in frames], batch_size)
    return normalize(matrix)


def _entry(path: Path) -> str:
    """Store a path relative to the repo when possible, absolute otherwise."""
    try:
        return path.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return path.resolve().as_posix()


def _resolve(entry: str) -> Path:
    """Resolve a manifest entry written by :func:`_entry`."""
    path = Path(entry)
    return path if path.is_absolute() else (ROOT / path).resolve()


def save_frame_manifest(frames: Sequence[VideoFrame], out_dir: Path = FRAME_DIR) -> Path:
    """Write the frame metadata (source clip, timestamp, thumbnail) as JSON."""
    out_dir.mkdir(parents=True, exist_ok=True)
    payload = [
        {
            "frame_id": frame.frame_id,
            "video_id": frame.video_id,
            "video_path": _entry(frame.video_path),
            "seconds": round(frame.seconds, 3),
            "thumbnail": _entry(frame.thumbnail),
        }
        for frame in frames
    ]
    path = out_dir / FRAME_MANIFEST_FILE
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return path


def load_frame_manifest(out_dir: Path = FRAME_DIR) -> list[VideoFrame]:
    """Read the metadata written by :func:`save_frame_manifest`."""
    entries = json.loads((out_dir / FRAME_MANIFEST_FILE).read_text(encoding="utf-8"))
    frames = [
        VideoFrame(
            frame_id=entry["frame_id"],
            video_id=entry["video_id"],
            video_path=_resolve(entry["video_path"]),
            seconds=float(entry["seconds"]),
            thumbnail=_resolve(entry["thumbnail"]),
        )
        for entry in entries
    ]
    return frames


def save_frame_vectors(matrix: np.ndarray, out_dir: Path = VECTOR_DIR) -> Path:
    """Write the frame embedding matrix next to the index artifacts."""
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / FRAME_EMBEDDING_FILE
    np.save(path, np.asarray(matrix, dtype=np.float32))
    return path


def load_frame_vectors(out_dir: Path = VECTOR_DIR) -> np.ndarray:
    """Read the frame embedding matrix; raise when it is absent or the wrong shape."""
    return np.load(out_dir / FRAME_EMBEDDING_FILE)


def frame_vectors(
    frames: Sequence[VideoFrame],
    encoder: object | None = None,
    vector_dir: Path | None = None,
) -> np.ndarray:
    """Return cached frame vectors, rebuilding and saving them when the cache is unusable.

    Rebuilding is cheap (31 thumbnails) and keeps the notebook working on a fresh
    clone, where the artifacts folder is empty but the thumbnails are committed.
    """
    vector_dir = VECTOR_DIR if vector_dir is None else vector_dir
    try:
        matrix = load_frame_vectors(vector_dir)
    except (FileNotFoundError, OSError, ValueError):
        matrix = np.zeros((0, 0), dtype=np.float32)
    if matrix.ndim == 2 and matrix.shape[0] == len(frames) and len(frames):
        return matrix
    matrix = build_frame_index(frames, encoder)
    save_frame_vectors(matrix, vector_dir)
    return matrix
