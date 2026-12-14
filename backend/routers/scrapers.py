"""Admin API for auto-fetching deals from shop websites. Admins only."""
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.dependencies.auth import require_admin
from backend.models import Shop, ShopScraper, User
from backend.schemas.auth import MessageResponse
from backend.services import scraper as engine
from backend.services.common import log_action

router = APIRouter(prefix="/api/admin/scrapers", tags=["Auto-fetch"], dependencies=[Depends(require_admin)])


def _blank(v):
    return v.strip() or None if isinstance(v, str) else v


class ScraperIn(BaseModel):
    list_url: str = Field(min_length=8, max_length=500)
    item_selector: str = Field(min_length=1, max_length=200)
    title_selector: str = Field(min_length=1, max_length=200)
    price_selector: str | None = Field(None, max_length=200)
    old_price_selector: str | None = Field(None, max_length=200)
    percent_selector: str | None = Field(None, max_length=200)
    link_selector: str | None = Field(None, max_length=200)
    coupon_selector: str | None = Field(None, max_length=200)
    default_days: int = Field(7, ge=1, le=90)
    min_percent: int = Field(1, ge=0, le=100)
    auto_publish: bool = False
    is_enabled: bool = True
    interval_hours: int = Field(12, ge=1, le=168)

    _tidy = field_validator("price_selector", "old_price_selector", "percent_selector", "link_selector",
                            "coupon_selector", mode="before")(_blank)

    @field_validator("list_url")
    @classmethod
    def http_only(cls, v: str) -> str:
        v = v.strip()
        if not v.lower().startswith(("http://", "https://")):
            raise ValueError("must start with http:// or https://")
        return v

    @field_validator("item_selector", "title_selector")
    @classmethod
    def strip(cls, v: str) -> str:
        return v.strip()


class ScraperOut(ScraperIn):
    model_config = ConfigDict(from_attributes=True)
    shop_id: int
    shop_name: str | None = None
    last_run_at: datetime | None = None
    last_status: str | None = None
    last_message: str | None = None
    last_found: int = 0


def _out(s: ShopScraper) -> ScraperOut:
    out = ScraperOut.model_validate(s)
    out.shop_name = s.shop.name if s.shop else None
    return out


@router.get("", response_model=list[ScraperOut])
def list_scrapers(db: Session = Depends(get_db)):
    return [_out(s) for s in db.scalars(select(ShopScraper).order_by(ShopScraper.shop_id))]


@router.get("/{shop_id}", response_model=ScraperOut)
def get_scraper(shop_id: int, db: Session = Depends(get_db)):
    s = db.scalar(select(ShopScraper).where(ShopScraper.shop_id == shop_id))
    if not s:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "This shop has no auto-fetch settings yet")
    return _out(s)


@router.put("/{shop_id}", response_model=ScraperOut)
def save_scraper(shop_id: int, data: ScraperIn, request: Request, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    shop = db.get(Shop, shop_id)
    if not shop:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Shop not found")
    s = db.scalar(select(ShopScraper).where(ShopScraper.shop_id == shop_id))
    if s is None:
        s = ShopScraper(shop_id=shop_id)
        db.add(s)
    for field, value in data.model_dump().items():
        setattr(s, field, value)
    db.flush()
    log_action(db, admin, request, "update", "scraper", shop_id, f"{shop.name}: {data.list_url}")
    db.commit()
    db.refresh(s)
    return _out(s)


@router.delete("/{shop_id}", response_model=MessageResponse)
def delete_scraper(shop_id: int, request: Request, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    s = db.scalar(select(ShopScraper).where(ShopScraper.shop_id == shop_id))
    if not s:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "This shop has no auto-fetch settings")
    log_action(db, admin, request, "delete", "scraper", shop_id, None)
    db.delete(s)
    db.commit()
    return MessageResponse(message="Auto-fetch removed. Deals already fetched are kept.")


@router.post("/test")
def test_scraper(data: ScraperIn):
    """Try settings without saving anything: shows what would be fetched."""
    try:
        return engine.preview(data)
    except engine.ScrapeError as e:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(e))


@router.post("/{shop_id}/run")
def run_scraper(shop_id: int, request: Request, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    s = db.scalar(select(ShopScraper).where(ShopScraper.shop_id == shop_id))
    if not s:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Save the auto-fetch settings first")
    result = engine.run(db, s, admin.id)
    log_action(db, admin, request, "fetch", "scraper", shop_id, result["message"])
    db.commit()
    return result
