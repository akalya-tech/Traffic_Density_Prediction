
"""Storage for TRAFFIX monitoring locations and camera detection readings (SQLite).

This file contains no Streamlit code, so it can also be tested on its own.
The database file is created automatically at data/traffix.db.
"""

import json
import sqlite3
from contextlib import closing
from datetime import datetime
from pathlib import Path


DB_PATH = Path(__file__).resolve().parent / "data" / "traffix.db"

STATUSES = ["Planned", "Active", "Inactive"]
SOURCES = ["live", "snapshot", "upload"]

DEFAULT_LOCATIONS = [
    "Erode Bus Stand",
    "Perundurai Road",
    "Brough Road",
    "Gobichettipalayam Road",
]


class LocationError(Exception):
    """Raised with a message that is safe to show to the user."""


def _connect():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


# ======================= DATABASE INITIALIZATION =======================

def init_db():
    """Create tables and safely insert default locations."""

    with closing(_connect()) as conn:

        conn.execute("""
            CREATE TABLE IF NOT EXISTS locations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE COLLATE NOCASE,
                description TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL DEFAULT 'Planned',
                created_at TEXT NOT NULL
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS detections (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                location_id INTEGER NOT NULL,
                recorded_at TEXT NOT NULL,
                source TEXT NOT NULL,
                total INTEGER NOT NULL,
                breakdown TEXT NOT NULL DEFAULT '{}'
            )
        """)

        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_detections_location
            ON detections (location_id, recorded_at)
        """)

        # INSERT OR IGNORE prevents duplicate default locations.
        now = datetime.now().isoformat(timespec="seconds")

        conn.executemany(
            """
            INSERT OR IGNORE INTO locations
            (name, description, status, created_at)
            VALUES (?, '', 'Planned', ?)
            """,
            [(name, now) for name in DEFAULT_LOCATIONS],
        )

        conn.commit()


# ======================= VALIDATION =======================

def _clean(name, description, status):

    name = (name or "").strip()
    description = (description or "").strip()

    if not name:
        raise LocationError("Location name is required.")

    if len(name) > 80:
        raise LocationError(
            "Location name must be 80 characters or fewer."
        )

    if len(description) > 300:
        raise LocationError(
            "Description must be 300 characters or fewer."
        )

    if status not in STATUSES:
        raise LocationError("Choose a valid status.")

    return name, description, status


# ======================= LOCATION CRUD =======================

def list_locations():

    with closing(_connect()) as conn:
        rows = conn.execute(
            """
            SELECT id, name, description, status, created_at
            FROM locations
            ORDER BY name
            """
        ).fetchall()

    return [dict(row) for row in rows]


def get_location(location_id):

    with closing(_connect()) as conn:
        row = conn.execute(
            """
            SELECT id, name, description, status, created_at
            FROM locations
            WHERE id = ?
            """,
            (location_id,),
        ).fetchone()

    return dict(row) if row else None


def add_location(name, description, status):

    name, description, status = _clean(
        name, description, status
    )

    try:
        with closing(_connect()) as conn:

            conn.execute(
                """
                INSERT INTO locations
                (name, description, status, created_at)
                VALUES (?, ?, ?, ?)
                """,
                (
                    name,
                    description,
                    status,
                    datetime.now().isoformat(timespec="seconds"),
                ),
            )

            conn.commit()

    except sqlite3.IntegrityError:
        raise LocationError(
            f'A location named "{name}" already exists.'
        )


def update_location(location_id, name, description, status):

    name, description, status = _clean(
        name, description, status
    )

    try:
        with closing(_connect()) as conn:

            cur = conn.execute(
                """
                UPDATE locations
                SET name = ?, description = ?, status = ?
                WHERE id = ?
                """,
                (name, description, status, location_id),
            )

            conn.commit()

    except sqlite3.IntegrityError:
        raise LocationError(
            f'A location named "{name}" already exists.'
        )

    if cur.rowcount == 0:
        raise LocationError(
            "That location no longer exists."
        )


def delete_location(location_id):
    """Delete a location and its saved camera readings."""

    with closing(_connect()) as conn:

        conn.execute(
            "DELETE FROM detections WHERE location_id = ?",
            (location_id,),
        )

        cur = conn.execute(
            "DELETE FROM locations WHERE id = ?",
            (location_id,),
        )

        conn.commit()

    if cur.rowcount == 0:
        raise LocationError(
            "That location no longer exists."
        )


# ======================= CAMERA READINGS =======================

def add_detection(location_id, source, counts):
    """Save one vehicle detection reading and return its total."""

    if source not in SOURCES:
        raise LocationError("Unknown reading source.")

    counts = {
        str(name): int(number)
        for name, number in dict(counts).items()
    }

    total = sum(counts.values())

    with closing(_connect()) as conn:

        location = conn.execute(
            "SELECT 1 FROM locations WHERE id = ?",
            (location_id,),
        ).fetchone()

        if not location:
            raise LocationError(
                "That location no longer exists."
            )

        conn.execute(
            """
            INSERT INTO detections
            (location_id, recorded_at, source, total, breakdown)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                location_id,
                datetime.now().isoformat(timespec="seconds"),
                source,
                total,
                json.dumps(counts),
            ),
        )

        conn.execute(
            """
            UPDATE locations
            SET status = 'Active'
            WHERE id = ? AND status = 'Planned'
            """,
            (location_id,),
        )

        conn.commit()

    return total


def list_detections(location_id=None, limit=None):
    """Return newest camera readings first."""

    query = """
        SELECT
            d.id,
            d.location_id,
            l.name AS location_name,
            d.recorded_at,
            d.source,
            d.total,
            d.breakdown
        FROM detections d
        JOIN locations l ON l.id = d.location_id
    """

    params = []

    if location_id:
        query += " WHERE d.location_id = ?"
        params.append(location_id)

    query += " ORDER BY d.recorded_at DESC, d.id DESC"

    if limit:
        query += " LIMIT ?"
        params.append(int(limit))

    with closing(_connect()) as conn:
        rows = conn.execute(query, params).fetchall()

    result = []

    for row in rows:
        item = dict(row)
        item["breakdown"] = json.loads(
            item["breakdown"] or "{}"
        )
        result.append(item)

    return result


def location_summary():
    """Return traffic reading statistics for each location."""

    with closing(_connect()) as conn:

        rows = conn.execute("""
            SELECT
                l.id,
                l.name,
                l.status,
                COUNT(d.id) AS readings,
                AVG(d.total) AS avg_total,
                MAX(d.total) AS peak_total,
                MAX(d.recorded_at) AS last_reading
            FROM locations l
            LEFT JOIN detections d
                ON d.location_id = l.id
            GROUP BY l.id
            ORDER BY l.name
        """).fetchall()

    return [dict(row) for row in rows]


def vehicle_type_totals(location_id=None):
    """Return total detected vehicles by type."""

    query = "SELECT breakdown FROM detections"
    params = []

    if location_id:
        query += " WHERE location_id = ?"
        params.append(location_id)

    totals = {}

    with closing(_connect()) as conn:

        rows = conn.execute(
            query, params
        ).fetchall()

        for row in rows:

            breakdown = json.loads(
                row["breakdown"] or "{}"
            )

            for name, number in breakdown.items():

                totals[name] = (
                    totals.get(name, 0) + int(number)
                )

    return totals


def delete_detections(location_id):
    """Delete all saved readings for one location."""

    with closing(_connect()) as conn:

        cur = conn.execute(
            "DELETE FROM detections WHERE location_id = ?",
            (location_id,),
        )

        conn.commit()

    return cur.rowcount
