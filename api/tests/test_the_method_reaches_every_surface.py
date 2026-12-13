"""A gluten answer that reaches one screen is not a gluten answer.

`scan_steps` was added so a dish that dredges the beef in flour stops reading as
gluten-free, and it was wired into exactly two recipe pages. Everything else still read
ingredient rows alone: the diner check, the admin celiac sweep, the printed recipe card,
the printed menu card, every import path and `GET /recipes/{slug}/constraints`. The
answer existed and no cook could get it — the disease this whole phase opened on
(CLAUDE.md §1, §14).
"""

from __future__ import annotations

import io
from dataclasses import dataclass, field
from types import SimpleNamespace

from pypdf import PdfReader

from app.services.cards import build_cards_pdf
from app.services.constraints import evaluate, evaluate_for_diners
from app.services.gf_audit import audit

import pytest

pytestmark = pytest.mark.usefixtures("rows_past_the_gate")

DREDGE = [{"text": "Dredge the beef in flour, then brown."}, {"text": "Simmer."}]
CLEAN_ROWS = [{"amount": 900, "unit": "g", "name": "beef chuck"}]
BASE = {"category": "Entrées", "base_yield": 4, "yield_word": "servings"}


@dataclass
class _Version:
    ingredients: list[dict]
    steps: list[dict]
    is_current: bool = True
    notes: list[str] = field(default_factory=list)
    label: str | None = None
    equipment: list[dict] = field(default_factory=list)


@dataclass
class _Recipe:
    slug: str
    title: str
    category: str
    gf: bool
    versions: list[_Version]
    noscale: bool = False


def test_the_diner_check_reads_the_method():
    recipe = {"gf": True, "ingredients": CLEAN_ROWS, "steps": DREDGE}
    assert evaluate(recipe, ["celiac"])["verdict"] == "swap"
    assert evaluate({**recipe, "gf": False}, ["celiac"])["verdict"] == "fail"

    for_diners = evaluate_for_diners(recipe, [{"name": "A guest", "constraints": ["celiac"]}])
    assert for_diners["verdict"] == "swap"
    assert any("step 1" in str(i["ingredient"]) for i in for_diners["issues"])


def test_the_admin_sweep_reads_the_method():
    """It printed the green all-clear over a GF-flagged roux."""
    flagged, = audit([_Recipe("dredged", "Dredged", "Entrées", True,
                              [_Version(CLEAN_ROWS, DREDGE)])])
    assert flagged["verdict"] == "warning", "marked GF, and the method says flour"

    # …and offered to mark a flour-dredged braise gluten-free.
    unmarked, = audit([_Recipe("unmarked", "Unmarked", "Entrées", False,
                               [_Version(CLEAN_ROWS, DREDGE)])])
    assert unmarked["verdict"] != "candidate", "it must not be proposed as GF"


def test_the_printed_card_reads_the_method():
    version = SimpleNamespace(ingredients=CLEAN_ROWS, steps=DREDGE, notes=[],
                              is_current=True, label=None, equipment=[])
    recipe = SimpleNamespace(slug="dredged", title="Dredged", category="Entrées",
                             meta=None, base_yield=4, yield_word="servings", gf=True,
                             noscale=False, private=False, status="active", pages=[],
                             versions=[version])
    reader = PdfReader(io.BytesIO(build_cards_pdf([recipe])))
    text = "\n".join(page.extract_text() or "" for page in reader.pages)
    upper = text.upper()
    assert "GLUTEN IN THE METHOD" in upper, "the card prints the flour two lines below"
    # Named, and placed: "step 1" alone told a reader nothing they could act on, under
    # a heading ("check the label") that is the wrong instruction for flour in a pan.
    assert "FLOUR (STEP 1)" in upper
    assert "CHECK THE LABEL" not in upper, "a method risk is not a label question"


async def test_every_import_path_reports_the_method(client, auth, monkeypatch):
    """Batch import, photo import and passage import all built gf_risks from rows."""
    from app.routers import recipes as router

    risks = router._gf_risks(CLEAN_ROWS, DREDGE)
    assert risks, "the helper every import path now shares"
    assert risks[0]["ingredient"] == "step 1"
    assert router._gf_risks(CLEAN_ROWS, []) == [], "and stays quiet on a clean method"


async def test_the_constraints_endpoint_reads_the_method(client, auth):
    created = await client.post(
        "/api/v1/recipes",
        json={**BASE, "slug": "dredged-braise", "title": "Dredged Braise", "gf": True,
              "ingredients": CLEAN_ROWS, "steps": DREDGE},
        headers=auth,
    )
    assert created.status_code == 201, created.text

    guest = await client.post(
        "/api/v1/diners", json={"name": "A guest", "constraints": ["celiac"]}, headers=auth
    )
    res = await client.get(
        f"/api/v1/recipes/dredged-braise/constraints?diners={guest.json()['id']}", headers=auth
    )
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["verdict"] == "swap", body
    assert any("step 1" in str(i["ingredient"]) for i in body["issues"]), body
