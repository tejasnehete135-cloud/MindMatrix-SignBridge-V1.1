import csv
import json
from pathlib import Path

import pytest

from backend.db.database import Database
from backend.db.repositories import model_registry_repo
from backend.ml.training.export_loader import load_phase9_export


def write_synthetic_export(directory):
    directory = Path(directory)
    directory.mkdir(parents=True)
    labels = ["Hello", "No"]
    splits = {
        "train.csv": [
            ("Hello", "session-1", 1.0),
            ("Hello", "session-1", 1.1),
            ("No", "session-2", 0.5),
            ("No", "session-2", 0.6),
        ],
        "validation.csv": [
            ("Hello", "session-3", 0.9),
            ("No", "session-4", 0.7),
        ],
        "test.csv": [
            ("Hello", "session-5", 0.8),
            ("No", "session-6", 0.8),
        ],
    }
    header = [
        "label",
        "person_id",
        "handedness",
        "session_id",
        "timestamp",
        *[f"{axis}{index}" for index in range(21) for axis in ("x", "y", "z")],
    ]
    for filename, rows in splits.items():
        with (directory / filename).open(
            "w",
            newline="",
            encoding="utf-8",
        ) as handle:
            writer = csv.writer(handle)
            writer.writerow(header)
            for label, session_id, value in rows:
                features = [0.0] * 63
                features[27] = value
                if label == "Hello":
                    features[3:6] = [0.2, 0.1, 0.0]
                else:
                    features[6:9] = [0.2, 0.1, 0.0]
                writer.writerow(
                    [label, "", "Right", session_id, "synthetic", *features]
                )
    (directory / "labels.json").write_text(
        json.dumps(labels),
        encoding="utf-8",
    )
    (directory / "quality_report.json").write_text(
        json.dumps({"duplicateWarnings": 0}),
        encoding="utf-8",
    )
    (directory / "README.md").write_text(
        "Synthetic test export.\n",
        encoding="utf-8",
    )
    import hashlib

    names = (
        "train.csv",
        "validation.csv",
        "test.csv",
        "labels.json",
        "quality_report.json",
        "README.md",
    )
    checksums = {}
    overall = hashlib.sha256()
    for name in names:
        digest = hashlib.sha256((directory / name).read_bytes()).hexdigest()
        checksums[name] = digest
        overall.update(name.encode("utf-8"))
        overall.update(digest.encode("ascii"))
    metadata = {
        "datasetId": "synthetic",
        "datasetVersion": "v1",
        "featureSchemaVersion": "phase8-63-v1",
        "checksum": overall.hexdigest(),
        "fileChecksums": checksums,
        "sampleCount": 8,
    }
    (directory / "dataset_metadata.json").write_text(
        json.dumps(metadata),
        encoding="utf-8",
    )
    return directory


def test_phase9_export_loader_and_split_integrity(tmp_path):
    export = write_synthetic_export(tmp_path / "export")
    loaded = load_phase9_export(export)
    assert loaded.labels == ["Hello", "No"]
    assert len(loaded.train_features) == 4
    assert len(loaded.validation_features) == 2
    assert len(loaded.test_features) == 2
    assert len(set(loaded.train_session_ids) & set(loaded.validation_session_ids)) == 0


def test_export_checksum_mismatch_is_rejected(tmp_path):
    export = write_synthetic_export(tmp_path / "export")
    (export / "test.csv").write_text("tampered", encoding="utf-8")
    with pytest.raises(ValueError, match="checksum"):
        load_phase9_export(export)


def test_model_registry_round_trip(tmp_path):
    db = Database(tmp_path / "registry.db")
    run_id, run_uuid = model_registry_repo.create_run(
        db,
        "v1",
        "checksum",
        42,
    )
    model_version_id, model_uuid = model_registry_repo.register_model_version(
        db,
        run_id,
        "model-v1",
        "v1",
        "checksum",
        ["Hello", "No"],
        "phase8-63-v1",
        {"architecture": "63-128-64-2"},
        {"accuracy": 0.75, "macro_f1": 0.75},
        str(tmp_path / "static_model.onnx"),
    )
    assert run_uuid
    assert model_uuid
    assert model_registry_repo.set_active_model(db, model_version_id)
    active = model_registry_repo.get_active_model(db)
    assert active["id"] == model_version_id
    assert model_registry_repo.get_model_metrics(db, model_version_id)["metrics"]


def test_dry_run_training_and_onnx_parity(tmp_path):
    pytest.importorskip("torch")
    pytest.importorskip("onnxruntime")
    export = write_synthetic_export(tmp_path / "export")
    output = tmp_path / "trained"
    from backend.ml.training.train import train_export

    result = train_export(
        export,
        output,
        epochs=2,
        batch_size=2,
        patience=2,
        seed=42,
        allow_small=True,
    )
    assert Path(result["checkpoint_path"]).is_file()

    from backend.ml.training.onnx_export import export_onnx

    exported = export_onnx(
        result["checkpoint_path"],
        export,
        output / "onnx",
        tolerance=1e-4,
        evaluate_test=True,
    )
    assert exported["onnx_file_size_bytes"] > 0
    assert exported["onnx_max_absolute_error"] <= 1e-4
    assert exported["metrics"]["test_sample_count"] == 2
