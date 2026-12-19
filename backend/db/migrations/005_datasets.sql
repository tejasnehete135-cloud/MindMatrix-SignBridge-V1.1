CREATE TABLE datasets (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  identifier TEXT NOT NULL UNIQUE COLLATE NOCASE,
  name TEXT NOT NULL,
  description TEXT NOT NULL DEFAULT '',
  status TEXT NOT NULL DEFAULT 'draft'
    CHECK (status IN ('draft', 'active', 'archived')),
  version INTEGER NOT NULL DEFAULT 1,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE dataset_categories (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  dataset_id INTEGER NOT NULL,
  identifier TEXT NOT NULL COLLATE NOCASE,
  label TEXT NOT NULL,
  description TEXT NOT NULL DEFAULT '',
  status TEXT NOT NULL DEFAULT 'active'
    CHECK (status IN ('active', 'archived')),
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (dataset_id) REFERENCES datasets(id) ON DELETE CASCADE,
  UNIQUE (dataset_id, identifier)
);

CREATE TABLE dataset_collection_sessions (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  session_uuid TEXT NOT NULL UNIQUE,
  dataset_id INTEGER NOT NULL,
  category_id INTEGER NOT NULL,
  status TEXT NOT NULL DEFAULT 'active'
    CHECK (status IN ('active', 'stopped')),
  started_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  stopped_at TEXT,
  sample_count INTEGER NOT NULL DEFAULT 0,
  FOREIGN KEY (dataset_id) REFERENCES datasets(id) ON DELETE CASCADE,
  FOREIGN KEY (category_id) REFERENCES dataset_categories(id)
);

CREATE TABLE dataset_samples (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  sample_uuid TEXT NOT NULL UNIQUE,
  dataset_id INTEGER NOT NULL,
  category_id INTEGER,
  collection_session_id INTEGER,
  handedness TEXT NOT NULL CHECK (handedness IN ('Left', 'Right')),
  features_json TEXT NOT NULL,
  feature_schema_version TEXT NOT NULL DEFAULT 'phase8-63-v1',
  status TEXT NOT NULL DEFAULT 'pending'
    CHECK (status IN ('pending', 'approved', 'rejected')),
  is_duplicate INTEGER NOT NULL DEFAULT 0,
  review_note TEXT NOT NULL DEFAULT '',
  collected_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  reviewed_at TEXT,
  original_category_id INTEGER,
  FOREIGN KEY (dataset_id) REFERENCES datasets(id) ON DELETE CASCADE,
  FOREIGN KEY (category_id) REFERENCES dataset_categories(id),
  FOREIGN KEY (original_category_id) REFERENCES dataset_categories(id),
  FOREIGN KEY (collection_session_id)
    REFERENCES dataset_collection_sessions(id)
);

CREATE TABLE dataset_review_history (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  sample_id INTEGER NOT NULL,
  action TEXT NOT NULL
    CHECK (action IN ('approved', 'rejected', 'reassigned')),
  from_category_id INTEGER,
  to_category_id INTEGER,
  note TEXT NOT NULL DEFAULT '',
  reviewed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (sample_id) REFERENCES dataset_samples(id) ON DELETE CASCADE,
  FOREIGN KEY (from_category_id) REFERENCES dataset_categories(id),
  FOREIGN KEY (to_category_id) REFERENCES dataset_categories(id)
);

CREATE TABLE dataset_exports (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  dataset_id INTEGER NOT NULL,
  version INTEGER NOT NULL,
  sample_count INTEGER NOT NULL,
  category_count INTEGER NOT NULL,
  train_ratio INTEGER NOT NULL,
  validation_ratio INTEGER NOT NULL,
  test_ratio INTEGER NOT NULL,
  random_seed INTEGER NOT NULL,
  output_dir TEXT NOT NULL,
  metadata_json TEXT NOT NULL,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (dataset_id) REFERENCES datasets(id) ON DELETE CASCADE,
  UNIQUE (dataset_id, version)
);

CREATE INDEX dataset_categories_dataset_idx
  ON dataset_categories(dataset_id);
CREATE INDEX dataset_sessions_dataset_status_idx
  ON dataset_collection_sessions(dataset_id, status);
CREATE INDEX dataset_samples_dataset_status_idx
  ON dataset_samples(dataset_id, status);
CREATE INDEX dataset_samples_category_idx
  ON dataset_samples(category_id);
CREATE INDEX dataset_review_sample_idx
  ON dataset_review_history(sample_id);
CREATE INDEX dataset_exports_dataset_idx
  ON dataset_exports(dataset_id);
