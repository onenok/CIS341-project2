"""Tests for the Wikimedia Commons image collector."""

from __future__ import annotations

import tempfile
import unittest
from collections import Counter
from contextlib import redirect_stderr
from io import StringIO
from pathlib import Path
from typing import Any
from unittest.mock import patch

from PIL import Image, ImageDraw

from tools import fetch_wikimedia as collector


class FakeSearchApi:
    """Return two paginated Commons search responses with one repeated title."""

    def __init__(self) -> None:
        self.calls: list[dict[str, str]] = []

    def query(self, params: dict[str, str]) -> dict[str, Any]:
        """Return the next page of fake search results."""
        self.calls.append(params)
        if len(self.calls) == 1:
            return {
                "query": {
                    "pages": {
                        "1": {"ns": 6, "title": "File:first.jpg"},
                        "2": {"ns": 6, "title": "File:repeat.jpg"},
                    }
                },
                "continue": {"gsroffset": 50, "continue": "||"},
            }
        return {
            "query": {
                "pages": {
                    "2": {"ns": 6, "title": "File:repeat.jpg"},
                    "3": {"ns": 6, "title": "File:last.jpg"},
                }
            }
        }


class FakeDownloadApi:
    """Copy a local fixture as if it were a downloaded image."""

    def __init__(self, source: Path) -> None:
        """Remember the fixture path."""
        self.source = source

    def download(self, url: str, destination: Path) -> None:
        """Write fixture bytes to the requested staging path."""
        destination.write_bytes(self.source.read_bytes())


class FakeImageMetadataApi:
    """Return one unsupported, one unlicensed, and one licensed image."""

    def query(self, params: dict[str, str]) -> dict[str, Any]:
        """Return imageinfo records for metadata validation."""
        return {
            "query": {
                "pages": {
                    "1": {
                        "ns": 6,
                        "title": "File:animated.gif",
                        "imageinfo": [{"mime": "image/gif"}],
                    },
                    "2": {
                        "ns": 6,
                        "title": "File:missing-license.jpg",
                        "imageinfo": [
                            {"mime": "image/jpeg", "extmetadata": {}}
                        ],
                    },
                    "3": {
                        "ns": 6,
                        "pageid": 3,
                        "title": "File:licensed.jpg",
                        "imageinfo": [
                            {
                                "mime": "image/jpeg",
                                "descriptionurl": "https://commons.wikimedia.org/wiki/File:licensed.jpg",
                                "url": "https://upload.wikimedia.org/licensed.jpg",
                                "thumburl": "https://upload.wikimedia.org/thumb/licensed.jpg",
                                "sha1": "a" * 40,
                                "size": 123,
                                "extmetadata": {
                                    "LicenseShortName": {"value": "CC BY 4.0"},
                                    "LicenseUrl": {
                                        "value": "https://creativecommons.org/licenses/by/4.0/"
                                    },
                                },
                            }
                        ],
                    },
                }
            }
        }


