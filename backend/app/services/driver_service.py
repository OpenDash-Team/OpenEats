from ..repositories.driver_repository import DriverRepository
from ..schemas.driver import Driver


class DriverService:
    def __init__(self, repository: DriverRepository) -> None:
        self.repository = repository

    def get_driver_by_id(self, driver_id: str) -> Driver | None:
        return self.repository.get_driver_by_id(driver_id)
