"""Tests for categories, shops, discounts, uploads, favorites, submissions and admin.
Run from the project folder:  python -m pytest backend/tests -v
"""
import io
import shutil
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from backend.config import get_settings
from backend.database import Base, SessionLocal, engine
from backend.main import app
from backend.models import AdminActivityLog, Category, Discount, Shop, User
from backend.utils.security import hash_password

TODAY = date.today()
PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 64


def d(offset):
    return str(TODAY + timedelta(days=offset))


@pytest.fixture(scope="module")
def client():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        fashion, tech = Category(name="Fashion", slug="fashion"), Category(name="Electronics", slug="electronics")
        db.add_all([fashion, tech])
        db.flush()
        aarong = Shop(name="Aarong", slug="aarong", category_id=fashion.id)
        samsung = Shop(name="Samsung", slug="samsung", category_id=tech.id)
        hidden_shop = Shop(name="Closed Shop", slug="closed-shop", category_id=tech.id, is_active=False)
        db.add_all([aarong, samsung, hidden_shop])
        db.flush()

        def deal(shop, cat, title, pct, start, end, **kw):
            return Discount(shop_id=shop.id, category_id=cat.id, title=title, discount_percent=pct,
                            start_date=TODAY + timedelta(days=start), expiry_date=TODAY + timedelta(days=end), **kw)
        db.add_all([
            deal(aarong, fashion, "Kurta sale", 20, -1, 5, description="Cotton kurta and panjabi", availability="in_store"),
            deal(samsung, tech, "Phone deal", 30, -1, 3, deal_type="coupon", coupon_code="PH30", availability="online"),
            deal(samsung, tech, "TV 50% off", 50, -1, 10, availability="both"),
            deal(aarong, fashion, "Old shawl sale", 15, -30, -2),
            deal(aarong, fashion, "Secret draft", 40, -1, 5, is_published=False),
            deal(aarong, fashion, "Coming soon", 25, 3, 9),
            deal(hidden_shop, tech, "Closed shop deal", 10, -1, 5),
        ])
        db.add_all([
            User(full_name="Admin A", email="api-admin@test.com", password_hash=hash_password("Admin12345"), role="admin"),
            User(full_name="Normal N", email="api-user@test.com", password_hash=hash_password("User12345"), role="user"),
            User(full_name="Other O", email="api-other@test.com", password_hash=hash_password("User12345"), role="user"),
        ])
        db.commit()
    with TestClient(app) as c:
        yield c
    engine.dispose()
    shutil.rmtree(get_settings().upload_path, ignore_errors=True)


def token(client, email, password):
    return client.post("/api/auth/login", json={"email": email, "password": password}).json()["access_token"]


@pytest.fixture(scope="module")
def admin(client):
    return {"Authorization": "Bearer " + token(client, "api-admin@test.com", "Admin12345")}


@pytest.fixture(scope="module")
def user(client):
    return {"Authorization": "Bearer " + token(client, "api-user@test.com", "User12345")}


@pytest.fixture(scope="module")
def other(client):
    return {"Authorization": "Bearer " + token(client, "api-other@test.com", "User12345")}


def titles(resp):
    return [i["title"] for i in resp.json()["items"]]


def sid(name):
    with SessionLocal() as db:
        return db.scalar(select(Shop.id).where(Shop.name == name))


def cid(name):
    with SessionLocal() as db:
        return db.scalar(select(Category.id).where(Category.name == name))


def did(title):
    with SessionLocal() as db:
        return db.scalar(select(Discount.id).where(Discount.title == title))


# ---------------------------------------------------------------- discounts: public listing
def test_public_list_shows_only_active_published_deals_of_active_shops(client):
    r = client.get("/api/discounts")
    assert r.status_code == 200
    assert sorted(titles(r)) == ["Kurta sale", "Phone deal", "TV 50% off"]
    assert r.json()["total"] == 3


def test_deal_fields(client):
    item = next(i for i in client.get("/api/discounts?q=phone").json()["items"])
    assert item["shop"]["name"] == "Samsung" and item["category"]["name"] == "Electronics"
    assert item["status"] == "active" and item["days_left"] == 3 and item["is_favorite"] is False


