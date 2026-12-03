import pytest

ALEX = "cust000000000000active"   # customer in test-data/customers.json
ADMIN = "cust0000000000000admin"
STARBUCKS = "NwYJoaOHusWdiqXpM7mQH"   # owned by the test owner, not the admin
FRAPPUCCINO = "F5hn9s3VD9qzKsLV4z8CW"


@pytest.fixture
def admin(sign_in_as):
    return sign_in_as(ADMIN)


@pytest.fixture
def alex_order(sign_in_as):
    alex = sign_in_as(ALEX)
    alex.patch("/api/v1/customers/me", json={"address": "1 Main St"})
    alex.post("/api/v1/cart/items", json={"menuItemId": FRAPPUCCINO, "quantity": 1})
    return alex.post("/api/v1/checkout").json()


def test_admin_can_manage_a_restaurant_they_dont_own(admin):
    response = admin.patch(f"/api/v1/restaurants/{STARBUCKS}", json={"description": "Edited by admin"})

    assert response.status_code == 200
    assert response.json()["description"] == "Edited by admin"


def test_admin_can_change_another_owners_menu(admin):
    response = admin.patch(f"/api/v1/restaurants/{STARBUCKS}/menu-items/{FRAPPUCCINO}", json={"name": "Frappuccino"})

    assert response.status_code == 200


def test_admin_can_read_any_order(admin, alex_order):
    response = admin.get(f"/api/v1/orders/{alex_order['id']}")

    assert response.status_code == 200
    assert response.json()["customerId"] == ALEX


def test_admin_can_read_any_customers_orders(admin, alex_order):
    response = admin.get(f"/api/v1/customers/{ALEX}/orders")

    assert response.status_code == 200
    assert [order["id"] for order in response.json()] == [alex_order["id"]]


def test_admin_cannot_check_out(admin):
    assert admin.post("/api/v1/checkout").status_code == 403


def test_admin_gets_404_for_a_restaurant_that_does_not_exist(admin):
    assert admin.patch("/api/v1/restaurants/does-not-exist", json={"description": "x"}).status_code == 404


def test_admin_can_see_an_inactive_restaurant(admin, client, owner_client):
    owner_client.patch(f"/api/v1/restaurants/{STARBUCKS}/status", json={"isActive": False})

    assert client.get(f"/api/v1/restaurants/{STARBUCKS}").status_code == 404
    assert admin.get(f"/api/v1/restaurants/{STARBUCKS}").status_code == 200
