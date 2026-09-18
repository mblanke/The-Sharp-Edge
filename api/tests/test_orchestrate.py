"""Two or three recipes ending together (services/orchestrate.py)."""

from __future__ import annotations

from app.services.orchestrate import (
    DEFAULT_STEP_SECONDS,
    current_entry,
    orchestrate,
    step_durations,
)


def _step(text, timer=None):
    d = {"text": text}
    if timer is not None:
        d["timer_seconds"] = timer
    return d


BRAISE = {"slug": "goulash", "title": "Goulash", "steps": [_step("Brown", 600), _step("Simmer", 7200)]}
SALAD = {"slug": "salad", "title": "Salad", "steps": [_step("Chop"), _step("Dress")]}


def test_an_untimed_step_takes_the_default_and_a_zero_timer_is_still_a_timer():
    assert step_durations([_step("a"), _step("b", 30)]) == [DEFAULT_STEP_SECONDS, 30]
    assert step_durations([_step("a", 0)]) == [0]
    assert step_durations([_step("a")], default_seconds=60) == [60]


def test_each_recipe_ends_at_the_table_and_the_longest_sets_the_total():
    t = orchestrate([BRAISE, SALAD])
    assert t["total_seconds"] == 7800
    last = {e["slug"]: e for e in t["entries"]}
    # Every recipe's final step finishes at offset 0.
    for slug in ("goulash", "salad"):
        tail = [e for e in t["entries"] if e["slug"] == slug][-1]
        assert tail["start_offset"] + tail["duration_seconds"] == 0
    assert last  # both recipes are represented


def test_entries_are_sorted_by_start_then_recipe_order_then_step():
    t = orchestrate([BRAISE, SALAD])
    offsets = [e["start_offset"] for e in t["entries"]]
    assert offsets == sorted(offsets)
    assert t["entries"][0]["slug"] == "goulash"  # the braise starts first
    salad = [e for e in t["entries"] if e["slug"] == "salad"]
    assert [e["step_index"] for e in salad] == [0, 1]


def test_timed_reports_where_the_duration_came_from():
    t = orchestrate([{"slug": "x", "title": "X", "steps": [_step("a"), _step("b", 0)]}])
    assert [e["timed"] for e in t["entries"]] == [False, True]


def test_nothing_to_plan_and_a_recipe_with_no_steps():
    assert orchestrate([]) == {"entries": [], "total_seconds": 0}
    t = orchestrate([{"slug": "empty", "title": "Empty", "steps": []}, SALAD])
    assert [e["slug"] for e in t["entries"]] == ["salad", "salad"]
    assert t["total_seconds"] == 2 * DEFAULT_STEP_SECONDS


def test_current_entry_walks_the_timeline():
    t = orchestrate([BRAISE])
    target = 10_000_000
    assert current_entry(t, target, target - 7_801_000) == -1   # before the first step
    assert current_entry(t, target, target - 7_800_000) == 0    # exactly on the boundary
    assert current_entry(t, target, target - 7_000_000) == 1
    assert current_entry(t, target, target + 5_000) == 1        # after plating, stays on the last
    assert current_entry({"entries": []}, target, target) == -1
