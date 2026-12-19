import csv

import numpy as np
import pytest

pytest.importorskip("sklearn")

from core.labels import VOCABULARY
from ml.augment import augment_landmarks
from ml.data_loader import load_samples, split_by_person_or_session

HEADER = [
    "label",
    "person_id",
    "handedness",
    "session_id",
    "timestamp",
    *[f"{axis}{index}" for index in range(21) for axis in ("x", "y", "z")],
]


def test_loader_augmentation_and_person_split(tmp_path):
    features_dir = tmp_path / "synthetic-tests-only"
    features_dir.mkdir()
    for person in range(3):
        with (features_dir / f"session-{person}.csv").open(
            "w", newline="", encoding="utf-8"
        ) as handle:
            writer = csv.writer(handle)
            writer.writerow(HEADER)
            for label_index, label in enumerate(VOCABULARY):
                points = np.zeros((21, 3), dtype=np.float32)
                points[9] = (1, 0, 0)
                points[4] = (label_index / 20, person / 20, 0.1)
                for sample in range(2):
                    writer.writerow(
                        [
                            label,
                            f"person-{person}",
                            "Right",
                            f"session-{person}",
                            "fixture",
                            *points.reshape(-1).tolist(),
                        ]
                    )

    data = load_samples(directory=features_dir, report=lambda _: None)
    assert data.features.shape == (60, 63)
    augmented, labels = augment_landmarks(
        data.features[:3],
        data.labels[:3],
        copies=2,
        seed=42,
    )
    assert augmented.shape == (9, 63)
    np.testing.assert_array_equal(labels, np.tile(data.labels[:3], 3))

    train_idx, test_idx, _ = split_by_person_or_session(
        data,
        test_size=0.34,
        seed=42,
        report=lambda _: None,
    )
    train_people = {data.person_ids[index] for index in train_idx}
    test_people = {data.person_ids[index] for index in test_idx}
    assert train_people.isdisjoint(test_people)
