"""Add missing demo records without replacing existing application data."""
from pathlib import Path

from .repositories.json_repository import JsonRepository
from .schemas.customer import Customer
from .schemas.restaurant import Restaurant
from .schemas.driver import Driver

DATASETS = [
    ("customers.json", Customer), 
    ("restaurants.json", Restaurant), 
    ("drivers.json", Driver)
]


def merge_demo_data(data_dir: Path, sample_dir: Path) -> None:
    # repository -> data
    changes = {}

    repositories = [
        (JsonRepository(data_dir / filename, model), JsonRepository(sample_dir / filename, model))
        for filename, model in DATASETS
    ]

    for repository, sample_repository in repositories:
        if not sample_repository.file_path.exists():
            raise FileNotFoundError(f"Demo data file not found: {sample_repository.file_path}")

        sample_data = sample_repository._load_all()

        if repository.file_path.exists():
            data = repository._load_all()
        else:
            data = []

        for x in sample_data:
            if any(x.id == y.id for y in data):
                continue
            data.append(x)
            changes[repository] = data

    data_dir.mkdir(parents=True, exist_ok=True)

    for repository, data in changes.items():
        repository._save_all(data)
