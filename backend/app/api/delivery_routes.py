from fastapi import APIRouter, Depends, FastAPI, HTTPException

from ..core.dependencies import get_current_customer, get_delivery_service, require_owner_or_admin
from ..core.exceptions import (
    DeliveryNotFoundError,
    DriverNotFoundError,
    InvalidDeliveryStateError,
    OrderAccessDeniedError,
    OrderNotFoundError,
)
from ..schemas.customer import Customer
from ..schemas.delivery import Delivery, DeliveryCreate, DeliveryProgress, DriverAssign
from ..schemas.driver import Driver
from ..schemas.error import ErrorResponse
from ..services.delivery_service import DeliveryService

NOT_SIGNED_IN = {401: {"model": ErrorResponse, "description": "Not signed in"}}
NOT_ALLOWED = {403: {"model": ErrorResponse, "description": "Not the restaurant's owner or an admin"}}


def raise_http_error(error: Exception):
    if isinstance(error, OrderAccessDeniedError):
        raise HTTPException(status_code=403, detail=str(error))
    if isinstance(error, (OrderNotFoundError, DeliveryNotFoundError, DriverNotFoundError)):
        raise HTTPException(status_code=404, detail=str(error))
    raise HTTPException(status_code=409, detail=str(error))


DELIVERY_ERRORS = (OrderAccessDeniedError, OrderNotFoundError, DeliveryNotFoundError, DriverNotFoundError, InvalidDeliveryStateError)


def create_delivery_routes(api: FastAPI | APIRouter):
    @api.get(
        "/drivers",
        response_model=list[Driver],
        summary="List drivers that can be assigned",
        responses={**NOT_SIGNED_IN, 403: {"model": ErrorResponse, "description": "Owner or admin role required"}},
    )
    def list_drivers(
        _: Customer = Depends(require_owner_or_admin),
        delivery_service: DeliveryService = Depends(get_delivery_service),
    ):
        return delivery_service.get_drivers()

    @api.post(
        "/deliveries",
        response_model=Delivery,
        status_code=201,
        summary="Create a delivery for a ready order",
        responses={
            **NOT_SIGNED_IN, **NOT_ALLOWED,
            404: {"model": ErrorResponse, "description": "Order or driver not found"},
            409: {"model": ErrorResponse, "description": "The order isn't ready, or already has an active delivery"},
        },
    )
    def create_delivery(
        request: DeliveryCreate,
        current_customer: Customer = Depends(get_current_customer),
        delivery_service: DeliveryService = Depends(get_delivery_service),
    ):
        """A driver can be assigned now or later. Without one the delivery stays pending."""
        try:
            return delivery_service.create_delivery(request, current_customer)
        except DELIVERY_ERRORS as e:
            raise_http_error(e)

    @api.get(
        "/deliveries/{delivery_id}",
        response_model=Delivery,
        summary="Get a delivery",
        responses={**NOT_SIGNED_IN, **NOT_ALLOWED, 404: {"model": ErrorResponse, "description": "Delivery not found"}},
    )
    def get_delivery(
        delivery_id: str,
        current_customer: Customer = Depends(get_current_customer),
        delivery_service: DeliveryService = Depends(get_delivery_service),
    ):
        """The order's customer, the restaurant's owner and admins can see it."""
        try:
            return delivery_service.get_delivery(delivery_id, current_customer)
        except DELIVERY_ERRORS as e:
            raise_http_error(e)

    @api.get(
        "/orders/{order_id}/delivery",
        response_model=Delivery,
        summary="Get the delivery of an order",
        responses={**NOT_SIGNED_IN, **NOT_ALLOWED, 404: {"model": ErrorResponse, "description": "Order not found or no delivery yet"}},
    )
    def get_order_delivery(
        order_id: str,
        current_customer: Customer = Depends(get_current_customer),
        delivery_service: DeliveryService = Depends(get_delivery_service),
    ):
        try:
            return delivery_service.get_delivery_for_order(order_id, current_customer)
        except DELIVERY_ERRORS as e:
            raise_http_error(e)

    @api.patch(
        "/deliveries/{delivery_id}/driver",
        response_model=Delivery,
        summary="Assign a driver",
        responses={
            **NOT_SIGNED_IN, **NOT_ALLOWED,
            404: {"model": ErrorResponse, "description": "Delivery or driver not found"},
            409: {"model": ErrorResponse, "description": "The delivery was already picked up"},
        },
    )
    def assign_driver(
        delivery_id: str,
        request: DriverAssign,
        current_customer: Customer = Depends(get_current_customer),
        delivery_service: DeliveryService = Depends(get_delivery_service),
    ):
        try:
            return delivery_service.assign_driver(delivery_id, request.driverId, current_customer)
        except DELIVERY_ERRORS as e:
            raise_http_error(e)

    @api.patch(
        "/deliveries/{delivery_id}/status",
        response_model=Delivery,
        summary="Update delivery progress",
        responses={
            **NOT_SIGNED_IN, **NOT_ALLOWED,
            404: {"model": ErrorResponse, "description": "Delivery not found"},
            409: {"model": ErrorResponse, "description": "Step not allowed: no driver, skipped step, or wrong order status"},
        },
    )
    def update_delivery_progress(
        delivery_id: str,
        request: DeliveryProgress,
        current_customer: Customer = Depends(get_current_customer),
        delivery_service: DeliveryService = Depends(get_delivery_service),
    ):
        """picked_up puts the order out for delivery (needs a driver), delivered completes the order."""
        try:
            return delivery_service.update_progress(delivery_id, request.status, current_customer)
        except DELIVERY_ERRORS as e:
            raise_http_error(e)