@pytest.mark.parametrize("params,expected", [
    ("max_percent=20", ["Kurta sale"]),
    ("min_percent=20&max_percent=50", ["Kurta sale", "Phone deal", "TV 50% off"]),
    ("min_percent=50", ["TV 50% off"]),
    ("category=fashion", ["Kurta sale"]),
    ("deal_type=coupon", ["Phone deal"]),
    ("availability=in_store", ["Kurta sale", "TV 50% off"]),     # 'both' matches too
    ("availability=online", ["Phone deal", "TV 50% off"]),
    ("expires_before=" + d(4), ["Phone deal"]),
])
def test_filters(client, params, expected):
    assert sorted(titles(client.get("/api/discounts?" + params))) == sorted(expected)


@pytest.mark.parametrize("q,expected", [
    ("kurta", ["Kurta sale"]),               # title
    ("panjabi", ["Kurta sale"]),             # description
    ("samsung", ["Phone deal", "TV 50% off"]),   # shop name
    ("electronics", ["Phone deal", "TV 50% off"]),  # category name
    ("samsung tv", ["TV 50% off"]),          # words combine with AND
    ("50%", ["TV 50% off"]),                 # a literal percent sign is matched as text
    ("k%a", []),                             # ...and is NOT a wildcard (would match "Kurta" otherwise)
    ("p_one", []),                           # underscore is not a single-character wildcard either
])
def test_search(client, q, expected):
    assert sorted(titles(client.get("/api/discounts", params={"q": q}))) == sorted(expected)


def test_search_and_filters_work_together(client):
    r = client.get("/api/discounts?q=samsung&min_percent=40")
    assert titles(r) == ["TV 50% off"]


def test_sorting(client):
    assert titles(client.get("/api/discounts?sort=highest_discount")) == ["TV 50% off", "Phone deal", "Kurta sale"]
    assert titles(client.get("/api/discounts?sort=lowest_discount")) == ["Kurta sale", "Phone deal", "TV 50% off"]
    assert titles(client.get("/api/discounts?sort=expiring_soon")) == ["Phone deal", "Kurta sale", "TV 50% off"]


def test_popular_and_shop_deal_sorts(client):
    with SessionLocal() as db:
        db.query(Discount).filter(Discount.title == "Kurta sale").update({"views_count": 9999})
        db.commit()
    assert titles(client.get("/api/discounts?sort=popular"))[0] == "Kurta sale"
    names = [s["name"] for s in client.get("/api/shops?sort=deals").json()["items"]]
    assert names.index("Samsung") < names.index("Aarong")      # Samsung has 2 active deals, Aarong 1


def test_pagination(client):
    r = client.get("/api/discounts?page_size=2&sort=highest_discount").json()
    assert r["total"] == 3 and r["pages"] == 2 and len(r["items"]) == 2
    assert [i["title"] for i in client.get("/api/discounts?page_size=2&page=2&sort=highest_discount").json()["items"]] == ["Kurta sale"]
    assert client.get("/api/discounts?page_size=500").status_code == 422


def test_expired_list_and_admin_only_filters(client, admin, user):
    assert titles(client.get("/api/discounts?status=expired")) == ["Old shawl sale"]
    assert client.get("/api/discounts?status=upcoming").status_code == 403
    assert client.get("/api/discounts?published=all").status_code == 403
    assert client.get("/api/discounts?published=all", headers=user).status_code == 403
    assert "Secret draft" in titles(client.get("/api/discounts?published=all&status=all", headers=admin))
    assert titles(client.get("/api/discounts?status=upcoming", headers=admin)) == ["Coming soon"]


def test_bad_filter_values_rejected(client):
    assert client.get("/api/discounts?sort=banana").status_code == 422
    assert client.get("/api/discounts?min_percent=60&max_percent=10").status_code == 400
    assert client.get("/api/discounts?q=" + "x" * 101).status_code == 422


def test_sql_injection_attempt_is_harmless(client):
    r = client.get("/api/discounts", params={"q": "' OR 1=1; DROP TABLE discounts; --"})
    assert r.status_code == 200 and r.json()["total"] == 0
    assert client.get("/api/discounts").json()["total"] == 3


