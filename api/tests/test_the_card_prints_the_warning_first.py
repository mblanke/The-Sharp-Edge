"""The one line on a printed card that overflow must never take.

A card outlives the software and is read at a counter with no app to ask. The eyebrow
prints "GF" from the owner's own flag, so a hidden-gluten risk has to be named beside
it (CLAUDE.md §1, §10). It was printed last — after the ingredients, the method and the
notes — so on a long recipe it was the first thing dropped, and `section()` did not
check for room while `line()` did, which left the heading "CHECK THE LABEL" over a QR
code with nothing under it.
"""

from __future__ import annotations

import io
from types import SimpleNamespace

from pypdf import PdfReader

from app.services.cards import build_cards_pdf


def _long_recipe():
    """More method than a 4.5 × 6.75 card can hold, which is the failing shape."""
    version = SimpleNamespace(
        ingredients=[{"amount": 2, "unit": "tbsp", "name": "soy sauce"},
                     {"amount": 900, "unit": "g", "name": "beef chuck"}],
        steps=[{"text": f"Step {i}: " + "simmer gently and skim the surface. " * 3}
               for i in range(1, 26)],
        notes=["A note that also runs on for a while. " * 4],
        is_current=True, label=None, equipment=[],
    )
    return SimpleNamespace(
        slug="long-braise", title="A Very Long Braise", category="Entrées",
        meta=None, base_yield=4, yield_word="servings", gf=True, noscale=False,
        private=False, status="active", pages=[], versions=[version],
    )


def _text(recipe) -> str:
    reader = PdfReader(io.BytesIO(build_cards_pdf([recipe])))
    return "\n".join(page.extract_text() or "" for page in reader.pages)


def test_the_warning_survives_a_card_that_overflows():
    text = _text(_long_recipe())
    assert "continues in the app" in text, (
        "this recipe has to actually overflow, or the test proves nothing"
    )
    assert "CHECK THE LABEL" in text.upper(), "the card asserts GF and must say why not"
    assert "soy sauce" in text, "and name the ingredient"


def test_the_warning_is_printed_before_the_method_it_would_be_cut_after():
    """Order is the fix, not luck.

    Printed last it sat behind twenty-five steps and a long note, so it was the first
    thing the card dropped. Printed under the eyebrow that claims GF, it cannot be.
    """
    upper = _text(_long_recipe()).upper()
    assert upper.index("CHECK THE LABEL") < upper.index("METHOD"), (
        "the warning has to come before the content that pushes it off the card"
    )


def test_the_heading_never_prints_without_its_line():
    """A heading with nothing under it is worse than no heading at all."""
    text = _text(_long_recipe())
    head = text.upper().index("CHECK THE LABEL")
    after = text[head + len("CHECK THE LABEL"):]
    assert "soy sauce" in after, "the heading has to be followed by what it is about"


def test_a_clean_recipe_prints_no_warning():
    clean = _long_recipe()
    clean.versions[0].ingredients = [{"amount": 900, "unit": "g", "name": "beef chuck"}]
    assert "CHECK THE LABEL" not in _text(clean).upper()
