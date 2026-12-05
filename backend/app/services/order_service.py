from ..core.exceptions import (
    InvalidOrderStateError,
    OrderAccessDeniedError,
    OrderNotFoundError,
    RestaurantNotFoundError,
)
from ..repositories.delivery_repository import DeliveryRepository
from ..repositories.order_repository import OrderRepository
from ..schemas.customer import Customer, CustomerRole
from ..schemas.delivery import DeliveryStatus
from ..schemas.order import Order, OrderStatus
from .restaurant_service import RestaurantService


NEXT_STATUS_BY_CURRENT_STATUS: dict[OrderStatus, OrderStatus] = {
    OrderStatus.PLACED: OrderStatus.PREPARING,
    OrderStatus.PREPARING: OrderStatus.READY_FOR_DELIVERY,
}


class OrderService:
    def __init__(
        self,
        repository: OrderRepository,
        restaurant_service: RestaurantService,
        delivery_repository: DeliveryRepository,
    ) -> None:
        self.repository = repository
        self.restaurant_service = restaurant_service
        self.delivery_repository = delivery_repository

    def get_order_by_id(self, order_id: str, current_customer: Customer) -> Order | None:
        order = self.repository.get_order_by_id(order_id)
        if order is not None and not self._can_access_order(order, current_customer):
            raise OrderAccessDeniedError("Not authorized to access this order")
        return order

    def get_orders_by_customer(
        self,
        customer_id: str,
        current_customer: Customer,
    ) -> list[Order]:
        if current_customer.role == CustomerRole.ADMIN:
            return self.repository.get_orders_by_customer(customer_id)

        if (
            current_customer.id != customer_id
            and current_customer.role != CustomerRole.OWNER
        ):
            raise OrderAccessDeniedError("Not authorized to access these orders")

        orders = self.repository.get_orders_by_customer(customer_id)
        if current_customer.id == customer_id:
            return orders

        owned_restaurant_ids = {
            restaurant.id
            for restaurant in self.restaurant_service.get_restaurants_by_owner(
                current_customer.id
            )
        }
        return [order for order in orders if order.restaurantId in owned_restaurant_ids]

    def get_orders_by_restaurant(self, restaurant_id: str, current_customer: Customer) -> list[Order]:
        restaurant = self.restaurant_service.get_restaurant_by_id(restaurant_id)
        if restaurant is None:
            raise RestaurantNotFoundError(f"Restaurant with id '{restaurant_id}' is not found")
        if current_customer.role != CustomerRole.ADMIN and (
            current_customer.role != CustomerRole.OWNER or restaurant.ownerId != current_customer.id
        ):
            raise OrderAccessDeniedError("Only the restaurant's owner or an admin can view its orders")
        return self.repository.get_orders_by_restaurant(restaurant_id)

    def update_status(
        self,
        order_id: str,
        new_status: OrderStatus,
        current_customer: Customer,
    ) -> Order:
        with self.repository.lock():
            orders = self.repository.get_all_orders()
            order = self._find_order(orders, order_id)
            self._check_can_manage(order, current_customer)

            expected_status = NEXT_STATUS_BY_CURRENT_STATUS.get(order.status)
            if expected_status != new_status:
                raise InvalidOrderStateError(
                    f"An order in {order.status} cannot transition to {new_status}"
                )

            order.record_status_change(
                new_status,
                actor_id=current_customer.id,
                actor_role=current_customer.role,
            )
            self.repository.save_orders(orders)
        return order

    def cancel_order(
        self,
        order_id: str,
        current_customer: Customer,
        reason: str | None = None,
    ) -> Order:
        with self.delivery_repository.lock(), self.repository.lock():
            orders = self.repository.get_all_orders()
            order = self._find_order(orders, order_id)
            all_deliveries = self.delivery_repository.get_all_deliveries()
            deliveries = [
                delivery
                for delivery in all_deliveries
                if delivery.orderId == order_id
            ]
            is_manager = current_customer.role in (
                CustomerRole.OWNER,
                CustomerRole.ADMIN,
            )
            if is_manager:
                self._check_can_manage(order, current_customer)
                if reason is None:
                    raise InvalidOrderStateError(
                        "A cancellation reason is required for restaurant/admin cancellations"
                    )
                if order.status not in (
                    OrderStatus.PLACED,
                    OrderStatus.PREPARING,
                    OrderStatus.READY_FOR_DELIVERY,
                ):
                    raise InvalidOrderStateError(
                        f"An order in {order.status} cannot be cancelled"
                    )
            elif order.customerId != current_customer.id:
                raise OrderAccessDeniedError("Not authorized to cancel this order")
            elif order.status != OrderStatus.PLACED:
                raise InvalidOrderStateError(
                    "Customers can only cancel orders while they are placed"
                )

            if order.status in (OrderStatus.DELIVERED, OrderStatus.CANCELLED):
                raise InvalidOrderStateError(
                    f"An order in {order.status} cannot be cancelled"
                )

            active_deliveries = [
                delivery
                for delivery in deliveries
                if delivery.status
                in (
                    DeliveryStatus.PENDING,
                    DeliveryStatus.ASSIGNED,
                    DeliveryStatus.PICKED_UP,
                )
            ]
            if any(
                delivery.status == DeliveryStatus.PICKED_UP
                for delivery in active_deliveries
            ):
                raise InvalidOrderStateError(
                    "An order with a picked-up delivery cannot be cancelled"
                )
            if any(
                delivery.status == DeliveryStatus.PENDING
                or delivery.status == DeliveryStatus.ASSIGNED
                for delivery in active_deliveries
            ):
                for delivery in active_deliveries:
                    delivery.status = DeliveryStatus.CANCELLED
                self.delivery_repository.save_deliveries(all_deliveries)

            order.record_status_change(
                OrderStatus.CANCELLED,
                actor_id=current_customer.id,
                actor_role=current_customer.role,
                reason=reason,
            )
            self.repository.save_orders(orders)
        return order

    def _can_access_order(self, order: Order, current_customer: Customer) -> bool:
        if order.customerId == current_customer.id or current_customer.role == CustomerRole.ADMIN:
            return True

        if current_customer.role != CustomerRole.OWNER:
            return False

        restaurant = self.restaurant_service.get_restaurant_by_id(order.restaurantId)
        return restaurant is not None and restaurant.ownerId == current_customer.id

    def _check_can_manage(self, order: Order, current_customer: Customer) -> None:
        if current_customer.role == CustomerRole.ADMIN:
            return

        restaurant = self.restaurant_service.get_restaurant_by_id(order.restaurantId)
        if (
            current_customer.role != CustomerRole.OWNER
            or restaurant is None
            or restaurant.ownerId != current_customer.id
        ):
            raise OrderAccessDeniedError(
                "Only the restaurant's owner or an admin can manage this order"
            )

    def _find_order(self, orders: list[Order], order_id: str) -> Order:
        order = next((item for item in orders if item.id == order_id), None)
        if order is None:
            raise OrderNotFoundError(f"Order with id '{order_id}' is not found")
        return order
