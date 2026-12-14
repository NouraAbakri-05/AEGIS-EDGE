import os
import json
import sqlite3
import platform
import sys

import numpy as np
import pandas as pd
import streamlit as st
import plotly.graph_objects as go
import paho.mqtt.client as mqtt

from database import (
    DB_PATH,
    get_connection,
    get_history,
    get_database_stats
)

from components.cards import (
    page_header,
    section_header,
    kpi_card,
    status_row,
    source_indicator
)

from components.charts import (
    prepare_data,
    apply_layout,
    empty_chart,
    render_chart
)

from views.overview import (
    is_fresh,
    record_age
)


# ==================================================
# 1. SYSTEM CONFIGURATION
# ==================================================

MQTT_HOST = os.getenv(
    "AEGIS_MQTT_HOST",
    "127.0.0.1"
)

MQTT_PORT = int(
    os.getenv("AEGIS_MQTT_PORT", "1883")
)

EXPECTED_INTERVAL = 10

FRESHNESS_LIMIT = 15

COMMAND_TIMEOUT = 30

FEEDBACK_INTERVAL = 5

HISTORY_SAMPLES = 31

FEATURE_COUNT = 5

PREDICTION_HORIZON = 15

MQTT_TOPICS = [

    (
        "aegis/node1/telemetry",
        "NODE1",
        "Electrical measurements"
    ),

    (
        "aegis/node2/decision",
        "NODE2",
        "Energy management decisions"
    ),

    (
        "aegis/node3/state",
        "NODE3",
        "Actuator feedback"
    ),

    (
        "aegis/control/manual",
        "Dashboard",
        "Manual control requests"
    ),

    (
        "aegis/system/alerts",
        "System",
        "Alerts and events"
    )
]


# ==================================================
# 2. UTILITY FUNCTIONS
# ==================================================

def format_uptime(value):

    if value is None:
        return "N/A"

    try:

        seconds = int(value) // 1000

        if seconds < 0:
            return "N/A"

        days, seconds = divmod(
            seconds, 86400
        )

        hours, seconds = divmod(
            seconds, 3600
        )

        minutes, seconds = divmod(
            seconds, 60
        )

        return (
            f"{days}d {hours:02d}h "
            f"{minutes:02d}m {seconds:02d}s"
        )

    except (TypeError, ValueError):

        return "N/A"


def format_age(record):

    age = record_age(record)

    if age is None:
        return "N/A"

    return f"{age:.1f} s"


def node_health(record):

    if not record:

        return "UNAVAILABLE", "neutral"

    if not is_fresh(
        record,
        FRESHNESS_LIMIT
    ):

        return "STALE", "warning"

    return "RECENT DATA", "success"


# ==================================================
# 3. NODE DIAGNOSTIC CARDS
# ==================================================

def render_node(
    name,
    description,
    record,
    specifications
):

    state, color = node_health(record)

    status_row(

        name,

        state,

        description,

        color,

        "cpu"
    )

    rows = [

        (
            "Platform",
            "ESP32 WROOM-32"
        ),

        (
            "Last reception",
            record.get(
                "received_at",
                "N/A"
            )
        ),

        (
            "Data age",
            format_age(record)
        ),

        (
            "Reported uptime",
            format_uptime(
                record.get("uptime_ms")
            )
        ),

        (
            "Data source",
            record.get(
                "data_source",
                "UNKNOWN"
            )
        )
    ]

    rows.extend(specifications)

    st.dataframe(

        pd.DataFrame(

            rows,

            columns=[
                "Parameter",
                "Value"
            ]
        ),

        hide_index=True,

        use_container_width=True
    )


# ==================================================
# 4. ACQUISITION INTERVAL ANALYSIS
# ==================================================

