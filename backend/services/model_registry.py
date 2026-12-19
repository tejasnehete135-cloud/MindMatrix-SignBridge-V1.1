from pathlib import Path

from backend.db.repositories import model_registry_repo


class ModelRegistryService:
    def __init__(self, db, predictor):
        self.db = db
        self.predictor = predictor

    def list_versions(self):
        return {
            "ok": True,
            "data": {"models": model_registry_repo.list_model_versions(self.db)},
        }

    def get_metrics(self, model_version_id):
        metrics = model_registry_repo.get_model_metrics(self.db, model_version_id)
        if not metrics:
            return {
                "ok": False,
                "error": {
                    "code": "NOT_FOUND",
                    "message": "Model version not found.",
                },
            }
        return {"ok": True, "data": metrics}

    def set_active(self, model_version_id):
        model = model_registry_repo.get_model_metrics(self.db, model_version_id)
        if not model:
            return {
                "ok": False,
                "error": {
                    "code": "NOT_FOUND",
                    "message": "Model version not found.",
                },
            }
        onnx_path = Path(model["onnx_path"])
        if not onnx_path.is_file():
            return self._unavailable()

        status = self.predictor.reload(onnx_path.parent)
        if not status["loaded"]:
            return self._unavailable()
        loaded_dir = getattr(self.predictor, "model_dir", None)
        if (
            loaded_dir is None
            or Path(loaded_dir).resolve() != onnx_path.parent.resolve()
        ):
            return self._unavailable()
        if not model_registry_repo.set_active_model(self.db, model_version_id):
            return {
                "ok": False,
                "error": {
                    "code": "NOT_FOUND",
                    "message": "Model version not found.",
                },
            }
        return {
            "ok": True,
            "data": {
                "activeModelVersionId": model_version_id,
                "modelStatus": status,
            },
        }

    @staticmethod
    def _unavailable():
        return {
            "ok": False,
            "error": {
                "code": "MODEL_UNAVAILABLE",
                "message": "The selected ONNX model could not be loaded.",
            },
        }
