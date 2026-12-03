import pytest

from fastapi.testclient import TestClient
from backend.app.core.dependencies import get_current_customer, get_optional_authenticated_customer, get_restaurant_service
from backend.app.main import main
from backend.app.schemas.customer import Customer

ACTIVE_CUSTOMER_ID = "cust000000000000active"


def new_restaurant(**changes):
    data = {
        "name": "Taco Town",
        "address": "789 Pine St",
        "telephone": "+1-250-555-0300",
        "openingHours": "Mo-Sa 09:00-21:00",
    }
    return {**data, **changes}


def client_as(role, customer_id):
    app = main()
    customer = Customer(
        id=customer_id,
        name="Test Manager",
        email=f"{customer_id}@example.com",
        hashedPassword="test-only-hash",
        role=role,
    )

    def authenticated_customer():
        return customer

    app.dependency_overrides[get_current_customer] = authenticated_customer
    app.dependency_overrides[get_optional_authenticated_customer] = authenticated_customer
    return TestClient(app)


# POST /restaurants

def test_create_restaurant_returns_201_with_new_restaurant(owner_client):
    response = owner_client.post("/api/v1/restaurants", json=new_restaurant())

    assert response.status_code == 201
    data = response.json()
    assert data["id"]
    assert data["name"] == "Taco Town"
    assert data["ownerId"] == owner_client.get("/api/v1/customers/me").json()["id"]
    assert data["isActive"] is True
    assert data["hasMenu"] is None


def test_restaurant_is_tied_to_creator_and_other_owner_cannot_manage(owner_client):
    created = owner_client.post("/api/v1/restaurants", json=new_restaurant()).json()

    other_owner = client_as("owner", "another-owner")
    response = other_owner.patch(
        f"/api/v1/restaurants/{created['id']}",
        json={"name": "Changed by another owner"},
    )
    assert response.status_code == 403


def test_owner_can_open_and_reactivate_their_inactive_restaurant(owner_client, client):
    created = owner_client.post("/api/v1/restaurants", json=new_restaurant()).json()
    status_url = f"/api/v1/restaurants/{created['id']}/status"

    deactivated = owner_client.patch(status_url, json={"isActive": False})

    assert deactivated.status_code == 200
    assert deactivated.json()["isActive"] is False
    assert owner_client.get(f"/api/v1/restaurants/{created['id']}").status_code == 200
    assert client.get(f"/api/v1/restaurants/{created['id']}").status_code == 404
    assert client_as("owner", "another-owner").get(
        f"/api/v1/restaurants/{created['id']}"
    ).status_code == 404

    reactivated = owner_client.patch(status_url, json={"isActive": True})

    assert reactivated.status_code == 200
    assert reactivated.json()["isActive"] is True
    assert owner_client.get(f"/api/v1/restaurants/{created['id']}").status_code == 200


def test_different_owner_cannot_change_restaurant_status(owner_client):
    created = owner_client.post("/api/v1/restaurants", json=new_restaurant()).json()
    other_owner = client_as("owner", "another-owner")

    response = other_owner.patch(
        f"/api/v1/restaurants/{created['id']}/status",
        json={"isActive": False},
    )

    assert response.status_code == 403
    assert get_restaurant_service().get_restaurant_by_id(created["id"]).isActive is True


@pytest.mark.parametrize(
    "method,path,body",
    [
        ("patch", "/api/v1/restaurants/NwYJoaOHusWdiqXpM7mQH", {"name": "Unauthorized edit"}),
        ("patch", "/api/v1/restaurants/NwYJoaOHusWdiqXpM7mQH/status", {"isActive": False}),
        (
            "post",
            "/api/v1/restaurants/NwYJoaOHusWdiqXpM7mQH/menu-items",
            {
                "name": "Unauthorized item",
                "description": "Should not be added",
                "suitableForDiet": ["https://schema.org/VegetarianDiet"],
                "offers": {
                    "price": 4.99,
                    "priceCurrency": "USD",
                    "availability": "https://schema.org/InStock",
                },
            },
        ),
        (
            "patch",
            "/api/v1/restaurants/NwYJoaOHusWdiqXpM7mQH/menu-items/F5hn9s3VD9qzKsLV4z8CW",
            {"description": "Unauthorized edit"},
        ),
        (
            "delete",
            "/api/v1/restaurants/NwYJoaOHusWdiqXpM7mQH/menu-items/F5hn9s3VD9qzKsLV4z8CW",
            None,
        ),
    ],
)
def test_different_owner_cannot_edit_restaurant_or_menu(client, method, path, body):
    other_owner = client_as("owner", "another-owner")

    response = other_owner.request(method, path, json=body)

    assert response.status_code == 403


def test_deactivating_owner_disables_and_hides_owned_restaurants(owner_client, client):
    created = owner_client.post("/api/v1/restaurants", json=new_restaurant()).json()

    response = owner_client.delete("/api/v1/customers/me")
    assert response.status_code == 204
    assert get_restaurant_service().get_restaurant_by_id(created["id"]).isActive is False
    assert client.get(f"/api/v1/restaurants/{created['id']}").status_code == 404
    assert created["id"] not in {
        restaurant["id"] for restaurant in client.get("/api/v1/restaurants").json()
    }

