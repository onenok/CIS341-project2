"""Tests for the video sampling helpers and the mixed photo/frame ranking.

The clips are generated on the fly with PyAV so the tests do not depend on the
Pexels downloads, which are not in the repository.
"""

from __future__ import annotations

import io
import tempfile
import unittest
import unittest.mock
import zipfile
from pathlib import Path, PurePosixPath

import numpy as np

from gallery.index import Photo
from gallery.search import Hit, rank_mixed
from gallery.video import (
    CLIPS_ARCHIVE_FILE,
    DOWNLOAD_USER_AGENT,
    VIDEO_DIR,
    Scene,
    VideoClip,
    VideoFrame,
    detect_scenes,
    download_clips,
    extract_clips,
    format_timestamp,
    frame_id_for,
    frame_times,
    frame_vectors,
    load_frame_manifest,
    load_frame_vectors,
    missing_clips,
    read_video_sources,
    sampling_points,
    save_frame,
    save_frame_manifest,
    save_frame_vectors,
    scan_videos,
    split_scene,
)


def make_clip(path: Path, *, colours: list[tuple[int, int, int]], fps: int = 10) -> Path:
    """Write a clipped H.264 MP4 whose frames are the given flat colours."""
    import av

    path.parent.mkdir(parents=True, exist_ok=True)
    container = av.open(str(path), mode="w")
    stream = container.add_stream("h264", rate=fps)
    stream.width, stream.height = 64, 48
    stream.pix_fmt = "yuv420p"
    for colour in colours:
        frame = av.VideoFrame.from_image(_flat_image(colour, 64, 48))
        for packet in stream.encode(frame):
            container.mux(packet)
    for packet in stream.encode():
        container.mux(packet)
    container.close()
    return path


def _flat_image(colour: tuple[int, int, int], width: int, height: int):
    """Return a solid-colour RGB PIL image."""
    from PIL import Image

    return Image.new("RGB", (width, height), colour)


class TimestampTests(unittest.TestCase):
    """Timestamps have to read back as the position in a player."""

    def test_seconds_only(self):
        """A time under a minute keeps the minute field and two decimals."""
        self.assertEqual(format_timestamp(3.5), "00:03.50")

    def test_minutes_roll_over(self):
        """Sixty-five seconds becomes one minute and five seconds."""
        self.assertEqual(format_timestamp(65.25), "01:05.25")

    def test_negative_is_clamped(self):
        """A negative time (never expected from a decoder) does not print a minus sign."""
        self.assertEqual(format_timestamp(-1.0), "00:00.00")

    def test_frame_id_is_stable_and_sortable(self):
        """The frame ID carries the clip name and a zero-padded millisecond."""
        clip = VideoClip("harbour", Path("harbour.mp4"))
        self.assertEqual(frame_id_for(clip, 18.25), "harbour@0018250ms")
        self.assertEqual(frame_id_for(clip, 18.2504), "harbour@0018250ms")


class SamplingTests(unittest.TestCase):
    """A long single take still has to contribute frames from different times."""

    def test_short_scene_is_kept_whole(self):
        """A scene within the span limit is sampled once."""
        self.assertEqual(split_scene(Scene(0.0, 5.0)), [Scene(0.0, 5.0)])

    def test_long_scene_is_divided_without_exceeding_the_span(self):
        """A 20-second scene becomes equal pieces, none longer than eight seconds."""
        pieces = split_scene(Scene(0.0, 20.0), max_span=8.0)
        self.assertEqual(len(pieces), 3)
        for piece in pieces:
            self.assertLessEqual(piece.duration, 8.0 + 1e-9)
        self.assertAlmostEqual(pieces[0].start, 0.0)
        self.assertAlmostEqual(pieces[-1].end, 20.0)

    def test_sampling_point_is_the_middle_of_the_piece(self):
        """Taking the middle keeps the frame away from the cut or the fade."""
        self.assertAlmostEqual(sampling_points(Scene(2.0, 6.0)), 4.0)

    def test_scene_slice_is_half_open(self):
        """Durations do not double-count the boundary between two scenes."""
        self.assertAlmostEqual(Scene(1.0, 4.5).duration, 3.5)


