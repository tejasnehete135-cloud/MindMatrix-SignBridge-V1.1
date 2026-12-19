import json
import uuid


def create_run(db, dataset_version, dataset_checksum, seed):
    run_uuid = uuid.uuid4().hex
    with db.connect() as connection:
        cursor = connection.execute(
            "INSERT INTO model_runs "
            "(run_uuid, dataset_version, dataset_checksum, seed, status) "
            "VALUES (?, ?, ?, ?, 'running')",
            (run_uuid, dataset_version, dataset_checksum, seed),
        )
        return cursor.lastrowid, run_uuid


def finish_run(db, run_id, status, checkpoint_path=None, log=None):
    with db.connect() as connection:
        connection.execute(
            "UPDATE model_runs "
            "SET status=?, finished_at=CURRENT_TIMESTAMP, "
            "checkpoint_path=?, log_json=? "
            "WHERE id=?",
            (
                status,
                checkpoint_path,
                json.dumps(log or {}, ensure_ascii=False),
                run_id,
            ),
        )


def register_model_version(
    db,
    run_id,
    version,
    dataset_version,
    dataset_checksum,
    labels,
    feature_schema_version,
    hyperparameters,
    metrics,
    onnx_path,
):
    model_uuid = uuid.uuid4().hex
    with db.connect() as connection:
        cursor = connection.execute(
            "INSERT INTO model_versions "
            "(model_uuid, run_id, version, dataset_version, dataset_checksum, "
            "labels_json, feature_schema_version, hyperparameters_json, "
            "metrics_json, onnx_path, status) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'ready')",
            (
                model_uuid,
                run_id,
                version,
                dataset_version,
                dataset_checksum,
                json.dumps(labels, ensure_ascii=False),
                feature_schema_version,
                json.dumps(hyperparameters, ensure_ascii=False),
                json.dumps(metrics, ensure_ascii=False),
                onnx_path,
            ),
        )
        model_version_id = cursor.lastrowid
        for name, value in metrics.items():
            if isinstance(value, (int, float)):
                connection.execute(
                    "INSERT INTO model_metrics "
                    "(model_version_id, metric_name, metric_value, details_json) "
                    "VALUES (?, ?, ?, '{}')",
                    (model_version_id, name, float(value)),
                )
        if "per_class" in metrics:
            for label, values in metrics["per_class"].items():
                if not isinstance(values, dict):
                    continue
                for metric_name, value in values.items():
                    if isinstance(value, (int, float)):
                        connection.execute(
                            "INSERT INTO model_metrics "
                            "(model_version_id, metric_name, class_label, "
                            "metric_value, details_json) "
                            "VALUES (?, ?, ?, ?, '{}')",
                            (
                                model_version_id,
                                metric_name,
                                label,
                                float(value),
                            ),
                        )
        return model_version_id, model_uuid


def list_model_versions(db):
    with db.connect() as connection:
        rows = connection.execute(
            "SELECT mv.*, "
            "(SELECT model_version_id FROM active_model_pointer WHERE id=1) "
            "AS active_model_version_id "
            "FROM model_versions mv "
            "ORDER BY mv.created_at DESC, mv.id DESC"
        ).fetchall()
        result = []
        for row in rows:
            item = dict(row)
            item["labels"] = json.loads(item["labels_json"])
            item["hyperparameters"] = json.loads(item["hyperparameters_json"])
            item["metrics"] = json.loads(item["metrics_json"])
            item["active"] = item["active_model_version_id"] == item["id"]
            result.append(item)
        return result


def get_model_metrics(db, model_version_id):
    with db.connect() as connection:
        row = connection.execute(
            "SELECT * FROM model_versions WHERE id=?",
            (model_version_id,),
        ).fetchone()
        if not row:
            return None
        item = dict(row)
        item["labels"] = json.loads(item["labels_json"])
        item["hyperparameters"] = json.loads(item["hyperparameters_json"])
        item["metrics"] = json.loads(item["metrics_json"])
        metric_rows = connection.execute(
            "SELECT * FROM model_metrics "
            "WHERE model_version_id=? "
            "ORDER BY class_label IS NULL DESC, metric_name, class_label",
            (model_version_id,),
        ).fetchall()
        item["metric_rows"] = [dict(metric) for metric in metric_rows]
        return item


def get_active_model(db):
    with db.connect() as connection:
        row = connection.execute(
            "SELECT mv.* FROM active_model_pointer pointer "
            "JOIN model_versions mv ON mv.id=pointer.model_version_id "
            "WHERE pointer.id=1 AND mv.status='ready'",
        ).fetchone()
        if not row:
            return None
        item = dict(row)
        item["labels"] = json.loads(item["labels_json"])
        item["hyperparameters"] = json.loads(item["hyperparameters_json"])
        item["metrics"] = json.loads(item["metrics_json"])
        return item


def set_active_model(db, model_version_id):
    with db.connect() as connection:
        row = connection.execute(
            "SELECT id FROM model_versions WHERE id=? AND status='ready'",
            (model_version_id,),
        ).fetchone()
        if not row:
            return False
        connection.execute(
            "UPDATE active_model_pointer "
            "SET model_version_id=?, updated_at=CURRENT_TIMESTAMP "
            "WHERE id=1",
            (model_version_id,),
        )
        return True
