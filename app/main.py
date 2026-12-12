from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from sqlmodel import SQLModel

from app.core.config import Settings
from app.core.database import build_engine
from app.routers import access, records


def create_app(settings: Settings | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        application.state.settings = settings or Settings()
        engine = build_engine(application.state.settings.database_url.get_secret_value())
        application.state.engine = engine
        try:
            SQLModel.metadata.create_all(engine)
            yield
        finally:
            engine.dispose()

    application = FastAPI(
        title="Registro de verificaciones",
        description="Catálogo de controles y resultados por versión para comparar corridas.",
        version="1.0.0",
        lifespan=lifespan,
    )
    application.include_router(access.router)
    application.include_router(records.router)

    @application.get("/health", tags=["Operación"])
    def health() -> dict[str, str]:
        return {"status": "ok"}

    return application


app = create_app()
