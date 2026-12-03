from pathlib import Path

from .json_repository import JsonRepository
from ..schemas.delivery import Delivery


class DeliveryRepository(JsonRepository[Delivery]):
    def __init__(self, deliveries_file_path: Path) -> None:
        super().__init__(deliveries_file_path, Delivery)

    def get_all_deliveries(self) -> list[Delivery]:
        return self._load_all()

    def save_deliveries(self, deliveries: list[Delivery]) -> None:
        self._save_all(deliveries)

    def get_delivery_by_id(self, delivery_id: str) -> Delivery | None:
        return next((delivery for delivery in self.get_all_deliveries() if delivery.id == delivery_id), None)

    def get_deliveries_by_order(self, order_id: str) -> list[Delivery]:
        return [delivery for delivery in self.get_all_deliveries() if delivery.orderId == order_id]
