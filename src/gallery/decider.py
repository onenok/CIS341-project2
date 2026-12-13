"""Perplexity Decider questions, response parsing, and answer persistence."""

from __future__ import annotations

import base64
import hashlib
import json
import math
import os
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import asdict, dataclass, field
from io import BytesIO
from pathlib import Path
from typing import Any, Callable, Iterable, Mapping
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from PIL import Image, ImageOps

from .embed import flatten_on_white

MODEL_ID = "perplexity/pplx-decider-v1.2"
API_URL = "https://openrouter.ai/api/alpha/decisions"
TAG_YES_THRESHOLD = 0.70
TAG_NO_THRESHOLD = 0.30
CACHE_SCHEMA_VERSION = 1
# Status codes worth another attempt: rate limits, transient gateway failures, and transport errors.
RETRYABLE_STATUS_CODES = frozenset({408, 409, 425, 429, 500, 502, 503, 504})
# OpenRouter rejects bodies over 32 MiB, so sample photos are shrunk before base64 encoding.
MAX_UPLOAD_SIDE = 1568
UPLOAD_JPEG_QUALITY = 85
# Windows can refuse to replace a file another process is reading; retry before giving up.
REPLACE_ATTEMPTS = 5
REPLACE_BACKOFF_SECONDS = 0.05


@dataclass(frozen=True)
class TagDefinition:
    """A fixed visual tag and the evidence boundary used to apply it."""

    key: str
    label: str
    question: str
    yes_criteria: str
    no_criteria: str
    boundary_example: str


TAG_DEFINITIONS = (
    TagDefinition(
        key="people",
        label="People",
        question="Is at least one real person visible in the photo?",
        yes_criteria="A real, identifiable person is visible, even if partly occluded.",
        no_criteria=(
            "No real person is visible; a statue, drawing, screen, "
            "or printed image alone does not count."
        ),
        boundary_example=(
            "A partly occluded but still identifiable person counts; "
            "a person on a poster does not."
        ),
    ),
    TagDefinition(
        key="animals",
        label="Animals",
        question="Is a real non-human animal visible in the photo?",
        yes_criteria="At least one real, identifiable non-human animal is visible.",
        no_criteria="No real animal is visible; drawings, toys, and printed animals do not count.",
        boundary_example=(
            "Fish, birds, and insects all count; a toy animal or an animal "
            "print on clothing does not."
        ),
    ),
    TagDefinition(
        key="plants",
        label="Plants",
        question="Is a living plant or fungus visible in the photo?",
        yes_criteria="A living plant, tree, flower, or fungus is visibly present.",
        no_criteria=(
            "No living plant or fungus is visible, or it is only an unidentifiable "
            "background blur; processed food and printed plants do not count."
        ),
        boundary_example=(
            "A potted or wild plant counts; vegetables on a plate do not count "
            "merely because they are food."
        ),
    ),
    TagDefinition(
        key="structures",
        label="Buildings and structures",
        question="Is a human-built structure a visible subject in the photo?",
        yes_criteria="A building, bridge, monument, or other built structure is visibly shown.",
        no_criteria="No built structure is visible, or it is only a tiny background detail.",
        boundary_example=(
            "A bridge or ruin counts; a small, unidentifiable building in the "
            "background does not."
        ),
    ),
    TagDefinition(
        key="transport",
        label="Vehicles",
        question="Is a real vehicle used for transportation visible in the photo?",
        yes_criteria="A real car, bicycle, ship, aircraft, or other transport vehicle is visible.",
        no_criteria=(
            "No real transport vehicle is visible; toys and vehicle illustrations do not count."
        ),
        boundary_example=(
            "Ships and aircraft count; a model car or a car on a poster does not."
        ),
    ),
    TagDefinition(
        key="food_drink",
        label="Food and drink",
        question="Is actual food or a drink visible in the photo?",
        yes_criteria="Edible food or a drink is visibly identifiable.",
        no_criteria=(
            "No actual food or drink is visible; sealed containers with "
            "unknown contents do not count."
        ),
        boundary_example=(
            "A cup with visible coffee counts; a sealed meal box with unknown "
            "contents does not."
        ),
    ),
    TagDefinition(
        key="natural_scene",
        label="Natural scenery",
        question="Is a natural landscape or natural feature a visible subject in the photo?",
        yes_criteria=(
            "A natural landscape, landform, body of water, sky, or natural feature is shown."
        ),
        no_criteria=(
            "No natural scene or feature is visible, or it is only a minor background detail."
        ),
        boundary_example=(
            "A coastline or mountain range as the subject counts; a sliver of sky "
            "outside a window does not."
        ),
    ),
    TagDefinition(
        key="text_symbols",
        label="Text and symbols",
        question="Is readable text or a meaningful symbol a prominent subject in the photo?",
        yes_criteria="Readable writing, a map, flag, or meaningful symbol is prominent.",
        no_criteria="Text or symbols are absent, illegible, or only a tiny watermark.",
        boundary_example=(
            "A flag or readable sign counts; a watermark in a corner does not."
        ),
    ),
    TagDefinition(
        key="objects_equipment",
        label="Objects and equipment",
        question=(
            "Is a manufactured object, tool, machine, or piece of equipment a visible subject?"
        ),
        yes_criteria="A discrete manufactured object, tool, machine, or equipment is shown.",
        no_criteria=(
            "No such object is a subject, or it is only a tiny background detail; "
            "buildings and transport vehicles use their own tags."
        ),
        boundary_example=(
            "A musical instrument or lab equipment counts; buildings and vehicles "
            "use their own tags instead."
        ),
    ),
    TagDefinition(
        key="indoors",
        label="Indoor scene",
        question="Is the main scene inside a roofed or enclosed building?",
        yes_criteria="The main scene is inside a roofed or enclosed building.",
        no_criteria="The main scene is outdoors, including an open-air terrace.",
        boundary_example=(
            "A cafe indoors with a street visible through the window still counts; "
            "an open-air terrace does not."
        ),
    ),
)

