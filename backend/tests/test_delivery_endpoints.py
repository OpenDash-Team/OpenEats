import pytest

from backend.app.repositories.customer_repository import CustomerRepository
from backend.app.repositories.order_repository import OrderRepository
from backend.app.schemas.customer import Customer, CustomerRole
from backend.app.schemas.order import OrderStatus
from backend.tests.conftest import REAL_DATA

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
def other_owner(sign_in_as):
    # An owner who doesn't own Starbucks
    repository = CustomerRepository(REAL_DATA / "customers.json")
    customers = repository.get_all_customers()
    customers.append(Customer(id="other-owner", name="Other Owner", email="other-owner@example.com", hashedPassword="hash", role=CustomerRole.OWNER))
    repository.save_customers(customers)
    return sign_in_as("other-owner")


@pytest.fixture
def ready_order(alex):
    alex.patch("/api/v1/customers/me", json={"address": "1 Main St"})
    alex.post("/api/v1/cart/items", json={"menuItemId": FRAPPUCCINO, "quantity": 1})
    order = alex.post("/api/v1/checkout").json()
    set_order_status(order["id"], OrderStatus.READY_FOR_DELIVERY)
    return order


def order_status(client, order_id):
    return client.get(f"/api/v1/orders/{order_id}").json()["status"]


@pytest.mark.parametrize("role", ["owner", "admin"])
def test_owner_and_admin_can_get_driver_by_id(owner_client, sign_in_as, role):
    user = owner_client if role == "owner" else sign_in_as(ADMIN)
    response = user.get(f"/api/v1/drivers/{DRIVER}")

    assert response.status_code == 200
    assert response.json() == {"id": DRIVER, "name": "Dana Driver", "telephone": "+1-250-555-0161"}


def test_customer_cannot_get_driver_by_id(alex):
    response = alex.get(f"/api/v1/drivers/{DRIVER}")

    assert response.status_code == 403


def test_customer_can_get_driver_assigned_to_their_order(owner_client, alex, ready_order, sign_in_as):
    created = owner_client.post("/api/v1/deliveries", json={"orderId": ready_order["id"], "driverId": DRIVER})
    assert created.status_code == 201

    assert alex.get(f"/api/v1/drivers/{DRIVER}").json()["name"] == "Dana Driver"
    assert alex.get("/api/v1/drivers/demoDriver00000000002").status_code == 403

    customers = CustomerRepository(REAL_DATA / "customers.json")
    records = customers.get_all_customers()
    records.append(Customer(id="other-customer", name="Other", email="other@example.com", hashedPassword="hash"))
    customers.save_customers(records)
    assert sign_in_as("other-customer").get(f"/api/v1/drivers/{DRIVER}").status_code == 403


def test_unknown_driver_returns_404(owner_client):
    response = owner_client.get("/api/v1/drivers/unknown-driver")

    assert response.status_code == 404


def test_get_driver_requires_authentication(client):
    response = client.get(f"/api/v1/drivers/{DRIVER}")

    assert response.status_code == 401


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


@pytest.mark.parametrize("assign_driver", [False, True])
def test_cancelling_order_cancels_pending_or_assigned_delivery(
    owner_client, alex, ready_order, assign_driver
):
    delivery = owner_client.post(
        "/api/v1/deliveries",
        json={
            "orderId": ready_order["id"],
            **({"driverId": DRIVER} if assign_driver else {}),
        },
    ).json()

    cancelled = owner_client.post(
        f"/api/v1/orders/{ready_order['id']}/cancel",
        json={"reason": "Unable to fulfill"},
    )

    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "cancelled"
    assert owner_client.get(f"/api/v1/deliveries/{delivery['id']}").json()["status"] == "cancelled"
    assert alex.get(f"/api/v1/orders/{ready_order['id']}").json()["status"] == "cancelled"


def test_order_cannot_be_cancelled_after_delivery_pickup(owner_client, ready_order):
    delivery = owner_client.post(
        "/api/v1/deliveries",
        json={"orderId": ready_order["id"], "driverId": DRIVER},
    ).json()
    owner_client.patch(
        f"/api/v1/deliveries/{delivery['id']}/status",
        json={"status": "picked_up"},
    )

    cancelled = owner_client.post(
        f"/api/v1/orders/{ready_order['id']}/cancel",
        json={"reason": "Unable to fulfill"},
    )

    assert cancelled.status_code == 409
    assert owner_client.get(f"/api/v1/orders/{ready_order['id']}").json()["status"] == "out_for_delivery"
    assert owner_client.get(f"/api/v1/deliveries/{delivery['id']}").json()["status"] == "picked_up"


