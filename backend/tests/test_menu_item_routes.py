import pytest
from decimal import Decimal
from backend.app.schemas.offer import Offer
from backend.app.schemas.menu_item_request import MenuItemUpdate

RESTAURANT_ID = "NwYJoaOHusWdiqXpM7mQH"
MENU_ITEM_ID = "F5hn9s3VD9qzKsLV4z8CW"

MENU_ITEM_URL = (
    f"/api/v1/restaurants/{RESTAURANT_ID}"
    f"/menu-items/{MENU_ITEM_ID}"
)

def test_create_menu_item_endpoint(owner_client):
    response = owner_client.post(
        "/api/v1/restaurants/NwYJoaOHusWdiqXpM7mQH/menu-items",
        json={
            "name": "Test Mocha",
            "description": "Chocolate and espresso",
            "suitableForDiet": [
                "https://schema.org/VegetarianDiet"
            ],
            "offers": {
                "price": 4.99,
                "priceCurrency": "USD",
                "availability": "https://schema.org/InStock"
            }
        }
    )

    assert response.status_code == 201

    data = response.json()

    assert data["name"] == "Test Mocha"
    assert data["description"] == "Chocolate and espresso"
    assert data["id"] is not None

def test_create_menu_item_endpoint_invalid_restaurant(owner_client):
    response = owner_client.post(
        "/api/v1/restaurants/not-a-real-id/menu-items",
        json={
            "name": "Test Mocha",
            "description": "Chocolate and espresso",
            "suitableForDiet": [
                "https://schema.org/VegetarianDiet"
            ],
            "offers": {
                "price": 4.99,
                "priceCurrency": "USD",
                "availability": "https://schema.org/InStock"
            }
        }
    )

    assert response.status_code == 404

    data = response.json()

    assert "not found" in data["detail"].lower()

# def test_create_menu_item_endpoint_invalid_section(client):
#     response = client.post(
#         "/api/v1/restaurants/NwYJoaOHusWdiqXpM7mQH/menu-items",
#         json={
#             "name": "Test Mocha",
#             "description": "Chocolate and espresso",
#             "suitableForDiet": [
#                 "https://schema.org/VegetarianDiet"
#             ],
#             "offers": {
#                 "price": 4.99,
#                 "priceCurrency": "USD",
#                 "availability": "https://schema.org/InStock"
#             }
#         }
#     )

    # assert response.status_code == 422


def test_create_menu_item_endpoint_invalid_body(owner_client):
    response = owner_client.post(
        "/api/v1/restaurants/NwYJoaOHusWdiqXpM7mQH/menu-items",
        json={"description": "Missing required fields"})

    assert response.status_code == 422

def test_update_menu_item_endpoint(owner_client):
    response = owner_client.patch(
        "/api/v1/restaurants/NwYJoaOHusWdiqXpM7mQH/menu-items/F5hn9s3VD9qzKsLV4z8CW",
        json={"description": "Updated through API"})

    assert response.status_code == 200
    data = response.json()
    assert data["description"] == "Updated through API"

def test_delete_menu_item_endpoint(owner_client):
    response = owner_client.delete("/api/v1/restaurants/NwYJoaOHusWdiqXpM7mQH/menu-items/F5hn9s3VD9qzKsLV4z8CW")
    assert response.status_code == 204

def test_delete_menu_item_endpoint_invalid_item(owner_client):
    response = owner_client.delete("/api/v1/restaurants/NwYJoaOHusWdiqXpM7mQH/menu-items/not-a-real-item")
    assert response.status_code == 404

def test_delete_menu_item_endpoint_invalid_restaurant(owner_client):
    response = owner_client.delete("/api/v1/restaurants/not-a-real-restaurant/menu-items/F5hn9s3VD9qzKsLV4z8CW")
    assert response.status_code == 404

# def test_delete_menu_item_endpoint_invalid_section(client):
#     response = client.delete("/api/v1/restaurants/NwYJoaOHusWdiqXpM7mQH/menu-sections/not-a-real-section/items/F5hn9s3VD9qzKsLV4z8CW")
#     assert response.status_code == 404


def test_create_menu_item_rejects_extra_fields(owner_client):
    response = owner_client.post("/api/v1/restaurants/NwYJoaOHusWdiqXpM7mQH/menu-items",
        json={
            "name": "Test Lemon Tea",
            "description": "Test item",
            "suitableForDiet": [
                "https://schema.org/VegetarianDiet"
            ],
            "offers": {
                "price": 9.99,
                "priceCurrency": "USD",
                "availability": "https://schema.org/InStock"
            },
            "randomField": "this should not be allowed"
        }
    )

    assert response.status_code == 422


