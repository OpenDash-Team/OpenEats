from backend.tests.test_restaurant_management_endpoints import client_as

ADMIN = "cust0000000000000admin"
CUSTOMER = "cust000000000000active"
OWNED_RESTAURANT = "NwYJoaOHusWdiqXpM7mQH"
OTHER_RESTAURANT = "a5paXVCZYrlZ5SomCQ0iC"

def test_owner_receives_only_owned_restaurants_including_inactive(owner_client):
    assert owner_client.patch(f"/api/v1/restaurants/{OWNED_RESTAURANT}/status", json={"isActive": False}).status_code == 200

    response = owner_client.get("/api/v1/restaurants/me")

    assert response.status_code == 200
    restaurants = response.json()
    ids = {restaurant["id"] for restaurant in restaurants}
    assert OWNED_RESTAURANT in ids
    assert OTHER_RESTAURANT not in ids
    assert next(restaurant for restaurant in restaurants if restaurant["id"] == OWNED_RESTAURANT)["isActive"] is False
    assert all(restaurant["ownerId"] == "cust0000000000000owner" for restaurant in restaurants)


def test_admin_receives_all_restaurants_including_inactive(sign_in_as, owner_client):
    assert owner_client.patch(f"/api/v1/restaurants/{OWNED_RESTAURANT}/status", json={"isActive": False}).status_code == 200

    response = sign_in_as(ADMIN).get("/api/v1/restaurants/me")

    assert response.status_code == 200
    restaurants = response.json()
    assert OWNED_RESTAURANT in {restaurant["id"] for restaurant in restaurants}
    assert OTHER_RESTAURANT in {restaurant["id"] for restaurant in restaurants}
    assert next(restaurant for restaurant in restaurants if restaurant["id"] == OWNED_RESTAURANT)["isActive"] is False
    assert len(restaurants) == 6


def test_owner_without_restaurants_receives_empty_list():
    response = client_as("owner", "new-owner").get("/api/v1/restaurants/me")

    assert response.status_code == 200
    assert response.json() == []


def test_customer_cannot_list_managed_restaurants(sign_in_as):
    response = sign_in_as(CUSTOMER).get("/api/v1/restaurants/me")

    assert response.status_code == 403


def test_managed_restaurants_requires_authentication(client):
    response = client.get("/api/v1/restaurants/me")

    assert response.status_code == 401