class SyntheticClipTests(unittest.TestCase):
    """Decoding, scene detection and frame extraction, on generated footage only."""

    def setUp(self):
        """Create one clip with a hard cut from red to blue halfway through."""
        self._folder = tempfile.TemporaryDirectory()
        self.addCleanup(self._folder.cleanup)
        self.root = Path(self._folder.name)
        red = [(255, 0, 0)] * 10
        blue = [(0, 0, 255)] * 10
        self.clip = VideoClip("cut", make_clip(self.root / "cut.mp4", colours=red + blue))

    def test_scan_videos_finds_mp4_only(self):
        """Scanning ignores everything that is not an MP4 and sorts by ID."""
        (self.root / "notes.txt").write_text("x", encoding="utf-8")
        self.assertEqual([clip.video_id for clip in scan_videos(self.root)], ["cut"])

    def test_scan_videos_on_missing_folder_is_empty(self):
        """A missing folder returns no clips instead of raising."""
        self.assertEqual(scan_videos(self.root / "nope"), [])

    def test_detect_scenes_finds_the_cut(self):
        """The colour change is reported as a scene boundary near one second."""
        scenes = detect_scenes(self.clip, min_scene_seconds=0.2)
        self.assertGreaterEqual(len(scenes), 2)
        self.assertTrue(any(0.5 < scene.start < 1.5 for scene in scenes[1:]))

    def test_single_shot_clip_still_yields_one_scene(self):
        """A clip with no cut is reported as one scene spanning the clip."""
        flat = VideoClip("flat", make_clip(self.root / "flat.mp4", colours=[(90, 90, 90)] * 12))
        scenes = detect_scenes(flat, min_scene_seconds=0.2)
        self.assertEqual(len(scenes), 1)
        self.assertAlmostEqual(scenes[0].start, 0.0)

    def test_frame_times_are_sorted_and_inside_the_clip(self):
        """Sampled times rise and stay within the clip duration."""
        times = frame_times(self.clip, min_scene_seconds=0.2)
        self.assertTrue(times)
        self.assertEqual(times, sorted(times))
        self.assertGreater(times[-1], 0.0)

    def test_save_frame_returns_the_time_it_really_decoded(self):
        """The returned timestamp belongs to the decoded frame, not to the request."""
        out = save_frame(self.clip, 0.5, self.root / "frames" / "half.jpg")
        self.assertTrue((self.root / "frames" / "half.jpg").exists())
        self.assertGreaterEqual(out, 0.0)
        self.assertLess(out, 2.0)


class ManifestTests(unittest.TestCase):
    """The frame metadata is committed, so it must round-trip exactly."""

    def setUp(self):
        """Build two frames that point at real files."""
        self._folder = tempfile.TemporaryDirectory()
        self.addCleanup(self._folder.cleanup)
        self.root = Path(self._folder.name)
        thumbnail = self.root / "thumb.jpg"
        _flat_image((10, 120, 200), 8, 8).save(thumbnail, "JPEG")
        self.frames = [
            VideoFrame("a@0001000ms", "a", self.root / "a.mp4", 1.0, thumbnail),
            VideoFrame("b@0012500ms", "b", self.root / "b.mp4", 12.5, thumbnail),
        ]

    def test_manifest_round_trip_keeps_names_and_times(self):
        """Reloading reproduces the clip name, timestamp and thumbnail of each frame."""
        save_frame_manifest(self.frames, self.root)
        loaded = load_frame_manifest(self.root)
        self.assertEqual([frame.frame_id for frame in loaded], ["a@0001000ms", "b@0012500ms"])
        self.assertEqual([frame.seconds for frame in loaded], [1.0, 12.5])
        self.assertTrue(all(frame.thumbnail.exists() for frame in loaded))
        self.assertEqual(loaded[1].timestamp, "00:12.50")

    def test_vector_round_trip(self):
        """The matrix is reloaded with the same values it was saved with."""
        matrix = np.array([[1.0, 0.0], [0.0, 1.0]], dtype=np.float32)
        save_frame_vectors(matrix, self.root / "vectors")
        loaded = load_frame_vectors(self.root / "vectors")
        np.testing.assert_allclose(loaded, matrix)

    def test_matching_cache_is_used_as_is(self):
        """A cached matrix with one row per frame is returned without re-encoding."""
        cached = np.array([[0.6, 0.8], [0.8, 0.6]], dtype=np.float32)
        save_frame_vectors(cached, self.root / "vectors")
        loaded = frame_vectors(self.frames, vector_dir=self.root / "vectors")
        np.testing.assert_allclose(loaded, cached)


