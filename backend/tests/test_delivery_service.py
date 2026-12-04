import time
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from unittest.mock import patch

import pytest

from backend.app.core.exceptions import (
    DeliveryNotFoundError,
    DriverNotFoundError,
    InvalidDeliveryStateError,
    OrderAccessDeniedError,
)
from backend.app.repositories.delivery_repository import DeliveryRepository
from backend.app.repositories.driver_repository import DriverRepository
from backend.app.repositories.order_repository import OrderRepository
from backend.app.repositories.restaurant_repository import RestaurantRepository
from backend.app.schemas.customer import Customer, CustomerRole
from backend.app.schemas.delivery import DeliveryCreate, DeliveryStatus
from backend.app.schemas.driver import Driver
from backend.app.schemas.order import Order, OrderItem, OrderStatus
from backend.app.schemas.restaurant import Restaurant
from backend.app.services.delivery_service import DeliveryService
from backend.app.services.restaurant_service import RestaurantService


def person(person_id, role=CustomerRole.CUSTOMER):
    return Customer(id=person_id, name=person_id, email=f"{person_id}@example.com", hashedPassword="hash", role=role)


OWNER = person("owner", CustomerRole.OWNER)
OTHER_OWNER = person("other-owner", CustomerRole.OWNER)
ADMIN = person("admin", CustomerRole.ADMIN)
CUSTOMER = person("customer")


def order(order_id, status=OrderStatus.READY_FOR_DELIVERY):
    item = OrderItem(menuItemId="latte", name="Latte", quantity=1, unitPrice=Decimal("5.00"), lineTotal=Decimal("5.00"))
    return Order(id=order_id, customerId="customer", restaurantId="cafe", cartId=f"cart-{order_id}", items=[item],
                 currency="CAD", subtotal=Decimal("5.00"), total=Decimal("5.00"), deliveryAddress="1 Main St", status=status)


@pytest.fixture
def repos(tmp_path):
    RestaurantRepository(tmp_path / "restaurants.json").save_restaurants([
        Restaurant(id="cafe", ownerId="owner", name="Cafe", address="1 Main St", telephone="+1-250-555-0100", openingHours="Mo-Su 09:00-17:00"),
    ])
    OrderRepository(tmp_path / "orders.json").save_orders([order("ready"), order("placed", OrderStatus.PLACED)])
    DriverRepository(tmp_path / "drivers.json")._save_all([Driver(id="dana", name="Dana", telephone="+1-250-555-0161")])
    DeliveryRepository(tmp_path / "deliveries.json").save_deliveries([])
    return tmp_path


@pytest.fixture
def service(repos):
    return DeliveryService(
        DeliveryRepository(repos / "deliveries.json"),
        OrderRepository(repos / "orders.json"),
        DriverRepository(repos / "drivers.json"),
        RestaurantService(RestaurantRepository(repos / "restaurants.json")),
    )


def order_status(repos, order_id):
    return OrderRepository(repos / "orders.json").get_order_by_id(order_id).status


# create

def test_create_delivery_for_ready_order(service):
    delivery = service.create_delivery(DeliveryCreate(orderId="ready"), OWNER)

    assert delivery.status == DeliveryStatus.PENDING
    assert delivery.restaurantId == "cafe"


def test_create_with_driver_assigns_it(service):
    delivery = service.create_delivery(DeliveryCreate(orderId="ready", driverId="dana"), OWNER)

    assert delivery.status == DeliveryStatus.ASSIGNED
    assert delivery.driverId == "dana"


def test_only_ready_orders_get_a_delivery(service):
    with pytest.raises(InvalidDeliveryStateError, match="ready"):
        service.create_delivery(DeliveryCreate(orderId="placed"), OWNER)


def test_order_can_only_have_one_active_delivery(service):
    service.create_delivery(DeliveryCreate(orderId="ready"), OWNER)

    with pytest.raises(InvalidDeliveryStateError, match="active delivery"):
        service.create_delivery(DeliveryCreate(orderId="ready"), OWNER)


