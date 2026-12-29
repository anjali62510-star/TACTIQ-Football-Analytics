"""FastAPI application entry point."""
from fastapi import FastAPI

from .config import Settings
from .errors import register_handlers
from .schemas import Health
from .router import router
from .quality_routes import router as quality_router
from .workspace_routes import router as workspace_router


def create_app(session_factory=None) -> FastAPI:
    settings = Settings.from_environment()
    app = FastAPI(title=settings.service_name, version=settings.version)
    app.state.session_factory = session_factory
    register_handlers(app)

    @app.get(settings.api_prefix + "/health", response_model=Health, tags=["health"])
    def health():
        return Health(status="ok", service=settings.service_name, version=settings.version)

    app.include_router(router, prefix=settings.api_prefix)
    app.include_router(quality_router, prefix=settings.api_prefix)
    app.include_router(workspace_router, prefix=settings.api_prefix)
    return app


app = create_app()
