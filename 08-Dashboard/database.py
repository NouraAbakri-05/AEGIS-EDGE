import sqlite3
import json

from pathlib import Path
from datetime import datetime, timezone
from contextlib import contextmanager


# ==================================================
# 1. DATABASE CONFIGURATION
# ==================================================

BASE_DIR = Path(__file__).resolve().parent

DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)

DB_PATH = DATA_DIR / "aegis_edge_real.db"


# ==================================================
# 2. TIMESTAMP
# ==================================================

def utc_now():

    return datetime.now(timezone.utc).isoformat(
        timespec="milliseconds"
    )


# ==================================================
# 3. DATABASE CONNECTION
# ==================================================

@contextmanager
def get_connection():

    conn = sqlite3.connect(
        DB_PATH,
        timeout=10
    )

    conn.row_factory = sqlite3.Row

    conn.execute("PRAGMA busy_timeout = 10000")
    conn.execute("PRAGMA foreign_keys = ON")

    try:

        yield conn
        conn.commit()

    except Exception:

        conn.rollback()
        raise

    finally:

        conn.close()


# ==================================================
# 4. DATABASE INITIALIZATION
# ==================================================

def initialize_database():

    with get_connection() as conn:

        conn.execute("PRAGMA journal_mode = WAL")

        conn.executescript("""

        CREATE TABLE IF NOT EXISTS telemetry (

            id INTEGER PRIMARY KEY AUTOINCREMENT,

            received_at TEXT NOT NULL,
            node_id TEXT NOT NULL,
            sequence_id INTEGER,
            uptime_ms INTEGER,

            data_source TEXT,
            data_quality TEXT,

            battery_valid INTEGER,
            load_valid INTEGER,
            soc_valid INTEGER,
            solar_valid INTEGER,

            battery_voltage REAL,
            battery_current REAL,
            battery_power REAL,

            soc REAL,
            energy_available_wh REAL,
            usable_energy_wh REAL,

            load_voltage REAL,
            load_current REAL,
            load_power REAL,

            solar_power REAL,

            payload_json TEXT NOT NULL
        );


        CREATE TABLE IF NOT EXISTS decisions (

            id INTEGER PRIMARY KEY AUTOINCREMENT,

            received_at TEXT NOT NULL,
            node_id TEXT NOT NULL,
            decision_id INTEGER,
            telemetry_sequence_id INTEGER,
            uptime_ms INTEGER,

            data_source TEXT,
            control_mode TEXT,
            operating_mode TEXT,
            reason TEXT,

            relay1_state INTEGER,
            relay2_state INTEGER,
            relay3_state INTEGER,
            relay4_state INTEGER,

            led1_state INTEGER,
            led2_state INTEGER,

            prediction_valid INTEGER,
            prediction_method TEXT,
            prediction_status TEXT,

            predicted_energy_15min_wh REAL,
            predicted_soc_15min REAL,

            history_samples INTEGER,
            history_ready INTEGER,
            tinyml_ready INTEGER,
            feedback_valid INTEGER,

            command_timeout_ms INTEGER,

            payload_json TEXT NOT NULL
        );


        CREATE TABLE IF NOT EXISTS actuator_feedback (

            id INTEGER PRIMARY KEY AUTOINCREMENT,

            received_at TEXT NOT NULL,
            node_id TEXT NOT NULL,
            decision_id INTEGER,
            uptime_ms INTEGER,

            data_source TEXT,
            operating_mode TEXT,
            control_mode TEXT,
            system_status TEXT,

            relay1_state INTEGER,
            relay2_state INTEGER,
            relay3_state INTEGER,
            relay4_state INTEGER,

            led1_state INTEGER,
            led2_state INTEGER,

            hardware_enabled INTEGER,
            feedback_type TEXT,
            physical_feedback_verified INTEGER,

            command_received INTEGER,
            command_age_ms INTEGER,
            wifi_rssi_dbm INTEGER,

            payload_json TEXT NOT NULL
        );


        CREATE TABLE IF NOT EXISTS events (

            id INTEGER PRIMARY KEY AUTOINCREMENT,

            received_at TEXT NOT NULL,
            node_id TEXT,
            uptime_ms INTEGER,

            severity TEXT,
            event TEXT,
            operating_mode TEXT,
            topic TEXT,

            payload_json TEXT NOT NULL
        );


        CREATE TABLE IF NOT EXISTS manual_commands (

            id INTEGER PRIMARY KEY AUTOINCREMENT,

            received_at TEXT NOT NULL,

            mode TEXT,
            led1_state INTEGER,
            led2_state INTEGER,

            payload_json TEXT NOT NULL
        );


        CREATE INDEX IF NOT EXISTS idx_telemetry_time
        ON telemetry(received_at);

        CREATE INDEX IF NOT EXISTS idx_decisions_time
        ON decisions(received_at);

        CREATE INDEX IF NOT EXISTS idx_feedback_time
        ON actuator_feedback(received_at);

        CREATE INDEX IF NOT EXISTS idx_events_time
        ON events(received_at);

        CREATE INDEX IF NOT EXISTS idx_telemetry_source
        ON telemetry(data_source, received_at);

        CREATE INDEX IF NOT EXISTS idx_decision_id
        ON decisions(decision_id);

        CREATE INDEX IF NOT EXISTS idx_feedback_decision
        ON actuator_feedback(decision_id);

        """)

    print("[DATABASE] Initialization successful")
    print(f"[DATABASE] Path: {DB_PATH}")


# ==================================================
# 5. ALLOWED DATABASE FIELDS
# ==================================================

