"""shared/features.toml describes this repository, and the checker that says so bites.

The fixtures hold three implementations to the same answers; they cannot say anything
about a feature that was never ported at all. The manifest closes that gap, so it is only
worth having if it fails when a claim stops being true — these tests break it on purpose
and check that it notices.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
CHECKER = REPO / "shared" / "features_check.py"


def _load_checker():
    spec = importlib.util.spec_from_file_location("features_check", CHECKER)
    module = importlib.util.module_from_spec(spec)
    sys.modules.setdefault("features_check", module)
    spec.loader.exec_module(module)
    return module


fc = _load_checker()
FEATURES = fc.load()


def test_the_manifest_matches_the_repository():
    assert fc.check(FEATURES) == []


def test_every_fixture_on_disk_belongs_to_a_feature():
    on_disk = {p.stem for p in (REPO / "shared" / "fixtures").glob("*.json")}
    claimed = {name for f in FEATURES for name in f.get("fixtures", [])}
    assert on_disk == claimed, "unclaimed: " + ", ".join(sorted(on_disk - claimed))


def test_every_claimed_path_exists_and_the_api_always_does():
    for f in FEATURES:
        assert f.get("api"), f"{f['id']} has no api implementation"
        for surface in ("api", "web", "ios"):
            if f.get(surface):
                assert (REPO / f[surface]).exists(), f"{f['id']}.{surface}"


def test_gf_and_scaling_are_on_all_three_surfaces():
    """CLAUDE.md §1 and §8. If either loses a port, that is the bug this file exists for."""
    by_id = {f["id"]: f for f in FEATURES}
    for fid in ("gluten-audit", "constraints", "scaling", "merge-key"):
        f = by_id[fid]
        assert f.get("api") and f.get("web") and f.get("ios"), f"{fid} lost a port"
        assert not f.get("parity_gap"), f"{fid} must never have a parity gap"


@pytest.mark.parametrize(
    "mutate,expected",
    [
        (lambda f: f.update(ios=None), "no ios port"),
        (lambda f: f.update(web="web/src/lib/does-not-exist.ts"), "does not exist"),
        (lambda f: f.update(fixtures=["scaling.no_such_fixture"]), "not in shared/fixtures"),
        (lambda f: f.update(parity_gap="too short"), "too short to be a reason"),
        (lambda f: f.update(reference="android"), "is not one of"),
    ],
)
def test_the_checker_catches_a_broken_claim(mutate, expected):
    features = [dict(f) for f in FEATURES]
    target = next(f for f in features if f["id"] == "scaling")
    mutate(target)
    problems = fc.check(features)
    assert any(expected in p for p in problems), f"expected {expected!r} in {problems}"


def test_the_checker_catches_an_unclaimed_fixture_and_a_double_claim():
    thinned = [dict(f) for f in FEATURES]
    next(f for f in thinned if f["id"] == "scaling")["fixtures"] = []
    assert any("belongs to no feature" in p for p in fc.check(thinned))

    greedy = [dict(f) for f in FEATURES]
    next(f for f in greedy if f["id"] == "knives")["fixtures"] = ["knives.status", "knives.steel_family", "scaling.format_amount"]
    assert any("already claimed by" in p for p in fc.check(greedy))


def test_a_pointless_parity_gap_is_rejected():
    features = [dict(f) for f in FEATURES]
    target = next(f for f in features if f["id"] == "scaling")
    target["parity_gap"] = "There is no gap here at all, this note should not exist on a full feature."
    assert any("delete the note" in p for p in fc.check(features))


def test_the_matrix_renders_every_feature_and_its_gaps():
    text = fc.matrix(FEATURES)
    for f in FEATURES:
        assert f["id"] in text
    assert "on all three surfaces" in text
    assert "No web port" in text  # the recorded gaps are printed, not hidden
