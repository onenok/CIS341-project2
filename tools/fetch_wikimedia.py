"""Collect diverse, attributable images from Wikimedia Commons categories.

Usage
-----
    python tools/fetch_wikimedia.py --count 50
    python tools/fetch_wikimedia.py --count 1 --topic nature:animals
    python tools/fetch_wikimedia.py --count 50 --download

Preview is the default. Downloads are written only when ``--download`` is set.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import html
import json
import random
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Protocol
from urllib.parse import urlparse

import numpy as np
from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parents[1]
PHOTO_DIR = ROOT / "data" / "photos"
EXTRA_DIR = ROOT / "data" / "extra"
MANIFEST_PATH = EXTRA_DIR / "sources.csv"
API_URL = "https://commons.wikimedia.org/w/api.php"
USER_AGENT = (
    "CIS341Project2WikimediaFetcher/1.0 "
    "(https://github.com/onenok/CIS341-project2)"
)
SUPPORTED_MIME_SUFFIXES = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
}
SEARCH_PAGE_SIZE = 50
SEARCH_PAGES_PER_TOPIC = 2
MAX_GET_QUERY_LENGTH = 1800
MAX_DOWNLOAD_BYTES = 50 * 1024 * 1024
PHASH_THRESHOLD = 6
MANIFEST_FIELDS = [
    "photo_id",
    "page_id",
    "topic_key",
    "topic_label",
    "commons_title",
    "source_url",
    "original_url",
    "author",
    "license_name",
    "license_url",
    "sha256",
    "commons_sha1",
    "phash",
    "file_path",
    "status",
    "matched_file",
    "retrieved_at",
]


@dataclass(frozen=True)
class Topic:
    """A user-approved subject and its Commons search term."""

    key: str
    group: str
    label: str
    search_term: str


@dataclass(frozen=True)
class Candidate:
    """An eligible Commons file and its attribution metadata."""

    topic: Topic
    page_id: int
    title: str
    source_url: str
    original_url: str
    mime: str
    size: int
    commons_sha1: str
    author: str
    license_name: str
    license_url: str
    thumbnail_url: str = ""


@dataclass(frozen=True)
class ImageMetadata:
    """Attribution and file metadata fetched for a Commons file page."""

    page_id: int
    title: str
    source_url: str
    original_url: str
    mime: str
    size: int
    commons_sha1: str
    author: str
    license_name: str
    license_url: str
    thumbnail_url: str = ""


@dataclass(frozen=True)
class ImageHashes:
    """Content and perceptual hashes for a validated image."""

    sha256: str
    sha1: str
    phash: int


@dataclass(frozen=True)
class LocalImage:
    """A hashed local image used for duplicate checks."""

    path: Path
    hashes: ImageHashes


class CommonsQuery(Protocol):
    """The query capability used by candidate discovery."""

    def query(self, params: dict[str, str]) -> dict[str, Any]:
        """Issue one read-only query and return the decoded API response."""
        ...


class ImageDownloader(Protocol):
    """The download capability used by the image collection stage."""

    def download(self, url: str, destination: Path) -> None:
        """Download a candidate image to the provided staging path."""
        ...


TOPICS = (
    Topic("nature:animals", "自然", "動物界", "Animals"),
    Topic("nature:landscapes", "自然", "風景", "Landscapes"),
    Topic("nature:marine-life", "自然", "海洋生物", "Marine life"),
    Topic("nature:fossils", "自然", "化石", "Fossils"),
    Topic("nature:weather", "自然", "天氣", "Weather"),
    Topic("nature:plants", "自然", "植物界", "Plants"),
    Topic("society:places", "社會與文化", "地點", "Places"),
    Topic("society:history", "社會與文化", "歷史", "History"),
    Topic("society:flags", "社會與文化", "旗幟", "Flags"),
    Topic("society:people", "社會與文化", "人物", "People"),
    Topic("society:food", "社會與文化", "食物", "Food"),
    Topic("society:events", "社會與文化", "事件", "Events"),
    Topic("society:sports", "社會與文化", "體育", "Sports"),
    Topic("society:literature", "社會與文化", "文學", "Literature"),
    Topic("society:objects", "社會與文化", "物體", "Objects"),
    Topic("society:faith", "社會與文化", "信仰", "Religion"),
    Topic("society:art", "社會與文化", "藝術", "Art"),
    Topic("society:music", "社會與文化", "音樂", "Music"),
    Topic("society:entertainment", "社會與文化", "娛樂", "Entertainment"),
    Topic("society:languages", "社會與文化", "語言", "Languages"),
    Topic("society:politics", "社會與文化", "政治", "Politics"),
    Topic("science:earth-sciences", "科學", "地球科學", "Earth sciences"),
    Topic("science:chemistry", "科學", "化學", "Chemistry"),
    Topic("science:technology", "科學", "技術", "Technology"),
    Topic("science:biology", "科學", "生物學", "Biology"),
    Topic("science:mathematics", "科學", "數學", "Mathematics"),
    Topic("science:astronomy", "科學", "天文學", "Astronomy"),
    Topic("science:physics", "科學", "物理學", "Physics"),
    Topic("science:medicine", "科學", "醫學", "Medicine"),
    Topic("engineering:geophysics", "工程", "地球物理", "Geophysics"),
    Topic("engineering:electricity", "工程", "電氣", "Electricity"),
    Topic("engineering:processes", "工程", "過程", "Processes"),
    Topic("engineering:chemical-processes", "工程", "化學", "Chemical processes"),
    Topic("engineering:environment", "工程", "環境", "Environment"),
    Topic(
        "engineering:mechanical",
        "工程",
        "機械",
        "Mechanical engineering",
    ),
    Topic("engineering:architecture", "工程", "建築", "Architecture"),
    Topic("engineering:civil", "工程", "土木", "Civil engineering"),
)


class ApiError(RuntimeError):
    """Raised when Wikimedia Commons returns an unusable API response."""


class _TextExtractor(HTMLParser):
    """Extract plain text from HTML-formatted Commons metadata."""

    def __init__(self) -> None:
        """Initialize the HTML text collector."""
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []

    def handle_data(self, data: str) -> None:
        """Collect a text node."""
        self.parts.append(data)


class CommonsApi:
    """Make sequential, retry-aware requests to the Wikimedia Commons API."""

    def __init__(self, timeout: float = 30.0) -> None:
        """Initialize the API client.

        Parameters
        ----------
        timeout:
            Per-request timeout in seconds.
        """
        self.timeout = timeout
        self._last_request = 0.0

    def query(self, params: dict[str, str]) -> dict[str, Any]:
        """Issue one read-only API request and return its JSON object."""
        request_params = {"format": "json", **params}
        encoded_params = urllib.parse.urlencode(request_params)
        if len(encoded_params) > MAX_GET_QUERY_LENGTH:
            request = urllib.request.Request(
                API_URL,
                data=encoded_params.encode("utf-8"),
                headers={
                    "Content-Type": "application/x-www-form-urlencoded",
                    "User-Agent": USER_AGENT,
                },
            )
        else:
            url = f"{API_URL}?{encoded_params}"
            request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})

        for attempt in range(4):
            wait = 0.2 - (time.monotonic() - self._last_request)
            if wait > 0:
                time.sleep(wait)
            self._last_request = time.monotonic()
            try:
                with urllib.request.urlopen(request, timeout=self.timeout) as response:
                    payload = json.loads(response.read().decode("utf-8"))
                if "error" in payload:
                    raise ApiError(f"Wikimedia API error: {payload['error']}")
                return payload
            except urllib.error.HTTPError as error:
                if error.code != 429 and error.code < 500:
                    raise ApiError(f"Wikimedia API returned HTTP {error.code}") from error
                if attempt == 3:
                    raise ApiError(
                        f"Wikimedia API remained unavailable after retries "
                        f"(HTTP {error.code})"
                    ) from error
                time.sleep(min(2**attempt, 8))
            except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as error:
                if attempt == 3:
                    raise ApiError(f"Wikimedia API request failed: {error}") from error
                time.sleep(min(2**attempt, 8))
        raise ApiError("Wikimedia API request exhausted retries")

    def download(self, url: str, destination: Path) -> None:
        """Stream a Commons image to a temporary file with a size ceiling."""
        parsed = urlparse(url)
        if parsed.scheme != "https" or parsed.hostname != "upload.wikimedia.org":
            raise ApiError(f"Refusing unexpected image host: {parsed.hostname or url}")

        request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                content_type = response.headers.get_content_type()
                if not content_type.startswith("image/"):
                    raise ApiError(f"Expected image content, received {content_type}")
                total = 0
                with destination.open("wb") as output:
                    while chunk := response.read(1024 * 256):
                        total += len(chunk)
                        if total > MAX_DOWNLOAD_BYTES:
                            raise ApiError(
                                f"Image exceeds {MAX_DOWNLOAD_BYTES // (1024 * 1024)} MiB"
                            )
                        output.write(chunk)
        except (urllib.error.URLError, TimeoutError) as error:
            raise ApiError(f"Image download failed: {error}") from error


def _plain_text(value: Any) -> str:
    """Convert a Commons extmetadata value into normalized plain text."""
    if not isinstance(value, dict):
        return ""
    raw = value.get("value", "")
    if not isinstance(raw, str):
        return ""
    parser = _TextExtractor()
    parser.feed(raw)
    return " ".join(html.unescape(" ".join(parser.parts)).split())


def search_file_titles(api: CommonsQuery, topic: Topic) -> list[str]:
    """Search Commons for file titles, following a bounded number of result pages."""
    titles: list[str] = []
    seen_titles: set[str] = set()
    continuation: dict[str, str] = {}
    for _ in range(SEARCH_PAGES_PER_TOPIC):
        response = api.query(
            {
                "action": "query",
                "generator": "search",
                "gsrsearch": f"filetype:bitmap {topic.search_term}",
                "gsrnamespace": "6",
                "gsrlimit": str(SEARCH_PAGE_SIZE),
                **continuation,
            }
        )
        if response.get("warnings"):
            raise ApiError(f"Commons search warning: {response['warnings']}")
        pages = response.get("query", {}).get("pages", {})
        for page in pages.values():
            title = page.get("title")
            if title and title not in seen_titles:
                titles.append(title)
                seen_titles.add(title)
        next_page = response.get("continue", {})
        if not next_page:
            break
        continuation = {str(key): str(value) for key, value in next_page.items()}
    return titles


def image_metadata(
    api: CommonsQuery,
    titles: list[str],
    skipped: Counter[str] | None = None,
) -> dict[str, ImageMetadata]:
    """Fetch and validate metadata for file pages in batches."""
    results: dict[str, ImageMetadata] = {}
    for offset in range(0, len(titles), 40):
        batch = titles[offset : offset + 40]
        response = api.query(
            {
                "action": "query",
                "prop": "imageinfo",
                "titles": "|".join(batch),
                "iiprop": "url|thumburl|mime|size|sha1|extmetadata",
                "iiurlwidth": "360",
            }
        )
        for page in response.get("query", {}).get("pages", {}).values():
            imageinfo = page.get("imageinfo", [])
            if page.get("ns") != 6 or not imageinfo:
                continue
            info = imageinfo[0]
            mime = info.get("mime", "")
            if mime not in SUPPORTED_MIME_SUFFIXES:
                if skipped is not None:
                    skipped[f"不支援 MIME {mime or '(missing)'}"] += 1
                continue
            extmetadata = info.get("extmetadata", {})
            license_name = _plain_text(extmetadata.get("LicenseShortName"))
            license_url = _plain_text(extmetadata.get("LicenseUrl"))
            if not license_name or not license_url:
                if skipped is not None:
                    skipped["缺少授權名稱或授權網址"] += 1
                continue
            page_id = page.get("pageid")
            source_url = info.get("descriptionurl")
            original_url = info.get("url")
            sha1 = info.get("sha1")
            if not page_id or not source_url or not original_url or not sha1:
                if skipped is not None:
                    skipped["Commons 回應缺少必要檔案資訊"] += 1
                continue
            results[page["title"]] = ImageMetadata(
                page_id=int(page_id),
                title=page["title"],
                source_url=source_url,
                original_url=original_url,
                mime=mime,
                size=int(info.get("size", 0)),
                commons_sha1=sha1,
                author=_plain_text(extmetadata.get("Artist")),
                license_name=license_name,
                license_url=license_url,
                thumbnail_url=info.get("thumburl") or "",
            )
    return results


def candidates_by_topic(
    api: CommonsQuery,
    topics: tuple[Topic, ...],
    skipped: Counter[str] | None = None,
) -> dict[str, list[Candidate]]:
    """Collect licensed candidates from each topic's Commons search results."""
    file_titles: dict[str, list[str]] = {}
    all_titles: set[str] = set()
    for topic in topics:
        titles = search_file_titles(api, topic)
        file_titles[topic.key] = titles
        all_titles.update(titles)

    metadata = image_metadata(api, sorted(all_titles), skipped)
    result: dict[str, list[Candidate]] = {}
    for index, topic in enumerate(topics):
        candidates = [
            Candidate(
                topic=topic,
                page_id=metadata[title].page_id,
                title=metadata[title].title,
                source_url=metadata[title].source_url,
                original_url=metadata[title].original_url,
                mime=metadata[title].mime,
                size=metadata[title].size,
                commons_sha1=metadata[title].commons_sha1,
                author=metadata[title].author,
                license_name=metadata[title].license_name,
                license_url=metadata[title].license_url,
                thumbnail_url=metadata[title].thumbnail_url,
            )
            for title in file_titles.get(topic.key, [])
            if title in metadata
        ]
        random.Random(341 + index).shuffle(candidates)
        result[topic.key] = candidates
    return result


