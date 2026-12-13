import os
import shutil
import tempfile
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

# The uploads mount fixes its directory when the app is built, so the test volume is
# chosen through the environment before the app is imported, not monkeypatched after.
os.environ["UPLOADS_DIR"] = tempfile.mkdtemp(prefix="sharp-edge-uploads-")

from app.config import settings  # noqa: E402
from app.db import Base, get_session, get_sessionmaker  # noqa: E402
from app.main import app  # noqa: E402

TEST_TOKEN = "test-token-not-the-placeholder"


@pytest.fixture(scope="session", autouse=True)
def _remove_test_uploads():
    yield
    shutil.rmtree(settings.uploads_dir, ignore_errors=True)


@pytest.fixture
def uploads_dir() -> Path:
    """The uploads volume, empty at the start of the test."""
    root = Path(settings.uploads_dir)
    root.mkdir(parents=True, exist_ok=True)
    for child in root.iterdir():
        if child.is_dir():
            shutil.rmtree(child)
        else:
            child.unlink()
    return root


@pytest.fixture(autouse=True)
def configured_token(monkeypatch):
    """Auth fails closed on the placeholder token, so tests run with a real one."""
    monkeypatch.setattr(settings, "api_token", TEST_TOKEN)


@pytest.fixture(autouse=True)
def no_postgres_listener(monkeypatch):
    """Tests run on SQLite; the app engine still points at a Postgres URL, so the
    live hub's LISTEN task must never start (it would loop on a refused connection)."""
    monkeypatch.setattr(settings, "live_listen", False)


@pytest.fixture
async def session_factory():
    engine = create_async_engine("sqlite+aiosqlite://")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    yield factory
    await engine.dispose()


@pytest.fixture
async def client(session_factory):
    async def override_session():
        async with session_factory() as session:
            yield session

    app.dependency_overrides[get_session] = override_session
    app.dependency_overrides[get_sessionmaker] = lambda: session_factory
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture
def auth():
    return {"Authorization": f"Bearer {TEST_TOKEN}"}


@pytest.fixture
def rows_past_the_gate(monkeypatch):
    """Live GF-tagged recipes with hidden gluten, which the API refuses to create
    (routers/recipes.py `_gf_gate`) but which still exist: rows from before the gate,
    the seed importer (it writes the DB directly — five seed recipes are such rows),
    and recipes a newer audit rule flags. The tests that prove ask, the audit, the
    menu card and the verdict handle them create them through the API with the gate off."""
    import app.routers.recipes as recipes_module

    monkeypatch.setattr(recipes_module, "_gf_gate", lambda *a, **k: None)
