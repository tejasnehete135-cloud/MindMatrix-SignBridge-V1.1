CREATE TABLE users (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  display_name TEXT NOT NULL,
  email TEXT UNIQUE COLLATE NOCASE,
  password_hash TEXT,
  is_guest INTEGER NOT NULL DEFAULT 0,
  role TEXT NOT NULL DEFAULT 'user',
  needs_hearing INTEGER NOT NULL DEFAULT 0,
  needs_speech INTEGER NOT NULL DEFAULT 0,
  needs_notes TEXT,
  languages TEXT NOT NULL DEFAULT '["en"]',
  onboarding_step TEXT NOT NULL DEFAULT 'disability',
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