def calculate_intervals(records):

    df = prepare_data(records)

    if df.empty or len(df) < 2:

        return pd.DataFrame()

    df = df.copy()

    df["interval_seconds"] = (

        df["received_at"]

        .diff()

        .dt.total_seconds()
    )

    if "uptime_ms" in df.columns:

        uptime = pd.to_numeric(

            df["uptime_ms"],

            errors="coerce"
        )

        df["restart_detected"] = (

            uptime.diff() < 0
        )

    else:

        df["restart_detected"] = False

    if "sequence_id" in df.columns:

        sequence = pd.to_numeric(

            df["sequence_id"],

            errors="coerce"
        )

        sequence_diff = sequence.diff()

        df["missing_sequences"] = (

            (sequence_diff - 1)

            .clip(lower=0)

            .where(

                ~df["restart_detected"]

                & (sequence_diff > 0),

                0
            )

            .fillna(0)
        )

    else:

        df["missing_sequences"] = 0

    df = df.loc[

        df["interval_seconds"].notna()

        & (df["interval_seconds"] > 0)

        & (~df["restart_detected"])

    ].copy()

    return df


def interval_chart(intervals):

    title = "Telemetry Reception Intervals"

    if intervals.empty:

        return empty_chart(

            title,

            "At least two consecutive records "
            "are required"
        )

    fig = go.Figure()

    fig.add_trace(

        go.Scatter(

            x=intervals["received_at"],

            y=intervals["interval_seconds"],

            mode="lines+markers",

            name="Reception interval",

            line={

                "color": "#60A5FA",

                "width": 2
            },

            marker={"size": 4},

            hovertemplate=(

                "%{y:.3f} seconds"

                "<extra></extra>"
            )
        )
    )

    fig.add_hline(

        y=EXPECTED_INTERVAL,

        line_dash="dash",

        line_color="#34D399",

        annotation_text="Target: 10 s"
    )

    fig.add_hline(

        y=FRESHNESS_LIMIT,

        line_dash="dash",

        line_color="#EF4444",

        annotation_text="Freshness limit: 15 s"
    )

    apply_layout(

        fig,

        title,

        height=380,

        y_title="Interval (seconds)"
    )

    fig.update_yaxes(

        rangemode="tozero"
    )

    return fig


# ==================================================
# 5. WIFI RSSI MONITORING
# ==================================================

def rssi_quality(value):

    try:

        value = float(value)

        if not np.isfinite(value):

            return "UNKNOWN", "neutral"

        if value >= 0 or value < -120:

            return "INVALID", "warning"

        if value >= -50:

            return "EXCELLENT", "success"

        if value >= -67:

            return "GOOD", "success"

        if value >= -75:

            return "FAIR", "warning"

        return "WEAK", "danger"

    except (ValueError, TypeError):

        return "UNKNOWN", "neutral"


def rssi_chart(records):

    title = "Node3 Wi-Fi Signal Strength"

    df = prepare_data(records)

    if df.empty or "wifi_rssi_dbm" not in df:

        return empty_chart(title)

    values = pd.to_numeric(

        df["wifi_rssi_dbm"],

        errors="coerce"
    )

    values = values.where(

        (values >= -120)

        & (values < 0)
    )

    if not values.notna().any():

        return empty_chart(

            title,

            "No valid RSSI measurements"
        )

    fig = go.Figure(

        go.Scatter(

            x=df["received_at"],

            y=values,

            mode="lines+markers",

            name="RSSI",

            line={

                "color": "#34D399",

                "width": 2
            },

            connectgaps=False,

            hovertemplate=(

                "%{y:.0f} dBm"

                "<extra></extra>"
            )
        )
    )

    fig.add_hline(

        y=-67,

        line_dash="dash",

        line_color="#F5B942",

        annotation_text="Good signal threshold"
    )

    fig.add_hline(

        y=-75,

        line_dash="dash",

        line_color="#EF4444",

        annotation_text="Weak signal threshold"
    )

    apply_layout(

        fig,

        title,

        height=340,

        y_title="RSSI (dBm)"
    )

    return fig


