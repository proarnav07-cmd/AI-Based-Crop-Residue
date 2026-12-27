"""SQLite history storage with approval enforcement."""

from pathlib import Path
import json
import sqlite3


DB_PATH = Path(__file__).parent / "data" / "history.sqlite"


def connect_db(path=None):
    db_path = Path(path or DB_PATH)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS plans (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            farmer_name TEXT NOT NULL,
            district TEXT NOT NULL,
            crop TEXT NOT NULL,
            plan_json TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    return conn


def save_plan(state, approved=False, path=None):
    """Save only if the user explicitly approved the final plan."""
    if not approved:
        raise PermissionError("Plan approval is required before saving.")
    conn = connect_db(path)
    try:
        info = state["input"]
        conn.execute(
            "INSERT INTO plans (farmer_name, district, crop, plan_json) VALUES (?, ?, ?, ?)",
            (
                info["farmer_name"],
                info["district"],
                info["crop"],
                json.dumps(state, ensure_ascii=False),
            ),
        )
        conn.commit()
    finally:
        conn.close()


def get_history(path=None):
    conn = connect_db(path)
    try:
        rows = conn.execute(
            "SELECT id, farmer_name, district, crop, plan_json, created_at "
            "FROM plans ORDER BY id DESC"
        ).fetchall()
        history = []
        for row in rows:
            item = dict(row)
            item["plan"] = json.loads(item.pop("plan_json"))
            history.append(item)
        return history
    finally:
        conn.close()