class MixedRankingTests(unittest.TestCase):
    """One query, one list: photos and frames scored the same way."""

    def setUp(self):
        """Two photos on the axes and three frames, two of them from the same clip."""
        self.photos = [Photo("red", Path("red.jpg")), Photo("blue", Path("blue.jpg"))]
        self.photo_matrix = np.array([[1.0, 0.0], [0.0, 1.0]], dtype=np.float32)
        self.frames = [
            VideoFrame("sea@0001000ms", "sea", Path("sea.mp4"), 1.0, Path("f1.jpg")),
            VideoFrame("sea@0009000ms", "sea", Path("sea.mp4"), 9.0, Path("f2.jpg")),
            VideoFrame("sun@0005000ms", "sun", Path("sun.mp4"), 5.0, Path("f3.jpg")),
        ]
        # sea@1s is the closest frame to the query, sea@9s almost as close.
        self.frame_matrix = np.array([[0.99, 0.14], [0.95, 0.31], [0.2, 0.98]], dtype=np.float32)
        self.frame_matrix /= np.linalg.norm(self.frame_matrix, axis=1, keepdims=True)

    def rank(self, k=5, one_frame_per_clip=True):
        """Rank with a query pointing at the first axis."""
        query = np.array([[1.0, 0.0]], dtype=np.float32)
        return rank_mixed(
            query,
            self.photos,
            self.photo_matrix,
            self.frames,
            self.frame_matrix,
            k=k,
            one_frame_per_clip=one_frame_per_clip,
        )

    def test_photos_and_frames_share_one_ordered_list(self):
        """Frames and photos interleave by score: there is no per-kind grouping."""
        hits = self.rank()
        self.assertEqual([hit.kind for hit in hits[:2]], ["photo", "frame"])
        self.assertEqual(hits[0].photo.photo_id, "red")
        self.assertEqual(hits[1].frame.video_id, "sea")
        blue_position = [hit.label for hit in hits].index("blue")
        self.assertTrue(any(hit.kind == "frame" for hit in hits[:blue_position]))

    def test_scores_descend(self):
        """The list is sorted by score, best first."""
        scores = [hit.score for hit in self.rank()]
        self.assertEqual(scores, sorted(scores, reverse=True))

    def test_only_the_best_frame_of_a_clip_is_kept(self):
        """Two frames of the same clip collapse to the higher-ranked one."""
        hits = self.rank()
        self.assertEqual(sum(1 for hit in hits if hit.kind == "frame"), 2)
        self.assertNotIn("sea@0009000ms", [hit.label for hit in hits if hit.kind == "frame"])

    def test_keeping_every_frame_is_optional(self):
        """With the collapse turned off both frames of the clip appear."""
        labels = [hit.label for hit in self.rank(one_frame_per_clip=False)]
        self.assertIn("sea@0009000ms", labels)

    def test_k_limits_the_list(self):
        """Asking for two results returns two."""
        self.assertEqual(len(self.rank(k=2)), 2)

    def test_empty_inputs_return_nothing(self):
        """No gallery means no results rather than an exception."""
        query = np.array([[1.0, 0.0]], dtype=np.float32)
        self.assertEqual(rank_mixed(query, [], np.zeros((0, 2)), [], np.zeros((0, 2))), [])

    def test_hit_labels_name_the_media(self):
        """A hit knows how to name itself for the interface."""
        frame_hit = Hit("frame", 0.5, frame=self.frames[0])
        photo_hit = Hit("photo", 0.5, photo=self.photos[0])
        self.assertEqual(frame_hit.label, "sea@0001000ms")
        self.assertEqual(photo_hit.label, "red")
        self.assertEqual(frame_hit.thumbnail, Path("f1.jpg"))


