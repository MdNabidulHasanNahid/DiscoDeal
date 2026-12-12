from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.dependencies.auth import require_admin
from backend.models import AdminActivityLog, DealSubmission, Favorite, User
from backend.schemas.activity import AdminUserOut, UserStatusRequest
from backend.schemas.common import Page, make_page
from backend.services import stats
from backend.services.common import log_action, paginate
from backend.utils.validators import like_pattern

router = APIRouter(prefix="/api/admin", tags=["Admin"], dependencies=[Depends(require_admin)])


@router.get("/dashboard")
def dashboard(days: int = Query(7, ge=7, le=90), db: Session = Depends(get_db)):
    return stats.dashboard(db, days)


@router.get("/reports")
def reports(db: Session = Depends(get_db)):
    return stats.reports(db)


def _user_out(db: Session, users: list[User]) -> list[AdminUserOut]:
    ids = [u.id for u in users]
    subs = dict(db.execute(select(DealSubmission.user_id, func.count()).where(DealSubmission.user_id.in_(ids)).group_by(DealSubmission.user_id)).all()) if ids else {}
    favs = dict(db.execute(select(Favorite.user_id, func.count()).where(Favorite.user_id.in_(ids)).group_by(Favorite.user_id)).all()) if ids else {}
    result = []
    for u in users:
        out = AdminUserOut.model_validate(u)
        out.submissions_count, out.favorites_count = subs.get(u.id, 0), favs.get(u.id, 0)
        result.append(out)
    return result


@router.get("/users", response_model=Page[AdminUserOut])
def list_users(
    q: str | None = Query(None, max_length=100),
    role: str | None = Query(None, pattern="^(user|admin)$"),
    is_active: bool | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(12, ge=1, le=50),
    db: Session = Depends(get_db),
):
    stmt = select(User).order_by(User.id.desc())
    if q:
        pattern = like_pattern(q.strip()[:50])
        stmt = stmt.where(or_(User.full_name.like(pattern, escape="\\"), User.email.like(pattern, escape="\\")))
    if role:
        stmt = stmt.where(User.role == role)
    if is_active is not None:
        stmt = stmt.where(User.is_active.is_(is_active))
    users, total = paginate(db, stmt, page, page_size)
    return make_page(_user_out(db, users), total, page, page_size)


@router.get("/users/{user_id}", response_model=AdminUserOut)
def get_user(user_id: int, db: Session = Depends(get_db)):
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found")
    return _user_out(db, [user])[0]


@router.put("/users/{user_id}/status", response_model=AdminUserOut)
def set_user_status(user_id: int, body: UserStatusRequest, request: Request, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found")
    if user.id == admin.id:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "You cannot change your own account status")
    user.is_active = body.is_active
    log_action(db, admin, request, "activate" if body.is_active else "deactivate", "user", user.id, user.email)
    db.commit()
    return _user_out(db, [user])[0]


@router.get("/logs")
def activity_logs(page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100), db: Session = Depends(get_db)):
    stmt = (select(AdminActivityLog, User.full_name).outerjoin(User, User.id == AdminActivityLog.admin_id)
            .order_by(AdminActivityLog.id.desc()))
    rows, total = paginate(db, stmt, page, page_size, rows=True)
    items = [{"id": log.id, "admin": name, "action": log.action, "entity_type": log.entity_type, "entity_id": log.entity_id,
              "details": log.details, "created_at": log.created_at} for log, name in rows]
    return make_page(items, total, page, page_size)
