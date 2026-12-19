CREATE TABLE IF NOT EXISTS platform_preferences (
  user_id INTEGER PRIMARY KEY,
  recognition_confidence_display INTEGER NOT NULL DEFAULT 1,
  sentence_auto_polish INTEGER NOT NULL DEFAULT 0,
  ui_theme TEXT NOT NULL DEFAULT 'dark'
    CHECK (ui_theme IN ('dark', 'light')),
  larger_text INTEGER NOT NULL DEFAULT 0,
  high_contrast INTEGER NOT NULL DEFAULT 0,
  reduced_motion INTEGER NOT NULL DEFAULT 0,
  history_opt_in INTEGER NOT NULL DEFAULT 0,
  updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS recognition_history_sessions (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  session_uuid TEXT NOT NULL UNIQUE,
  user_id INTEGER NOT NULL,
  recognized_signs_json TEXT NOT NULL,
  compiled_sentence TEXT NOT NULL DEFAULT '',
  started_at TEXT NOT NULL,
  ended_at TEXT NOT NULL,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS practice_attempts (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL,
  prompt_label TEXT NOT NULL,
  recognized_label TEXT,
  result TEXT NOT NULL CHECK (result IN ('matched', 'missed', 'not_recognized')),
  confidence REAL,
  attempted_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS feedback_notes (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL,
  note TEXT NOT NULL,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS recognition_history_user_created_idx
  ON recognition_history_sessions(user_id, created_at);
CREATE INDEX IF NOT EXISTS practice_attempts_user_attempted_idx
  ON practice_attempts(user_id, attempted_at);
CREATE INDEX IF NOT EXISTS feedback_notes_user_created_idx
  ON feedback_notes(user_id, created_at);