def flatten_candidates(
    candidates_by_topic: dict[str, list[Candidate]],
) -> list[Candidate]:
    """Merge topic results into one shuffled pool without duplicate files."""
    candidates = [
        candidate
        for topic in TOPICS
        for candidate in candidates_by_topic.get(topic.key, [])
    ]
    unique: list[Candidate] = []
    seen_page_ids: set[int] = set()
    seen_sha1: set[str] = set()
    for candidate in candidates:
        if candidate.page_id in seen_page_ids or candidate.commons_sha1 in seen_sha1:
            continue
        unique.append(candidate)
        seen_page_ids.add(candidate.page_id)
        seen_sha1.add(candidate.commons_sha1)
    random.Random(341).shuffle(unique)
    return unique


def _dct_matrix(size: int) -> np.ndarray:
    """Create an orthonormal DCT-II transform matrix."""
    positions = np.arange(size)
    frequencies = np.arange(size)[:, None]
    matrix = np.cos(np.pi * (2 * positions + 1) * frequencies / (2 * size))
    matrix[0] *= np.sqrt(1 / size)
    matrix[1:] *= np.sqrt(2 / size)
    return matrix


_DCT_32 = _dct_matrix(32)


def hash_image(path: Path, expected_mime: str | None = None) -> ImageHashes:
    """Validate an image and compute SHA-256, SHA-1, and a 64-bit perceptual hash."""
    sha256 = hashlib.sha256()
    sha1 = hashlib.sha1()
    with path.open("rb") as image_file:
        while chunk := image_file.read(1024 * 1024):
            sha256.update(chunk)
            sha1.update(chunk)

    try:
        with Image.open(path) as image:
            actual_mime = Image.MIME.get(image.format or "")
            if actual_mime not in SUPPORTED_MIME_SUFFIXES:
                raise ValueError(f"unsupported image format {image.format}: {path}")
            if expected_mime and actual_mime != expected_mime:
                raise ValueError(
                    f"download MIME mismatch: expected {expected_mime}, got {actual_mime}"
                )
            if getattr(image, "n_frames", 1) != 1:
                raise ValueError(f"animated image is not supported: {path}")
            if image.width * image.height > 100_000_000:
                raise ValueError(f"image dimensions are too large: {path}")
            pixels = np.asarray(
                ImageOps.exif_transpose(image)
                .convert("L")
                .resize((32, 32), Image.Resampling.LANCZOS),
                dtype=np.float64,
            )
    except (OSError, Image.DecompressionBombError) as error:
        raise ValueError(f"cannot decode image {path}: {error}") from error

    transformed = _DCT_32 @ pixels @ _DCT_32.T
    low_frequencies = transformed[:8, :8].flatten()
    median = float(np.median(low_frequencies[1:]))
    perceptual_hash = 0
    for value in low_frequencies:
        perceptual_hash = (perceptual_hash << 1) | int(value >= median)
    return ImageHashes(sha256.hexdigest(), sha1.hexdigest(), perceptual_hash)


