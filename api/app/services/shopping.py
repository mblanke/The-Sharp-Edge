"""Merging scaled ingredients into one shopping list.

The rule that matters: adding a second recipe must **add** to a line, never replace
it. Three tbsp of paprika from the goulash plus two from a rub is five tbsp on the
list — not two, and not two separate lines.

That needs three things, in order:

1. **Name normalisation.** Recipe names carry preparation after a comma —
   "beef chuck, cut into 1-inch cubes". You buy beef chuck. Everything before the
   first comma, lowercased and de-accented, is the merge key.
2. **Unit families.** tsp/tbsp/cup/ml are all volume; g/oz/lb are all weight; ""
   is a count. Amounts convert within a family and never across one — you cannot
   add 2 cups of stock to 400 g of beef.
3. **A display unit.** The unit of the *largest single contribution* wins, so the
   list keeps your own idiom: 1 cup + 2 tbsp reads in cups, 3 tbsp + 1 tsp in tbsp.

Amount 0 means "to taste" (CLAUDE.md §5) — those never carry a quantity and are
kept apart, because you do not buy "salt, to taste".
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field

from app.services.gf_audit import RULES as GF_RULES
from app.services.gf_audit import SHOP_ONLY, hyphenated, strip_invisible
from app.services.scaling import format_amount

__all__ = ["ShoppingLine", "merge_lines", "normalise_name", "SHOP_ONLY"]

# Everything in a family converts to the family's base unit.
_VOLUME = {"ml": 1.0, "tsp": 4.92892, "tbsp": 14.7868, "cup": 236.588}
_WEIGHT = {"g": 1.0, "oz": 28.3495, "lb": 453.592}
_FAMILIES = {"volume": _VOLUME, "weight": _WEIGHT}

# The shop tier lives in `gf_audit` with the rest of the gluten vocabulary — a recipe
# page needs to know it exists too, and a term list this file owned was a term list no
# other surface could ask about. Re-exported here because this is where callers look.


def _family_of(unit: str) -> str | None:
    for name, table in _FAMILIES.items():
        if unit in table:
            return name
    return None


# Food words that end in 's' but are already singular. A suffix rule cannot tell
# "molasses" from "limes", so the exceptions are listed rather than guessed at.
_NOT_PLURAL = {
    "asparagus", "molasses", "couscous", "hummus", "watercress", "cress", "bass",
    "chard", "swiss chard", "brussels", "greens", "grits", "oats", "capers",
}


def normalise_name(name: str) -> str:
    """'Beef chuck, cut into 1-inch cubes' → 'beef chuck'. The merge key."""
    head = name.split(",")[0]
    head = "".join(
        c for c in unicodedata.normalize("NFKD", head) if not unicodedata.combining(c)
    )
    head = re.sub(r"\([^)]*\)", " ", head)          # drop parentheticals
    head = re.sub(r"[^a-zA-Z0-9 ]+", " ", head)
    head = re.sub(r"\s+", " ", head).strip().lower()
    # "onions" and "onion" belong on one line. Never turn "asparagus" into "asparagu".
    if (
        len(head) > 3
        and head.endswith("s")
        and head not in _NOT_PLURAL
        and not head.endswith(("ss", "us", "is"))
    ):
        head = head[:-1]
    return head


@dataclass
class ShoppingLine:
    """One line of the list. `amount` is 0 for to-taste items, which never merge."""

    name: str
    amount: float = 0.0
    unit: str = ""
    to_taste: bool = False
    recipes: list[str] = field(default_factory=list)
    checked: bool = False
    #: A flag carried in from a line this one absorbed. The merge keeps the first
    #: line's name, so "beef chuck, cubed" absorbing "beef chuck, dredged in flour"
    #: lost the flour with the name — and gained it back in the other order.
    flagged: bool = False

    @property
    def key(self) -> str:
        family = _family_of(self.unit) or ("count" if not self.unit else self.unit)
        return f"{normalise_name(self.name)}|{'taste' if self.to_taste else family}"

    @property
    def ingredient(self) -> str:
        return normalise_name(self.name)

    @property
    def display(self) -> str:
        if self.to_taste or self.amount == 0:
            return "to taste"
        return format_amount(self.amount, self.unit)

    @property
    def check_gluten(self) -> bool:
        """Whether this line needs a label read.

        Deliberately blunter than `gf_audit.scan_ingredients`, in two ways.

        It applies **no cleared list**: "GF tamari" still says check it, because on a
        shopping list you are choosing between bottles and the one in your hand is not
        yet the one the recipe assumed. Clearing belongs where the ingredient is already
        in the kitchen.

        And it does not split clauses or read a note — a shopping line is one thing you
        buy, not a sentence. It does strip invisibles, because an OCR'd or pasted name
        carries them and a zero-width space used to hide "soy sauce" here while the
        recipe page still found it.
        """
        if self.flagged:
            return True
        probe = strip_invisible(self.name).lower()
        if any(term in probe for term in SHOP_ONLY):
            return True
        # Both readings of a hyphen, as the recipe audit does: "soy-sauce" is two words a
        # cook joined and "bar-ley" is one a line break split, and a list is the surface
        # where a name is most likely to be typed in a hurry.
        readings = [probe] if "-" not in probe else [probe, probe.replace("-", "")]
        return any(
            re.search(hyphenated(rule.term), text, re.I)
            for text in readings
            for rule in GF_RULES
        )


def _merge_pair(base: ShoppingLine, extra: ShoppingLine) -> ShoppingLine:
    """Add `extra` into `base`, converting within the unit family."""
    for recipe in extra.recipes:
        if recipe not in base.recipes:
            base.recipes.append(recipe)

    if base.unit == extra.unit:
        # The common case. Add directly rather than round-tripping through the
        # family base unit, which would turn 2 lb + 1 lb into 2.9999999999999996.
        base.amount += extra.amount
        return base

    family = _family_of(base.unit)
    if family is None or _family_of(extra.unit) != family:
        return base  # countables, or units that genuinely do not combine

    table = _FAMILIES[family]
    total = base.amount * table[base.unit] + extra.amount * table[extra.unit]
    # The larger single contribution decides how the total reads.
    winner = base if base.amount * table[base.unit] >= extra.amount * table[extra.unit] else extra
    base.unit = winner.unit
    base.amount = total / table[winner.unit]
    return base


def merge_lines(lines: list[ShoppingLine]) -> list[ShoppingLine]:
    """Collapse a flat list into one line per ingredient, adding quantities.

    Order is preserved by first appearance, so a list read top to bottom still
    follows the order things were added.
    """
    merged: dict[str, ShoppingLine] = {}
    order: list[str] = []
    for line in lines:
        key = line.key
        if key in merged:
            _merge_pair(merged[key], line)
            merged[key].flagged = merged[key].flagged or line.check_gluten
        else:
            merged[key] = ShoppingLine(
                name=line.name, amount=line.amount, unit=line.unit,
                to_taste=line.to_taste or line.amount == 0,
                recipes=list(line.recipes), checked=line.checked,
                flagged=line.flagged,
            )
            order.append(key)

    # A to-taste line for something already being bought by measure is absorbed:
    # one recipe wanting 1 tsp of pepper and another wanting "pepper to taste" means
    # buy pepper, and the measured amount is the more useful of the two. Never the
    # reverse — a measured line is never flattened back to "to taste".
    measured = {merged[k].ingredient for k in order if not merged[k].to_taste}
    kept = [k for k in order if not (merged[k].to_taste and merged[k].ingredient in measured)]
    for k in kept:
        if merged[k].to_taste:
            continue
        for dropped in order:
            if dropped not in kept and merged[dropped].ingredient == merged[k].ingredient:
                for recipe in merged[dropped].recipes:
                    if recipe not in merged[k].recipes:
                        merged[k].recipes.append(recipe)
    return [merged[k] for k in kept]


def as_text(lines: list[ShoppingLine], title: str = "Shopping list", group_by=None) -> str:
    """Plain text for the share sheet — AnyList, Notes, Reminders and Messages all
    take this. One item per line so list apps split it into separate entries.

    `group_by` optionally emits an aisle heading before each run, so the pasted list
    is walkable rather than a dump. Callers pass the lines already sorted.
    """
    out = [title, ""]
    current = None
    for ln in lines:
        if group_by is not None:
            heading = group_by(ln)
            if heading != current:
                if current is not None:
                    out.append("")
                out.append(heading)
                current = heading
        flag = "  (check GF)" if ln.check_gluten else ""
        out.append(f"{ln.display} {ln.name}{flag}")
    return "\n".join(out)
