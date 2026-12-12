"""Automated checks for registration, login and permissions.
Uses a throw-away SQLite file, so it never touches your real MySQL data.
Run from the project folder:  python -m pytest backend/tests -v
"""
import os
import tempfile

# the test database settings come from conftest.py (a throw-away SQLite file unless DATABASE_URL is set)

import pytest
from fastapi import Depends
from fastapi.testclient import TestClient

from backend.database import Base, SessionLocal, engine
from backend.dependencies.auth import require_admin
from backend.main import app
from backend.models import User
from backend.utils.security import hash_password, verify_password

# a tiny admin-only route, just to test role protection
@app.get("/api/_test/admin-only")
def _admin_only(user: User = Depends(require_admin)):
    return {"ok": True}


# the website is mounted at "/" and would swallow this route, so move it to the front
app.router.routes.insert(0, app.router.routes.pop())


@pytest.fixture(scope="module")
def client():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with TestClient(app) as c:
        yield c
    engine.dispose()


GOOD = {"full_name": "Test Person", "email": "Test@Example.com", "password": "Secret123", "confirm_password": "Secret123"}


def auth(token):
    return {"Authorization": f"Bearer {token}"}


def test_register_success_and_role_is_user(client):
    r = client.post("/api/auth/register", json=GOOD)
    assert r.status_code == 201
    body = r.json()
    assert body["user"]["email"] == "test@example.com"  # normalised to lower case
    assert body["user"]["role"] == "user"
    assert "password_hash" not in body["user"]


def test_cannot_register_as_admin(client):
    data = {**GOOD, "email": "sneaky@example.com", "role": "admin"}
    r = client.post("/api/auth/register", json=data)
    assert r.status_code == 201
    assert r.json()["user"]["role"] == "user"


def test_duplicate_email_rejected(client):
    r = client.post("/api/auth/register", json={**GOOD, "email": "TEST@example.com"})
    assert r.status_code == 409


@pytest.mark.parametrize("password", ["short1", "allletters", "12345678"])
def test_weak_passwords_rejected(client, password):
    r = client.post("/api/auth/register", json={**GOOD, "email": "weak@example.com", "password": password, "confirm_password": password})
    assert r.status_code == 422


def test_password_mismatch_rejected(client):
    r = client.post("/api/auth/register", json={**GOOD, "email": "m@example.com", "confirm_password": "Different123"})
    assert r.status_code == 422


def test_password_is_hashed_in_database(client):
    with SessionLocal() as db:
        user = db.query(User).filter_by(email="test@example.com").one()
        assert user.password_hash != "Secret123"
        assert user.password_hash.startswith("$2")
        assert verify_password("Secret123", user.password_hash)


def test_login_success_and_me(client):
    r = client.post("/api/auth/login", json={"email": "test@example.com", "password": "Secret123"})
    assert r.status_code == 200
    token = r.json()["access_token"]
    me = client.get("/api/auth/me", headers=auth(token))
    assert me.status_code == 200 and me.json()["full_name"] == "Test Person"


def test_login_wrong_password_and_unknown_email_same_message(client):
    a = client.post("/api/auth/login", json={"email": "test@example.com", "password": "WrongPass1"})
    b = client.post("/api/auth/login", json={"email": "nobody@example.com", "password": "WrongPass1"})
    assert a.status_code == b.status_code == 401
    assert a.json()["detail"] == b.json()["detail"]


def test_me_requires_valid_token(client):
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/auth/me", headers=auth("garbage.token.here")).status_code == 401


def test_admin_route_blocked_for_normal_user_and_open_for_admin(client):
    token = client.post("/api/auth/login", json={"email": "test@example.com", "password": "Secret123"}).json()["access_token"]
    assert client.get("/api/_test/admin-only", headers=auth(token)).status_code == 403
    assert client.get("/api/_test/admin-only").status_code == 401
    with SessionLocal() as db:
        db.add(User(full_name="Boss", email="boss@example.com", password_hash=hash_password("Admin12345"), role="admin"))
        db.commit()
    admin_token = client.post("/api/auth/login", json={"email": "boss@example.com", "password": "Admin12345"}).json()["access_token"]
    assert client.get("/api/_test/admin-only", headers=auth(admin_token)).status_code == 200


def test_deactivated_user_blocked_everywhere(client):
    token = client.post("/api/auth/login", json={"email": "sneaky@example.com", "password": "Secret123"}).json()["access_token"]
    with SessionLocal() as db:
        db.query(User).filter_by(email="sneaky@example.com").one().is_active = False
        db.commit()
    assert client.get("/api/auth/me", headers=auth(token)).status_code == 403
    assert client.post("/api/auth/login", json={"email": "sneaky@example.com", "password": "Secret123"}).status_code == 403


def test_update_profile_and_duplicate_email(client):
    token = client.post("/api/auth/login", json={"email": "test@example.com", "password": "Secret123"}).json()["access_token"]
    ok = client.put("/api/auth/me", json={"full_name": "New Name", "email": "test@example.com"}, headers=auth(token))
    assert ok.status_code == 200 and ok.json()["full_name"] == "New Name"
    dup = client.put("/api/auth/me", json={"full_name": "New Name", "email": "sneaky@example.com"}, headers=auth(token))
    assert dup.status_code == 409


def test_change_password(client):
    token = client.post("/api/auth/login", json={"email": "test@example.com", "password": "Secret123"}).json()["access_token"]
    bad = client.put("/api/auth/change-password", headers=auth(token),
                     json={"current_password": "nope", "new_password": "Newpass123", "confirm_password": "Newpass123"})
    assert bad.status_code == 400
    ok = client.put("/api/auth/change-password", headers=auth(token),
                    json={"current_password": "Secret123", "new_password": "Newpass123", "confirm_password": "Newpass123"})
    assert ok.status_code == 200
    assert client.post("/api/auth/login", json={"email": "test@example.com", "password": "Secret123"}).status_code == 401
    assert client.post("/api/auth/login", json={"email": "test@example.com", "password": "Newpass123"}).status_code == 200


def test_seed_file_password_hashes_are_valid():
    """The sample accounts in database/seed.sql must match the passwords we document."""
    import re
    sql = open(os.path.join(os.path.dirname(__file__), "..", "..", "database", "seed.sql"), encoding="utf-8").read()
    hashes = re.findall(r"'(\$2b\$12\$[^']+)'", sql)
    assert verify_password("Admin@12345", hashes[0])
    assert verify_password("User@12345", hashes[1])
