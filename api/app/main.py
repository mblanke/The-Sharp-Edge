import asyncio
import logging
import time
from contextlib import asynccontextmanager, suppress
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.auth import token_configured
from app.config import settings
from app.problems import install_problem_handlers
from app.routers import (
    admin,
    ask,
    diners,
    equipment,
    export,
    imports,
    library,
    live,
    menus,
    pantry,
    parse,
    plan,
    recipes,
    shopping,
    substitutions,
)

logger = logging.getLogger("sharp-edge")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Hold the Postgres LISTEN for the live hub while the app runs."""
    from app.db import engine, get_sessionmaker
    from app.services.events import listen_forever, should_listen

    listener: asyncio.Task | None = None
    if should_listen(engine):
        listener = asyncio.create_task(
            listen_forever(engine, get_sessionmaker()), name="kitchen-listen"
        )
    try:
        yield
    finally:
        if listener is not None:
            listener.cancel()
            with suppress(asyncio.CancelledError):
                await listener


def _mount_uploads(app: FastAPI) -> None:
    """Serve the uploads volume read-only at the uploads prefix.

    No token to read: only the owner's own food photos are ever stored here
    (public tier, CLAUDE.md §1), and an <img> tag cannot send a bearer header.
    Writing goes through the API and is always authenticated.
    """
    root = Path(settings.uploads_dir)
    try:
        root.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        logger.warning("uploads directory %s cannot be created (%s); photos 404 until it exists", root, exc)
    app.mount(
        settings.uploads_url_prefix,
        StaticFiles(directory=str(root), check_dir=False),
        name="uploads",
    )


class ServerTiming:
    """Adds `Server-Timing: app;dur=<ms>` to every response (docs/next-version.md, slice 2).

    Plain ASGI rather than @app.middleware("http"): Starlette's BaseHTTPMiddleware is
    unreliable around the streamed /ask and /live responses. For a stream the figure is
    time to first byte, not the whole stream.
    """

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        start = time.perf_counter()

        async def timed_send(message):
            if message["type"] == "http.response.start":
                dur = (time.perf_counter() - start) * 1000
                message["headers"] = [
                    *message.get("headers", []),
                    (b"server-timing", f"app;dur={dur:.1f}".encode()),
                ]
            await send(message)

        await self.app(scope, receive, timed_send)


def create_app() -> FastAPI:
    app = FastAPI(
        title="The Sharp Edge API", version="0.1.0", docs_url="/api/docs", lifespan=lifespan
    )
    if not token_configured():
        logger.warning(
            "API_TOKEN is unset or still the placeholder — write routes will return 503"
        )
    # The web app talks through its same-origin proxy; browsers only need CORS
    # for the app's own origins — never the whole tailnet.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.add_middleware(ServerTiming)  # added last, so it is outermost and times CORS too
    install_problem_handlers(app)

    app.include_router(recipes.router, prefix="/api/v1")
    app.include_router(library.router, prefix="/api/v1")
    app.include_router(ask.router, prefix="/api/v1")
    app.include_router(parse.router, prefix="/api/v1")
    app.include_router(shopping.router, prefix="/api/v1")
    app.include_router(export.router, prefix="/api/v1")
    app.include_router(plan.router, prefix="/api/v1")
    app.include_router(admin.router, prefix="/api/v1")
    app.include_router(imports.router, prefix="/api/v1")
    app.include_router(live.router, prefix="/api/v1")
    app.include_router(menus.router, prefix="/api/v1")
    # Menus compose; events are the ones worth keeping (routers/menus.py).
    app.include_router(menus.events_router, prefix="/api/v1")
    app.include_router(pantry.router, prefix="/api/v1")
    app.include_router(diners.router, prefix="/api/v1")
    app.include_router(equipment.router, prefix="/api/v1")
    app.include_router(substitutions.router, prefix="/api/v1")
    _mount_uploads(app)

    @app.get("/api/v1/healthz")
    async def healthz():
        from app.services.photo_import import enabled as photo_import_enabled

        return {"status": "ok", "photo_import": photo_import_enabled()}

    return app


app = create_app()
