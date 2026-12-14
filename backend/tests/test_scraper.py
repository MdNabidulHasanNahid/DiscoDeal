"""Tests for auto-fetching deals from shop websites. No internet needed: the download step is replaced
with the demo shop page that ships with the project."""
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from backend.config import BASE_DIR, get_settings
from backend.database import Base, SessionLocal, engine
from backend.main import app
from backend.models import Category, Discount, Shop, User
from backend.services import scraper as svc
from backend.utils.security import hash_password

DEMO_HTML = (BASE_DIR / "frontend" / "demo-shop" / "offers.html").read_text(encoding="utf-8")
CONFIG = {
    "list_url": "http://localhost:8000/demo-shop/offers.html", "item_selector": ".product-card",
    "title_selector": ".product-name", "price_selector": ".price-now", "old_price_selector": ".price-was",
    "percent_selector": ".badge-off", "link_selector": "a.product-link", "coupon_selector": ".coupon",
    "default_days": 7, "min_percent": 5, "auto_publish": True, "is_enabled": False, "interval_hours": 12,
}


@pytest.fixture(scope="module")
def client():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        cat = Category(name="Fashion", slug="fashion")
        db.add(cat)
        db.flush()
        db.add_all([Shop(name="Demo Fashion House", slug="demo", category_id=cat.id),
                    Shop(name="No Category Shop", slug="nocat"),
                    User(full_name="Admin", email="s-admin@test.com", password_hash=hash_password("Admin12345"), role="admin"),
                    User(full_name="User", email="s-user@test.com", password_hash=hash_password("User12345"))])
        db.commit()
    with TestClient(app) as c:
        yield c
    engine.dispose()


def token(c, email, pw):
    return {"Authorization": "Bearer " + c.post("/api/auth/login", json={"email": email, "password": pw}).json()["access_token"]}


@pytest.fixture()
def page(monkeypatch):
    """Lets each test decide what the 'shop website' returns."""
    holder = {"html": DEMO_HTML}
    monkeypatch.setattr(svc, "download", lambda url: holder["html"])
    return holder


# ---------- reading prices ----------
@pytest.mark.parametrize("text, expected", [
    ("৳ 1,750", "1750.00"), ("Tk. 1,200.50", "1200.50"), ("৳ ১,২০০", "1200.00"), ("BDT2500", "2500.00"),
    ("Free", None), ("", None), (None, None),
])
def test_parse_price(text, expected):
    assert svc.parse_price(text) == (Decimal(expected) if expected else None)


def test_parse_percent():
    assert svc.parse_percent("-30%") == 30
    assert svc.parse_percent("-৫০%") == 50
    assert svc.parse_percent("Save 250%") == 100
    assert svc.parse_percent("Sale") == 0


def test_parse_demo_page():
    cfg = type("Cfg", (), CONFIG)
    items = {i.title: i for i in svc.parse_items(DEMO_HTML, cfg, CONFIG["list_url"])}
    assert len(items) == 6
    assert items["Men's Cotton Panjabi"].percent == 30 and items["Men's Cotton Panjabi"].price == Decimal("1750.00")
    assert items["Denim Jacket"].percent == 15            # no badge: worked out from the two prices
    assert items["Denim Jacket"].coupon == "DENIM15"
    assert items["Kids' Hoodie"].percent == 50            # Bengali digits
    assert items["Women's Winter Shawl"].link == "http://localhost:8000/demo-shop/offers.html#winter-shawl"
    assert items["Plain T-Shirt (new arrival, no discount)"].percent == 0


# ---------- security ----------
def test_admin_only(client):
    user = token(client, "s-user@test.com", "User12345")
    assert client.get("/api/admin/scrapers", headers=user).status_code == 403
    assert client.get("/api/admin/scrapers").status_code == 401
    assert client.post("/api/admin/scrapers/1/run", headers=user).status_code == 403


def test_bad_url_rejected(client):
    admin = token(client, "s-admin@test.com", "Admin12345")
    r = client.put("/api/admin/scrapers/1", json={**CONFIG, "list_url": "file:///etc/passwd"}, headers=admin)
    assert r.status_code == 422


def test_private_network_blocked(monkeypatch):
    monkeypatch.setattr(get_settings(), "SCRAPER_ALLOW_LOCAL", False)
    for url in ("http://127.0.0.1/", "http://localhost:8000/x", "http://192.168.1.1/", "ftp://example.com"):
        with pytest.raises(svc.ScrapeError):
            svc._check_host(url)


def test_robots_txt_respected():
    class FakeClient:
        def __init__(self, robots): self.robots = robots
    import httpx
    def fake_get(client, url):
        return httpx.Response(200, text=client.robots, headers={"content-type": "text/plain"})
    original = svc._get
    svc._get = fake_get
    try:
        assert svc.robots_allows(FakeClient("User-agent: *\nDisallow: /sale"), "https://shop.test/sale/winter") is False
        assert svc.robots_allows(FakeClient("User-agent: *\nDisallow: /cart"), "https://shop.test/sale/winter") is True
    finally:
        svc._get = original


