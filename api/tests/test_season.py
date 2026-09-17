"""What is in season (services/season.py)."""

from __future__ import annotations

from app.services.season import CALENDAR, REGIONS, in_season, months_for, score, season_term, whats_good


def test_calendar_is_well_formed():
    seen = set()
    for term, months in CALENDAR:
        assert term == term.strip().lower() and term not in seen
        seen.add(term)
        assert months and all(1 <= m <= 12 for m in months)


def test_specific_terms_first_and_unknowns_are_none():
    assert season_term("sweet potatoes, cubed") == "sweet potato"
    assert season_term("wild leeks") == "wild leek"
    assert season_term("beef chuck") is None
    assert in_season("beef chuck", 7) is None
    assert in_season("asparagus", 13) is None


def test_regions_shift_and_flatten():
    assert months_for("asparagus") == [4, 5, 6]
    assert months_for("asparagus", "southern-temperate") == [10, 11, 12]
    assert months_for("asparagus", "tropical") == list(range(1, 13))
    assert months_for("leek", "southern-temperate") == [3, 4, 5, 6, 7, 8, 9]
    assert "northern-temperate" in REGIONS


def test_score_and_whats_good():
    rows = [{"name": "asparagus"}, {"name": "leeks"}, {"name": "beef"}]
    assert score(rows, 5) == {"in": 1, "out": 1, "unknown": 1, "out_names": ["leeks"]}
    assert "asparagus" in whats_good(5) and "pumpkin" not in whats_good(5)
    assert whats_good(13) == []
