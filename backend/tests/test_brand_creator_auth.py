from sqlalchemy.orm import Query

from app.models import BrandAccount, BrandMembership, CreatorProfile, User
from tests.conftest import auth_headers


def _csrf_headers(client):
    return {"X-CSRF-Token": client.cookies.get("mw_csrf", "")}


def test_brand_registration_persists_identity_and_restricts_creator_access(client, db):
    response = client.post(
        "/api/v1/auth/brand/register",
        json={
            "email": "brand-owner@example.com",
            "password": "StrongPass123",
            "name": "Brand Owner",
            "company_name": "Northstar Brands",
            "business_type": "brand",
            "description": "Consumer products",
            "website_url": "https://northstar.example",
            "city": "Pune",
            "state": "Maharashtra",
            "country": "India",
            "phone": "9876543210",
            "category": "home goods",
            "logo_path": "uploads/northstar.png",
            "registration_reference": "REG-001",
        },
    )
    assert response.status_code == 201, response.text
    user_data = response.json()["user"]
    user = db.get(User, user_data["id"])
    account = db.query(BrandAccount).filter(BrandAccount.owner_user_id == user.id).one()
    membership = db.query(BrandMembership).filter(
        BrandMembership.brand_account_id == account.id,
        BrandMembership.user_id == user.id,
    ).one()
    assert user.account_type == "brand"
    assert account.name == "Northstar Brands"
    assert account.state == "Maharashtra"
    assert account.phone == "9876543210"
    assert account.category == "home goods"
    assert account.logo_path == "uploads/northstar.png"
    assert account.verification_status == "pending"
    assert membership.role == "owner"
    assert membership.status == "active"
    assert user.role == "customer"
    assert response.json()["csrf_token"] == client.cookies.get("mw_csrf")
    assert client.post(
        "/api/v1/auth/creator/login",
        json={"email": user.email, "password": "StrongPass123"},
        headers=_csrf_headers(client),
    ).status_code == 401
    assert client.get(
        "/api/v1/creator/profile", headers=auth_headers(user.id, user.role)
    ).status_code == 403


def test_creator_registration_persists_profile_username_and_restricts_brand_access(client, db):
    response = client.post(
        "/api/v1/auth/creator/register",
        json={
            "email": "creator-one@example.com",
            "password": "StrongPass123",
            "name": "Creator One",
            "username": "creator.one",
            "category": "handicrafts",
            "location": "Hyderabad",
            "state": "Telangana",
            "country": "India",
            "phone": "9876543210",
            "languages": ["English", "Telugu"],
            "interests": ["crafts", "design"],
            "profile_image_path": "uploads/creator.png",
            "website_url": "https://creator.example",
            "availability": "limited",
            "portfolio_url": "https://example.com/portfolio",
            "bio": "Local craft creator",
            "platforms": [{
                "platform": "instagram",
                "url": "https://www.instagram.com/creator.one",
                "followers": 1200,
                "audience_location": "India",
            }],
        },
    )
    assert response.status_code == 201, response.text
    user_data = response.json()["user"]
    user = db.get(User, user_data["id"])
    profile = db.query(CreatorProfile).filter(CreatorProfile.user_id == user.id).one()
    assert user.account_type == "creator"
    assert user.phone == "9876543210"
    assert profile.username == "creator.one"
    assert profile.category == "handicrafts"
    assert profile.state == "Telangana"
    assert profile.languages == ["English", "Telugu"]
    assert profile.interests == ["crafts", "design"]
    assert profile.website_url == "https://creator.example"
    assert profile.availability == "limited"
    assert profile.platforms[0]["url"] == "https://www.instagram.com/creator.one"
    assert profile.audience_data["instagram"]["followers"] == 1200
    assert response.json()["user"]["role"] == "customer"
    assert response.json()["csrf_token"] == client.cookies.get("mw_csrf")
    assert client.post(
        "/api/v1/auth/brand/login",
        json={"email": user.email, "password": "StrongPass123"},
        headers=_csrf_headers(client),
    ).status_code == 401
    assert client.post(
        "/api/v1/brand/accounts",
        headers=auth_headers(user.id, user.role),
        json={"name": "Unauthorized Brand"},
    ).status_code == 403


def test_creator_username_uniqueness_race_is_returned_as_conflict(client, monkeypatch):
    payload = {
        "password": "StrongPass123",
        "name": "First Creator",
        "username": "racing.creator",
        "category": "food",
    }
    first = client.post(
        "/api/v1/auth/creator/register",
        json={"email": "creator-race-one@example.com", **payload},
    )
    assert first.status_code == 201, first.text

    original_first = Query.first
    skipped_precheck = False

    def skip_first_profile_check(query):
        nonlocal skipped_precheck
        if (
            not skipped_precheck
            and query.column_descriptions[0].get("entity") is CreatorProfile
        ):
            skipped_precheck = True
            return None
        return original_first(query)

    monkeypatch.setattr(Query, "first", skip_first_profile_check)
    response = client.post(
        "/api/v1/auth/creator/register",
        json={"email": "creator-race-two@example.com", **payload},
        headers=_csrf_headers(client),
    )
    assert skipped_precheck
    assert response.status_code == 409, response.text
    assert response.json()["error"]["message"] == "This creator username is already taken"


def test_workspace_username_conflicts_and_customer_enquiry_isolation(client):
    payload = {
        "password": "StrongPass123",
        "name": "First Creator",
        "username": "same.creator",
        "category": "food",
    }
    first = client.post(
        "/api/v1/auth/creator/register",
        json={"email": "creator-a@example.com", **payload},
    )
    assert first.status_code == 201, first.text
    duplicate = client.post(
        "/api/v1/auth/creator/register",
        json={"email": "creator-b@example.com", **payload},
        headers=_csrf_headers(client),
    )
    assert duplicate.status_code == 409
    brand = client.post(
        "/api/v1/auth/brand/register",
        json={
            "email": "brand-buyer@example.com",
            "password": "StrongPass123",
            "name": "Brand Buyer",
            "company_name": "Brand Buyer Company",
            "registration_reference": "REG-002",
        },
        headers=_csrf_headers(client),
    )
    assert brand.status_code == 201, brand.text
    headers = auth_headers(brand.json()["user"]["id"], "customer")
    assert client.get("/api/v1/enquiries", headers=headers).status_code == 403


def test_workspace_registration_required_fields_are_reported(client):
    cases = [
        (
            "/api/v1/auth/creator/register",
            {"email": "creator-invalid@example.com", "password": "StrongPass123", "name": "Creator"},
            "username",
        ),
        (
            "/api/v1/auth/brand/register",
            {"email": "brand-invalid@example.com", "password": "StrongPass123", "name": "Owner"},
            "company_name",
        ),
    ]
    for path, payload, field in cases:
        response = client.post(path, json=payload)
        assert response.status_code == 422, response.text
        errors = response.json()["error"]["details"]
        assert any(field in error["loc"] for error in errors)
