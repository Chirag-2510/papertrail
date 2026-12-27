from fastapi import FastAPI

from .api import router


def create_app() -> FastAPI:
    app = FastAPI(title="PaperTrail", version="0.1.0")

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    app.include_router(router)
    return app


app = create_app()

