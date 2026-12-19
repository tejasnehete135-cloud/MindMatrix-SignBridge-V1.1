"""Load and validate the app's CPU-only ONNX predictor bundle."""

import json
import os
from dataclasses import dataclass
from pathlib import Path

from core.constants import FEATURE_LEN
from core.labels import load_labels
from resource_paths import resource_path

MODEL_DIR = resource_path("models")


class ModelLoadError(RuntimeError):
    def __init__(self, reason, message, *, labels=None, model_card=None):
        super().__init__(message)
        self.reason = reason
        self.labels = labels or []
        self.model_card = model_card or {}


@dataclass(frozen=True)
class OnnxBundle:
    session: object
    labels: list[str]
    model_card: dict
    input_name: str
    output_name: str
    output_is_logits: bool
    demo: bool


def _read_model_card(path):
    if not path.is_file():
        raise ModelLoadError("model_card_missing", "Model card is missing.")
    try:
        card = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ModelLoadError("model_card_invalid", "Model card is invalid.") from exc
    if not isinstance(card, dict):
        raise ModelLoadError("model_card_invalid", "Model card must be a JSON object.")
    return card


def load_onnx_model(
    model_path=None,
    labels_path=None,
    model_card_path=None,
    *,
    session_factory=None,
    allow_unsafe=None,
):
    model_path = Path(model_path) if model_path else MODEL_DIR / "static_model.onnx"
    labels_path = Path(labels_path) if labels_path else MODEL_DIR / "labels.json"
    model_card_path = (
        Path(model_card_path) if model_card_path else MODEL_DIR / "model_card.json"
    )
    try:
        labels = load_labels(labels_path)
    except (OSError, TypeError, ValueError) as exc:
        raise ModelLoadError("labels_invalid", str(exc)) from exc

    try:
        model_card = _read_model_card(model_card_path)
    except ModelLoadError as exc:
        exc.labels = labels
        raise

    if not model_path.is_file():
        raise ModelLoadError(
            "model_not_found",
            "ONNX model file is missing.",
            labels=labels,
            model_card=model_card,
        )

    card_status = str(model_card.get("status", "")).upper()
    demo = "NOT FOR USE" in card_status
    allow_unsafe = (
        os.environ.get("SIGNBRIDGE_ALLOW_UNSAFE_MODEL") == "1"
        if allow_unsafe is None
        else allow_unsafe
    )
    if demo and not allow_unsafe:
        raise ModelLoadError(
            "unsafe_model_refused",
            "Model card marks this model NOT FOR USE.",
            labels=labels,
            model_card=model_card,
        )
    if session_factory is None:
        try:
            import onnxruntime as ort
        except (ImportError, OSError) as exc:
            raise ModelLoadError(
                "onnxruntime_unavailable",
                "ONNX Runtime is unavailable.",
                labels=labels,
                model_card=model_card,
            ) from exc
        session_factory = ort.InferenceSession

    try:
        session = session_factory(
            str(model_path),
            providers=["CPUExecutionProvider"],
        )
        inputs = session.get_inputs()
        outputs = session.get_outputs()
        if len(inputs) != 1 or len(outputs) != 1:
            raise ValueError("Model must have exactly one input and one output.")
        input_meta, output_meta = inputs[0], outputs[0]
        input_shape = input_meta.shape
        output_shape = output_meta.shape
        if (
            input_meta.name != "features"
            or len(input_shape) != 2
            or not (input_shape[0] is None or isinstance(input_shape[0], str))
            or input_shape[1] != FEATURE_LEN
        ):
            raise ValueError(
                f"Model input must be named features with shape [batch, {FEATURE_LEN}]."
            )
        if len(output_shape) != 2 or output_shape[-1] != len(labels):
            raise ValueError("Model output size does not match the label count.")
    except ModelLoadError:
        raise
    except Exception as exc:
        raise ModelLoadError(
            "model_invalid",
            "ONNX model could not be loaded or does not match its labels.",
            labels=labels,
            model_card=model_card,
        ) from exc

    output_spec = model_card.get("output_spec", {})
    output_is_logits = (
        isinstance(output_spec, dict)
        and str(output_spec.get("name", "")).lower() == "logits"
    )
    return OnnxBundle(
        session=session,
        labels=labels,
        model_card=model_card,
        input_name=input_meta.name,
        output_name=output_meta.name,
        output_is_logits=output_is_logits,
        demo=demo,
    )
