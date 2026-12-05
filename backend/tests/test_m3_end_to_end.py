"""M3 end-to-end scenarios through the real API with real login tokens.

The price change and address change scenarios are in test_customer_to_order_workflow.py.
"""
from decimal import Decimal

import pytest

STARBUCKS = "NwYJoaOHusWdiqXpM7mQH"  # owned by owner@example.com in test-data
FRAPPUCCINO = "F5hn9s3VD9qzKsLV4z8CW"  # 5.95
DOLCE_LATTE = "qGevRkwnKESbOSAxDkH5V"  # 5.65
DRIVER = "demoDriver00000000001"


@pytest.fixture
def headers(client):
    def login(email):
        token = client.post("/api/v1/login", json={"email": email, "password": "password123"}).json()["access_token"]
        return {"Authorization": f"Bearer {token}"}

    return {
        "customer": login("alex@example.com"),
        "owner": login("owner@example.com"),
        "admin": login("admin@example.com"),
    }


def place_order(client, customer, items):
    for menu_item_id, quantity in items:
        assert client.post("/api/v1/cart/items", json={"menuItemId": menu_item_id, "quantity": quantity}, headers=customer).status_code == 200
    response = client.post("/api/v1/checkout", headers=customer)
    assert response.status_code == 201
    return response.json()


def move_order(client, owner, order_id, status):
    return client.patch(f"/api/v1/orders/{order_id}/status", json={"status": status}, headers=owner)


def order_status(client, customer, order_id):
    return client.get(f"/api/v1/orders/{order_id}", headers=customer).json()["status"]


def test_standard_fulfillment_reaches_the_reports(client, headers):
    customer, owner, admin = headers["customer"], headers["owner"], headers["admin"]

    # Customer: cart -> checkout
    order = place_order(client, customer, [(FRAPPUCCINO, 2), (DOLCE_LATTE, 1)])
    assert order["status"] == "placed"
    assert Decimal(order["total"]) == Decimal("17.55")

    # Restaurant: prepare the order
    assert move_order(client, owner, order["id"], "preparing").status_code == 200
    assert move_order(client, owner, order["id"], "ready_for_delivery").status_code == 200

    # Delivery: assign a driver, pick up, deliver
    delivery = client.post("/api/v1/deliveries", json={"orderId": order["id"], "driverId": DRIVER}, headers=owner)
    assert delivery.status_code == 201
    delivery_id = delivery.json()["id"]

    client.patch(f"/api/v1/deliveries/{delivery_id}/status", json={"status": "picked_up"}, headers=owner)
    assert order_status(client, customer, order["id"]) == "out_for_delivery"

    client.patch(f"/api/v1/deliveries/{delivery_id}/status", json={"status": "delivered"}, headers=owner)
    assert order_status(client, customer, order["id"]) == "delivered"
    assert client.get(f"/api/v1/orders/{order['id']}/delivery", headers=customer).json()["status"] == "delivered"

    # Reports: the delivered order counts
    revenue = client.get("/api/v1/reports/revenue", headers=admin).json()
    assert [(row["restaurantId"], Decimal(row["revenue"])) for row in revenue] == [(STARBUCKS, Decimal("17.55"))]

    top_items = client.get("/api/v1/reports/top-items", headers=admin).json()
    assert [(row["menuItemId"], row["quantity"]) for row in top_items] == [(FRAPPUCCINO, 2), (DOLCE_LATTE, 1)]

    counts = {row["status"]: row["count"] for row in client.get("/api/v1/reports/order-counts", headers=admin).json()}
    assert counts["delivered"] == 1
    assert sum(counts.values()) == 1


def test_item_unavailable_before_checkout_creates_no_order(client, headers):
    customer, owner = headers["customer"], headers["owner"]
    client.post("/api/v1/cart/items", json={"menuItemId": FRAPPUCCINO, "quantity": 1}, headers=customer)

    out_of_stock = {"price": 5.95, "priceCurrency": "USD", "availability": "https://schema.org/OutOfStock"}
    client.patch(f"/api/v1/restaurants/{STARBUCKS}/menu-items/{FRAPPUCCINO}", json={"offers": out_of_stock}, headers=owner)

    assert client.post("/api/v1/checkout", headers=customer).status_code == 409
    assert client.get("/api/v1/orders/me", headers=customer).json() == []
    assert [item["menuItemId"] for item in client.get("/api/v1/cart", headers=customer).json()["items"]] == [FRAPPUCCINO]


def test_cancellation_and_invalid_transitions(client, headers):
    customer, owner, admin = headers["customer"], headers["owner"], headers["admin"]

    # A step can't be skipped, the customer can cancel while placed, a cancelled order can't move on
    first = place_order(client, customer, [(FRAPPUCCINO, 1)])
    assert move_order(client, owner, first["id"], "ready_for_delivery").status_code == 409
    assert client.post(f"/api/v1/orders/{first['id']}/cancel", headers=customer).status_code == 200
    assert move_order(client, owner, first["id"], "preparing").status_code == 409

    # Nobody can cancel once the order is picked up
    second = place_order(client, customer, [(FRAPPUCCINO, 1)])
    move_order(client, owner, second["id"], "preparing")
    move_order(client, owner, second["id"], "ready_for_delivery")
    delivery_id = client.post("/api/v1/deliveries", json={"orderId": second["id"], "driverId": DRIVER}, headers=owner).json()["id"]
    client.patch(f"/api/v1/deliveries/{delivery_id}/status", json={"status": "picked_up"}, headers=owner)

    assert client.post(f"/api/v1/orders/{second['id']}/cancel", headers=customer).status_code == 409
    assert client.post(f"/api/v1/orders/{second['id']}/cancel", json={"reason": "too late"}, headers=owner).status_code == 409

    # The cancelled order is kept and counted, but earns no revenue
    counts = {row["status"]: row["count"] for row in client.get("/api/v1/reports/order-counts", headers=admin).json()}
    assert counts["cancelled"] == 1
    assert counts["out_for_delivery"] == 1
    assert client.get("/api/v1/reports/revenue", headers=admin).json() == []
    assert client.get(f"/api/v1/orders/{first['id']}", headers=customer).json()["status"] == "cancelled"
