"""The shapes evalkit works in, and the three seams it plugs into.

The seams are Protocols rather than imports so the measurement never depends on this
app: a shelf is anything that can turn a source path into a book id and say which books
are indexed; a retriever is anything that answers a question with chunks; a message
source is anything that can produce a conversation log. `app/eval_adapters.py` supplies
The Sharp Edge's versions of all three, and the tests supply fakes so CI can run the
whole harness with no tailnet and no database.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol, runtime_checkable

#: A question resolves to exactly one of these.
#:
#: HIT    — an expected book appeared in the top k.
#: MISS   — the expected book *is* indexed and retrieval did not surface it. The only
#:          outcome that counts against the floor, and the only one worth fixing by
#:          tuning retrieval.
#: ABSENT — no expected book has meaningful coverage. A shelf gap: fix it by ingesting
#:          the book, never by tuning. Excluded from the rate.
OUTCOMES = ("HIT", "MISS", "ABSENT")


class CoverageUnavailable(RuntimeError):
    """The shelf could not say what is indexed, so MISS cannot be told from ABSENT.

    Reporting every question as a MISS in that state would fail the ratchet for a
    reason that has nothing to do with retrieval.
    """


@runtime_checkable
class Shelf(Protocol):
    """Book identity: paths in, ids out, plus what is actually searchable."""

    def resolve(self, source_path: str) -> str | None: ...

    async def indexed_ids(self) -> set[str]: ...


@runtime_checkable
class Retriever(Protocol):
    """Anything that answers a question with chunks carrying a `source_path`."""

    async def retrieve(self, question: str, top_k: int) -> list[dict]: ...

    async def aclose(self) -> None: ...


@runtime_checkable
class MessageSource(Protocol):
    """A conversation log, oldest first within each conversation."""

    async def messages(self) -> list["Msg"]: ...


@dataclass(frozen=True)
class Msg:
    conversation_id: str
    role: str
    content: str
    citations: list[dict] = field(default_factory=list)
    feedback: str | None = None


@dataclass(frozen=True)
class Rated:
    """An assistant turn a human graded, with the question it answered."""

    question: str
    citations: list[dict]
    feedback: str


@dataclass
class Promotion:
    candidates: list[dict] = field(default_factory=list)
    poor: list[tuple[str, list[str]]] = field(default_factory=list)
    skipped_known: int = 0
    skipped_uncited: int = 0


@dataclass(frozen=True)
class Cluster:
    asked: int
    canonical: str
    variants: list[str]

    def to_dict(self) -> dict:
        return {"asked": self.asked, "canonical": self.canonical, "variants": list(self.variants)}


@dataclass(frozen=True)
class Row:
    q: str
    outcome: str
    want: list[str]
    got: list[str]

    def to_dict(self) -> dict:
        return {"q": self.q, "outcome": self.outcome, "want": list(self.want), "got": list(self.got)}


@dataclass(frozen=True)
class Summary:
    hits: int
    misses: int
    absent: int

    @property
    def reachable(self) -> int:
        return self.hits + self.misses

    @property
    def rate(self) -> float:
        """Over reachable questions only. A shelf with nothing on it scores 1.0, not 0."""
        return self.hits / self.reachable if self.reachable else 1.0
