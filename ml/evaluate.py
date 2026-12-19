import argparse
import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import torch
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    precision_recall_fscore_support,
)

from core.labels import VOCABULARY
from ml.data_loader import load_samples
from ml.model import StaticSignMLP


def evaluate(checkpoint_path, data_dir, reports_dir=Path("ml/reports")):
    checkpoint = torch.load(checkpoint_path, map_location="cpu", weights_only=True)
    data = load_samples(directory=data_dir)
    indices = checkpoint["validation_indices"]
    x = torch.tensor(data.features[indices], dtype=torch.float32)
    y_true = data.labels[indices]
    model = StaticSignMLP(len(VOCABULARY))
    model.load_state_dict(checkpoint["state_dict"])
    model.eval()
    with torch.no_grad():
        logits = model(x)
        probabilities = torch.softmax(logits, dim=1).numpy()
    y_pred = probabilities.argmax(axis=1)
    precision, recall, _, _ = precision_recall_fscore_support(
        y_true,
        y_pred,
        labels=np.arange(len(VOCABULARY)),
        zero_division=0,
    )
    matrix = confusion_matrix(
        y_true,
        y_pred,
        labels=np.arange(len(VOCABULARY)),
    )
    reports_dir = Path(reports_dir)
    reports_dir.mkdir(parents=True, exist_ok=True)
    figure, axis = plt.subplots(figsize=(10, 8))
    image = axis.imshow(matrix, cmap="Blues")
    axis.set_xticks(range(len(VOCABULARY)), VOCABULARY, rotation=45, ha="right")
    axis.set_yticks(range(len(VOCABULARY)), VOCABULARY)
    axis.set_xlabel("Predicted")
    axis.set_ylabel("Actual")
    figure.colorbar(image, ax=axis)
    figure.tight_layout()
    figure.savefig(reports_dir / "confusion_matrix.png")
    plt.close(figure)
    confidence = probabilities.max(axis=1)
    lowest = np.argsort(confidence)[: min(20, len(confidence))]
    metrics = {
        "accuracy": float(accuracy_score(y_true, y_pred)),
        "accuracy_scope": (
            "held-out person"
            if checkpoint["held_out_person_available"]
            else "held-out session (no person-independent split)"
        ),
        "precision": dict(zip(VOCABULARY, precision.tolist(), strict=True)),
        "recall": dict(zip(VOCABULARY, recall.tolist(), strict=True)),
        "confusion_matrix": matrix.tolist(),
        "lowest_confidence": [
            {
                "validation_index": int(index),
                "actual": VOCABULARY[int(y_true[index])],
                "predicted": VOCABULARY[int(y_pred[index])],
                "confidence": float(confidence[index]),
            }
            for index in lowest
        ],
        "held_out_person_available": checkpoint["held_out_person_available"],
    }
    (reports_dir / "metrics.json").write_text(
        json.dumps(metrics, indent=2),
        encoding="utf-8",
    )
    print(json.dumps(metrics, indent=2))
    return metrics


def main():
    parser = argparse.ArgumentParser(description="Evaluate a trained static model.")
    parser.add_argument(
        "--checkpoint", type=Path, default=Path("ml/artifacts/static_model.pt")
    )
    parser.add_argument("--data-dir", type=Path)
    args = parser.parse_args()
    evaluate(args.checkpoint, args.data_dir)


if __name__ == "__main__":
    main()
