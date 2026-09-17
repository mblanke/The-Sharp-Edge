import asyncio
import logging
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.auth import token_configured
from app.config import settings
from app.problems import install_problem_handlers
from app.routers import admin, ask, export, imports, library, live, parse, plan, recipes, shopping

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

    @app.get("/api/v1/healthz")
    async def healthz():
        from app.services.photo_import import enabled as photo_import_enabled

        return {"status": "ok", "photo_import": photo_import_enabled()}

    return app


app = create_app()
