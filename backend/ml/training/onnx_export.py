import json
from datetime import UTC, datetime
from pathlib import Path

from backend.db.repositories import model_registry_repo
from backend.ml.training.evaluate import evaluate_checkpoint
from backend.ml.training.export_loader import load_phase9_export
from backend.ml.training.model import create_static_mlp


def export_onnx(
    checkpoint_path,
    export_directory,
    output_directory,
    *,
    db=None,
    run_id=None,
    version=None,
    tolerance=1e-5,
    evaluate_test=True,
):
    try:
        import importlib

        import numpy as np

        torch = importlib.import_module("torch")
    except ImportError as exc:
        raise RuntimeError("PyTorch is required for ONNX export.") from exc

    checkpoint_path = Path(checkpoint_path)
    if not checkpoint_path.is_file():
        raise ValueError("Checkpoint file is missing.")
    loaded = load_phase9_export(export_directory)
    checkpoint = torch.load(checkpoint_path, map_location="cpu")
    labels = checkpoint.get("labels", loaded.labels)
    if labels != loaded.labels:
        raise ValueError("Checkpoint labels do not match export labels.")

    model = create_static_mlp(len(labels))
    model.load_state_dict(checkpoint["state_dict"])
    model.eval()

    metrics = None
    if evaluate_test:
        metrics = evaluate_checkpoint(checkpoint_path, export_directory)
    else:
        metrics = {}

    output_directory = Path(output_directory)
    output_directory.mkdir(parents=True, exist_ok=True)
    onnx_path = output_directory / "static_model.onnx"
    sample_features = torch.tensor(
        loaded.test_features[: min(8, len(loaded.test_features))],
        dtype=torch.float32,
    )
    if not len(sample_features):
        raise ValueError("Test split is empty; ONNX parity cannot be verified.")
    try:
        torch.onnx.export(
            model,
            sample_features,
            str(onnx_path),
            input_names=["features"],
            output_names=["logits"],
            dynamic_axes={
                "features": {0: "batch"},
                "logits": {0: "batch"},
            },
            opset_version=13,
        )
    except Exception as exc:
        raise RuntimeError(f"ONNX export failed: {type(exc).__name__}") from exc

    try:
        import importlib

        ort = importlib.import_module("onnxruntime")
    except ImportError as exc:
        raise RuntimeError("ONNX Runtime is required for parity verification.") from exc

    with torch.no_grad():
        torch_output = model(sample_features).numpy()
    session = ort.InferenceSession(
        str(onnx_path),
        providers=["CPUExecutionProvider"],
    )
    onnx_output = session.run(
        ["logits"],
        {"features": sample_features.numpy()},
    )[0]
    max_error = float(np.max(np.abs(torch_output - onnx_output)))
    if not np.isfinite(max_error) or max_error > tolerance:
        onnx_path.unlink(missing_ok=True)
        raise RuntimeError(
            f"ONNX parity failed: max absolute error {max_error:.8g} "
            f"exceeds tolerance {tolerance:.8g}."
        )

    labels_path = output_directory / "labels.json"
    labels_path.write_text(
        json.dumps(labels, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    hyperparameters = checkpoint.get("hyperparameters", {})
    model_card = {
        "status": "TRAINED",
        "dataset_version": checkpoint.get("dataset_version"),
        "dataset_checksum": checkpoint.get("dataset_checksum"),
        "feature_schema_version": "phase8-63-v1",
        "input_spec": {
            "name": "features",
            "dtype": "float32",
            "shape": ["batch", 63],
        },
        "output_spec": {
            "name": "logits",
            "dtype": "float32",
            "shape": ["batch", len(labels)],
        },
        "metrics": metrics,
        "hyperparameters": hyperparameters,
        "seed": checkpoint.get("seed"),
        "training_date": datetime.now(UTC).isoformat(),
        "onnx_parity": {
            "max_absolute_error": max_error,
            "tolerance": tolerance,
            "sample_count": len(sample_features),
        },
    }
    card_path = output_directory / "model_card.json"
    card_path.write_text(
        json.dumps(model_card, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    model_uuid = version or f"model-{datetime.now(UTC).strftime('%Y%m%d%H%M%S')}"
    model_version_id = None
    model_uuid_result = None
    if db is not None:
        checkpoint_metadata = {
            "architecture": hyperparameters.get("architecture", "63-128-64-classes"),
            "epochs": hyperparameters.get("epochs"),
            "batch_size": hyperparameters.get("batch_size"),
            "patience": hyperparameters.get("patience"),
            "learning_rate": hyperparameters.get("learning_rate"),
            "seed": checkpoint.get("seed"),
        }
        model_version_id, model_uuid_result = (
            model_registry_repo.register_model_version(
                db,
                run_id=run_id,
                version=model_uuid,
                dataset_version=checkpoint.get("dataset_version"),
                dataset_checksum=checkpoint.get("dataset_checksum"),
                labels=labels,
                feature_schema_version="phase8-63-v1",
                hyperparameters=checkpoint_metadata,
                metrics=metrics,
                onnx_path=str(onnx_path),
            )
        )

    return {
        "onnx_path": str(onnx_path),
        "labels_path": str(labels_path),
        "model_card_path": str(card_path),
        "model_version": model_uuid,
        "model_version_id": model_version_id,
        "onnx_model_uuid": model_uuid_result,
        "onnx_file_size_bytes": onnx_path.stat().st_size,
        "onnx_max_absolute_error": max_error,
        "metrics": metrics,
    }
