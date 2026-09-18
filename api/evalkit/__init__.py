"""evalkit — harvest questions, promote rated answers, ratchet retrieval quality.

The eval loop that grew inside The Sharp Edge, with the app taken out of it. Nothing
here imports the app: a shelf, a retriever and a message source are Protocols
(`evalkit.types`), and `app/eval_adapters.py` supplies this app's versions. That is what
lets the whole harness run in CI against fakes, with no tailnet and no database, and what
lets the same ratchet be pointed at another corpus by swapping three small adapters.

    from evalkit import evaluate, regressions, full_report
    rows = await evaluate(golden, shelf, retriever)
    assert not regressions(rows, baseline)
"""

from .harvest import cluster_questions, citation_hints, harvest, similarity
from .harvest import render as render_harvest
from .promote import books_cited, promote, promote_from, rated_from
from .promote import render as render_promotion
from .ratchet import (
    DEFAULT_MIN_HIT_RATE,
    DEFAULT_TOP_K,
    baseline_payload,
    evaluate,
    full_report,
    load_baseline,
    load_golden,
    regressions,
    report,
    summarise,
)
from .types import (
    OUTCOMES,
    Cluster,
    CoverageUnavailable,
    MessageSource,
    Msg,
    Promotion,
    Rated,
    Retriever,
    Row,
    Shelf,
    Summary,
)

__all__ = [
    "OUTCOMES",
    "DEFAULT_MIN_HIT_RATE",
    "DEFAULT_TOP_K",
    "Cluster",
    "CoverageUnavailable",
    "MessageSource",
    "Msg",
    "Promotion",
    "Rated",
    "Retriever",
    "Row",
    "Shelf",
    "Summary",
    "baseline_payload",
    "books_cited",
    "citation_hints",
    "cluster_questions",
    "evaluate",
    "full_report",
    "harvest",
    "load_baseline",
    "load_golden",
    "promote",
    "promote_from",
    "rated_from",
    "regressions",
    "render_harvest",
    "render_promotion",
    "report",
    "similarity",
    "summarise",
]
