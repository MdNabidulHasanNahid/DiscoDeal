"""Auto-fetch deals from a shop's own website ("scraping").

How it works, step by step:
  1. Check the shop's robots.txt. If the shop says bots may not read the page, we stop.
  2. Download the offers page (plain HTML, like "View page source" in the browser).
  3. Find every product box with the CSS selectors saved for that shop, and read
     title, prices, discount % and link from each box.
  4. Save them as discounts. A deal fetched before is UPDATED, not duplicated
     (matched by its link). Deals that disappeared from the shop page are marked expired.

Limits (be honest about them in your report/demo):
  * Pages that build their product list with JavaScript (many big marketplaces) send an
    almost empty HTML file, so nothing is found. Those shops need an official API/feed instead.
  * If a shop redesigns its website, its selectors must be updated in the admin panel.
  * Always check a shop's Terms of Service before fetching it, and keep the interval polite.
"""
from __future__ import annotations

import hashlib
import ipaddress
import logging
import re
import socket
from dataclasses import asdict, dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from urllib.parse import urljoin, urlparse
from urllib.robotparser import RobotFileParser

import httpx
from bs4 import BeautifulSoup
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.config import get_settings
from backend.models import Discount, Shop, ShopScraper

logger = logging.getLogger("discodeal.scraper")

MAX_PAGE_BYTES = 3 * 1024 * 1024   # ignore pages bigger than 3 MB
MAX_ITEMS = 200                    # never read more than this many products from one page
TIMEOUT = 15                       # seconds
BENGALI_DIGITS = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")


class ScrapeError(Exception):
    """A problem we can explain to the admin in plain words."""

    def __init__(self, message: str, status: str = "error"):
        super().__init__(message)
        self.status = status


@dataclass
class ScrapedItem:
    title: str
    link: str | None
    price: Decimal | None
    old_price: Decimal | None
    percent: int
    coupon: str | None


# ---------------------------------------------------------------- network
def _check_host(url: str) -> None:
    """Only real public websites: blocks http://192.168..., http://localhost etc. (unless allowed in .env)."""
    parts = urlparse(url)
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise ScrapeError("The URL must start with http:// or https://")
    if get_settings().SCRAPER_ALLOW_LOCAL:
        return
    try:
        infos = socket.getaddrinfo(parts.hostname, parts.port or (443 if parts.scheme == "https" else 80))
    except socket.gaierror:
        raise ScrapeError(f"Could not find the website '{parts.hostname}'. Check the URL and your internet connection.")
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
            raise ScrapeError("This address points to a private/local network, which is not allowed. "
                              "(For the demo shop, set SCRAPER_ALLOW_LOCAL=true in .env)")


def _client() -> httpx.Client:
    return httpx.Client(
        timeout=TIMEOUT,
        follow_redirects=False,   # we follow redirects ourselves so every hop is checked
        headers={"User-Agent": get_settings().SCRAPER_USER_AGENT, "Accept": "text/html,application/xhtml+xml"},
    )


def _get(client: httpx.Client, url: str) -> httpx.Response:
    for _ in range(5):
        _check_host(url)
        with client.stream("GET", url) as r:
            if r.is_redirect and r.headers.get("location"):
                url = urljoin(url, r.headers["location"])
                continue
            body = b""
            for chunk in r.iter_bytes():
                body += chunk
                if len(body) > MAX_PAGE_BYTES:
                    raise ScrapeError("The page is too large (over 3 MB).")
            # iter_bytes() has already un-gzipped the body, so drop the compression headers;
            # otherwise httpx would try to un-gzip it a second time (DecodingError).
            headers = {k: v for k, v in r.headers.items() if k.lower() not in ("content-encoding", "content-length", "transfer-encoding")}
            return httpx.Response(r.status_code, headers=headers, content=body, request=r.request)
    raise ScrapeError("Too many redirects.")


def robots_allows(client: httpx.Client, url: str) -> bool:
    parts = urlparse(url)
    robots_url = f"{parts.scheme}://{parts.netloc}/robots.txt"
    try:
        r = _get(client, robots_url)
    except (httpx.HTTPError, ScrapeError):
        return True                       # no robots.txt reachable = no rules
    if r.status_code in (401, 403):
        return False                      # the standard: "forbidden robots.txt" means "don't crawl"
    if r.status_code >= 400:
        return True
    parser = RobotFileParser()
    parser.parse(r.text.splitlines())
    return parser.can_fetch(get_settings().SCRAPER_USER_AGENT, url)


