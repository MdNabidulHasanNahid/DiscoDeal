"""Auto-fetch settings for a shop: where its offers page is and how to read deals from it."""
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, SmallInteger, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.database import Base


class ShopScraper(Base):
    __tablename__ = "shop_scrapers"

    id: Mapped[int] = mapped_column(primary_key=True)
    shop_id: Mapped[int] = mapped_column(ForeignKey("shops.id", ondelete="CASCADE"), unique=True)

    # Where to look
    list_url: Mapped[str] = mapped_column(String(500))
    # CSS selectors (the same ones you use in a .css file, e.g. ".product-card" or "h3.title")
    item_selector: Mapped[str] = mapped_column(String(200))           # one box per product/offer
    title_selector: Mapped[str] = mapped_column(String(200))
    price_selector: Mapped[str | None] = mapped_column(String(200))   # the current (sale) price
    old_price_selector: Mapped[str | None] = mapped_column(String(200))  # the crossed-out price
    percent_selector: Mapped[str | None] = mapped_column(String(200))    # e.g. "-30%" badge
    link_selector: Mapped[str | None] = mapped_column(String(200))       # <a> to the product page
    coupon_selector: Mapped[str | None] = mapped_column(String(200))

    # What to do with the results
    default_days: Mapped[int] = mapped_column(SmallInteger, default=7)   # expiry date when the shop shows none
    min_percent: Mapped[int] = mapped_column(SmallInteger, default=1)    # ignore items with a smaller discount
    auto_publish: Mapped[bool] = mapped_column(Boolean, default=False)   # False = admin reviews first
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True)      # include in the automatic schedule
    interval_hours: Mapped[int] = mapped_column(SmallInteger, default=12)

    # Result of the last run
    last_run_at: Mapped[datetime | None] = mapped_column(DateTime)
    last_status: Mapped[str | None] = mapped_column(String(20))         # ok / error / blocked
    last_message: Mapped[str | None] = mapped_column(String(500))
    last_found: Mapped[int] = mapped_column(default=0)

    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())

    shop = relationship("Shop")
