"""Read-side accessors for the stored tag and quality decisions."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .config import ARTIFACT_DIR

#: Written by the Decider batch (notebook 6.3); one parsed assessment per photo id.
CACHE_FILE = "decider_results.json"
#: The 50-photo manual sheet used to check the model; kept here for callers that want it.
MANUAL_LABELS_FILE = "manual_labels_50.csv"

_state: dict[str, Any] = {"path": None, "mtime": None, "assessments": {}}


def _load() -> dict[str, dict[str, Any]]:
    """Return the cached assessment per photo id, re-reading only when the file changes.

    A missing or unreadable cache is not an error: the artefacts are git-ignored, so a
    fresh checkout has none, and every caller still gets an empty answer.
    """
    path = Path(ARTIFACT_DIR) / CACHE_FILE
    try:
        mtime = path.stat().st_mtime
    except OSError:
        return {}
    if _state["path"] == path and _state["mtime"] == mtime:
        return _state["assessments"]
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    results = payload.get("results") if isinstance(payload, dict) else None
    assessments: dict[str, dict[str, Any]] = {}
    if isinstance(results, dict):
        for photo_id, record in results.items():
            if isinstance(record, dict) and isinstance(record.get("assessment"), dict):
                assessments[str(photo_id)] = record["assessment"]
    _state.update(path=path, mtime=mtime, assessments=assessments)
    return assessments


def reset_cache() -> None:
    """Forget the cached answers so the next call re-reads the file."""
    _state.update(path=None, mtime=None, assessments={})


def has_labels() -> bool:
    """Return True when a Decider cache with at least one photo is available."""
    return bool(_load())


def assessment(photo_id: str) -> dict[str, Any] | None:
    """Return the full stored assessment for a photo, or None when it has none."""
    return _load().get(photo_id)


def tags(photo_id: str) -> set[str]:
    """Return the model-confirmed tags for a photo; empty when it was never rated."""
    record = _load().get(photo_id)
    if not record:
        return set()
    raw = record.get("tags")
    return {str(tag) for tag in raw} if isinstance(raw, list) else set()


def uncertain_tags(photo_id: str) -> set[str]:
    """Return the tags whose probability landed between the no and yes thresholds."""
    record = _load().get(photo_id)
    if not record:
        return set()
    raw = record.get("uncertain_tags")
    return {str(tag) for tag in raw} if isinstance(raw, list) else set()


def quality(photo_id: str) -> int | None:
    """Return the stored quality score (1-3), or None when the photo is Unrated."""
    value = assessment(photo_id)
    if not value:
        return None
    score = value.get("quality_score")
    if isinstance(score, bool) or not isinstance(score, int):
        return None
    return score


def quality_label(photo_id: str) -> str | None:
    """Return the stored quality label, or None when the photo is Unrated."""
    value = assessment(photo_id)
    if not value:
        return None
    label = value.get("quality_label")
    return str(label) if isinstance(label, str) and label else None


def photo_ids() -> set[str]:
    """Return every photo id that has a stored assessment."""
    return set(_load())
