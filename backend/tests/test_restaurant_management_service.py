from concurrent.futures import ThreadPoolExecutor

import pytest
from unittest.mock import MagicMock

from backend.app.core.exceptions import DuplicateRestaurantError, RestaurantNotFoundError
from backend.app.repositories.restaurant_repository import RestaurantRepository
from backend.app.schemas.menu import Menu
from backend.app.schemas.menu_item import MenuItem
from backend.app.schemas.menu_item_request import MenuItemCreate
from backend.app.schemas.menu_section import MenuSection
from backend.app.schemas.offer import Offer
from backend.app.schemas.restaurant import Restaurant
from backend.app.schemas.restaurant_request import RestaurantCreate, RestaurantUpdate
from backend.app.services.restaurant_service import RestaurantService

@pytest.fixture
def existing_restaurants():
    return [
        Restaurant(id="1", name="Pizza Palace", address="123 Main St", telephone="+1-250-555-0100", openingHours="Mo-Su 11:00-22:00"),
        Restaurant(id="2", name="Burger Barn", address="456 Oak St", telephone="+1-250-555-0200", openingHours="Mo-Fr 10:00-20:00"),
    ]

@pytest.fixture
def repository(existing_restaurants):
    repository = MagicMock()  # MagicMock so `with repository.lock():` works
    repository.get_all_restaurants.return_value = existing_restaurants
    return repository

@pytest.fixture
def service(repository):
    return RestaurantService(repository)

def create_request(**changes):
    data = {
        "name": "Taco Town",
        "address": "789 Pine St",
        "telephone": "+1-250-555-0300",
        "openingHours": "Mo-Sa 09:00-21:00",
    }
    return RestaurantCreate(**{**data, **changes})

# Creating a restaurant

def test_create_restaurant_returns_new_restaurant(service):
    restaurant = service.create_restaurant(create_request(), owner_id="owner-1")

    assert restaurant.name == "Taco Town"
    assert restaurant.address == "789 Pine St"
    assert restaurant.description == ""
    assert restaurant.type == "Restaurant"
    assert restaurant.ownerId == "owner-1"
    assert restaurant.isActive is True
    assert restaurant.hasMenu is None

def test_create_restaurant_generates_new_id(service):
    restaurant = service.create_restaurant(create_request(), owner_id="owner-1")

    assert restaurant.id
    assert restaurant.id not in ["1", "2"]

def test_create_restaurant_saves_it_with_existing_restaurants(service, repository):
    restaurant = service.create_restaurant(create_request(), owner_id="owner-1")

    saved = repository.save_restaurants.call_args.args[0]
    assert [r.id for r in saved] == ["1", "2", restaurant.id]

def test_create_duplicate_restaurant_is_rejected(service, repository):
    with pytest.raises(DuplicateRestaurantError):
        service.create_restaurant(create_request(name="Pizza Palace", address="123 Main St"), owner_id="owner-1")

    repository.save_restaurants.assert_not_called()

def test_duplicate_check_ignores_case(service):
    with pytest.raises(DuplicateRestaurantError):
        service.create_restaurant(create_request(name="PIZZA palace", address="123 main st"), owner_id="owner-1")

def test_same_name_at_different_address_is_allowed(service):
    restaurant = service.create_restaurant(create_request(name="Pizza Palace", address="999 Elm St"), owner_id="owner-1")

    assert restaurant.name == "Pizza Palace"


def test_list_restaurants_excludes_inactive_restaurants(service, repository):
    restaurants = repository.get_all_restaurants.return_value
    restaurants[0].isActive = False

    assert [restaurant.id for restaurant in service.list_restaurants()] == ["2"]

# Updating a restaurant

def test_update_changes_only_the_fields_sent(service):
    restaurant = service.update_restaurant("1", RestaurantUpdate(telephone="+1-250-555-0199"))

    assert restaurant.telephone == "+1-250-555-0199"
    assert restaurant.name == "Pizza Palace"
    assert restaurant.address == "123 Main St"
    assert restaurant.openingHours == "Mo-Su 11:00-22:00"

def test_update_keeps_the_same_id(service):
    restaurant = service.update_restaurant("1", RestaurantUpdate(name="Pizza Palace Downtown"))

    assert restaurant.id == "1"

