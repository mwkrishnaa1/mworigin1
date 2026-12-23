import sqlite3
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Query

from app.models import Seller, User
from tests.conftest import auth_headers, register


def test_register_login_and_me(client):
    user = register(client, email="asha@example.com", name="Asha")
    assert user["role"] == "customer"
    assert user["account_type"] == "customer"
    assert client.cookies.get("mw_csrf")

    login = client.post(
        "/api/v1/auth/login",
        json={"email": "asha@example.com", "password": "StrongPass123"},
    )
    assert login.status_code == 200, login.text
    assert "mw_access" in client.cookies
    assert "mw_csrf" in client.cookies

    me = client.get("/api/v1/auth/me")
    assert me.status_code == 200
    assert me.json()["user"]["email"] == "asha@example.com"


def test_seller_registration_creates_seller_account(client, db):
    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": "seller@example.com",
            "password": "StrongPass123",
            "name": "Seller Owner",
            "phone": "9876543210",
            "role": "seller",
            "business_name": "Seller Business",
            "seller_type": "wholesaler",
            "city": "Hyderabad",
        },
    )
    assert response.status_code == 201, response.text
    data = response.json()
    assert data["user"]["role"] == "seller"
    assert data["user"]["account_type"] == "customer"
    assert data["csrf_token"] == client.cookies.get("mw_csrf")
    seller = db.query(Seller).filter(Seller.user_id == data["user"]["id"]).one()
    assert seller.business_name == "Seller Business"
    assert seller.seller_type == "wholesale_supplier"


def test_duplicate_email_is_rejected(client):
    register(client, email="dupe@example.com")
    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": "dupe@example.com",
            "password": "StrongPass123",
            "name": "Duplicate",
            "role": "customer",
        },
    )
    assert response.status_code == 409


def test_email_uniqueness_race_is_returned_as_conflict(client, monkeypatch):
    register(client, email="race@example.com")
    original_first = Query.first
    skipped_precheck = False

    def skip_first_user_check(query):
        nonlocal skipped_precheck
        if not skipped_precheck and query.column_descriptions[0].get("entity") is User:
            skipped_precheck = True
            return None
        return original_first(query)

    monkeypatch.setattr(Query, "first", skip_first_user_check)
    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": "race@example.com",
            "password": "StrongPass123",
            "name": "Concurrent Duplicate",
        },
        headers={"X-CSRF-Token": client.cookies.get("mw_csrf", "")},
    )
    assert skipped_precheck
    assert response.status_code == 409, response.text
    assert response.json()["error"]["message"] == "An account with this email already exists"


def test_registration_integrity_error_for_unrelated_constraint_is_reraised_with_rollback(
    db, monkeypatch
):
    from app.api.v1.auth import _registration_transaction

    original_error = sqlite3.IntegrityError(
        "UNIQUE constraint failed: unrelated_table.external_id"
    )
    integrity_error = IntegrityError("INSERT", {}, original_error)
    rollback = Mock(wraps=db.rollback)

    def fail_commit():
        raise integrity_error

    monkeypatch.setattr(db, "commit", fail_commit)
    monkeypatch.setattr(db, "rollback", rollback)

    with pytest.raises(IntegrityError) as error:
        with _registration_transaction(db):
            pass

    assert error.value is integrity_error
    rollback.assert_called_once_with()


def test_postgres_registration_unique_constraints_are_classified_explicitly():
    from app.api.v1.auth import _registration_conflict_message

    cases = {
        "ix_users_email": "An account with this email already exists",
        "ix_creator_profiles_username": "This creator username is already taken",
        "ix_unrelated_unique": None,
    }
    for constraint_name, expected_message in cases.items():
        original_error = SimpleNamespace(
            sqlstate="23505",
            diag=SimpleNamespace(constraint_name=constraint_name),
        )
        error = IntegrityError("INSERT", {}, original_error)
        assert _registration_conflict_message(error) == expected_message

    foreign_key_error = IntegrityError(
        "INSERT",
        {},
        SimpleNamespace(
            sqlstate="23503",
            diag=SimpleNamespace(constraint_name="ix_users_email"),
        ),
    )
    assert _registration_conflict_message(foreign_key_error) is None


def test_registration_validation_is_field_specific_and_privileged_roles_are_rejected(client):
    response = client.post(
        "/api/v1/auth/register",
        json={"email": "invalid@example.com", "password": "StrongPass123", "role": "admin"},
    )
    assert response.status_code == 422
    errors = response.json()["error"]["details"]
    assert any("name" in error["loc"] for error in errors)
    assert any("role" in error["loc"] for error in errors)

    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": "seller-no-business@example.com",
            "password": "StrongPass123",
            "name": "Seller Owner",
            "role": "seller",
        },
    )
    assert response.status_code == 422
    assert response.json()["error"]["details"] == {"field": "business_name"}


def test_registration_failure_rolls_back_user(client, db, monkeypatch):
    from fastapi.testclient import TestClient
    from app.main import app
    from app.api.v1 import auth as auth_api

    def fail_audit(*_args, **_kwargs):
        raise RuntimeError("simulated audit failure")

    monkeypatch.setattr(auth_api.audit, "record", fail_audit)
    with TestClient(app, raise_server_exceptions=False) as error_client:
        response = error_client.post(
            "/api/v1/auth/register",
            json={
                "email": "rollback@example.com",
                "password": "StrongPass123",
                "name": "Rollback User",
            },
        )
        assert response.status_code == 500
        assert db.query(User).filter(User.email == "rollback@example.com").count() == 0


def test_change_password(client):
    user = register(client, email="pw@example.com")
    headers = auth_headers(user["id"])
    response = client.post(
        "/api/v1/auth/change-password",
        json={"current_password": "StrongPass123", "new_password": "NewStrongPass456"},
        headers=headers,
    )
    assert response.status_code == 200, response.text
    bad = client.post(
        "/api/v1/auth/login",
        json={"email": "pw@example.com", "password": "StrongPass123"},
    )
    assert bad.status_code == 401
    good = client.post(
        "/api/v1/auth/login",
        json={"email": "pw@example.com", "password": "NewStrongPass456"},
    )
    assert good.status_code == 200


def test_csrf_required_for_cookie_mutations(client):
    register(client, email="csrf@example.com")
    response = client.post("/api/v1/auth/logout")
    assert response.status_code == 403
    csrf = client.cookies.get("mw_csrf")
    response = client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": csrf})
    assert response.status_code == 200
