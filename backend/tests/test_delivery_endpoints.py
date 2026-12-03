import pytest

from backend.app.repositories.order_repository import OrderRepository
from backend.app.schemas.order import OrderStatus
from backend.tests.conftest import OWNER_ID, REAL_DATA

ALEX = "cust000000000000active"   # customer in test-data/customers.json
ADMIN = "cust0000000000000admin"
DRIVER = "demoDriver00000000001"  # in test-data/drivers.json
FRAPPUCCINO = "F5hn9s3VD9qzKsLV4z8CW"  # Starbucks, owned by the test owner


def set_order_status(order_id, status):
    # The order lifecycle endpoints are a separate task, so tests move the order directly
    repository = OrderRepository(REAL_DATA / "orders.json")
    orders = repository.get_all_orders()
    next(o for o in orders if o.id == order_id).status = status
    repository.save_orders(orders)


@pytest.fixture
def alex(sign_in_as):
    return sign_in_as(ALEX)


@pytest.fixture
def ready_order(alex):
    alex.patch("/api/v1/customers/me", json={"address": "1 Main St"})
    alex.post("/api/v1/cart/items", json={"menuItemId": FRAPPUCCINO, "quantity": 1})
    order = alex.post("/api/v1/checkout").json()
    set_order_status(order["id"], OrderStatus.READY)
    return order


def order_status(client, order_id):
    return client.get(f"/api/v1/orders/{order_id}").json()["status"]


def test_full_delivery_through_the_api(owner_client, alex, ready_order):
    created = owner_client.post("/api/v1/deliveries", json={"orderId": ready_order["id"]})
    assert created.status_code == 201
    delivery_id = created.json()["id"]

    assigned = owner_client.patch(f"/api/v1/deliveries/{delivery_id}/driver", json={"driverId": DRIVER})
    assert assigned.json()["status"] == "assigned"

    owner_client.patch(f"/api/v1/deliveries/{delivery_id}/status", json={"status": "picked_up"})
    assert order_status(alex, ready_order["id"]) == "out_for_delivery"

    delivered = owner_client.patch(f"/api/v1/deliveries/{delivery_id}/status", json={"status": "delivered"})
    assert delivered.json()["status"] == "delivered"
    assert order_status(alex, ready_order["id"]) == "delivered"

    # the customer can follow their order's delivery
    assert alex.get(f"/api/v1/orders/{ready_order['id']}/delivery").json()["id"] == delivery_id


def test_pickup_without_driver_returns_409(owner_client, ready_order):
    delivery_id = owner_client.post("/api/v1/deliveries", json={"orderId": ready_order["id"]}).json()["id"]

    response = owner_client.patch(f"/api/v1/deliveries/{delivery_id}/status", json={"status": "picked_up"})

    assert response.status_code == 409


def test_order_that_isnt_ready_returns_409(owner_client, ready_order):
    set_order_status(ready_order["id"], OrderStatus.PREPARING)

    assert owner_client.post("/api/v1/deliveries", json={"orderId": ready_order["id"]}).status_code == 409


def test_second_active_delivery_returns_409(owner_client, ready_order):
    owner_client.post("/api/v1/deliveries", json={"orderId": ready_order["id"]})

    assert owner_client.post("/api/v1/deliveries", json={"orderId": ready_order["id"]}).status_code == 409


def test_unknown_order_or_driver_returns_404(owner_client, ready_order):
    assert owner_client.post("/api/v1/deliveries", json={"orderId": "nope"}).status_code == 404
    assert owner_client.post("/api/v1/deliveries", json={"orderId": ready_order["id"], "driverId": "nope"}).status_code == 404


def test_customer_cant_manage_deliveries(alex, ready_order):
    assert alex.post("/api/v1/deliveries", json={"orderId": ready_order["id"]}).status_code == 403
    assert alex.get("/api/v1/drivers").status_code == 403


def test_admin_can_manage_any_delivery(sign_in_as, ready_order):
    admin = sign_in_as(ADMIN)

    assert admin.post("/api/v1/deliveries", json={"orderId": ready_order["id"], "driverId": DRIVER}).status_code == 201
    assert [driver["id"] for driver in admin.get("/api/v1/drivers").json()] == [DRIVER, "demoDriver00000000002"]


def test_delivery_endpoints_need_sign_in(client):
    assert client.get("/api/v1/drivers").status_code == 401
    assert client.post("/api/v1/deliveries", json={"orderId": "x"}).status_code == 401