class ClipSourcesTests(unittest.TestCase):
    """The clip sheet is what lets a fresh clone refetch the MP4s by itself."""

    def setUp(self):
        """Point the sheet at a local stand-in clip so no network is touched."""
        self._dir = tempfile.TemporaryDirectory()
        self.folder = Path(self._dir.name) / "videos"
        self.folder.mkdir()
        self.remote = Path(self._dir.name) / "remote.mp4"
        self.remote.write_bytes(b"x" * 8192)
        self.mb = 8192 / 1024 / 1024

    def tearDown(self):
        """Drop the throwaway folder."""
        self._dir.cleanup()

    def write_sources(self, *rows: tuple[str, str, str]) -> None:
        """Write a clip sheet with ``(file, url, MB)`` rows."""
        lines = ["file,url,MB"] + [f"{name},{url},{mb}" for name, url, mb in rows]
        (self.folder / "sources.csv").write_text("\n".join(lines) + "\n", encoding="utf-8")

    def test_absent_sheet_reads_as_empty(self):
        """A checkout without the sheet reports no clips instead of raising."""
        self.assertEqual(read_video_sources(self.folder), [])
        self.assertEqual(missing_clips(self.folder), [])

    def test_rows_are_stripped(self):
        """The sheet is written by hand, so padding must not leak into file names."""
        self.write_sources((" a.mp4 ", self.remote.as_uri(), f" {self.mb:.6f} "))
        self.assertEqual(read_video_sources(self.folder)[0]["file"], "a.mp4")

    def test_only_absent_files_are_missing(self):
        """A clip already on disk is not fetched again."""
        (self.folder / "here.mp4").write_bytes(b"y" * 16)
        self.write_sources(
            ("here.mp4", self.remote.as_uri(), "0.0000153"),
            ("gone.mp4", self.remote.as_uri(), f"{self.mb:.6f}"),
        )
        self.assertEqual([row["file"] for row in missing_clips(self.folder)], ["gone.mp4"])

    def test_download_writes_the_file_and_clears_the_gap(self):
        """A successful fetch lands under its final name with no ``.part`` left behind."""
        self.write_sources(("new.mp4", self.remote.as_uri(), f"{self.mb:.6f}"))
        done, failed = download_clips(missing_clips(self.folder), self.folder, timeout=5)
        self.assertEqual(done, ["new.mp4"])
        self.assertEqual(failed, [])
        self.assertEqual((self.folder / "new.mp4").stat().st_size, 8192)
        self.assertEqual(list(self.folder.glob("*.part")), [])
        self.assertEqual(missing_clips(self.folder), [])

    def test_size_mismatch_is_reported_and_leaves_nothing(self):
        """A truncated transfer is rejected by the recorded size, not kept."""
        self.write_sources(("short.mp4", self.remote.as_uri(), "99.0"))
        done, failed = download_clips(missing_clips(self.folder), self.folder, timeout=5)
        self.assertEqual(done, [])
        self.assertEqual([row["file"] for row, _ in failed], ["short.mp4"])
        self.assertIn("Download size mismatch", failed[0][1])
        self.assertFalse((self.folder / "short.mp4").exists())
        self.assertEqual(list(self.folder.glob("*.part")), [])

    def test_one_bad_clip_does_not_stop_the_others(self):
        """An unreachable URL is reported while the remaining clips still download."""
        self.write_sources(
            ("broken.mp4", (Path(self._dir.name) / "nope.mp4").as_uri(), "0.0"),
            ("good.mp4", self.remote.as_uri(), f"{self.mb:.6f}"),
        )
        done, failed = download_clips(missing_clips(self.folder), self.folder, timeout=5)
        self.assertEqual(done, ["good.mp4"])
        self.assertEqual([row["file"] for row, _ in failed], ["broken.mp4"])

    def test_repository_sheet_names_the_clips_the_manifest_references(self):
        """Every clip the committed manifest points at is described in ``sources.csv``."""
        sources = read_video_sources()
        self.assertTrue(sources, "repo 內應有 data/videos/sources.csv")
        described = {row["file"] for row in sources}
        self.assertEqual(len(described), len(sources), "檔名不可重複")
        for video_id in {frame.video_id for frame in load_frame_manifest()}:
            self.assertIn(f"{video_id}.mp4", described)


