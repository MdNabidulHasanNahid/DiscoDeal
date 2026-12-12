from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.dependencies.auth import require_admin
from backend.models import Category, Discount, Shop, User
from backend.schemas.auth import MessageResponse
from backend.schemas.catalog import CategoryIn, CategoryOut
from backend.services.common import active_conditions, log_action, unique_slug

router = APIRouter(prefix="/api/categories", tags=["Categories"])


def _counts(db: Session) -> tuple[dict[int, int], dict[int, int]]:
    deals = dict(db.execute(
        select(Discount.category_id, func.count())
        .join(Shop, Shop.id == Discount.shop_id)
        .where(*active_conditions(), Shop.is_active.is_(True))
        .group_by(Discount.category_id)
    ).all())
    shops = dict(db.execute(
        select(Shop.category_id, func.count()).where(Shop.is_active.is_(True), Shop.category_id.is_not(None)).group_by(Shop.category_id)
    ).all())
    return deals, shops


def _out(c: Category, deals: dict, shops: dict) -> CategoryOut:
    out = CategoryOut.model_validate(c)
    out.deal_count, out.shop_count = deals.get(c.id, 0), shops.get(c.id, 0)
    return out


@router.get("", response_model=list[CategoryOut])
def list_categories(db: Session = Depends(get_db)):
    deals, shops = _counts(db)
    return [_out(c, deals, shops) for c in db.scalars(select(Category).order_by(Category.id))]


@router.get("/{category_id}", response_model=CategoryOut)
def get_category(category_id: int, db: Session = Depends(get_db)):
    category = db.get(Category, category_id)
    if not category:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Category not found")
    deals, shops = _counts(db)
    return _out(category, deals, shops)


@router.post("", response_model=CategoryOut, status_code=status.HTTP_201_CREATED)
def create_category(data: CategoryIn, request: Request, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    if db.scalar(select(Category.id).where(func.lower(Category.name) == data.name.lower())):
        raise HTTPException(status.HTTP_409_CONFLICT, "A category with this name already exists")
    category = Category(name=data.name, icon=data.icon, slug=unique_slug(db, Category, data.name, "category"))
    db.add(category)
    db.flush()
    log_action(db, admin, request, "create", "category", category.id, category.name)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "A category with this name already exists")
    db.refresh(category)
    return _out(category, {}, {})


@router.put("/{category_id}", response_model=CategoryOut)
def update_category(category_id: int, data: CategoryIn, request: Request, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    category = db.get(Category, category_id)
    if not category:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Category not found")
    if db.scalar(select(Category.id).where(func.lower(Category.name) == data.name.lower(), Category.id != category_id)):
        raise HTTPException(status.HTTP_409_CONFLICT, "A category with this name already exists")
    if data.name != category.name:
        category.slug = unique_slug(db, Category, data.name, "category", exclude_id=category_id)
    category.name, category.icon = data.name, data.icon
    log_action(db, admin, request, "update", "category", category_id, category.name)
    db.commit()
    db.refresh(category)
    deals, shops = _counts(db)
    return _out(category, deals, shops)


@router.delete("/{category_id}", response_model=MessageResponse)
def delete_category(category_id: int, request: Request, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    category = db.get(Category, category_id)
    if not category:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Category not found")
    used = db.scalar(select(func.count()).select_from(Discount).where(Discount.category_id == category_id)) or 0
    if used:
        raise HTTPException(status.HTTP_409_CONFLICT, f"This category still has {used} deal(s). Move or delete them first.")
    log_action(db, admin, request, "delete", "category", category_id, category.name)
    db.delete(category)
    db.commit()
    return MessageResponse(message="Category deleted")
