from decimal import Decimal
import pytest
from backend.app.repositories.order_repository import OrderRepository
from backend.app.schemas.order import Order, OrderItem
from backend.app.services.report_service import ReportService

def make_order(
    restaurant_id,
    restaurant_name,
    item_id,
    item_name,
    quantity,
    unit_price,
    status="delivered",
    currency="USD",
):
    price = Decimal(unit_price)
    total = price * quantity

    return Order(
        customerId="customer001",
        restaurantId=restaurant_id,
        restaurantName=restaurant_name,
        cartId=f"cart-{item_id}-{quantity}",
        items=[
            OrderItem(
                menuItemId=item_id,
                name=item_name,
                quantity=quantity,
                unitPrice=price,
                lineTotal=total,
            )
        ],
        currency=currency,
        subtotal=total,
        total=total,
        deliveryAddress="123 Main Street",
        status=status,
    )

@pytest.fixture
def report_setup(tmp_path):
    repository = OrderRepository(
        tmp_path / "orders.json"
    )

    orders = [
        make_order(
            "r1", "Starbucks",
            "i1", "Latte",
            2, "5.00",
        ),
        make_order(
            "r1", "Starbucks",
            "i1", "Latte",
            3, "5.00",
        ),
        make_order(
            "r2", "Subway",
            "i2", "Sandwich",
            2, "9.00",
        ),
        make_order(
            "r1", "Starbucks",
            "i3", "Frappuccino",
            4, "6.00",
            status="cancelled",
        ),
        make_order(
            "r2", "Subway",
            "i2", "Sandwich",
            1, "9.00",
            status="preparing",
        ),
    ]

    repository.save_orders(orders)
    service = ReportService(repository)
    return service, repository

def test_revenue_only_includes_delivered_orders(report_setup):
    service, _ = report_setup
    results = service.revenue_by_restaurant()
    revenue = {report.restaurantId: report.revenue for report in results}
    names = {report.restaurantId: report.restaurantName for report in results}

    assert names == {"r1": "Starbucks", "r2": "Subway"}
    assert revenue == {"r1": Decimal("25.00"), "r2": Decimal("18.00")}

def test_top_items_by_quantity(report_setup):
    service, _ = report_setup
    results = service.most_ordered_items()
    assert len(results) == 2
    assert results[0].menuItemId == "i1"
    assert results[0].quantity == 5
    assert results[1].menuItemId == "i2"
    assert results[1].quantity == 2

def test_order_counts_by_status(report_setup):
    service, _ = report_setup
    results = service.orders_by_status()
    counts = {report.status: report.count
        for report in results
    }

    assert counts["delivered"] == 3
    assert counts["cancelled"] == 1
    assert counts["preparing"] == 1
    assert sum(counts.values()) == 5

def test_empty_reports(tmp_path):
    repository = OrderRepository(tmp_path / "orders.json")
    repository.save_orders([])
    service = ReportService(repository)

    assert service.revenue_by_restaurant() == []
    assert service.most_ordered_items() == []
    assert all(report.count == 0 for report in service.orders_by_status())

def test_top_items_tie_breaking(tmp_path):
    repository = OrderRepository(tmp_path / "orders.json")

    repository.save_orders([
        make_order(
            "r1", "Restaurant",
            "item-b", "Burger",
            2, "5.00",
        ),
        make_order(
            "r1", "Restaurant",
            "item-a", "Latte",
            2, "5.00",
        ),
    ])

    service = ReportService(repository)
    results = service.most_ordered_items()
    assert [item.menuItemId for item in results] == ["item-a", "item-b"]

def test_revenue_keeps_currencies_separate(tmp_path):
    repository = OrderRepository(tmp_path / "orders.json")

    repository.save_orders([
        make_order(
            "r1", "Restaurant",
            "i1", "Latte",
            2, "5.00",
            currency="USD",
        ),
        make_order(
            "r1", "Restaurant",
            "i2", "Tea",
            3, "5.00",
            currency="CAD",
        ),
    ])

    service = ReportService(repository)
    results = service.revenue_by_restaurant()
    totals = {report.currency: report.revenue for report in results }

    assert totals == {"USD": Decimal("10.00"), "CAD": Decimal("15.00")}

def test_reports_do_not_modify_orders(report_setup):
    service, repository = report_setup
    before = repository.file_path.read_bytes()
    service.revenue_by_restaurant()
    service.most_ordered_items()
    service.orders_by_status()
    after = repository.file_path.read_bytes()
    assert before == after

def test_revenue_groups_renamed_restaurant_by_id(tmp_path):
    repository = OrderRepository(
        tmp_path / "orders.json"
    )

    repository.save_orders([
        make_order(
            "r1", "Original Cafe",
            "i1", "Latte",
            2, "5.00",
        ),
        make_order(
            "r1", "Renamed Cafe",
            "i1", "Latte",
            3, "5.00",
        ),
    ])

    service = ReportService(repository)
    results = service.revenue_by_restaurant()

    assert len(results) == 1
    assert results[0].restaurantId == "r1"
    assert results[0].revenue == Decimal("25.00")
    assert results[0].restaurantName == "Renamed Cafe"