# ---------- the full flow ----------
def test_test_button_saves_nothing(client, page):
    admin = token(client, "s-admin@test.com", "Admin12345")
    r = client.post("/api/admin/scrapers/test", json=CONFIG, headers=admin)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["found"] == 6 and body["usable"] == 5
    with SessionLocal() as db:
        assert db.scalars(select(Discount)).first() is None


def test_fetch_creates_updates_and_expires(client, page):
    admin = token(client, "s-admin@test.com", "Admin12345")
    assert client.put("/api/admin/scrapers/1", json=CONFIG, headers=admin).status_code == 200

    r = client.post("/api/admin/scrapers/1/run", headers=admin).json()
    assert (r["status"], r["found"], r["added"], r["skipped"]) == ("ok", 6, 5, 1), r
    deals = client.get("/api/discounts", params={"shop_id": 1, "page_size": 50}).json()["items"]
    assert {d["title"] for d in deals} >= {"Men's Cotton Panjabi", "Denim Jacket"}

    # Running again must not create duplicates
    r = client.post("/api/admin/scrapers/1/run", headers=admin).json()
    assert (r["added"], r["updated"]) == (0, 5)

    # The shop changes its price and removes the shawl
    page["html"] = DEMO_HTML.replace("৳ 1,750", "৳ 1,500").replace("Women's Winter Shawl", "")
    r = client.post("/api/admin/scrapers/1/run", headers=admin).json()
    assert r["expired"] == 1, r
    with SessionLocal() as db:
        panjabi = db.scalar(select(Discount).where(Discount.title == "Men's Cotton Panjabi"))
        assert panjabi.discounted_price == Decimal("1500.00")
        shawl = db.scalar(select(Discount).where(Discount.title == "Women's Winter Shawl"))
        assert shawl.expiry_date < date.today()
        assert db.scalar(select(Discount).where(Discount.title.like("Plain T-Shirt%"))) is None
        assert len(db.scalars(select(Discount)).all()) == 5


def test_review_first_when_auto_publish_off(client, page):
    admin = token(client, "s-admin@test.com", "Admin12345")
    new_card = ('<div class="product-card"><span class="badge-off">-25%</span><h3 class="product-name">Leather Belt</h3>'
                '<span class="price-now">৳ 750</span><a class="product-link" href="/demo-shop/offers.html#belt">x</a></div></main>')
    page["html"] = DEMO_HTML.replace("</main>", new_card)
    client.put("/api/admin/scrapers/1", json={**CONFIG, "auto_publish": False}, headers=admin)
    client.post("/api/admin/scrapers/1/run", headers=admin)
    with SessionLocal() as db:
        assert db.scalar(select(Discount).where(Discount.title == "Leather Belt")).is_published is False


def test_broken_selectors_do_not_expire_everything(client, page):
    admin = token(client, "s-admin@test.com", "Admin12345")
    page["html"] = "<html><body>" + "<p>We changed our website design.</p>" * 30 + "</body></html>"
    r = client.post("/api/admin/scrapers/1/run", headers=admin).json()
    assert r["status"] == "error" and "No product boxes" in r["message"]
    with SessionLocal() as db:
        active = db.scalars(select(Discount).where(Discount.expiry_date >= date.today())).all()
        assert len(active) >= 4
    assert client.get("/api/admin/scrapers/1", headers=admin).json()["last_status"] == "error"


def test_shop_needs_category(client, page):
    admin = token(client, "s-admin@test.com", "Admin12345")
    client.put("/api/admin/scrapers/2", json=CONFIG, headers=admin)
    r = client.post("/api/admin/scrapers/2/run", headers=admin).json()
    assert r["status"] == "error" and "category" in r["message"]


def test_scheduler_runs_due_shops(client, page):
    admin = token(client, "s-admin@test.com", "Admin12345")
    client.put("/api/admin/scrapers/1", json={**CONFIG, "is_enabled": True}, headers=admin)
    with SessionLocal() as db:
        s = db.scalar(select(svc.ShopScraper).where(svc.ShopScraper.shop_id == 1))
        s.last_run_at = s.last_run_at - timedelta(hours=13)
        db.commit()
        assert svc.run_due(db) == 1      # shop 1 is due; shop 2 is enabled too but ran just now
        assert svc.run_due(db) == 0


def test_compressed_pages_are_read(monkeypatch):
    """Real shops send gzip-compressed pages; this used to fail with DecodingError."""
    import gzip
    import httpx
    html = DEMO_HTML.encode()
    def handler(request):
        return httpx.Response(200, content=gzip.compress(html),
                              headers={"content-type": "text/html; charset=utf-8", "content-encoding": "gzip"})
    real_client = svc._client
    monkeypatch.setattr(svc, "_client", lambda: httpx.Client(transport=httpx.MockTransport(handler), follow_redirects=False))
    monkeypatch.setattr(svc, "_check_host", lambda url: None)
    assert "Men's Cotton Panjabi" in svc.download("https://shop.example/sale")
