import sqlite3
from pathlib import Path

ROOT = Path.home() / "FELENCHO_BIBLIOTECA"
DB = ROOT / "13_BASE_DE_DATOS" / "felencho_archive.db"

with sqlite3.connect(DB) as conn:
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")

    conn.executescript("""
    CREATE TABLE IF NOT EXISTS episodes (
        id TEXT PRIMARY KEY,
        title TEXT NOT NULL,
        episode_date TEXT,
        description TEXT,
        status TEXT NOT NULL DEFAULT 'draft',
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    );

    CREATE TABLE IF NOT EXISTS documents (
        id TEXT PRIMARY KEY,
        title TEXT NOT NULL,
        description TEXT,
        category TEXT NOT NULL,
        topic TEXT,
        episode_id TEXT,
        participants TEXT,
        keywords TEXT,
        source TEXT,
        relative_path TEXT UNIQUE,
        sha256 TEXT,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (episode_id) REFERENCES episodes(id)
    );

    CREATE INDEX IF NOT EXISTS idx_documents_sha256
    ON documents(sha256);

    CREATE VIRTUAL TABLE IF NOT EXISTS knowledge_search
    USING fts5(
        document_id UNINDEXED,
        title,
        description,
        keywords,
        content,
        tokenize='unicode61 remove_diacritics 2'
    );

    CREATE TABLE IF NOT EXISTS system_info (
        key TEXT PRIMARY KEY,
        value TEXT NOT NULL
    );

    INSERT OR IGNORE INTO system_info
    VALUES ('system_name', 'Felencho Digital Archive');

    INSERT OR IGNORE INTO system_info
    VALUES ('schema_version', '1');

    INSERT OR IGNORE INTO system_info
    VALUES ('server_name', 'FelenchoPower');
    """)

    result = conn.execute("PRAGMA integrity_check").fetchone()[0]

    print("=== FELENCHO DIGITAL ARCHIVE V1 ===")
    print("BASE DE DATOS:", DB)
    print("INTEGRIDAD:", result)
    print("MOTOR DE BUSQUEDA: FTS5")
    print("EPISODIOS:", conn.execute(
        "SELECT COUNT(*) FROM episodes"
    ).fetchone()[0])
    print("DOCUMENTOS:", conn.execute(
        "SELECT COUNT(*) FROM documents"
    ).fetchone()[0])

    if result != "ok":
        raise RuntimeError("Error de integridad")

    print("CATALOGO CENTRAL: CREADO")

