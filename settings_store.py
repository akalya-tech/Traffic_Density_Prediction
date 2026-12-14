"""Per-user preferences and data-management helpers for TRAFFIX (SQLite).

This file contains no Streamlit code, so it can also be tested on its own.
It uses the same database file as location_store (data/traffix.db).
"""
import io
import json
import sqlite3
import tempfile
from contextlib import closing
from datetime import datetime, timedelta
from pathlib import Path

from PIL import Image, ImageOps

import location_store

GRANULARITIES = ["Daily", "Weekly", "Monthly"]
DEFAULTS = {
    "detect_conf": 0.25,          # Vehicle Detection confidence threshold
    "autosave_interval": 10,      # seconds between auto-saved camera readings
    "default_location_id": 0,     # 0 means no default location
    "trend_granularity": "Monthly",
}

AVATAR_SIZE = 256
MAX_AVATAR_BYTES = 5 * 1024 * 1024   # 5 MB upload limit


def _connect():
    path = Path(location_store.DB_PATH)  # read at call time so tests can point elsewhere
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS user_settings (
            username TEXT NOT NULL,
            key      TEXT NOT NULL,
            value    TEXT NOT NULL,
            PRIMARY KEY (username, key)
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS user_avatars (
            username   TEXT PRIMARY KEY,
            image      BLOB NOT NULL,
            updated_at TEXT NOT NULL
        )
        """
    )
    return conn


def _clean(values):
    """Return a complete, valid settings dict. Bad or missing values fall back to defaults."""
    out = dict(DEFAULTS)

    try:
        conf = float(values.get("detect_conf", DEFAULTS["detect_conf"]))
        conf = min(0.90, max(0.10, conf))
        out["detect_conf"] = round(round(conf / 0.05) * 0.05, 2)
    except (TypeError, ValueError):
        pass

    try:
        interval = int(values.get("autosave_interval", DEFAULTS["autosave_interval"]))
        interval = min(60, max(5, interval))
        out["autosave_interval"] = int(round(interval / 5) * 5)
    except (TypeError, ValueError):
        pass

    try:
        out["default_location_id"] = max(0, int(values.get("default_location_id", 0)))
    except (TypeError, ValueError):
        pass

    if values.get("trend_granularity") in GRANULARITIES:
        out["trend_granularity"] = values["trend_granularity"]

    return out


# ======================= preferences =======================
def get_settings(username):
    with closing(_connect()) as conn:
        rows = conn.execute(
            "SELECT key, value FROM user_settings WHERE username = ?", (username,)
        ).fetchall()
    stored = {}
    for row in rows:
        try:
            stored[row["key"]] = json.loads(row["value"])
        except ValueError:
            continue
    return _clean(stored)


def set_settings(username, values):
    merged = _clean({**get_settings(username), **values})
    with closing(_connect()) as conn:
        conn.executemany(
            "INSERT INTO user_settings (username, key, value) VALUES (?, ?, ?) "
            "ON CONFLICT(username, key) DO UPDATE SET value = excluded.value",
            [(username, key, json.dumps(value)) for key, value in merged.items()],
        )
        conn.commit()
    return merged


def reset_settings(username):
    with closing(_connect()) as conn:
        conn.execute("DELETE FROM user_settings WHERE username = ?", (username,))
        conn.commit()
    return dict(DEFAULTS)


# ======================= profile picture =======================
class AvatarError(Exception):
    """Raised with a message that is safe to show to the user."""


def process_avatar(raw):
    """Validate an uploaded image, crop it to a centred square and shrink it."""
    if len(raw) > MAX_AVATAR_BYTES:
        raise AvatarError("That image is larger than 5 MB. Please choose a smaller one.")
    try:
        img = Image.open(io.BytesIO(raw))
        img.load()
    except Exception:
        raise AvatarError("That file is not a valid image.")

    img = ImageOps.exif_transpose(img).convert("RGBA")
    background = Image.new("RGBA", img.size, (255, 255, 255, 255))  # transparent PNGs -> white
    img = Image.alpha_composite(background, img).convert("RGB")
    img = ImageOps.fit(img, (AVATAR_SIZE, AVATAR_SIZE), Image.LANCZOS)

    out = io.BytesIO()
    img.save(out, "JPEG", quality=90)
    return out.getvalue()


def get_avatar(username):
    """The user's profile picture as JPEG bytes, or None if they have not set one."""
    with closing(_connect()) as conn:
        row = conn.execute(
            "SELECT image FROM user_avatars WHERE username = ?", (username,)
        ).fetchone()
    return row["image"] if row else None


def set_avatar(username, raw):
    data = process_avatar(raw)
    with closing(_connect()) as conn:
        conn.execute(
            "INSERT INTO user_avatars (username, image, updated_at) VALUES (?, ?, ?) "
            "ON CONFLICT(username) DO UPDATE SET image = excluded.image, "
            "updated_at = excluded.updated_at",
            (username, data, datetime.now().isoformat(timespec="seconds")),
        )
        conn.commit()


def remove_avatar(username):
    with closing(_connect()) as conn:
        conn.execute("DELETE FROM user_avatars WHERE username = ?", (username,))
        conn.commit()


# ======================= data management =======================
def _count(conn, table):
    try:
        return conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
    except sqlite3.OperationalError:
        return 0


def storage_info():
    """Size of the database file and what is stored in it."""
    path = Path(location_store.DB_PATH)
    with closing(_connect()) as conn:
        locations = _count(conn, "locations")
        readings = _count(conn, "detections")
        try:
            oldest, newest = conn.execute(
                "SELECT MIN(recorded_at), MAX(recorded_at) FROM detections"
            ).fetchone()
        except sqlite3.OperationalError:
            oldest = newest = None
    return {
        "path": path,
        "size_bytes": path.stat().st_size if path.exists() else 0,
        "locations": locations,
        "readings": readings,
        "oldest": oldest,
        "newest": newest,
    }


def delete_readings(older_than_days=None):
    """Delete camera readings. None deletes all of them. Returns how many were removed."""
    with closing(_connect()) as conn:
        try:
            if older_than_days is None:
                cur = conn.execute("DELETE FROM detections")
            else:
                cutoff = (datetime.now() - timedelta(days=int(older_than_days))).isoformat(timespec="seconds")
                cur = conn.execute("DELETE FROM detections WHERE recorded_at < ?", (cutoff,))
        except sqlite3.OperationalError:
            return 0
        conn.commit()
    return cur.rowcount


def backup_bytes():
    """A consistent copy of the whole database as bytes, for download."""
    with tempfile.TemporaryDirectory() as tmp:
        target = Path(tmp) / "traffix_backup.db"
        with closing(sqlite3.connect(location_store.DB_PATH)) as src, \
                closing(sqlite3.connect(target)) as dst:
            src.backup(dst)
        return target.read_bytes()