def download(url: str) -> str:
    with _client() as client:
        if not robots_allows(client, url):
            raise ScrapeError("This shop's robots.txt does not allow bots to read this page, so DiscoDeal will not fetch it.", "blocked")
        try:
            r = _get(client, url)
        except httpx.TimeoutException:
            raise ScrapeError("The shop's website did not answer in time.")
        except httpx.HTTPError as e:
            raise ScrapeError(f"Could not download the page ({e.__class__.__name__}).")
    if r.status_code in (401, 403, 429):
        raise ScrapeError(f"The shop's website refused the request (HTTP {r.status_code}). It probably blocks bots.", "blocked")
    if r.status_code >= 400:
        raise ScrapeError(f"The shop's website returned an error (HTTP {r.status_code}).")
    if "html" not in r.headers.get("content-type", "text/html"):
        raise ScrapeError("The URL is not an HTML page.")
    return r.text


# ---------------------------------------------------------------- parsing
def parse_price(text: str | None) -> Decimal | None:
    """'৳ 1,250.00' / 'Tk. 1250' / '১২৫০ টাকা' -> Decimal('1250.00')"""
    if not text:
        return None
    m = re.search(r"\d[\d,]*(?:\.\d+)?", text.translate(BENGALI_DIGITS))
    if not m:
        return None
    try:
        value = Decimal(m.group().replace(",", ""))
    except InvalidOperation:
        return None
    return value.quantize(Decimal("0.01")) if 0 < value < Decimal("100000000") else None


def parse_percent(text: str | None) -> int:
    if not text:
        return 0
    m = re.search(r"(\d{1,3})\s*%", text.translate(BENGALI_DIGITS))
    return min(int(m.group(1)), 100) if m else 0


def _text(box, selector: str | None) -> str | None:
    if not selector:
        return None
    el = box.select_one(selector)
    if el is None:
        return None
    value = el.get_text(" ", strip=True) or el.get("content") or el.get("value") or ""
    return re.sub(r"\s+", " ", value).strip() or None


def parse_items(html: str, cfg, base_url: str) -> list[ScrapedItem]:
    soup = BeautifulSoup(html, "html.parser")
    try:
        boxes = soup.select(cfg.item_selector)[:MAX_ITEMS]
    except Exception:
        raise ScrapeError(f"The product box selector '{cfg.item_selector}' is not a valid CSS selector.")
    items = []
    for box in boxes:
        try:
            title = _text(box, cfg.title_selector)
            if not title:
                continue
            price = parse_price(_text(box, cfg.price_selector))
            old_price = parse_price(_text(box, cfg.old_price_selector))
            percent = parse_percent(_text(box, cfg.percent_selector))
            if not percent and price and old_price and old_price > price:
                percent = int(round((1 - price / old_price) * 100))
            if old_price is not None and price is not None and old_price <= price:
                old_price = None   # not really a discount
            link = None
            if cfg.link_selector:
                a = box.select_one(cfg.link_selector)
                href = a.get("href") if a else None
            else:
                a = box if box.name == "a" else box.find("a", href=True)
                href = a.get("href") if a else None
            if href and not href.lower().startswith(("javascript:", "mailto:", "#")):
                link = urljoin(base_url, href)
                if urlparse(link).scheme not in ("http", "https"):
                    link = None
            coupon = _text(box, cfg.coupon_selector)
        except Exception:
            raise ScrapeError("One of the selectors is not a valid CSS selector.")
        items.append(ScrapedItem(title=title[:200], link=link[:255] if link else None, price=price,
                                 old_price=old_price, percent=max(0, min(percent, 100)),
                                 coupon=coupon[:50] if coupon else None))
    return items


def preview(cfg) -> dict:
    """Try the settings without saving anything (used by the 'Test' button)."""
    html = download(cfg.list_url)
    items = parse_items(html, cfg, cfg.list_url)
    usable = [i for i in items if i.percent >= cfg.min_percent]
    return {"found": len(items), "usable": len(usable),
            "items": [{**asdict(i), "price": i.price and float(i.price), "old_price": i.old_price and float(i.old_price)} for i in items[:20]],
            "hint": _hint(html, items)}


