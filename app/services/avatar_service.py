"""Validation and storage helpers for user avatars."""

import io
import uuid
from pathlib import Path

from flask import current_app
from PIL import Image, ImageOps, UnidentifiedImageError

AVATAR_MAX_BYTES = 5 * 1024 * 1024
AVATAR_SIZE = 512
# A small compressed file can decode to a huge bitmap; Pillow's own bomb limit
# (~178 MP) would still allow ~700 MB of RGBA pixels.
AVATAR_MAX_PIXELS = 40_000_000
_AVATAR_FORMATS = {"JPEG", "PNG", "WEBP"}


class AvatarError(ValueError):
    """The uploaded avatar is missing, too large, or not a supported image."""


def _avatar_directory() -> Path:
    return Path(current_app.config["DATA_DIR"]) / "avatars"


def avatar_file_path(filename: str) -> Path:
    """Resolve a stored avatar filename without allowing path traversal."""
    if not filename or Path(filename).name != filename:
        raise AvatarError("Invalid avatar filename")
    return _avatar_directory() / filename


def prepare_avatar(uploaded_file) -> bytes:
    """Validate, center-crop, and encode an uploaded avatar as a square PNG."""
    if uploaded_file is None or not uploaded_file.filename:
        raise AvatarError("No image provided")

    raw = uploaded_file.read(AVATAR_MAX_BYTES + 1)
    if len(raw) > AVATAR_MAX_BYTES:
        raise AvatarError("Avatar is too large (max 5 MB)")

    try:
        with Image.open(io.BytesIO(raw)) as image:
            if image.format not in _AVATAR_FORMATS:
                raise AvatarError("Only PNG, JPEG, and WebP images are accepted")
            width, height = image.size
            if width * height > AVATAR_MAX_PIXELS:
                raise AvatarError("Image dimensions are too large")
            image.verify()

        with Image.open(io.BytesIO(raw)) as image:
            normalized = ImageOps.exif_transpose(image).convert("RGBA")
            cropped = ImageOps.fit(
                normalized,
                (AVATAR_SIZE, AVATAR_SIZE),
                method=Image.Resampling.LANCZOS,
                centering=(0.5, 0.5),
            )
            output = io.BytesIO()
            cropped.save(output, format="PNG", optimize=True)
            return output.getvalue()
    except AvatarError:
        raise
    except (Image.DecompressionBombError, UnidentifiedImageError, OSError, ValueError) as exc:
        raise AvatarError("Uploaded file is not a valid image") from exc


def store_avatar(image_bytes: bytes) -> str:
    """Write a processed avatar and return its generated storage filename."""
    filename = f"{uuid.uuid4().hex}.png"
    path = avatar_file_path(filename)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(image_bytes)
    return filename


def delete_avatar_file(filename: str | None) -> None:
    """Delete an avatar file if it exists."""
    if filename:
        avatar_file_path(filename).unlink(missing_ok=True)
