"""DiscoDeal API.  Start it from the project folder with:  uvicorn backend.main:app --reload"""
import logging

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text

from backend.config import BASE_DIR, get_settings
from backend.database import engine
from backend.routers import admin, auth, categories, discounts, favorites, shops, submissions, uploads

settings = get_settings()
logger = logging.getLogger("discodeal")
logging.basicConfig(level=logging.INFO)

app = FastAPI(title="DiscoDeal API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,   # only the websites listed in .env
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.exception_handler(Exception)
async def unexpected_error(request: Request, exc: Exception):
    """Log the real error for the developer, show only a safe message to the user."""
    logger.exception("Unhandled error on %s %s", request.method, request.url.path)
    return JSONResponse(status_code=500, content={"detail": "Something went wrong. Please try again."})


@app.get("/api/health", tags=["System"])
def health():
    """Open http://localhost:8000/api/health to confirm the API and MySQL are connected."""
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return {"status": "ok", "database": "connected"}
    except Exception:
        logger.exception("Database health check failed")
        return JSONResponse(status_code=503, content={"status": "error", "database": "unavailable"})


for router in (auth, categories, shops, discounts, favorites, submissions, uploads, admin):
    app.include_router(router.router)

# Uploaded images (shop logos etc.) and the website itself. The website mount must stay LAST.
settings.upload_path.mkdir(exist_ok=True)
app.mount("/uploads", StaticFiles(directory=settings.upload_path), name="uploads")
if (BASE_DIR / "frontend").exists():
    app.mount("/", StaticFiles(directory=BASE_DIR / "frontend", html=True), name="frontend")
