"""ذخیره‌سازی سادهٔ گیاهان و بررسی‌ها در SQLite."""

from __future__ import annotations

import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any, Iterator


PROJECT_ROOT = Path(__file__).resolve().parent
DEFAULT_DB_PATH = PROJECT_ROOT / "data" / "gdoctor.db"


def database_path() -> Path:
    configured = os.environ.get("GDOCTOR_DB_PATH", "").strip()
    return Path(configured).expanduser() if configured else DEFAULT_DB_PATH


@contextmanager
def _connection() -> Iterator[sqlite3.Connection]:
    path = database_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path, timeout=15)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def initialize_database() -> None:
    """Create tables when the app starts; safe to call on every run."""
    with _connection() as connection:
        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS plants (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                plant_type TEXT NOT NULL,
                watering TEXT NOT NULL DEFAULT '',
                light TEXT NOT NULL DEFAULT '',
                care_notes TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS checks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                plant_id INTEGER NOT NULL,
                checked_at TEXT NOT NULL,
                file_name TEXT NOT NULL DEFAULT '',
                result_label TEXT NOT NULL,
                green_percent INTEGER NOT NULL,
                yellow_percent INTEGER NOT NULL,
                brown_percent INTEGER NOT NULL,
                summary TEXT NOT NULL,
                recommendations TEXT NOT NULL,
                observations TEXT NOT NULL DEFAULT '{}',
                possible_causes TEXT NOT NULL DEFAULT '[]',
                attention INTEGER NOT NULL DEFAULT 0,
                FOREIGN KEY (plant_id) REFERENCES plants(id) ON DELETE CASCADE
            );
            CREATE INDEX IF NOT EXISTS idx_checks_plant_time
            ON checks (plant_id, checked_at DESC, id DESC);
            """
        )
        columns = {
            row["name"] for row in connection.execute("PRAGMA table_info(checks)").fetchall()
        }
        if "observations" not in columns:
            connection.execute(
                "ALTER TABLE checks ADD COLUMN observations TEXT NOT NULL DEFAULT '{}'"
            )
        if "possible_causes" not in columns:
            connection.execute(
                "ALTER TABLE checks ADD COLUMN possible_causes TEXT NOT NULL DEFAULT '[]'"
            )
        attention_added = "attention" not in columns
        if attention_added:
            connection.execute(
                "ALTER TABLE checks ADD COLUMN attention INTEGER NOT NULL DEFAULT 0"
            )
            # Retain the old dashboard signal for records created before symptom reviews.
            connection.execute(
                "UPDATE checks SET attention = 1 WHERE yellow_percent + brown_percent >= 18"
            )


def _now() -> str:
    return datetime.now().astimezone().strftime("%Y-%m-%d %H:%M %z")


def add_plant(name: str, plant_type: str, watering: str, light: str, care_notes: str) -> int:
    with _connection() as connection:
        cursor = connection.execute(
            """INSERT INTO plants (name, plant_type, watering, light, care_notes, created_at)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (name, plant_type, watering, light, care_notes, _now()),
        )
        return int(cursor.lastrowid)


def add_check(
    plant_id: int,
    file_name: str,
    result_label: str,
    green_percent: int,
    yellow_percent: int,
    brown_percent: int,
    summary: str,
    recommendations: list[str],
    observations: dict[str, Any] | None = None,
    possible_causes: list[dict[str, Any]] | None = None,
    attention: bool = False,
) -> int:
    with _connection() as connection:
        cursor = connection.execute(
            """INSERT INTO checks (
                   plant_id, checked_at, file_name, result_label, green_percent,
                   yellow_percent, brown_percent, summary, recommendations,
                   observations, possible_causes, attention
               ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                plant_id,
                _now(),
                file_name,
                result_label,
                green_percent,
                yellow_percent,
                brown_percent,
                summary,
                json.dumps(recommendations, ensure_ascii=False),
                json.dumps(observations or {}, ensure_ascii=False),
                json.dumps(possible_causes or [], ensure_ascii=False),
                int(attention),
            ),
        )
        return int(cursor.lastrowid)


def get_plants() -> list[dict[str, Any]]:
    with _connection() as connection:
        rows = connection.execute(
            """SELECT p.*,
                      latest.result_label AS latest_label,
                      latest.checked_at AS last_checked,
                      (SELECT COUNT(*) FROM checks c WHERE c.plant_id = p.id) AS check_count
               FROM plants p
               LEFT JOIN checks latest ON latest.id = (
                   SELECT c2.id FROM checks c2 WHERE c2.plant_id = p.id
                   ORDER BY c2.checked_at DESC, c2.id DESC LIMIT 1
               )
               ORDER BY p.created_at DESC, p.id DESC"""
        ).fetchall()
        return [dict(row) for row in rows]


def get_checks(plant_id: int | None = None) -> list[dict[str, Any]]:
    query = """SELECT c.*, p.name AS plant_name, p.plant_type AS plant_type
               FROM checks c JOIN plants p ON p.id = c.plant_id"""
    params: tuple[Any, ...] = ()
    if plant_id is not None:
        query += " WHERE c.plant_id = ?"
        params = (plant_id,)
    query += " ORDER BY c.checked_at DESC, c.id DESC"
    with _connection() as connection:
        rows = connection.execute(query, params).fetchall()
    checks = [dict(row) for row in rows]
    for check in checks:
        for column, expected_type, default in (
            ("recommendations", list, []),
            ("observations", dict, {}),
            ("possible_causes", list, []),
        ):
            try:
                parsed = json.loads(check[column])
                check[column] = parsed if isinstance(parsed, expected_type) else default
            except (TypeError, json.JSONDecodeError):
                check[column] = default
        check["attention"] = bool(check.get("attention", 0))
    return checks


def get_statistics() -> dict[str, int]:
    with _connection() as connection:
        plants_count = int(connection.execute("SELECT COUNT(*) FROM plants").fetchone()[0])
        checks_count = int(connection.execute("SELECT COUNT(*) FROM checks").fetchone()[0])
        needs_attention = int(
            connection.execute(
                """SELECT COUNT(*) FROM plants p
                   JOIN checks c ON c.id = (
                       SELECT c2.id FROM checks c2 WHERE c2.plant_id = p.id
                       ORDER BY c2.checked_at DESC, c2.id DESC LIMIT 1
                   )
                   WHERE c.attention = 1"""
            ).fetchone()[0]
        )
    return {"plants": plants_count, "checks": checks_count, "needs_attention": needs_attention}
