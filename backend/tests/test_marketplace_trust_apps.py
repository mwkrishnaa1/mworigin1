from app.core.config import settings
from app.models import DeveloperTestStore, DeveloperTestStoreLogRateLimit, Product, Seller, User
from tests.conftest import auth_headers, create_product, make_admin, register
from tests.test_commerce import csrf_headers, order_payload
from tests.test_seller_website import create_website, make_seller


def seller_with_site(client, seller_type="artisan", slug="trust-shop", stock=None):
    seller_user, headers, product = make_seller(client, "Trust Shop", seller_type)
    if stock is not None:
        updated = client.patch(
            f"/api/v1/seller/inventory/{product['id']}",
            json={"track_inventory": True, "stock_quantity": stock},
            headers=headers,
        )
        assert updated.status_code == 200, updated.text
    website = create_website(
        client,
        headers,
        slug=slug,
        accept_orders=True,
        require_login=False,
        contact_phone="9000000300",
        contact_email="trust@example.com",
    )
    assert website.status_code == 201, website.text
    published = client.post("/api/v1/seller/website/publish", headers=headers)
    assert published.status_code == 200, published.text
    return seller_user, headers, product


def install_app(client, headers, slug, scopes, config=None):
    response = client.post(
        f"/api/v1/seller/apps/{slug}/install",
        json={"scopes": scopes, "config": config or {}},
        headers=headers,
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_builtin_apps_trust_badge_and_public_product_identity(client):
    _, headers, product = seller_with_site(client, slug="trust-shop")

    catalog = client.get("/api/v1/apps")
    assert catalog.status_code == 200
    assert any(item["is_builtin"] and item["slug"] == "trust-badge" for item in catalog.json())

    install_app(client, headers, "trust-badge", ["profile:read", "trust:read", "orders:read"])

    public = client.get("/api/v1/public/sites/trust-shop").json()
    assert public["trust_badge"]["records"] >= 1
    assert any(ext["kind"] == "trust_badge" for ext in public["extensions"])
    trust_id = public["products"][0]["trust_id"]
    assert trust_id

    trust = client.get(f"/api/v1/public/trust/products/{trust_id}")
    assert trust.status_code == 200, trust.text
    assert trust.json()["product"]["id"] == product["id"]
    assert trust.json()["seller"]["business_name"] == "Trust Shop"
    assert "evidence" not in trust.json()["records"][0]

    qr = client.get(f"/api/v1/public/trust/products/{trust_id}/qr.svg")
    assert qr.status_code == 200
    assert qr.headers["content-type"].startswith("image/svg")


def test_verification_approval_and_seller_trust_page(client, db):
    seller, headers, _ = seller_with_site(client, slug="verified-shop")
    admin = make_admin(db)
    admin_headers = auth_headers(admin.id, "admin")

    submitted = client.post(
        "/api/v1/seller/verification",
        json={"business_type": "Proprietorship", "gstin": "36ABCDE1234F1Z5"},
        headers=headers,
    )
    assert submitted.status_code == 201, submitted.text
    request_id = submitted.json()["id"]
    decision = client.post(
        f"/api/v1/admin/verifications/{request_id}/decision",
        json={"action": "approve"},
        headers=admin_headers,
    )
    assert decision.status_code == 200, decision.text

    ledger = client.get("/api/v1/admin/trust", headers=admin_headers)
    assert ledger.status_code == 200, ledger.text
    assert any(row["event_type"] == "seller.verification" for row in ledger.json()["items"])

    public = client.get("/api/v1/trust/trust-shop")
    assert public.status_code == 200, public.text
    data = public.json()
    assert data["status"] == "active"
    assert data["verification_status"] == "verified"
    assert data["trust_ledger"]["verified"] is True


def test_checkout_apps_fee_verification_warranty_and_order_trust(client):
    _, headers, product = seller_with_site(
        client, seller_type="retail_shop", slug="app-shop", stock=10
    )
    install_app(client, headers, "order-verification", ["orders:read", "orders:write", "trust:write"])
    install_app(client, headers, "cod-fee", ["orders:write"], {"fee_paise": "2500", "label": "COD handling"})
    install_app(client, headers, "warranty-registry", ["orders:read", "trust:write", "profile:read"])
    client.post("/api/v1/auth/logout", headers=headers)

    placed = client.post(
        "/api/v1/public/sites/app-shop/orders",
        json=order_payload(product["id"], quantity=2),
        headers=csrf_headers(client),
    )
    assert placed.status_code == 201, placed.text
    order = placed.json()["order"]
    assert order["app_fee_paise"] == 2500
    assert order["total_paise"] == product["price_paise"] * 2 + 2500
    assert len(order["verification_code"]) == 6

    trust = client.get(f"/api/v1/public/orders/{order['public_token']}/trust")
    assert trust.status_code == 200, trust.text
    body = trust.json()
    assert body["warranty_enabled"] is True
    assert body["verification_status"] == "pending"
    assert len(body["records"]) >= 3
    assert all("evidence" not in row for row in body["records"])

    warranty = client.post(
        f"/api/v1/public/orders/{order['public_token']}/warranty",
        json={"order_item_id": order["items"][0]["id"], "serial_number": "SN-001"},
        headers=csrf_headers(client),
    )
    assert warranty.status_code == 201, warranty.text
    assert warranty.json()["status"] == "active"

    duplicate = client.post(
        f"/api/v1/public/orders/{order['public_token']}/warranty",
        json={"order_item_id": order["items"][0]["id"]},
        headers=csrf_headers(client),
    )
    assert duplicate.status_code == 422

    verified = client.post(
        f"/api/v1/seller/orders/{order['id']}/verify",
        json={"code": order["verification_code"]},
        headers=headers,
    )
    assert verified.status_code == 200, verified.text
    assert verified.json()["verification_status"] == "verified"

    refreshed = client.get(f"/api/v1/public/orders/{order['public_token']}/trust").json()
    assert refreshed["verification_status"] == "verified"
    assert any(row["event_type"] == "order.verified" for row in refreshed["records"])
    assert len(refreshed["warranties"]) == 1


def test_developer_app_metadata_and_install_contract(client, db):
    seller, seller_headers, _ = seller_with_site(
        client, seller_type="retail_shop", slug="contract-shop"
    )
    developer = register(client, email="metadata-dev@example.com", name="Metadata Dev")
    dev_headers = auth_headers(developer["id"], "customer")
    assert client.post("/api/v1/developer/enable", headers=dev_headers).status_code == 200
    dev_headers = auth_headers(developer["id"], "developer")

    created = client.post(
        "/api/v1/developer/apps",
        json={
            "name": "Retail Loyalty",
            "category": "Loyalty",
            "app_type": "storefront",
            "pricing_model": "monthly",
            "price_paise": 49900,
            "trial_days": 7,
            "version": "2.0.0",
            "scopes": ["profile:read", "customers:read"],
            "extension_slots": ["storefront_header", "account"],
            "compatibility": {
                "seller_types": ["retail_shop"],
                "sales_modes": ["retail"],
                "requires_website": True,
            },
            "benefits": ["Repeat buyers get a reason to return."],
        },
        headers=dev_headers,
    )
    assert created.status_code == 201, created.text
    app = created.json()
    assert app["category"] == "loyalty-referrals"
    assert app["pricing_model"] == "monthly"
    assert app["extension_slots"] == ["account", "storefront_header"]

    assert client.post(f"/api/v1/developer/apps/{app['id']}/submit", headers=dev_headers).status_code == 200
    admin = make_admin(db)
    approved = client.post(
        f"/api/v1/admin/apps/{app['id']}/review",
        json={"action": "approve"},
        headers=auth_headers(admin.id, "admin"),
    )
    assert approved.status_code == 200, approved.text

    installed = install_app(
        client, seller_headers, app["slug"], ["profile:read", "customers:read"]
    )
    assert installed["subscription_status"] == "trialing"
    assert installed["installed_version"] == "2.0.0"

    overreach = client.post(
        f"/api/v1/seller/apps/{app['slug']}/install",
        json={"scopes": ["orders:write"]},
        headers=seller_headers,
    )
    assert overreach.status_code == 422

    public = client.get("/api/v1/public/sites/contract-shop").json()
    assert any(ext["app_slug"] == app["slug"] for ext in public["extensions"])


def test_developer_enable_preserves_seller_role_and_test_store_isolation(client, db):
    seller_user = register(
        client,
        email="seller-developer@example.com",
        role="seller",
        name="Seller Developer",
        business_name="Seller Developer Shop",
        phone="9000000101",
    )
    headers = auth_headers(seller_user["id"], "seller")
    seller_before = client.get("/api/v1/seller/profile", headers=headers)
    assert seller_before.status_code == 200, seller_before.text

    enabled = client.post("/api/v1/developer/enable", headers=headers)
    assert enabled.status_code == 200
    assert enabled.json()["role"] == "seller"
    assert enabled.json()["developer_enabled"] is True
    current = client.get("/api/v1/auth/me", headers=headers).json()
    assert current["user"]["role"] == "seller"
    assert current["user"]["developer_enabled"] is True
    assert client.get("/api/v1/seller/profile", headers=headers).status_code == 200

    app_response = client.post(
        "/api/v1/developer/apps",
        json={"name": "Sandbox App", "scopes": ["catalogue:read"]},
        headers=headers,
    )
    assert app_response.status_code == 201, app_response.text
    app = app_response.json()
    assert app["execution_mode"] == "external"

    first = client.post(
        "/api/v1/developer/test-stores",
        json={"app_id": app["id"], "name": "First test store"},
        headers=headers,
    )
    second = client.post(
        "/api/v1/developer/test-stores",
        json={"app_id": app["id"], "name": "Second test store"},
        headers=headers,
    )
    assert first.status_code == second.status_code == 201
    first_body, second_body = first.json(), second.json()
    first_store = first_body["store"]
    second_store = second_body["store"]
    fixtures = first_store["fixture_data"]
    assert fixtures["environment"] == "isolated_test_store"
    assert fixtures["seller"]["id"] != second_store["fixture_data"]["seller"]["id"]
    assert fixtures["products"][0]["variants"]
    assert fixtures["products"][0]["inventory"]["stock_quantity"] == 25
    assert fixtures["customers"] and fixtures["enquiries"] and fixtures["orders"]
    assert fixtures["storefront"]["status"] == "published"
    assert "credential_hash" not in first_store
    assert first_body["test_credential"] != second_body["test_credential"]
    stored = db.query(DeveloperTestStore).filter_by(id=first_store["id"]).one()
    assert stored.credential_hash != first_body["test_credential"]
    assert len(stored.credential_hash) == 64
    assert db.query(Seller).filter_by(id=fixtures["seller"]["id"]).first() is None
    assert db.query(Product).filter_by(id=fixtures["products"][0]["id"]).first() is None
    assert db.query(User).filter_by(email=fixtures["customers"][0]["email"]).first() is None

    wrong_store_key = client.post(
        f"/api/v1/developer/test-stores/{first_store['id']}/logs",
        json={"message": "wrong store"},
        headers={"X-Test-Store-Key": second_body["test_credential"]},
    )
    assert wrong_store_key.status_code == 404

    logged = client.post(
        f"/api/v1/developer/test-stores/{first_store['id']}/logs",
        json={"level": "info", "message": "connected to sandbox"},
        headers={"X-Test-Store-Key": first_body["test_credential"]},
    )
    assert logged.status_code == 201, logged.text
    assert client.get(
        f"/api/v1/developer/test-stores/{first_store['id']}/logs", headers=headers
    ).json()[0]["message"] == "connected to sandbox"
    assert client.get(
        f"/api/v1/developer/test-stores/{second_store['id']}/logs", headers=headers
    ).json() == []

    suspended = client.post(
        f"/api/v1/developer/test-stores/{first_store['id']}/suspend", headers=headers
    )
    assert suspended.status_code == 200
    suspended_credential = client.post(
        f"/api/v1/developer/test-stores/{first_store['id']}/logs",
        json={"message": "should be blocked"},
        headers={"X-Test-Store-Key": first_body["test_credential"]},
    )
    assert suspended_credential.status_code == 403
    resumed = client.post(
        f"/api/v1/developer/test-stores/{first_store['id']}/resume", headers=headers
    )
    assert resumed.status_code == 200

    reset = client.post(
        f"/api/v1/developer/test-stores/{first_store['id']}/reset", headers=headers
    )
    assert reset.status_code == 200
    rotated_credential = reset.json()["test_credential"]
    assert rotated_credential != first_body["test_credential"]
    rotated_old_credential = client.post(
        f"/api/v1/developer/test-stores/{first_store['id']}/logs",
        json={"message": "old credential after rotation"},
        headers={"X-Test-Store-Key": first_body["test_credential"]},
    )
    assert rotated_old_credential.status_code == 404
    assert client.get(
        f"/api/v1/developer/test-stores/{first_store['id']}/logs", headers=headers
    ).json() == []
    assert client.post(
        f"/api/v1/developer/test-stores/{first_store['id']}/logs",
        json={"message": "old credential"},
        headers={"X-Test-Store-Key": first_body["test_credential"]},
    ).status_code == 404
    assert client.get(
        f"/api/v1/developer/test-stores/{second_store['id']}", headers=headers
    ).json()["fixture_data"] == second_store["fixture_data"]

    other = register(client, email="other-developer@example.com")
    other_headers = auth_headers(other["id"])
    client.post("/api/v1/developer/enable", headers=other_headers)
    assert client.get(
        f"/api/v1/developer/test-stores/{first_store['id']}",
        headers=other_headers,
    ).status_code == 404

    assert client.delete(
        f"/api/v1/developer/test-stores/{first_store['id']}", headers=headers
    ).status_code == 200
    deleted_credential = client.post(
        f"/api/v1/developer/test-stores/{first_store['id']}/logs",
        json={"message": "credential after deletion"},
        headers={"X-Test-Store-Key": rotated_credential},
    )
    assert deleted_credential.status_code == 404
    assert db.query(DeveloperTestStoreLogRateLimit).filter_by(test_store_id=first_store["id"]).count() == 0
    assert client.get(
        f"/api/v1/developer/test-stores/{first_store['id']}", headers=headers
    ).status_code == 404
    assert client.get("/api/v1/seller/profile", headers=headers).status_code == 200


def test_test_store_log_ingestion_has_shared_database_rate_limit(client, db, monkeypatch):
    seller_user = register(
        client,
        email="rate-limited-dev@example.com",
        role="seller",
        name="Rate Limited Developer",
        business_name="Rate Limited Shop",
        phone="9000000102",
    )
    headers = auth_headers(seller_user["id"], "seller")
    client.post("/api/v1/developer/enable", headers=headers)
    app_response = client.post(
        "/api/v1/developer/apps",
        json={"name": "Rate Limit App", "scopes": ["catalogue:read"]},
        headers=headers,
    )
    assert app_response.status_code == 201, app_response.text
    store_response = client.post(
        "/api/v1/developer/test-stores",
        json={"app_id": app_response.json()["id"]},
        headers=headers,
    )
    assert store_response.status_code == 201, store_response.text
    store = store_response.json()["store"]
    credential = store_response.json()["test_credential"]
    monkeypatch.setattr(settings, "rate_limit_enabled", True)
    monkeypatch.setattr(settings, "test_store_log_requests_per_minute", 2)

    for message in ("first", "second"):
        accepted = client.post(
            f"/api/v1/developer/test-stores/{store['id']}/logs",
            json={"message": message},
            headers={"X-Test-Store-Key": credential},
        )
        assert accepted.status_code == 201, accepted.text

    limited = client.post(
        f"/api/v1/developer/test-stores/{store['id']}/logs",
        json={"message": "third"},
        headers={"X-Test-Store-Key": credential},
    )
    assert limited.status_code == 429
    assert 1 <= int(limited.headers["Retry-After"]) <= 60
    assert limited.json()["error"]["code"] == "rate_limited"
    assert len(client.get(f"/api/v1/developer/test-stores/{store['id']}/logs", headers=headers).json()) == 2
    assert db.query(DeveloperTestStoreLogRateLimit).filter_by(test_store_id=store["id"]).one().request_count == 3