class BrowserAgentTests(unittest.TestCase):
    """Pexels answers 403 to the default ``Python-urllib`` agent, so the request is a browser."""

    def test_download_requests_carry_the_browser_user_agent(self):
        """Every clip request sends ``DOWNLOAD_USER_AGENT`` instead of the urllib default."""
        sent: list[object] = []

        class FakeResponse(io.BytesIO):
            status = 200

            def __enter__(self):
                return self

            def __exit__(self, *exc_info):
                self.close()
                return False

        def fake_urlopen(request, timeout=None):
            sent.append(request)
            return FakeResponse(b"x" * 1024)

        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            payload_mb = f"{1024 / 1024 / 1024:.10f}"
            (folder / "sources.csv").write_text(
                f"file,url,MB\nagent.mp4,http://example.invalid/agent.mp4,{payload_mb}\n",
                encoding="utf-8",
            )
            with unittest.mock.patch("gallery.video.urlopen", fake_urlopen):
                done, failed = download_clips(missing_clips(folder), folder, timeout=5)

        self.assertEqual(failed, [])
        self.assertEqual(done, ["agent.mp4"])
        self.assertEqual(len(sent), 1)
        self.assertEqual(sent[0].get_header("User-agent"), DOWNLOAD_USER_AGENT)
        self.assertIn("Mozilla/5.0", DOWNLOAD_USER_AGENT)


class ExtractClipsTests(unittest.TestCase):
    """The archive is what lets a clone play a clip with no network at all."""

    def setUp(self):
        """Build a throwaway folder that stands in for ``data/videos/``."""
        self._dir = tempfile.TemporaryDirectory()
        self.folder = Path(self._dir.name) / "videos"
        self.folder.mkdir()
        self.archive = self.folder / "videos.zip"

    def tearDown(self):
        """Drop the throwaway folder."""
        self._dir.cleanup()

    def write_archive(self, *names: str, nested: bool = False, junk: tuple[str, ...] = ()) -> None:
        """Write ``videos.zip`` with one entry per name, optionally under a folder."""
        with zipfile.ZipFile(self.archive, "w") as bundle:
            for name in names + junk:
                entry = f"videos/{name}" if nested else name
                bundle.writestr(entry, b"z" * 32)

    def write_sources(self, *names: str) -> None:
        """Write a clip sheet whose rows all point at an unreachable URL."""
        lines = ["file,url,MB"] + [f"{name},http://127.0.0.1:9/{name},0" for name in names]
        (self.folder / "sources.csv").write_text("\n".join(lines) + "\n", encoding="utf-8")

    def test_entries_are_written_flat_and_clear_the_sheet(self):
        """A folder level inside the archive must not reach the clip ID."""
        self.write_sources("cat.mp4", "rain.mp4")
        self.write_archive("cat.mp4", "rain.mp4", nested=True)
        written, absent = extract_clips(self.archive, self.folder)
        self.assertEqual(sorted(written), ["cat.mp4", "rain.mp4"])
        self.assertEqual(absent, [])
        self.assertEqual(sorted(p.name for p in self.folder.glob("*.mp4")), ["cat.mp4", "rain.mp4"])
        self.assertEqual((self.folder / "cat.mp4").stat().st_size, 32)

    def test_editor_noise_is_skipped(self):
        """``.DS_Store``, ``Thumbs.db`` and dot entries never land in the folder."""
        self.write_sources()
        self.write_archive("cat.mp4", junk=(".DS_Store", "Thumbs.db", ".hidden"))
        written, _ = extract_clips(self.archive, self.folder)
        self.assertEqual(written, ["cat.mp4"])

    def test_clips_the_archive_lacks_are_reported_for_the_download_fallback(self):
        """An incomplete archive names the gaps instead of pretending success."""
        self.write_sources("cat.mp4", "rain.mp4")
        self.write_archive("cat.mp4")
        written, absent = extract_clips(self.archive, self.folder)
        self.assertEqual(written, ["cat.mp4"])
        self.assertEqual([row["file"] for row in absent], ["rain.mp4"])

    def test_missing_archive_raises(self):
        """A clone without the archive must say so, not silently extract nothing."""
        with self.assertRaises(FileNotFoundError):
            extract_clips(self.folder / "absent.zip", self.folder)

    def test_repository_archive_holds_every_described_clip(self):
        """The committed ``videos.zip`` covers every clip ``sources.csv`` promises."""
        with zipfile.ZipFile(VIDEO_DIR / CLIPS_ARCHIVE_FILE) as bundle:
            stored = {PurePosixPath(info.filename).name for info in bundle.infolist()}
        self.assertEqual({row["file"] for row in read_video_sources()}, stored)


if __name__ == "__main__":
    unittest.main()
