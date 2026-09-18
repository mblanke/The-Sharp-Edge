"""evalkit against fakes — the whole harness, with no tailnet and no database.

The retrieval eval itself can only run against live Atlas (tests/test_retrieval_eval.py,
gated on RAG_EVAL=1), so until now nothing in CI exercised the classification, the
ratchet or the promotion rule. These do, by supplying the three Protocols from
`evalkit.types` as fakes.
"""

from __future__ import annotations

import json

import pytest

from evalkit import (
    Cluster,
    CoverageUnavailable,
    Msg,
    Rated,
    baseline_payload,
    books_cited,
    cluster_questions,
    evaluate,
    full_report,
    load_baseline,
    load_golden,
    promote,
    promote_from,
    rated_from,
    regressions,
    summarise,
)
from evalkit.cli import build_parser, load

CIA = "Cooking/Culinary Institute of America - The Professional Chef.pdf"
FOOD_LAB = "Cooking/The Food Lab.epub"
LAROUSSE = "Cooking/Larousse Gastronomique - Desserts.pdf"


class FakeShelf:
    """Path → book id by substring, and a fixed set of indexed books."""

    def __init__(self, indexed: set[str] | None = None):
        self._indexed = {"professional-chef", "food-lab"} if indexed is None else indexed

    def resolve(self, source_path: str) -> str | None:
        if "Professional Chef" in source_path:
            return "professional-chef"
        if "Food Lab" in source_path:
            return "food-lab"
        if "Larousse" in source_path:
            return "larousse-desserts"
        return None

    async def indexed_ids(self) -> set[str]:
        return set(self._indexed)


class FakeRetriever:
    """Canned chunks per question. Records whether it was closed."""

    def __init__(self, answers: dict[str, list[str]]):
        self._answers = answers
        self.closed = False
        self.calls: list[tuple[str, int]] = []

    async def retrieve(self, question: str, top_k: int) -> list[dict]:
        self.calls.append((question, top_k))
        return [{"source_path": p} for p in self._answers.get(question, [])]

    async def aclose(self) -> None:
        self.closed = True


class FakeMessages:
    def __init__(self, messages: list[Msg]):
        self._messages = messages

    async def messages(self) -> list[Msg]:
        return list(self._messages)


GOLDEN = [
    {"q": "how does the CIA make onion soup", "expect_any": ["professional-chef"]},
    {"q": "why rest meat", "expect_any": ["food-lab"]},
    {"q": "how does Escoffier build an espagnole", "expect_any": ["escoffier"]},
]


# ------------------------------------------------------------------ ratchet


async def test_evaluate_classifies_hit_miss_and_absent():
    retriever = FakeRetriever(
        {
            "how does the CIA make onion soup": [CIA, FOOD_LAB],
            "why rest meat": [CIA],  # indexed book expected, wrong book returned → MISS
            "how does Escoffier build an espagnole": [CIA],  # nobody owns Escoffier → ABSENT
        }
    )
    rows = await evaluate(GOLDEN, FakeShelf(), retriever)
    assert [r.outcome for r in rows] == ["HIT", "MISS", "ABSENT"]
    assert rows[0].got == ["professional-chef", "food-lab"]
    assert retriever.closed is True

    s = summarise(rows)
    assert (s.hits, s.misses, s.absent, s.reachable) == (1, 1, 1, 2)
    assert s.rate == 0.5


async def test_absent_never_counts_against_the_rate():
    retriever = FakeRetriever({"how does the CIA make onion soup": [CIA], "why rest meat": [FOOD_LAB]})
    rows = await evaluate(GOLDEN, FakeShelf(), retriever)
    s = summarise(rows)
    assert s.rate == 1.0 and s.absent == 1


async def test_a_shelf_with_no_coverage_refuses_to_guess():
    retriever = FakeRetriever({})
    with pytest.raises(CoverageUnavailable):
        await evaluate(GOLDEN, FakeShelf(indexed=set()), retriever)


