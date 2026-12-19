import json

import pytest

from core.labels import load_labels


def test_valid_labels(tmp_path):
    path = tmp_path / "labels.json"
    path.write_text(json.dumps(["Hello", "Thank you"]), encoding="utf-8")
    assert load_labels(path) == ["Hello", "Thank you"]


def test_duplicate_labels(tmp_path):
    path = tmp_path / "labels.json"
    path.write_text(json.dumps(["Hello", "Hello"]), encoding="utf-8")
    with pytest.raises(ValueError, match="unique"):
        load_labels(path)


def test_empty_labels(tmp_path):
    path = tmp_path / "labels.json"
    path.write_text(json.dumps([""]), encoding="utf-8")
    with pytest.raises(ValueError, match="non-empty"):
        load_labels(path)


def test_missing_labels(tmp_path):
    with pytest.raises(FileNotFoundError, match="missing"):
        load_labels(tmp_path / "labels.json")
