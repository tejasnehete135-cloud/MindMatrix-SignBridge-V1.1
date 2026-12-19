import csv
import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from core.constants import FEATURE_LEN, NUM_LANDMARKS
from core.features import normalize_landmarks


@dataclass
class LoadedExport:
    directory: Path
    metadata: dict
    labels: list[str]
    train_features: np.ndarray
    train_labels: np.ndarray
    train_session_ids: list[str]
    validation_features: np.ndarray
    validation_labels: np.ndarray
    validation_session_ids: list[str]
    test_features: np.ndarray
    test_labels: np.ndarray
    test_session_ids: list[str]


def _checksum_file(path):
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify_export_integrity(directory):
    directory = Path(directory)
    metadata_path = directory / "dataset_metadata.json"
    if not metadata_path.is_file():
        raise ValueError("Phase 9 export metadata is missing.")
    try:
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError("Dataset metadata is invalid JSON.") from exc
    if metadata.get("featureSchemaVersion") != "phase8-63-v1":
        raise ValueError("Unsupported feature schema version.")
    stored_checksum = metadata.get("checksum")
    file_checksums = metadata.get("fileChecksums")
    if not isinstance(stored_checksum, str) or not isinstance(file_checksums, dict):
        raise TypeError("Dataset checksum metadata is missing.")
    for name, expected in file_checksums.items():
        path = directory / name
        if not path.is_file():
            raise ValueError(f"Export file is missing: {name}")
        if not isinstance(expected, str) or _checksum_file(path) != expected:
            raise ValueError(f"Export file checksum mismatch: {name}")
    overall = hashlib.sha256()
    for name in (
        "train.csv",
        "validation.csv",
        "test.csv",
        "labels.json",
        "quality_report.json",
        "README.md",
    ):
        expected = file_checksums.get(name)
        if not isinstance(expected, str):
            raise TypeError(f"Export manifest lacks checksum: {name}")
        overall.update(name.encode("utf-8"))
        overall.update(expected.encode("ascii"))
    if overall.hexdigest() != stored_checksum:
        raise ValueError("Dataset manifest checksum mismatch.")
    return metadata


def _read_split(directory, filename, labels):
    path = directory / filename
    if not path.is_file():
        raise ValueError(f"Phase 9 export split is missing: {filename}")
    label_to_index = {label: index for index, label in enumerate(labels)}
    features = []
    label_indexes = []
    session_ids = []
    invalid_rows = 0
    with path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        required = {"label", "handedness", "session_id"}
        if not reader.fieldnames or not required.issubset(set(reader.fieldnames)):
            raise ValueError(f"Invalid CSV schema: {filename}")
        for row in reader:
            try:
                label = row["label"]
                handedness = row["handedness"]
                raw = [
                    float(row[f"{axis}{index}"])
                    for index in range(NUM_LANDMARKS)
                    for axis in ("x", "y", "z")
                ]
                if len(raw) != FEATURE_LEN or label not in label_to_index:
                    raise ValueError("invalid label or feature length")
                if handedness not in {"Left", "Right"}:
                    raise ValueError("invalid handedness")
                normalized = normalize_landmarks(raw, handedness)
                features.append(normalized)
                label_indexes.append(label_to_index[label])
                session_ids.append(row["session_id"])
            except (KeyError, TypeError, ValueError, OverflowError):
                invalid_rows += 1
    if invalid_rows:
        raise ValueError(
            f"{filename} contains {invalid_rows} invalid rows; "
            "rerun dataset validation before training."
        )
    if not features:
        return (
            np.empty((0, FEATURE_LEN), dtype=np.float32),
            np.empty((0,), dtype=np.int64),
            [],
        )
    return (
        np.asarray(features, dtype=np.float32),
        np.asarray(label_indexes, dtype=np.int64),
        session_ids,
    )


def _verify_split_integrity(
    train_features,
    validation_features,
    test_features,
    train_sessions,
    validation_sessions,
    test_sessions,
):
    train_sessions_set = set(train_sessions)
    validation_sessions_set = set(validation_sessions)
    test_sessions_set = set(test_sessions)
    if train_sessions_set & validation_sessions_set:
        raise ValueError("Session leakage detected between train and validation.")
    if train_sessions_set & test_sessions_set:
        raise ValueError("Session leakage detected between train and test.")
    if validation_sessions_set & test_sessions_set:
        raise ValueError("Session leakage detected between validation and test.")

    for features_a, features_b, names in (
        (
            train_features,
            validation_features,
            ("train", "validation"),
        ),
        (
            train_features,
            test_features,
            ("train", "test"),
        ),
        (
            validation_features,
            test_features,
            ("validation", "test"),
        ),
    ):
        if not len(features_a) or not len(features_b):
            continue
        for left in features_a:
            differences = np.linalg.norm(features_b - left, axis=1)
            if float(differences.min()) <= 1e-6:
                raise ValueError(
                    f"Near-duplicate or exact sample leakage detected "
                    f"between {' and '.join(names)} splits."
                )


def load_phase9_export(directory):
    directory = Path(directory)
    metadata = verify_export_integrity(directory)
    labels_path = directory / "labels.json"
    try:
        labels = json.loads(labels_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError("Export labels JSON is invalid.") from exc
    if not isinstance(labels, list) or not labels:
        raise ValueError("Export labels must be a non-empty list.")
    train_x, train_y, train_sessions = _read_split(directory, "train.csv", labels)
    val_x, val_y, val_sessions = _read_split(
        directory,
        "validation.csv",
        labels,
    )
    test_x, test_y, test_sessions = _read_split(directory, "test.csv", labels)
    if not len(train_x) or not len(val_x) or not len(test_x):
        raise ValueError("A non-empty train, validation, and test split is required.")
    _verify_split_integrity(
        train_x,
        val_x,
        test_x,
        train_sessions,
        val_sessions,
        test_sessions,
    )
    return LoadedExport(
        directory=directory,
        metadata=metadata,
        labels=labels,
        train_features=train_x,
        train_labels=train_y,
        train_session_ids=train_sessions,
        validation_features=val_x,
        validation_labels=val_y,
        validation_session_ids=val_sessions,
        test_features=test_x,
        test_labels=test_y,
        test_session_ids=test_sessions,
    )
