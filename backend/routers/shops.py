from datetime import date

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from backend.database import get_db
from backend.dependencies.auth import get_optional_user, require_admin
from backend.models import Category, Discount, Shop, User
from backend.schemas.auth import MessageResponse
from backend.schemas.catalog import ShopIn, ShopOut
from backend.schemas.common import Page, make_page
from backend.services.common import active_conditions, log_action, paginate, unique_slug
from backend.utils.validators import like_pattern

router = APIRouter(prefix="/api/shops", tags=["Shops"])


def _active_deals_subquery():
    return (
        select(Discount.shop_id.label("shop_id"), func.count().label("n"))
        .where(*active_conditions(date.today()))
        .group_by(Discount.shop_id)
        .subquery()
    )


def _to_out(shop: Shop, n: int) -> ShopOut:
    out = ShopOut.model_validate(shop)
    out.active_deals_count = n or 0
    return out


def _check_category(db: Session, category_id: int | None):
    if category_id is not None and db.get(Category, category_id) is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Selected category does not exist")


@router.get("", response_model=Page[ShopOut])
def list_shops(
    q: str | None = Query(None, max_length=100),
    category_id: int | None = None,
    include_inactive: bool = False,
    sort: Literal["name", "deals"] = "name",
    page: int = Query(1, ge=1),
    page_size: int = Query(12, ge=1, le=50),
    db: Session = Depends(get_db),
    user: User | None = Depends(get_optional_user),
):
    if include_inactive and not (user and user.role == "admin"):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Admin access required")
    counts = _active_deals_subquery()
    stmt = (
        select(Shop, counts.c.n)
        .outerjoin(counts, counts.c.shop_id == Shop.id)
        .options(selectinload(Shop.category))
    )
    if sort == "deals":  # most active deals first
        stmt = stmt.order_by(func.coalesce(counts.c.n, 0).desc(), Shop.name)
    else:
        stmt = stmt.order_by(Shop.name)
    if not include_inactive:
        stmt = stmt.where(Shop.is_active.is_(True))
    if category_id:
        stmt = stmt.where(Shop.category_id == category_id)
    if q:
        for term in q.split()[:5]:
            pattern = like_pattern(term[:50])
            stmt = stmt.where(or_(Shop.name.like(pattern, escape="\\"), Shop.description.like(pattern, escape="\\")))
    rows, total = paginate(db, stmt, page, page_size, rows=True)
    return make_page([_to_out(s, n) for s, n in rows], total, page, page_size)


@router.get("/{shop_id}", response_model=ShopOut)
def get_shop(shop_id: int, db: Session = Depends(get_db), user: User | None = Depends(get_optional_user)):
    counts = _active_deals_subquery()
    row = db.execute(
        select(Shop, counts.c.n).outerjoin(counts, counts.c.shop_id == Shop.id).options(selectinload(Shop.category)).where(Shop.id == shop_id)
    ).first()
    if not row or (not row[0].is_active and not (user and user.role == "admin")):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Shop not found")
    return _to_out(*row)


@router.post("", response_model=ShopOut, status_code=status.HTTP_201_CREATED)
def create_shop(data: ShopIn, request: Request, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    _check_category(db, data.category_id)
    if db.scalar(select(Shop.id).where(func.lower(Shop.name) == data.name.lower())):
        raise HTTPException(status.HTTP_409_CONFLICT, "A shop with this name already exists")
    shop = Shop(**data.model_dump(), slug=unique_slug(db, Shop, data.name, "shop"))
    db.add(shop)
    db.flush()
    log_action(db, admin, request, "create", "shop", shop.id, shop.name)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "A shop with this name already exists")
    return get_shop(shop.id, db, admin)


@router.put("/{shop_id}", response_model=ShopOut)
def update_shop(shop_id: int, data: ShopIn, request: Request, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    shop = db.get(Shop, shop_id)
    if not shop:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Shop not found")
    _check_category(db, data.category_id)
    if db.scalar(select(Shop.id).where(func.lower(Shop.name) == data.name.lower(), Shop.id != shop_id)):
        raise HTTPException(status.HTTP_409_CONFLICT, "A shop with this name already exists")
    if data.name != shop.name:
        shop.slug = unique_slug(db, Shop, data.name, "shop", exclude_id=shop_id)
    for field, value in data.model_dump().items():
        setattr(shop, field, value)
    log_action(db, admin, request, "update", "shop", shop_id, shop.name)
    db.commit()
    return get_shop(shop_id, db, admin)


@router.delete("/{shop_id}", response_model=MessageResponse)
def delete_shop(shop_id: int, request: Request, force: bool = False, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    """To hide a shop without losing data, set is_active=false with PUT instead."""
    shop = db.get(Shop, shop_id)
    if not shop:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Shop not found")
    deal_count = db.scalar(select(func.count()).select_from(Discount).where(Discount.shop_id == shop_id)) or 0
    if deal_count and not force:
        raise HTTPException(status.HTTP_409_CONFLICT, f"This shop has {deal_count} deal(s). Deactivate it instead, or confirm deleting the shop together with its deals.")
    log_action(db, admin, request, "delete", "shop", shop_id, f"{shop.name} (+{deal_count} deals)")
    db.delete(shop)
    db.commit()
    return MessageResponse(message="Shop deleted")