# ---------------------------------------------------------------- discount detail
def test_detail_visibility_and_view_counter(client, admin):
    draft, deal_id = did("Secret draft"), did("Phone deal")
    assert client.get(f"/api/discounts/{draft}").status_code == 404
    assert client.get(f"/api/discounts/{draft}", headers=admin).status_code == 200
    assert client.get(f"/api/discounts/{did('Closed shop deal')}").status_code == 404
    before = client.get(f"/api/discounts/{deal_id}").json()["views_count"]
    after = client.get(f"/api/discounts/{deal_id}").json()["views_count"]
    assert after == before + 1
    assert client.get("/api/discounts/999999").status_code == 404


# ---------------------------------------------------------------- discounts: admin CRUD
def payload(**kw):
    base = {"shop_id": sid("Aarong"), "title": "New test deal", "discount_percent": 25, "original_price": "1000.00",
            "discounted_price": "750.00", "start_date": d(0), "expiry_date": d(7), "source_url": "https://example.com/deal"}
    base.update(kw)
    return base


def test_create_update_publish_delete_discount(client, admin, user):
    assert client.post("/api/discounts", json=payload()).status_code == 401
    assert client.post("/api/discounts", json=payload(), headers=user).status_code == 403

    r = client.post("/api/discounts", json=payload(), headers=admin)
    assert r.status_code == 201
    deal = r.json()
    assert deal["category"]["name"] == "Fashion"  # taken from the shop
    assert deal["original_price"] == 1000.0 and deal["discounted_price"] == 750.0

    r = client.put(f"/api/discounts/{deal['id']}", json=payload(title="Edited title", discount_percent=30), headers=admin)
    assert r.status_code == 200 and r.json()["title"] == "Edited title" and r.json()["discount_percent"] == 30

    r = client.put(f"/api/discounts/{deal['id']}/publish", json={"is_published": False}, headers=admin)
    assert r.json()["is_published"] is False
    assert client.get(f"/api/discounts/{deal['id']}").status_code == 404
    client.put(f"/api/discounts/{deal['id']}/publish", json={"is_published": True}, headers=admin)
    assert client.get(f"/api/discounts/{deal['id']}").status_code == 200

    assert client.delete(f"/api/discounts/{deal['id']}", headers=user).status_code == 403
    assert client.delete(f"/api/discounts/{deal['id']}", headers=admin).status_code == 200
    assert client.get(f"/api/discounts/{deal['id']}", headers=admin).status_code == 404


@pytest.mark.parametrize("changes", [
    {"expiry_date": d(-5)},                                   # ends before it starts
    {"discount_percent": 150},
    {"discounted_price": "2000.00"},                          # higher than original
    {"title": "ab"},
    {"source_url": "javascript:alert(1)"},
    {"shop_id": 999999},
    {"deal_type": "magic"},
])
def test_invalid_discount_rejected(client, admin, changes):
    assert client.post("/api/discounts", json=payload(**changes), headers=admin).status_code in (400, 422)


# ---------------------------------------------------------------- categories
def test_categories_list_counts(client):
    items = {c["name"]: c for c in client.get("/api/categories").json()}
    assert items["Fashion"]["deal_count"] == 1 and items["Electronics"]["deal_count"] == 2
    assert client.get(f"/api/categories/{items['Fashion']['id']}").json()["name"] == "Fashion"
    assert client.get("/api/categories/999999").status_code == 404


def test_category_crud_and_rules(client, admin, user):
    assert client.post("/api/categories", json={"name": "Books"}, headers=user).status_code == 403
    r = client.post("/api/categories", json={"name": "Books", "icon": "fa-solid fa-book"}, headers=admin)
    assert r.status_code == 201 and r.json()["slug"] == "books"
    cat_id = r.json()["id"]
    assert client.post("/api/categories", json={"name": "books"}, headers=admin).status_code == 409
    assert client.post("/api/categories", json={"name": "Bad", "icon": "<script>"}, headers=admin).status_code == 422
    r = client.put(f"/api/categories/{cat_id}", json={"name": "Books & Media", "icon": "fa-solid fa-book"}, headers=admin)
    assert r.json()["name"] == "Books & Media" and r.json()["slug"] == "books-media"
    assert client.delete(f"/api/categories/{cat_id}", headers=admin).status_code == 200
    # a category that still has deals cannot be deleted
    assert client.delete(f"/api/categories/{cid('Fashion')}", headers=admin).status_code == 409


