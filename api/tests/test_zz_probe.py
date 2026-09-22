"""Scratch probe — not a real test. Delete after the run."""
from __future__ import annotations

import pytest

from app.services.gf_audit import scan_ingredients, scan_steps
from app.services.translate import apply_lines


def test_translate_launders_the_name():
    original = {
        "title": "Rindfleisch mit Sojasauce",
        "meta": None,
        "ingredients": [
            {"amount": 2, "unit": "tbsp", "name": "Sojasauce"},
            {"amount": 500, "unit": "g", "name": "Rindfleisch"},
        ],
        "steps": [{"text": "Alles vermengen."}],
        "notes": [],
    }
    print("ORIGINAL RISKS:", scan_ingredients(original["ingredients"]))
    # a plausible reply from a local instruct model
    merged = ["Beef with dark sauce", "", "dark savoury sauce", "beef", "Mix everything.", ]
    translated = apply_lines(original, merged)
    print("TRANSLATED NAMES:", [i["name"] for i in translated["ingredients"]])
    print("TRANSLATED RISKS:", scan_ingredients(translated["ingredients"]))


@pytest.mark.anyio
async def test_translate_endpoint_returns_risks(client, auth, monkeypatch):
    import app.services.translate as tr

    async def fake(payload, target):
        return apply_lines(payload, ["Beef with dark sauce", "", "dark savoury sauce",
                                     "beef", "Mix everything."])

    monkeypatch.setattr(tr, "translate_recipe", fake)
    res = await client.post(
        "/api/v1/recipes/translate",
        headers=auth,
        json={
            "target": "en",
            "title": "Rindfleisch mit Sojasauce",
            "ingredients": [
                {"amount": 2, "unit": "tbsp", "name": "Sojasauce"},
                {"amount": 500, "unit": "g", "name": "Rindfleisch"},
            ],
            "steps": [{"text": "Alles vermengen."}],
            "notes": [],
        },
    )
    body = res.json()
    print("STATUS", res.status_code)
    print("RESPONSE KEYS", sorted(body))
    print("gf_risks:", body.get("gf_risks"))
    print("ingredients:", body.get("ingredients"))