MANUAL_LABEL_VALUES = {"y": "Yes", "n": "No", "u": "Uncertain"}


def normalize_manual_label(value: str) -> str:
    """Normalize a fixed y/n/u CSV value to its displayed label."""
    if not isinstance(value, str):
        raise TypeError("Manual labels must be strings containing y, n, or u.")
    normalized = value.strip().casefold()
    try:
        return MANUAL_LABEL_VALUES[normalized]
    except KeyError:
        raise ValueError(f"Manual labels must be y, n, or u; got {value!r}.") from None


QUALITY_OPTIONS = {
    "clear_3": {
        "score": 3,
        "label": "3: clear",
        "description": "The main subject is sharp and well lit enough to see its details.",
    },
    "some_detail_lost_2": {
        "score": 2,
        "label": "2: some detail lost",
        "description": (
            "The subject is easy to recognise, but blur or dim light hides some details."
        ),
    },
    "hard_to_make_out_1": {
        "score": 1,
        "label": "1: hard to make out",
        "description": "Blur or darkness makes the main subject hard to recognise.",
    },
}

QUALITY_QUESTION = (
    "How clearly can the main visible subject be seen? Rate the subject, "
    "not the photo's artistic quality or background."
)


class DeciderAPIError(RuntimeError):
    """An explicit OpenRouter transport, HTTP, or response error."""

    def __init__(self, message: str, status_code: int | None = None) -> None:
        super().__init__(message)
        self.status_code = status_code


@dataclass(frozen=True)
class PhotoAssessment:
    """Parsed tag and quality decisions for one photo."""

    photo_id: str
    model: str
    tag_probabilities: dict[str, float]
    tags: tuple[str, ...]
    uncertain_tags: tuple[str, ...]
    quality_option: str | None
    quality_score: int | None
    quality_label: str | None
    quality_probabilities: dict[str, float]
    tag_status: str = "checked"
    quality_status: str = "rated"


def build_questions() -> dict[str, dict[str, Any]]:
    """Return the fixed set of ten Noul questions and one quality Choice."""
    questions: dict[str, dict[str, Any]] = {
        tag.key: {
            "type": "noul",
            "instructions": tag.question,
            "criteria": {
                "true": tag.yes_criteria,
                "false": tag.no_criteria,
            },
        }
        for tag in TAG_DEFINITIONS
    }
    questions["quality"] = {
        "type": "choice",
        "instructions": QUALITY_QUESTION,
        "criteria": {
            key: option["description"] for key, option in QUALITY_OPTIONS.items()
        },
    }
    return questions


def question_fingerprint() -> str:
    """Identify the exact model questions and thresholds used by a cached answer."""
    contract = {
        "model": MODEL_ID,
        "questions": build_questions(),
        "thresholds": {
            "yes": TAG_YES_THRESHOLD,
            "no": TAG_NO_THRESHOLD,
        },
    }
    encoded = json.dumps(contract, ensure_ascii=False, sort_keys=True).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def classify_tag_probability(probability: float) -> str:
    """Map a valid Noul probability to yes, no, or uncertain."""
    if isinstance(probability, bool) or not isinstance(probability, (int, float)):
        raise TypeError("Tag probability must be a number, not a boolean or other value.")
    value = float(probability)
    if not math.isfinite(value) or not 0.0 <= value <= 1.0:
        raise ValueError(f"Tag probability must be finite and in [0, 1], got {probability!r}.")
    if value >= TAG_YES_THRESHOLD:
        return "yes"
    if value <= TAG_NO_THRESHOLD:
        return "no"
    return "uncertain"


