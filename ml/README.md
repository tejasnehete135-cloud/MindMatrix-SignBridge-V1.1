# Offline ISL training

Training uses a separate Python 3.11 environment with the dependencies in `ml/requirements-ml.txt`. The website uses ONNX Runtime for inference and does not need PyTorch.

## Collect and export

Use the administrator Record mode in the website to collect landmarks for each sign. Include multiple contributors and sessions. Review samples, then export the approved dataset. The export contains metadata, labels, a quality report and the train, validation and test CSV files.

## Train and export

Follow [SETUP_RUN.md](../SETUP_RUN.md) for the training CLI commands. Evaluate the held-out test split and inspect the resulting metrics and ONNX parity report before using the model.

To use a verified export directly, place `static_model.onnx`, `labels.json` and `model_card.json` together in `models/` and restart the website. A registered active model takes precedence over the bundled directory.

The application expects 63 float32 features per hand and class scores matching the labels. Keep training data and exported artifacts backed up separately.
