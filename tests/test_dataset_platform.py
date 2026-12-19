import csv

from backend.auth.session_store import SessionStore
from backend.dataset.service import DatasetService
from backend.db.database import Database
from core.constants import FEATURE_LEN


def setup_service(tmp_path):
    db = Database(tmp_path / "dataset.db")
    sessions = SessionStore()
    sessions.create(1, False, "admin")
    return DatasetService(db, sessions)


def test_dataset_category_sample_review_quality_and_export(tmp_path, monkeypatch):
    monkeypatch.setenv("SIGNBRIDGE_DATA_DIR", str(tmp_path))
    service = setup_service(tmp_path)

    created = service.create_dataset(
        "isl-static-v1",
        "ISL Static v1",
        "Local test dataset",
    )
    assert created["ok"]
    dataset_id = created["data"]["id"]

    category = service.create_category(
        dataset_id,
        "hello",
        "Hello",
        "Greeting sign",
    )
    assert category["ok"]
    category_id = category["data"]["id"]

    session = service.start_collection(dataset_id, category_id)
    assert session["ok"]

    features = [0.0] * FEATURE_LEN
    features[27] = 1.0
    saved = service.save_sample(
        dataset_id,
        session["data"]["sessionUuid"],
        category_id,
        "Right",
        features,
    )
    assert saved["ok"]
    sample_id = saved["data"]["sample"]["id"]

    duplicate = service.save_sample(
        dataset_id,
        session["data"]["sessionUuid"],
        category_id,
        "Right",
        features,
    )
    assert duplicate["ok"]
    assert duplicate["data"]["isDuplicate"]

    stopped = service.stop_collection(
        dataset_id,
        session["data"]["sessionUuid"],
    )
    assert stopped["ok"]

    approved = service.review_sample(
        sample_id,
        "approved",
        category_id,
        "Approved test",
    )
    assert approved["ok"]
    assert approved["data"]["status"] == "approved"

    quality = service.get_quality(dataset_id)
    assert quality["ok"]
    assert quality["data"]["approvedSamples"] == 1
    assert quality["data"]["duplicateWarnings"] == 1

    exported = service.export_dataset(
        dataset_id,
        train_ratio=70,
        validation_ratio=15,
        test_ratio=15,
        seed=42,
    )
    assert exported["ok"]
    output_dir = exported["data"]["outputDir"]

    from pathlib import Path

    directory = Path(output_dir)
    assert (directory / "dataset_metadata.json").is_file()
    assert (directory / "labels.json").is_file()
    assert (directory / "quality_report.json").is_file()
    assert (directory / "train.csv").is_file()
    assert (directory / "validation.csv").is_file()
    assert (directory / "test.csv").is_file()

    with (directory / "train.csv").open(
        newline="",
        encoding="utf-8",
    ) as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) == 1
    assert len(rows[0]) == 68
    assert len([key for key in rows[0] if key.startswith("x")]) == FEATURE_LEN // 3
    assert rows[0]["label"] == "Hello"