def _probability_map(value: Any, *, field_name: str) -> dict[str, float]:
    if not isinstance(value, Mapping):
        return {}
    probabilities: dict[str, float] = {}
    for key, probability in value.items():
        if isinstance(probability, bool) or not isinstance(probability, (int, float)):
            continue
        number = float(probability)
        if math.isfinite(number) and 0.0 <= number <= 1.0:
            probabilities[str(key)] = number
    return probabilities


def parse_response(photo_id: str, response: Mapping[str, Any]) -> PhotoAssessment:
    """Convert a successful typed response without confusing failures with empty tags."""
    answers = response.get("answers")
    if not isinstance(answers, Mapping):
        raise ValueError("Decider response is missing its answers object.")

    tag_probabilities: dict[str, float] = {}
    tags: list[str] = []
    uncertain_tags: list[str] = []
    for definition in TAG_DEFINITIONS:
        answer = answers.get(definition.key)
        if not isinstance(answer, Mapping) or answer.get("type") != "noul":
            raise ValueError(f"Missing or invalid Noul answer for tag {definition.key!r}.")
        probability = answer.get("noul")
        state = classify_tag_probability(probability)
        tag_probabilities[definition.key] = float(probability)
        if state == "yes":
            tags.append(definition.key)
        elif state == "uncertain":
            uncertain_tags.append(definition.key)

    quality_answer = answers.get("quality")
    quality_option: str | None = None
    quality_score: int | None = None
    quality_label: str | None = None
    quality_probabilities: dict[str, float] = {}
    quality_status = "unrated"
    if isinstance(quality_answer, Mapping) and quality_answer.get("type") == "choice":
        choice = quality_answer.get("choice")
        option = QUALITY_OPTIONS.get(choice) if isinstance(choice, str) else None
        quality_probabilities = _probability_map(
            quality_answer.get("probabilities"),
            field_name="quality.probabilities",
        )
        if option is not None:
            quality_option = choice
            quality_score = int(option["score"])
            quality_label = str(option["label"])
            quality_status = "rated"

    model = response.get("model", MODEL_ID)
    if not isinstance(model, str) or not model:
        model = MODEL_ID
    return PhotoAssessment(
        photo_id=photo_id,
        model=model,
        tag_probabilities=tag_probabilities,
        tags=tuple(tags),
        uncertain_tags=tuple(uncertain_tags),
        quality_option=quality_option,
        quality_score=quality_score,
        quality_label=quality_label,
        quality_probabilities=quality_probabilities,
        quality_status=quality_status,
    )


def _image_data_url(path: Path, max_side: int = MAX_UPLOAD_SIDE) -> str:
    """Encode a photo as a JPEG data URL, shrunk so the request body stays far below 32 MiB."""
    buffer = BytesIO()
    with Image.open(path) as opened:
        # Sample photos reach 90+ megapixels; draft() lets the JPEG decoder skip pixels up front.
        opened.draft("RGB", (max_side, max_side))
        image = flatten_on_white(ImageOps.exif_transpose(opened))
        image.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
        image.save(buffer, format="JPEG", quality=UPLOAD_JPEG_QUALITY, optimize=True)
    encoded = base64.b64encode(buffer.getvalue()).decode("ascii")
    return f"data:image/jpeg;base64,{encoded}"


def build_request_payload(image_path: Path) -> dict[str, Any]:
    """Build the official Decisions API request for one photo."""
    return {
        "model": MODEL_ID,
        "state": [
            (
                "Use only visible evidence in the attached photo. "
                "Do not infer from its filename or source."
            ),
            {"type": "image_url", "image_url": {"url": _image_data_url(image_path)}},
        ],
        "questions": build_questions(),
    }


