from decimal import Decimal
import pytest
from fastapi.testclient import TestClient
from backend.app.main import main
from backend.app.core.dependencies import get_current_customer, get_order_repository
from backend.app.repositories.order_repository import OrderRepository
from backend.app.schemas.customer import Customer, CustomerRole
from backend.app.schemas.order import Order, OrderItem, OrderStatus

REPORT_ENDPOINTS = ["/api/v1/reports/revenue", "/api/v1/reports/top-items","/api/v1/reports/order-counts"]

def make_customer(role: CustomerRole) -> Customer:
    return Customer(
        id=f"test-{role.value}",
        name="Test User",
        email=f"{role.value}@example.com",
        hashedPassword="test-only-hash",
        role=role,
        isActive=True,
    )

def make_order(
    order_id: str,
    restaurant_id: str,
    restaurant_name: str,
    item_id: str,
    item_name: str,
    quantity: int,
    unit_price: str,
    status: OrderStatus,
) -> Order:

    price = Decimal(unit_price)
    total = price * quantity

    return Order(
        id=order_id,
        customerId="customer001",
        restaurantId=restaurant_id,
        restaurantName=restaurant_name,
        cartId=f"cart-{order_id}",
        items=[
            OrderItem(
                menuItemId=item_id,
                name=item_name,
                quantity=quantity,
                unitPrice=price,
                lineTotal=total,
            )
        ],
        currency="USD",
        subtotal=total,
        total=total,
        deliveryAddress="123 Test Street",
        status=status,
    )

@pytest.fixture
def report_repository(tmp_path):
    repository = OrderRepository(tmp_path / "orders.json")

    repository.save_orders([
        make_order(
            "order1", "r1", "Starbucks",
            "i1", "Latte",
            2, "5.00", OrderStatus.DELIVERED,
        ),
        make_order(
            "order2", "r1", "Starbucks",
            "i1", "Latte",
            3, "5.00", OrderStatus.DELIVERED,
        ),
        make_order(
            "order3", "r2", "Subway",
            "i2", "Sandwich",
            2, "9.00", OrderStatus.DELIVERED,
        ),
        make_order(
            "order4", "r1", "Starbucks",
            "i3", "Frappuccino",
            4, "6.00", OrderStatus.CANCELLED,
        ),
        make_order(
            "order5", "r2", "Subway",
            "i2", "Sandwich",
            1, "9.00", OrderStatus.PREPARING,
        ),
    ])

    return repository

@pytest.fixture
def report_app(report_repository):
    app = main()

    app.dependency_overrides[get_order_repository] = (lambda: report_repository)
    yield app
    app.dependency_overrides.clear()

@pytest.fixture
def admin_client(report_app):
    report_app.dependency_overrides[get_current_customer] = (lambda: make_customer(CustomerRole.ADMIN))

    with TestClient(report_app) as client:
        yield client

@pytest.mark.parametrize("endpoint", REPORT_ENDPOINTS)
def test_reports_require_authentication(report_app, endpoint):
    with TestClient(report_app) as client:
        response = client.get(endpoint)

    assert response.status_code == 401

@pytest.mark.parametrize("endpoint", REPORT_ENDPOINTS)
@pytest.mark.parametrize("role", [CustomerRole.CUSTOMER, CustomerRole.OWNER])
def test_reports_require_admin(report_app, endpoint, role):
    report_app.dependency_overrides[get_current_customer] = (lambda: make_customer(role))

    with TestClient(report_app) as client:
        response = client.get(endpoint)

    assert response.status_code == 403

def test_admin_can_view_revenue(admin_client):
    response = admin_client.get("/api/v1/reports/revenue")
    assert response.status_code == 200
    data = response.json()

    revenue = {
        (row["restaurantId"], row["currency"]):
            Decimal(row["revenue"])
        for row in data
    }

    assert revenue == {("r1", "USD"): Decimal("25.00"), ("r2", "USD"): Decimal("18.00")}

def test_admin_can_view_top_items(admin_client):
    response = admin_client.get("/api/v1/reports/top-items")
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 2
    assert [(row["menuItemId"], row["quantity"]) for row in data] == [("i1", 5), ("i2", 2)]

def test_admin_can_view_order_counts(admin_client):
    response = admin_client.get("/api/v1/reports/order-counts")
    assert response.status_code == 200
    data = response.json()

    counts = {row["status"]: row["count"] for row in data}

    assert counts == {
        "placed": 0,
        "preparing": 1,
        "ready_for_delivery": 0,
        "out_for_delivery": 0,
        "delivered": 3,
        "cancelled": 1,
    }

    assert sum(counts.values()) == 5

def test_empty_reports(admin_client, report_repository):
    report_repository.save_orders([])

    revenue = admin_client.get("/api/v1/reports/revenue")

    top_items = admin_client.get("/api/v1/reports/top-items")

    order_counts = admin_client.get("/api/v1/reports/order-counts")

    assert revenue.status_code == 200
    assert revenue.json() == []
    assert top_items.status_code == 200
    assert top_items.json() == []
    assert order_counts.status_code == 200
    assert {row["status"]: row["count"] for row in order_counts.json()} == {status.value: 0 for status in OrderStatus}

def test_report_endpoints_do_not_modify_orders(admin_client,report_repository):
    before = report_repository.file_path.read_bytes()

    for endpoint in REPORT_ENDPOINTS:
        response = admin_client.get(endpoint)
        assert response.status_code == 200

    after = report_repository.file_path.read_bytes()
    assert before == after