def hamming_distance(left: int, right: int) -> int:
    """Return the number of differing bits between two perceptual hashes."""
    return (left ^ right).bit_count()


def local_images(extra_dir: Path = EXTRA_DIR, photo_dir: Path = PHOTO_DIR) -> list[LocalImage]:
    """Hash supported local gallery images for exact and perceptual comparisons."""
    paths: set[Path] = set()
    for folder, recursive in ((photo_dir, False), (extra_dir, True)):
        if not folder.exists():
            continue
        iterator = folder.rglob("*") if recursive else folder.iterdir()
        paths.update(
            path
            for path in iterator
            if path.is_file() and path.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp"}
        )

    images: list[LocalImage] = []
    for path in sorted(paths):
        try:
            images.append(LocalImage(path, hash_image(path)))
        except ValueError as error:
            raise RuntimeError(f"cannot safely compare existing image: {error}") from error
    return images


def read_manifest(path: Path = MANIFEST_PATH) -> list[dict[str, str]]:
    """Read the Commons source manifest, rejecting incompatible schemas."""
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8-sig", newline="") as source:
        reader = csv.DictReader(source)
        if reader.fieldnames != MANIFEST_FIELDS:
            raise RuntimeError(f"unexpected source manifest columns: {reader.fieldnames}")
        return [dict(row) for row in reader]


