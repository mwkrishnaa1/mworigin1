import uuid

from app.models import Enquiry, EnquiryItem, Quotation, QuotationItem
from tests.conftest import auth_headers, make_admin, register


def seller_account(client):
    user = register(
        client,
        role="seller",
        business_name="Customer CRM Seller",
        phone="9111111111",
    )
    headers = auth_headers(user["id"], "seller")
    return client.get("/api/v1/seller/profile", headers=headers).json(), headers


def test_admin_customer_list_masks_contacts_and_detail_links_canonical_records(client, db):
    customer = register(
        client,
        email="customer360@example.com",
        name="Customer 360",
        phone="9876543210",
    )
    duplicate = register(
        client,
        email="customer360-duplicate@example.com",
        name="Possible duplicate",
        phone="9876543210",
    )
    seller, _seller_headers = seller_account(client)
    enquiry = Enquiry(
        number=f"ENQ-{uuid.uuid4().hex[:10]}",
        customer_id=customer["id"],
        seller_id=seller["id"],
        idempotency_key="customer-360-test",
        source="marketplace",
        delivery_city="Hyderabad",
    )
    db.add(enquiry)
    db.flush()
    db.add(
        EnquiryItem(
            enquiry_id=enquiry.id,
            product_name="Cotton fabric",
            quantity=12,
            unit="metre",
        )
    )
    quote = Quotation(
        enquiry_id=enquiry.id,
        seller_id=seller["id"],
        total_paise=123400,
        status="sent",
    )
    db.add(quote)
    db.flush()
    db.add(
        QuotationItem(
            quotation_id=quote.id,
            description="Cotton fabric, grade A",
            quantity=12,
            line_total_paise=123400,
        )
    )
    db.commit()

    admin = make_admin(db)
    headers = auth_headers(admin.id, "admin")
    listing = client.get("/api/v1/admin/customers", headers=headers)
    assert listing.status_code == 200, listing.text
    customer_row = next(row for row in listing.json()["items"] if row["id"] == customer["id"])
    assert customer_row["email"] != customer["email"]
    assert customer_row["phone"] != customer["phone"]
    assert customer_row["possible_duplicate_count"] == 1
    assert customer_row["source"] == "marketplace"
    assert customer_row["enquiry_count"] == 1
    assert customer_row["order_count"] == 0

    filtered = client.get(
        "/api/v1/admin/customers",
        params={"q": "customer360@example.com", "source": "marketplace", "city": "Hyderabad"},
        headers=headers,
    )
    assert filtered.status_code == 200, filtered.text
    assert filtered.json()["total"] == 1

    detail = client.get(f"/api/v1/admin/customers/{customer['id']}", headers=headers)
    assert detail.status_code == 200, detail.text
    result = detail.json()
    assert result["email"] == customer["email"]
    assert result["verification_available"] is False
    assert result["enquiries"][0]["id"] == enquiry.id
    assert result["enquiries"][0]["items"][0]["product_name"] == "Cotton fabric"
    assert result["enquiries"][0]["quotations"][0]["total_paise"] == 123400
    assert result["enquiries"][0]["quotations"][0]["items"][0]["description"] == "Cotton fabric, grade A"
    assert result["id"] != duplicate["id"]
    changed = client.patch(
        f"/api/v1/admin/customers/{customer['id']}",
        json={"name": "Updated Customer", "phone": "9123456789"},
        headers=headers,
    )
    assert changed.status_code == 200, changed.text
    assert changed.json()["changed_fields"] == ["name", "phone"]


def test_admin_customer_activities_lead_history_export_and_access_audit(client, db):
    customer = register(client, email="admin-customer@example.com", name="Admin Customer")
    seller, _seller_headers = seller_account(client)
    enquiry = Enquiry(
        number=f"ENQ-{uuid.uuid4().hex[:10]}",
        customer_id=customer["id"],
        seller_id=seller["id"],
        idempotency_key="admin-lead-test",
        source="web",
    )
    db.add(enquiry)
    db.commit()
    admin = make_admin(db)
    lead_admin = make_admin(db)
    lead_admin.name = "Lead Admin"
    db.commit()
    headers = auth_headers(admin.id, "admin")

    assigned = client.post(
        f"/api/v1/admin/customers/{customer['id']}/assign",
        json={"assigned_admin_id": admin.id},
        headers=headers,
    )
    assert assigned.status_code == 200, assigned.text
    assert assigned.json()["assigned_admin_id"] == admin.id

    lead = client.patch(
        f"/api/v1/admin/enquiries/{enquiry.id}/lead",
        json={"lead_status": "contacted", "priority": "high", "assigned_admin_id": lead_admin.id},
        headers=headers,
    )
    assert lead.status_code == 200, lead.text
    assert lead.json()["lead_status"] == "contacted"
    assert lead.json()["priority"] == "high"
    assert lead.json()["assigned_admin_id"] == lead_admin.id
    metrics = client.get("/api/v1/admin/customers/metrics", headers=headers)
    assert metrics.status_code == 200
    assert metrics.json()["verified_customers"] is None
    assert metrics.json()["open_leads"] == 1

    activity = client.post(
        f"/api/v1/admin/customers/{customer['id']}/activities",
        json={
            "activity_type": "follow_up",
            "summary": "Call buyer next week",
            "details": "Manual reminder only",
            "enquiry_id": enquiry.id,
            "assigned_admin_id": admin.id,
            "due_at": "2030-01-01T10:00:00Z",
        },
        headers=headers,
    )
    assert activity.status_code == 201, activity.text
    activity_id = activity.json()["id"]
    completed = client.patch(
        f"/api/v1/admin/customer-activities/{activity_id}/complete",
        json={},
        headers=headers,
    )
    assert completed.status_code == 200, completed.text

    detail = client.get(f"/api/v1/admin/customers/{customer['id']}", headers=headers)
    assert detail.status_code == 200
    assert detail.json()["assigned_admin_id"] == admin.id
    assert any(row["activity_type"] == "lead_status_changed" for row in detail.json()["activities"])
    assignment_history = next(
        row for row in detail.json()["activities"]
        if row["activity_type"] == "assignment" and row["enquiry_id"] == enquiry.id
    )
    assert "Unassigned" in assignment_history["details"]
    assert lead_admin.name in assignment_history["details"]
    assert any(row["completed_at"] for row in detail.json()["activities"] if row["id"] == activity_id)

    exported = client.get("/api/v1/admin/customers/export.csv", headers=headers)
    assert exported.status_code == 200, exported.text
    assert "admin-customer@example.com" in exported.text
    logs = client.get("/api/v1/admin/audit-logs", params={"action": "admin.customer"}, headers=headers)
    assert logs.status_code == 200
    actions = {row["action"] for row in logs.json()["items"]}
    assert "admin.customer_profile_viewed" in actions
    assert "admin.customer_exported" in actions


def test_admin_customer_routes_reject_non_admin_and_csv_sanitizes_formula_values(client, db):
    customer = register(
        client,
        email="formula-customer@example.com",
        name='=HYPERLINK("https://example.invalid")',
    )
    customer_headers = auth_headers(customer["id"], "customer")
    denied = client.get("/api/v1/admin/customers", headers=customer_headers)
    assert denied.status_code == 403

    admin = make_admin(db)
    exported = client.get(
        "/api/v1/admin/customers/export.csv",
        headers=auth_headers(admin.id, "admin"),
    )
    assert exported.status_code == 200
    assert "'=HYPERLINK" in exported.text
