import json
from pathlib import Path

from core.labels import VOCABULARY


def test_labels_match_vocabulary_and_model_card():
    root = Path(__file__).resolve().parents[1]
    labels = json.loads((root / "models" / "labels.json").read_text(encoding="utf-8"))
    card = json.loads((root / "models" / "model_card.json").read_text(encoding="utf-8"))
    assert labels == VOCABULARY
    assert card["vocabulary"] == VOCABULARY
    assert card["status"] == "NO MODEL - NOT FOR USE"
    assert not (root / "models" / "static_model.onnx").exists()