def test_update_ignores_fields_sent_as_null(service):
    restaurant = service.update_restaurant("1", RestaurantUpdate(name=None, address="1 New Rd"))

    assert restaurant.name == "Pizza Palace"
    assert restaurant.address == "1 New Rd"

def test_update_saves_the_change(service, repository):
    service.update_restaurant("1", RestaurantUpdate(name="Pizza Palace Downtown"))

    saved = repository.save_restaurants.call_args.args[0]
    assert saved[0].name == "Pizza Palace Downtown"
    assert saved[1].name == "Burger Barn"

def test_update_unknown_restaurant_is_rejected(service, repository):
    with pytest.raises(RestaurantNotFoundError):
        service.update_restaurant("does-not-exist", RestaurantUpdate(name="New Name"))

    repository.save_restaurants.assert_not_called()

def test_update_into_duplicate_of_another_restaurant_is_rejected(service, repository):
    with pytest.raises(DuplicateRestaurantError):
        service.update_restaurant("1", RestaurantUpdate(name="Burger Barn", address="456 Oak St"))

    repository.save_restaurants.assert_not_called()

def test_update_with_its_own_name_and_address_is_allowed(service):
    restaurant = service.update_restaurant("1", RestaurantUpdate(name="Pizza Palace", address="123 Main St"))

    assert restaurant.name == "Pizza Palace"


# menu_items_by_id (used by the cart)

def test_menu_items_by_id_finds_items_in_nested_sections():

    def item(item_id):
        return MenuItem(id=item_id, name=item_id, suitableForDiet=[], offers=Offer(price="1.00", priceCurrency="CAD", availability="https://schema.org/InStock"))

    nested = MenuSection(id="drinks", name="Drinks", hasMenuItem=item("tea"))
    top = MenuSection(id="main", name="Main", hasMenuItem=[item("burger")], hasMenuSection=[nested])
    repository = MagicMock(spec=RestaurantRepository)
    repository.get_all_restaurants.return_value = [
        Restaurant(id="r1", name="A", address="1 St", telephone="+1-250-555-0100", openingHours="Mo-Su 09:00-17:00", hasMenu=Menu(hasMenuSection=top)),
        Restaurant(id="r2", name="B", address="2 St", telephone="+1-250-555-0100", openingHours="Mo-Su 09:00-17:00"),
    ]

    menu_items = RestaurantService(repository).menu_items_by_id()

    assert set(menu_items) == {"burger", "tea"}
    assert menu_items["tea"][0] == "r1"


# Regression: parallel saves used to overwrite each other (40 parallel creates kept only 7)

def run_in_parallel(action, count):
    with ThreadPoolExecutor(max_workers=count) as executor:
        list(executor.map(action, range(count)))  # list() re-raises any error from a thread


def test_parallel_restaurant_creates_are_all_saved(tmp_path):
    file_path = tmp_path / "restaurants.json"
    RestaurantRepository(file_path).save_restaurants([])

    def create(number):
        service = RestaurantService(RestaurantRepository(file_path))  # new service per call, like separate requests
        service.create_restaurant(RestaurantCreate(name=f"Diner {number}", address="1 Main St", telephone="+1-250-555-0100", openingHours="Mo-Su 09:00-17:00"), owner_id="owner")

    run_in_parallel(create, 20)

    assert len(RestaurantRepository(file_path).get_all_restaurants()) == 20


def test_parallel_menu_item_adds_are_all_saved(tmp_path):
    file_path = tmp_path / "restaurants.json"
    RestaurantRepository(file_path).save_restaurants([Restaurant(id="r1", name="Diner", address="1 Main St", telephone="+1-250-555-0100", openingHours="Mo-Su 09:00-17:00")])

    def add(number):
        service = RestaurantService(RestaurantRepository(file_path))
        service.add_menu_item("r1", MenuItemCreate(name=f"Item {number}", suitableForDiet=[], offers=Offer(price="1.00", priceCurrency="CAD", availability="https://schema.org/InStock")))

    run_in_parallel(add, 20)

    menu = RestaurantRepository(file_path).get_restaurant_by_id("r1").hasMenu
    assert len(menu.hasMenuSection[0].hasMenuItem) == 20
