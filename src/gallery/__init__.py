"""CIS341 Project 2 gallery package."""

from .config import CLIP_MODEL_NAME, EMBEDDING_DIM, PHOTO_DIR, ROOT
from .embed import Encoder, encode_images, encode_texts, load_encoder, load_photo_image
from .index import (
    EMBEDDING_FILE,
    Photo,
    build_index,
    load_index,
    load_manifest,
    save_index,
    save_manifest,
    scan_gallery,
)
from .search import SearchEngine, normalize, rank

__all__ = [
    "CLIP_MODEL_NAME",
    "EMBEDDING_DIM",
    "EMBEDDING_FILE",
    "PHOTO_DIR",
    "ROOT",
    "Encoder",
    "Photo",
    "SearchEngine",
    "build_index",
    "encode_images",
    "encode_texts",
    "load_encoder",
    "load_index",
    "load_manifest",
    "load_photo_image",
    "normalize",
    "rank",
    "save_index",
    "save_manifest",
    "scan_gallery",
]
