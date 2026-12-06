"""Tests for the video sampling helpers and the mixed photo/frame ranking.

The clips are generated on the fly with PyAV so the tests do not depend on the
Pexels downloads, which are not in the repository.
"""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import numpy as np

from gallery.index import Photo
from gallery.search import Hit, rank_mixed
from gallery.video import (
    Scene,
    VideoClip,
    VideoFrame,
    detect_scenes,
    format_timestamp,
    frame_id_for,
    frame_times,
    frame_vectors,
    load_frame_manifest,
    load_frame_vectors,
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


if __name__ == "__main__":
    unittest.main()
