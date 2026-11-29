CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS images (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    original_name TEXT NOT NULL,
    stored_name TEXT NOT NULL UNIQUE,
    mime_type TEXT NOT NULL,
    width INTEGER NOT NULL,
    height INTEGER NOT NULL,
    size_bytes INTEGER NOT NULL,
    -- 'not tagged' (default, or tagging failed), 'processing', or 'tagged'. Set by the AI tagger (TS-17).
    tag_status TEXT NOT NULL DEFAULT 'not tagged',
    uploaded_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%d %H:%M:%f', 'now'))
);

CREATE INDEX IF NOT EXISTS idx_images_user_uploaded ON images (user_id, uploaded_at DESC);

-- One row per tag on an image. Names are stored trimmed and lower-case, so an image can't have "Dog" and "dog".
CREATE TABLE IF NOT EXISTS tags (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    image_id INTEGER NOT NULL REFERENCES images (id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    source TEXT NOT NULL DEFAULT 'manual' CHECK (source IN ('ai', 'manual')),
    confidence REAL,                       -- AI tags only, 0 to 1
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE (image_id, name)
);

-- Makes tag search fast: look up a name, then the images that have it.
CREATE INDEX IF NOT EXISTS idx_tags_name ON tags (name, image_id);

-- Password reset links (TS-12). Only a hash of the token is stored, so a leaked database can't be used to reset accounts.
CREATE TABLE IF NOT EXISTS password_resets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    token_hash TEXT NOT NULL UNIQUE,
    expires_at TEXT NOT NULL,              -- UTC, 'YYYY-MM-DD HH:MM:SS'
    used_at TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