def test_create_menu_item_strips_whitespace(owner_client):
    response = owner_client.post("/api/v1/restaurants/NwYJoaOHusWdiqXpM7mQH/menu-items",
        json={
            "name": "   Test Lemon Tea   ",
            "description": "   Lemon and Tea   ",
            "suitableForDiet": [
                "https://schema.org/VegetarianDiet"
            ],
            "offers": {
                "price": 9.99,
                "priceCurrency": "USD",
                "availability": "https://schema.org/InStock"
            }
        }
    )

    assert response.status_code == 201

    data = response.json()

    assert data["name"] == "Test Lemon Tea"
    assert data["description"] == "Lemon and Tea"


def test_update_menu_item_rejects_empty_body(owner_client):
    response = owner_client.patch("/api/v1/restaurants/NwYJoaOHusWdiqXpM7mQH/menu-items/F5hn9s3VD9qzKsLV4z8CW", json={})

    assert response.status_code == 422


def test_create_menu_item_rejects_blank_name(owner_client):
    response = owner_client.post(
        "/api/v1/restaurants/NwYJoaOHusWdiqXpM7mQH/menu-items",
        json={
            "name": "   ",
            "description": "Test",
            "suitableForDiet": [
                "https://schema.org/VegetarianDiet"
            ],
            "offers": {
                "price": 4.99,
                "priceCurrency": "USD",
                "availability": "https://schema.org/InStock"
            }
        }
    )

    assert response.status_code == 422

def test_create_menu_item_rejects_negative_price(owner_client):
    response = owner_client.post(
        "/api/v1/restaurants/NwYJoaOHusWdiqXpM7mQH/menu-items",
        json={
            "name": "Test Item",
            "description": "Test",
            "suitableForDiet": [
                "https://schema.org/VegetarianDiet"
            ],
            "offers": {
                "price": -1,
                "priceCurrency": "USD",
                "availability": "https://schema.org/InStock"
            }
        }
    )

    assert response.status_code == 422

def test_update_menu_item_offer(owner_client):
    response = owner_client.patch(
        MENU_ITEM_URL,
        json={
            "offers": {
                "price": 6.50,
                "priceCurrency": "USD",
                "availability": "https://schema.org/InStock",
            }
        },
    )

    assert response.status_code == 200
    offer = response.json()["offers"]
    assert Decimal(offer["price"]) == Decimal("6.50")
    assert offer["priceCurrency"] == "USD"

def test_update_menu_item_multiple_offers(owner_client):
    response = owner_client.patch(
        MENU_ITEM_URL,
        json={
            "offers": [
                {
                    "price": 5.00,
                    "priceCurrency": "USD",
                    "availability": "https://schema.org/OutOfStock",
                },
                {
                    "price": 6.50,
                    "priceCurrency": "USD",
                    "availability": "https://schema.org/InStock",
                },
            ]
        },
    )

    assert response.status_code == 200
    offers = response.json()["offers"]
    assert len(offers) == 2
    assert Decimal(offers[1]["price"]) == Decimal("6.50")

@pytest.mark.parametrize(
    "payload",
    [
        {"offers": None},
        {
            "description": "Valid description",
            "offers": None,
        },
        {
            "description": "Valid description",
            "name": None,
        },
        {
            "name": "Valid name",
            "description": None,
        },
        {
            "description": "Valid description",
            "suitableForDiet": None,
        },
    ],
)
def test_update_menu_item_rejects_null(
    owner_client,
    payload,
):
    response = owner_client.patch(
        MENU_ITEM_URL,
        json=payload,
    )

    assert response.status_code == 422

from backend.app.core.dependencies import get_restaurant_service


def test_updated_offer_remains_pydantic_model():
    service = get_restaurant_service()

    request = MenuItemUpdate(
        offers=Offer(
            price=Decimal("6.50"),
            priceCurrency="USD",
            availability="https://schema.org/InStock",
        )
    )

    updated_item = service.update_menu_item(RESTAURANT_ID, MENU_ITEM_ID,request)

    assert isinstance(updated_item.offers, Offer)

    assert updated_item.offers.price == Decimal("6.50")