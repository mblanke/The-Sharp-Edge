"""Photo storage: straightened, downscaled, thumbnailed, named by content, refused
when it is not an image or is too big."""

import hashlib
import io

import pytest
from PIL import Image

from app.config import settings
from app.services.images import (
    ImageTooLarge,
    StoredImage,
    UnsupportedImage,
    public_url,
    store_image,
    thumb_path_for,
    thumb_url,
)

ORIENTATION = 0x0112
ROTATE_90_CW = 6


def jpeg(width: int, height: int, *, orientation: int | None = None, split: bool = False) -> bytes:
    """A solid red JPEG; `split` paints the right half blue so a rotation is visible."""
    img = Image.new("RGB", (width, height), (255, 0, 0))
    if split:
        for x in range(width // 2, width):
            for y in range(height):
                img.putpixel((x, y), (0, 0, 255))
    kwargs = {}
    if orientation is not None:
        exif = Image.Exif()
        exif[ORIENTATION] = orientation
        kwargs["exif"] = exif.tobytes()
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=95, **kwargs)
    return buf.getvalue()


def png_with_alpha(width: int, height: int) -> bytes:
    img = Image.new("RGBA", (width, height), (0, 255, 0, 128))
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return buf.getvalue()


def _is(pixel, colour) -> bool:
    return all(abs(a - b) < 60 for a, b in zip(pixel, colour))


@pytest.fixture
def small_limits(monkeypatch):
    """Tiny targets so the test images stay tiny."""
    monkeypatch.setattr(settings, "image_max_px", 64)
    monkeypatch.setattr(settings, "thumb_px", 16)


def test_stores_a_jpeg_and_its_thumbnail_named_by_content(uploads_dir, small_limits):
    data = jpeg(48, 32)
    stored = store_image(data, "image/jpeg")
    sha = hashlib.sha256(data).hexdigest()
    assert stored == StoredImage(path=f"{sha}.jpg", thumb_path=f"{sha}.thumb.jpg", width=48, height=32)
    with Image.open(uploads_dir / stored.path) as full:
        assert (full.format, full.mode, full.size) == ("JPEG", "RGB", (48, 32))
    with Image.open(uploads_dir / stored.thumb_path) as thumb:
        assert thumb.format == "JPEG"
        assert max(thumb.size) == 16
    assert sorted(p.name for p in uploads_dir.iterdir()) == sorted([stored.path, stored.thumb_path])


def test_downscales_the_longest_side_and_keeps_the_aspect(uploads_dir, small_limits):
    stored = store_image(jpeg(300, 200))
    assert max(stored.width, stored.height) == 64
    assert abs(stored.width / stored.height - 1.5) < 0.05
    with Image.open(uploads_dir / stored.path) as full:
        assert full.size == (stored.width, stored.height)
    with Image.open(uploads_dir / stored.thumb_path) as thumb:
        assert max(thumb.size) == 16

    # portrait is measured the same way
    tall = store_image(jpeg(200, 300))
    assert (tall.width, tall.height) == (stored.height, stored.width)


def test_a_small_image_is_never_upscaled(uploads_dir, small_limits):
    stored = store_image(jpeg(10, 8))
    assert (stored.width, stored.height) == (10, 8)
    with Image.open(uploads_dir / stored.thumb_path) as thumb:
        assert thumb.size == (10, 8)


def test_exif_orientation_is_applied_and_then_dropped(uploads_dir, small_limits):
    # 40x20, red on the left, blue on the right, tagged "rotate 90° clockwise to view"
    stored = store_image(jpeg(40, 20, orientation=ROTATE_90_CW, split=True))
    assert (stored.width, stored.height) == (20, 40)
    with Image.open(uploads_dir / stored.path) as full:
        assert full.size == (20, 40)
        assert _is(full.getpixel((10, 5)), (255, 0, 0))  # the left edge is now the top
        assert _is(full.getpixel((10, 35)), (0, 0, 255))
        assert full.getexif().get(ORIENTATION) in (None, 1)  # straightened for good


def test_alpha_is_flattened_to_rgb_jpeg(uploads_dir, small_limits):
    stored = store_image(png_with_alpha(20, 20), "image/png")
    assert stored.path.endswith(".jpg")
    with Image.open(uploads_dir / stored.path) as full:
        assert (full.format, full.mode) == ("JPEG", "RGB")


def test_the_same_bytes_land_once(uploads_dir, small_limits):
    data = jpeg(48, 32)
    first = store_image(data)
    before = {p.name: p.stat().st_mtime_ns for p in uploads_dir.iterdir()}
    second = store_image(data, "image/jpeg")
    assert second == first
    assert {p.name: p.stat().st_mtime_ns for p in uploads_dir.iterdir()} == before
    # a different photo is a different file
    other = store_image(jpeg(48, 32, split=True))
    assert other.path != first.path
    assert len(list(uploads_dir.iterdir())) == 4


@pytest.mark.parametrize(
    "data, content_type",
    [
        (b"just some text\n", "text/plain"),
        (b"", None),
        (b"%PDF-1.4 not a picture", "application/pdf"),
        (jpeg(48, 32)[:120], "image/jpeg"),  # truncated
    ],
)
def test_unreadable_bytes_are_refused_and_nothing_is_written(uploads_dir, data, content_type):
    with pytest.raises(UnsupportedImage):
        store_image(data, content_type)
    assert list(uploads_dir.iterdir()) == []


def test_too_many_bytes_are_refused_before_decoding(uploads_dir, monkeypatch):
    data = jpeg(48, 32)
    monkeypatch.setattr(settings, "image_max_bytes", len(data) - 1)
    with pytest.raises(ImageTooLarge):
        store_image(data)
    assert list(uploads_dir.iterdir()) == []
    monkeypatch.setattr(settings, "image_max_bytes", len(data))
    store_image(data)  # exactly at the limit is fine


def test_urls_derive_from_the_prefix_and_null_stays_null(monkeypatch):
    assert public_url("abc.jpg") == "/api/v1/uploads/abc.jpg"
    assert thumb_url("abc.jpg") == "/api/v1/uploads/abc.thumb.jpg"
    assert thumb_path_for("abc.jpg") == "abc.thumb.jpg"
    assert public_url(None) is None
    assert thumb_url(None) is None
    assert public_url("") is None
    monkeypatch.setattr(settings, "uploads_url_prefix", "/photos/")
    assert public_url("/abc.jpg") == "/photos/abc.jpg"
