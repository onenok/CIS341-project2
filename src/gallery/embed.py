"""CLIP loading and encoding, shared by the index builder and the search.

Text and photos must go through the *same* weights, otherwise the vectors are
not comparable, so one module owns both directions. Preprocessing uses the
model's own transform: that is what makes a CPU run, a GPU run and a fresh
Colab run agree to within floating-point noise.

This module imports `torch` / `open_clip` lazily: importing `gallery` must stay
cheap for code that only needs paths or the manifest.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageOps

from .config import CLIP_MODEL_NAME

#: open_clip spells the model with a dash; `config.CLIP_MODEL_NAME` uses OpenAI's slash.
_OPEN_CLIP_NAMES = {"ViT-B/32": "ViT-B-32", "ViT-L/14": "ViT-L-14"}


def open_clip_name(name: str = CLIP_MODEL_NAME) -> str:
    """Map the project's model constant onto the `open_clip` model name."""
    return _OPEN_CLIP_NAMES.get(name, name)


@dataclass(frozen=True)
class Encoder:
    """A loaded CLIP model together with everything needed to feed it."""

    model: Any
    preprocess: Any
    tokenizer: Any
    device: str
    name: str


def pick_device(preferred: str | None = None) -> str:
    """Return the requested device when it is usable, otherwise ``cpu``.

    Asking for ``cuda`` on a machine without a GPU used to fail deep inside
    torch after the weights were half loaded; falling back here keeps
    ``load_encoder(device=...)`` working on every machine that runs the notebook.
    """
    import torch

    if preferred:
        if preferred.startswith("cuda") and not torch.cuda.is_available():
            return "cpu"
        return preferred
    return "cuda" if torch.cuda.is_available() else "cpu"


def load_encoder(name: str = CLIP_MODEL_NAME, device: str | None = None) -> Encoder:
    """Load the CLIP weights once; keep the returned encoder for every call."""
    import open_clip

    device = pick_device(device)
    model_id = open_clip_name(name)
    # The "openai" weights were trained with QuickGELU, but open_clip's built-in
    # ViT-B-32 config defaults to plain GELU. Without this flag the weights land on
    # the wrong activation and every embedding drifts (measured: mean row cosine
    # 0.9737 against the corrected encoder, and "a woman" changed its top hit).
    model, _, preprocess = open_clip.create_model_and_transforms(
        model_id, pretrained="openai", device=device, force_quick_gelu=True
    )
    model.eval()
    tokenizer = open_clip.get_tokenizer(model_id)
    return Encoder(
        model=model, preprocess=preprocess, tokenizer=tokenizer, device=device, name=name
        )


def flatten_on_white(image: Image.Image) -> Image.Image:
    """Return an 8-bit RGB image with any transparency composited onto white.

    Transparent PNGs keep their own colour under alpha 0, so a plain
    ``convert("RGB")`` turns black-on-transparent artwork into black-on-black.
    """
    if image.mode in ("RGBA", "LA", "P"):
        rgba = image.convert("RGBA")
        canvas = Image.new("RGB", rgba.size, (255, 255, 255))
        canvas.paste(rgba, mask=rgba.getchannel("A"))
        return canvas
    return image.convert("RGB")


def load_photo_image(path: Path) -> Image.Image:
    """Open a photo, apply its EXIF orientation and return 8-bit RGB."""
    with Image.open(path) as image:
        return flatten_on_white(ImageOps.exif_transpose(image))


def encode_images(encoder: Encoder, paths: list[Path], batch_size: int = 32) -> np.ndarray:
    """Encode photos into one row per path, in the order given (not normalised)."""
    import torch

    rows: list[np.ndarray] = []
    for start in range(0, len(paths), batch_size):
        chunk = paths[start : start + batch_size]
        tensor = torch.stack([encoder.preprocess(load_photo_image(p)) for p in chunk])
        with torch.no_grad():
            features = encoder.model.encode_image(tensor.to(encoder.device))
        rows.append(features.float().cpu().numpy())
    if not rows:
        return np.zeros((0, 0), dtype=np.float32)
    return np.concatenate(rows, axis=0).astype(np.float32)


def encode_texts(encoder: Encoder, texts: list[str]) -> np.ndarray:
    """Encode English descriptions into one row per text (not normalised)."""
    import torch

    tokens = encoder.tokenizer(list(texts)).to(encoder.device)
    with torch.no_grad():
        features = encoder.model.encode_text(tokens)
    return features.float().cpu().numpy().astype(np.float32)
