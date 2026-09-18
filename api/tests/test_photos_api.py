"""Cover, cook and step photos over HTTP.

Storage itself is pinned by test_images.py; these tests cover the wire: the
multipart field, which row each photo lands on, that a photo is metadata and not a
version, the 413/415 refusals, and that neither export ever carries one.
"""

import hashlib
import io

import pytest
from pypdf import PdfReader

from app.config import settings
from tests.test_images import jpeg, small_limits  # noqa: F401 (fixture reuse)
from tests.test_tags_pages import _recipe

pytestmark = pytest.mark.usefixtures("uploads_dir", "small_limits")

SLUG = "braised-leeks"


def _photo(data: bytes, content_type: str = "image/jpeg", name: str = "shot.jpg") -> dict:
    return {"photo": (name, data, content_type)}


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _problem(response, status: int) -> dict:
    assert response.status_code == status, response.text
    assert response.headers["content-type"].startswith("application/problem+json")
    return response.json()


@pytest.fixture
async def recipe(client, auth) -> dict:
    res = await client.post(
        "/api/v1/recipes",
        json=_recipe(SLUG, steps=[{"text": "Trim."}, {"text": "Braise."}, {"text": "Rest."}]),
        headers=auth,
    )
    assert res.status_code == 201, res.text
    return res.json()


async def test_cover_is_set_and_cleared_without_a_version(client, auth, recipe, uploads_dir):
    data = jpeg(48, 32)
    res = await client.post(f"/api/v1/recipes/{SLUG}/cover", files=_photo(data), headers=auth)
    assert res.status_code == 200, res.text
    body = res.json()
    sha = _sha(data)
    assert body["cover_url"] == f"{settings.uploads_url_prefix}/{sha}.jpg"
    assert body["cover_thumb_url"] == f"{settings.uploads_url_prefix}/{sha}.thumb.jpg"
    assert body["current_version"]["version"] == 1  # metadata, not a version
    assert (uploads_dir / f"{sha}.jpg").exists()
    assert (uploads_dir / f"{sha}.thumb.jpg").exists()

    # the card and the served file agree
    card = next(c for c in (await client.get("/api/v1/recipes")).json() if c["slug"] == SLUG)
    assert card["cover_url"] == body["cover_url"]
    assert (await client.get(body["cover_url"])).status_code == 200

    res = await client.delete(f"/api/v1/recipes/{SLUG}/cover", headers=auth)
    assert res.status_code == 204
    full = (await client.get(f"/api/v1/recipes/{SLUG}")).json()
    assert full["cover_url"] is None and full["cover_thumb_url"] is None
    assert full["current_version"]["version"] == 1
    assert (uploads_dir / f"{sha}.jpg").exists()  # storage is by hash; the file stays
    assert (await client.delete(f"/api/v1/recipes/{SLUG}/cover", headers=auth)).status_code == 204
    versions = (await client.get(f"/api/v1/recipes/{SLUG}/versions")).json()
    assert [v["version"] for v in versions] == [1]


async def test_a_cook_session_gets_a_photo_of_the_dish(client, auth, recipe):
    logged = await client.post(
        f"/api/v1/recipes/{SLUG}/sessions", json={"scaled_yield": 4}, headers=auth
    )
    session_id = logged.json()["id"]
    assert logged.json()["photo_url"] is None

    data = jpeg(40, 30)
    res = await client.post(
        f"/api/v1/recipes/{SLUG}/sessions/{session_id}/photo", files=_photo(data), headers=auth
    )
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["id"] == session_id
    assert body["photo_url"] == f"{settings.uploads_url_prefix}/{_sha(data)}.jpg"
    assert body["photo_thumb_url"] == f"{settings.uploads_url_prefix}/{_sha(data)}.thumb.jpg"
    listed = (await client.get(f"/api/v1/recipes/{SLUG}/sessions")).json()
    assert listed[0]["photo_url"] == body["photo_url"]

    # a session of another recipe is not this recipe's
    await client.post("/api/v1/recipes", json=_recipe("other"), headers=auth)
    _problem(
        await client.post(
            f"/api/v1/recipes/other/sessions/{session_id}/photo", files=_photo(data), headers=auth
        ),
        404,
    )
    _problem(
        await client.post(
            f"/api/v1/recipes/{SLUG}/sessions/00000000-0000-0000-0000-000000000000/photo",
            files=_photo(data),
            headers=auth,
        ),
        404,
    )


