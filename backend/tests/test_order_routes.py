from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from backend.app.core.dependencies import (
    get_current_customer,
    get_order_repository,
    get_restaurant_service,
)
from backend.app.main import main
from backend.app.repositories.order_repository import OrderRepository
from backend.app.schemas.customer import Customer, CustomerRole
from backend.app.schemas.order import Order, OrderItem, OrderStatus
from backend.app.schemas.restaurant import Restaurant


def make_order(
    customer_id: str,
    order_id: str,
    restaurant_id: str = "restaurant123",
) -> Order:
    return Order(
        id=order_id,
        customerId=customer_id,
        restaurantId=restaurant_id,
        cartId=f"cart-{order_id}",
        items=[
            OrderItem(
                menuItemId="latte123",
                name="Latte",
                quantity=1,
                unitPrice=Decimal("5.50"),
                lineTotal=Decimal("5.50"),
            )
        ],
        currency="CAD",
        subtotal=Decimal("5.50"),
        total=Decimal("5.50"),
        deliveryAddress="456 Test Street",
    )


class FakeOrderRepository:
    def __init__(self, orders: list[Order]):
        self.orders = orders

    def get_order_by_id(self, order_id: str) -> Order | None:
        return next((order for order in self.orders if order.id == order_id), None)

    def get_orders_by_customer(self, customer_id: str) -> list[Order]:
        return [order for order in self.orders if order.customerId == customer_id]


class FakeRestaurantService:
    def __init__(self, restaurants: list[Restaurant]):
        self.restaurants = restaurants

    def get_restaurant_by_id(self, restaurant_id: str) -> Restaurant | None:
        return next((r for r in self.restaurants if r.id == restaurant_id), None)

    def get_restaurants_by_owner(self, owner_id: str) -> list[Restaurant]:
        return [r for r in self.restaurants if r.ownerId == owner_id]


def make_restaurant(restaurant_id: str, owner_id: str) -> Restaurant:
    return Restaurant(
        id=restaurant_id,
        ownerId=owner_id,
        type="Restaurant",
        name="Test Restaurant",
        address="123 Test Street",
        telephone="1234567890",
        openingHours="Mo-Fr 09:00-17:00",
    )


def make_customer(
    customer_id: str,
    role: CustomerRole = CustomerRole.CUSTOMER,
) -> Customer:
    return Customer(
        name="Test Customer",
        email=f"{customer_id}@example.com",
        hashedPassword="test-hash",
        id=customer_id,
        role=role,
    )


@pytest.fixture
def app():
    test_app = main()
    yield test_app
    test_app.dependency_overrides.clear()


def test_get_restaurant_orders_requires_owner_or_admin(app, tmp_path):
    repository = OrderRepository(tmp_path / "orders.json")
    repository.save_orders([make_order("customer123", "order123"), make_order("customer123", "other", "other-restaurant")])
    app.dependency_overrides[get_order_repository] = lambda: repository
    app.dependency_overrides[get_restaurant_service] = lambda: FakeRestaurantService([make_restaurant("restaurant123", "owner123")])
    client = TestClient(app)

    assert client.get("/api/v1/restaurants/restaurant123/orders").status_code == 401
    for user in (make_customer("owner123", CustomerRole.OWNER), make_customer("admin", CustomerRole.ADMIN)):
        app.dependency_overrides[get_current_customer] = lambda: user
        response = client.get("/api/v1/restaurants/restaurant123/orders")
        assert response.status_code == 200
        assert [order["id"] for order in response.json()] == ["order123"]
    for user in (make_customer("other", CustomerRole.OWNER), make_customer("customer123")):
        app.dependency_overrides[get_current_customer] = lambda: user
        assert client.get("/api/v1/restaurants/restaurant123/orders").status_code == 403
    app.dependency_overrides[get_current_customer] = lambda: make_customer("admin", CustomerRole.ADMIN)
    assert client.get("/api/v1/restaurants/missing/orders").status_code == 404


def test_get_order_by_id_requires_customer_or_restaurant_owner_access(app):
    order = make_order("customer123", "order123")
    app.dependency_overrides[get_order_repository] = lambda: FakeOrderRepository([order])
    app.dependency_overrides[get_restaurant_service] = lambda: FakeRestaurantService(
        [make_restaurant("restaurant123", "owner123")]
    )
    client = TestClient(app)

    unauthenticated_response = client.get("/api/v1/orders/order123")

    app.dependency_overrides[get_current_customer] = lambda: make_customer("customer123")
    customer_response = client.get("/api/v1/orders/order123")
    missing_response = client.get("/api/v1/orders/missing")

    app.dependency_overrides[get_current_customer] = lambda: make_customer("customer456")
    other_customer_response = client.get("/api/v1/orders/order123")

    app.dependency_overrides[get_current_customer] = lambda: make_customer(
        "owner123", CustomerRole.OWNER
    )
    owner_response = client.get("/api/v1/orders/order123")

    assert unauthenticated_response.status_code == 401
    assert customer_response.status_code == 200
    assert customer_response.json()["id"] == "order123"
    assert missing_response.status_code == 404
    assert missing_response.json()["detail"] == "Order not found"
    assert other_customer_response.status_code == 403
    assert owner_response.status_code == 200