# ---------------------------------------------------------------- shops
def test_shop_list_counts_search_and_visibility(client, admin):
    r = client.get("/api/shops").json()
    shops = {s["name"]: s for s in r["items"]}
    assert "Closed Shop" not in shops
    assert shops["Samsung"]["active_deals_count"] == 2 and shops["Samsung"]["category"]["name"] == "Electronics"
    assert [s["name"] for s in client.get("/api/shops?q=aar").json()["items"]] == ["Aarong"]
    assert client.get("/api/shops?include_inactive=true").status_code == 403
    assert "Closed Shop" in [s["name"] for s in client.get("/api/shops?include_inactive=true", headers=admin).json()["items"]]
    assert client.get(f"/api/shops/{sid('Closed Shop')}").status_code == 404
    assert client.get(f"/api/shops/{sid('Samsung')}").json()["active_deals_count"] == 2


def test_shop_crud(client, admin, user):
    body = {"name": "Test Mart", "category_id": cid("Fashion"), "description": "A shop", "website_url": "https://testmart.example"}
    assert client.post("/api/shops", json=body, headers=user).status_code == 403
    r = client.post("/api/shops", json=body, headers=admin)
    assert r.status_code == 201 and r.json()["slug"] == "test-mart"
    shop_id = r.json()["id"]
    assert client.post("/api/shops", json=body, headers=admin).status_code == 409
    assert client.post("/api/shops", json={**body, "name": "Other", "category_id": 99999}, headers=admin).status_code == 400
    assert client.post("/api/shops", json={**body, "name": "Other", "website_url": "ftp://x"}, headers=admin).status_code == 422
    r = client.put(f"/api/shops/{shop_id}", json={**body, "name": "Test Mart Plus", "is_active": False}, headers=admin)
    assert r.json()["slug"] == "test-mart-plus" and r.json()["is_active"] is False
    assert client.delete(f"/api/shops/{shop_id}", headers=admin).status_code == 200


def test_deleting_shop_with_deals_needs_force(client, admin):
    shop_id = client.post("/api/shops", json={"name": "Temp Shop", "category_id": cid("Fashion")}, headers=admin).json()["id"]
    client.post("/api/discounts", json=payload(shop_id=shop_id, title="Temp deal"), headers=admin)
    assert client.delete(f"/api/shops/{shop_id}", headers=admin).status_code == 409
    assert client.delete(f"/api/shops/{shop_id}?force=true", headers=admin).status_code == 200
    assert did("Temp deal") is None


# ---------------------------------------------------------------- uploads
def test_image_upload_rules(client, admin, user):
    files = lambda data, name="logo.png": {"file": (name, io.BytesIO(data), "image/png")}
    assert client.post("/api/uploads/image", files=files(PNG)).status_code == 401
    assert client.post("/api/uploads/image", files=files(PNG), headers=user).status_code == 403
    r = client.post("/api/uploads/image", files=files(PNG), headers=admin)
    assert r.status_code == 201 and r.json()["url"].startswith("/uploads/logos/") and r.json()["url"].endswith(".png")
    assert client.get(r.json()["url"]).status_code == 200               # file is served
    assert client.post("/api/uploads/image", files=files(b"<svg onload=alert(1)>", "x.png"), headers=admin).status_code == 400
    assert client.post("/api/uploads/image", files=files(b"not an image at all", "evil.png"), headers=admin).status_code == 400
    big = PNG + b"0" * (get_settings().MAX_UPLOAD_MB * 1024 * 1024)
    assert client.post("/api/uploads/image", files=files(big), headers=admin).status_code == 413
    # the shop accepts the uploaded path as its logo
    shop = client.post("/api/shops", json={"name": "Logo Shop", "logo_url": r.json()["url"]}, headers=admin)
    assert shop.status_code == 201 and shop.json()["logo_url"] == r.json()["url"]


