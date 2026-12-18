from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.database import init_db, is_turso_enabled
from app.routers import meals, pantry, products, recipes, settings, shopping, suggestions, weight, workouts

BASE_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = BASE_DIR / "static"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(title="FitPantry PWA", version="1.0.0", lifespan=lifespan)

app.include_router(settings.auth_router)
app.include_router(settings.router)
app.include_router(products.router)
app.include_router(recipes.router)
app.include_router(meals.router)
app.include_router(pantry.router)
app.include_router(shopping.router)
app.include_router(suggestions.router)
app.include_router(workouts.router)
app.include_router(weight.router)

app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/", include_in_schema=False)
def serve_index():
    return FileResponse(
        str(STATIC_DIR / "index.html"),
        headers={"Cache-Control": "no-cache"},
    )


@app.get("/manifest.json", include_in_schema=False)
def serve_manifest():
    return FileResponse(
        str(STATIC_DIR / "manifest.json"),
        media_type="application/manifest+json",
        headers={"Cache-Control": "no-cache"},
    )


@app.get("/sw.js", include_in_schema=False)
def serve_sw():
    return FileResponse(
        str(STATIC_DIR / "sw.js"),
        media_type="application/javascript",
        headers={
            "Service-Worker-Allowed": "/",
            "Cache-Control": "no-cache",
        },
    )


@app.get("/apple-touch-icon.png", include_in_schema=False)
def serve_apple_icon():
    return FileResponse(
        str(STATIC_DIR / "icons" / "apple-touch-icon.png"),
        media_type="image/png",
    )


@app.get("/api/health")
def health():
    return {"status": "ok", "storage": "turso" if is_turso_enabled() else "sqlite"}