def reconcile_manifest(rows: list[dict[str, str]], extra_dir: Path) -> list[dict[str, str]]:
    """Recognize user approvals by moves from the review folder to the gallery root."""
    reconciled: list[dict[str, str]] = []
    for original in rows:
        row = dict(original)
        if row.get("status") not in {"accepted", "review"}:
            reconciled.append(row)
            continue
        filename = Path(row.get("file_path", "")).name
        root_path = extra_dir / filename
        review_path = extra_dir / "review" / filename
        if root_path.is_file():
            row["status"] = "accepted"
            row["file_path"] = _path_text(root_path)
        elif review_path.is_file():
            row["status"] = "review"
            row["file_path"] = _path_text(review_path)
        else:
            row["status"] = "rejected"
            row["file_path"] = ""
        reconciled.append(row)
    return reconciled


def write_manifest(rows: list[dict[str, str]], path: Path = MANIFEST_PATH) -> None:
    """Atomically save manifest rows with a stable column order."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".csv.tmp")
    try:
        with temporary.open("w", encoding="utf-8", newline="") as output:
            writer = csv.DictWriter(output, fieldnames=MANIFEST_FIELDS)
            writer.writeheader()
            writer.writerows(rows)
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def _row_for(
    candidate: Candidate,
    *,
    status: str,
    file_path: Path | None = None,
    hashes: ImageHashes | None = None,
    matched_file: str = "",
) -> dict[str, str]:
    """Build one source-manifest row."""
    return {
        "photo_id": f"wikimedia-{candidate.page_id}",
        "page_id": str(candidate.page_id),
        "topic_key": candidate.topic.key,
        "topic_label": candidate.topic.label,
        "commons_title": candidate.title,
        "source_url": candidate.source_url,
        "original_url": candidate.original_url,
        "author": candidate.author,
        "license_name": candidate.license_name,
        "license_url": candidate.license_url,
        "sha256": hashes.sha256 if hashes else "",
        "commons_sha1": candidate.commons_sha1,
        "phash": f"{hashes.phash:016x}" if hashes else "",
        "file_path": _path_text(file_path) if file_path else "",
        "status": status,
        "matched_file": matched_file,
        "retrieved_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }


def _manifest_page_ids(rows: list[dict[str, str]]) -> set[int]:
    """Return all page IDs already represented in the manifest."""
    result: set[int] = set()
    for row in rows:
        if row.get("status") == "download_error":
            continue
        try:
            result.add(int(row["page_id"]))
        except (KeyError, ValueError):
            continue
    return result


def _existing_counts(
    rows: list[dict[str, str]], topics: tuple[Topic, ...]
) -> dict[str, int]:
    """Count accepted manifest images for selected topics."""
    selected = {topic.key for topic in topics}
    counts = {topic.key: 0 for topic in topics}
    for row in rows:
        key = row.get("topic_key", "")
        if key in selected and row.get("status") == "accepted":
            counts[key] += 1
    return counts


def _path_text(path: Path) -> str:
    """Return a repo-relative path where possible, or an absolute test path."""
    try:
        return path.relative_to(ROOT).as_posix()
    except ValueError:
        return path.as_posix()


def _metadata_row(
    candidate: Candidate,
    status: str,
    *,
    matched_file: str = "",
) -> dict[str, str]:
    """Create a no-file row for a skipped candidate."""
    return _row_for(candidate, status=status, matched_file=matched_file)


def read_excluded_page_ids(path: Path | None) -> set[int]:
    """Read Commons page IDs exported from an HTML preview report."""
    if path is None:
        return set()
    excluded: set[int] = set()
    for line_number, raw_line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        value = raw_line.strip()
        if not value or value.startswith("#"):
            continue
        try:
            excluded.add(int(value))
        except ValueError as error:
            raise ValueError(f"{path}:{line_number}: expected a numeric page ID") from error
    return excluded


def exclude_page_ids(
    candidates: dict[str, list[Candidate]],
    excluded_ids: set[int],
) -> dict[str, list[Candidate]]:
    """Remove manually rejected Commons page IDs while preserving candidate order."""
    if not excluded_ids:
        return candidates
    return {
        topic_key: [
            candidate
            for candidate in topic_candidates
            if candidate.page_id not in excluded_ids
        ]
        for topic_key, topic_candidates in candidates.items()
    }


def write_preview_report(
    path: Path,
    report_candidates: dict[str, list[Candidate]],
    selected_ids: set[int],
    target_count: int,
    existing_count: int,
) -> None:
    """Write a local contact sheet using thumbnail URLs hosted by Commons."""
    cards: list[str] = []
    for topic in TOPICS:
        items = report_candidates.get(topic.key, [])
        if not items:
            cards.append(
                f'<section><h2>{html.escape(topic.group)} / '
                f'{html.escape(topic.label)}</h2><p>沒有可預覽候選。</p></section>'
            )
            continue
        item_cards = []
        for candidate in items:
            page_id = candidate.page_id
            status = "預設會選用" if page_id in selected_ids else "替補候選"
            thumbnail = (
                f'<img src="{html.escape(candidate.thumbnail_url, quote=True)}" '
                f'alt="{html.escape(candidate.title, quote=True)}" loading="lazy">'
                if candidate.thumbnail_url
                else "<p>Commons 未提供縮圖；請開啟檔案頁檢視。</p>"
            )
            item_cards.append(
                '<article class="card">'
                f"{thumbnail}"
                f'<p class="status">{status} · Page ID {page_id}</p>'
                f"<h3>{html.escape(candidate.title.removeprefix('File:'))}</h3>"
                f"<p>{html.escape(candidate.author or '作者未列明')}</p>"
                f'<p><a href="{html.escape(candidate.source_url, quote=True)}" '
                'target="_blank" rel="noopener">Commons 檔案頁</a></p>'
                f'<p><a href="{html.escape(candidate.license_url, quote=True)}" '
                'target="_blank" rel="noopener">'
                f"{html.escape(candidate.license_name)}</a></p>"
                f'<label><input class="exclude" type="checkbox" value="{page_id}">'
                " 排除此候選</label>"
                "</article>"
            )
        cards.append(
            f"<section><h2>{html.escape(topic.group)} / "
            f"{html.escape(topic.label)} "
            f"<small>顯示 {len(items)} 個候選</small>"
            "</h2><div class=\"grid\">"
            + "".join(item_cards)
            + "</div></section>"
        )

    document = """<!doctype html>
