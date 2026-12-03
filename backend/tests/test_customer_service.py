from concurrent.futures import ThreadPoolExecutor
from unittest.mock import MagicMock

import pytest

from backend.app.core.exceptions import CustomerDeactivatedError, CustomerNotFoundError, DuplicateEmailError, InvalidCredentialsError
from backend.app.core.security import hash_password, verify_password
from backend.app.repositories.customer_repository import CustomerRepository
from backend.app.repositories.restaurant_repository import RestaurantRepository
from backend.app.schemas.customer import Customer, CustomerRole
from backend.app.schemas.customer_request import CustomerCreate, CustomerUpdate
from backend.app.schemas.login_request import LoginRequest
from backend.app.services.customer_service import CustomerService
from backend.app.services.restaurant_service import RestaurantService
from backend.app.schemas.restaurant import Restaurant


def make_service(*customers):
    # MagicMock (not Mock) so `with repository.lock():` works
    repository = MagicMock(spec=CustomerRepository)
    repository.get_all_customers.return_value = list(customers)
    repository.get_customer_by_id.side_effect = lambda customer_id: next((c for c in customers if c.id == customer_id), None)
    repository.get_customer_by_email.side_effect = lambda email: next(
        (c for c in customers if c.email.lower() == email.lower()),
        None,
    )
    return CustomerService(repository, MagicMock(spec=RestaurantService)), repository


def existing(**changes):
    data = {"id": "c1", "name": "Alex", "email": "alex@example.com", "hashedPassword": "hash"}
    return Customer(**{**data, **changes})


# register

def test_register_saves_customer_with_hashed_password():
    service, repository = make_service()

    customer = service.register_customer(CustomerCreate(name="Jordan", email="jordan@example.com", password="password123"))

    assert customer.hashedPassword != "password123"
    assert verify_password("password123", customer.hashedPassword)
    assert customer.role is CustomerRole.CUSTOMER
    assert customer.isActive is True
    repository.save_customers.assert_called_once_with([customer])


def test_register_rejects_email_already_used_with_different_case():
    service, repository = make_service(existing())

    with pytest.raises(DuplicateEmailError):
        service.register_customer(CustomerCreate(name="Other", email="ALEX@example.com", password="password123"))

    repository.save_customers.assert_not_called()


def test_register_rejects_email_of_deactivated_account():
    service, _ = make_service(existing(isActive=False))

    with pytest.raises(DuplicateEmailError):
        service.register_customer(CustomerCreate(name="Other", email="alex@example.com", password="password123"))


# get

def test_get_active_customer_returns_none_when_id_is_unknown():
    service, _ = make_service()

    assert service.get_active_customer("missing") is None


def test_get_active_customer_returns_none_for_deactivated_account():
    service, _ = make_service(existing(isActive=False))

    assert service.get_active_customer("c1") is None


# login

def test_login_verifies_password_against_stored_hash():
    customer = existing(hashedPassword=hash_password("password123"))
    service, _ = make_service(customer)

    assert service.login_customer(LoginRequest(email="alex@example.com", password="password123")) is customer


def test_login_rejects_wrong_password():
    customer = existing(hashedPassword=hash_password("password123"))
    service, _ = make_service(customer)

    with pytest.raises(InvalidCredentialsError):
        service.login_customer(LoginRequest(email="alex@example.com", password="wrong-password"))


def test_login_rejects_unknown_email():
    service, _ = make_service()

    with pytest.raises(InvalidCredentialsError):
        service.login_customer(LoginRequest(email="missing@example.com", password="password123"))


def test_login_rejects_deactivated_account_with_correct_password():
    customer = existing(hashedPassword=hash_password("password123"), isActive=False)
    service, _ = make_service(customer)

    with pytest.raises(CustomerDeactivatedError):
        service.login_customer(LoginRequest(email="alex@example.com", password="password123"))


# update

def test_update_changes_only_sent_fields():
    service, repository = make_service(existing(telephone="+1-250-555-0100"))

    customer = service.update_customer("c1", CustomerUpdate(address="3333 University Way, Kelowna, BC"))

    assert customer.address == "3333 University Way, Kelowna, BC"
    assert customer.telephone == "+1-250-555-0100"
    assert customer.name == "Alex"
    repository.save_customers.assert_called_once()


def test_update_rejects_email_used_by_another_customer():
    service, repository = make_service(existing(), existing(id="c2", email="taken@example.com"))

    with pytest.raises(DuplicateEmailError):
        service.update_customer("c1", CustomerUpdate(email="taken@example.com"))

    repository.save_customers.assert_not_called()


