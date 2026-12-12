from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, contains_eager

from backend.database import get_db
from backend.dependencies.auth import get_current_user
from backend.models import Category, Discount, Favorite, Shop, User
from backend.schemas.auth import MessageResponse
from backend.schemas.catalog import DiscountOut
from backend.services.discounts import to_discount_out

router = APIRouter(prefix="/api/favorites", tags=["Favorites"])


@router.get("", response_model=list[DiscountOut])
def my_favorites(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """Saved deals, newest first. Expired deals stay in the list (they show status 'expired')."""
    stmt = (
        select(Discount)
        .join(Favorite, Favorite.discount_id == Discount.id)
        .join(Shop, Shop.id == Discount.shop_id)
        .join(Category, Category.id == Discount.category_id)
        .options(contains_eager(Discount.shop), contains_eager(Discount.category))
        .where(Favorite.user_id == user.id, Discount.is_published.is_(True))
        .order_by(Favorite.id.desc())
    )
    deals = db.scalars(stmt).unique().all()
    ids = {d.id for d in deals}
    return [to_discount_out(d, ids) for d in deals]


@router.post("/{discount_id}", response_model=MessageResponse, status_code=status.HTTP_201_CREATED)
def add_favorite(discount_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    discount = db.get(Discount, discount_id)
    if not discount or not discount.is_published:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Deal not found")
    exists = db.scalar(select(Favorite.id).where(Favorite.user_id == user.id, Favorite.discount_id == discount_id))
    if not exists:
        db.add(Favorite(user_id=user.id, discount_id=discount_id))
        try:
            db.commit()
        except IntegrityError:  # double click: already saved, which is fine
            db.rollback()
    return MessageResponse(message="Saved to favorites")


@router.delete("/{discount_id}", response_model=MessageResponse)
def remove_favorite(discount_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    db.execute(delete(Favorite).where(Favorite.user_id == user.id, Favorite.discount_id == discount_id))
    db.commit()
    return MessageResponse(message="Removed from favorites")
