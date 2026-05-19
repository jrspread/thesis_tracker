import sqlite3
import json
from datetime import datetime
from pathlib import Path

DB_PATH = Path(__file__).parent / "evidence.db"


def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with get_conn() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS searches (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ticker TEXT NOT NULL,
                thesis TEXT NOT NULL,
                searched_at TEXT NOT NULL
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS evidence (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                search_id INTEGER NOT NULL REFERENCES searches(id),
                title TEXT,
                url TEXT,
                snippet TEXT,
                verdict TEXT NOT NULL,  -- CONFIRMING | DISPROVING | NEUTRAL
                reasoning TEXT,
                published_date TEXT
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS summaries (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                search_id INTEGER NOT NULL REFERENCES searches(id),
                overall_verdict TEXT,
                summary TEXT
            )
        """)


def save_search(ticker: str, thesis: str) -> int:
    with get_conn() as conn:
        cur = conn.execute(
            "INSERT INTO searches (ticker, thesis, searched_at) VALUES (?, ?, ?)",
            (ticker.upper(), thesis, datetime.utcnow().isoformat()),
        )
        return cur.lastrowid


def save_evidence(search_id: int, items: list[dict]):
    with get_conn() as conn:
        conn.executemany(
            """INSERT INTO evidence
               (search_id, title, url, snippet, verdict, reasoning, published_date)
               VALUES (:search_id, :title, :url, :snippet, :verdict, :reasoning, :published_date)""",
            [{**item, "search_id": search_id} for item in items],
        )


def save_summary(search_id: int, overall_verdict: str, summary: str):
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO summaries (search_id, overall_verdict, summary) VALUES (?, ?, ?)",
            (search_id, overall_verdict, summary),
        )


def get_history(ticker: str | None = None, limit: int = 20) -> list[dict]:
    query = """
        SELECT s.id, s.ticker, s.thesis, s.searched_at,
               su.overall_verdict, su.summary,
               COUNT(e.id) as evidence_count
        FROM searches s
        LEFT JOIN summaries su ON su.search_id = s.id
        LEFT JOIN evidence e ON e.search_id = s.id
        {where}
        GROUP BY s.id
        ORDER BY s.searched_at DESC
        LIMIT ?
    """
    where = "WHERE s.ticker = ?" if ticker else ""
    params = ([ticker.upper(), limit] if ticker else [limit])
    with get_conn() as conn:
        rows = conn.execute(query.format(where=where), params).fetchall()
        return [dict(r) for r in rows]


def get_search_evidence(search_id: int) -> list[dict]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM evidence WHERE search_id = ? ORDER BY verdict",
            (search_id,),
        ).fetchall()
        return [dict(r) for r in rows]
