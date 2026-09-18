"""When a knife is due for the stones (services/knives.py)."""

from __future__ import annotations

import pytest

from app.services.knives import COOKS_BETWEEN_SHARPENINGS, HONE_INTERVAL_DAYS, status, steel_family


def test_steel_families():
    assert steel_family("Aogami Blue #2") == "carbon"
    assert steel_family("VG-10") == "stainless"
    assert steel_family("SG2") == "powder"
    assert steel_family(None) == "unknown"


def test_never_sharpened_is_due():
    s = status({"steel": "VG-10"}, [], "2026-09-18")
    assert s["sharpen_due"] and s["days_since_sharpen"] is None and s["next_sharpen_in_days"] is None
    assert s["reason"] == "never sharpened"


def test_intervals_by_steel_and_cooks():
    sess = [{"at": "2026-06-20", "kind": "sharpen"}]
    assert status({"steel": "Blue #2"}, sess, "2026-09-18")["sharpen_due"] is True
    assert status({"steel": "VG-10"}, sess, "2026-09-18")["sharpen_due"] is False
    assert status({"steel": "VG-10"}, sess, "2026-09-18", COOKS_BETWEEN_SHARPENINGS)["sharpen_due"] is True
    s = status({"steel": "VG-10"}, sess, "2026-09-18", 10)
    assert s["next_sharpen_in_days"] == min(120 - 90, COOKS_BETWEEN_SHARPENINGS - 10)


def test_hone_and_strop():
    sess = [{"at": "2026-08-01", "kind": "sharpen"}, {"at": "2026-09-10", "kind": "strop"}]
    s = status({"steel": "VG-10"}, sess, "2026-09-18")
    assert s["days_since_hone"] == 8 and s["hone_due"] is False
    s = status({"steel": "VG-10"}, sess, "2026-09-18".replace("18", "25"))
    assert s["days_since_hone"] == 15 >= HONE_INTERVAL_DAYS and s["hone_due"] is True
    assert s["reason"] == "due for a hone"


def test_bad_today_raises_and_bad_sessions_are_ignored():
    with pytest.raises(ValueError):
        status({}, [], "yesterday")
    s = status({}, [{"at": "nope", "kind": "sharpen"}], "2026-09-18")
    assert s["sharpen_due"] and s["days_since_sharpen"] is None
