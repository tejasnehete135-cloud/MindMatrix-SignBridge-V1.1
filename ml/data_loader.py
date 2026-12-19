import csv
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from backend.infra.paths import samples_dir
from core.features import normalize_landmarks
from core.labels import VOCABULARY


@dataclass
class SampleData:
    features: np.ndarray
    labels: np.ndarray
    person_ids: list
    session_ids: list
    counts: dict
    invalid_rows: int


def load_samples(files=None, directory=None, report=print):
    sources = (
        [Path(item) for item in files]
        if files is not None
        else sorted((Path(directory) if directory else samples_dir()).glob("*.csv"))
    )
    features = []
    labels = []
    person_ids = []
    session_ids = []
    invalid_rows = 0
    known = set(VOCABULARY)

    for path in sources:
        with path.open(newline="", encoding="utf-8") as handle:
            reader = csv.DictReader(handle)
            for row in reader:
                try:
                    label = row["label"]
                    handedness = row["handedness"]
                    raw = [
                        float(row[f"{axis}{index}"])
                        for index in range(21)
                        for axis in ("x", "y", "z")
                    ]
                    if label not in known or handedness not in {"Left", "Right"}:
                        raise ValueError("unknown label or handedness")
                    normalized = normalize_landmarks(raw, handedness)
                    features.append(normalized)
                    labels.append(VOCABULARY.index(label))
                    person_ids.append(row.get("person_id", "").strip())
                    session_ids.append(row["session_id"])
                except (KeyError, TypeError, ValueError, OverflowError):
                    invalid_rows += 1

    counts = {
        label: count
        for label, count in zip(
            VOCABULARY,
            np.bincount(labels, minlength=len(VOCABULARY)).tolist(),
            strict=True,
        )
    }
    report(f"Sample class counts: {counts}")
    report(f"Invalid rows dropped: {invalid_rows}")
    return SampleData(
        features=np.asarray(features, dtype=np.float32).reshape(-1, 63),
        labels=np.asarray(labels, dtype=np.int64),
        person_ids=person_ids,
        session_ids=session_ids,
        counts=counts,
        invalid_rows=invalid_rows,
    )


def split_by_person_or_session(data, test_size=0.2, seed=42, report=print):
    from sklearn.model_selection import GroupShuffleSplit

    people = {person for person in data.person_ids if person}
    if len(people) == 1:
        report(
            "WARNING: only one identified person is available; using session-level "
            "holdout, so reported performance is optimistic."
        )
        groups = [f"session:{session_id}" for session_id in data.session_ids]
        optimistic = True
    elif not people:
        report(
            "WARNING: no person tags are available; using session-level holdout, "
            "so person-independent performance cannot be established."
        )
        groups = [f"session:{session_id}" for session_id in data.session_ids]
        optimistic = True
    else:
        groups = [
            f"person:{person}" if person else f"session:{session_id}"
            for person, session_id in zip(
                data.person_ids, data.session_ids, strict=True
            )
        ]
        optimistic = False

    if len(set(groups)) < 2:
        raise ValueError(
            "At least two independent person/session groups are needed; "
            "row-random splits are deliberately disabled."
        )
    splitter = GroupShuffleSplit(
        n_splits=1,
        test_size=test_size,
        random_state=seed,
    )
    train_idx, test_idx = next(
        splitter.split(data.features, data.labels, groups=groups)
    )
    return train_idx, test_idx, optimistic
