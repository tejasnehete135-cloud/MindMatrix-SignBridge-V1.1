def create_static_mlp(num_classes):
    try:
        import importlib

        nn = importlib.import_module("torch.nn")
    except ImportError as exc:
        raise RuntimeError(
            "PyTorch is unavailable. Use .venv-ml or a dry-run environment "
            "with torch installed."
        ) from exc
    return nn.Sequential(
        nn.Linear(63, 128),
        nn.ReLU(),
        nn.Dropout(0.25),
        nn.Linear(128, 64),
        nn.ReLU(),
        nn.Dropout(0.15),
        nn.Linear(64, num_classes),
    )
