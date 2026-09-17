"""RFC-7807 bodies for every error the app raises (app/problems.py).

A pydantic validator that raises a plain ``ValueError`` puts the exception object
in the error's ``ctx``. Before the encoder was added the 422 handler tried to JSON
that object and the request ended as a 500 with no body — the one error a client
could have fixed was the one it could not read.
"""

from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from pydantic import BaseModel, field_validator

from app.problems import PROBLEM_MEDIA, install_problem_handlers


class Probe(BaseModel):
    name: str

    @field_validator("name")
    @classmethod
    def _not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("a probe needs a name")
        return value


def _probe_app() -> FastAPI:
    app = FastAPI()
    install_problem_handlers(app)

    @app.post("/probe")
    async def probe(payload: Probe):
        return {"name": payload.name}

    return app


async def test_a_validator_value_error_is_a_422_problem():
    transport = ASGITransport(app=_probe_app())
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        res = await client.post("/probe", json={"name": "   "})
    assert res.status_code == 422, res.text
    assert res.headers["content-type"] == PROBLEM_MEDIA
    body = res.json()
    assert body["status"] == 422
    assert body["title"] == "Unprocessable Entity"
    (error,) = body["errors"]
    assert error["loc"] == ["body", "name"]
    assert "a probe needs a name" in error["msg"]
    # the exception object in `ctx` became its message
    assert error["ctx"] == {"error": "a probe needs a name"}


async def test_an_ordinary_validation_error_still_reads_the_same():
    transport = ASGITransport(app=_probe_app())
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        res = await client.post("/probe", json={})
    assert res.status_code == 422
    body = res.json()
    assert body["detail"] == "Request validation failed"
    assert body["errors"][0]["type"] == "missing"
    assert body["errors"][0]["loc"] == ["body", "name"]


async def test_the_real_app_survives_a_validator_value_error(client, auth):
    """The diner schema is the app's own validator that raises; its 422 must carry
    the offending name so the client can show it."""
    res = await client.post(
        "/api/v1/diners", json={"name": "A", "constraints": ["keto"]}, headers=auth
    )
    assert res.status_code == 422, res.text
    assert res.headers["content-type"] == PROBLEM_MEDIA
    assert "keto" in res.json()["errors"][0]["msg"]
