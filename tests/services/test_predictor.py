import json

import numpy as np
import onnx
import pytest
from onnx import TensorProto, helper, numpy_helper

from backend.services.predictor import OnnxPredictor, PredictionUnavailable
from core.model_io import ModelLoadError, load_onnx_model


def create_test_model(directory, *, output_size=4, status="trained"):
    directory.mkdir(parents=True, exist_ok=True)
    labels = ["Hello", "No", "Yes", "Help"][:output_size]
    weights = np.zeros((63, output_size), dtype=np.float32)
    bias = np.arange(output_size, dtype=np.float32)
    features = helper.make_tensor_value_info(
        "features",
        TensorProto.FLOAT,
        ["batch", 63],
    )
    logits = helper.make_tensor_value_info(
        "logits",
        TensorProto.FLOAT,
        ["batch", output_size],
    )
    graph = helper.make_graph(
        [
            helper.make_node(
                "MatMul",
                ["features", "weights"],
                ["linear"],
            ),
            helper.make_node(
                "Add",
                ["linear", "bias"],
                ["logits"],
            ),
        ],
        "test_predictor",
        [features],
        [logits],
        initializer=[
            numpy_helper.from_array(weights, "weights"),
            numpy_helper.from_array(bias, "bias"),
        ],
    )
    model = helper.make_model(
        graph,
        opset_imports=[helper.make_opsetid("", 13)],
        ir_version=8,
    )
    onnx.checker.check_model(model)
    onnx.save(model, directory / "static_model.onnx")
    (directory / "labels.json").write_text(
        json.dumps(labels),
        encoding="utf-8",
    )
    (directory / "model_card.json").write_text(
        json.dumps(
            {
                "version": "test-only",
                "status": status,
                "output_spec": {"name": "logits"},
            }
        ),
        encoding="utf-8",
    )


def valid_raw_landmarks():
    values = [0.0] * 63
    values[27] = 1.0
    return values


def test_onnx_logits_are_softmaxed_and_top_alternatives_returned(tmp_path):
    create_test_model(tmp_path)
    predictor = OnnxPredictor(tmp_path)
    prediction = predictor.predict(valid_raw_landmarks(), "Right")
    expected = np.exp(3) / sum(np.exp([0, 1, 2, 3]))
    assert prediction["label"] == "Help"
    assert prediction["confidence"] == pytest.approx(expected)
    assert prediction["alternatives"] == [
        {
            "label": "Yes",
            "confidence": pytest.approx(np.exp(2) / sum(np.exp([0, 1, 2, 3]))),
        },
        {
            "label": "No",
            "confidence": pytest.approx(np.exp(1) / sum(np.exp([0, 1, 2, 3]))),
        },
        {"label": "Hello", "confidence": pytest.approx(1 / sum(np.exp([0, 1, 2, 3])))},
    ]
    assert predictor.last_latency_ms is not None


def test_missing_model_has_clean_not_loaded_state(tmp_path):
    (tmp_path / "labels.json").write_text('["Hello"]', encoding="utf-8")
    (tmp_path / "model_card.json").write_text(
        '{"status":"NO MODEL - NOT FOR USE"}',
        encoding="utf-8",
    )
    predictor = OnnxPredictor(tmp_path)
    assert predictor.status() == {
        "version": None,
        "vocabularyCount": 1,
        "loaded": False,
        "demo": False,
        "reason": "model_not_found",
    }
    with pytest.raises(PredictionUnavailable, match="model_not_found"):
        predictor.predict(valid_raw_landmarks(), "Right")


def test_model_output_size_must_match_labels(tmp_path):
    create_test_model(tmp_path, output_size=2)
    (tmp_path / "labels.json").write_text(
        '["Hello", "No", "Yes"]',
        encoding="utf-8",
    )
    with pytest.raises(ModelLoadError, match="labels"):
        load_onnx_model(
            tmp_path / "static_model.onnx",
            tmp_path / "labels.json",
            tmp_path / "model_card.json",
        )


def test_not_for_use_model_is_refused_or_explicitly_demo(tmp_path, monkeypatch):
    create_test_model(tmp_path, status="NOT FOR USE")
    with pytest.raises(ModelLoadError, match="NOT FOR USE"):
        load_onnx_model(
            tmp_path / "static_model.onnx",
            tmp_path / "labels.json",
            tmp_path / "model_card.json",
            allow_unsafe=False,
        )
    monkeypatch.setenv("SIGNBRIDGE_ALLOW_UNSAFE_MODEL", "1")
    predictor = OnnxPredictor(tmp_path)
    assert predictor.status()["loaded"]
    assert predictor.status()["demo"]
