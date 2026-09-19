"""A translation may raise a gluten risk and may never lower one.

`translate.apply_lines` replaces every ingredient name with the model's words, so an
audit run after translation reads the model's vocabulary rather than the recipe's. A
German "Sojasauce" coming back as "umami sauce" is not matched by any rule, and the
warning disappears — a model silently lowering a gluten warning, which is the single
thing it must never do (CLAUDE.md §1).

The rules cannot un-paraphrase a name. So the risks are taken before the model runs and
travel with the result, and this pins that they do.
"""

from __future__ import annotations

import pytest

from app.services import translate as translate_service


@pytest.mark.anyio
async def test_a_paraphrased_ingredient_keeps_the_original_warning(client, auth, monkeypatch):
    async def bland(payload: dict, target: str) -> dict:
        """A model that renders every risky name as something the rules do not know."""
        out = dict(payload)
        out["ingredients"] = [{**i, "name": "umami sauce"} for i in payload["ingredients"]]
        return out

    monkeypatch.setattr(translate_service, "translate_recipe", bland)

    body = {
        "title": "Marinade", "meta": None,
        "ingredients": [{"amount": 2, "unit": "tbsp", "name": "Sojasauce"}],
        "steps": [{"text": "Verrühren."}], "notes": [], "target": "en",
    }
    r = await client.post("/api/v1/recipes/translate", json=body, headers=auth)
    assert r.status_code == 200, r.text
    out = r.json()

    # The model did paraphrase it away...
    assert out["ingredients"][0]["name"] == "umami sauce"
    # ...and the warning survived anyway, naming the word the cook actually wrote.
    assert [x["ingredient"] for x in out["gf_risks"]] == ["Sojasauce"]


@pytest.mark.anyio
async def test_a_clean_recipe_translates_with_no_warning(client, auth, monkeypatch):
    async def passthrough(payload: dict, target: str) -> dict:
        return dict(payload)

    monkeypatch.setattr(translate_service, "translate_recipe", passthrough)

    body = {
        "title": "Salat", "meta": None,
        "ingredients": [{"amount": 2, "unit": "", "name": "Gurken"}],
        "steps": [{"text": "Hobeln."}], "notes": [], "target": "en",
    }
    r = await client.post("/api/v1/recipes/translate", json=body, headers=auth)
    assert r.json()["gf_risks"] == []
