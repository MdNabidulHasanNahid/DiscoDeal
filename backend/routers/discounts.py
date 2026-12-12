from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import update
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.dependencies.auth import get_optional_user, require_admin
from backend.models import Category, Discount, Shop, User
from backend.schemas.auth import MessageResponse
from backend.schemas.catalog import DiscountIn, DiscountOut, PublishRequest
from backend.schemas.common import Page, make_page
from backend.services.common import log_action, paginate
from backend.services.discounts import DiscountFilters, build_discount_query, plain_filters, serialize_discounts

router = APIRouter(prefix="/api/discounts", tags=["Discounts"])


def _is_admin(user: User | None) -> bool:
    return bool(user and user.role == "admin")


def _load(db: Session, discount_id: int) -> Discount:
    discount = db.get(Discount, discount_id)
    if not discount:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Deal not found")
    return discount


def _resolve_refs(db: Session, data: DiscountIn) -> int:
    shop = db.get(Shop, data.shop_id)
    if not shop:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Selected shop does not exist")
    category_id = data.category_id or shop.category_id
    if category_id is None or db.get(Category, category_id) is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Please choose a valid category")
    return category_id


def _fresh(db: Session, discount_id: int, user: User | None) -> DiscountOut:
    db.expire_all()
    stmt = build_discount_query(plain_filters(), is_admin=True).where(Discount.id == discount_id)
    return serialize_discounts(db, [db.scalars(stmt).unique().one()], user)[0]


@router.get("", response_model=Page[DiscountOut])
def list_discounts(
    filters: DiscountFilters = Depends(),
    page: int = Query(1, ge=1),
    page_size: int = Query(12, ge=1, le=50),
    db: Session = Depends(get_db),
    user: User | None = Depends(get_optional_user),
):
    stmt = build_discount_query(filters, _is_admin(user))
    items, total = paginate(db, stmt, page, page_size)
    return make_page(serialize_discounts(db, items, user), total, page, page_size)


@router.get("/{discount_id}", response_model=DiscountOut)
def get_discount(discount_id: int, db: Session = Depends(get_db), user: User | None = Depends(get_optional_user)):
    discount = _load(db, discount_id)
    visible = discount.is_published and discount.shop.is_active
    if not visible and not _is_admin(user):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Deal not found")
    if visible:  # count a view
        db.execute(update(Discount).where(Discount.id == discount_id).values(views_count=Discount.views_count + 1))
        db.commit()
    return _fresh(db, discount_id, user)


@router.post("", response_model=DiscountOut, status_code=status.HTTP_201_CREATED)
def create_discount(data: DiscountIn, request: Request, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    category_id = _resolve_refs(db, data)
    values = data.model_dump()
    values["category_id"] = category_id
    discount = Discount(**values, created_by=admin.id)
    db.add(discount)
    db.flush()
    log_action(db, admin, request, "create", "discount", discount.id, discount.title)
    db.commit()
    return _fresh(db, discount.id, admin)


@router.put("/{discount_id}", response_model=DiscountOut)
def update_discount(discount_id: int, data: DiscountIn, request: Request, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    discount = _load(db, discount_id)
    category_id = _resolve_refs(db, data)
    for field, value in data.model_dump().items():
        setattr(discount, field, value)
    discount.category_id = category_id
    log_action(db, admin, request, "update", "discount", discount_id, discount.title)
    db.commit()
    return _fresh(db, discount_id, admin)


@router.put("/{discount_id}/publish", response_model=DiscountOut)
def set_published(discount_id: int, body: PublishRequest, request: Request, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    discount = _load(db, discount_id)
    discount.is_published = body.is_published
    log_action(db, admin, request, "publish" if body.is_published else "unpublish", "discount", discount_id, discount.title)
    db.commit()
    return _fresh(db, discount_id, admin)


@router.delete("/{discount_id}", response_model=MessageResponse)
def delete_discount(discount_id: int, request: Request, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    discount = _load(db, discount_id)
    log_action(db, admin, request, "delete", "discount", discount_id, discount.title)
    db.delete(discount)
    db.commit()
    return MessageResponse(message="Deal deleted")
