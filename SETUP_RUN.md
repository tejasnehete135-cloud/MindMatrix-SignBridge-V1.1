# Website setup

Follow [README.md](README.md) to start the website. The default entry point is `python main.py`. Use `python -m backend.web --reload` for development.

## Offline training

Create a separate Python 3.11 environment and install `ml/requirements-ml.txt`. Place an approved dataset export in a local directory, then use the training CLI.

```powershell
py -3.11 -m venv .venv-ml
.\.venv-ml\Scripts\python -m pip install -r ml/requirements-ml.txt
.\.venv-ml\Scripts\python -m backend.ml.training.cli train --export C:\path\to\export --output C:\path\to\artifacts
.\.venv-ml\Scripts\python -m backend.ml.training.cli evaluate --checkpoint C:\path\to\artifacts\checkpoint.pt --export C:\path\to\export
.\.venv-ml\Scripts\python -m backend.ml.training.cli export --checkpoint C:\path\to\artifacts\checkpoint.pt --export C:\path\to\export --output C:\path\to\onnx
```

Register the exported model with the model registry and activate it after verifying the export. The model files must be available to the API process.
