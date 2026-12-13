"""A translated recipe still scans for everything the original did.

`apply_lines` replaces every ingredient name with the model's words, so the audit run
afterwards read the model's vocabulary: "Sojasauce" back as "umami seasoning sauce" removed
the risk, and the `gf_risks` the route returned beside it were the only thing that knew.
The web editor showed them once; the iPad decoded no such field, replaced its rows, and
saved a clean recipe that a celiac diner check then passed as `ok`. No model output may
lower a risk (CLAUDE.md §1).

So the rows carry their own evidence: a flagged ingredient keeps its original name in the
note, a flagged step keeps the word the rule found, and the stored translation returns the
original rows' risks beside its words, as the ad-hoc route always did.
"""

from __future__ import annotations

import pytest

from app.services.gf_audit import risks_for
from app.services.translate import carry_risks

pytestmark = pytest.mark.usefixtures("rows_past_the_gate")

ORIGINAL = {
    "title": "Braten",
    "meta": None,
    "ingredients": [
        {"amount": 2, "unit": "tbsp", "name": "Sojasauce"},
        {"amount": 200, "unit": "g", "name": "Weizenmehl", "note": "Type 405"},
        {"amount": 1, "unit": "", "name": "Zwiebel"},
    ],
    "steps": [
        {"text": "Das Fleisch in Weizenmehl wenden.", "timer_seconds": None},
        {"text": "Zwei Stunden schmoren.", "timer_seconds": 7200},
    ],
    "notes": [],
}
PARAPHRASED = {
    **ORIGINAL,
    "title": "Braise",
    "ingredients": [
        {"amount": 2, "unit": "tbsp", "name": "umami seasoning sauce"},
        {"amount": 200, "unit": "g", "name": "fine white powder", "note": "Type 405"},
        {"amount": 1, "unit": "", "name": "onion"},
    ],
    "steps": [
        {"text": "Turn the meat in the fine powder.", "timer_seconds": None},
        {"text": "Braise for two hours.", "timer_seconds": 7200},
    ],
}


def _terms(body: dict) -> set[str]:
    return {r["term"] for r in risks_for(body["ingredients"], body["steps"])}


def test_the_paraphrase_alone_would_scan_clean():
    """The premise: the model's words carry no risk of their own."""
    assert risks_for(PARAPHRASED["ingredients"], PARAPHRASED["steps"]) == []


def test_every_risk_of_the_original_survives_into_the_translation():
    out = carry_risks(ORIGINAL, PARAPHRASED)
    assert _terms(ORIGINAL) <= _terms(out), "a paraphrase lowered a risk"

    rows = out["ingredients"]
    assert rows[0]["name"] == "umami seasoning sauce", "the translation is kept"
    assert rows[0]["note"] == "orig. Sojasauce"
    assert rows[1]["note"] == "Type 405 · orig. Weizenmehl", "a note already there is kept too"
    assert "note" not in rows[2], "a clean row is not annotated"
    assert out["steps"][0]["text"] == "Turn the meat in the fine powder. (orig. Weizenmehl)"
    assert out["steps"][1]["text"] == "Braise for two hours."
    assert out["steps"][1]["timer_seconds"] == 7200, "quantities and timers ride through"


def test_an_untranslated_row_is_not_annotated():
    """A blank line from the model falls back to the original, which needs no reminder."""
    same = {**ORIGINAL, "ingredients": [dict(i) for i in ORIGINAL["ingredients"]],
            "steps": [dict(s) for s in ORIGINAL["steps"]]}
    out = carry_risks(ORIGINAL, same)
    assert out["ingredients"][0].get("note") is None
    assert out["steps"][0]["text"] == ORIGINAL["steps"][0]["text"]


async def test_the_stored_translation_returns_the_original_rows_risks(client, auth, monkeypatch):
    async def paraphrase(payload, target):
        return {"title": "Braise", "meta": None,
                "ingredients": [{**i, "name": "sauce umami"} for i in payload["ingredients"]],
                "steps": payload["steps"], "notes": payload["notes"]}

    monkeypatch.setattr("app.services.translate.translate_recipe", paraphrase)
    res = await client.post(
        "/api/v1/recipes",
        json={"slug": "sos-braise", "title": "Sos", "category": "Entrées", "base_yield": 4,
              "yield_word": "servings", "gf": True,
              "ingredients": [{"amount": 2, "unit": "tbsp", "name": "soy sauce"}],
              "steps": [{"text": "Cook."}], "notes": []},
        headers=auth,
    )
    assert res.status_code == 201, res.text

    made = await client.post("/api/v1/recipes/sos-braise/translations/fr", headers=auth)
    assert made.status_code == 200, made.text
    assert [r["ingredient"] for r in made.json()["gf_risks"]] == ["soy sauce"]
    assert made.json()["ingredients"][0]["name"] == "sauce umami"

    read = await client.get("/api/v1/recipes/sos-braise/translations/fr")
    assert read.status_code == 200
    assert [r["ingredient"] for r in read.json()["gf_risks"]] == ["soy sauce"], (
        "the cached read carries the same risks as the write")