TABLE_FIELDS = {

    "telemetry": [

        "node_id",
        "sequence_id",
        "uptime_ms",
        "data_source",
        "data_quality",

        "battery_valid",
        "load_valid",
        "soc_valid",
        "solar_valid",

        "battery_voltage",
        "battery_current",
        "battery_power",

        "soc",
        "energy_available_wh",
        "usable_energy_wh",

        "load_voltage",
        "load_current",
        "load_power",

        "solar_power"
    ],

    "decisions": [

        "node_id",
        "decision_id",
        "telemetry_sequence_id",
        "uptime_ms",

        "data_source",
        "control_mode",
        "operating_mode",
        "reason",

        "relay1_state",
        "relay2_state",
        "relay3_state",
        "relay4_state",

        "led1_state",
        "led2_state",

        "prediction_valid",
        "prediction_method",
        "prediction_status",

        "predicted_energy_15min_wh",
        "predicted_soc_15min",

        "history_samples",
        "history_ready",
        "tinyml_ready",
        "feedback_valid",

        "command_timeout_ms"
    ],

    "actuator_feedback": [

        "node_id",
        "decision_id",
        "uptime_ms",

        "data_source",
        "operating_mode",
        "control_mode",
        "system_status",

        "relay1_state",
        "relay2_state",
        "relay3_state",
        "relay4_state",

        "led1_state",
        "led2_state",

        "hardware_enabled",
        "feedback_type",
        "physical_feedback_verified",

        "command_received",
        "command_age_ms",
        "wifi_rssi_dbm"
    ],

    "events": [

        "node_id",
        "uptime_ms",
        "severity",
        "event",
        "operating_mode",
        "topic"
    ],

    "manual_commands": [

        "mode",
        "led1_state",
        "led2_state"
    ]
}


# ==================================================
# 6. GENERIC INSERTION
# ==================================================

def insert_record(
    table,
    payload,
    received_at=None,
    topic=None
):

    if table not in TABLE_FIELDS:

        raise ValueError(
            f"Invalid table: {table}"
        )

    if not isinstance(payload, dict):

        raise ValueError(
            "Payload must be a dictionary"
        )

    fields = TABLE_FIELDS[table]

    columns = [
        "received_at",
        *fields,
        "payload_json"
    ]

    values = [
        received_at or utc_now()
    ]

    for field in fields:

        if field == "topic" and topic is not None:

            value = topic

        else:

            value = payload.get(field)

        if isinstance(value, bool):

            value = int(value)

        values.append(value)

    values.append(

        json.dumps(
            payload,
            ensure_ascii=False,
            allow_nan=False
        )
    )

    placeholders = ", ".join(
        ["?"] * len(columns)
    )

    column_names = ", ".join(columns)

    query = f"""
        INSERT INTO {table}
        ({column_names})
        VALUES ({placeholders})
    """

    with get_connection() as conn:

        cursor = conn.execute(
            query,
            values
        )

        return cursor.lastrowid


# ==================================================
# 7. INSERTION FUNCTIONS
# ==================================================

def insert_telemetry(payload, received_at=None):

    return insert_record(
        "telemetry",
        payload,
        received_at
    )


def insert_decision(payload, received_at=None):

    return insert_record(
        "decisions",
        payload,
        received_at
    )


def insert_feedback(payload, received_at=None):

    return insert_record(
        "actuator_feedback",
        payload,
        received_at
    )


def insert_event(
    payload,
    received_at=None,
    topic=None
):

    return insert_record(
        "events",
        payload,
        received_at,
        topic
    )


def insert_manual_command(
    payload,
    received_at=None
):

    return insert_record(
        "manual_commands",
        payload,
        received_at
    )


# ==================================================
# 8. READ LATEST RECORD
# ==================================================

def get_latest(table, data_source=None):

    if table not in TABLE_FIELDS:

        raise ValueError("Invalid table")

    query = f"SELECT * FROM {table}"

    params = []

    if data_source is not None:

        if "data_source" not in TABLE_FIELDS[table]:

            raise ValueError(
                "Table does not support source filtering"
            )

        query += " WHERE data_source = ?"
        params.append(data_source)

    query += " ORDER BY id DESC LIMIT 1"

    with get_connection() as conn:

        row = conn.execute(
            query,
            params
        ).fetchone()

        return dict(row) if row else None


# ==================================================
# 9. READ HISTORICAL RECORDS
# ==================================================

def get_history(
    table,
    limit=1000,
    data_source=None
):

    if table not in TABLE_FIELDS:

        raise ValueError("Invalid table")

    limit = max(1, min(int(limit), 100000))

    query = f"SELECT * FROM {table}"

    params = []

    if data_source is not None:

        if "data_source" not in TABLE_FIELDS[table]:

            raise ValueError(
                "Table does not support source filtering"
            )

        query += " WHERE data_source = ?"
        params.append(data_source)

    query += " ORDER BY id DESC LIMIT ?"

    params.append(limit)

    with get_connection() as conn:

        rows = conn.execute(
            query,
            params
        ).fetchall()

        return [
            dict(row)
            for row in reversed(rows)
        ]


# ==================================================
# 10. DATABASE STATISTICS
# ==================================================

def get_database_stats():

    stats = {}

    with get_connection() as conn:

        for table in TABLE_FIELDS:

            row = conn.execute(
                f"SELECT COUNT(*) FROM {table}"
            ).fetchone()

            stats[table] = row[0]

    stats["database_size_mb"] = (

        round(
            DB_PATH.stat().st_size / (1024 ** 2),
            3
        )

        if DB_PATH.exists()

        else 0
    )

    return stats


# ==================================================
# 11. MAIN
# ==================================================

if __name__ == "__main__":

    initialize_database()

    print("\nAEGIS-EDGE DATABASE STATUS")
    print("=" * 40)

    for name, value in get_database_stats().items():

        print(f"{name}: {value}")