
from fastapi import FastAPI

from backend.app.config import settings


app = FastAPI(title=settings.app_name)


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
