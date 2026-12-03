from ..core.exceptions import OrderAccessDeniedError
from ..repositories.order_repository import OrderRepository
from ..schemas.customer import Customer, CustomerRole
from ..schemas.order import Order
from .restaurant_service import RestaurantService


class OrderService:
    def __init__(
        self,
        repository: OrderRepository,
        restaurant_service: RestaurantService,
    ) -> None:
        self.repository = repository
        self.restaurant_service = restaurant_service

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

    def _can_access_order(self, order: Order, current_customer: Customer) -> bool:
        if order.customerId == current_customer.id or current_customer.role == CustomerRole.ADMIN:
            return True

        if current_customer.role != CustomerRole.OWNER:
            return False

        restaurant = self.restaurant_service.get_restaurant_by_id(order.restaurantId)
        return restaurant is not None and restaurant.ownerId == current_customer.id
