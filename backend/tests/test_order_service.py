from decimal import Decimal

import pytest

from backend.app.core.exceptions import InvalidOrderStateError, OrderAccessDeniedError, RestaurantNotFoundError
from backend.app.repositories.order_repository import OrderRepository
from backend.app.repositories.delivery_repository import DeliveryRepository
from backend.app.repositories.restaurant_repository import RestaurantRepository
from backend.app.schemas.customer import Customer, CustomerRole
from backend.app.schemas.delivery import Delivery, DeliveryStatus
from backend.app.schemas.order import Order, OrderItem, OrderStatus
from backend.app.schemas.restaurant import Restaurant
from backend.app.services.order_service import OrderService
from backend.app.services.restaurant_service import RestaurantService


def make_customer(customer_id: str, role: CustomerRole) -> Customer:
    return Customer(
        id=customer_id,
        name=customer_id,
        email=f"{customer_id}@example.com",
        hashedPassword="hash",
        role=role,
    )


def make_order(status: OrderStatus = OrderStatus.PLACED) -> Order:
    return Order(
        id="order123",
        customerId="customer123",
        restaurantId="restaurant123",
        cartId="cart123",
        items=[
            OrderItem(
                menuItemId="item123",
                name="Meal",
                quantity=1,
                unitPrice=Decimal("10.00"),
                lineTotal=Decimal("10.00"),
            )
        ],
        currency="CAD",
        subtotal=Decimal("10.00"),
        total=Decimal("10.00"),
        deliveryAddress="123 Main Street",
        status=status,
    )


@pytest.fixture
def order_setup(tmp_path):
    order_repository = OrderRepository(tmp_path / "orders.json")
    order_repository.save_orders([make_order()])
    delivery_repository = DeliveryRepository(tmp_path / "deliveries.json")
    delivery_repository.save_deliveries([])
    restaurant_repository = RestaurantRepository(tmp_path / "restaurants.json")
    restaurant_repository.save_restaurants(
        [
            Restaurant(
                id="restaurant123",
                ownerId="owner123",
                name="Test Restaurant",
                address="123 Main Street",
                telephone="1234567890",
                openingHours="Mo-Fr 09:00-17:00",
            )
        ]
    )
    service = OrderService(
        order_repository, RestaurantService(restaurant_repository), delivery_repository
    )
    return service, order_repository, delivery_repository


def test_get_orders_by_restaurant_checks_access_and_filters_orders(order_setup):
    service, repository, _ = order_setup
    other_order = make_order(OrderStatus.DELIVERED).model_copy(update={"id": "other", "restaurantId": "other-restaurant"})
    repository.save_orders([make_order(), other_order])

    for user in (make_customer("owner123", CustomerRole.OWNER), make_customer("admin", CustomerRole.ADMIN)):
        assert [order.id for order in service.get_orders_by_restaurant("restaurant123", user)] == ["order123"]

    for user in (make_customer("other", CustomerRole.OWNER), make_customer("customer123", CustomerRole.CUSTOMER)):
        with pytest.raises(OrderAccessDeniedError):
            service.get_orders_by_restaurant("restaurant123", user)

    with pytest.raises(RestaurantNotFoundError):
        service.get_orders_by_restaurant("missing", make_customer("admin", CustomerRole.ADMIN))


def test_owner_advances_order_only_through_allowed_states(order_setup):
    service, repository, _ = order_setup
    owner = make_customer("owner123", CustomerRole.OWNER)

    preparing = service.update_status("order123", OrderStatus.PREPARING, owner)
    ready = service.update_status("order123", OrderStatus.READY_FOR_DELIVERY, owner)

    assert preparing.status == OrderStatus.PREPARING
    assert ready.status == OrderStatus.READY_FOR_DELIVERY
    persisted = repository.get_order_by_id("order123")
    assert [entry.status for entry in persisted.statusHistory] == [
        OrderStatus.PREPARING,
        OrderStatus.READY_FOR_DELIVERY,
    ]
    assert persisted.statusHistory[-1].actorId == owner.id


