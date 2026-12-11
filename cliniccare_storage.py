"""SQLite persistence for ClinicCare. No XAMPP/MySQL service required."""
from __future__ import annotations
import json
import os
import shutil
import sqlite3
from datetime import datetime
from pathlib import Path

APP_NAME = "ClinicCare"

#C:\Users\YourWindowsUsername\AppData\Local\ClinicCare\

def app_data_dir() -> Path:
    # Flet may provide a platform-specific persistent app-data directory.
    configured = os.environ.get("FLET_APP_STORAGE_DATA")
    if configured:
        root = Path(configured).expanduser()
    elif os.name == "nt":
        root = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData/Local"))
    elif _platform() == "darwin":
        root = Path.home() / "Library/Application Support"
    else:
        root = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share"))
    path = root / APP_NAME
    path.mkdir(parents=True, exist_ok=True)
    return path

def _platform():
    import sys
    return sys.platform

def database_path() -> Path:
    return app_data_dir() / "cliniccare.db"

def documents_dir() -> Path:
    path = app_data_dir() / "Documents"
    for folder in ("patients", "consultations", "reports", "backups"):
        (path / folder).mkdir(parents=True, exist_ok=True)
    return path

def connect():
    con = sqlite3.connect(database_path(), timeout=30)
    con.execute("PRAGMA foreign_keys = ON")
    con.execute("PRAGMA busy_timeout = 30000")
    con.execute("PRAGMA journal_mode = WAL")
    return con

def initialize():
    with connect() as con:
        con.execute("""
            CREATE TABLE IF NOT EXISTS app_state (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                payload TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
        """)

def load_state():
    initialize()
    with connect() as con:
        row = con.execute("SELECT payload FROM app_state WHERE id=1").fetchone()
    return json.loads(row[0]) if row else None

def save_state(payload: dict):
    initialize()
    encoded = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    with connect() as con:
        con.execute("""
            INSERT INTO app_state(id, payload, updated_at) VALUES(1, ?, ?)
            ON CONFLICT(id) DO UPDATE SET payload=excluded.payload, updated_at=excluded.updated_at
        """, (encoded, datetime.now().isoformat(timespec="seconds")))

def backup_database() -> Path:
    initialize()
    target_dir = documents_dir() / "backups"
    target = target_dir / f"cliniccare-backup-{datetime.now():%Y%m%d-%H%M%S}.db"
    with connect() as source, sqlite3.connect(target) as destination:
        source.backup(destination)
    return target
