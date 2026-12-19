import json
from pathlib import Path

VOCABULARY = [
    "Hello",
    "Thank you",
    "Yes",
    "No",
    "Help",
    "Water",
    "Food",
    "Please",
    "Sorry",
    "Good",
]


def load_labels(path):
    label_path = Path(path)
    if not label_path.is_file():
        raise FileNotFoundError(f"Labels file is missing: {label_path}")
    try:
        labels = json.loads(label_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"Labels file is not valid JSON: {label_path}") from exc
    if not isinstance(labels, list):
        raise TypeError("Labels JSON must contain a list.")
    if any(not isinstance(label, str) or not label.strip() for label in labels):
        raise ValueError("Every label must be a non-empty string.")
    if len(set(labels)) != len(labels):
        raise ValueError("Labels must be unique.")
    return labels