def test_unknown_driver_is_rejected_and_nothing_is_saved(service, repos):
    with pytest.raises(DriverNotFoundError):
        service.create_delivery(DeliveryCreate(orderId="ready", driverId="nobody"), OWNER)

    assert DeliveryRepository(repos / "deliveries.json").get_all_deliveries() == []


# who can manage and view

def test_only_this_restaurants_owner_or_an_admin_can_manage(service):
    with pytest.raises(OrderAccessDeniedError):
        service.create_delivery(DeliveryCreate(orderId="ready"), OTHER_OWNER)
    with pytest.raises(OrderAccessDeniedError):
        service.create_delivery(DeliveryCreate(orderId="ready"), CUSTOMER)

    assert service.create_delivery(DeliveryCreate(orderId="ready"), ADMIN).orderId == "ready"


def test_customer_can_follow_their_orders_delivery(service):
    delivery = service.create_delivery(DeliveryCreate(orderId="ready"), OWNER)

    assert service.get_delivery_for_order("ready", CUSTOMER).id == delivery.id
    with pytest.raises(OrderAccessDeniedError):
        service.get_delivery(delivery.id, person("someone-else"))


def test_order_without_delivery_has_none(service):
    with pytest.raises(DeliveryNotFoundError):
        service.get_delivery_for_order("ready", OWNER)


# progress

def test_full_delivery_keeps_the_order_in_step(service, repos):
    delivery = service.create_delivery(DeliveryCreate(orderId="ready"), OWNER)
    service.assign_driver(delivery.id, "dana", OWNER)

    service.update_progress(delivery.id, DeliveryStatus.PICKED_UP, OWNER)
    assert order_status(repos, "ready") == OrderStatus.OUT_FOR_DELIVERY

    delivered = service.update_progress(delivery.id, DeliveryStatus.DELIVERED, OWNER)
    assert delivered.status == DeliveryStatus.DELIVERED
    assert order_status(repos, "ready") == OrderStatus.DELIVERED
    completed_order = OrderRepository(repos / "orders.json").get_order_by_id("ready")
    assert completed_order.completedAt is not None
    assert [entry.status for entry in completed_order.statusHistory] == [
        OrderStatus.OUT_FOR_DELIVERY,
        OrderStatus.DELIVERED,
    ]


def test_driver_is_required_before_pickup(service, repos):
    delivery = service.create_delivery(DeliveryCreate(orderId="ready"), OWNER)

    with pytest.raises(InvalidDeliveryStateError, match="driver must be assigned"):
        service.update_progress(delivery.id, DeliveryStatus.PICKED_UP, OWNER)

    assert order_status(repos, "ready") == OrderStatus.READY_FOR_DELIVERY


def test_steps_cant_be_skipped(service, repos):
    delivery = service.create_delivery(DeliveryCreate(orderId="ready", driverId="dana"), OWNER)

    with pytest.raises(InvalidDeliveryStateError):
        service.update_progress(delivery.id, DeliveryStatus.DELIVERED, OWNER)

    assert order_status(repos, "ready") == OrderStatus.READY_FOR_DELIVERY


@pytest.mark.parametrize("status", [DeliveryStatus.PENDING, DeliveryStatus.ASSIGNED])
def test_progress_only_accepts_picked_up_or_delivered(service, status):
    delivery = service.create_delivery(DeliveryCreate(orderId="ready", driverId="dana"), OWNER)

    with pytest.raises(InvalidDeliveryStateError):
        service.update_progress(delivery.id, status, OWNER)


def test_driver_cant_change_after_pickup(service):
    delivery = service.create_delivery(DeliveryCreate(orderId="ready", driverId="dana"), OWNER)
    service.update_progress(delivery.id, DeliveryStatus.PICKED_UP, OWNER)

    with pytest.raises(InvalidDeliveryStateError, match="after pickup"):
        service.assign_driver(delivery.id, "dana", OWNER)


