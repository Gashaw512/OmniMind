from fastapi import FastAPI

from apps.api.routes import router
from packages.core.config import get_settings

settings = get_settings()
app = FastAPI(
    title="OmniMind API",
    version="0.1.0",
    description="Tenant-aware enterprise intelligence infrastructure API.",
    openapi_url="/v1/openapi.json",
    docs_url="/v1/docs",
    redoc_url="/v1/redoc",
)
app.include_router(router, prefix="/v1")
