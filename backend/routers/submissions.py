from datetime import date, datetime

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from backend.database import get_db
from backend.dependencies.auth import get_current_user, require_admin
from backend.models import Category, DealSubmission, Discount, Shop, User
from backend.schemas.activity import ReviewRequest, SubmissionIn, SubmissionOut, SubmitterBrief
from backend.schemas.common import Page, make_page
from backend.services.common import log_action, paginate, unique_slug
from backend.utils.validators import like_pattern

router = APIRouter(prefix="/api/submissions", tags=["Deal submissions"])

MAX_PENDING_PER_USER = 20


def _out(sub: DealSubmission, show_user: bool) -> SubmissionOut:
    out = SubmissionOut.model_validate(sub)
    out.submitted_by = SubmitterBrief.model_validate(sub.user) if show_user and sub.user else None
    return out


@router.post("", response_model=SubmissionOut, status_code=status.HTTP_201_CREATED)
def submit_deal(data: SubmissionIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if db.get(Category, data.category_id) is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Please choose a valid category")
    pending = db.scalar(select(func.count()).select_from(DealSubmission).where(DealSubmission.user_id == user.id, DealSubmission.status == "pending")) or 0
    if pending >= MAX_PENDING_PER_USER:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "You have many deals waiting for review. Please wait for them to be reviewed first.")
    sub = DealSubmission(**data.model_dump(), user_id=user.id, status="pending")
    db.add(sub)
    db.commit()
    db.refresh(sub)
    return _out(sub, show_user=False)


@router.get("", response_model=Page[SubmissionOut])
def list_submissions(
    status_filter: str | None = Query(None, alias="status", pattern="^(pending|approved|rejected)$"),
    q: str | None = Query(None, max_length=100),
    page: int = Query(1, ge=1),
    page_size: int = Query(12, ge=1, le=50),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Admins see every submission. Everyone else sees only their own."""
    is_admin = user.role == "admin"
    stmt = select(DealSubmission).options(selectinload(DealSubmission.user), selectinload(DealSubmission.category)).order_by(DealSubmission.id.desc())
    if not is_admin:
        stmt = stmt.where(DealSubmission.user_id == user.id)
    if status_filter:
        stmt = stmt.where(DealSubmission.status == status_filter)
    if q:
        pattern = like_pattern(q.strip()[:50])
        stmt = stmt.where(or_(DealSubmission.title.like(pattern, escape="\\"), DealSubmission.shop_name.like(pattern, escape="\\")))
    items, total = paginate(db, stmt, page, page_size)
    return make_page([_out(s, is_admin) for s in items], total, page, page_size)


def _pending_submission(db: Session, submission_id: int) -> DealSubmission:
    sub = db.get(DealSubmission, submission_id)
    if not sub:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Submission not found")
    if sub.status != "pending":
        raise HTTPException(status.HTTP_409_CONFLICT, f"This submission was already {sub.status}")
    return sub


@router.put("/{submission_id}/approve", response_model=SubmissionOut)
def approve(submission_id: int, request: Request, body: ReviewRequest | None = None,
            db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    """Turns the submission into a real deal (creating the shop if it is new)."""
    body = body or ReviewRequest()
    sub = _pending_submission(db, submission_id)
    if sub.expiry_date < date.today():
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "This deal has already expired. Reject it instead.")
    if sub.category_id is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "The category of this submission was deleted. Reject it instead.")

    shop = db.scalar(select(Shop).where(func.lower(Shop.name) == sub.shop_name.lower()))
    if shop is None:
        shop = Shop(name=sub.shop_name, slug=unique_slug(db, Shop, sub.shop_name, "shop"), category_id=sub.category_id, is_active=True)
        db.add(shop)
        db.flush()

    discount = Discount(
        shop_id=shop.id, category_id=sub.category_id, title=sub.title, description=sub.description,
        discount_percent=sub.discount_percent, original_price=sub.original_price, discounted_price=sub.discounted_price,
        coupon_code=sub.coupon_code, deal_type="coupon" if sub.coupon_code else "sale", availability="online",
        start_date=sub.start_date, expiry_date=sub.expiry_date, source_url=sub.source_url,
        is_published=body.publish, created_by=sub.user_id,
    )
    db.add(discount)
    db.flush()

    sub.status, sub.admin_note = "approved", body.admin_note
    sub.reviewed_by, sub.reviewed_at, sub.discount_id = admin.id, datetime.now(), discount.id
    log_action(db, admin, request, "approve", "submission", sub.id, f"{sub.title} -> deal #{discount.id}")
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Could not create the shop or deal. Please try again.")
    db.refresh(sub)
    return _out(sub, show_user=True)


@router.put("/{submission_id}/reject", response_model=SubmissionOut)
def reject(submission_id: int, request: Request, body: ReviewRequest | None = None,
           db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    body = body or ReviewRequest()
    sub = _pending_submission(db, submission_id)
    sub.status, sub.admin_note = "rejected", body.admin_note
    sub.reviewed_by, sub.reviewed_at = admin.id, datetime.now()
    log_action(db, admin, request, "reject", "submission", sub.id, sub.title)
    db.commit()
    db.refresh(sub)
    return _out(sub, show_user=True)
