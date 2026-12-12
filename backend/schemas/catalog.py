from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, BeforeValidator, ConfigDict, Field, field_validator, model_validator

from backend.utils.validators import blank_to_none, clean_icon, clean_media, clean_url

Url = Annotated[str | None, AfterValidator(clean_url)]
Media = Annotated[str | None, AfterValidator(clean_media)]
Icon = Annotated[str | None, AfterValidator(clean_icon)]
Text = Annotated[str | None, BeforeValidator(blank_to_none)]
Money = Annotated[Decimal | None, Field(default=None, ge=0, max_digits=10, decimal_places=2)]

DealType = Literal["coupon", "sale", "cashback", "free_delivery"]
Availability = Literal["online", "in_store", "both"]


# ---------- categories ----------
class CategoryBrief(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    slug: str
    icon: str | None = None


class CategoryOut(CategoryBrief):
    deal_count: int = 0
    shop_count: int = 0
    created_at: datetime | None = None


class CategoryIn(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    icon: Icon = None

    @field_validator("name")
    @classmethod
    def tidy(cls, v: str) -> str:
        return " ".join(v.split())


# ---------- shops ----------
class ShopBrief(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    slug: str
    logo_url: str | None = None
    website_url: str | None = None


class ShopOut(ShopBrief):
    category: CategoryBrief | None = None
    description: str | None = None
    is_active: bool = True
    active_deals_count: int = 0
    created_at: datetime | None = None


class ShopIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    category_id: int | None = None
    description: Text = Field(None, max_length=500)
    logo_url: Media = None
    website_url: Url = None
    is_active: bool = True

    @field_validator("name")
    @classmethod
    def tidy(cls, v: str) -> str:
        return " ".join(v.split())


# ---------- discounts ----------
class DiscountIn(BaseModel):
    shop_id: int
    category_id: int | None = None  # defaults to the shop's category
    title: str = Field(min_length=3, max_length=200)
    description: Text = Field(None, max_length=2000)
    discount_percent: int = Field(ge=0, le=100)
    original_price: Money
    discounted_price: Money
    coupon_code: Text = Field(None, max_length=50)
    deal_type: DealType = "sale"
    availability: Availability = "online"
    start_date: date
    expiry_date: date
    terms: Text = Field(None, max_length=2000)
    source_url: Url = None
    is_published: bool = True

    @model_validator(mode="after")
    def check_consistency(self):
        if self.expiry_date < self.start_date:
            raise ValueError("Expiry date cannot be before the start date")
        if self.original_price is not None and self.discounted_price is not None and self.discounted_price > self.original_price:
            raise ValueError("Discounted price cannot be higher than the original price")
        return self


class DiscountOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    title: str
    description: str | None = None
    discount_percent: int
    original_price: float | None = None
    discounted_price: float | None = None
    coupon_code: str | None = None
    deal_type: str
    availability: str
    start_date: date
    expiry_date: date
    terms: str | None = None
    source_url: str | None = None
    is_published: bool
    views_count: int = 0
    created_at: datetime | None = None
    shop: ShopBrief
    category: CategoryBrief
    # computed for each request
    status: str = "active"        # active | expired | upcoming
    days_left: int = 0
    is_favorite: bool = False


class PublishRequest(BaseModel):
    is_published: bool
