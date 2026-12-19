import argparse
import random
from pathlib import Path

import numpy as np
import torch
from sklearn.utils.class_weight import compute_class_weight
from torch import nn
from torch.utils.data import DataLoader, TensorDataset

from core.labels import VOCABULARY
from ml.augment import augment_landmarks
from ml.data_loader import load_samples, split_by_person_or_session
from ml.model import StaticSignMLP

SEED = 42


def train(data_dir, output, epochs=100, patience=12):
    random.seed(SEED)
    np.random.seed(SEED)
    torch.manual_seed(SEED)
    torch.use_deterministic_algorithms(True, warn_only=True)

    data = load_samples(directory=data_dir)
    if len(data.labels) == 0:
        raise ValueError("No valid real recordings were found.")
    train_idx, val_idx, optimistic = split_by_person_or_session(data, seed=SEED)
    x_train, y_train = augment_landmarks(
        data.features[train_idx],
        data.labels[train_idx],
        copies=1,
        seed=SEED,
    )
    x_val = data.features[val_idx]
    y_val = data.labels[val_idx]
    train_counts = {
        label: int(np.count_nonzero(data.labels[train_idx] == label_index))
        for label_index, label in enumerate(VOCABULARY)
    }
    total_counts = {
        label: int(np.count_nonzero(data.labels == label_index))
        for label_index, label in enumerate(VOCABULARY)
    }

    model = StaticSignMLP(len(VOCABULARY))
    present = np.unique(y_train)
    weights = np.zeros(len(VOCABULARY), dtype=np.float32)
    weights[present] = compute_class_weight(
        "balanced",
        classes=present,
        y=y_train,
    )
    loss_fn = nn.CrossEntropyLoss(weight=torch.tensor(weights, dtype=torch.float32))
    optimizer = torch.optim.Adam(model.parameters(), lr=1e-3)
    train_loader = DataLoader(
        TensorDataset(
            torch.tensor(x_train, dtype=torch.float32),
            torch.tensor(y_train, dtype=torch.long),
        ),
        batch_size=64,
        shuffle=True,
        generator=torch.Generator().manual_seed(SEED),
    )
    val_x = torch.tensor(x_val, dtype=torch.float32)
    val_y = torch.tensor(y_val, dtype=torch.long)
    best_loss = float("inf")
    best_state = None
    no_improvement = 0

    for epoch in range(epochs):
        model.train()
        for batch_x, batch_y in train_loader:
            optimizer.zero_grad(set_to_none=True)
            loss = loss_fn(model(batch_x), batch_y)
            loss.backward()
            optimizer.step()
        model.eval()
        with torch.no_grad():
            val_loss = float(loss_fn(model(val_x), val_y).item())
        if val_loss < best_loss:
            best_loss = val_loss
            best_state = {
                key: value.detach().clone() for key, value in model.state_dict().items()
            }
            no_improvement = 0
        else:
            no_improvement += 1
        print(f"epoch={epoch + 1} val_loss={val_loss:.6f}")
        if no_improvement >= patience:
            print(f"Early stopping at epoch {epoch + 1}.")
            break
    if best_state is None:
        raise RuntimeError("Training did not produce a valid checkpoint.")
    model.load_state_dict(best_state)

    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    torch.save(
        {
            "state_dict": model.state_dict(),
            "vocabulary": VOCABULARY,
            "seed": SEED,
            "training_counts": train_counts,
            "total_counts": total_counts,
            "held_out_person_available": len(
                {person for person in data.person_ids if person}
            )
            >= 2,
            "train_indices": train_idx.tolist(),
            "validation_indices": val_idx.tolist(),
            "optimistic_split": optimistic,
        },
        output,
    )
    print(f"Checkpoint saved: {output}")
    return model, data, val_idx, optimistic


def main():
    parser = argparse.ArgumentParser(description="Train the static ISL sign model.")
    parser.add_argument("--data-dir", type=Path)
    parser.add_argument(
        "--output", type=Path, default=Path("ml/artifacts/static_model.pt")
    )
    parser.add_argument("--epochs", type=int, default=100)
    parser.add_argument("--patience", type=int, default=12)
    args = parser.parse_args()
    _, _, _, optimistic = train(args.data_dir, args.output, args.epochs, args.patience)
    if optimistic:
        print("WARNING: metrics use an optimistic session-level split.")


if __name__ == "__main__":
    main()