def test_full_order_lifecycle_through_the_api(owner_client, alex):
    alex.patch("/api/v1/customers/me", json={"address": "1 Main St"})
    alex.post("/api/v1/cart/items", json={"menuItemId": FRAPPUCCINO, "quantity": 1})
    checkout = alex.post("/api/v1/checkout")
    assert checkout.status_code == 201
    order = checkout.json()
    assert order["status"] == "placed"

    preparing = owner_client.patch(
        f"/api/v1/orders/{order['id']}/status",
        json={"status": "preparing"},
    )
    ready = owner_client.patch(
        f"/api/v1/orders/{order['id']}/status",
        json={"status": "ready_for_delivery"},
    )
    assert preparing.status_code == 200
    assert ready.status_code == 200

    created = owner_client.post(
        "/api/v1/deliveries",
        json={"orderId": order["id"], "driverId": DRIVER},
    )
    assert created.status_code == 201
    delivery_id = created.json()["id"]

    picked_up = owner_client.patch(
        f"/api/v1/deliveries/{delivery_id}/status",
        json={"status": "picked_up"},
    )
    delivered = owner_client.patch(
        f"/api/v1/deliveries/{delivery_id}/status",
        json={"status": "delivered"},
    )
    assert picked_up.status_code == 200
    assert delivered.status_code == 200

    retrieved_order = alex.get(f"/api/v1/orders/{order['id']}").json()
    assert retrieved_order["status"] == "delivered"
    assert retrieved_order["completedAt"] is not None
    assert [entry["status"] for entry in retrieved_order["statusHistory"]] == [
        "placed",
        "preparing",
        "ready_for_delivery",
        "out_for_delivery",
        "delivered",
    ]
    assert retrieved_order["items"] == order["items"]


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


def test_only_this_restaurants_owner_can_assign_or_progress(other_owner, owner_client, alex, ready_order):
    delivery_id = owner_client.post("/api/v1/deliveries", json={"orderId": ready_order["id"], "driverId": DRIVER}).json()["id"]

    for not_allowed in (other_owner, alex):
        assert not_allowed.patch(f"/api/v1/deliveries/{delivery_id}/driver", json={"driverId": DRIVER}).status_code == 403
        assert not_allowed.patch(f"/api/v1/deliveries/{delivery_id}/status", json={"status": "picked_up"}).status_code == 403


def test_another_customer_cant_see_the_delivery(sign_in_as, owner_client, client, ready_order):
    delivery_id = owner_client.post("/api/v1/deliveries", json={"orderId": ready_order["id"]}).json()["id"]
    other_id = client.post("/api/v1/customers", json={"name": "Other", "email": "other@example.com", "password": "password123"}).json()["id"]

    assert sign_in_as(other_id).get(f"/api/v1/deliveries/{delivery_id}").status_code == 403


@pytest.mark.parametrize("body", [{"status": "pending"}, {"status": "assigned"}, {"status": "flying"}, {"status": "delivered", "extra": 1}])
def test_invalid_progress_body_returns_422(owner_client, ready_order, body):
    delivery_id = owner_client.post("/api/v1/deliveries", json={"orderId": ready_order["id"], "driverId": DRIVER}).json()["id"]

    assert owner_client.patch(f"/api/v1/deliveries/{delivery_id}/status", json=body).status_code == 422


def test_unknown_delivery_returns_404(owner_client):
    assert owner_client.get("/api/v1/deliveries/nope").status_code == 404
    assert owner_client.patch("/api/v1/deliveries/nope/status", json={"status": "picked_up"}).status_code == 404


def test_delivery_whose_order_is_missing_returns_404(owner_client, ready_order):
    # Regression (found in review): a missing order used to give a 500
    delivery_id = owner_client.post("/api/v1/deliveries", json={"orderId": ready_order["id"], "driverId": DRIVER}).json()["id"]
    OrderRepository(REAL_DATA / "orders.json").save_orders([])

    assert owner_client.patch(f"/api/v1/deliveries/{delivery_id}/driver", json={"driverId": DRIVER}).status_code == 404
    assert owner_client.patch(f"/api/v1/deliveries/{delivery_id}/status", json={"status": "picked_up"}).status_code == 404
