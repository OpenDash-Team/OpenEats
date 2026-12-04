from pathlib import Path

from .json_repository import JsonRepository
from ..schemas.driver import Driver


class DriverRepository(JsonRepository[Driver]):
    def __init__(self, drivers_file_path: Path) -> None:
        super().__init__(drivers_file_path, Driver)

    def get_all_drivers(self) -> list[Driver]:
        return self._load_all()

    def get_driver_by_id(self, driver_id: str) -> Driver | None:
        return next((driver for driver in self.get_all_drivers() if driver.id == driver_id), None)
