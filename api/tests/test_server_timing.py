"""Every response says how long the api itself took (docs/next-version.md, slice 2)."""

import re


async def test_healthz_carries_server_timing(client):
    res = await client.get("/api/v1/healthz")
    assert re.fullmatch(r"app;dur=\d+(\.\d+)?", res.headers["server-timing"])


async def test_error_responses_carry_it_too(client):
    res = await client.get("/api/v1/recipes/no-such-recipe")
    assert res.status_code == 404
    assert res.headers["server-timing"].startswith("app;dur=")
