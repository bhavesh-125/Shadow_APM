
from fastapi import FastAPI

from backend.app.config import settings
from backend.app.routers.proxy import router as proxy_router
from backend.app.routers.registry import router as registry_router


app = FastAPI(title=settings.app_name)


app.include_router(registry_router)
app.include_router(proxy_router)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/about")
def about():
    return {
        "project": settings.app_name,
        "description": "AI-Driven Chaos Engineering and Reliability Platform",
        "environment": settings.environment,
    }