# ==================================================
# 6. MQTT CONNECTION TEST
# ==================================================

def test_mqtt_connection():

    import threading
    import time

    connected = threading.Event()

    result = {

        "success": False,

        "message": "Connection not confirmed",

        "duration_ms": None
    }

    def on_connect(

        client,

        userdata,

        flags,

        reason_code,

        properties
    ):

        result["success"] = (

            reason_code == 0
        )

        result["message"] = str(
            reason_code
        )

        connected.set()

    client = mqtt.Client(

        callback_api_version=(

            mqtt.CallbackAPIVersion.VERSION2
        ),

        protocol=mqtt.MQTTv311
    )

    username = os.getenv(
        "AEGIS_MQTT_USERNAME"
    )

    password = os.getenv(
        "AEGIS_MQTT_PASSWORD"
    )

    if username:

        client.username_pw_set(

            username,

            password
        )

    client.on_connect = on_connect

    start = time.perf_counter()

    started = False

    try:

        client.connect_async(

            MQTT_HOST,

            MQTT_PORT,

            keepalive=10
        )

        client.loop_start()

        started = True

        if connected.wait(timeout=3):

            result["duration_ms"] = (

                time.perf_counter() - start

            ) * 1000

        else:

            result["message"] = (
                "MQTT connection timeout"
            )

    except Exception as exc:

        result["message"] = str(exc)

    finally:

        try:

            client.disconnect()

        except Exception:

            pass

        if started:

            client.loop_stop()

    return result


# ==================================================
# 7. DATABASE DIAGNOSTICS
# ==================================================

def inspect_database():

    result = {

        "available": False,

        "journal_mode": "UNKNOWN",

        "integrity": "NOT CHECKED",

        "size_mb": None,

        "wal_size_mb": None,

        "tables": []
    }

    if not DB_PATH.exists():

        return result

    try:

        with get_connection() as conn:

            result["journal_mode"] = (

                conn.execute(

                    "PRAGMA journal_mode"

                ).fetchone()[0]
            )

            tables = conn.execute(

                """
                SELECT name
                FROM sqlite_master
                WHERE type = 'table'
                AND name NOT LIKE 'sqlite_%'
                ORDER BY name
                """
            ).fetchall()

            result["tables"] = [

                row[0]

                for row in tables
            ]

        result["available"] = True

        result["size_mb"] = (

            DB_PATH.stat().st_size

            / (1024 ** 2)
        )

        wal_path = DB_PATH.with_name(

            DB_PATH.name + "-wal"
        )

        result["wal_size_mb"] = (

            wal_path.stat().st_size

            / (1024 ** 2)

            if wal_path.exists()

            else 0
        )

    except Exception as exc:

        result["error"] = str(exc)

    return result


def check_database_integrity():

    try:

        with get_connection() as conn:

            rows = conn.execute(

                "PRAGMA quick_check"

            ).fetchall()

        messages = [

            row[0]

            for row in rows
        ]

        return (

            messages == ["ok"],

            "; ".join(messages)
        )

    except Exception as exc:

        return False, str(exc)


# ==================================================
# 8. MAIN DIAGNOSTICS PAGE
# ==================================================

