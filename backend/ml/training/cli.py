import argparse
import csv
import hashlib
import json
import tempfile
from pathlib import Path

from backend.ml.training.evaluate import evaluate_checkpoint
from backend.ml.training.onnx_export import export_onnx
from backend.ml.training.train import train_export


def _checksum_file(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _write_synthetic_export(directory):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    labels = ["Hello", "No"]
    splits = {
        "train": [
            ("Hello", "session-1"),
            ("Hello", "session-1"),
            ("Hello", "session-1"),
            ("No", "session-2"),
            ("No", "session-2"),
            ("No", "session-2"),
        ],
        "validation": [("Hello", "session-3"), ("No", "session-4")],
        "test": [("Hello", "session-5"), ("No", "session-6")],
    }
    header = [
        "label",
        "person_id",
        "handedness",
        "session_id",
        "timestamp",
        *[f"{axis}{index}" for index in range(21) for axis in ("x", "y", "z")],
    ]
    for split_name, rows in splits.items():
        with (directory / f"{split_name}.csv").open(
            "w",
            newline="",
            encoding="utf-8",
        ) as handle:
            writer = csv.writer(handle)
            writer.writerow(header)
            for label, session_id in rows:
                features = [0.0] * 63
                features[27] = 1.0 if label == "Hello" else 0.0
                features[30] = 0.0 if label == "Hello" else 1.0
                if label == "No":
                    features[27] = 0.5
                writer.writerow(
                    [
                        label,
                        "",
                        "Right",
                        session_id,
                        "synthetic",
                        *features,
                    ]
                )
    (directory / "labels.json").write_text(
        json.dumps(labels, indent=2),
        encoding="utf-8",
    )
    quality = {
        "synthetic": True,
        "realData": False,
        "totalSamples": 10,
        "duplicateWarnings": 0,
    }
    (directory / "quality_report.json").write_text(
        json.dumps(quality, indent=2),
        encoding="utf-8",
    )
    (directory / "README.md").write_text(
        "Synthetic dry-run dataset. Not real performance data.\n",
        encoding="utf-8",
    )
    names = (
        "train.csv",
        "validation.csv",
        "test.csv",
        "labels.json",
        "quality_report.json",
        "README.md",
    )
    manifest = {}
    overall = hashlib.sha256()
    for name in names:
        digest = _checksum_file(directory / name)
        manifest[name] = digest
        overall.update(name.encode("utf-8"))
        overall.update(digest.encode("ascii"))
    metadata = {
        "datasetId": "synthetic-dry-run",
        "datasetVersion": "dry-run-1",
        "featureSchemaVersion": "phase8-63-v1",
        "sampleCount": 10,
        "categoryCount": 2,
        "trainRatio": 60,
        "validationRatio": 20,
        "testRatio": 20,
        "randomSeed": 42,
        "checksum": overall.hexdigest(),
        "fileChecksums": manifest,
        "synthetic": True,
    }
    (directory / "dataset_metadata.json").write_text(
        json.dumps(metadata, indent=2),
        encoding="utf-8",
    )
    return directory


def main():
    parser = argparse.ArgumentParser(
        description="MindMatrix custom static-sign training CLI",
    )
    subcommands = parser.add_subparsers(dest="command", required=True)

    train_parser = subcommands.add_parser("train")
    train_parser.add_argument("--export", type=Path, required=True)
    train_parser.add_argument("--output", type=Path, required=True)
    train_parser.add_argument("--epochs", type=int, default=30)
    train_parser.add_argument("--batch-size", type=int, default=32)
    train_parser.add_argument("--patience", type=int, default=5)
    train_parser.add_argument("--seed", type=int, default=42)

    evaluate_parser = subcommands.add_parser("evaluate")
    evaluate_parser.add_argument("--checkpoint", type=Path, required=True)
    evaluate_parser.add_argument("--export", type=Path, required=True)

    export_parser = subcommands.add_parser("export")
    export_parser.add_argument("--checkpoint", type=Path, required=True)
    export_parser.add_argument("--export", type=Path, required=True)
    export_parser.add_argument("--output", type=Path, required=True)
    export_parser.add_argument("--tolerance", type=float, default=1e-5)

    subcommands.add_parser("dry-run")

    args = parser.parse_args()
    if args.command == "train":
        result = train_export(
            args.export,
            args.output,
            epochs=args.epochs,
            batch_size=args.batch_size,
            patience=args.patience,
            seed=args.seed,
        )
        print(
            json.dumps(
                {
                    "checkpoint_path": result["checkpoint_path"],
                    "dataset_version": result["dataset_version"],
                    "dataset_checksum": result["dataset_checksum"],
                }
            )
        )
    elif args.command == "evaluate":
        result = evaluate_checkpoint(args.checkpoint, args.export)
        print(json.dumps(result, indent=2))
    elif args.command == "export":
        result = export_onnx(
            args.checkpoint,
            args.export,
            args.output,
            tolerance=args.tolerance,
            evaluate_test=True,
        )
        print(json.dumps(result, indent=2))
    elif args.command == "dry-run":
        with tempfile.TemporaryDirectory() as directory:
            export_directory = _write_synthetic_export(Path(directory) / "export")
            output_directory = Path(directory) / "output"
            try:
                result = train_export(
                    export_directory,
                    output_directory,
                    epochs=3,
                    batch_size=4,
                    patience=3,
                    seed=42,
                    allow_small=True,
                )
                metrics = evaluate_checkpoint(
                    result["checkpoint_path"],
                    export_directory,
                )
            except (RuntimeError, ImportError) as exc:
                parser.error(f"Dry-run unavailable: {exc}")
            print(
                json.dumps(
                    {
                        "dry_run": True,
                        "real_metrics": False,
                        "dataset_version": "dry-run-1",
                        "test_sample_count": metrics["test_sample_count"],
                        "accuracy": metrics["accuracy"],
                        "macro_f1": metrics["macro_f1"],
                    },
                    indent=2,
                )
            )


if __name__ == "__main__":
    main()
