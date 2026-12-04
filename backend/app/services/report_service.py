from collections import defaultdict, Counter
from decimal import Decimal
from ..repositories.order_repository import OrderRepository
from ..schemas.report import RestaurantRevenue, TopMenuItem, OrderStatusCount


class ReportService:
    def __init__(self, order_repository: OrderRepository) -> None:
        self.order_repository = order_repository