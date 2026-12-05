from ..repositories.driver_repository import DriverRepository
from ..repositories.order_repository import OrderRepository
from ..repositories.delivery_repository import DeliveryRepository
from ..schemas.customer import Customer, CustomerRole
from ..schemas.driver import Driver
from ..core.exceptions import OrderAccessDeniedError


class DriverService:
    def __init__(self, repository: DriverRepository, order_repository: OrderRepository, delivery_repository: DeliveryRepository) -> None:
        self.repository = repository
        self.order_repository = order_repository
        self.delivery_repository = delivery_repository

    def get_driver_by_id(self, driver_id: str, current_customer: Customer) -> Driver | None:
        if current_customer.role not in (CustomerRole.OWNER, CustomerRole.ADMIN):
            order_ids = {order.id for order in self.order_repository.get_orders_by_customer(current_customer.id)}
            
            if not any(delivery.driverId == driver_id and delivery.orderId in order_ids for delivery in self.delivery_repository.get_all_deliveries()):
                raise OrderAccessDeniedError("Not authorized to view this driver")
        
        return self.repository.get_driver_by_id(driver_id)
