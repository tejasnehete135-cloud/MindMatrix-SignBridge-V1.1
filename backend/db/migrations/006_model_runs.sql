CREATE TABLE model_runs (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  run_uuid TEXT NOT NULL UNIQUE,
  dataset_version TEXT NOT NULL,
  dataset_checksum TEXT NOT NULL,
  seed INTEGER NOT NULL,
  status TEXT NOT NULL
    CHECK (status IN ('running', 'completed', 'failed')),
  started_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  finished_at TEXT,
  checkpoint_path TEXT,
  log_json TEXT NOT NULL DEFAULT '{}'
);

CREATE TABLE model_versions (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  model_uuid TEXT NOT NULL UNIQUE,
  run_id INTEGER,
  version TEXT NOT NULL,
  dataset_version TEXT NOT NULL,
  dataset_checksum TEXT NOT NULL,
  labels_json TEXT NOT NULL,
  feature_schema_version TEXT NOT NULL DEFAULT 'phase8-63-v1',
  hyperparameters_json TEXT NOT NULL DEFAULT '{}',
  metrics_json TEXT NOT NULL DEFAULT '{}',
  onnx_path TEXT NOT NULL,
  status TEXT NOT NULL
    CHECK (status IN ('ready', 'failed', 'retired')),
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (run_id) REFERENCES model_runs(id)
);

CREATE TABLE model_metrics (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  model_version_id INTEGER NOT NULL,
  metric_name TEXT NOT NULL,
  class_label TEXT,
  metric_value REAL NOT NULL,
  details_json TEXT NOT NULL DEFAULT '{}',
  FOREIGN KEY (model_version_id) REFERENCES model_versions(id) ON DELETE CASCADE
);

CREATE TABLE active_model_pointer (
  id INTEGER PRIMARY KEY CHECK (id=1),
  model_version_id INTEGER,
  updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (model_version_id) REFERENCES model_versions(id)
);

INSERT OR IGNORE INTO active_model_pointer (id, model_version_id)
VALUES (1, NULL);

CREATE INDEX model_runs_status_idx ON model_runs(status);
CREATE INDEX model_versions_status_idx ON model_versions(status);
CREATE INDEX model_metrics_version_idx ON model_metrics(model_version_id);
