"""DiscoDeal API.  Start it from the project folder with:  uvicorn backend.main:app --reload"""
import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text

from backend.config import BASE_DIR, get_settings
from backend.database import SessionLocal, engine
from backend.routers import admin, auth, categories, discounts, favorites, scrapers, shops, submissions, uploads
from backend.services import scraper as scraper_service

settings = get_settings()
logger = logging.getLogger("discodeal")
logging.basicConfig(level=logging.INFO)



def _fetch_due_shops() -> None:
    with SessionLocal() as db:
        scraper_service.run_due(db)


async def _scheduler() -> None:
    """Every few minutes: fetch deals from each shop whose auto-fetch interval has passed."""
    await asyncio.sleep(20)   # let the server finish starting first
    while True:
        try:
            await asyncio.to_thread(_fetch_due_shops)
        except Exception:
            logger.exception("Auto-fetch scheduler error")
        await asyncio.sleep(settings.SCRAPER_CHECK_MINUTES * 60)


@asynccontextmanager
async def lifespan(app: FastAPI):
    task = asyncio.create_task(_scheduler()) if settings.SCRAPER_SCHEDULER else None
    yield
    if task:
        task.cancel()


app = FastAPI(title="DiscoDeal API", version="0.2.0", lifespan=lifespan)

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


for router in (auth, categories, shops, discounts, favorites, submissions, uploads, scrapers, admin):
    app.include_router(router.router)

# Uploaded images (shop logos etc.) and the website itself. The website mount must stay LAST.
settings.upload_path.mkdir(exist_ok=True)
app.mount("/uploads", StaticFiles(directory=settings.upload_path), name="uploads")
if (BASE_DIR / "frontend").exists():
    app.mount("/", StaticFiles(directory=BASE_DIR / "frontend", html=True), name="frontend")
