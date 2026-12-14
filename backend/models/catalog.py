"""Categories, shops and discounts (the main catalogue)."""
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Boolean, Date, DateTime, Enum, ForeignKey, Numeric, SmallInteger, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.database import Base


class Category(Base):
    __tablename__ = "categories"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(80), unique=True)
    slug: Mapped[str] = mapped_column(String(100), unique=True)
    icon: Mapped[str | None] = mapped_column(String(100))
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())

    shops: Mapped[list["Shop"]] = relationship(back_populates="category")
    discounts: Mapped[list["Discount"]] = relationship(back_populates="category")


class Shop(Base):
    __tablename__ = "shops"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120), unique=True)
    slug: Mapped[str] = mapped_column(String(140), unique=True)
    category_id: Mapped[int | None] = mapped_column(ForeignKey("categories.id", ondelete="SET NULL"))
    description: Mapped[str | None] = mapped_column(String(500))
    logo_url: Mapped[str | None] = mapped_column(String(255))
    website_url: Mapped[str | None] = mapped_column(String(255))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())

    category: Mapped["Category | None"] = relationship(back_populates="shops")
    discounts: Mapped[list["Discount"]] = relationship(back_populates="shop", cascade="all, delete-orphan")


class Discount(Base):
    __tablename__ = "discounts"
    __table_args__ = (UniqueConstraint("shop_id", "external_key", name="uq_discounts_shop_external"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    shop_id: Mapped[int] = mapped_column(ForeignKey("shops.id", ondelete="CASCADE"))
    category_id: Mapped[int] = mapped_column(ForeignKey("categories.id", ondelete="RESTRICT"))
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str | None] = mapped_column(Text)
    discount_percent: Mapped[int] = mapped_column(SmallInteger, default=0)
    original_price: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    discounted_price: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    coupon_code: Mapped[str | None] = mapped_column(String(50))
    deal_type: Mapped[str] = mapped_column(Enum("coupon", "sale", "cashback", "free_delivery", name="deal_type"), default="sale")
    availability: Mapped[str] = mapped_column(Enum("online", "in_store", "both", name="availability"), default="online")
    start_date: Mapped[date] = mapped_column(Date)
    expiry_date: Mapped[date] = mapped_column(Date)
    terms: Mapped[str | None] = mapped_column(Text)
    source_url: Mapped[str | None] = mapped_column(String(255))
    external_key: Mapped[str | None] = mapped_column(String(64))  # set for auto-fetched deals, so re-fetching updates instead of duplicating
    is_published: Mapped[bool] = mapped_column(Boolean, default=True)
    views_count: Mapped[int] = mapped_column(default=0)
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())

    shop: Mapped["Shop"] = relationship(back_populates="discounts")
    category: Mapped["Category"] = relationship(back_populates="discounts")
