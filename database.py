import sqlite3
import os
from datetime import datetime, date, timedelta

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "usage.db")


def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with get_conn() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS activity (
                id        INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT    NOT NULL,
                tool      TEXT    NOT NULL
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS suggestions (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT    NOT NULL,
                content    TEXT    NOT NULL
            )
        """)
        conn.commit()


def save_suggestion(content: str):
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO suggestions (created_at, content) VALUES (?, ?)",
            (datetime.now().isoformat(timespec="seconds"), content),
        )
        conn.commit()


def get_suggestions():
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT id, created_at, content FROM suggestions ORDER BY created_at DESC"
        ).fetchall()
    return [dict(r) for r in rows]


def delete_suggestion(suggestion_id: int):
    with get_conn() as conn:
        conn.execute("DELETE FROM suggestions WHERE id = ?", (suggestion_id,))
        conn.commit()


def log_activity(tool: str):
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO activity (timestamp, tool) VALUES (?, ?)",
            (datetime.now().isoformat(timespec="seconds"), tool),
        )
        conn.commit()


def get_today_summary():
    today = date.today().isoformat()
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT tool, COUNT(*) * 5 AS seconds
            FROM activity
            WHERE DATE(timestamp) = ?
            GROUP BY tool
            ORDER BY seconds DESC
            """,
            (today,),
        ).fetchall()
    return {row["tool"]: row["seconds"] for row in rows}


def get_daily_breakdown(days: int = 30):
    cutoff = (date.today() - timedelta(days=days - 1)).isoformat()
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT DATE(timestamp) AS day, tool, COUNT(*) * 5 AS seconds
            FROM activity
            WHERE DATE(timestamp) >= ?
            GROUP BY day, tool
            ORDER BY day, tool
            """,
            (cutoff,),
        ).fetchall()
    return [dict(r) for r in rows]


def get_range_breakdown(start: str, end: str):
    """Return daily breakdown between two ISO date strings (inclusive)."""
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT DATE(timestamp) AS day, tool, COUNT(*) * 5 AS seconds
            FROM activity
            WHERE DATE(timestamp) BETWEEN ? AND ?
            GROUP BY day, tool
            ORDER BY day, tool
            """,
            (start, end),
        ).fetchall()
    return [dict(r) for r in rows]


def get_range_summary(start: str, end: str):
    """Return per-tool totals across a date range."""
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT tool, COUNT(*) * 5 AS seconds
            FROM activity
            WHERE DATE(timestamp) BETWEEN ? AND ?
            GROUP BY tool
            ORDER BY seconds DESC
            """,
            (start, end),
        ).fetchall()
    return {row["tool"]: row["seconds"] for row in rows}


def get_all_tools():
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT DISTINCT tool FROM activity ORDER BY tool"
        ).fetchall()
    return [r["tool"] for r in rows]