def test_get_orders_by_customer_id_requires_customer_or_filters_to_owner_restaurants(app):
    orders = [
        make_order("customer123", "order123"),
        make_order("customer123", "order456", "other-restaurant"),
    ]
    app.dependency_overrides[get_order_repository] = lambda: FakeOrderRepository(orders)
    app.dependency_overrides[get_restaurant_service] = lambda: FakeRestaurantService(
        [
            make_restaurant("restaurant123", "owner123"),
            make_restaurant("other-restaurant", "owner456"),
        ]
    )
    client = TestClient(app)

    unauthenticated_response = client.get("/api/v1/customers/customer123/orders")
    app.dependency_overrides[get_current_customer] = lambda: make_customer("customer123")
    customer_response = client.get("/api/v1/customers/customer123/orders")
    other_customer_response = client.get("/api/v1/customers/customer456/orders")
    app.dependency_overrides[get_current_customer] = lambda: make_customer(
        "owner123", CustomerRole.OWNER
    )
    owner_response = client.get("/api/v1/customers/customer123/orders")

    assert unauthenticated_response.status_code == 401
    assert [item["id"] for item in customer_response.json()] == ["order123", "order456"]
    assert other_customer_response.status_code == 403
    assert [item["id"] for item in owner_response.json()] == ["order123"]


def test_get_my_orders_requires_authentication_and_only_returns_own_orders(app):
    orders = [
        make_order("customer123", "order123"),
        make_order("customer456", "order456"),
    ]
    app.dependency_overrides[get_order_repository] = lambda: FakeOrderRepository(orders)
    client = TestClient(app)

    unauthenticated_response = client.get("/api/v1/orders/me")
    app.dependency_overrides[get_current_customer] = lambda: Customer(
        name="Test Customer",
        email="customer@example.com",
        hashedPassword="test-hash",
        address="123 Test Street",
        role=CustomerRole.CUSTOMER,
        isActive=True,
        id="customer123",
    )
    authenticated_response = client.get("/api/v1/orders/me")

    assert unauthenticated_response.status_code == 401
    assert authenticated_response.status_code == 200
    assert [item["id"] for item in authenticated_response.json()] == ["order123"]


def test_owner_can_advance_and_cancel_order_through_api(app, tmp_path):
    repository = OrderRepository(tmp_path / "orders.json")
    repository.save_orders([make_order("customer123", "order123")])
    app.dependency_overrides[get_order_repository] = lambda: repository
    app.dependency_overrides[get_restaurant_service] = lambda: FakeRestaurantService(
        [make_restaurant("restaurant123", "owner123")]
    )
    app.dependency_overrides[get_current_customer] = lambda: make_customer(
        "owner123", CustomerRole.OWNER
    )
    client = TestClient(app)

    skipped_response = client.patch(
        "/api/v1/orders/order123/status",
        json={"status": "ready_for_delivery"},
    )
    preparing_response = client.patch(
        "/api/v1/orders/order123/status",
        json={"status": "preparing"},
    )
    cancelled_response = client.post(
        "/api/v1/orders/order123/cancel",
        json={"reason": "Unable to fulfill"},
    )

    assert preparing_response.status_code == 200
    assert preparing_response.json()["status"] == "preparing"
    assert skipped_response.status_code == 409
    assert cancelled_response.status_code == 200
    assert cancelled_response.json()["status"] == "cancelled"
    assert cancelled_response.json()["statusHistory"][-1]["reason"] == (
        "Unable to fulfill"
    )


def test_customer_cannot_cancel_another_customers_order(app, tmp_path):
    repository = OrderRepository(tmp_path / "orders.json")
    repository.save_orders([make_order("customer123", "order123")])
    app.dependency_overrides[get_order_repository] = lambda: repository
    app.dependency_overrides[get_current_customer] = lambda: make_customer("customer456")
    client = TestClient(app)

    response = client.post("/api/v1/orders/order123/cancel", json={})

    assert response.status_code == 403
    assert repository.get_order_by_id("order123").status == OrderStatus.PLACED


def test_completed_order_cannot_be_cancelled_through_api(app, tmp_path):
    repository = OrderRepository(tmp_path / "orders.json")
    completed_order = make_order("customer123", "order123")
    completed_order.status = OrderStatus.DELIVERED
    repository.save_orders([completed_order])
    app.dependency_overrides[get_order_repository] = lambda: repository
    app.dependency_overrides[get_restaurant_service] = lambda: FakeRestaurantService(
        [make_restaurant("restaurant123", "owner123")]
    )
    app.dependency_overrides[get_current_customer] = lambda: make_customer(
        "owner123", CustomerRole.OWNER
    )
    client = TestClient(app)

    response = client.post(
        "/api/v1/orders/order123/cancel",
        json={"reason": "No longer needed"},
    )

    assert response.status_code == 409
    assert repository.get_order_by_id("order123").status == OrderStatus.DELIVERED


def test_order_status_routes_document_authentication_errors(app):
    paths = app.openapi()["paths"]

    assert "401" in paths["/api/v1/orders/{order_id}/status"]["patch"]["responses"]
    assert "401" in paths["/api/v1/orders/{order_id}/cancel"]["post"]["responses"]
