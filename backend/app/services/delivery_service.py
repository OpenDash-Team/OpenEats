from ..core.exceptions import (
    DeliveryNotFoundError,
    DriverNotFoundError,
    InvalidDeliveryStateError,
    OrderAccessDeniedError,
    OrderNotFoundError,
)
from ..repositories.delivery_repository import DeliveryRepository
from ..repositories.driver_repository import DriverRepository
from ..repositories.order_repository import OrderRepository
from ..schemas.customer import Customer, CustomerRole
from ..schemas.delivery import Delivery, DeliveryCreate, DeliveryStatus
from ..schemas.driver import Driver
from ..schemas.order import Order, OrderStatus
from .restaurant_service import RestaurantService

# Locks are always taken deliveries first, then orders, so two requests can't wait on each other.

# Progress step -> (delivery status it must come from, order status before, order status after)
PROGRESS_STEPS = {
    DeliveryStatus.PICKED_UP: (DeliveryStatus.ASSIGNED, OrderStatus.READY_FOR_DELIVERY, OrderStatus.OUT_FOR_DELIVERY),
    DeliveryStatus.DELIVERED: (DeliveryStatus.PICKED_UP, OrderStatus.OUT_FOR_DELIVERY, OrderStatus.DELIVERED),
}


class DeliveryService:
    def __init__(
        self,
        delivery_repository: DeliveryRepository,
        order_repository: OrderRepository,
        driver_repository: DriverRepository,
        restaurant_service: RestaurantService,
    ):
        self.delivery_repository = delivery_repository
        self.order_repository = order_repository
        self.driver_repository = driver_repository
        self.restaurant_service = restaurant_service

    def get_drivers(self) -> list[Driver]:
        return self.driver_repository.get_all_drivers()

    def create_delivery(self, request: DeliveryCreate, current_customer: Customer) -> Delivery:
        with self.delivery_repository.lock(), self.order_repository.lock():
            order = self._find_order(self.order_repository.get_all_orders(), request.orderId)
            self._check_can_manage(order, current_customer)

            if order.status != OrderStatus.READY_FOR_DELIVERY:
                raise InvalidDeliveryStateError(f"Only ready for delivery orders can be delivered, this order is {order.status}")

            deliveries = self.delivery_repository.get_all_deliveries()
            if any(
                d.orderId == order.id
                and d.status not in (DeliveryStatus.DELIVERED, DeliveryStatus.CANCELLED)
                for d in deliveries
            ):
                raise InvalidDeliveryStateError("This order already has an active delivery")

            delivery = Delivery(orderId=order.id, restaurantId=order.restaurantId)
            if request.driverId is not None:
                self._find_driver(request.driverId)
                delivery.driverId = request.driverId
                delivery.status = DeliveryStatus.ASSIGNED

            deliveries.append(delivery)
            self.delivery_repository.save_deliveries(deliveries)

        return delivery

    def get_delivery(self, delivery_id: str, current_customer: Customer) -> Delivery:
        delivery = self.delivery_repository.get_delivery_by_id(delivery_id)
        if delivery is None:
            raise DeliveryNotFoundError(f"Delivery with id '{delivery_id}' is not found")

        self._check_can_view(self._find_order(self.order_repository.get_all_orders(), delivery.orderId), current_customer)
        return delivery

    def get_delivery_for_order(self, order_id: str, current_customer: Customer) -> Delivery:
        self._check_can_view(self._find_order(self.order_repository.get_all_orders(), order_id), current_customer)

        deliveries = self.delivery_repository.get_deliveries_by_order(order_id)
        if not deliveries:
            raise DeliveryNotFoundError(f"Order '{order_id}' has no delivery yet")
        return deliveries[-1]

    def assign_driver(self, delivery_id: str, driver_id: str, current_customer: Customer) -> Delivery:
        with self.delivery_repository.lock():
            deliveries = self.delivery_repository.get_all_deliveries()
            delivery = self._find_delivery(deliveries, delivery_id)
            self._check_can_manage(self._find_order(self.order_repository.get_all_orders(), delivery.orderId), current_customer)

            if delivery.status not in (DeliveryStatus.PENDING, DeliveryStatus.ASSIGNED):
                raise InvalidDeliveryStateError("The driver can't be changed after pickup")
            self._find_driver(driver_id)

            delivery.driverId = driver_id
            delivery.status = DeliveryStatus.ASSIGNED
            self.delivery_repository.save_deliveries(deliveries)

        return delivery

    def update_progress(self, delivery_id: str, new_status: DeliveryStatus, current_customer: Customer) -> Delivery:
        if new_status not in PROGRESS_STEPS:
            raise InvalidDeliveryStateError("Delivery progress can only be set to picked_up or delivered")
        required_status, order_before, order_after = PROGRESS_STEPS[new_status]

        with self.delivery_repository.lock(), self.order_repository.lock():
            deliveries = self.delivery_repository.get_all_deliveries()
            delivery = self._find_delivery(deliveries, delivery_id)
            orders = self.order_repository.get_all_orders()
            order = self._find_order(orders, delivery.orderId)
            self._check_can_manage(order, current_customer)

            if new_status == DeliveryStatus.PICKED_UP and delivery.driverId is None:
                raise InvalidDeliveryStateError("A driver must be assigned before the order goes out for delivery")
            if delivery.status != required_status:
                raise InvalidDeliveryStateError(f"A {delivery.status} delivery can't become {new_status}")
            if order.status not in (order_before, order_after):
                raise InvalidDeliveryStateError(f"The order is {order.status}, expected {order_before}")

            # Save the order first. If saving the delivery then fails, retrying the same step
            # finds the order already updated and just finishes the delivery.
            if order.status != order_after:
                order.record_status_change(
                    order_after,
                    actor_id=current_customer.id,
                    actor_role=current_customer.role,
                )
                self.order_repository.save_orders(orders)

            delivery.status = new_status
            self.delivery_repository.save_deliveries(deliveries)

        return delivery

    def _check_can_manage(self, order: Order, current_customer: Customer) -> None:
        if current_customer.role == CustomerRole.ADMIN:
            return

        restaurant = self.restaurant_service.get_restaurant_by_id(order.restaurantId)
        if current_customer.role != CustomerRole.OWNER or restaurant is None or restaurant.ownerId != current_customer.id:
            raise OrderAccessDeniedError("Only the restaurant's owner or an admin can manage its deliveries")

    def _check_can_view(self, order: Order, current_customer: Customer) -> None:
        # The customer who placed the order can follow its delivery
        if order.customerId != current_customer.id:
            self._check_can_manage(order, current_customer)

    def _find_order(self, orders: list[Order], order_id: str) -> Order:
        order = next((o for o in orders if o.id == order_id), None)
        if order is None:
            raise OrderNotFoundError(f"Order with id '{order_id}' is not found")
        return order

    def _find_delivery(self, deliveries: list[Delivery], delivery_id: str) -> Delivery:
        delivery = next((d for d in deliveries if d.id == delivery_id), None)
        if delivery is None:
            raise DeliveryNotFoundError(f"Delivery with id '{delivery_id}' is not found")
        return delivery

    def _find_driver(self, driver_id: str) -> Driver:
        driver = self.driver_repository.get_driver_by_id(driver_id)
        if driver is None:
            raise DriverNotFoundError(f"Driver with id '{driver_id}' is not found")
        return driver
