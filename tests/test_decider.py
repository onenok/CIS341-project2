"""Tests for fixed Decider rules, request construction, and caching."""

from __future__ import annotations

import base64
import json
import os
import tempfile
import time
import unittest
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import patch

from PIL import Image

from gallery import decider, embed


def sample_response() -> dict[str, object]:
    """Create one valid typed response without contacting OpenRouter."""
    answers: dict[str, dict[str, object]] = {
        tag.key: {"type": "noul", "noul": 0.1} for tag in decider.TAG_DEFINITIONS
    }
    answers["people"]["noul"] = 0.70
    answers["animals"]["noul"] = 0.50
    answers["quality"] = {
        "type": "choice",
        "choice": "clear_3",
        "probabilities": {
            "clear_3": 0.8,
            "some_detail_lost_2": 0.15,
            "hard_to_make_out_1": 0.05,
        },
    }
    return {"model": decider.MODEL_ID, "answers": answers}


class DeciderTests(unittest.TestCase):
    """Verify fixed rules and persistence without consuming API quota."""

    def test_questions_have_ten_tags_and_one_choice(self) -> None:
        """Each fixed tag gets one Noul question plus one quality Choice."""
        questions = decider.build_questions()

        self.assertEqual(len(decider.TAG_DEFINITIONS), 10)
        self.assertEqual(len({tag.key for tag in decider.TAG_DEFINITIONS}), 10)
        self.assertEqual(len(questions), 11)
        self.assertTrue(
            all(
                questions[tag.key]["type"] == "noul"
                for tag in decider.TAG_DEFINITIONS
            )
        )
        self.assertEqual(questions["quality"]["type"], "choice")

    def test_tag_threshold_boundaries_are_inclusive(self) -> None:
        """Exactly 0.70 is positive, exactly 0.30 is negative, and the middle is uncertain."""
        self.assertEqual(decider.classify_tag_probability(0.70), "yes")
        self.assertEqual(decider.classify_tag_probability(0.30), "no")
        self.assertEqual(decider.classify_tag_probability(0.50), "uncertain")
        with self.assertRaises(ValueError):
            decider.classify_tag_probability(float("nan"))

    def test_manual_label_codes_are_normalized(self) -> None:
        """CSV label codes are case-insensitive and ignore surrounding spaces."""
        self.assertEqual(decider.normalize_manual_label(" Y "), "Yes")
        self.assertEqual(decider.normalize_manual_label("n"), "No")
        self.assertEqual(decider.normalize_manual_label("U"), "Uncertain")

    def test_manual_label_rejects_natural_language_and_blank_values(self) -> None:
        """Only the fixed y/n/u codes are accepted for manual labels."""
        for value in ("yes", "no", "uncertain", "maybe", ""):
            with self.subTest(value=value), self.assertRaises(ValueError):
                decider.normalize_manual_label(value)

    def test_parse_response_separates_empty_and_uncertain_tags(self) -> None:
        """A checked empty tag set is distinct from uncertain tag decisions."""
        assessment = decider.parse_response("sample-1", sample_response())

        self.assertIn("people", assessment.tags)
        self.assertNotIn("animals", assessment.tags)
        self.assertIn("animals", assessment.uncertain_tags)
        self.assertEqual(assessment.quality_score, 3)
        self.assertEqual(assessment.quality_status, "rated")

    def test_parse_response_rejects_missing_tag_answer(self) -> None:
        """A missing tag answer cannot be misrepresented as a negative result."""
        response = sample_response()
        answers = response["answers"]
        assert isinstance(answers, dict)
        answers.pop("people")

        with self.assertRaisesRegex(ValueError, "people"):
            decider.parse_response("sample-1", response)

    def test_missing_quality_answer_is_unrated(self) -> None:
        """A successful tagging response without a usable Choice remains Unrated."""
        response = sample_response()
        answers = response["answers"]
        assert isinstance(answers, dict)
        answers.pop("quality")

        assessment = decider.parse_response("sample-1", response)

        self.assertIsNone(assessment.quality_score)
        self.assertEqual(assessment.quality_status, "unrated")

    def test_payload_uses_one_oriented_image_and_all_questions(self) -> None:
        """The request carries one JPEG data URL and the full fixed question set."""
        with tempfile.TemporaryDirectory() as temporary:
            image_path = Path(temporary) / "photo.png"
            Image.new("RGB", (40, 30), "navy").save(image_path)

            payload = decider.build_request_payload(image_path)

        self.assertEqual(payload["model"], decider.MODEL_ID)
        self.assertEqual(len(payload["state"]), 2)
        image_part = payload["state"][1]
        self.assertEqual(image_part["type"], "image_url")
        self.assertTrue(image_part["image_url"]["url"].startswith("data:image/jpeg;base64,"))
        self.assertEqual(len(payload["questions"]), 11)

    def test_payload_shrinks_oversized_photo_below_upload_limit(self) -> None:
        """A 90-megapixel photo must not become a 32 MiB request body (HTTP 413)."""
        with tempfile.TemporaryDirectory() as temporary:
            image_path = Path(temporary) / "huge.jpg"
            Image.new("RGB", (9000, 7000), "grey").save(image_path, quality=95)

            data_url = decider.build_request_payload(image_path)["state"][1]["image_url"]["url"]

        encoded = data_url.split(",", 1)[1]
        with Image.open(BytesIO(base64.b64decode(encoded))) as upload:
            self.assertLessEqual(max(upload.size), decider.MAX_UPLOAD_SIDE)
        self.assertLess(len(encoded), 4 * 1024 * 1024)

    def test_transparent_artwork_is_flattened_onto_white(self) -> None:
        """A black glyph on a transparent background must not render as black on black."""
        with tempfile.TemporaryDirectory() as temporary:
            image_path = Path(temporary) / "glyph.png"
            artwork = Image.new("RGBA", (60, 40), (0, 0, 0, 0))
            artwork.paste((0, 0, 0, 255), (10, 10, 50, 30))
            artwork.save(image_path)

            flattened = embed.load_photo_image(image_path)
            payload = decider.build_request_payload(image_path)
            uploaded = payload["state"][1]["image_url"]["url"].split(",", 1)[1]

        corners = [flattened.getpixel(xy) for xy in ((0, 0), (59, 0), (0, 39), (59, 39))]
        self.assertEqual(corners, [(255, 255, 255)] * 4)
        self.assertEqual(flattened.getpixel((30, 20)), (0, 0, 0))
        with Image.open(BytesIO(base64.b64decode(uploaded))) as sent:
            self.assertGreater(sent.convert("RGB").getpixel((2, 2))[0], 240)

    def test_cache_write_survives_transient_replace_failure(self) -> None:
        """Transient Windows sharing violations are retried instead of losing the answer."""
        real_replace = os.replace
        calls: list[str] = []

        def flaky_replace(source: Any, target: Any) -> None:
            calls.append(str(target))
            if len(calls) <= 2:
                raise PermissionError(13, "Access is denied", str(target))
            real_replace(source, target)

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            image_path = root / "photo.jpg"
            cache_path = root / "decider.json"
            Image.new("RGB", (40, 30), "navy").save(image_path)
            cache = decider.DeciderCache.load(cache_path)

            with patch("gallery.decider.os.replace", side_effect=flaky_replace):
                expected = cache.put("sample-1", image_path, sample_response())

            self.assertEqual(len(calls), 3)
            self.assertTrue(cache_path.exists())
            reloaded = decider.DeciderCache.load(cache_path)
            self.assertEqual(reloaded.get("sample-1", image_path), expected)

    def test_api_request_uses_decisions_endpoint_and_bearer_key(self) -> None:
        """The mock request follows the official Decisions API envelope."""
        response_body = json.dumps(sample_response()).encode("utf-8")
        with tempfile.TemporaryDirectory() as temporary:
            image_path = Path(temporary) / "photo.jpg"
            Image.new("RGB", (40, 30), "navy").save(image_path)
            with patch("gallery.decider.urlopen") as urlopen:
                urlopen.return_value.__enter__.return_value.read.return_value = response_body

                result = decider.request_decision(image_path, api_key="test-key")

        request = urlopen.call_args.args[0]
        self.assertEqual(request.full_url, decider.API_URL)
        self.assertEqual(request.get_method(), "POST")
        self.assertEqual(request.get_header("Authorization"), "Bearer test-key")
        self.assertEqual(result["model"], decider.MODEL_ID)

    def test_missing_api_key_fails_before_network_request(self) -> None:
        """No API call is sent when the shared course key is not configured."""
        with tempfile.TemporaryDirectory() as temporary:
            image_path = Path(temporary) / "photo.jpg"
            Image.new("RGB", (40, 30), "navy").save(image_path)
            with patch.dict(os.environ, {"OPENROUTER_API_KEY": ""}):
                with patch("gallery.decider.urlopen") as urlopen:
                    with self.assertRaisesRegex(RuntimeError, "OPENROUTER_API_KEY"):
                        decider.request_decision(image_path)

        urlopen.assert_not_called()

    def test_cache_reuses_only_matching_photo_and_question_contract(self) -> None:
        """Cached raw answers and parsed results load only for the same image bytes."""
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            image_path = root / "photo.jpg"
            cache_path = root / "decider.json"
            Image.new("RGB", (40, 30), "navy").save(image_path)
            cache = decider.DeciderCache.load(cache_path)
            expected = cache.put("sample-1", image_path, sample_response())

            reloaded = decider.DeciderCache.load(cache_path)
            cached = reloaded.get("sample-1", image_path)

            self.assertEqual(cached, expected)
            self.assertIsNone(reloaded.get("unknown", image_path))
            self.assertEqual(reloaded.results["sample-1"]["raw_response"], sample_response())

            Image.new("RGB", (40, 30), "orange").save(image_path)
            self.assertIsNone(reloaded.get("sample-1", image_path))

    def test_invalid_response_is_not_cached(self) -> None:
        """A malformed answer raises instead of persisting an empty-tag success."""
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            image_path = root / "photo.jpg"
            cache_path = root / "decider.json"
            Image.new("RGB", (40, 30), "navy").save(image_path)
            cache = decider.DeciderCache.load(cache_path)
            response = sample_response()
            answers = response["answers"]
            assert isinstance(answers, dict)
            answers.pop("animals")

            with self.assertRaisesRegex(ValueError, "animals"):
                cache.put("sample-1", image_path, response)

            self.assertFalse(cache_path.exists())