<html lang="zh-Hant">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Wikimedia 候選圖片審核</title>
<style>
body{font-family:Segoe UI,sans-serif;margin:2rem;background:#f5f6f8;color:#222}
header{position:sticky;top:0;background:#fff;padding:1rem;border:1px solid #ddd;z-index:2}
section{margin:2rem 0}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(230px,1fr));gap:1rem}
.card{background:#fff;border:1px solid #ddd;border-radius:8px;padding:1rem;
overflow-wrap:anywhere}
.card img{width:100%;height:180px;object-fit:contain;background:#eee}.card h3{font-size:1rem}
.status{font-weight:600;color:#174ea6}small{font-weight:400;margin-left:.5rem}
</style>
</head>
<body>
<header>
<h1>Wikimedia 候選圖片審核</h1>
<p>縮圖由 Wikimedia Commons 提供；此報告不會把圖片下載到專案。</p>
<p>@@GLOBAL_SUMMARY@@</p>
<p>查看主題與圖片是否相符。勾選不合適的候選，再匯出排除清單。</p>
<button id="export">匯出排除 Page ID</button>
</header>
"""
    global_summary = (
        f"全域目標 {target_count} 張；目前正式收錄 {existing_count} 張。"
        "各主題只作分類參考，不設收集配額。"
    )
    document = document.replace("@@GLOBAL_SUMMARY@@", html.escape(global_summary))
    script = """<script>
document.getElementById("export").addEventListener("click", () => {
  const ids = [...document.querySelectorAll(".exclude:checked")].map((item) => item.value);
  const blob = new Blob([ids.join("\\n") + (ids.length ? "\\n" : "")], {type: "text/plain"});
  const link = document.createElement("a");
  link.href = URL.createObjectURL(blob);
  link.download = "wikimedia-excluded-page-ids.txt";
  link.click();
  URL.revokeObjectURL(link.href);
});
</script>
"""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(document + "".join(cards) + script + "</body></html>", encoding="utf-8")


def preview(
    candidates: list[Candidate],
    target_count: int,
    topics: tuple[Topic, ...],
    rows: list[dict[str, str]],
    local: list[LocalImage],
    *,
    report_path: Path | None = None,
    skipped: Counter[str] | None = None,
) -> None:
    """Print a read-only candidate preview."""
    existing_count = sum(_existing_counts(rows, topics).values())
    needed = max(0, target_count - existing_count)
    known_ids = _manifest_page_ids(rows)
    local_sha1 = {image.hashes.sha1 for image in local}
    options: list[Candidate] = []
    likely_duplicates = 0
    print("預覽模式：不會下載圖片。")
    print("近似重複只能在下載暫存檔後檢查；此預覽不會識別所有重複。")

    for candidate in candidates:
        if candidate.page_id in known_ids:
            continue
        if candidate.commons_sha1 in local_sha1:
            likely_duplicates += 1
            continue
        options.append(candidate)

    selected = options[:needed]
    selected_ids = {candidate.page_id for candidate in selected}
    report_limit = needed + max(50, min(needed, 250))
    report_candidates: dict[str, list[Candidate]] = {}
    for candidate in options[:report_limit]:
        report_candidates.setdefault(candidate.topic.key, []).append(candidate)

    print(
        f"全域目標 {target_count} 張、正式收錄 {existing_count} 張、"
        f"尚缺 {needed} 張、可用候選 {len(options)} 張、"
        f"預設選取 {len(selected)} 張、"
        f"可能精確重複 {likely_duplicates} 張。"
    )
    if selected:
        topic_counts = Counter(candidate.topic.label for candidate in selected)
        print(
            "主題分布（僅供觀察、沒有配額）："
            + "、".join(f"{topic} {count}" for topic, count in topic_counts.items())
        )
        for candidate in selected[:10]:
            print(
                f"    {candidate.title} | {candidate.license_name} | "
                f"{candidate.source_url}"
            )
        if len(selected) > 10:
            print(f"    …另有 {len(selected) - 10} 張預設候選。")
    if len(selected) < needed:
        print(f"候選不足：全域仍缺 {needed - len(selected)} 張。")
    if skipped:
        summary = "、".join(f"{reason} {count}" for reason, count in sorted(skipped.items()))
        print(f"候選篩選統計：略過 {sum(skipped.values())} 個檔案（{summary}）。")
    if report_path is not None:
        write_preview_report(
            report_path,
            report_candidates,
            selected_ids,
            target_count,
            existing_count,
        )
        print(f"已產生縮圖審核頁：{report_path}")


def download_selected(
    api: ImageDownloader,
    candidates: list[Candidate],
    target_count: int,
    topics: tuple[Topic, ...],
    rows: list[dict[str, str]],
    local: list[LocalImage],
    *,
    extra_dir: Path = EXTRA_DIR,
    manifest_path: Path = MANIFEST_PATH,
) -> dict[str, int]:
    """Download candidates until the global accepted-image target is met."""
    extra_dir.mkdir(parents=True, exist_ok=True)
    review_dir = extra_dir / "review"
    accepted_count = sum(_existing_counts(rows, topics).values())
    needed = max(0, target_count - accepted_count)
    page_ids = _manifest_page_ids(rows)
    hashes = list(local)
    summary = {"accepted": 0, "review": 0, "exact_duplicate": 0, "rejected": 0}

    with tempfile.TemporaryDirectory(prefix=".wikimedia-stage-", dir=extra_dir) as stage_name:
        stage_dir = Path(stage_name)
        for candidate in candidates:
            if needed <= 0:
                break
            if candidate.page_id in page_ids:
                continue
            page_ids.add(candidate.page_id)
            suffix = SUPPORTED_MIME_SUFFIXES[candidate.mime]
            filename = f"wikimedia-{candidate.page_id}{suffix}"
            accepted_path = extra_dir / filename
            review_path = review_dir / filename
            existing_path = accepted_path if accepted_path.is_file() else review_path
            if existing_path.is_file():
                try:
                    existing_hashes = hash_image(existing_path)
                except ValueError as error:
                    raise RuntimeError(
                        f"cannot safely resume {existing_path}: {error}"
                    ) from error
                if existing_hashes.sha1 == candidate.commons_sha1:
                    is_accepted = existing_path == accepted_path
                    status = "accepted" if is_accepted else "review"
                    rows.append(
                        _row_for(
                            candidate,
                            status=status,
                            file_path=existing_path,
                            hashes=existing_hashes,
                        )
                    )
                    hashes.append(LocalImage(existing_path, existing_hashes))
                    if is_accepted:
                        accepted_count += 1
                        needed -= 1
                        summary["accepted"] += 1
                    else:
                        summary["review"] += 1
                else:
                    summary["rejected"] += 1
                    print(
                        f"略過 {candidate.title}: "
                        f"目標路徑已存在且內容不同 ({existing_path})",
                        file=sys.stderr,
                    )
                    rows.append(_metadata_row(candidate, "existing_file"))
                write_manifest(rows, manifest_path)
                continue

            staged_path = stage_dir / filename
            try:
                api.download(candidate.original_url, staged_path)
                image_hashes = hash_image(staged_path, expected_mime=candidate.mime)
                if image_hashes.sha1.lower() != candidate.commons_sha1.lower():
                    raise ValueError("downloaded file does not match Commons SHA-1")
            except (ApiError, ValueError) as error:
                summary["rejected"] += 1
                print(f"略過 {candidate.title}: {error}", file=sys.stderr)
                rows.append(_metadata_row(candidate, "download_error"))
                write_manifest(rows, manifest_path)
                continue

            exact_match = next(
                (
                    image
                    for image in hashes
                    if image.hashes.sha256 == image_hashes.sha256
                ),
                None,
            )
            if exact_match:
                summary["exact_duplicate"] += 1
                rows.append(
                    _row_for(
                        candidate,
                        status="exact_duplicate",
                        hashes=image_hashes,
                        matched_file=str(exact_match.path),
                    )
                )
                write_manifest(rows, manifest_path)
                continue

            near_match = min(
                (
                    (hamming_distance(image_hashes.phash, image.hashes.phash), image)
                    for image in hashes
                ),
                default=None,
                key=lambda pair: pair[0],
            )
            if near_match and near_match[0] <= PHASH_THRESHOLD:
                review_dir.mkdir(parents=True, exist_ok=True)
                staged_path.replace(review_path)
                hashes.append(LocalImage(review_path, image_hashes))
                summary["review"] += 1
                rows.append(
                    _row_for(
                        candidate,
                        status="review",
                        file_path=review_path,
                        hashes=image_hashes,
                        matched_file=(
                            f"{near_match[1].path} "
                            f"(distance={near_match[0]}/{64})"
                        ),
                    )
                )
                write_manifest(rows, manifest_path)
                continue

            staged_path.replace(accepted_path)
            hashes.append(LocalImage(accepted_path, image_hashes))
            summary["accepted"] += 1
            accepted_count += 1
            needed -= 1
            rows.append(
                _row_for(
                    candidate,
                    status="accepted",
                    file_path=accepted_path,
                    hashes=image_hashes,
                )
            )
            write_manifest(rows, manifest_path)
    return summary


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse command-line options."""
    parser = argparse.ArgumentParser(
        description="從 Wikimedia Commons 搜尋並收集可追溯來源的圖片。",
        epilog=(
            "範例：\n"
            "  python tools/fetch_wikimedia.py --count 50\n"
            "  python tools/fetch_wikimedia.py --count 50 "
            "--html-report artifacts\\wikimedia-preview.html\n"
            "  python tools/fetch_wikimedia.py --count 50 "
            "--exclude-file artifacts\\wikimedia-excluded-page-ids.txt --download\n"
            "  python tools/fetch_wikimedia.py --count 50 --download\n"
            "  python tools/fetch_wikimedia.py --count 1 --topic nature:animals"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--count",
        type=int,
        default=50,
        help="global accepted-image target (1–250)",
    )
    parser.add_argument(
        "--topic",
        action="append",
        choices=[topic.key for topic in TOPICS],
        help="limit search terms to topic keys; may be repeated",
    )
    parser.add_argument(
        "--html-report",
        type=Path,
        help="write a local thumbnail review page (preview mode only)",
    )
    parser.add_argument(
        "--exclude-file",
        type=Path,
        help="newline-separated Commons page IDs to exclude from preview/download",
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="preview only (the default)")
    mode.add_argument("--download", action="store_true", help="download and save selected images")
    args = parser.parse_args(argv)
    if not 1 <= args.count <= 250:
        parser.error("--count must be between 1 and 250")
    if args.download and args.html_report:
        parser.error("--html-report can only be used in preview mode")
    return args


def configure_console_encoding() -> None:
    """Use UTF-8 for Windows PowerShell output when supported by the stream."""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    """Run a preview or an explicitly requested collection."""
    configure_console_encoding()
    args = parse_args(argv)
    topics = tuple(
        topic for topic in TOPICS if not args.topic or topic.key in args.topic
    )
    try:
        excluded_ids = read_excluded_page_ids(args.exclude_file)
    except (OSError, ValueError) as error:
        print(f"無法讀取排除清單：{error}", file=sys.stderr)
        return 2
    rows = reconcile_manifest(read_manifest(), EXTRA_DIR)
    local = local_images()
    api = CommonsApi()
    skipped: Counter[str] = Counter()
    candidates_by_topic_result = candidates_by_topic(api, topics, skipped=skipped)
    candidates_by_topic_result = exclude_page_ids(
        candidates_by_topic_result,
        excluded_ids,
    )
    candidates = flatten_candidates(candidates_by_topic_result)

    if args.download:
        summary = download_selected(
            api,
            candidates,
            args.count,
            topics,
            rows,
            local,
        )
        accepted = sum(_existing_counts(rows, topics).values())
        print(
            "下載結果："
            f"本次新增 {summary['accepted']} 張、"
            f"待複查 {summary['review']} 張、"
            f"精確重複 {summary['exact_duplicate']} 張、"
            f"略過／失敗 {summary['rejected']} 張；"
            f"正式收錄總數 {accepted}/{args.count} 張。"
        )
        if skipped:
            reasons = "、".join(
                f"{reason} {count}" for reason, count in sorted(skipped.items())
            )
            print(f"候選篩選統計：略過 {sum(skipped.values())} 個檔案（{reasons}）。")
        missing = max(0, args.count - accepted)
        if missing:
            print(f"缺額：全域尚缺 {missing} 張。")
        return 0

    preview(
        candidates,
        args.count,
        topics,
        rows,
        local,
        report_path=args.html_report,
        skipped=skipped,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