def render_diagnostics(

    system,

    data_source,

    history_limit=360
):

    telemetry = system.get(
        "telemetry"
    ) or {}

    decision = system.get(
        "decision"
    ) or {}

    feedback = system.get(
        "feedback"
    ) or {}

    # ----------------------------------------------
    # PAGE HEADER
    # ----------------------------------------------

    header, source = st.columns([4, 1])

    with header:

        page_header(

            "System Diagnostics",

            "Embedded infrastructure, communication "
            "and application health monitoring"
        )

    with source:

        source_indicator(data_source)

    # ----------------------------------------------
    # NODE AVAILABILITY SUMMARY
    # ----------------------------------------------

    recent_nodes = sum(

        is_fresh(record, FRESHNESS_LIMIT)

        for record in [

            telemetry,

            decision,

            feedback
        ]
    )

    section_header(

        "Infrastructure Overview",

        "network"
    )

    c1, c2, c3, c4 = st.columns(4)

    with c1:

        kpi_card(

            "Recent Node Streams",

            recent_nodes,

            "/ 3",

            "network",

            "battery",

            "Based on database reception age",

            decimals=0
        )

    with c2:

        kpi_card(

            "Acquisition Period",

            EXPECTED_INTERVAL,

            "s",

            "clock",

            "electrical",

            "Configured Node1 sampling interval",

            decimals=0
        )

    with c3:

        kpi_card(

            "MQTT Topics",

            len(MQTT_TOPICS),

            "",

            "network",

            "electrical",

            "Configured communication channels",

            decimals=0
        )

    with c4:

        kpi_card(

            "Command Watchdog",

            COMMAND_TIMEOUT,

            "s",

            "shield",

            "solar",

            "Configured Node3 timeout",

            decimals=0
        )

    # ----------------------------------------------
    # EMBEDDED NODES
    # ----------------------------------------------

    section_header(

        "Embedded Node Diagnostics",

        "cpu"
    )

    tab1, tab2, tab3 = st.tabs([

        "Node1 - Acquisition",

        "Node2 - Intelligence",

        "Node3 - Control"
    ])

    with tab1:

        render_node(

            "NODE1",

            "Electrical data acquisition",

            telemetry,

            [

                (
                    "Sensors",
                    "2 x INA226"
                ),

                (
                    "I2C architecture",
                    "Two independent buses"
                ),

                (
                    "Sampling interval",
                    "10 seconds"
                ),

                (
                    "Sequence ID",
                    str(
                        telemetry.get(
                            "sequence_id",
                            "N/A"
                        )
                    )
                ),

                (
                    "Data quality",
                    telemetry.get(
                        "data_quality",
                        "UNKNOWN"
                    )
                )
            ]
        )

        sensor_flags = [

            (
                "Battery INA226",
                "battery_valid"
            ),

            (
                "Estimated Load",
                "load_valid"
            ),

            (
                "SoC estimation",
                "soc_valid"
            ),

            (
                "Solar power measurement",
                "solar_valid"
            )
        ]

        for label, flag in sensor_flags:

            fresh = is_fresh(
                telemetry, 15
            )

            valid = (

                telemetry.get(flag)

                in (True, 1)
            )

            status_row(

                label,

                (
                    "VALID" if valid
                    else "UNAVAILABLE"
                )

                if fresh

                else "NOT ASSESSED",

                f"Telemetry flag: {flag}",

                (
                    "success" if valid
                    else "warning"
                )

                if fresh

                else "neutral",

                "current"
            )

    with tab2:

        render_node(

            "NODE2",

            "Predictive energy management",

            decision,

            [

                (
                    "Operating mode",
                    decision.get(
                        "operating_mode",
                        "UNKNOWN"
                    )
                ),

                (
                    "Control mode",
                    decision.get(
                        "control_mode",
                        "UNKNOWN"
                    )
                ),

                (
                    "Prediction method",
                    decision.get(
                        "prediction_method",
                        "UNKNOWN"
                    )
                ),

                (
                    "Decision ID",
                    str(
                        decision.get(
                            "decision_id",
                            "N/A"
                        )
                    )
                ),

                (
                    "Decision reason",
                    decision.get(
                        "reason",
                        "UNKNOWN"
                    )
                )
            ]
        )

    with tab3:

        render_node(

            "NODE3",

            "Relay and priority load control",

            feedback,

            [

                (
                    "Relay outputs",
                    "4"
                ),

                (
                    "LED outputs",
                    "2"
                ),

                (
                    "Feedback interval",
                    "5 seconds"
                ),

                (
                    "System status",
                    feedback.get(
                        "status",
                        "UNKNOWN"
                    )
                ),

                (
                    "Feedback type",
                    feedback.get(
                        "feedback_type",
                        "UNKNOWN"
                    )
                ),

                (
                    "Hardware enabled",
                    str(
                        feedback.get(
                            "hardware_enabled",
                            "UNKNOWN"
                        )
                    )
                ),

                (
                    "Physical verification",
                    str(
                        feedback.get(
                            "physical_feedback_verified",
                            "UNKNOWN"
                        )
                    )
                )
            ]
        )

    # ----------------------------------------------
    # ACQUISITION PERFORMANCE
    # ----------------------------------------------

    section_header(

        "Acquisition Performance",

        "chart"
    )

    history = get_history(

        "telemetry",

        limit=history_limit,

        data_source=data_source
    )

    intervals = calculate_intervals(
        history
    )

    average = None

    jitter = None

    max_interval = None

    missing_sequences = None

    late_intervals = None

    if not intervals.empty:

        values = intervals[
            "interval_seconds"
        ]

        average = float(values.mean())

        jitter = float(

            values.std(ddof=0)
        )

        max_interval = float(
            values.max()
        )

        missing_sequences = int(

            intervals[
                "missing_sequences"
            ].sum()
        )

        late_intervals = int(

            (values > FRESHNESS_LIMIT).sum()
        )

    c1, c2, c3, c4 = st.columns(4)

    with c1:

        kpi_card(

            "Mean Reception Interval",

            average,

            "s",

            "clock",

            "electrical",

            "Mean consecutive receipt interval",

            decimals=3
        )

    with c2:

        kpi_card(

            "Interval Jitter",

            jitter,

            "s",

            "current",

            "purple",

            "Standard deviation of intervals",

            decimals=3
        )

    with c3:

        kpi_card(

            "Maximum Interval",

            max_interval,

            "s",

            "clock",

            "solar",

            "Largest observed interval",

            decimals=3
        )

    with c4:

        kpi_card(

            "Missing Sequence IDs",

            missing_sequences,

            "",

            "alert",

            "warning",

            "Estimated gaps in sequence numbers",

            decimals=0
        )

    render_chart(

        interval_chart(intervals),

        key="diagnostics_intervals"
    )

    if late_intervals is not None:

        st.caption(

            f"Intervals exceeding 15 seconds: "

            f"{late_intervals}"
        )

    st.caption(

        "Reception intervals are calculated from "
        "collector timestamps. They are not "
        "one-way MQTT transmission latency. "
        "Sequence gaps do not independently "
        "establish packet loss."
    )

    # ----------------------------------------------
    # WIFI SIGNAL MONITORING
    # ----------------------------------------------

    section_header(

        "Wireless Communication",

        "network"
    )

    rssi = feedback.get(
        "wifi_rssi_dbm"
    )

    rssi_state, rssi_color = rssi_quality(
        rssi
    )

    if not is_fresh(feedback, 15):

        rssi_state = "STALE / UNAVAILABLE"

        rssi_color = "neutral"

    c1, c2 = st.columns([1, 2])

    with c1:

        kpi_card(

            "Node3 Wi-Fi RSSI",

            rssi,

            "dBm",

            "network",

            rssi_color,

            rssi_state,

            decimals=0
        )

        status_row(

            "Node1 RSSI",

            "NOT REPORTED",

            "Current telemetry schema",

            "neutral",

            "network"
        )

        status_row(

            "Node2 RSSI",

            "NOT REPORTED",

            "Current decision schema",

            "neutral",

            "network"
        )

    with c2:

        feedback_history = get_history(

            "actuator_feedback",

            limit=history_limit,

            data_source=data_source
        )

        render_chart(

            rssi_chart(feedback_history),

            key="diagnostics_rssi"
        )

    # ----------------------------------------------
    # MQTT INFRASTRUCTURE
    # ----------------------------------------------

    section_header(

        "MQTT Infrastructure",

        "network"
    )

    mqtt_configuration = [

        ("Broker host", MQTT_HOST),

        ("Broker port", str(MQTT_PORT)),

        ("Protocol", "MQTT 3.1.1"),

        ("Application QoS", "0"),

        ("Retained messages", "Disabled"),

        (
            "Dashboard authentication configured",
            "YES" if os.getenv(
                "AEGIS_MQTT_USERNAME"
            ) else "NO"
        )
    ]

    st.dataframe(

        pd.DataFrame(

            mqtt_configuration,

            columns=[
                "Parameter",
                "Configuration"
            ]
        ),

        hide_index=True,

        use_container_width=True
    )

    if st.button(

        "Test MQTT Connection",

        key="diagnostics_mqtt_test",

        use_container_width=True
    ):

        with st.spinner(
            "Testing broker connection..."
        ):

            st.session_state[
                "mqtt_test_result"
            ] = test_mqtt_connection()

    result = st.session_state.get(
        "mqtt_test_result"
    )

    if result:

        if result["success"]:

            st.success(

                "Last test: MQTT connection accepted."
            )

            st.metric(

                "Connection establishment time",

                f"{result['duration_ms']:.1f} ms"
            )

        else:

            st.error(

                "Last test: "

                + result["message"]
            )

    st.caption(

        "The connection test checks broker "
        "accessibility from this dashboard. "
        "It does not establish ESP32 connectivity "
        "or topic delivery."
    )

    st.dataframe(

        pd.DataFrame(

            MQTT_TOPICS,

            columns=[

                "Topic",

                "Publisher",

                "Purpose"
            ]
        ),

        use_container_width=True,

        hide_index=True
    )

    # ----------------------------------------------
    # SQLITE DATABASE
    # ----------------------------------------------

    section_header(

        "Database Infrastructure",

        "database"
    )

    db = inspect_database()

    status_row(

        "SQLite Database",

        "ACCESSIBLE" if db["available"]
        else "UNAVAILABLE",

        str(DB_PATH),

        "success" if db["available"]
        else "danger",

        "database"
    )

    c1, c2, c3 = st.columns(3)

    with c1:

        kpi_card(

            "Database File Size",

            db["size_mb"],

            "MB",

            "database",

            "electrical",

            "Main SQLite file",

            decimals=3
        )

    with c2:

        kpi_card(

            "WAL File Size",

            db["wal_size_mb"],

            "MB",

            "database",

            "electrical",

            "Write-ahead log",

            decimals=3
        )

    with c3:

        kpi_card(

            "Database Tables",

            len(db["tables"]),

            "",

            "database",

            "battery",

            "Discovered application tables",

            decimals=0
        )

    if db["available"]:

        st.caption(

            f"Journal mode: "

            f"{db['journal_mode'].upper()}"
        )

        try:

            stats = get_database_stats()

            st.json(stats)

        except Exception as exc:

            st.error(str(exc))

    if st.button(

        "Check Database Integrity",

        disabled=not db["available"],

        key="diagnostics_db_check"
    ):

        with st.spinner(
            "Checking SQLite integrity..."
        ):

            st.session_state[
                "database_check_result"
            ] = check_database_integrity()

    db_result = st.session_state.get(
        "database_check_result"
    )

    if db_result:

        passed, message = db_result

        if passed:

            st.success(

                "Last SQLite quick_check: OK"
            )

        else:

            st.error(message)

    # ----------------------------------------------
    # TINYML RUNTIME
    # ----------------------------------------------

    section_header(

        "TinyML Runtime Diagnostics",

        "cpu"
    )

    decision_fresh = is_fresh(
        decision, 15
    )

    model_ready = (

        decision.get("tinyml_ready")

        in (True, 1)
    )

    history_ready = (

        decision.get("history_ready")

        in (True, 1)
    )

    prediction_valid = (

        decision.get("prediction_valid")

        in (True, 1)
    )

    model_status = (

        "READY" if model_ready

        else "NOT READY"
    )

    if not decision_fresh:

        model_status = "NOT ASSESSED"

    status_row(

        "TinyML Decision Tree",

        model_status,

        "Reported by Node2 firmware",

        (

            "success" if model_ready

            else "warning"
        )

        if decision_fresh

        else "neutral",

        "cpu"
    )

    c1, c2, c3 = st.columns(3)

    with c1:

        kpi_card(

            "Input Features",

            FEATURE_COUNT,

            "",

            "cpu",

            "electrical",

            "Configured model input size",

            decimals=0
        )

    with c2:
        kpi_card(
            "History Required",
            0,
            "samples",
            "database",
            "battery",
            "Instantaneous feature vector",
            decimals=0
        )

    with c3:

        kpi_card(

            "Prediction Horizon",

            PREDICTION_HORIZON,

            "min",

            "clock",

            "purple",

            "Future energy state classification",

            decimals=0
        )

    runtime_rows = [

        (
            "Model architecture",
            "Decision Tree - Depth 5"
        ),

        (
            "Target runtime",
            "Native C++"
        ),

        (
            "History required",
            "NO"
            if decision_fresh else "UNKNOWN"
        ),

        (
            "Prediction validity",
            str(prediction_valid)
            if decision_fresh else "UNKNOWN"
        ),

        (
            "Reported inference method",
            decision.get(
                "prediction_method",
                "UNKNOWN"
            )
        ),

        (
            "Prediction status",
            decision.get(
                "prediction_status",
                "UNKNOWN"
            )
        ),

        (
            "Fallback algorithm",
            "Rule-based safety control"
        ),

        (
            "Inference latency",
            "Not reported"
        ),

        (
            "Tensor arena",
            "Not reported"
        ),

        (
            "Model accuracy",
            "Requires model evaluation"
        )
    ]

    st.dataframe(

        pd.DataFrame(

            runtime_rows,

            columns=[
                "Parameter",
                "Value"
            ]
        ),

        hide_index=True,

        use_container_width=True
    )

    # ----------------------------------------------
    # HOST SOFTWARE ENVIRONMENT
    # ----------------------------------------------

    section_header(

        "Host Software Environment",

        "terminal"
    )

    environment = [

        (
            "Operating system",
            platform.system()
        ),

        (
            "OS release",
            platform.release()
        ),

        (
            "Python",
            platform.python_version()
        ),

        (
            "Streamlit",
            st.__version__
        ),

        (
            "Pandas",
            pd.__version__
        ),

        (
            "NumPy",
            np.__version__
        ),

        (
            "SQLite",
            sqlite3.sqlite_version
        ),

        (
            "Processor architecture",
            platform.machine()
        )
    ]

    st.dataframe(

        pd.DataFrame(

            environment,

            columns=[
                "Component",
                "Version"
            ]
        ),

        use_container_width=True,

        hide_index=True
    )

    # ----------------------------------------------
    # RAW MQTT PAYLOAD INSPECTION
    # ----------------------------------------------

    section_header(

        "Raw Message Inspection",

        "terminal"
    )

    t1, t2, t3 = st.tabs([

        "Telemetry JSON",

        "Decision JSON",

        "Feedback JSON"
    ])

    for tab, record in zip(

        [t1, t2, t3],

        [telemetry, decision, feedback]
    ):

        with tab:

            if not record:

                st.info(
                    "No message available."
                )

                continue

            payload = record.get(
                "payload_json"
            )

            try:

                st.json(
                    json.loads(payload)
                )

            except (TypeError, ValueError):

                st.json(record)

    st.divider()

    st.caption(

        "AEGIS-EDGE SCADA V2 | "
        "System Diagnostics & Infrastructure Monitoring"
    )