from pathlib import Path

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from ..repositories.cart_repository import CartRepository
from ..services.cart_service import CartService

from ..core.security import SECRET_KEY, ALGORITHM
from ..repositories.customer_repository import CustomerRepository
from ..repositories.restaurant_repository import RestaurantRepository
from ..schemas.customer import Customer, CustomerRole
from ..services.checkout_service import CheckoutService
from ..repositories.order_repository import OrderRepository
from ..services.customer_service import CustomerService
from ..services.restaurant_service import RestaurantService
from ..services.order_service import OrderService
from ..services.delivery_service import DeliveryService
from ..services.driver_service import DriverService
from ..repositories.delivery_repository import DeliveryRepository
from ..repositories.driver_repository import DriverRepository
from ..services.report_service import ReportService


def get_data_dir() -> Path:
    data_dir = Path(__file__).resolve().parents[2] / "data"

    if not data_dir.exists():
        data_dir.mkdir()

    return data_dir

def get_restaurant_service() -> RestaurantService:
    restaurant_repository = RestaurantRepository(get_data_dir() / "restaurants.json")
    return RestaurantService(restaurant_repository)


def get_customer_service() -> CustomerService:
    customer_repository = CustomerRepository(get_data_dir() / "customers.json")
    return CustomerService(customer_repository, get_restaurant_service())




bearer_scheme = HTTPBearer(auto_error=True)
optional_bearer_scheme = HTTPBearer(auto_error=False)

def get_cart_service() -> CartService:
    cart_repository = CartRepository(get_data_dir() / "carts.json")
    return CartService(cart_repository, get_restaurant_service())

def get_current_customer(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
    customer_service: CustomerService = Depends(get_customer_service),
) -> Customer:
    return _authenticate_customer(credentials, customer_service)


def get_optional_authenticated_customer(
    credentials: HTTPAuthorizationCredentials | None = Depends(optional_bearer_scheme),
    customer_service: CustomerService = Depends(get_customer_service),
) -> Customer | None:
    if credentials is None:
        return None

    return _authenticate_customer(credentials, customer_service)


def _authenticate_customer(
    credentials: HTTPAuthorizationCredentials,
    customer_service: CustomerService,
) -> Customer:
    try:
        payload = jwt.decode(credentials.credentials, SECRET_KEY, algorithms=[ALGORITHM])
        customer_id = payload.get("sub")
        token_version = payload.get("ver")
        if not isinstance(customer_id, str) or type(token_version) is not int:
            raise HTTPException(status_code=401, detail="Not authenticated")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Not authenticated")

    customer = customer_service.get_active_customer(customer_id)
    if customer is None or customer.tokenVersion != token_version:
        raise HTTPException(status_code=401, detail="Not authenticated")

    return customer


def require_owner(
    current_customer: Customer = Depends(get_current_customer),
) -> Customer:
    if current_customer.role != CustomerRole.OWNER:
        raise HTTPException(status_code=403, detail="Owner role required")

    return current_customer


def require_owner_or_admin(
    current_customer: Customer = Depends(get_current_customer),
) -> Customer:
    if current_customer.role not in (CustomerRole.OWNER, CustomerRole.ADMIN):
        raise HTTPException(status_code=403, detail="Owner or admin role required")

    return current_customer

def require_admin(current_customer: Customer = Depends(get_current_customer)) -> Customer:
    if current_customer.role != CustomerRole.ADMIN:
        raise HTTPException(status_code=403, detail="Admin role required",)

    return current_customer


def require_restaurant_owner(
    restaurant_id: str,
    current_customer: Customer = Depends(get_current_customer),
    restaurant_service: RestaurantService = Depends(get_restaurant_service),
) -> Customer:
    if current_customer.role == CustomerRole.ADMIN:
        return current_customer

    if current_customer.role != CustomerRole.OWNER:
        raise HTTPException(status_code=403, detail="Owner role required")

    restaurant = restaurant_service.get_restaurant_by_id(restaurant_id)
    if restaurant is None:
        raise HTTPException(status_code=404, detail="Restaurant not found")
    if restaurant.ownerId != current_customer.id:
        raise HTTPException(status_code=403, detail="Only the restaurant owner can manage this restaurant")

    return current_customer


def get_checkout_service() -> CheckoutService:
    cart_repository = CartRepository(get_data_dir() / "carts.json")
    order_repository = OrderRepository(get_data_dir() / "orders.json")
    restaurant_service = get_restaurant_service()
    return CheckoutService(cart_repository=cart_repository, order_repository=order_repository,restaurant_service=restaurant_service,)


def get_order_repository() -> OrderRepository:
    return OrderRepository(get_data_dir() / "orders.json")


def get_delivery_repository() -> DeliveryRepository:
    return DeliveryRepository(get_data_dir() / "deliveries.json")


def get_order_service(
    order_repository: OrderRepository = Depends(get_order_repository),
    restaurant_service: RestaurantService = Depends(get_restaurant_service),
    delivery_repository: DeliveryRepository = Depends(get_delivery_repository),
) -> OrderService:
    return OrderService(order_repository, restaurant_service, delivery_repository)


def get_driver_repository() -> DriverRepository:
    return DriverRepository(get_data_dir() / "drivers.json")


def get_driver_service(
    driver_repository: DriverRepository = Depends(get_driver_repository),
    order_repository: OrderRepository = Depends(get_order_repository),
    delivery_repository: DeliveryRepository = Depends(get_delivery_repository),
) -> DriverService:
    return DriverService(driver_repository, order_repository, delivery_repository)


def get_delivery_service(
    delivery_repository: DeliveryRepository = Depends(get_delivery_repository),
    order_repository: OrderRepository = Depends(get_order_repository),
    driver_repository: DriverRepository = Depends(get_driver_repository),
    restaurant_service: RestaurantService = Depends(get_restaurant_service),
) -> DeliveryService:
    return DeliveryService(delivery_repository, order_repository, driver_repository, restaurant_service)

def get_report_service(order_repository: OrderRepository = Depends(get_order_repository)) -> ReportService:
    return ReportService(order_repository)
