"""The sharp edge itself: when a knife is due for the stones.

A knife carries its steel and a log of sessions (sharpen, hone, strop). The rule is
small and worth agreeing on across devices: a sharpening interval that depends on the
steel, a shorter honing interval, and a cook count since the last sharpening that
brings the date forward for a knife that is used every night. Dates are ISO calendar
days; nothing here needs a clock finer than that.

Pure and fixture-pinned (`shared/fixtures/knives.*.json`) with Swift and TypeScript
ports (CLAUDE.md §14).
"""

from __future__ import annotations

from datetime import date

#: Days between sharpenings, by steel family. Unknown steel takes the default.
SHARPEN_INTERVAL_DAYS: dict[str, int] = {
    "carbon": 90,
    "stainless": 120,
    "powder": 180,
    "ceramic": 365,
}
DEFAULT_SHARPEN_INTERVAL_DAYS = 120
HONE_INTERVAL_DAYS = 14
#: Cooks since the last sharpening after which the stones are due regardless of date.
COOKS_BETWEEN_SHARPENINGS = 40

STEEL_FAMILIES: list[tuple[str, list[str]]] = [
    ("powder", ["sg2", "r2", "zdp", "hap40", "srs", "powder", "magnacut", "s35vn", "s30v", "cpm"]),
    ("carbon", ["carbon", "white", "blue", "aogami", "shirogami", "1095", "52100", "52100"]),
    ("ceramic", ["ceramic", "zirconia"]),
    ("stainless", ["stainless", "vg10", "vg-10", "aus", "x50", "molybdenum", "inox", "ginsan", "g3", "aeb", "14c28n", "440"]),
]


def steel_family(steel: str | None) -> str:
    """Classify a free-text steel ("Blue #2", "VG-10", "SG2") into a family."""
    s = (steel or "").strip().lower()
    if not s:
        return "unknown"
    for family, terms in STEEL_FAMILIES:
        if any(t in s for t in terms):
            return family
    return "unknown"


def _parse(day: str | None) -> date | None:
    if not day:
        return None
    try:
        return date.fromisoformat(str(day)[:10])
    except ValueError:
        return None


def _last(sessions: list[dict], kinds: tuple[str, ...]) -> date | None:
    best: date | None = None
    for s in sessions:
        if str(s.get("kind") or "") not in kinds:
            continue
        d = _parse(s.get("at"))
        if d is not None and (best is None or d > best):
            best = d
    return best


def status(knife: dict, sessions: list[dict], today: str, cooks_since_sharpen: int = 0) -> dict:
    """`{sharpen_due, hone_due, days_since_sharpen, days_since_hone, next_sharpen_in_days,
    interval_days, reason}` for a knife `{steel?}` and its sessions `[{at, kind}]`."""
    now = _parse(today)
    if now is None:
        raise ValueError("today must be an ISO date")
    family = steel_family(knife.get("steel"))
    interval = SHARPEN_INTERVAL_DAYS.get(family, DEFAULT_SHARPEN_INTERVAL_DAYS)
    last_sharpen = _last(sessions, ("sharpen",))
    last_hone = _last(sessions, ("hone", "strop", "sharpen"))
    days_sharpen = (now - last_sharpen).days if last_sharpen else None
    days_hone = (now - last_hone).days if last_hone else None
    cooks = max(0, int(cooks_since_sharpen or 0))

    if last_sharpen is None:
        sharpen_due, reason = True, "never sharpened"
    elif days_sharpen is not None and days_sharpen >= interval:
        sharpen_due, reason = True, f"{days_sharpen} days since the stones"
    elif cooks >= COOKS_BETWEEN_SHARPENINGS:
        sharpen_due, reason = True, f"{cooks} cooks since the stones"
    else:
        sharpen_due, reason = False, ""
    hone_due = not sharpen_due and (days_hone is None or days_hone >= HONE_INTERVAL_DAYS)
    if hone_due and not reason:
        reason = "due for a hone" if days_hone is not None else "never honed"
    by_date = None if days_sharpen is None else interval - days_sharpen
    by_cooks = None
    if last_sharpen is not None and cooks:
        # one cook a day is the assumption behind the cook threshold
        by_cooks = COOKS_BETWEEN_SHARPENINGS - cooks
    candidates = [x for x in (by_date, by_cooks) if x is not None]
    next_in = None if not candidates else max(0, min(candidates))
    return {
        "family": family,
        "interval_days": interval,
        "sharpen_due": sharpen_due,
        "hone_due": hone_due,
        "days_since_sharpen": days_sharpen,
        "days_since_hone": days_hone,
        "next_sharpen_in_days": next_in,
        "reason": reason,
    }
