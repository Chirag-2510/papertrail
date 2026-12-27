from fastapi import FastAPI

from .api import router
from .database import initialize_database


def create_app() -> FastAPI:
    app = FastAPI(title="PaperTrail", version="0.1.0")

    @app.on_event("startup")
    async def startup() -> None:
        initialize_database()

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    app.include_router(router)
    return app


app = create_app()

