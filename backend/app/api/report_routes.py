from fastapi import APIRouter, Depends
from ..core.dependencies import get_report_service, require_admin
from ..schemas.report import RestaurantRevenue, TopMenuItem, OrderStatusCount
from ..services.report_service import ReportService


report_router = APIRouter(prefix="/reports", tags=["Reports"],dependencies=[Depends(require_admin)])


@report_router.get("/revenue", response_model=list[RestaurantRevenue], summary="Get revenue grouped by restaurant")

def get_revenue(service: ReportService = Depends(get_report_service)):
    return service.revenue_by_restaurant()


@report_router.get("/top-items", response_model=list[TopMenuItem], summary="Get most-ordered menu items")
def get_top_items(service: ReportService = Depends(get_report_service)):
    return service.most_ordered_items()


@report_router.get("/order-counts", response_model=list[OrderStatusCount], summary="Get order counts grouped by status")
def get_order_counts(service: ReportService = Depends(get_report_service)):
    return service.orders_by_status()