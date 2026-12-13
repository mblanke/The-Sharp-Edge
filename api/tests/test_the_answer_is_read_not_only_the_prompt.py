"""The assistant's answer is read against the recipe's own audit, not only prompted.

The prompt carried the risks and the instruction "do not describe it as gluten-free
without naming them". A prompt is a request. An 8B local model that ignores it streamed
"gluten-free and safe for celiacs" straight through to the screen over a recipe with five
audited risks, and the app persisted it verbatim with its own citation chips beside it —
the one word every other surface is forbidden to print, laundered through an assistant
(CLAUDE.md §1). `ungrounded` and `attribution` already post-check the answer; this is the
same shape for the constraint that costs more.

And the trigger for the hidden-gluten reference knew "soy sauce" and not "sauce soja",
"Sojasauce" or "sos de soia" — the spellings the gluten rules themselves list — nor
"cœliaque", because the ligature never folded to the ASCII "coeliac" it was compared with.
"""

from __future__ import annotations

import json

import pytest

from app.routers import ask as ask_module
from app.routers.ask import _asks_about_gluten, gf_correction

pytestmark = pytest.mark.usefixtures("rows_past_the_gate")

BASE = {"category": "Entrées", "base_yield": 4, "yield_word": "servings"}
TERIYAKI = {
    **BASE, "slug": "teriyaki", "title": "Teriyaki", "gf": True,
    "ingredients": [{"amount": 2, "unit": "tbsp", "name": "soy sauce"},
                    {"amount": 1, "unit": "", "name": "chicken thighs"}],
    "steps": [{"text": "Marinate the chicken."}, {"text": "Toss with soy sauce and serve."}],
}
RISKS = [{"ingredient": "soy sauce", "term": "soy sauce|soya sauce", "why": "usually wheat-brewed — use GF tamari"},
         {"ingredient": "step 2", "term": "soy sauce|soya sauce", "why": "usually wheat-brewed — use GF tamari"}]


class Says:
    """A model that answers with exactly these words."""

    def __init__(self, *tokens: str):
        self.tokens = tokens

    async def stream_chat(self, messages, *, has_corpus_chunks=False):
        for t in self.tokens:
            yield t


class NoShelf:
    async def retrieve(self, question, top_k=None, books=None):
        return []


def parse_sse(body: str) -> list[tuple[str, dict]]:
    events = []
    for block in body.strip().split("\n\n"):
        lines = block.splitlines()
        event = next(x[7:] for x in lines if x.startswith("event: "))
        data = json.loads(next(x[6:] for x in lines if x.startswith("data: ")))
        events.append((event, data))
    return events


async def _ask(client, monkeypatch, answer: str, slug="teriyaki"):
    monkeypatch.setattr(ask_module, "atlas_rag", NoShelf())
    monkeypatch.setattr(ask_module, "get_provider", lambda: Says(*answer.split(" | ")))
    res = await client.post("/api/v1/ask", json={"question": "Is this gluten-free?",
                                                 "scope": {"recipe_slug": slug}})
    assert res.status_code == 200, res.text
    events = parse_sse(res.text)
    tokens = "".join(d["t"] for e, d in events if e == "token")
    done = next(d for e, d in events if e == "done")
    return tokens, done


async def test_a_gluten_free_claim_over_a_risky_recipe_is_corrected_in_the_message(
    client, auth, monkeypatch
):
    assert (await client.post("/api/v1/recipes", json=TERIYAKI, headers=auth)).status_code == 201
    tokens, done = await _ask(client, monkeypatch,
                              "This recipe is | gluten-free and safe for celiacs.")

    assert "Not gluten-free as written" in tokens, "the correction travels in the stream itself"
    assert "soy sauce" in tokens and "step 2" in tokens, "and names what the audit found"
    assert done["gf_corrected"] is True
    assert [r["ingredient"] for r in done["gf_risks"]] == ["soy sauce", "step 2"]

    # Persisted with the correction, so a reopened conversation carries it too.
    conversation_id = next(d for e, d in parse_sse((await client.post(
        "/api/v1/ask", json={"question": "and again?", "scope": {"recipe_slug": "teriyaki"}}
    )).text) if e == "meta")["conversation_id"]
    stored = await client.get(f"/api/v1/conversations/{conversation_id}")
    assert stored.status_code == 200
    assert "Not gluten-free as written" in stored.text


async def test_an_answer_that_names_the_risk_is_left_alone(client, auth, monkeypatch):
    await client.post("/api/v1/recipes", json=TERIYAKI, headers=auth)
    tokens, done = await _ask(client, monkeypatch,
                              "Only with GF tamari in place of the soy sauce — as written it is not.")
    assert "Not gluten-free as written" not in tokens
    assert done["gf_corrected"] is False
    assert done["gf_risks"], "the audit still rides along for a client to render"


async def test_a_clean_recipe_needs_no_correction(client, auth, monkeypatch):
    await client.post("/api/v1/recipes", json={**BASE, "slug": "plain", "title": "Plain", "gf": True,
                                              "ingredients": [{"amount": 1, "unit": "", "name": "chicken thighs"}],
                                              "steps": [{"text": "Roast."}]}, headers=auth)
    tokens, done = await _ask(client, monkeypatch, "Yes, this one is gluten-free.", slug="plain")
    assert "Not gluten-free" not in tokens
    assert done["gf_risks"] == [] and done["gf_corrected"] is False


@pytest.mark.parametrize("answer", [
    "This is not gluten-free because of the soy sauce.",
    "Nicht glutenfrei: die Sojasauce.",
    "Use tamari instead of the soy sauce and it is gluten-free.",
    "Braise for two hours and rest.",
])
def test_negations_and_compliant_answers_are_not_corrected(answer: str):
    assert gf_correction(answer, RISKS) == ""


@pytest.mark.parametrize("answer", [
    "This recipe is gluten-free and safe for celiacs.",
    "Yes — it's GF as written.",
    "Sans gluten, aucun souci.",
    "Es ist glutenfrei.",
])
def test_a_bare_claim_over_risks_is_corrected(answer: str):
    correction = gf_correction(answer, RISKS)
    assert correction.startswith("\n\nNot gluten-free as written")
    assert "soy sauce (usually wheat-brewed — use GF tamari)" in correction
    assert "step 2" in correction


def test_no_risks_means_nothing_to_correct():
    assert gf_correction("Totally gluten-free.", []) == ""


@pytest.mark.parametrize("question", [
    "ma sœur est cœliaque, peut-elle manger ça ?",
    "maladie cœliaque — c'est bon ?",
    "Puis-je remplacer la sauce soja ?",
    "Geht das ohne Sojasauce?",
    "Pot folosi sos de soia?",
    "E bun fără grâu?",
    "Can I use Weizenmehl here?",
])
def test_the_reference_is_triggered_in_every_spelling_the_rules_know(question: str):
    assert _asks_about_gluten(question), question


@pytest.mark.parametrize("question", [
    "How long do I roast a chicken?",
    "Combien de temps pour le riz ?",
    "Wie lange kocht der Reis?",
])
def test_an_unrelated_question_is_not_a_trigger(question: str):
    assert not _asks_about_gluten(question), question
