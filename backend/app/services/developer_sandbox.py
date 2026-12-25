def seeded_fixture_data(store_id: str) -> dict:
    prefix = f"test-{store_id[:8]}"
    seller_id = f"{prefix}-seller"
    product_id = f"{prefix}-product"
    customer_id = f"{prefix}-customer"
    return {
        "environment": "isolated_test_store",
        "seller": {
            "id": seller_id,
            "business_name": "Sandbox Seller",
            "seller_type": "retail_shop",
            "status": "active",
        },
        "products": [
            {
                "id": product_id,
                "seller_id": seller_id,
                "name": "Sample Cotton Tote",
                "status": "active",
                "price_paise": 49900,
                "variants": [
                    {"id": f"{prefix}-variant-natural", "sku": "TEST-TOTE-NATURAL", "label": "Natural"},
                    {"id": f"{prefix}-variant-indigo", "sku": "TEST-TOTE-INDIGO", "label": "Indigo"},
                ],
                "inventory": {"track_inventory": True, "stock_quantity": 25},
            }
        ],
        "customers": [
            {
                "id": customer_id,
                "name": "Sandbox Customer",
                "email": f"{prefix}@example.test",
                "phone": "9000000000",
            }
        ],
        "enquiries": [
            {
                "id": f"{prefix}-enquiry",
                "seller_id": seller_id,
                "customer_id": customer_id,
                "product_id": product_id,
                "status": "submitted",
            }
        ],
        "orders": [
            {
                "id": f"{prefix}-order",
                "seller_id": seller_id,
                "customer_id": customer_id,
                "product_id": product_id,
                "source": "website",
                "status": "pending",
                "total_paise": 49900,
            }
        ],
        "storefront": {
            "id": f"{prefix}-storefront",
            "slug": f"sandbox-{store_id[:8]}",
            "status": "published",
            "product_ids": [product_id],
        },
    }
