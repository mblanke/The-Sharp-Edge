"""Every setting is in `.env.example`, or the deployment learns about it the hard way.

Eight settings had accumulated in `config.py` with no entry — including `QDRANT_URL`,
whose default is a Docker service name that does not resolve off Atlas, and
`RAG_CORPUS_ROOT`, which has to agree with a `LIBRARY_DIR` the file documents at
length. A default that works on one box and silently fails on another is exactly the
kind of thing an example file exists to surface.
"""

from __future__ import annotations

import re
from pathlib import Path

from app.config import Settings

REPO = Path(__file__).resolve().parents[2]
ENV_EXAMPLE = REPO / ".env.example"

#: Composed by docker-compose from POSTGRES_USER/PASSWORD/DB, which .env.example does
#: carry. Naming it separately would invite someone to set both and have them disagree.
COMPOSED_ELSEWHERE = {"DATABASE_URL"}


def _documented() -> set[str]:
    text = ENV_EXAMPLE.read_text()
    return {m.group(1) for m in re.finditer(r"^#?\s*([A-Z][A-Z0-9_]*)=", text, re.M)}


def test_every_setting_has_an_env_example_entry():
    declared = {name.upper() for name in Settings.model_fields}
    missing = sorted(declared - _documented() - COMPOSED_ELSEWHERE)
    assert not missing, (
        "settings with no .env.example entry: " + ", ".join(missing) +
        "\nAdd them with a line saying what they do, or add them to COMPOSED_ELSEWHERE."
    )


def test_the_qr_base_url_points_at_the_published_host_port():
    """A QR code is printed and permanent (CLAUDE.md §5).

    `base_url` is what `routers/recipes.qr` and `services/cards` encode. 3000 is the
    container port; docker-compose publishes the web app on the host as 3010. The
    default was the container's, which prints a card no phone can open.
    """
    assert Settings().base_url.endswith(":3010")
