from fastapi import FastAPI
from fastapi.responses import PlainTextResponse

from .api import router
from .database import SessionLocal, initialize_database
from .metrics import MetricsMiddleware, prometheus_text


def create_app() -> FastAPI:
    app = FastAPI(title="PaperTrail", version="0.1.0")
    app.add_middleware(MetricsMiddleware)

    @app.on_event("startup")
    async def startup() -> None:
        initialize_database()

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok", "database": "configured" if SessionLocal else "memory"}

    @app.get("/metrics", response_class=PlainTextResponse)
    async def metrics() -> str:
        return prometheus_text()

    app.include_router(router)
    return app


app = create_app()