def test_created_restaurant_is_saved(owner_client):
    created = owner_client.post("/api/v1/restaurants", json=new_restaurant()).json()

    # A fresh app reads from the JSON file again, like after a restart
    restarted_client = TestClient(main())
    response = restarted_client.get(f"/api/v1/restaurants/{created['id']}")

    assert response.status_code == 200
    assert response.json()["name"] == "Taco Town"

def test_create_restaurant_with_missing_field_returns_422(owner_client):
    data = new_restaurant()
    del data["address"]

    response = owner_client.post("/api/v1/restaurants", json=data)

    assert response.status_code == 422

def test_create_restaurant_with_id_returns_422(owner_client):
    response = owner_client.post("/api/v1/restaurants", json=new_restaurant(id="my-own-id"))

    assert response.status_code == 422


def test_create_restaurant_cannot_set_its_owner(owner_client):
    response = owner_client.post(
        "/api/v1/restaurants",
        json=new_restaurant(ownerId="another-owner"),
    )

    assert response.status_code == 422


def test_create_duplicate_restaurant_returns_409(owner_client):
    existing = owner_client.get("/api/v1/restaurants").json()[0]

    response = owner_client.post("/api/v1/restaurants", json=new_restaurant(name=existing["name"], address=existing["address"]))

    assert response.status_code == 409

# PATCH /restaurants/{restaurant_id}

def test_update_restaurant_changes_only_fields_sent(owner_client):
    existing = owner_client.get("/api/v1/restaurants").json()[0]

    response = owner_client.patch(f"/api/v1/restaurants/{existing['id']}", json={"telephone": "+1-250-555-0199"})

    assert response.status_code == 200
    data = response.json()
    assert data["telephone"] == "+1-250-555-0199"
    assert data["name"] == existing["name"]
    assert data["hasMenu"] == existing["hasMenu"]

def test_updated_restaurant_is_saved(owner_client):
    existing = owner_client.get("/api/v1/restaurants").json()[0]
    owner_client.patch(f"/api/v1/restaurants/{existing['id']}", json={"name": "Renamed Cafe"})

    restarted_client = TestClient(main())
    response = restarted_client.get(f"/api/v1/restaurants/{existing['id']}")

    assert response.json()["name"] == "Renamed Cafe"

def test_update_unknown_restaurant_returns_404(owner_client):
    response = owner_client.patch("/api/v1/restaurants/does-not-exist", json={"name": "New Name"})

    assert response.status_code == 404

def test_update_with_no_fields_returns_422(owner_client):
    existing = owner_client.get("/api/v1/restaurants").json()[0]

    response = owner_client.patch(f"/api/v1/restaurants/{existing['id']}", json={})

    assert response.status_code == 422

def test_update_with_invalid_opening_hours_returns_422(owner_client):
    existing = owner_client.get("/api/v1/restaurants").json()[0]

    response = owner_client.patch(f"/api/v1/restaurants/{existing['id']}", json={"openingHours": "always open"})

    assert response.status_code == 422

def test_update_into_duplicate_returns_409(owner_client):
    first, second = owner_client.get("/api/v1/restaurants").json()[:2]

    response = owner_client.patch(f"/api/v1/restaurants/{first['id']}", json={"name": second["name"], "address": second["address"]})

    assert response.status_code == 409


@pytest.mark.parametrize(
    "method,path,body",
    [
        ("post", "/api/v1/restaurants", new_restaurant()),
        ("patch", "/api/v1/restaurants/NwYJoaOHusWdiqXpM7mQH", {"telephone": "+1-250-555-0199"}),
        ("patch", "/api/v1/restaurants/NwYJoaOHusWdiqXpM7mQH/status", {"isActive": False}),
        (
            "post",
            "/api/v1/restaurants/NwYJoaOHusWdiqXpM7mQH/menu-items",
            {
                "name": "Test Mocha",
                "description": "Chocolate and espresso",
                "suitableForDiet": ["https://schema.org/VegetarianDiet"],
                "offers": {
                    "price": 4.99,
                    "priceCurrency": "USD",
                    "availability": "https://schema.org/InStock",
                },
            },
        ),
        (
            "patch",
            "/api/v1/restaurants/NwYJoaOHusWdiqXpM7mQH/menu-items/F5hn9s3VD9qzKsLV4z8CW",
            {"description": "Owner update"},
        ),
        (
            "delete",
            "/api/v1/restaurants/NwYJoaOHusWdiqXpM7mQH/menu-items/F5hn9s3VD9qzKsLV4z8CW",
            None,
        ),
    ],
)
@pytest.mark.parametrize(
    "user_type,expected_status",
    [("anonymous", 401), ("customer", 403)],
)
def test_restaurant_and_menu_edits_require_owner(
    client,
    sign_in_as,
    method,
    path,
    body,
    user_type,
    expected_status,
):
    request_client = client if user_type == "anonymous" else sign_in_as(ACTIVE_CUSTOMER_ID)

    response = request_client.request(method, path, json=body)

    assert response.status_code == expected_status
