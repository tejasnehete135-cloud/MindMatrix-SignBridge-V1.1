import csv

import numpy as np
import pytest

pytest.importorskip("onnx")
pytest.importorskip("onnxruntime")
pytest.importorskip("sklearn")
try:
    __import__("torch")
except ImportError as exc:
    pytest.skip(
        f"PyTorch unavailable in this environment: {exc}", allow_module_level=True
    )

from core.labels import VOCABULARY
from ml.augment import augment_landmarks
from ml.data_loader import load_samples, split_by_person_or_session
from ml.evaluate import evaluate
from ml.export_onnx import export_checkpoint
from ml.train_static import train

HEADER = [
    "label",
    "person_id",
    "handedness",
    "session_id",
    "timestamp",
    *[f"{axis}{index}" for index in range(21) for axis in ("x", "y", "z")],
]


def write_fixture(directory):
    directory.mkdir(parents=True, exist_ok=True)
    for person in range(3):
        path = directory / f"session-{person}.csv"
        with path.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.writer(handle)
            writer.writerow(HEADER)
            for class_index, label in enumerate(VOCABULARY):
                for sample in range(3):
                    points = np.zeros((21, 3), dtype=np.float32)
                    points[9] = (1.0, 0.0, 0.0)
                    points[4] = (
                        0.1 + class_index * 0.03 + sample * 0.001,
                        0.2 + person * 0.01,
                        0.03,
                    )
                    writer.writerow(
                        [
                            label,
                            f"person-{person:02d}",
                            "Right",
                            f"session-{person}",
                            "2026-01-01T00:00:00+00:00",
                            *points.reshape(-1).tolist(),
                        ]
                    )


def test_loader_augmentation_split_train_evaluate_onnx(tmp_path):
    source = tmp_path / "synthetic-tests-only"
    write_fixture(source)
    data = load_samples(directory=source, report=lambda _: None)
    assert data.features.shape == (90, 63)
    assert data.counts == {label: 9 for label in VOCABULARY}

    augmented_x, augmented_y = augment_landmarks(
        data.features[:4],
        data.labels[:4],
        copies=2,
        seed=7,
    )
    assert augmented_x.shape == (12, 63)
    np.testing.assert_array_equal(augmented_y, np.tile(data.labels[:4], 3))

    train_idx, test_idx, optimistic = split_by_person_or_session(
        data,
        test_size=0.34,
        seed=42,
        report=lambda _: None,
    )
    train_people = {data.person_ids[index] for index in train_idx}
    test_people = {data.person_ids[index] for index in test_idx}
    assert train_people.isdisjoint(test_people)
    assert not optimistic

    checkpoint_path = tmp_path / "artifacts" / "fixture.pt"
    train(source, checkpoint_path, epochs=2, patience=1)
    report_dir = tmp_path / "reports"
    metrics = evaluate(checkpoint_path, source, report_dir)
    assert 0.0 <= metrics["accuracy"] <= 1.0
    assert (report_dir / "confusion_matrix.png").is_file()
    model_card = export_checkpoint(
        checkpoint_path,
        tmp_path / "models",
        allow_small=True,
        metrics_path=report_dir / "metrics.json",
    )
    assert model_card["status"] == "NOT FOR USE"
    assert model_card["output_spec"]["shape"] == ["batch", 10]
    assert (tmp_path / "models" / "static_model.onnx").is_file()
