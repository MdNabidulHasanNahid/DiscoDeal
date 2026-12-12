import re
import unicodedata
from datetime import date

from fastapi import Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.models import AdminActivityLog, Discount, Favorite, User


def slugify(text: str, fallback: str = "item") -> str:
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:90] or fallback


def unique_slug(db: Session, model, text: str, fallback: str, exclude_id: int | None = None) -> str:
    base = slugify(text, fallback)
    slug, n = base, 2
    while True:
        query = select(model.id).where(model.slug == slug)
        if exclude_id:
            query = query.where(model.id != exclude_id)
        if db.scalar(query) is None:
            return slug
        slug = f"{base}-{n}"
        n += 1


def log_action(db: Session, admin: User, request: Request, action: str, entity_type: str,
               entity_id: int | None, details: str | None = None) -> None:
    """Adds an audit-log row; it is saved by the caller's db.commit() together with the change itself."""
    db.add(AdminActivityLog(
        admin_id=admin.id, action=action, entity_type=entity_type, entity_id=entity_id,
        details=(details or "")[:500] or None, ip_address=request.client.host if request.client else None,
    ))


def paginate(db: Session, stmt, page: int, page_size: int, rows: bool = False):
    total = db.scalar(select(func.count()).select_from(stmt.order_by(None).subquery())) or 0
    paged = stmt.limit(page_size).offset((page - 1) * page_size)
    result = db.execute(paged).unique().all() if rows else db.scalars(paged).unique().all()
    return result, total


def deal_status(d: Discount, today: date | None = None) -> str:
    today = today or date.today()
    if d.start_date > today:
        return "upcoming"
    return "expired" if d.expiry_date < today else "active"


def active_conditions(today: date | None = None):
    """SQL conditions for a deal that is published and currently running."""
    today = today or date.today()
    return (Discount.is_published.is_(True), Discount.start_date <= today, Discount.expiry_date >= today)


def favorite_ids(db: Session, user: User | None, discount_ids: list[int]) -> set[int]:
    if not user or not discount_ids:
        return set()
    return set(db.scalars(select(Favorite.discount_id).where(Favorite.user_id == user.id, Favorite.discount_id.in_(discount_ids))))
