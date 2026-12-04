"""Add missing demo records without replacing existing application data."""
import json
import os
from pathlib import Path
import tempfile

RELEVANT_FILES = [
    "customers.json", "restaurants.json", "drivers.json"
]


def save_data(path: Path, data: list[dict]) -> None:
    # Replace the file only after the complete JSON has been written.
    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as file:
            temp_path = Path(file.name)
            json.dump(data, file, indent=4, ensure_ascii=False)
            file.write("\n")
        os.replace(temp_path, path)
    finally:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)


def merge_demo_data(data_dir: Path, sample_dir: Path) -> None:
    # path -> data
    changes = {}

    for filename in RELEVANT_FILES:
        path = data_dir / filename
        sample_path = sample_dir / filename

        sample_data = json.loads(sample_path.read_text(encoding="utf-8"))

        if path.exists():
            data = json.loads(path.read_text(encoding="utf-8"))
        else:
            data = []

        for x in sample_data:
            if any(x["id"] == y["id"] for y in data):
                continue
            data.append(x)
            changes[path] = data

    data_dir.mkdir(parents=True, exist_ok=True)

    for path, data in changes.items():
        save_data(path, data)