async def test_top_k_is_passed_through_and_closing_is_optional():
    retriever = FakeRetriever({})
    await evaluate(GOLDEN[:1], FakeShelf(), retriever, top_k=3, close=False)
    assert retriever.calls == [("how does the CIA make onion soup", 3)]
    assert retriever.closed is False


def test_the_ratchet_catches_only_a_hit_becoming_a_miss():
    from evalkit import Row

    rows = [
        Row("a", "MISS", ["x"], []),
        Row("b", "HIT", ["x"], ["x"]),
        Row("c", "ABSENT", ["y"], []),
        Row("d", "MISS", ["x"], []),
    ]
    baseline = {"a": "MISS", "b": "MISS", "c": "HIT", "d": "HIT"}
    assert regressions(rows, baseline) == ["d"]
    assert regressions(rows, {}) == []


def test_baseline_round_trips_and_carries_its_warning():
    from evalkit import Row

    rows = [Row("a", "HIT", ["x"], ["x"]), Row("b", "MISS", ["y"], [])]
    payload = baseline_payload(rows)
    assert "HIT becomes a MISS" in payload["comment"]
    assert load_baseline(json.dumps(payload)) == {"a": "HIT", "b": "MISS"}
    assert load_golden(json.dumps({"questions": GOLDEN})) == GOLDEN


async def test_the_report_names_the_shelf_gap_rather_than_blaming_retrieval():
    retriever = FakeRetriever({"how does the CIA make onion soup": [CIA], "why rest meat": [CIA]})
    text = full_report(await evaluate(GOLDEN, FakeShelf(), retriever))
    assert "not on the shelf: ['escoffier']" in text
    assert "shelf gaps (ingest these" in text
    assert "wanted ['food-lab']" in text


# ---------------------------------------------------------------- promotion


def test_a_thumbs_up_with_citations_becomes_a_golden_question():
    result = promote([Rated("How does  the CIA make onion soup? ", [{"source_path": CIA}], "up")], set(), FakeShelf())
    assert result.candidates == [{"q": "How does the CIA make onion soup?", "expect_any": ["professional-chef"]}]
    assert result.poor == []


def test_cited_books_keep_first_cited_order_and_drop_what_the_shelf_disowns():
    citations = [{"source_path": "/r/goulash"}, {"source_path": FOOD_LAB}, {"source_path": CIA}, {"source_path": FOOD_LAB}]
    assert books_cited(citations, FakeShelf()) == ["food-lab", "professional-chef"]
    assert books_cited([], FakeShelf()) == []


def test_known_questions_uncited_answers_and_duplicates_are_skipped():
    rated = [
        Rated("How does the CIA make onion soup?", [{"source_path": CIA}], "up"),
        Rated("what is a roux", [], "up"),
        Rated("Why rest meat?", [{"source_path": CIA}], "up"),
        Rated("why rest meat?", [{"source_path": FOOD_LAB}], "up"),
        Rated("unrated", [{"source_path": CIA}], None),
        Rated("short", [{"source_path": CIA}], "up"),
    ]
    result = promote(rated, {"how does the cia make onion soup?"}, FakeShelf())
    assert [c["q"] for c in result.candidates] == ["Why rest meat?"]
    assert result.skipped_known == 2
    assert result.skipped_uncited == 1


def test_a_thumbs_down_is_a_lead_not_an_entry():
    result = promote([Rated("how does Escoffier build an espagnole", [{"source_path": CIA}], "down")], set(), FakeShelf())
    assert result.candidates == []
    assert result.poor == [("how does Escoffier build an espagnole", ["professional-chef"])]


def test_rated_pairs_each_answer_with_the_question_before_it():
    messages = [
        Msg("c1", "user", "first question"),
        Msg("c1", "assistant", "an answer", [{"source_path": CIA}], "up"),
        Msg("c2", "user", "another question"),
        Msg("c1", "user", "second question"),
        Msg("c1", "assistant", "unrated answer", [], None),
        Msg("c2", "assistant", "other answer", [], "down"),
    ]
    rated = rated_from(messages)
    assert [(r.question, r.feedback) for r in rated] == [("first question", "up"), ("another question", "down")]


