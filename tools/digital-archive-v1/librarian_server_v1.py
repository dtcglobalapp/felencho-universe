import os
import re
import json
import time
import hmac
import sqlite3

from pathlib import Path
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit, parse_qs

VERSION = "1.0.0"

ROOT = Path(os.environ.get(
    "FELENCHO_ARCHIVE_ROOT",
    str(Path.home() / "FELENCHO_BIBLIOTECA")
)).resolve()

DB = ROOT / "13_BASE_DE_DATOS" / "felencho_archive.db"

HOST = "127.0.0.1"
PORT = 7898

TOKEN = os.environ.get("FELENCHO_LIBRARIAN_TOKEN", "")

if len(TOKEN) < 32:
    raise SystemExit("ERROR: clave privada requerida")

if not DB.is_file():
    raise SystemExit("ERROR: base de datos no encontrada")


def connect():
    conn = sqlite3.connect(
        DB.as_uri() + "?mode=ro",
        uri=True,
        timeout=5
    )
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA query_only = ON")
    return conn


def statistics():
    with closing(connect()) as conn:
        documents = conn.execute(
            "SELECT COUNT(*) FROM documents"
        ).fetchone()[0]

        episodes = conn.execute(
            "SELECT COUNT(*) FROM episodes"
        ).fetchone()[0]

        categories = conn.execute("""
            SELECT category, COUNT(*) AS total
            FROM documents
            GROUP BY category
        """).fetchall()

    return {
        "documents": documents,
        "episodes": episodes,
        "categories": [dict(row) for row in categories]
    }


def search(query):
    words = re.findall(r"\w+", query, re.UNICODE)[:30]

    if not words:
        return []

    expression = " OR ".join(
        '"' + word + '"' for word in words
    )

    with closing(connect()) as conn:
        rows = conn.execute("""
            SELECT
                d.id,
                d.title,
                d.category,
                d.relative_path,
                d.source,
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
        """, (expression,)).fetchall()

    return [dict(row) for row in rows]


class LibrarianHandler(BaseHTTPRequestHandler):

    def log_message(self, *args):
        pass

    def respond(self, status, data):
        body = json.dumps(
            data,
            ensure_ascii=False
        ).encode("utf-8")

        self.send_response(status)
        self.send_header(
            "Content-Type",
            "application/json; charset=utf-8"
        )
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):

        auth = self.headers.get("Authorization", "")

        if not hmac.compare_digest(
            auth.encode("utf-8"),
            ("Bearer " + TOKEN).encode("utf-8")
        ):
            self.respond(401, {"error": "Unauthorized"})
            return

        route = urlsplit(self.path)
        start = time.perf_counter()

        try:

            if route.path == "/health":

                with closing(connect()) as conn:
                    conn.execute(
                        "SELECT COUNT(*) FROM documents"
                    ).fetchone()

                self.respond(200, {
                    "status": "ok",
                    "service": "Felencho Librarian",
                    "version": VERSION,
                    "database": "online",
                    "mode": "read-only"
                })

            elif route.path == "/stats":

                self.respond(200, statistics())

            elif route.path == "/search":

                query = parse_qs(route.query).get(
                    "q", [""]
                )[0].strip()

                if not query or len(query) > 500:
                    self.respond(400, {
                        "error": "Invalid query"
                    })
                    return

                results = search(query)

                self.respond(200, {
                    "query": query,
                    "total": len(results),
                    "elapsed_ms": round(
                        (time.perf_counter() - start) * 1000,
                        2
                    ),
                    "results": results
                })

            else:
                self.respond(404, {
                    "error": "Route not found"
                })

        except Exception as exc:
            print("SERVER ERROR:", type(exc).__name__)
            self.respond(500, {
                "error": "Internal server error"
            })


if __name__ == "__main__":

    print("=== FELENCHO LIBRARIAN SERVER ===")
    print("VERSION:", VERSION)
    print("HOST:", HOST)
    print("PORT:", PORT)
    print("MODE: READ ONLY")
    print("AUTHENTICATION: ENABLED")

    with ThreadingHTTPServer(
        (HOST, PORT),
        LibrarianHandler
    ) as server:
        print("STATUS: ONLINE", flush=True)

        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print("\nSTATUS: OFFLINE")
