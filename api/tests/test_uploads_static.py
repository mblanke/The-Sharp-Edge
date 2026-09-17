"""The uploads volume is served at the uploads prefix, read-only and without a token."""

from app.config import settings
from app.services.images import public_url, store_image, thumb_url
from tests.test_images import jpeg


async def test_a_file_under_the_uploads_dir_is_served(client, uploads_dir):
    data = jpeg(12, 8)
    (uploads_dir / "abc.jpg").write_bytes(data)

    res = await client.get("/api/v1/uploads/abc.jpg")
    assert res.status_code == 200
    assert res.headers["content-type"] == "image/jpeg"
    assert res.content == data

    assert (await client.get("/api/v1/uploads/missing.jpg")).status_code == 404


async def test_a_stored_image_and_its_thumb_are_reachable_by_their_urls(client, uploads_dir):
    stored = store_image(jpeg(12, 8))
    for url in (public_url(stored.path), thumb_url(stored.path)):
        assert url.startswith(settings.uploads_url_prefix)
        res = await client.get(url)
        assert res.status_code == 200, url
        assert res.headers["content-type"] == "image/jpeg"


async def test_uploads_are_read_only(client, uploads_dir):
    (uploads_dir / "abc.jpg").write_bytes(jpeg(12, 8))
    for method in ("post", "put", "delete"):
        res = await getattr(client, method)("/api/v1/uploads/abc.jpg")
        assert res.status_code == 405, method
    assert (uploads_dir / "abc.jpg").exists()
