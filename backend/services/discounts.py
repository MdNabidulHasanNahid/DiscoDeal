"""Search, filter and sort logic for discounts (used by the public list and the admin list)."""
from dataclasses import dataclass
from datetime import date
from typing import Literal

from fastapi import HTTPException, Query, status
from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session, contains_eager

from backend.models import Category, Discount, Shop, User
from backend.schemas.catalog import DiscountOut
from backend.services.common import deal_status, favorite_ids
from backend.utils.validators import like_pattern


@dataclass
class DiscountFilters:
    q: str | None = Query(None, max_length=100, description="Search title, shop, category, description")
    category_id: int | None = None
    category: str | None = Query(None, max_length=100, description="Category slug")
    shop_id: int | None = None
    min_percent: int | None = Query(None, ge=0, le=100)
    max_percent: int | None = Query(None, ge=0, le=100)
    deal_type: Literal["coupon", "sale", "cashback", "free_delivery"] | None = None
    availability: Literal["online", "in_store"] | None = None
    status: Literal["active", "expired", "upcoming", "all"] = "active"
    expires_before: date | None = None
    expires_after: date | None = None
    sort: Literal["newest", "highest_discount", "lowest_discount", "expiring_soon", "popular"] = "newest"
    published: Literal["yes", "no", "all"] = Query("yes", description="Admin only")


def plain_filters(**overrides) -> DiscountFilters:
    """Filters for code (not a web request): every field gets a real value instead of a Query() placeholder."""
    values = dict(q=None, category_id=None, category=None, shop_id=None, min_percent=None, max_percent=None, deal_type=None,
                  availability=None, status="all", expires_before=None, expires_after=None, sort="newest", published="all")
    values.update(overrides)
    return DiscountFilters(**values)


def build_discount_query(f: DiscountFilters, is_admin: bool):
    today = date.today()
    if not is_admin and (f.published != "yes" or f.status == "upcoming"):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Admin access required for this filter")
    if f.min_percent is not None and f.max_percent is not None and f.min_percent > f.max_percent:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "min_percent cannot be higher than max_percent")

    stmt = (
        select(Discount)
        .join(Shop, Shop.id == Discount.shop_id)
        .join(Category, Category.id == Discount.category_id)
        .options(contains_eager(Discount.shop), contains_eager(Discount.category))
    )

    # visibility
    if is_admin:
        if f.published == "yes":
            stmt = stmt.where(Discount.is_published.is_(True))
        elif f.published == "no":
            stmt = stmt.where(Discount.is_published.is_(False))
    else:
        stmt = stmt.where(Discount.is_published.is_(True), Shop.is_active.is_(True), Discount.start_date <= today)

    # active / expired
    if f.status == "active":
        stmt = stmt.where(Discount.start_date <= today, Discount.expiry_date >= today)
    elif f.status == "expired":
        stmt = stmt.where(Discount.expiry_date < today)
    elif f.status == "upcoming":
        stmt = stmt.where(Discount.start_date > today)

    # text search: every word must match at least one of the four fields
    if f.q:
        for term in f.q.split()[:5]:
            pattern = like_pattern(term[:50])
            stmt = stmt.where(or_(
                Discount.title.like(pattern, escape="\\"),
                Discount.description.like(pattern, escape="\\"),
                Shop.name.like(pattern, escape="\\"),
                Category.name.like(pattern, escape="\\"),
            ))

    if f.category_id:
        stmt = stmt.where(Discount.category_id == f.category_id)
    if f.category:
        stmt = stmt.where(Category.slug == f.category)
    if f.shop_id:
        stmt = stmt.where(Discount.shop_id == f.shop_id)
    if f.min_percent is not None:
        stmt = stmt.where(Discount.discount_percent >= f.min_percent)
    if f.max_percent is not None:
        stmt = stmt.where(Discount.discount_percent <= f.max_percent)
    if f.deal_type:
        stmt = stmt.where(Discount.deal_type == f.deal_type)
    if f.availability:  # a deal that is "both" matches online and in-store
        stmt = stmt.where(Discount.availability.in_([f.availability, "both"]))
    if f.expires_before:
        stmt = stmt.where(Discount.expiry_date <= f.expires_before)
    if f.expires_after:
        stmt = stmt.where(Discount.expiry_date >= f.expires_after)

    order = {
        "highest_discount": (Discount.discount_percent.desc(), Discount.id.desc()),
        "lowest_discount": (Discount.discount_percent.asc(), Discount.id.desc()),
        "expiring_soon": (Discount.expiry_date.asc(), Discount.id.asc()),
        "newest": (Discount.created_at.desc(), Discount.id.desc()),
        "popular": (Discount.views_count.desc(), Discount.id.desc()),   # most viewed = trending
    }[f.sort]
    return stmt.order_by(*order)


def to_discount_out(d: Discount, fav_ids: set[int], today: date | None = None) -> DiscountOut:
    today = today or date.today()
    out = DiscountOut.model_validate(d)
    out.status = deal_status(d, today)
    out.days_left = max((d.expiry_date - today).days, 0)
    out.is_favorite = d.id in fav_ids
    return out


def serialize_discounts(db: Session, discounts: list[Discount], user: User | None) -> list[DiscountOut]:
    favs = favorite_ids(db, user, [d.id for d in discounts])
    return [to_discount_out(d, favs) for d in discounts]
