from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from proxy_mart.config import get_settings
from proxy_mart.web.routes.pages import router as pages_router


def create_app() -> FastAPI:
    app = FastAPI(title=get_settings().app_name)
    static_dir = Path(__file__).parent / "web" / "static"
    app.mount("/static", StaticFiles(directory=static_dir), name="static")
    app.include_router(pages_router)
    return app


app = create_app()