def test_invalid_transition_and_non_owner_progress_are_rejected(order_setup):
    service, repository, _ = order_setup

    with pytest.raises(InvalidOrderStateError):
        service.update_status(
            "order123",
            OrderStatus.READY_FOR_DELIVERY,
            make_customer("owner123", CustomerRole.OWNER),
        )
    with pytest.raises(OrderAccessDeniedError):
        service.update_status(
            "order123",
            OrderStatus.PREPARING,
            make_customer("customer123", CustomerRole.CUSTOMER),
        )

    assert repository.get_order_by_id("order123").status == OrderStatus.PLACED


def test_customer_can_cancel_pending_order_and_history_is_retained(order_setup):
    service, repository, _ = order_setup
    customer = make_customer("customer123", CustomerRole.CUSTOMER)

    cancelled = service.cancel_order("order123", customer)
    persisted = repository.get_order_by_id("order123")

    assert cancelled.status == OrderStatus.CANCELLED
    assert persisted.cancelledAt is not None
    assert persisted.items[0].name == "Meal"
    assert persisted.statusHistory[-1].actorId == customer.id


def test_owner_requires_reason_and_can_cancel_nonterminal_order(order_setup):
    service, repository, _ = order_setup
    owner = make_customer("owner123", CustomerRole.OWNER)
    service.update_status("order123", OrderStatus.PREPARING, owner)

    with pytest.raises(InvalidOrderStateError, match="reason is required"):
        service.cancel_order("order123", owner)

    cancelled = service.cancel_order("order123", owner, "Unable to fulfill")

    assert cancelled.status == OrderStatus.CANCELLED
    assert repository.get_order_by_id("order123").statusHistory[-1].reason == (
        "Unable to fulfill"
    )


@pytest.mark.parametrize("delivery_status", [DeliveryStatus.PENDING, DeliveryStatus.ASSIGNED])
def test_owner_cancelling_order_cancels_pending_or_assigned_delivery(
    order_setup, delivery_status
):
    service, order_repository, delivery_repository = order_setup
    owner = make_customer("owner123", CustomerRole.OWNER)
    order_repository.save_orders([make_order(OrderStatus.READY_FOR_DELIVERY)])
    delivery_repository.save_deliveries(
        [
            Delivery(
                id="delivery123",
                orderId="order123",
                restaurantId="restaurant123",
                status=delivery_status,
            )
        ]
    )

    cancelled = service.cancel_order("order123", owner, "Unable to fulfill")

    assert cancelled.status == OrderStatus.CANCELLED
    assert delivery_repository.get_delivery_by_id("delivery123").status == DeliveryStatus.CANCELLED


def test_owner_cannot_cancel_order_after_delivery_pickup(order_setup):
    service, order_repository, delivery_repository = order_setup
    owner = make_customer("owner123", CustomerRole.OWNER)
    order_repository.save_orders([make_order(OrderStatus.OUT_FOR_DELIVERY)])
    delivery_repository.save_deliveries(
        [
            Delivery(
                id="delivery123",
                orderId="order123",
                restaurantId="restaurant123",
                status=DeliveryStatus.PICKED_UP,
            )
        ]
    )

    with pytest.raises(InvalidOrderStateError, match="cannot be cancelled"):
        service.cancel_order("order123", owner, "Unable to fulfill")

    assert order_repository.get_order_by_id("order123").status == OrderStatus.OUT_FOR_DELIVERY
    assert delivery_repository.get_delivery_by_id("delivery123").status == DeliveryStatus.PICKED_UP


def test_customer_cannot_cancel_after_order_is_preparing(order_setup):
    service, _, _ = order_setup
    owner = make_customer("owner123", CustomerRole.OWNER)
    service.update_status("order123", OrderStatus.PREPARING, owner)

    with pytest.raises(InvalidOrderStateError, match="only cancel orders while"):
        service.cancel_order("order123", make_customer("customer123", CustomerRole.CUSTOMER))
