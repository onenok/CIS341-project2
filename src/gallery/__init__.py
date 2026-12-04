"""CIS341 Project 2 gallery package."""

from .albums import Album, find_album, group_albums, rename_album
from .config import CLIP_MODEL_NAME, EMBEDDING_DIM, PHOTO_DIR, ROOT
from .duplicates import DuplicateGroup, find_duplicates, similarity_matrix, suggest_keep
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
from .labels import assessment, has_labels, quality, quality_label, tags, uncertain_tags
from .search import SearchEngine, normalize, rank

__all__ = [
    "Album",
    "CLIP_MODEL_NAME",
    "DuplicateGroup",
    "EMBEDDING_DIM",
    "EMBEDDING_FILE",
    "PHOTO_DIR",
    "ROOT",
    "Encoder",
    "Photo",
    "SearchEngine",
    "assessment",
    "build_index",
    "encode_images",
    "encode_texts",
    "find_album",
    "find_duplicates",
    "group_albums",
    "has_labels",
    "load_encoder",
    "load_index",
    "load_manifest",
    "load_photo_image",
    "normalize",
    "quality",
    "quality_label",
    "rank",
    "rename_album",
    "save_index",
    "save_manifest",
    "scan_gallery",
    "similarity_matrix",
    "suggest_keep",
    "tags",
    "uncertain_tags",
]
