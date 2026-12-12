from datetime import date, datetime
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from backend.schemas.auth import UserOut
from backend.schemas.catalog import CategoryBrief, Money, Text, Url


class SubmissionIn(BaseModel):
    shop_name: str = Field(min_length=2, max_length=120)
    title: str = Field(min_length=3, max_length=200)
    category_id: int
    discount_percent: int = Field(ge=0, le=100)
    original_price: Money
    discounted_price: Money
    coupon_code: Text = Field(None, max_length=50)
    description: Text = Field(None, max_length=2000)
    start_date: date
    expiry_date: date
    source_url: Url = None

    @field_validator("shop_name", "title")
    @classmethod
    def tidy(cls, v: str) -> str:
        return " ".join(v.split())

    @model_validator(mode="after")
    def check_consistency(self):
        if self.expiry_date < self.start_date:
            raise ValueError("Expiry date cannot be before the start date")
        if self.expiry_date < date.today():
            raise ValueError("This deal has already expired")
        if self.original_price is not None and self.discounted_price is not None and self.discounted_price > self.original_price:
            raise ValueError("Discounted price cannot be higher than the original price")
        return self


class SubmitterBrief(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    full_name: str
    email: str


class SubmissionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    shop_name: str
    title: str
    category: CategoryBrief | None = None
    discount_percent: int
    original_price: float | None = None
    discounted_price: float | None = None
    coupon_code: str | None = None
    description: str | None = None
    start_date: date
    expiry_date: date
    source_url: str | None = None
    status: str
    admin_note: str | None = None
    reviewed_at: datetime | None = None
    discount_id: int | None = None
    created_at: datetime | None = None
    submitted_by: SubmitterBrief | None = None  # shown to admins only


class ReviewRequest(BaseModel):
    admin_note: Text = Field(None, max_length=500)
    publish: bool = True  # approve only: publish the new deal right away


class UserStatusRequest(BaseModel):
    is_active: bool


class AdminUserOut(UserOut):
    submissions_count: int = 0
    favorites_count: int = 0
