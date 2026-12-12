"""Numbers for the admin dashboard and reports. Everything is calculated from the database."""
from datetime import date, datetime, timedelta

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from backend.models import Category, DealSubmission, Discount, Favorite, Shop, User
from backend.services.common import deal_status


def _count(db: Session, model, *where) -> int:
    return db.scalar(select(func.count()).select_from(model).where(*where)) or 0


def _growth(db: Session, model, *where) -> float | None:
    """Percent change of the total compared with 30 days ago (None if there was nothing back then)."""
    cutoff = datetime.now() - timedelta(days=30)
    total, before = _count(db, model, *where), _count(db, model, *where, model.created_at < cutoff)
    return None if before == 0 else round((total - before) / before * 100, 1)


def dashboard(db: Session, days: int = 7) -> dict:
    today = date.today()
    active = (Discount.is_published.is_(True), Discount.start_date <= today, Discount.expiry_date >= today)
    users_where = (User.role == "user",)

    # running total of discounts at the end of each of the last N days
    start = today - timedelta(days=days - 1)
    base = _count(db, Discount, func.date(Discount.created_at) < str(start))
    per_day = {str(d): n for d, n in db.execute(
        select(func.date(Discount.created_at), func.count()).where(func.date(Discount.created_at) >= str(start)).group_by(func.date(Discount.created_at)))}
    series, running = [], base
    for i in range(days):
        day = str(start + timedelta(days=i))
        running += per_day.get(day, 0)
        series.append({"date": day, "total": running})

    breakdown = [{"name": n, "count": c} for n, c in db.execute(
        select(Category.name, func.count(Discount.id)).join(Discount, Discount.category_id == Category.id)
        .group_by(Category.id, Category.name).order_by(func.count(Discount.id).desc(), Category.name))]
    top = breakdown[:3]
    others = sum(item["count"] for item in breakdown[3:])
    if others:
        top.append({"name": "Others", "count": others})

    recent = db.execute(
        select(Discount, Shop, Category).join(Shop, Shop.id == Discount.shop_id).join(Category, Category.id == Discount.category_id)
        .order_by(Discount.created_at.desc(), Discount.id.desc()).limit(5)).all()

    return {
        "cards": {
            "total_discounts": _count(db, Discount),
            "active_discounts": _count(db, Discount, *active),
            "expired_discounts": _count(db, Discount, Discount.expiry_date < today),
            "total_shops": _count(db, Shop),
            "total_categories": _count(db, Category),
            "registered_users": _count(db, User, *users_where),
            "pending_submissions": _count(db, DealSubmission, DealSubmission.status == "pending"),
        },
        "growth_vs_last_month": {
            "discounts": _growth(db, Discount), "shops": _growth(db, Shop), "users": _growth(db, User, *users_where),
        },
        "discounts_over_time": series,
        "category_breakdown": top,
        "recent_discounts": [
            {"id": d.id, "title": d.title, "shop_name": s.name, "shop_logo_url": s.logo_url, "category_name": c.name,
             "discount_percent": d.discount_percent, "status": deal_status(d, today), "is_published": d.is_published}
            for d, s, c in recent
        ],
    }


def reports(db: Session) -> dict:
    today = date.today()
    is_active = (Discount.is_published.is_(True), Discount.start_date <= today, Discount.expiry_date >= today)

    by_category = [
        {"category": name, "total": int(total or 0), "active": int(active or 0)}
        for name, total, active in db.execute(
            select(Category.name, func.count(Discount.id),
                   func.sum(case((Discount.is_published.is_(True) & (Discount.start_date <= today) & (Discount.expiry_date >= today), 1), else_=0)))
            .outerjoin(Discount, Discount.category_id == Category.id).group_by(Category.id, Category.name).order_by(Category.name))
    ]

    shop_stats = {sid: {"views": int(v or 0), "deals": n} for sid, v, n in db.execute(
        select(Discount.shop_id, func.sum(Discount.views_count), func.count()).group_by(Discount.shop_id))}
    shop_favs = dict(db.execute(select(Discount.shop_id, func.count(Favorite.id)).join(Favorite, Favorite.discount_id == Discount.id).group_by(Discount.shop_id)).all())
    shops = []
    for shop in db.scalars(select(Shop)):
        s = shop_stats.get(shop.id, {"views": 0, "deals": 0})
        shops.append({"id": shop.id, "name": shop.name, "logo_url": shop.logo_url, "deals": s["deals"],
                      "views": s["views"], "favorites": shop_favs.get(shop.id, 0)})
    shops.sort(key=lambda s: (s["views"] + s["favorites"], s["deals"]), reverse=True)

    by_status = dict(db.execute(select(DealSubmission.status, func.count()).group_by(DealSubmission.status)).all())
    top_submitters = [{"user_id": uid, "name": name, "submissions": n} for uid, name, n in db.execute(
        select(User.id, User.full_name, func.count(DealSubmission.id)).join(DealSubmission, DealSubmission.user_id == User.id)
        .group_by(User.id, User.full_name).order_by(func.count(DealSubmission.id).desc()).limit(5))]

    return {
        "discounts_by_category": by_category,
        "popular_shops": shops[:10],
        "active_vs_expired": {
            "active": _count(db, Discount, *is_active),
            "expired": _count(db, Discount, Discount.expiry_date < today),
            "upcoming": _count(db, Discount, Discount.start_date > today),
            "unpublished": _count(db, Discount, Discount.is_published.is_(False)),
        },
        "submissions": {
            "pending": by_status.get("pending", 0), "approved": by_status.get("approved", 0),
            "rejected": by_status.get("rejected", 0), "total": sum(by_status.values()), "top_submitters": top_submitters,
        },
    }