# persistence failure

def test_failed_delivery_save_can_be_retried_without_contradictory_state(service, repos):
    delivery = service.create_delivery(DeliveryCreate(orderId="ready", driverId="dana"), OWNER)

    # The order is saved, then saving the delivery fails
    with patch.object(DeliveryRepository, "save_deliveries", side_effect=OSError("disk full")):
        with pytest.raises(OSError):
            service.update_progress(delivery.id, DeliveryStatus.PICKED_UP, OWNER)
    assert order_status(repos, "ready") == OrderStatus.OUT_FOR_DELIVERY

    # Retrying the same step finishes the delivery instead of being stuck
    retried = service.update_progress(delivery.id, DeliveryStatus.PICKED_UP, OWNER)
    assert retried.status == DeliveryStatus.PICKED_UP
    assert order_status(repos, "ready") == OrderStatus.OUT_FOR_DELIVERY


def test_retrying_delivered_after_a_failed_save_finishes_the_delivery(service, repos):
    delivery = service.create_delivery(DeliveryCreate(orderId="ready", driverId="dana"), OWNER)
    service.update_progress(delivery.id, DeliveryStatus.PICKED_UP, OWNER)

    with patch.object(DeliveryRepository, "save_deliveries", side_effect=OSError("disk full")):
        with pytest.raises(OSError):
            service.update_progress(delivery.id, DeliveryStatus.DELIVERED, OWNER)

    assert service.update_progress(delivery.id, DeliveryStatus.DELIVERED, OWNER).status == DeliveryStatus.DELIVERED
    assert order_status(repos, "ready") == OrderStatus.DELIVERED


def test_progress_is_rejected_if_the_order_changed_underneath(service, repos):
    delivery = service.create_delivery(DeliveryCreate(orderId="ready", driverId="dana"), OWNER)
    orders = OrderRepository(repos / "orders.json")
    all_orders = orders.get_all_orders()
    all_orders[0].status = OrderStatus.CANCELLED
    orders.save_orders(all_orders)

    with pytest.raises(InvalidDeliveryStateError, match="cancelled"):
        service.update_progress(delivery.id, DeliveryStatus.PICKED_UP, OWNER)

    assert order_status(repos, "ready") == OrderStatus.CANCELLED


def test_another_owner_cant_assign_or_progress(service):
    delivery = service.create_delivery(DeliveryCreate(orderId="ready", driverId="dana"), OWNER)

    with pytest.raises(OrderAccessDeniedError):
        service.assign_driver(delivery.id, "dana", OTHER_OWNER)
    with pytest.raises(OrderAccessDeniedError):
        service.update_progress(delivery.id, DeliveryStatus.PICKED_UP, CUSTOMER)


def test_parallel_creates_for_one_order_make_only_one_delivery(repos):
    real_get_all = DeliveryRepository.get_all_deliveries

    def slow_get_all(self):
        time.sleep(0.01)  # widen the gap between checking for an active delivery and saving
        return real_get_all(self)

    def create(_):
        # a new service per call, like separate requests
        service = DeliveryService(DeliveryRepository(repos / "deliveries.json"), OrderRepository(repos / "orders.json"),
                                  DriverRepository(repos / "drivers.json"), RestaurantService(RestaurantRepository(repos / "restaurants.json")))
        try:
            service.create_delivery(DeliveryCreate(orderId="ready"), OWNER)
            return "created"
        except InvalidDeliveryStateError:
            return "rejected"

    with patch.object(DeliveryRepository, "get_all_deliveries", slow_get_all):
        with ThreadPoolExecutor(max_workers=10) as executor:
            results = list(executor.map(create, range(10)))

    assert results.count("created") == 1
    assert len(DeliveryRepository(repos / "deliveries.json").get_all_deliveries()) == 1