# ---------------------------------------------------------------- favorites
def test_favorites_flow(client, user, other):
    deal_id = did("Phone deal")
    assert client.get("/api/favorites").status_code == 401
    assert client.post(f"/api/favorites/{deal_id}", headers=user).status_code == 201
    assert client.post(f"/api/favorites/{deal_id}", headers=user).status_code == 201   # saving twice is harmless
    assert client.post("/api/favorites/999999", headers=user).status_code == 404
    assert client.post(f"/api/favorites/{did('Secret draft')}", headers=user).status_code == 404

    favs = client.get("/api/favorites", headers=user).json()
    assert [f["title"] for f in favs] == ["Phone deal"] and favs[0]["is_favorite"] is True
    assert client.get("/api/favorites", headers=other).json() == []                 # private per user

    flagged = {i["title"]: i["is_favorite"] for i in client.get("/api/discounts", headers=user).json()["items"]}
    assert flagged["Phone deal"] is True and flagged["Kurta sale"] is False

    assert client.delete(f"/api/favorites/{deal_id}", headers=user).status_code == 200
    assert client.get("/api/favorites", headers=user).json() == []


# ---------------------------------------------------------------- submissions
def sub_payload(**kw):
    base = {"shop_name": "Brand New Shop", "title": "User found deal", "category_id": cid("Fashion"), "discount_percent": 35,
            "original_price": "2000", "discounted_price": "1300", "coupon_code": "FOUND35", "description": "Seen online",
            "start_date": d(0), "expiry_date": d(14), "source_url": "https://example.com/found"}
    base.update(kw)
    return base


def test_submission_validation_and_visibility(client, user, other, admin):
    assert client.post("/api/submissions", json=sub_payload()).status_code == 401
    for bad in ({"expiry_date": d(-3), "start_date": d(-10)}, {"discount_percent": 101}, {"category_id": 99999}, {"source_url": "javascript:1"}):
        assert client.post("/api/submissions", json=sub_payload(**bad), headers=user).status_code in (400, 422)

    r = client.post("/api/submissions", json=sub_payload(), headers=user)
    assert r.status_code == 201 and r.json()["status"] == "pending" and r.json()["submitted_by"] is None

    mine = client.get("/api/submissions", headers=user).json()
    assert [s["title"] for s in mine["items"]] == ["User found deal"]
    assert client.get("/api/submissions", headers=other).json()["total"] == 0       # others cannot see it
    seen_by_admin = client.get("/api/submissions?status=pending", headers=admin).json()["items"]
    assert any(s["title"] == "User found deal" and s["submitted_by"]["email"] == "api-user@test.com" for s in seen_by_admin)


def test_approve_publishes_deal_and_creates_shop(client, user, admin):
    sub_id = client.get("/api/submissions", headers=user).json()["items"][0]["id"]
    assert client.put(f"/api/submissions/{sub_id}/approve", headers=user).status_code == 403
    assert client.put(f"/api/submissions/{sub_id}/approve").status_code == 401

    r = client.put(f"/api/submissions/{sub_id}/approve", json={"admin_note": "Verified"}, headers=admin)
    assert r.status_code == 200 and r.json()["status"] == "approved" and r.json()["discount_id"]

    deal = client.get(f"/api/discounts/{r.json()['discount_id']}").json()
    assert deal["title"] == "User found deal" and deal["coupon_code"] == "FOUND35" and deal["deal_type"] == "coupon"
    assert deal["shop"]["name"] == "Brand New Shop"
    assert client.put(f"/api/submissions/{sub_id}/approve", headers=admin).status_code == 409   # only once
    assert client.put(f"/api/submissions/{sub_id}/reject", headers=admin).status_code == 409


def test_approve_unpublished_and_reject(client, user, admin):
    first = client.post("/api/submissions", json=sub_payload(title="Held back deal", shop_name="Aarong"), headers=user).json()
    r = client.put(f"/api/submissions/{first['id']}/approve", json={"publish": False}, headers=admin).json()
    assert client.get(f"/api/discounts/{r['discount_id']}").status_code == 404                  # created but hidden
    assert client.get(f"/api/discounts/{r['discount_id']}", headers=admin).json()["shop"]["name"] == "Aarong"  # existing shop reused

    second = client.post("/api/submissions", json=sub_payload(title="Rejected deal"), headers=user).json()
    r = client.put(f"/api/submissions/{second['id']}/reject", json={"admin_note": "Duplicate"}, headers=admin).json()
    assert r["status"] == "rejected" and r["admin_note"] == "Duplicate" and r["discount_id"] is None
    mine = {s["title"]: s["status"] for s in client.get("/api/submissions", headers=user).json()["items"]}
    assert mine["Rejected deal"] == "rejected"


