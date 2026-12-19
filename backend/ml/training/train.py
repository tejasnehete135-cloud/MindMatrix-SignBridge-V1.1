import random
from collections import Counter
from pathlib import Path

from backend.ml.training.export_loader import load_phase9_export
from backend.ml.training.model import create_static_mlp


def set_seed(seed):
    random.seed(seed)
    try:
        import importlib

        import numpy as np

        torch = importlib.import_module("torch")

        np.random.seed(seed)
        torch.manual_seed(seed)
        if hasattr(torch, "use_deterministic_algorithms"):
            torch.use_deterministic_algorithms(True, warn_only=True)
    except ImportError as exc:
        raise RuntimeError("PyTorch and NumPy are required for training.") from exc


def validate_training_size(loaded, allow_small=False):
    counts = Counter(int(label) for label in loaded.train_labels)
    if len(counts) < 2:
        raise ValueError("At least two classes are required for meaningful training.")
    minimum = min(counts.values())
    if minimum < 2 and not allow_small:
        raise ValueError(
            "Training is too small or imbalanced: every present class "
            "needs at least two training samples."
        )
    total = len(loaded.train_labels)
    if total < 20 and not allow_small:
        raise ValueError(
            "Dataset is too small for meaningful training: "
            "at least 20 training samples are required."
        )


def train_export(
    export_directory,
    output_directory,
    *,
    epochs=30,
    batch_size=32,
    patience=5,
    seed=42,
    allow_small=False,
):
    import importlib

    import numpy as np

    try:
        torch = importlib.import_module("torch")
    except ImportError as exc:
        raise RuntimeError(
            "PyTorch is unavailable or blocked by the host application policy."
        ) from exc
    torch_utils = importlib.import_module("torch.utils.data")
    DataLoader = torch_utils.DataLoader
    TensorDataset = torch_utils.TensorDataset

    loaded = load_phase9_export(export_directory)
    validate_training_size(loaded, allow_small=allow_small)
    set_seed(seed)

    train_counts = Counter(int(label) for label in loaded.train_labels)
    weights = np.zeros(len(loaded.labels), dtype=np.float32)
    present = sorted(train_counts)
    for label_index in present:
        weights[label_index] = float(
            len(loaded.train_labels) / (len(present) * train_counts[label_index])
        )

    model = create_static_mlp(len(loaded.labels))
    loss_fn = torch.nn.CrossEntropyLoss(
        weight=torch.tensor(weights, dtype=torch.float32)
    )
    optimizer = torch.optim.Adam(model.parameters(), lr=1e-3)
    train_dataset = TensorDataset(
        torch.tensor(loaded.train_features, dtype=torch.float32),
        torch.tensor(loaded.train_labels, dtype=torch.long),
    )
    generator = torch.Generator().manual_seed(seed)
    train_loader = DataLoader(
        train_dataset,
        batch_size=max(1, batch_size),
        shuffle=True,
        generator=generator,
    )
    val_x = torch.tensor(loaded.validation_features, dtype=torch.float32)
    val_y = torch.tensor(loaded.validation_labels, dtype=torch.long)

    best_loss = float("inf")
    best_state = None
    no_improvement = 0
    history = []
    for epoch in range(max(1, epochs)):
        model.train()
        for batch_x, batch_y in train_loader:
            optimizer.zero_grad(set_to_none=True)
            loss = loss_fn(model(batch_x), batch_y)
            loss.backward()
            optimizer.step()
        model.eval()
        with torch.no_grad():
            validation_loss = float(loss_fn(model(val_x), val_y).item())
        history.append(
            {
                "epoch": epoch + 1,
                "validation_loss": validation_loss,
            }
        )
        if validation_loss < best_loss:
            best_loss = validation_loss
            best_state = {
                name: value.detach().clone()
                for name, value in model.state_dict().items()
            }
            no_improvement = 0
        else:
            no_improvement += 1
        if no_improvement >= max(1, patience):
            break
    if best_state is None:
        raise RuntimeError("Training did not produce a valid checkpoint.")
    model.load_state_dict(best_state)

    output_directory = Path(output_directory)
    output_directory.mkdir(parents=True, exist_ok=True)
    checkpoint_path = output_directory / "checkpoint.pt"
    torch.save(
        {
            "state_dict": model.state_dict(),
            "labels": loaded.labels,
            "seed": seed,
            "dataset_version": loaded.metadata.get("datasetVersion"),
            "dataset_checksum": loaded.metadata.get("checksum"),
            "feature_schema_version": "phase8-63-v1",
            "history": history,
            "hyperparameters": {
                "architecture": "63-128-64-classes",
                "epochs": epochs,
                "batch_size": batch_size,
                "patience": patience,
                "learning_rate": 0.001,
                "seed": seed,
            },
        },
        checkpoint_path,
    )
    return {
        "checkpoint_path": str(checkpoint_path),
        "labels": loaded.labels,
        "history": history,
        "dataset_version": loaded.metadata.get("datasetVersion"),
        "dataset_checksum": loaded.metadata.get("checksum"),
        "model": model,
        "loaded": loaded,
    }