async def test_step_photos_live_on_the_current_version(client, auth, recipe):
    first, second = jpeg(40, 30), jpeg(40, 30, split=True)
    res = await client.put(
        f"/api/v1/recipes/{SLUG}/steps/1/photo", files=_photo(first), headers=auth
    )
    assert res.status_code == 200, res.text
    photos = res.json()["current_version"]["step_photos"]
    assert photos == [
        {
            "step_index": 1,
            "url": f"{settings.uploads_url_prefix}/{_sha(first)}.jpg",
            "thumb_url": f"{settings.uploads_url_prefix}/{_sha(first)}.thumb.jpg",
        }
    ]
    assert res.json()["current_version"]["version"] == 1  # not a version either

    # replacing the photo on a step keeps one entry per step
    res = await client.put(
        f"/api/v1/recipes/{SLUG}/steps/1/photo", files=_photo(second), headers=auth
    )
    photos = res.json()["current_version"]["step_photos"]
    assert [p["step_index"] for p in photos] == [1]
    assert photos[0]["url"].endswith(f"{_sha(second)}.jpg")

    # ordered by step, whatever the upload order
    await client.put(f"/api/v1/recipes/{SLUG}/steps/0/photo", files=_photo(first), headers=auth)
    full = (await client.get(f"/api/v1/recipes/{SLUG}")).json()
    assert [p["step_index"] for p in full["current_version"]["step_photos"]] == [0, 1]
    assert (await client.get(f"/api/v1/recipes/{SLUG}/versions/1")).json()["step_photos"] == full[
        "current_version"
    ]["step_photos"]

    # past the last step: 404, and nothing stored under that index
    _problem(
        await client.put(f"/api/v1/recipes/{SLUG}/steps/3/photo", files=_photo(first), headers=auth),
        404,
    )
    _problem(await client.delete(f"/api/v1/recipes/{SLUG}/steps/3/photo", headers=auth), 404)

    assert (await client.delete(f"/api/v1/recipes/{SLUG}/steps/1/photo", headers=auth)).status_code == 204
    assert (await client.delete(f"/api/v1/recipes/{SLUG}/steps/1/photo", headers=auth)).status_code == 204
    full = (await client.get(f"/api/v1/recipes/{SLUG}")).json()
    assert [p["step_index"] for p in full["current_version"]["step_photos"]] == [0]


async def test_a_new_version_starts_without_step_photos(client, auth, recipe):
    await client.put(
        f"/api/v1/recipes/{SLUG}/steps/0/photo", files=_photo(jpeg(40, 30)), headers=auth
    )
    res = await client.put(
        f"/api/v1/recipes/{SLUG}",
        json={"ingredients": recipe["current_version"]["ingredients"],
              "steps": [{"text": "Trim well."}, {"text": "Braise."}, {"text": "Rest."}]},
        headers=auth,
    )
    assert res.status_code == 200, res.text
    assert res.json()["current_version"]["version"] == 2
    assert res.json()["current_version"]["step_photos"] == []
    # the picture stays with the version it was taken on
    v1 = (await client.get(f"/api/v1/recipes/{SLUG}/versions/1")).json()
    assert [p["step_index"] for p in v1["step_photos"]] == [0]


async def test_not_an_image_is_415_and_too_big_is_413(client, auth, recipe, monkeypatch, uploads_dir):
    body = _problem(
        await client.post(
            f"/api/v1/recipes/{SLUG}/cover",
            files=_photo(b"just some text\n", "text/plain", "notes.txt"),
            headers=auth,
        ),
        415,
    )
    assert body["title"] == "Unsupported Media Type"
    _problem(
        await client.put(
            f"/api/v1/recipes/{SLUG}/steps/0/photo",
            files=_photo(b"%PDF-1.4 not a picture", "application/pdf", "card.pdf"),
            headers=auth,
        ),
        415,
    )

    data = jpeg(48, 32)
    monkeypatch.setattr(settings, "image_max_bytes", len(data) - 1)
    body = _problem(
        await client.post(f"/api/v1/recipes/{SLUG}/cover", files=_photo(data), headers=auth), 413
    )
    assert body["title"] == "Content Too Large"
    assert list(uploads_dir.iterdir()) == []
    full = (await client.get(f"/api/v1/recipes/{SLUG}")).json()
    assert full["cover_url"] is None
    assert full["current_version"]["step_photos"] == []


async def test_photo_writes_need_the_token(client, auth, recipe):
    data = jpeg(40, 30)
    session_id = (
        await client.post(f"/api/v1/recipes/{SLUG}/sessions", json={"scaled_yield": 2}, headers=auth)
    ).json()["id"]
    assert (await client.post(f"/api/v1/recipes/{SLUG}/cover", files=_photo(data))).status_code == 401
    assert (await client.delete(f"/api/v1/recipes/{SLUG}/cover")).status_code == 401
    assert (
        await client.post(f"/api/v1/recipes/{SLUG}/sessions/{session_id}/photo", files=_photo(data))
    ).status_code == 401
    assert (await client.put(f"/api/v1/recipes/{SLUG}/steps/0/photo", files=_photo(data))).status_code == 401
    assert (await client.delete(f"/api/v1/recipes/{SLUG}/steps/0/photo")).status_code == 401
    _problem(await client.post("/api/v1/recipes/ghost/cover", files=_photo(data), headers=auth), 404)


async def test_the_exports_stay_photo_free(client, auth, recipe):
    cover, step = jpeg(48, 32), jpeg(40, 30, split=True)
    await client.post(f"/api/v1/recipes/{SLUG}/cover", files=_photo(cover), headers=auth)
    await client.put(f"/api/v1/recipes/{SLUG}/steps/0/photo", files=_photo(step), headers=auth)

    master = (await client.get("/api/v1/export/master.md", headers=auth))
    assert master.status_code == 200
    assert "Braised-Leeks" in master.text
    for needle in (_sha(cover), _sha(step), settings.uploads_url_prefix, "uploads", ".jpg"):
        assert needle not in master.text, needle

    cards = await client.get("/api/v1/export/cards.pdf", headers=auth)
    assert cards.status_code == 200
    text = "\n".join(p.extract_text() for p in PdfReader(io.BytesIO(cards.content)).pages)
    assert "Braised-Leeks" in text
    for needle in (_sha(cover), _sha(step), settings.uploads_url_prefix, "uploads", ".jpg"):
        assert needle not in text, needle
    # nor is the image embedded: the PDF carries only the QR codes' image objects
    assert cover not in cards.content and step not in cards.content
