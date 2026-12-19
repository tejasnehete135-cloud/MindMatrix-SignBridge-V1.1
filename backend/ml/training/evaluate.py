import importlib
from pathlib import Path

import numpy as np

from backend.ml.training.export_loader import load_phase9_export
from backend.ml.training.model import create_static_mlp


def evaluate_checkpoint(checkpoint_path, export_directory):
    try:
        torch = importlib.import_module("torch")
    except ImportError as exc:
        raise RuntimeError("PyTorch is required for evaluation.") from exc

    checkpoint_path = Path(checkpoint_path)
    if not checkpoint_path.is_file():
        raise ValueError("Checkpoint file is missing.")
    loaded = load_phase9_export(export_directory)
    checkpoint = torch.load(checkpoint_path, map_location="cpu")
    labels = checkpoint.get("labels", loaded.labels)
    if labels != loaded.labels:
        raise ValueError("Checkpoint labels do not match the export labels.")
    model = create_static_mlp(len(labels))
    model.load_state_dict(checkpoint["state_dict"])
    model.eval()

    test_x = torch.tensor(loaded.test_features, dtype=torch.float32)
    test_y = torch.tensor(loaded.test_labels, dtype=torch.long)
    if not len(test_x):
        raise ValueError("Test split is empty.")

    with torch.no_grad():
        logits = model(test_x)
        probabilities = torch.softmax(logits, dim=1)
        predictions = torch.argmax(probabilities, dim=1)
        top3 = torch.topk(probabilities, k=min(3, len(labels)), dim=1).indices

    y_true = test_y.numpy()
    y_pred = predictions.numpy()
    top3_array = top3.numpy()
    confusion = np.zeros((len(labels), len(labels)), dtype=np.int64)
    for actual, predicted in zip(y_true, y_pred, strict=True):
        confusion[int(actual), int(predicted)] += 1

    per_class = {}
    confused_pairs = []
    for index, label in enumerate(labels):
        tp = int(confusion[index, index])
        fp = int(confusion[:, index].sum() - tp)
        fn = int(confusion[index, :].sum() - tp)
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        f1 = (
            2 * precision * recall / (precision + recall) if precision + recall else 0.0
        )
        per_class[label] = {
            "precision": precision,
            "recall": recall,
            "f1": f1,
            "support": int(confusion[index, :].sum()),
        }
        for predicted_index, predicted_label in enumerate(labels):
            if predicted_index == index:
                continue
            count = int(confusion[index, predicted_index])
            if count:
                confused_pairs.append(
                    {
                        "actual": label,
                        "predicted": predicted_label,
                        "count": count,
                    }
                )

    confused_pairs.sort(
        key=lambda item: item["count"],
        reverse=True,
    )
    accuracy = float(np.mean(y_true == y_pred))
    macro_f1 = float(np.mean([values["f1"] for values in per_class.values()]))
    top3_accuracy = float(
        np.mean(
            [int(y_true[index] in top3_array[index]) for index in range(len(y_true))]
        )
    )
    return {
        "accuracy": accuracy,
        "macro_f1": macro_f1,
        "top3_accuracy": top3_accuracy,
        "per_class": per_class,
        "confusion_matrix": confusion.tolist(),
        "most_confused_pairs": confused_pairs[:20],
        "test_sample_count": len(y_true),
    }