class WikimediaCollectorTests(unittest.TestCase):
    """Exercise deterministic selection and safe image handling."""

    def test_long_api_query_uses_post_instead_of_an_oversized_url(self) -> None:
        """Large metadata parameters are sent in a form body to avoid HTTP 414."""
        api = collector.CommonsApi()
        with patch("tools.fetch_wikimedia.urllib.request.urlopen") as urlopen:
            urlopen.return_value.__enter__.return_value.read.return_value = b'{"query": {}}'

            response = api.query({"action": "query", "titles": "x" * 2000})

        request = urlopen.call_args.args[0]
        self.assertEqual(response, {"query": {}})
        self.assertEqual(request.get_method(), "POST")
        self.assertEqual(request.full_url, collector.API_URL)
        self.assertIsNotNone(request.data)
        self.assertEqual(
            request.get_header("Content-type"),
            "application/x-www-form-urlencoded",
        )

    def test_search_follows_continuation_and_deduplicates_titles(self) -> None:
        """Search paging uses topic terms and retains each Commons file once."""
        api = FakeSearchApi()

        result = collector.search_file_titles(api, collector.TOPICS[0])

        self.assertEqual(
            result,
            ["File:first.jpg", "File:repeat.jpg", "File:last.jpg"],
        )
        self.assertEqual(len(api.calls), 2)
        self.assertEqual(api.calls[0]["generator"], "search")
        self.assertEqual(api.calls[0]["gsrnamespace"], "6")
        self.assertEqual(api.calls[0]["gsrlimit"], "50")
        self.assertIn(collector.TOPICS[0].search_term, api.calls[0]["gsrsearch"])
        self.assertEqual(api.calls[1]["gsroffset"], "50")

    def test_flatten_candidates_deduplicates_across_topics(self) -> None:
        """The global candidate pool contains no repeated page IDs or Commons SHA-1."""
        first_topic, second_topic = collector.TOPICS[:2]

        def candidate(topic: collector.Topic, page_id: int, sha1: str) -> collector.Candidate:
            return collector.Candidate(
                topic=topic,
                page_id=page_id,
                title=f"File:{page_id}.jpg",
                source_url=f"https://commons.wikimedia.org/wiki/File:{page_id}.jpg",
                original_url=f"https://upload.wikimedia.org/{page_id}.jpg",
                mime="image/jpeg",
                size=123,
                commons_sha1=sha1,
                author="",
                license_name="CC BY 4.0",
                license_url="https://creativecommons.org/licenses/by/4.0/",
            )

        result = collector.flatten_candidates(
            {
                first_topic.key: [candidate(first_topic, 1, "a" * 40)],
                second_topic.key: [
                    candidate(second_topic, 2, "a" * 40),
                    candidate(second_topic, 1, "b" * 40),
                    candidate(second_topic, 3, "c" * 40),
                ],
            }
        )

        self.assertEqual({item.page_id for item in result}, {1, 3})

    def test_metadata_skips_are_counted_and_thumbnail_is_retained(self) -> None:
        """Metadata rejects are summarized and accepted files retain a thumbnail URL."""
        skipped: Counter[str] = Counter()

        result = collector.image_metadata(
            FakeImageMetadataApi(),
            ["File:animated.gif", "File:missing-license.jpg", "File:licensed.jpg"],
            skipped,
        )

        self.assertEqual(set(result), {"File:licensed.jpg"})
        self.assertEqual(
            skipped,
            Counter(
                {
                    "不支援 MIME image/gif": 1,
                    "缺少授權名稱或授權網址": 1,
                }
            ),
        )
        self.assertEqual(
            result["File:licensed.jpg"].thumbnail_url,
            "https://upload.wikimedia.org/thumb/licensed.jpg",
        )

    def test_exclusion_file_and_candidate_filter(self) -> None:
        """Exported page IDs exclude candidates while preserving the alternatives."""
        topic = collector.TOPICS[0]
        candidates = [
            collector.Candidate(
                topic=topic,
                page_id=page_id,
                title=f"File:{page_id}.jpg",
                source_url=f"https://commons.wikimedia.org/wiki/File:{page_id}.jpg",
                original_url=f"https://upload.wikimedia.org/{page_id}.jpg",
                mime="image/jpeg",
                size=123,
                commons_sha1=str(page_id) * 40,
                author="",
                license_name="CC BY 4.0",
                license_url="https://creativecommons.org/licenses/by/4.0/",
            )
            for page_id in (101, 202, 303)
        ]
        with tempfile.TemporaryDirectory() as temporary:
            exclusion_path = Path(temporary) / "excluded.txt"
            exclusion_path.write_text("# rejected\n202\n\n", encoding="utf-8")

            excluded_ids = collector.read_excluded_page_ids(exclusion_path)
            filtered = collector.exclude_page_ids(
                {topic.key: candidates},
                excluded_ids,
            )

        self.assertEqual(excluded_ids, {202})
        self.assertEqual([item.page_id for item in filtered[topic.key]], [101, 303])

    def test_preview_report_contains_thumbnail_and_manual_exclusion_controls(self) -> None:
        """The HTML report shows visual candidates without saving image files."""
        topic = collector.TOPICS[0]
        candidate = collector.Candidate(
            topic=topic,
            page_id=123,
            title="File:sample <image>.jpg",
            source_url="https://commons.wikimedia.org/wiki/File:sample.jpg",
            original_url="https://upload.wikimedia.org/sample.jpg",
            mime="image/jpeg",
            size=123,
            commons_sha1="a" * 40,
            author="Photographer",
            license_name="CC BY 4.0",
            license_url="https://creativecommons.org/licenses/by/4.0/",
            thumbnail_url="https://upload.wikimedia.org/thumb/sample.jpg",
        )
        with tempfile.TemporaryDirectory() as temporary:
            report_path = Path(temporary) / "preview.html"

            collector.write_preview_report(
                report_path,
                {topic.key: [candidate]},
                {candidate.page_id},
                1,
                0,
            )

            report = report_path.read_text(encoding="utf-8")

        self.assertIn(candidate.thumbnail_url, report)
        self.assertIn("Page ID 123", report)
        self.assertIn("全域目標 1 張", report)
        self.assertIn("匯出排除 Page ID", report)
        self.assertIn("排除此候選", report)
        self.assertIn("sample &lt;image&gt;.jpg", report)

    def test_identical_bytes_are_marked_exact_duplicate_without_saving(self) -> None:
        """An exact content match is recorded and never copied into the extras root."""
        topic = collector.TOPICS[0]
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            photo_dir = base / "photos"
            extra_dir = base / "extra"
            photo_dir.mkdir()
            existing = photo_dir / "existing.png"
            Image.new("RGB", (40, 40), "navy").save(existing, format="PNG")
            candidate_path = base / "candidate.png"
            candidate_path.write_bytes(existing.read_bytes())
            candidate = collector.Candidate(
                topic=topic,
                page_id=123,
                title="File:identical.png",
                source_url="https://commons.wikimedia.org/wiki/File:identical.png",
                original_url="https://upload.wikimedia.org/example.png",
                mime="image/png",
                size=candidate_path.stat().st_size,
                commons_sha1=collector.hash_image(candidate_path).sha1,
                author="",
                license_name="CC BY-SA 4.0",
                license_url="https://creativecommons.org/licenses/by-sa/4.0/",
            )
            local = [collector.LocalImage(existing, collector.hash_image(existing))]
            manifest = base / "sources.csv"

            result = collector.download_selected(
                FakeDownloadApi(candidate_path),
                [candidate],
                1,
                (topic,),
                [],
                local,
                extra_dir=extra_dir,
                manifest_path=manifest,
            )

            self.assertEqual(result["exact_duplicate"], 1)
            self.assertFalse((extra_dir / "wikimedia-123.png").exists())
            rows = collector.read_manifest(manifest)
            self.assertEqual(rows[0]["status"], "exact_duplicate")

    def test_near_duplicate_is_quarantined_for_manual_review(self) -> None:
        """A similar but byte-different image is not added to the gallery root."""
        topic = collector.TOPICS[0]
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            photo_dir = base / "photos"
            extra_dir = base / "extra"
            photo_dir.mkdir()
            existing = photo_dir / "existing.png"
            original = Image.new("RGB", (128, 128), "white")
            drawing = ImageDraw.Draw(original)
            drawing.rectangle((30, 30, 90, 90), fill="black")
            original.save(existing, format="PNG")

            variant = Image.open(existing).copy()
            variant.putpixel((0, 0), (0, 0, 0))
            candidate_path = base / "candidate.png"
            variant.save(candidate_path, format="PNG")
            existing_hashes = collector.hash_image(existing)
            candidate_hashes = collector.hash_image(candidate_path)
            self.assertNotEqual(existing_hashes.sha256, candidate_hashes.sha256)
            self.assertLessEqual(
                collector.hamming_distance(existing_hashes.phash, candidate_hashes.phash),
                collector.PHASH_THRESHOLD,
            )

            candidate = collector.Candidate(
                topic=topic,
                page_id=789,
                title="File:near-duplicate.png",
                source_url="https://commons.wikimedia.org/wiki/File:near-duplicate.png",
                original_url="https://upload.wikimedia.org/example.png",
                mime="image/png",
                size=candidate_path.stat().st_size,
                commons_sha1=candidate_hashes.sha1,
                author="",
                license_name="CC BY-SA 4.0",
                license_url="https://creativecommons.org/licenses/by-sa/4.0/",
            )
            result = collector.download_selected(
                FakeDownloadApi(candidate_path),
                [candidate],
                1,
                (topic,),
                [],
                [collector.LocalImage(existing, existing_hashes)],
                extra_dir=extra_dir,
                manifest_path=base / "sources.csv",
            )

            self.assertEqual(result["review"], 1)
            self.assertFalse((extra_dir / "wikimedia-789.png").exists())
            self.assertTrue((extra_dir / "review" / "wikimedia-789.png").is_file())
            self.assertEqual(collector.read_manifest(base / "sources.csv")[0]["status"], "review")

    def test_moving_review_image_to_root_records_approval(self) -> None:
        """A manual move from review into the scanned root counts as approval."""
        with tempfile.TemporaryDirectory() as temporary:
            extra_dir = Path(temporary) / "extra"
            review_dir = extra_dir / "review"
            review_dir.mkdir(parents=True)
            review_file = review_dir / "wikimedia-55.jpg"
            review_file.write_bytes(b"fixture")
            root_file = extra_dir / review_file.name
            review_file.replace(root_file)
            row = {
                "status": "review",
                "file_path": review_file.as_posix(),
                "page_id": "55",
            }

            result = collector.reconcile_manifest([row], extra_dir)

            self.assertEqual(result[0]["status"], "accepted")
            self.assertEqual(result[0]["file_path"], root_file.as_posix())

    def test_checksum_mismatch_is_rejected_and_can_be_retried(self) -> None:
        """A downloaded file with an unexpected Commons SHA-1 is not installed."""
        topic = collector.TOPICS[0]
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            extra_dir = base / "extra"
            source = base / "candidate.png"
            Image.new("RGB", (40, 40), "orange").save(source, format="PNG")
            candidate = collector.Candidate(
                topic=topic,
                page_id=456,
                title="File:checksum-mismatch.png",
                source_url="https://commons.wikimedia.org/wiki/File:checksum-mismatch.png",
                original_url="https://upload.wikimedia.org/example.png",
                mime="image/png",
                size=source.stat().st_size,
                commons_sha1="0" * 40,
                author="",
                license_name="CC BY-SA 4.0",
                license_url="https://creativecommons.org/licenses/by-sa/4.0/",
            )
            manifest = base / "sources.csv"

            with redirect_stderr(StringIO()):
                result = collector.download_selected(
                    FakeDownloadApi(source),
                    [candidate],
                    1,
                    (topic,),
                    [],
                    [],
                    extra_dir=extra_dir,
                    manifest_path=manifest,
                )

            rows = collector.read_manifest(manifest)
            self.assertEqual(result["rejected"], 1)
            self.assertEqual(rows[0]["status"], "download_error")
            self.assertEqual(collector._manifest_page_ids(rows), set())
            self.assertFalse((extra_dir / "wikimedia-456.png").exists())


if __name__ == "__main__":
    unittest.main()
