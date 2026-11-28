import sqlite3
import hashlib
import uuid
from pathlib import Path

ROOT = Path.home() / "FELENCHO_BIBLIOTECA"
DB = ROOT / "13_BASE_DE_DATOS" / "felencho_archive.db"

CATEGORIES = [
    "01_GUIONES",
    "02_EPISODIOS",
    "05_INVESTIGACIONES",
    "07_MEMORIA_HISTORICA",
    "11_DOCUMENTACION_TECNICA"
]

EXTENSIONS = {".txt", ".md"}
MAX_SIZE = 5 * 1024 * 1024

indexed = 0
unchanged = 0
errors = 0

with sqlite3.connect(DB, timeout=15) as conn:
    conn.execute("PRAGMA foreign_keys = ON")

    for category in CATEGORIES:
        folder = ROOT / category

        for path in sorted(folder.rglob("*")):
            if not path.is_file():
                continue

            if path.suffix.lower() not in EXTENSIONS:
                continue

            try:
                if not path.resolve().is_relative_to(ROOT.resolve()):
                    continue

                if path.stat().st_size > MAX_SIZE:
                    print("OMITIDO |", path.name)
                    continue

                data = path.read_bytes()
                content = data.decode("utf-8-sig")
                digest = hashlib.sha256(data).hexdigest()
                relative = path.relative_to(ROOT).as_posix()

                old = conn.execute(
                    "SELECT id, sha256 FROM documents "
                    "WHERE relative_path = ?",
                    (relative,)
                ).fetchone()

                if old and old[1] == digest:
                    unchanged += 1
                    continue

                doc_id = old[0] if old else str(uuid.uuid4())
                title = path.stem.replace("_", " ")

                with conn:
                    conn.execute("""
                        INSERT INTO documents
                        (id, title, category, relative_path, sha256)
                        VALUES (?, ?, ?, ?, ?)
                        ON CONFLICT(relative_path) DO UPDATE SET
                            title = excluded.title,
                            category = excluded.category,
                            sha256 = excluded.sha256,
                            updated_at = CURRENT_TIMESTAMP
                    """, (doc_id, title, category, relative, digest))

                    conn.execute(
                        "DELETE FROM knowledge_search "
                        "WHERE document_id = ?", (doc_id,)
                    )

                    conn.execute("""
                        INSERT INTO knowledge_search
                        (document_id, title, content)
                        VALUES (?, ?, ?)
                    """, (doc_id, title, content))

                indexed += 1
                print("INDEXADO |", relative)

            except Exception as exc:
                errors += 1
                print("ERROR |", path.name, "|", exc)

    total = conn.execute(
        "SELECT COUNT(*) FROM documents"
    ).fetchone()[0]

    integrity = conn.execute(
        "PRAGMA integrity_check"
    ).fetchone()[0]

print("\n=== FELENCHO ARCHIVE INDEXER V1 ===")
print("INDEXADOS:", indexed)
print("SIN CAMBIOS:", unchanged)
print("ERRORES:", errors)
print("TOTAL DOCUMENTOS:", total)
print("INTEGRIDAD:", integrity)

if errors or integrity != "ok":
    raise SystemExit(1)