async def test_promote_from_reads_a_log_end_to_end():
    messages = [
        Msg("c1", "user", "how does the CIA make onion soup"),
        Msg("c1", "assistant", "…", [{"source_path": CIA}], "up"),
    ]
    result = await promote_from(FakeMessages(messages), FakeShelf(), set())
    assert result.candidates == [{"q": "how does the CIA make onion soup", "expect_any": ["professional-chef"]}]


# ------------------------------------------------------------------ harvest


def _tokenize(text: str) -> list[str]:
    return [w for w in text.lower().replace("?", " ").split() if w not in {"a", "the", "is", "does"}]


def test_clustering_groups_rephrasings_and_ranks_by_how_often_asked():
    questions = [
        "how do I make beurre blanc",
        "how do I make a beurre blanc?",
        "how do I make beurre blanc sauce",
        "why rest meat",
        "short",
    ]
    clusters = cluster_questions(questions, _tokenize)
    assert len(clusters) == 2
    assert clusters[0].asked == 3
    assert clusters[0].canonical == "how do I make beurre blanc sauce"  # longest phrasing
    assert clusters[1].variants == ["why rest meat"]
    assert isinstance(clusters[0], Cluster)


def test_min_cluster_and_limit_bound_the_proposal():
    questions = ["question about sauces", "question about sauces please", "totally different subject here"]
    assert len(cluster_questions(questions, _tokenize, min_cluster=2)) == 1
    assert len(cluster_questions(questions, _tokenize, limit=1)) == 1


def test_harvest_hints_at_cited_books_without_making_them_expectations():
    from evalkit import citation_hints

    messages = [
        Msg("c1", "user", "how does the CIA make onion soup"),
        Msg("c1", "assistant", "…", [{"source_path": CIA}, {"source_path": "/r/goulash"}], "up"),
        Msg("c1", "assistant", "…", [{"source_path": CIA}, {"source_path": LAROUSSE}], None),
    ]
    hint = citation_hints(messages, FakeShelf())
    assert hint["professional-chef"] == 2 and hint["larousse-desserts"] == 1
    assert None not in hint


async def test_harvest_end_to_end_leaves_the_expectation_empty():
    from evalkit import harvest, render_harvest

    messages = [Msg("c1", "user", "how does the CIA make onion soup"), Msg("c1", "assistant", "…", [{"source_path": CIA}], "up")]
    clusters, hint = await harvest(FakeMessages(messages), FakeShelf(), _tokenize)
    text = render_harvest(clusters, hint)
    assert '"expect_any": []' in text
    assert "NOT an expectation" in text


# ---------------------------------------------------------------------- cli


def test_the_cli_defaults_point_at_this_app_and_require_a_command():
    parser = build_parser()
    args = parser.parse_args(["ratchet", "--golden", "g.json"])
    assert args.shelf == "app.eval_adapters:AtlasShelf"
    assert args.retriever == "app.eval_adapters:AtlasRetriever"
    assert args.top_k == 8 and args.min_hit_rate == 0.5
    with pytest.raises(SystemExit):
        parser.parse_args([])


def test_adapter_refs_load_by_dotted_path_and_fail_loudly():
    assert load("evalkit.ratchet:evaluate") is evaluate
    with pytest.raises(SystemExit):
        load("evalkit.ratchet")
    with pytest.raises(SystemExit):
        load("evalkit.ratchet:no_such_name")


class CannedRetriever(FakeRetriever):
    """A retriever the CLI can construct by name, with every question answered well."""

    def __init__(self):
        super().__init__({q["q"]: [CIA, FOOD_LAB] for q in GOLDEN})


class CannedMisses(FakeRetriever):
    def __init__(self):
        super().__init__({})


REF = "tests.test_evalkit:"


