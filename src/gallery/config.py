"""Paths and shared constants for the Project 2 gallery.

ROOT is resolved from this file, so the module works the same on any clone.
"""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

DATA_DIR = ROOT / "data"
PHOTO_DIR = DATA_DIR / "photos"
EXTRA_DIR = DATA_DIR / "extra"
ARTIFACT_DIR = ROOT / "artifacts"
INDEX_DIR = ARTIFACT_DIR / "index"

IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".webp"}
VIDEO_SUFFIXES = {".mp4"}

#: Source clips for the video extra; the MP4s are git-ignored, their sources.csv is not.
VIDEO_DIR = DATA_DIR / "videos"

#: Photos added through the Add Photos tab; git-ignored because they are new embeddings.
UPLOAD_DIR = DATA_DIR / "uploads"

#: Hand-made verdicts on the stored quality ratings; under data/ so they are versioned.
QUALITY_MARKS = DATA_DIR / "annotations" / "quality_marks.csv"

ASR_MODEL_DIR = ARTIFACT_DIR / "whisper"

CLIP_MODEL_NAME = "ViT-B/32"
EMBEDDING_DIM = 512