class BatchTests(unittest.TestCase):
    """Verify the concurrent batch helper without contacting OpenRouter."""

    @staticmethod
    def _photos(root: Path, count: int) -> list[Any]:
        photos = []
        for index in range(count):
            image_path = root / f"photo-{index}.jpg"
            Image.new("RGB", (8, 6), "navy").save(image_path)
            photos.append(SimpleNamespace(photo_id=f"photo-{index}", path=image_path))
        return photos

    def test_batch_reuses_cache_and_sends_one_request_per_new_photo(self) -> None:
        """A cached photo is skipped and every other photo gets exactly one request."""
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            photos = self._photos(root, 3)
            cache = decider.DeciderCache.load(root / "decider.json")
            cache.put(photos[0].photo_id, photos[0].path, sample_response())
            requested: list[str] = []

            def fake_request(image_path, api_key=None, timeout=90.0):
                requested.append(Path(image_path).name)
                return sample_response()

            with patch.object(decider, "request_decision", fake_request):
                outcome = decider.assess_photos(
                    photos,
                    cache,
                    api_key="test-key",
                    max_workers=2,
                )

            self.assertEqual(outcome.total, 3)
            self.assertEqual(outcome.cached, 1)
            self.assertEqual(outcome.saved, 2)
            self.assertEqual(outcome.requests_sent, 2)
            self.assertTrue(outcome.ok)
            self.assertCountEqual(requested, ["photo-1.jpg", "photo-2.jpg"])
            self.assertEqual(len(cache.results), 3)
            reloaded = decider.DeciderCache.load(root / "decider.json")
            self.assertEqual(len(reloaded.results), 3)

    def test_batch_failure_does_not_stop_other_photos(self) -> None:
        """One failing photo is reported while the rest are still cached."""
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            photos = self._photos(root, 3)
            cache = decider.DeciderCache.load(root / "decider.json")

            def fake_request(image_path, api_key=None, timeout=90.0):
                if Path(image_path).name == "photo-1.jpg":
                    raise RuntimeError("boom")
                return sample_response()

            with patch.object(decider, "request_decision", fake_request):
                outcome = decider.assess_photos(photos, cache, api_key="test-key", max_workers=3)

            self.assertEqual(outcome.saved, 2)
            self.assertEqual([photo_id for photo_id, _ in outcome.failed], ["photo-1"])
            self.assertIn("boom", outcome.failed[0][1])
            self.assertFalse(outcome.ok)
            self.assertEqual(sorted(cache.results), ["photo-0", "photo-2"])

    def test_batch_retries_rate_limit_then_succeeds(self) -> None:
        """HTTP 429 is retried with exponential backoff before the photo is abandoned."""
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            photos = self._photos(root, 1)
            cache = decider.DeciderCache.load(root / "decider.json")
            attempts: list[int] = []
            delays: list[float] = []

            def fake_request(image_path, api_key=None, timeout=90.0):
                attempts.append(1)
                if len(attempts) < 3:
                    raise decider.DeciderAPIError("rate limited", status_code=429)
                return sample_response()

            with patch.object(decider, "request_decision", fake_request):
                outcome = decider.assess_photos(
                    photos,
                    cache,
                    api_key="test-key",
                    max_attempts=3,
                    retry_backoff=2.0,
                    sleep=delays.append,
                )

            self.assertEqual(outcome.saved, 1)
            self.assertTrue(outcome.ok)
            self.assertEqual(len(attempts), 3)
            self.assertEqual(delays, [2.0, 4.0])

    def test_batch_stops_retrying_on_non_retryable_error(self) -> None:
        """A 400 response is a permanent failure, so it is attempted only once."""
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            photos = self._photos(root, 1)
            cache = decider.DeciderCache.load(root / "decider.json")
            attempts: list[int] = []

            def fake_request(image_path, api_key=None, timeout=90.0):
                attempts.append(1)
                raise decider.DeciderAPIError("bad request", status_code=400)

            with patch.object(decider, "request_decision", fake_request):
                outcome = decider.assess_photos(
                    photos,
                    cache,
                    api_key="test-key",
                    max_attempts=5,
                    sleep=lambda _: None,
                )

            self.assertEqual(len(attempts), 1)
            self.assertEqual(outcome.saved, 0)
            self.assertEqual(len(outcome.failed), 1)
            self.assertEqual(cache.results, {})

    def test_batch_rejects_duplicate_ids_and_missing_key(self) -> None:
        """Duplicated photo IDs and a missing key fail before any request is sent."""
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            photos = self._photos(root, 1)
            cache = decider.DeciderCache.load(root / "decider.json")

            with self.assertRaisesRegex(ValueError, "Duplicate photo ID"):
                decider.assess_photos([photos[0], photos[0]], cache, api_key="test-key")

            with patch.dict(os.environ, {"OPENROUTER_API_KEY": ""}):
                with self.assertRaisesRegex(RuntimeError, "OPENROUTER_API_KEY"):
                    decider.assess_photos(photos, cache, api_key=None)

            self.assertEqual(cache.results, {})

    def test_parallel_writes_keep_the_cache_file_valid(self) -> None:
        """Eight concurrent workers still produce one parseable cache file."""
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            photos = self._photos(root, 8)
            cache = decider.DeciderCache.load(root / "decider.json")

            def fake_request(image_path, api_key=None, timeout=90.0):
                time.sleep(0.01)
                return sample_response()

            with patch.object(decider, "request_decision", fake_request):
                outcome = decider.assess_photos(photos, cache, api_key="test-key", max_workers=8)

            self.assertEqual(outcome.saved, 8)
            self.assertTrue(outcome.ok)
            payload = json.loads((root / "decider.json").read_text(encoding="utf-8"))
            self.assertEqual(payload["schema_version"], decider.CACHE_SCHEMA_VERSION)
            self.assertEqual(len(payload["results"]), 8)

    def test_progress_reports_every_photo_once(self) -> None:
        """Progress events cover cached and new photos exactly once each."""
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            photos = self._photos(root, 3)
            cache = decider.DeciderCache.load(root / "decider.json")
            cache.put(photos[0].photo_id, photos[0].path, sample_response())
            events: list[decider.BatchProgress] = []

            with patch.object(decider, "request_decision", lambda *a, **k: sample_response()):
                decider.assess_photos(
                    photos,
                    cache,
                    api_key="test-key",
                    max_workers=2,
                    progress=events.append,
                )

            self.assertEqual([event.done for event in events], [1, 2, 3])
            self.assertEqual(
                sorted(event.photo_id for event in events),
                ["photo-0", "photo-1", "photo-2"],
            )
            self.assertEqual(events[0].status, "cached")


if __name__ == "__main__":
    unittest.main()