# ---------------------------------------------------------------- admin area
def test_admin_endpoints_blocked_for_non_admins(client, user):
    for path in ("/api/admin/dashboard", "/api/admin/reports", "/api/admin/users", "/api/admin/logs"):
        assert client.get(path).status_code == 401
        assert client.get(path, headers=user).status_code == 403


def test_dashboard_numbers_come_from_the_database(client, admin):
    data = client.get("/api/admin/dashboard", headers=admin).json()
    cards = data["cards"]
    with SessionLocal() as db:
        assert cards["total_discounts"] == db.scalar(select(func.count()).select_from(Discount))
        assert cards["total_shops"] == db.scalar(select(func.count()).select_from(Shop))
        assert cards["total_categories"] == db.scalar(select(func.count()).select_from(Category))
        assert cards["registered_users"] == db.scalar(select(func.count()).select_from(User).where(User.role == "user"))
        assert cards["expired_discounts"] == db.scalar(select(func.count()).select_from(Discount).where(Discount.expiry_date < TODAY))
    assert cards["active_discounts"] >= 3 and cards["pending_submissions"] == 0
    assert len(data["discounts_over_time"]) == 7 and data["discounts_over_time"][-1]["total"] == cards["total_discounts"]
    assert sum(c["count"] for c in data["category_breakdown"]) == cards["total_discounts"]
    assert 1 <= len(data["recent_discounts"]) <= 5 and {"shop_name", "status", "category_name"} <= set(data["recent_discounts"][0])


def test_reports(client, admin):
    rep = client.get("/api/admin/reports", headers=admin).json()
    by_cat = {c["category"]: c for c in rep["discounts_by_category"]}
    assert by_cat["Electronics"]["total"] >= 3 and by_cat["Electronics"]["active"] >= 2
    assert rep["popular_shops"][0]["views"] >= rep["popular_shops"][-1]["views"]
    aavs = rep["active_vs_expired"]
    assert aavs["expired"] >= 1 and aavs["upcoming"] >= 1 and aavs["unpublished"] >= 1
    subs = rep["submissions"]
    assert subs["approved"] == 2 and subs["rejected"] == 1 and subs["total"] == 3
    assert subs["top_submitters"][0]["name"] == "Normal N" and subs["top_submitters"][0]["submissions"] == 3


def test_user_management(client, admin, user):
    users = client.get("/api/admin/users?q=normal", headers=admin).json()
    assert users["total"] == 1 and users["items"][0]["submissions_count"] == 3 and "password_hash" not in users["items"][0]
    uid, admin_id = users["items"][0]["id"], client.get("/api/auth/me", headers=admin).json()["id"]
    assert client.get(f"/api/admin/users/{uid}", headers=admin).status_code == 200
    assert client.get("/api/admin/users?role=admin", headers=admin).json()["total"] >= 1

    assert client.put(f"/api/admin/users/{admin_id}/status", json={"is_active": False}, headers=admin).status_code == 400
    assert client.put(f"/api/admin/users/{uid}/status", json={"is_active": False}, headers=admin).json()["is_active"] is False
    assert client.get("/api/auth/me", headers=user).status_code == 403                 # kicked out immediately
    assert client.get("/api/admin/users?is_active=false", headers=admin).json()["total"] >= 1
    client.put(f"/api/admin/users/{uid}/status", json={"is_active": True}, headers=admin)
    assert client.get("/api/auth/me", headers=user).status_code == 200


def test_activity_log_records_admin_actions(client, admin):
    logs = client.get("/api/admin/logs?page_size=100", headers=admin).json()
    actions = {(l["action"], l["entity_type"]) for l in logs["items"]}
    assert {("create", "discount"), ("delete", "shop"), ("approve", "submission"), ("reject", "submission"), ("deactivate", "user")} <= actions
    assert logs["items"][0]["admin"] == "Admin A"