def test_the_cli_runs_the_ratchet_end_to_end(tmp_path, capsys):
    from evalkit.cli import main

    golden = tmp_path / "golden.json"
    golden.write_text(json.dumps({"questions": GOLDEN}), encoding="utf-8")
    baseline = tmp_path / "baseline.json"

    code = main(
        ["--shelf", REF + "FakeShelf", "ratchet", "--golden", str(golden),
         "--baseline", str(baseline), "--retriever", REF + "CannedRetriever", "--write-baseline"]
    )
    assert code == 0
    recorded = load_baseline(baseline.read_text())
    assert recorded["how does the CIA make onion soup"] == "HIT"
    assert recorded["how does Escoffier build an espagnole"] == "ABSENT"

    # Same corpus, same answers: the ratchet is quiet.
    assert main(["--shelf", REF + "FakeShelf", "ratchet", "--golden", str(golden),
                 "--baseline", str(baseline), "--retriever", REF + "CannedRetriever"]) == 0

    # Retrieval stops finding anything: the questions that used to work now fail it.
    code = main(["--shelf", REF + "FakeShelf", "ratchet", "--golden", str(golden),
                 "--baseline", str(baseline), "--retriever", REF + "CannedMisses"])
    assert code == 1
    err = capsys.readouterr().err
    assert "used to work and no longer do" in err
    assert "below the 50% floor" in err


def test_the_cli_reports_a_shelf_with_no_coverage_as_a_skip(tmp_path):
    from evalkit.cli import main

    golden = tmp_path / "golden.json"
    golden.write_text(json.dumps({"questions": GOLDEN}), encoding="utf-8")
    assert main(["--shelf", REF + "EmptyShelf", "ratchet", "--golden", str(golden),
                 "--retriever", REF + "CannedRetriever"]) == 2


class EmptyShelf(FakeShelf):
    def __init__(self):
        super().__init__(indexed=set())


def test_the_cli_promotes_and_writes_only_when_asked(tmp_path, capsys):
    from evalkit.cli import main

    golden = tmp_path / "golden.json"
    golden.write_text(json.dumps({"questions": [{"q": "why rest meat", "expect_any": ["food-lab"]}]}), encoding="utf-8")

    assert main(["--shelf", REF + "FakeShelf", "promote", "--golden", str(golden),
                 "--messages", REF + "RatedLog"]) == 0
    assert "1 new golden questions" in capsys.readouterr().out
    assert len(json.loads(golden.read_text())["questions"]) == 1  # proposed, not written

    assert main(["--shelf", REF + "FakeShelf", "promote", "--golden", str(golden),
                 "--messages", REF + "RatedLog", "--write"]) == 0
    questions = json.loads(golden.read_text())["questions"]
    assert [q["q"] for q in questions] == ["why rest meat", "how does the CIA make onion soup"]


class RatedLog(FakeMessages):
    def __init__(self):
        super().__init__(
            [
                Msg("c1", "user", "how does the CIA make onion soup"),
                Msg("c1", "assistant", "…", [{"source_path": CIA}], "up"),
                Msg("c2", "user", "why rest meat"),
                Msg("c2", "assistant", "…", [{"source_path": FOOD_LAB}], "up"),
            ]
        )


def test_the_cli_harvests_without_a_database(capsys):
    from evalkit.cli import main

    assert main(["--shelf", REF + "FakeShelf", "harvest", "--messages", REF + "RatedLog",
                 "--tokenizer", REF + "_tokenize"]) == 0
    out = capsys.readouterr().out
    assert '"expect_any": []' in out
    assert "professional-chef: 1" in out


def test_this_apps_adapters_satisfy_the_protocols():
    from evalkit.types import MessageSource, Retriever, Shelf

    from app.eval_adapters import AtlasRetriever, AtlasShelf, DbMessages

    assert isinstance(AtlasShelf(), Shelf)
    assert isinstance(DbMessages(), MessageSource)
    assert isinstance(AtlasRetriever(rag=object()), Retriever)