def test_update_allows_keeping_own_email():
    service, _ = make_service(existing())

    customer = service.update_customer("c1", CustomerUpdate(email="alex@example.com", name="Alex M"))

    assert customer.name == "Alex M"


def test_update_rejects_deactivated_customer():
    service, repository = make_service(existing(isActive=False))

    with pytest.raises(CustomerDeactivatedError):
        service.update_customer("c1", CustomerUpdate(name="New"))

    repository.save_customers.assert_not_called()


# deactivate

def test_deactivate_marks_customer_inactive_and_keeps_them_saved():
    customer = existing()
    service, repository = make_service(customer)

    service.deactivate_customer("c1")

    assert customer.isActive is False
    repository.save_customers.assert_called_once_with([customer])


def test_deactivate_does_not_disable_restaurants_when_customer_save_fails():
    customer = existing()
    service, repository = make_service(customer)
    restaurant_service = MagicMock(spec=RestaurantService)
    repository.save_customers.side_effect = OSError("Customer save failed")
    service = CustomerService(repository, restaurant_service)

    with pytest.raises(OSError, match="Customer save failed"):
        service.deactivate_customer(customer.id)

    restaurant_service.deactivate_owned_restaurants.assert_not_called()


def test_deactivate_unknown_customer_raises():
    service, _ = make_service()

    with pytest.raises(CustomerNotFoundError):
        service.deactivate_customer("missing")


def test_deactivating_owner_disables_only_their_restaurants(tmp_path):
    owner = existing(id="owner-1", role="owner")
    customer_repository = CustomerRepository(tmp_path / "customers.json")
    customer_repository.save_customers([owner])

    restaurant_repository = RestaurantRepository(tmp_path / "restaurants.json")
    restaurant_repository.save_restaurants([
        Restaurant(
            id="owned-restaurant",
            ownerId=owner.id,
            name="Owner Cafe",
            address="1 Main St",
            telephone="+1-250-555-0100",
            openingHours="Mo-Su 09:00-17:00",
        ),
        Restaurant(
            id="other-restaurant",
            ownerId="other-owner",
            name="Other Cafe",
            address="2 Main St",
            telephone="+1-250-555-0200",
            openingHours="Mo-Su 09:00-17:00",
        ),
    ])
    service = CustomerService(customer_repository, RestaurantService(restaurant_repository))

    service.deactivate_customer(owner.id)

    saved_restaurants = restaurant_repository.get_all_restaurants()
    assert customer_repository.get_customer_by_id(owner.id).isActive is False
    assert saved_restaurants[0].isActive is False
    assert saved_restaurants[1].isActive is True


# logout

def test_logout_increments_token_version_and_saves_customer():
    customer = existing(tokenVersion=3)
    service, repository = make_service(customer)

    service.logout_customer("c1")

    assert customer.tokenVersion == 4
    repository.save_customers.assert_called_once_with([customer])


def test_logout_unknown_customer_raises():
    service, repository = make_service(existing())

    with pytest.raises(CustomerNotFoundError):
        service.logout_customer("missing")

    repository.save_customers.assert_not_called()


def test_logout_rejects_deactivated_customer():
    customer = existing(isActive=False)
    service, repository = make_service(customer)

    with pytest.raises(CustomerDeactivatedError):
        service.logout_customer("c1")

    repository.save_customers.assert_not_called()


# Regression: parallel sign-ups used to overwrite each other (found in review)

def register_in_parallel(file_path, emails):
    file_path.write_text("[]")

    def register(email):
        # A new service + repository per call, like separate requests
        service = CustomerService(CustomerRepository(file_path), MagicMock(spec=RestaurantService))
        try:
            service.register_customer(CustomerCreate(name="Parallel", email=email, password="password123"))
            return "ok"
        except DuplicateEmailError:
            return "duplicate"

    # map() re-raises any other error from a thread, so a failure shows the real cause
    with ThreadPoolExecutor(max_workers=len(emails)) as executor:
        results = list(executor.map(register, emails))

    return results, CustomerRepository(file_path).get_all_customers()


def test_parallel_registrations_are_all_saved(tmp_path):
    results, saved = register_in_parallel(tmp_path / "customers.json", [f"user{n}@example.com" for n in range(8)])

    assert results.count("ok") == 8
    assert len(saved) == 8


def test_parallel_registrations_with_same_email_create_only_one_account(tmp_path):
    results, saved = register_in_parallel(tmp_path / "customers.json", ["same@example.com"] * 4)

    assert results.count("ok") == 1
    assert results.count("duplicate") == 3
    assert len(saved) == 1
