"""Tests for the voice-search helpers that do not need Whisper to run."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from gallery import voice


class FakeSegment:
    """Stand-in for a faster-whisper segment: text plus the window it was spoken in."""

    def __init__(self, text: str, start: float = 0.0, end: float = 1.0) -> None:
        self.text = text
        self.start = start
        self.end = end


class FakeModel:
    """Stand-in for WhisperModel that returns canned segments without a download."""

    def __init__(self, segments: list[FakeSegment], language: str = "en", duration: float = 2.5):
        self.segments = segments
        self.language = language
        self.duration = duration
        self.calls: list[tuple[str, dict]] = []

    def transcribe(self, path: str, **kwargs: object):
        """Record the call and replay the canned segments."""
        self.calls.append((path, kwargs))
        info = SimpleNamespace(language=self.language, duration=self.duration)
        return iter(self.segments), info


class TranscribeTests(unittest.TestCase):
    """The transcript is what the user sees, so its edge cases have to be explicit."""

    def test_segments_are_joined_into_one_query(self) -> None:
        """Whisper splits on pauses; the search needs a single query string."""
        model = FakeModel([FakeSegment(" a cat "), FakeSegment("on a chair")])
        with tempfile.NamedTemporaryFile(suffix=".wav") as handle:
            result = voice.transcribe(handle.name, model=model)
        self.assertEqual(result.text, "a cat on a chair")
        self.assertTrue(result.usable)

    def test_silence_is_an_empty_transcript_not_an_error(self) -> None:
        """A silent recording must reach the caller as "record again", not raise."""
        model = FakeModel([])
        with tempfile.NamedTemporaryFile(suffix=".wav") as handle:
            result = voice.transcribe(handle.name, model=model)
        self.assertEqual(result.text, "")
        self.assertFalse(result.usable)

    def test_missing_audio_returns_an_empty_transcript(self) -> None:
        """No recording means no model call at all."""
        model = FakeModel([FakeSegment("never reached")])
        self.assertFalse(voice.transcribe(None, model=model).usable)
        self.assertFalse(voice.transcribe(Path("does-not-exist.wav"), model=model).usable)
        self.assertEqual(model.calls, [])

    def test_info_fields_are_kept_for_explaining_a_bad_result(self) -> None:
        """Language and duration are what a misheard-query write-up needs."""
        model = FakeModel([FakeSegment("a dog")], language="en", duration=3.25)
        with tempfile.NamedTemporaryFile(suffix=".wav") as handle:
            result = voice.transcribe(handle.name, model=model)
        self.assertEqual(result.language, "en")
        self.assertAlmostEqual(result.duration, 3.25)

    def test_english_is_requested_explicitly(self) -> None:
        """The project is English-only, so the language must not be guessed."""
        model = FakeModel([FakeSegment("a cat")])
        with tempfile.NamedTemporaryFile(suffix=".wav") as handle:
            voice.transcribe(handle.name, model=model)
        self.assertEqual(model.calls[0][1]["language"], "en")


class BackendTests(unittest.TestCase):
    """The backend choice decides whether a demo is interactive or not."""

    def test_pick_backend_returns_a_known_pair(self) -> None:
        """Whatever the machine, the pair has to be one faster-whisper accepts."""
        device, compute_type = voice.pick_backend()
        self.assertIn(device, {"cpu", "cuda"})
        self.assertIn(compute_type, {"int8", "float16"})
        self.assertEqual(device == "cuda", compute_type == "float16")


class ProbeDurationTests(unittest.TestCase):
    """The length is logged before decoding so a long clip is visible immediately."""

    def test_known_recording_reports_its_length(self) -> None:
        """The committed mic recording is 3.48 seconds long."""
        wav = Path(__file__).resolve().parents[1] / "data" / "voice" / "red_flower_mic.wav"
        self.assertTrue(wav.is_file(), wav)
        self.assertAlmostEqual(voice.probe_duration(wav), 3.48, delta=0.05)

    def test_unreadable_file_returns_zero(self) -> None:
        """A file that is not audio must not raise, or the log itself would fail."""
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "not-audio.wav"
            path.write_bytes(b"not really audio")
            self.assertEqual(voice.probe_duration(path), 0.0)


class LogStepTests(unittest.TestCase):
    """The stage log has to reach the console immediately, not sit in a buffer."""

    def test_log_step_returns_a_clock_for_the_next_stage(self) -> None:
        """Each call returns the timestamp the next stage measures against."""
        first = voice.log_step("第一步")
        second = voice.log_step("第二步", first)
        self.assertGreaterEqual(second, first)


if __name__ == "__main__":
    unittest.main()