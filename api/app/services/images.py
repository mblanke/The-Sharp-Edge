"""Photos on the uploads volume.

A photo arrives as whatever the phone produced — a 4 MB HEIC-turned-JPEG lying on
its side with an orientation tag — and is stored once, the right way up, as a JPEG
no longer than `image_max_px` on its longest side, with a thumbnail beside it. The
file is named by the SHA-256 of the original bytes, so the same photo sent twice is
the same file and a re-upload costs nothing.

Only the owner's own food photos are ever written here; nothing from the shelf is.
The uploads prefix is served without a token for that reason (see main.py).
"""

from __future__ import annotations

import hashlib
import io
import os
import tempfile
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageOps, UnidentifiedImageError

from app.config import settings

JPEG_QUALITY = 85
THUMB_SUFFIX = ".thumb.jpg"


class UnsupportedImage(ValueError):
    """Bytes Pillow cannot decode — text, a PDF, a truncated file. Maps to 415."""


class ImageTooLarge(ValueError):
    """More bytes than `image_max_bytes`, or a decompression bomb. Maps to 413."""


@dataclass(frozen=True)
class StoredImage:
    #: Both paths are relative to `settings.uploads_dir`.
    path: str
    thumb_path: str
    width: int
    height: int


def uploads_root() -> Path:
    return Path(settings.uploads_dir)


def thumb_path_for(path: str) -> str:
    """`<sha>.jpg` → `<sha>.thumb.jpg`."""
    return str(Path(path).with_suffix(THUMB_SUFFIX))


def public_url(path: str | None) -> str | None:
    """Where a stored path is served — None stays None, so a recipe without a
    cover serialises a null rather than a broken link."""
    if not path:
        return None
    return f"{settings.uploads_url_prefix.rstrip('/')}/{path.lstrip('/')}"


def thumb_url(path: str | None) -> str | None:
    return public_url(thumb_path_for(path)) if path else None


def store_image(data: bytes, content_type: str | None = None) -> StoredImage:
    """Decode, straighten, downscale and store `data`; return where it landed.

    Idempotent: the same bytes stored twice return the same `StoredImage` and the
    files on disk are left alone.
    """
    if len(data) > settings.image_max_bytes:
        raise ImageTooLarge(
            f"{len(data)} bytes is over the {settings.image_max_bytes}-byte limit"
        )
    if not data:
        raise UnsupportedImage("empty upload")

    digest = hashlib.sha256(data).hexdigest()
    path = f"{digest}.jpg"
    thumb = thumb_path_for(path)
    root = uploads_root()
    full_file, thumb_file = root / path, root / thumb
    if full_file.exists() and thumb_file.exists():
        with Image.open(full_file) as done:
            width, height = done.size
        return StoredImage(path=path, thumb_path=thumb, width=width, height=height)

    declared = f" ({content_type})" if content_type else ""
    try:
        with Image.open(io.BytesIO(data)) as raw:
            raw.load()  # decode now, so a truncated file fails here and not mid-save
            image = ImageOps.exif_transpose(raw)
    except Image.DecompressionBombError as exc:
        raise ImageTooLarge(str(exc)) from exc
    except (UnidentifiedImageError, OSError, ValueError, SyntaxError) as exc:
        raise UnsupportedImage(f"not an image we can read{declared}") from exc

    image = image.convert("RGB")
    image.thumbnail((settings.image_max_px, settings.image_max_px), Image.Resampling.LANCZOS)
    small = image.copy()
    small.thumbnail((settings.thumb_px, settings.thumb_px), Image.Resampling.LANCZOS)

    root.mkdir(parents=True, exist_ok=True)
    _write_jpeg(full_file, image)
    _write_jpeg(thumb_file, small)
    return StoredImage(path=path, thumb_path=thumb, width=image.width, height=image.height)


def _write_jpeg(target: Path, image: Image.Image) -> None:
    """Write beside the target and rename over it, so a reader never sees half a file
    and two concurrent stores of the same photo cannot corrupt each other."""
    fd, tmp_name = tempfile.mkstemp(prefix=".", suffix=".part", dir=target.parent)
    try:
        with os.fdopen(fd, "wb") as handle:
            image.save(handle, "JPEG", quality=JPEG_QUALITY, optimize=True)
        os.replace(tmp_name, target)
    except BaseException:
        with _quiet():
            os.unlink(tmp_name)
        raise


class _quiet:
    def __enter__(self) -> None:
        return None

    def __exit__(self, *exc: object) -> bool:
        return True
