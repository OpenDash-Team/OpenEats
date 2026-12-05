import json
from pathlib import Path

import pytest

from backend.app.demo_data import merge_demo_data

SAMPLE_DIR = Path(__file__).resolve().parents[1] / "sample-data"


def test_add_demo_data_preserves_existing_records_and_does_not_duplicate(tmp_path):
    existing_customer = {"id": "other", "name": "Other", "email": "other@example.com", "hashedPassword": "hash"}
    (tmp_path / "customers.json").write_text(json.dumps([existing_customer]))

    merge_demo_data(tmp_path, SAMPLE_DIR)
    first = {path.name: json.loads(path.read_text()) for path in tmp_path.iterdir()}
    merge_demo_data(tmp_path, SAMPLE_DIR)
    second = {path.name: json.loads(path.read_text()) for path in tmp_path.iterdir()}

    assert first == second
    assert all(first["customers.json"][0][key] == value for key, value in existing_customer.items())
    assert len(first["customers.json"]) == 4
    assert set(first) == {"customers.json", "restaurants.json", "drivers.json"}


def test_records_are_matched_by_id_only(tmp_path):
    customers = tmp_path / "customers.json"
    customers.write_text(json.dumps([{"id": "other", "name": "Other", "email": "OWNER@openeats.com", "hashedPassword": "hash"}]))

    merge_demo_data(tmp_path, SAMPLE_DIR)

    ids = {item["id"] for item in json.loads(customers.read_text())}
    assert "other" in ids
    assert "demoOwner000000000001" in ids


def test_invalid_existing_data_is_not_overwritten(tmp_path):
    restaurants = tmp_path / "restaurants.json"
    restaurants.write_text("not json")

    with pytest.raises(json.JSONDecodeError):
        merge_demo_data(tmp_path, SAMPLE_DIR)

    assert restaurants.read_text() == "not json"
    assert list(tmp_path.iterdir()) == [restaurants]
