from collections import defaultdict, Counter
from decimal import Decimal
from ..repositories.order_repository import OrderRepository
from ..schemas.report import RestaurantRevenue, TopMenuItem, OrderStatusCount
from ..schemas.order import OrderStatus

class ReportService:
    def __init__(self, order_repository: OrderRepository) -> None:
        self.order_repository = order_repository

    def revenue_by_restaurant(self) -> list[RestaurantRevenue]:
        orders = self.order_repository.get_all_orders()
        totals = defaultdict(lambda: Decimal("0.00")) #automatically initializes missing keys
        names = {}

        for order in sorted(orders, key=lambda order: (order.createdAt, order.id)):
            if order.status != OrderStatus.DELIVERED:
                continue

            key = (order.restaurantId, order.currency)
            totals[key] += order.total

            if order.restaurantName: names[order.restaurantId] = order.restaurantName

        results = [
            RestaurantRevenue(
                restaurantId=restaurant_id,
                restaurantName=names.get(restaurant_id),
                currency=currency,
                revenue=revenue,
            )
            for (restaurant_id, currency), revenue
            in totals.items()
        ]

        return sorted(results, key=lambda report: (report.restaurantId, report.currency))

    def most_ordered_items(self) -> list[TopMenuItem]:
        orders = self.order_repository.get_all_orders()
        quantities = Counter()
        names = {}

        for order in sorted(orders, key=lambda order: (order.createdAt, order.id)):
            if order.status != "delivered": continue

            for item in order.items:
                key = (order.restaurantId, item.menuItemId)
                quantities[key] += item.quantity
                names[key] = item.name

        results = [
            TopMenuItem(
                restaurantId=restaurant_id,
                menuItemId=menu_item_id,
                name=names[(restaurant_id, menu_item_id)],
                quantity=quantity,
            ) for (restaurant_id, menu_item_id), quantity in quantities.items()
        ]

        return sorted(results,key=lambda report: (-report.quantity,report.restaurantId, report.menuItemId))

    def orders_by_status(self) -> list[OrderStatusCount]:
        orders = self.order_repository.get_all_orders()
        counts = Counter(order.status for order in orders)

        return [OrderStatusCount(status=status, count=counts[status]) for status in OrderStatus]