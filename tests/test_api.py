import pytest
from fastapi.testclient import TestClient

from app.core.database import Base, engine
from app.main import app


@pytest.fixture(autouse=True)
def fresh_db():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


def signup(client, email="sara@example.com", password="correct-horse-9"):
    client.post("/auth/register", json={"email": email, "full_name": "Sara Ahmed", "password": password})
    r = client.post("/auth/login", json={"email": email, "password": password})
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


# --------------------------------------------------------------------- auth


def test_register_returns_201_and_hides_the_password(client):
    r = client.post(
        "/auth/register",
        json={"email": "sara@example.com", "full_name": "Sara Ahmed", "password": "correct-horse-9"},
    )
    assert r.status_code == 201
    assert "password" not in r.text and "password_hash" not in r.text


def test_duplicate_email_is_rejected(client):
    body = {"email": "sara@example.com", "full_name": "Sara Ahmed", "password": "correct-horse-9"}
    client.post("/auth/register", json=body)
    assert client.post("/auth/register", json=body).status_code == 409


def test_login_returns_a_token_pair(client):
    signup(client)
    r = client.post("/auth/login", json={"email": "sara@example.com", "password": "correct-horse-9"})
    assert r.status_code == 200 and r.json()["token_type"] == "bearer"


def test_wrong_password_is_401(client):
    signup(client)
    assert client.post("/auth/login", json={"email": "sara@example.com", "password": "nope"}).status_code == 401


def test_refresh_token_issues_a_new_access_token(client):
    signup(client)
    r = client.post("/auth/login", json={"email": "sara@example.com", "password": "correct-horse-9"})
    assert client.post("/auth/refresh", json={"refresh_token": r.json()["refresh_token"]}).status_code == 200


def test_an_access_token_cannot_be_used_as_a_refresh_token(client):
    h = signup(client)
    token = h["Authorization"].removeprefix("Bearer ")
    assert client.post("/auth/refresh", json={"refresh_token": token}).status_code == 401


# --------------------------------------------------------------- permissions


def test_protected_route_rejects_a_missing_token(client):
    assert client.get("/users/me").status_code == 401


def test_protected_route_rejects_a_forged_token(client):
    assert client.get("/users/me", headers={"Authorization": "Bearer not.a.token"}).status_code == 401


def test_me_returns_only_my_own_profile(client):
    h = signup(client)
    assert client.get("/users/me", headers=h).json()["email"] == "sara@example.com"


def test_admin_only_route_is_403_for_a_normal_user(client):
    h = signup(client)
    assert client.get("/users", headers=h).status_code == 403


def test_a_user_cannot_read_another_users_order(client):
    sara = signup(client)
    order_id = client.post("/orders", headers=sara, json={"item_name": "Keyboard", "quantity": 1, "total": "99.00"}).json()["id"]
    omar = signup(client, email="omar@example.com")
    assert client.get(f"/orders/{order_id}", headers=omar).status_code == 404


def test_a_user_cannot_delete_another_users_order(client):
    sara = signup(client)
    order_id = client.post("/orders", headers=sara, json={"item_name": "Keyboard", "quantity": 1, "total": "99.00"}).json()["id"]
    omar = signup(client, email="omar@example.com")
    assert client.delete(f"/orders/{order_id}", headers=omar).status_code == 404


# -------------------------------------------------------------------- orders


def test_create_order_sets_the_owner_from_the_token(client):
    h = signup(client)
    me = client.get("/users/me", headers=h).json()
    r = client.post("/orders", headers=h, json={"item_name": "Keyboard", "quantity": 2, "total": "249.98"})
    assert r.status_code == 201 and r.json()["user_id"] == me["id"]


def test_list_orders_is_paginated(client):
    h = signup(client)
    for i in range(5):
        client.post("/orders", headers=h, json={"item_name": f"Item {i}", "quantity": 1, "total": "10.00"})
    body = client.get("/orders?limit=2", headers=h).json()
    assert body["total"] == 5 and len(body["items"]) == 2


def test_list_orders_can_filter_by_status(client):
    h = signup(client)
    oid = client.post("/orders", headers=h, json={"item_name": "Keyboard", "quantity": 1, "total": "99.00"}).json()["id"]
    client.put(f"/orders/{oid}", headers=h, json={"status": "paid"})
    assert client.get("/orders?status=paid", headers=h).json()["total"] == 1
    assert client.get("/orders?status=pending", headers=h).json()["total"] == 0


def test_update_order(client):
    h = signup(client)
    oid = client.post("/orders", headers=h, json={"item_name": "Keyboard", "quantity": 1, "total": "99.00"}).json()["id"]
    assert client.put(f"/orders/{oid}", headers=h, json={"quantity": 4}).json()["quantity"] == 4


def test_delete_order_returns_204(client):
    h = signup(client)
    oid = client.post("/orders", headers=h, json={"item_name": "Keyboard", "quantity": 1, "total": "99.00"}).json()["id"]
    assert client.delete(f"/orders/{oid}", headers=h).status_code == 204
    assert client.get(f"/orders/{oid}", headers=h).status_code == 404


# ---------------------------------------------------------------- validation


@pytest.mark.parametrize(
    "bad",
    [
        {"item_name": "", "quantity": 1, "total": "10.00"},
        {"item_name": "Keyboard", "quantity": 0, "total": "10.00"},
        {"item_name": "Keyboard", "quantity": -5, "total": "10.00"},
        {"item_name": "Keyboard", "quantity": 1, "total": "-10.00"},
        {"quantity": 1, "total": "10.00"},
    ],
)
def test_bad_payloads_are_rejected_with_422(client, bad):
    h = signup(client)
    assert client.post("/orders", headers=h, json=bad).status_code == 422


def test_the_422_names_the_field_that_failed(client):
    h = signup(client)
    r = client.post("/orders", headers=h, json={"item_name": "Keyboard", "quantity": -5, "total": "10.00"})
    assert r.json()["detail"][0]["loc"] == ["body", "quantity"]


def test_a_short_password_is_rejected(client):
    r = client.post("/auth/register", json={"email": "a@b.com", "full_name": "A B", "password": "short"})
    assert r.status_code == 422


def test_an_invalid_email_is_rejected(client):
    r = client.post("/auth/register", json={"email": "not-an-email", "full_name": "A B", "password": "correct-horse-9"})
    assert r.status_code == 422


def test_health_check(client):
    assert client.get("/health").json() == {"status": "ok"}
