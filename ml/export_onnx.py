import argparse
import json
import os
import tempfile
from datetime import date
from pathlib import Path

import numpy as np
import onnxruntime as ort
import torch

from core.labels import VOCABULARY
from ml.model import StaticSignMLP

MIN_SAMPLES_PER_CLASS = 200
OPSET_VERSION = 17


def export_checkpoint(
    checkpoint_path, output_dir, allow_small=False, metrics_path=None
):
    checkpoint_path = Path(checkpoint_path)
    if not checkpoint_path.is_file():
        raise FileNotFoundError(f"Training checkpoint is missing: {checkpoint_path}")
    checkpoint = torch.load(checkpoint_path, map_location="cpu", weights_only=True)
    if checkpoint.get("vocabulary") != VOCABULARY:
        raise ValueError(
            "Checkpoint vocabulary does not match the fixed ISL vocabulary."
        )
    counts = checkpoint.get("total_counts") or checkpoint.get("training_counts", {})
    small = any(counts.get(label, 0) < MIN_SAMPLES_PER_CLASS for label in VOCABULARY)
    if small and not allow_small:
        raise ValueError(
            "Refusing to export: every label needs at least 200 real training samples. "
            "Pass --allow-small only for explicitly non-production testing."
        )

    model = StaticSignMLP(len(VOCABULARY))
    model.load_state_dict(checkpoint["state_dict"])
    model.eval()
    example = torch.zeros((2, 63), dtype=torch.float32)
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / "static_model.onnx"
    with tempfile.NamedTemporaryFile(
        prefix="static_model-",
        suffix=".onnx",
        dir=output_dir,
        delete=False,
    ) as temporary:
        temp_path = Path(temporary.name)
    try:
        torch.onnx.export(
            model,
            example,
            temp_path,
            input_names=["features"],
            output_names=["logits"],
            dynamic_axes={"features": {0: "batch"}, "logits": {0: "batch"}},
            opset_version=OPSET_VERSION,
        )
        session = ort.InferenceSession(
            str(temp_path),
            providers=["CPUExecutionProvider"],
        )
        test_inputs = np.asarray(
            [
                np.zeros(63, dtype=np.float32),
                np.linspace(-1, 1, 63, dtype=np.float32),
            ]
        )
        with torch.no_grad():
            expected = model(torch.from_numpy(test_inputs)).numpy()
        actual = session.run(["logits"], {"features": test_inputs})[0]
        if actual.shape != (2, len(VOCABULARY)) or not np.allclose(
            expected,
            actual,
            rtol=1e-4,
            atol=1e-5,
        ):
            raise RuntimeError("ONNX Runtime output differs from PyTorch.")

        model_card = {
            "status": "NOT FOR USE" if small else "trained",
            "vocabulary": VOCABULARY,
            "date": date.today().isoformat(),
            "training_counts": counts,
            "seed": checkpoint["seed"],
            "input_spec": {
                "name": "features",
                "dtype": "float32",
                "shape": ["batch", 63],
            },
            "output_spec": {
                "name": "logits",
                "dtype": "float32",
                "shape": ["batch", len(VOCABULARY)],
            },
            "opset": OPSET_VERSION,
            "metrics": {},
            "split_warning": (
                "Metrics use an optimistic session-level split."
                if checkpoint.get("optimistic_split")
                else None
            ),
            "held_out_person_available": checkpoint.get(
                "held_out_person_available", False
            ),
            "export_verification": {
                "runtime": "onnxruntime CPUExecutionProvider",
                "parity": "passed",
                "max_abs_error": float(np.max(np.abs(expected - actual))),
            },
        }
        if metrics_path and Path(metrics_path).is_file():
            model_card["metrics"] = json.loads(
                Path(metrics_path).read_text(encoding="utf-8")
            )
        temp_labels = output_dir / "labels.json.tmp"
        temp_card = output_dir / "model_card.json.tmp"
        temp_labels.write_text(
            json.dumps(VOCABULARY, indent=2) + "\n", encoding="utf-8"
        )
        temp_card.write_text(json.dumps(model_card, indent=2) + "\n", encoding="utf-8")
        os.replace(temp_path, output_path)
        os.replace(temp_labels, output_dir / "labels.json")
        os.replace(temp_card, output_dir / "model_card.json")
        print(
            f"Verified ONNX export: {output_path}; output shape={actual.shape}; "
            f"max_abs_error={model_card['export_verification']['max_abs_error']:.8g}"
        )
        if small:
            print("WARNING: model card is marked NOT FOR USE (small sample counts).")
        return model_card
    finally:
        temp_path.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description="Export a trained model to ONNX.")
    parser.add_argument(
        "--checkpoint", type=Path, default=Path("ml/artifacts/static_model.pt")
    )
    parser.add_argument("--output-dir", type=Path, default=Path("models"))
    parser.add_argument("--metrics", type=Path, default=Path("ml/reports/metrics.json"))
    parser.add_argument("--allow-small", action="store_true")
    args = parser.parse_args()
    export_checkpoint(
        args.checkpoint,
        args.output_dir,
        allow_small=args.allow_small,
        metrics_path=args.metrics,
    )


if __name__ == "__main__":
    main()
