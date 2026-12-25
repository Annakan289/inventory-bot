import sqlite3
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS employees (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    full_name TEXT NOT NULL,
    role TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS devices (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    inv_code TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    model TEXT NOT NULL,
    serial_number TEXT NOT NULL UNIQUE,
    location TEXT NOT NULL,
    responsible_id INTEGER REFERENCES employees(id),
    updated_at TEXT NOT NULL
);
"""

def connect(db_path: str) -> sqlite3.Connection:
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn

def init_db(db_path: str) -> None:
    with connect(db_path) as conn:
        conn.executescript(SCHEMA)
        count = conn.execute("SELECT COUNT(*) FROM employees").fetchone()[0]
        if count == 0:
            conn.executemany(
                "INSERT INTO employees (full_name, role) VALUES (?, ?)",
                [
                    ("Иванов Иван", "Системный администратор"),
                    ("Петрова Анна", "Инженер поддержки"),
                    ("Сидоров Пётр", "Завхоз"),
                ],
            )

def create_device(db_path: str, name: str, model: str, serial: str, location: str, responsible_id: int) -> str:
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with connect(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO devices (inv_code, name, model, serial_number, location, responsible_id, updated_at)
            VALUES ('TEMP', ?, ?, ?, ?, ?, ?)
            """,
            (name, model, serial, location, responsible_id, now),
        )
        device_id = cur.lastrowid
        inv_code = f"INV-{device_id:04d}"
        conn.execute("UPDATE devices SET inv_code = ? WHERE id = ?", (inv_code, device_id))
        return inv_code

def get_device_by_code(db_path: str, inv_code: str) -> sqlite3.Row | None:
    with connect(db_path) as conn:
        return conn.execute(
            """
            SELECT d.*, e.full_name AS responsible_name
            FROM devices d
            LEFT JOIN employees e ON e.id = d.responsible_id
            WHERE d.inv_code = ?
            """,
            (inv_code,),
        ).fetchone()

def update_location(db_path: str, inv_code: str, location: str) -> None:
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with connect(db_path) as conn:
        conn.execute(
            "UPDATE devices SET location = ?, updated_at = ? WHERE inv_code = ?",
            (location, now, inv_code),
        )

def list_devices(db_path: str) -> list[sqlite3.Row]:
    with connect(db_path) as conn:
        return conn.execute(
            """
            SELECT d.inv_code, d.name, d.model, d.location, e.full_name AS responsible_name
            FROM devices d
            LEFT JOIN employees e ON e.id = d.responsible_id
            ORDER BY d.id DESC
            """
        ).fetchall()

def list_employees(db_path: str) -> list[sqlite3.Row]:
    with connect(db_path) as conn:
        return conn.execute("SELECT id, full_name, role FROM employees ORDER BY id").fetchall()
def device_exists_by_serial(db_path: str, serial_number: str) -> bool:
    sn = serial_number.strip()
    if not sn:
        return False
    with connect(db_path) as conn:
        row = conn.execute(
            "SELECT 1 FROM devices WHERE LOWER(serial_number) = LOWER(?) LIMIT 1",
            (sn,),
        ).fetchone()
        return row is not None

def device_exists_by_serial(db_path: str, serial_number: str) -> bool:
    sn = serial_number.strip()
    if not sn:
        return False
    with connect(db_path) as conn:
        row = conn.execute(
            "SELECT 1 FROM devices WHERE LOWER(serial_number) = LOWER(?) LIMIT 1",
            (sn,),
        ).fetchone()
        return row is not None