def request_decision(
    image_path: Path,
    api_key: str | None = None,
    timeout: float = 90.0,
) -> dict[str, Any]:
    """Send one multimodal Decisions API request and return its raw JSON response."""
    key = (api_key or os.environ.get("OPENROUTER_API_KEY", "")).strip()
    if not key:
        raise RuntimeError(
            "OPENROUTER_API_KEY is not configured; set it in the runtime environment "
            "before making a Decider request."
        )
    body = json.dumps(build_request_payload(image_path)).encode("utf-8")
    request = Request(
        API_URL,
        data=body,
        headers={
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urlopen(request, timeout=timeout) as response:
            raw_response = response.read()
    except HTTPError as exc:
        message = f"OpenRouter returned HTTP {exc.code}."
        try:
            error_payload = json.loads(exc.read().decode("utf-8"))
        except json.JSONDecodeError:
            error_payload = None
        if isinstance(error_payload, Mapping):
            error = error_payload.get("error")
            if isinstance(error, Mapping) and isinstance(error.get("message"), str):
                message = f"OpenRouter returned HTTP {exc.code}: {error['message']}"
        raise DeciderAPIError(message, status_code=exc.code) from exc
    except (TimeoutError, URLError) as exc:
        reason = exc.reason if isinstance(exc, URLError) else exc
        raise DeciderAPIError(f"OpenRouter request failed: {reason}") from exc

    try:
        payload = json.loads(raw_response.decode("utf-8"))
    except json.JSONDecodeError as exc:
        raise DeciderAPIError("OpenRouter returned invalid JSON.") from exc
    if not isinstance(payload, dict) or not isinstance(payload.get("answers"), Mapping):
        raise DeciderAPIError("OpenRouter response is missing its answers object.")
    return payload


def sha256_file(path: Path) -> str:
    """Return a streaming SHA-256 digest so cache entries follow file contents."""
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _assessment_from_dict(value: Mapping[str, Any]) -> PhotoAssessment:
    data = dict(value)
    data["tags"] = tuple(data["tags"])
    data["uncertain_tags"] = tuple(data["uncertain_tags"])
    return PhotoAssessment(**data)


@dataclass
class DeciderCache:
    """Persist successful raw answers and derived results by photo ID."""

    path: Path
    results: dict[str, dict[str, Any]]
    # Serialises concurrent put() calls so parallel requests cannot corrupt the JSON file.
    _write_lock: threading.Lock = field(default_factory=threading.Lock, repr=False, compare=False)

    @classmethod
    def load(cls, path: Path) -> DeciderCache:
        """Load a cache or create an empty one when no cache exists."""
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return cls(path=path, results={})
        if not isinstance(payload, dict) or payload.get("schema_version") != CACHE_SCHEMA_VERSION:
            raise ValueError(f"Unsupported Decider cache schema in {path}.")
        results = payload.get("results")
        if not isinstance(results, dict):
            raise ValueError(f"Decider cache at {path} has no valid results mapping.")
        return cls(path=path, results=results)

    def get(self, photo_id: str, image_path: Path) -> PhotoAssessment | None:
        """Return a matching cached assessment, or None when inputs have changed."""
        record = self.results.get(photo_id)
        if not isinstance(record, Mapping):
            return None
        if (
            record.get("image_sha256") != sha256_file(image_path)
            or record.get("question_fingerprint") != question_fingerprint()
        ):
            return None
        assessment = record.get("assessment")
        if not isinstance(assessment, Mapping):
            raise ValueError(f"Cached assessment for {photo_id!r} is malformed.")
        return _assessment_from_dict(assessment)

    def put(
        self,
        photo_id: str,
        image_path: Path,
        response: Mapping[str, Any],
    ) -> PhotoAssessment:
        """Validate, persist, and return a successful raw Decider response."""
        assessment = parse_response(photo_id, response)
        json.dumps(response, ensure_ascii=False)
        record = {
            "image_sha256": sha256_file(image_path),
            "question_fingerprint": question_fingerprint(),
            "raw_response": dict(response),
            "assessment": asdict(assessment),
        }
        with self._write_lock:
            self.results[photo_id] = record
            self._write()
        return assessment

    def _write(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "schema_version": CACHE_SCHEMA_VERSION,
            "results": self.results,
        }
        temporary_path: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                newline="\n",
                dir=self.path.parent,
                prefix=f".{self.path.name}.",
                suffix=".tmp",
                delete=False,
            ) as file:
                temporary_path = Path(file.name)
                json.dump(payload, file, ensure_ascii=False, indent=2)
                file.write("\n")
            _replace_with_retries(temporary_path, self.path)
        finally:
            if temporary_path is not None and temporary_path.exists():
                temporary_path.unlink()


def _replace_with_retries(
    source: Path,
    target: Path,
    *,
    attempts: int = REPLACE_ATTEMPTS,
    backoff: float = REPLACE_BACKOFF_SECONDS,
    sleep: Callable[[float], None] = time.sleep,
) -> None:
    """Atomically replace the cache, retrying Windows sharing violations from other readers."""
    for attempt in range(1, attempts + 1):
        try:
            os.replace(source, target)
            return
        except PermissionError:
            if attempt == attempts:
                raise
            sleep(backoff * (2 ** (attempt - 1)))


@dataclass(frozen=True)
class BatchProgress:
    """One finished item in a concurrent Decider batch."""

    done: int
    total: int
    photo_id: str
    status: str
    detail: str = ""


@dataclass(frozen=True)
class BatchOutcome:
    """Counts and per-photo errors after a concurrent Decider batch."""

    total: int
    cached: int
    saved: int
    failed: tuple[tuple[str, str], ...]

    @property
    def requests_sent(self) -> int:
        """Return how many photos needed a new Decider request."""
        return self.saved

    @property
    def ok(self) -> bool:
        """Return True when every photo ended up with a usable answer."""
        return not self.failed


def _request_with_retries(
    image_path: Path,
    *,
    api_key: str | None,
    max_attempts: int,
    retry_backoff: float,
    timeout: float,
    sleep: Callable[[float], None],
) -> dict[str, Any]:
    """Send one request, retrying only failures that can plausibly succeed later."""
    attempts = max(1, int(max_attempts))
    for attempt in range(1, attempts + 1):
        try:
            return request_decision(image_path, api_key=api_key, timeout=timeout)
        except DeciderAPIError as exc:
            retryable = exc.status_code is None or exc.status_code in RETRYABLE_STATUS_CODES
            if attempt >= attempts or not retryable:
                raise
            sleep(retry_backoff * (2 ** (attempt - 1)))
    raise AssertionError("unreachable: the retry loop always returns or raises")


def assess_photos(
    photos: Iterable[Any],
    cache: DeciderCache,
    *,
    api_key: str | None = None,
    max_workers: int = 4,
    max_attempts: int = 3,
    retry_backoff: float = 2.0,
    timeout: float = 90.0,
    progress: Callable[[BatchProgress], None] | None = None,
    sleep: Callable[[float], None] = time.sleep,
) -> BatchOutcome:
    """Fill a Decider cache from many photos with bounded concurrency.

    Each photo is still one independent request: question keys map to answers, not to
    images, so several photos in one request would make the answers ambiguous. Photo
    order follows ``photos``, cached answers are reused, and a single failure never
    stops the remaining work.
    """
    ordered: list[Any] = []
    seen: set[str] = set()
    for photo in photos:
        photo_id = photo.photo_id
        if photo_id in seen:
            raise ValueError(f"Duplicate photo ID {photo_id!r} in the Decider batch.")
        seen.add(photo_id)
        ordered.append(photo)

    total = len(ordered)
    if total == 0:
        return BatchOutcome(total=0, cached=0, saved=0, failed=())

    pending: list[Any] = []
    done = 0
    cached_count = 0
    for photo in ordered:
        if cache.get(photo.photo_id, photo.path) is not None:
            cached_count += 1
            done += 1
            if progress is not None:
                progress(BatchProgress(done, total, photo.photo_id, "cached"))
        else:
            pending.append(photo)

    if pending and not (api_key or os.environ.get("OPENROUTER_API_KEY", "")).strip():
        raise RuntimeError(
            "OPENROUTER_API_KEY is not configured; refusing to start a paid batch."
        )

    saved = 0
    failures: list[tuple[str, str]] = []
    workers = max(1, min(int(max_workers), len(pending)))

    def worker(photo: Any) -> None:
        raw = _request_with_retries(
            photo.path,
            api_key=api_key,
            max_attempts=max_attempts,
            retry_backoff=retry_backoff,
            timeout=timeout,
            sleep=sleep,
        )
        cache.put(photo.photo_id, photo.path, raw)

    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {pool.submit(worker, photo): photo for photo in pending}
        for future in as_completed(futures):
            photo = futures[future]
            done += 1
            try:
                future.result()
            except Exception as exc:  # noqa: BLE001 - one photo must not stop the batch
                message = f"{type(exc).__name__}: {exc}"
                failures.append((photo.photo_id, message))
                if progress is not None:
                    progress(BatchProgress(done, total, photo.photo_id, "failed", message))
            else:
                saved += 1
                if progress is not None:
                    progress(BatchProgress(done, total, photo.photo_id, "saved"))

    failures.sort(key=lambda item: item[0])
    return BatchOutcome(
        total=total,
        cached=cached_count,
        saved=saved,
        failed=tuple(failures),
    )