def _hint(html: str, items: list) -> str | None:
    if items:
        return None
    if len(BeautifulSoup(html, "html.parser").get_text(strip=True)) < 300:
        return "The page has almost no text. It is probably built with JavaScript, which this fetcher cannot run."
    return "No product boxes matched. Open the page in Chrome, right-click a product > Inspect, and check the class names."


# ---------------------------------------------------------------- saving
def external_key(item: ScrapedItem) -> str:
    return hashlib.sha256((item.link or item.title.lower()).encode()).hexdigest()[:64]


def run(db: Session, scraper: ShopScraper, admin_id: int | None = None) -> dict:
    """Fetch one shop and save the results. Always records the outcome on the scraper row."""
    shop = db.get(Shop, scraper.shop_id)
    summary = {"found": 0, "added": 0, "updated": 0, "expired": 0, "skipped": 0}
    try:
        if shop is None:
            raise ScrapeError("The shop no longer exists.")
        if shop.category_id is None:
            raise ScrapeError("Give this shop a category first (Manage Shops > Edit); fetched deals need one.")
        html = download(scraper.list_url)
        items = parse_items(html, scraper, scraper.list_url)
        summary["found"] = len(items)
        if not items:
            raise ScrapeError(_hint(html, items) or "No products found.")
        summary.update(_save(db, shop, scraper, items, admin_id))
        scraper.last_status = "ok"
        scraper.last_message = (f"Found {summary['found']}: {summary['added']} new, {summary['updated']} updated, "
                                f"{summary['expired']} expired, {summary['skipped']} skipped (below {scraper.min_percent}% off)")
    except ScrapeError as e:
        db.rollback()
        scraper.last_status, scraper.last_message = e.status, str(e)[:500]
    except Exception:
        db.rollback()
        logger.exception("Scraper for shop %s crashed", scraper.shop_id)
        scraper.last_status, scraper.last_message = "error", "Unexpected error. See the server window for details."
    scraper.last_run_at = datetime.now()
    scraper.last_found = summary["found"]
    db.commit()
    return {**summary, "status": scraper.last_status, "message": scraper.last_message}


def _save(db: Session, shop: Shop, cfg: ShopScraper, items: list[ScrapedItem], admin_id: int | None) -> dict:
    today = date.today()
    expiry = today + timedelta(days=max(1, cfg.default_days))
    existing = {d.external_key: d for d in db.scalars(
        select(Discount).where(Discount.shop_id == shop.id, Discount.external_key.is_not(None)))}
    seen, added, updated, skipped = set(), 0, 0, 0
    for item in items:
        if item.percent < cfg.min_percent:
            skipped += 1
            continue
        key = external_key(item)
        if key in seen:
            continue
        seen.add(key)
        deal = existing.get(key)
        if deal is None:
            deal = Discount(shop_id=shop.id, category_id=shop.category_id, external_key=key, start_date=today,
                            deal_type="coupon" if item.coupon else "sale", availability="online",
                            is_published=cfg.auto_publish, created_by=admin_id,
                            description=f"Fetched automatically from {shop.name}'s website. Check the shop for the latest price.")
            db.add(deal)
            added += 1
        else:
            updated += 1
            if deal.expiry_date < today:          # it came back: start a new run of the deal
                deal.start_date = today
        deal.title = item.title
        deal.discount_percent = item.percent
        deal.discounted_price = item.price
        deal.original_price = item.old_price
        deal.coupon_code = item.coupon or deal.coupon_code
        deal.source_url = item.link or cfg.list_url[:255]
        deal.expiry_date = max(expiry, deal.start_date)
    expired = 0
    yesterday = today - timedelta(days=1)
    for key, deal in existing.items():            # no longer on the shop's page -> expire it
        if key not in seen and deal.expiry_date >= today:
            deal.expiry_date = yesterday
            deal.start_date = min(deal.start_date, yesterday)
            expired += 1
    db.flush()
    return {"added": added, "updated": updated, "expired": expired, "skipped": skipped}


def run_due(db: Session) -> int:
    """Called by the background scheduler: fetch every enabled shop whose interval has passed."""
    now, count = datetime.now(), 0
    for scraper in db.scalars(select(ShopScraper).where(ShopScraper.is_enabled.is_(True))).all():
        if scraper.last_run_at and scraper.last_run_at + timedelta(hours=scraper.interval_hours) > now:
            continue
        result = run(db, scraper)
        logger.info("Auto-fetch shop %s: %s", scraper.shop_id, result["message"])
        count += 1
    return count
