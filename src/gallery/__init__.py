"""CIS341 Project 2 gallery package."""

from .config import CLIP_MODEL_NAME, EMBEDDING_DIM, PHOTO_DIR, ROOT
from .index import Photo, scan_gallery

__all__ = ["CLIP_MODEL_NAME", "EMBEDDING_DIM", "PHOTO_DIR", "ROOT", "Photo", "scan_gallery"]