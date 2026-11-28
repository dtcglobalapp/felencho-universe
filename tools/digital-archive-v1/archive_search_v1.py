import sqlite3
import sys
import time
import re
from pathlib import Path

ROOT = Path.home() / "FELENCHO_BIBLIOTECA"
DB = ROOT / "13_BASE_DE_DATOS" / "felencho_archive.db"

query = " ".join(sys.argv[1:]).strip()

if not query:
    print("Uso: archive_search_v1.py consulta")
    raise SystemExit(1)

words = re.findall(r"\w+", query, re.UNICODE)[:30]

if not words:
    print("Consulta sin palabras validas.")
    raise SystemExit(1)

fts_query = " OR ".join('"' + word + '"' for word in words)

start = time.perf_counter()

with sqlite3.connect(DB.as_uri() + "?mode=ro", uri=True) as conn:
    conn.row_factory = sqlite3.Row

    results = conn.execute("""
        SELECT
            d.id,
            d.title,
            d.category,
            d.relative_path,
            d.sha256,
            snippet(
                knowledge_search,
                4,
                '[',
                ']',
                ' ... ',
                48
            ) AS excerpt,
            bm25(knowledge_search) AS score
        FROM knowledge_search
        JOIN documents d
            ON d.id = knowledge_search.document_id
        WHERE knowledge_search MATCH ?
        ORDER BY score
        LIMIT 10
    """, (fts_query,)).fetchall()

elapsed = (time.perf_counter() - start) * 1000

print("=== FELENCHO LIBRARIAN SEARCH V1 ===")
print("CONSULTA:", query)
print("RESULTADOS:", len(results))
print("TIEMPO:", round(elapsed, 2), "ms")

for number, row in enumerate(results, 1):
    print("\n=== RESULTADO", number, "===")
    print("TITULO:", row["title"])
    print("CATEGORIA:", row["category"])
    print("FUENTE:", row["relative_path"])
    print("DOCUMENTO ID:", row["id"])
    print("SHA256:", row["sha256"])
    print("CONTENIDO:", row["excerpt"])

if not results:
    print("No se encontro conocimiento relacionado.")

print("\n=== CONSULTA FINALIZADA ===")
