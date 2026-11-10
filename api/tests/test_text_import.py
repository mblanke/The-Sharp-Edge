"""Pasted recipe text → notebook draft.

The fixture is the shape a chat assistant writes a recipe in: an intro paragraph,
ALL-CAPS section headers, bulleted ingredients with spelled-out units, numbered steps
whose time trails in brackets, and labelled notes. It must structure with no model
call — the fallback costs seconds and a recipe this regular should cost nothing.
"""

import pytest

import app.services.passage_import as passage_module
from app.services.passage_import import parse_passage

PASTED = """
Harvest Baked Rigatoni
A fall baked pasta with beef and Italian sausage, roasted cauliflower and sage. It has a fontina and ricotta layer and a crisp sage-butter crumb top. Fills a 23×33 cm dish. About 1 hour 20 minutes.

INGREDIENTS
• 500 grams rigatoni
• 700 grams cauliflower, small florets
• 4 tablespoons olive oil (divided)
• 2.5 teaspoons kosher salt (divided)
• 1 teaspoons black pepper
• 450 grams lean ground beef
• 450 grams mild Italian sausage, casings removed
• 1 large onion, diced
• 2 carrots, finely diced
• 5 garlic cloves, minced
• 3 tablespoons tomato paste
• 2 tablespoons fresh sage, chopped (plus 12 whole leaves)
• 1 tablespoons fresh thyme leaves
• 0.5 teaspoons red pepper flakes
• 125 milliliters dry red wine
• 2 crushed tomatoes (796 ml cans)
• 250 milliliters beef or chicken stock
• 150 grams baby spinach
• 475 grams ricotta
• 1 large egg
• 80 grams Parmesan, grated (divided)
• 0.3 teaspoons ground nutmeg
• 200 grams mozzarella, grated
• 150 grams fontina, grated
• 2 tablespoons butter
• 50 grams panko breadcrumbs

STEPS
1. Roast the cauliflower: Heat the oven to 220°C. Toss the cauliflower with 2 tbsp of the olive oil and 1 tsp of the salt; spread on a sheet pan and roast, tossing once, until browned at the edges. Start a large pot of salted water.
2. Brown the meats: Meanwhile, in a large Dutch oven over high heat, brown the beef and sausage in the remaining oil, breaking them up. Add the onion, carrots, the rest of the salt and the pepper; cook until the onion softens.
3. Build the sauce: Stir in the garlic, tomato paste, sage, thyme and red pepper flakes for 2 minutes. Add the wine and reduce by half. Add the tomatoes and stock; simmer partly covered. Stir in the spinach at the end until wilted. (15 minutes)
4. Par-cook the pasta: Cook the rigatoni 3 minutes short of the package time. Drain. (8 minutes)
5. Combine: Lower the oven to 190°C. Fold the pasta and roasted cauliflower into the sauce; it should look a little loose. Separately, mix the ricotta, egg, half the Parmesan and the nutmeg.
6. Layer: In a 23×33 cm dish: half the pasta, dollops of ricotta mix, half the mozzarella and fontina, the rest of the pasta, then the remaining cheeses.
7. Bake covered; make crumbs: Cover tightly with foil and bake. Meanwhile, melt the butter in a small pan, fry the whole sage leaves 30 seconds until crisp, then lift them out. Toss the panko and the remaining Parmesan in the sage butter. (20 minutes)
8. Crumb, bake, rest: Uncover, scatter the crumbs over the top and bake until golden and bubbling. Crumble the fried sage over and rest 10 minutes before cutting. (16 minutes)

NOTES
Seasoning: sausage brands vary in how salty they are, so taste the sauce before you add any more salt.

Swaps: smoked mozzarella works in place of the fontina. You can leave the spinach out entirely if you like.

Leftovers: keeps 4 days in the fridge. Frozen portions keep 3 months.
"""


def test_a_pasted_chat_recipe_structures_deterministically():
    draft = parse_passage(PASTED)

    assert draft.title == "Harvest Baked Rigatoni"
    assert len(draft.ingredients) == 26
    first = draft.ingredients[0]
    assert (first.amount, first.unit, first.name) == (500, "g", "rigatoni")
    oil = draft.ingredients[2]
    assert (oil.amount, oil.unit) == (4, "tbsp")
    assert oil.name.startswith("olive oil")
    assert draft.ingredients[6].name == "mild Italian sausage, casings removed"
    # no bullet survives into a name, and no header becomes a row or a section
    assert not any("•" in i.name for i in draft.ingredients)
    assert all(i.section is None for i in draft.ingredients)

    assert len(draft.steps) == 8
    assert draft.steps[0].text.startswith("Roast the cauliflower:")
    # a trailing "(15 minutes)" is the step's own time, not the "2 minutes" inside it
    assert [s.timer_seconds for s in draft.steps][2:4] == [900, 480]
    assert draft.steps[6].timer_seconds == 1200
    assert draft.steps[7].timer_seconds == 960
    assert not draft.steps[2].text.rstrip().endswith("(15 minutes)")

    # everything under NOTES is a note, not a ninth step
    assert len(draft.notes) == 3
    assert draft.notes[0].startswith("Seasoning:")


async def test_the_model_is_never_asked_for_a_recipe_this_regular(monkeypatch):
    async def boom(*_a, **_k):  # pragma: no cover - the assertion is that it never runs
        raise AssertionError("the deterministic path should have been enough")

    monkeypatch.setattr(passage_module, "_complete", boom)
    draft = await passage_module.passage_to_draft(PASTED)
    assert len(draft.ingredients) == 26


async def test_endpoint_returns_a_public_draft_with_its_gluten_risks(client, auth):
    body = {"text": PASTED}
    assert (await client.post("/api/v1/recipes/parse-text", json=body)).status_code == 401

    res = await client.post("/api/v1/recipes/parse-text", json=body, headers=auth)
    assert res.status_code == 200
    out = res.json()
    # the cook's own text, not the copyrighted shelf: no private flag, no source line
    assert out["private"] is False
    assert out["source"] is None
    assert out["draft"]["title"] == "Harvest Baked Rigatoni"
    assert len(out["draft"]["steps"]) == 8
    flagged = " ".join(str(r) for r in out["gf_risks"]).lower()
    assert "rigatoni" in flagged
    assert "panko" in flagged


@pytest.mark.parametrize("text", ["", "too short"])
async def test_endpoint_refuses_text_too_short_to_be_a_recipe(client, auth, text):
    res = await client.post("/api/v1/recipes/parse-text", json={"text": text}, headers=auth)
    assert res.status_code == 422
