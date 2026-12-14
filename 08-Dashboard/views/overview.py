import streamlit as st

from datetime import datetime, timezone

from database import get_history

from components.cards import (
    page_header,
    section_header,
    kpi_card,
    status_row,
    source_indicator,
    actuator_card
)

from components.charts import (
    power_chart,
    soc_gauge,
    soc_chart,
    operating_mode_chart,
    render_chart
)

from components.energy_flow import (
    render_energy_flow,
    valid_value
)


# ==================================================
# 1. DATA UTILITIES
# ==================================================

def record_age(record):

    timestamp = record.get("received_at")

    if not timestamp:
        return None

    try:

        received = datetime.fromisoformat(timestamp)

        return (
            datetime.now(timezone.utc) - received
        ).total_seconds()

    except (ValueError, TypeError):

        return None


def is_fresh(record, timeout=15):

    age = record_age(record)

    return (
        age is not None
        and 0 <= age <= timeout
    )


def freshness_status(record, timeout=15):

    age = record_age(record)

    if age is None:

        return (
            "NO DATA",
            "neutral",
            "No message received"
        )

    if 0 <= age <= timeout:

        return (
            "RECENT",
            "success",
            f"Last message: {age:.1f} s ago"
        )

    return (
        "STALE",
        "warning",
        f"Last message: {age:.1f} s ago"
    )


def scaled(value, multiplier):

    if value is None:
        return None

    return value * multiplier


def soc_color(soc):

    if soc is None:
        return "neutral"

    if soc <= 10:
        return "danger"

    if soc <= 20:
        return "warning"

    return "battery"


# ==================================================
# 2. OVERVIEW PAGE
# ==================================================

def render_overview(
    system,
    data_source,
    history_limit=360
):

    telemetry = system.get("telemetry") or {}
    decision = system.get("decision") or {}
    feedback = system.get("feedback") or {}

    telemetry_fresh = is_fresh(telemetry, 15)
    decision_fresh = is_fresh(decision, 30)
    feedback_fresh = is_fresh(feedback, 15)

    # ----------------------------------------------
    # PAGE HEADER
    # ----------------------------------------------

    header, source = st.columns([4, 1])

    with header:

        page_header(
            "Microgrid Overview",
            "Real-time supervision, energy routing "
            "and predictive power management"
        )

    with source:

        source_indicator(data_source)

    if not telemetry:

        st.warning(
            "No telemetry available for "
            "the selected data source."
        )

    elif not telemetry_fresh:

        st.warning(
            "Telemetry is stale. "
            "Displaying last stored measurements."
        )

    # ----------------------------------------------
    # ELECTRICAL DATA
    # ----------------------------------------------

    soc = valid_value(
        telemetry,
        "soc",
        "soc_valid"
    )

    battery_voltage = valid_value(
        telemetry,
        "battery_voltage",
        "battery_valid"
    )

    battery_current = valid_value(
        telemetry,
        "battery_current",
        "battery_valid"
    )

    battery_power = valid_value(
        telemetry,
        "battery_power",
        "battery_valid"
    )

    stored_energy = valid_value(
        telemetry,
        "energy_available_wh",
        "soc_valid"
    )

    usable_energy = valid_value(
        telemetry,
        "usable_energy_wh",
        "soc_valid"
    )

    solar_power = valid_value(
        telemetry,
        "solar_power",
        "solar_valid"
    )

    load_voltage = valid_value(
        telemetry,
        "load_voltage",
        "load_valid"
    )

    load_current = valid_value(
        telemetry,
        "load_current",
        "load_valid"
    )

    load_power = valid_value(
        telemetry,
        "load_power",
        "load_valid"
    )

    if battery_current is None:

        battery_condition = "Measurement unavailable"

    elif battery_current > 0.001:

        battery_condition = "Charging"

    elif battery_current < -0.001:

        battery_condition = "Discharging"

    else:

        battery_condition = "Idle"

    # ----------------------------------------------
    # PRIMARY KPI CARDS
    # ----------------------------------------------

    section_header(
        "Electrical Performance",
        "current"
    )

    c1, c2, c3, c4 = st.columns(4)

    with c1:

        kpi_card(
            "Battery State of Charge",
            soc,
            "%",
            "battery",
            soc_color(soc),
            "Nominal capacity: 3200 mAh",
            decimals=1,
            progress=soc
        )

    with c2:

        kpi_card(
            "Battery Voltage",
            battery_voltage,
            "V",
            "voltage",
            "electrical",
            "Operating range: 3.0 - 4.2 V",
            decimals=3
        )

    with c3:

        kpi_card(
            "Battery Current",
            scaled(battery_current, 1000),
            "mA",
            "current",
            "battery",
            battery_condition,
            decimals=2
        )

    with c4:

        kpi_card(
            "Battery Power",
            scaled(battery_power, 1000),
            "mW",
            "power",
            "battery",
            "Positive: charge | Negative: discharge",
            decimals=2
        )

    # ----------------------------------------------
    # SECONDARY KPI CARDS
    # ----------------------------------------------

    c5, c6, c7, c8 = st.columns(4)

    with c5:

        kpi_card(
            "Stored Energy",
            stored_energy,
            "Wh",
            "energy",
            "electrical",
            "Estimated nominal capacity: 11.84 Wh",
            decimals=3
        )

    with c6:

        kpi_card(
            "Usable Energy",
            usable_energy,
            "Wh",
            "charging",
            "battery",
            "Energy above 10% protection reserve",
            decimals=3
        )

    with c7:

        kpi_card(
            "Delivered Solar Power",
            solar_power,
            "W",
            "solar",
            "solar",
            "PV nominal power: 2 W",
            decimals=3
        )

    with c8:

        kpi_card(
            "Load Consumption",
            scaled(load_power, 1000),
            "mW",
            "load",
            "electrical",
            "Estimated DC load consumption",
            decimals=2
        )

    # ----------------------------------------------
    # DYNAMIC ENERGY FLOW
    # ----------------------------------------------

    section_header(
        "Microgrid Power Architecture",
        "relay"
    )

    render_energy_flow(
        telemetry,
        decision,
        feedback,
        telemetry_fresh,
        feedback_fresh
    )

    # ----------------------------------------------
    # LOAD BUS DETAILS
    # ----------------------------------------------

    section_header(
        "DC Distribution",
        "power"
    )

    c1, c2, c3 = st.columns(3)

    with c1:

        kpi_card(
            "Estimated DC Bus Voltage",
            load_voltage,
            "V",
            "voltage",
            "electrical",
            "Nominal distribution voltage: 5 V",
            decimals=3
        )

    with c2:

        kpi_card(
            "Estimated DC Bus Current",
            scaled(load_current, 1000),
            "mA",
            "current",
            "electrical",
            "Combined load branch",
            decimals=2
        )

    with c3:

        kpi_card(
            "Estimated DC Bus Power",
            scaled(load_power, 1000),
            "mW",
            "power",
            "solar",
            "Voltage multiplied by current",
            decimals=2
        )

    # ----------------------------------------------
    # HISTORICAL DATA
    # ----------------------------------------------

    telemetry_history = get_history(
        "telemetry",
        limit=history_limit,
        data_source=data_source
    )

    decision_history = get_history(
        "decisions",
        limit=history_limit,
        data_source=data_source
    )

    section_header(
        "Energy Performance History",
        "chart"
    )

    st.caption(
        f"Showing up to {history_limit} "
        "stored records per data stream."
    )

    left, right = st.columns([2, 1])

    with left:

        render_chart(
            power_chart(telemetry_history),
            key="overview_power"
        )

    with right:

        render_chart(
            soc_gauge(soc),
            key="overview_soc_gauge"
        )

    left, right = st.columns(2)

    with left:

        render_chart(
            soc_chart(telemetry_history),
            key="overview_soc_history"
        )

    with right:

        render_chart(
            operating_mode_chart(
                decision_history
            ),
            key="overview_operating_modes"
        )

    # ----------------------------------------------
    # TINYML PREDICTIVE MANAGEMENT
    # ----------------------------------------------

    section_header(
        "Predictive Energy Management",
        "cpu"
    )

    prediction_valid = (
        decision.get("prediction_valid") in (True, 1)
        and decision_fresh
    )

    prediction_method = decision.get(
        "prediction_method", "UNAVAILABLE"
    )

    prediction_status = decision.get(
        "prediction_status", "AWAITING DATA"
    )

    tinyml_ready = (
        decision.get("tinyml_ready") in (True, 1)
        and decision_fresh
    )

    predicted_state = decision.get("predicted_state")

    if (
        not prediction_valid
        or predicted_state not in ("NORMAL", "LOW", "CRITICAL")
    ):
        predicted_state = "UNAVAILABLE"
        prediction_valid = False

    state_colors = {
        "NORMAL": "success",
        "LOW": "warning",
        "CRITICAL": "danger",
        "UNAVAILABLE": "neutral"
    }

    state_descriptions = {
        "NORMAL": "Predicted SoC above 20%",
        "LOW": "Predicted SoC between 10% and 20%",
        "CRITICAL": "Predicted SoC at or below 10%",
        "UNAVAILABLE": "No valid current prediction"
    }

    c1, c2, c3 = st.columns(3)

    with c1:
        kpi_card(
            "Prediction Horizon",
            15,
            "min",
            "clock",
            "purple",
            "Future battery energy state",
            decimals=0
        )

    with c2:
        kpi_card(
            "Input Features",
            5,
            "",
            "cpu",
            "electrical",
            "Instantaneous measurements",
            decimals=0
        )

    with c3:
        kpi_card(
            "Decision Tree Depth",
            5,
            "",
            "cpu",
            "battery",
            "Embedded C++ classifier",
            decimals=0
        )

    left, right = st.columns([2, 1])

    with left:
        section_header(
            "Predicted Energy State",
            "battery"
        )

        status_row(
            "Energy State at T+15 min",
            predicted_state,
            state_descriptions[predicted_state],
            state_colors[predicted_state],
            "battery"
        )

        if predicted_state == "NORMAL":
            st.success("NORMAL - Sufficient predicted battery reserve.")

        elif predicted_state == "LOW":
            st.warning("LOW - Secondary load shedding may be required.")

        elif predicted_state == "CRITICAL":
            st.error("CRITICAL - Battery protection may be required.")

        else:
            st.info("Waiting for valid input measurements.")

        st.caption(
            "The classifier predicts an energy state, "
            "not an exact future SoC or energy value. "
            "Safety rules retain control priority."
        )

    with right:
        section_header(
            "Inference Status",
            "cpu"
        )

        status_row(
            "TinyML Decision Tree",
            "READY" if tinyml_ready else "NOT CONFIRMED",
            "Native C++ model",
            "success" if tinyml_ready else "neutral",
            "cpu"
        )

        status_row(
            "Prediction Method",
            prediction_method if decision_fresh else "STALE",
            "Decision Tree classification",
            "purple",
            "chart"
        )

        status_row(
            "Prediction Validity",
            "VALID" if prediction_valid else "UNAVAILABLE",
            prediction_status,
            "success" if prediction_valid else "neutral",
            "shield"
        )

    # ----------------------------------------------
    # PRIORITY LOAD MANAGEMENT
    # ----------------------------------------------

    section_header(
        "Priority Load Management",
        "load"
    )

    c1, c2 = st.columns(2)

    with c1:

        actuator_card(
            "LED1 - Priority Load",
            feedback.get("led1_state"),
            "Reported state | 220 ohm resistor",
            icon_name="load",
            fresh=feedback_fresh
        )

    with c2:

        actuator_card(
            "LED2 - Secondary Load",
            feedback.get("led2_state"),
            "Reported state | Energy shedding",
            icon_name="load",
            fresh=feedback_fresh
        )

    st.caption(
        "Reported actuator states are not "
        "independent physical switching measurements."
    )

    # ----------------------------------------------
    # SYSTEM INFRASTRUCTURE
    # ----------------------------------------------

    section_header(
        "Infrastructure Monitoring",
        "network"
    )

    nodes = [

        (
            "NODE-01",
            "Acquisition and battery estimation",
            telemetry,
            15,
            "current"
        ),

        (
            "NODE-02",
            "Energy manager and edge inference",
            decision,
            30,
            "cpu"
        ),

        (
            "NODE-03",
            "Relay and load control",
            feedback,
            15,
            "relay"
        )
    ]

    for name, detail, record, timeout, icon_name in nodes:

        status, color, age_detail = freshness_status(
            record,
            timeout
        )

        status_row(
            name,
            status,
            f"{detail} | {age_detail}",
            color,
            icon_name
        )

    # ----------------------------------------------
    # DATA QUALITY AND SAFETY
    # ----------------------------------------------

    section_header(
        "Data Quality & Protection",
        "shield"
    )

    quality = telemetry.get(
        "data_quality",
        "UNKNOWN"
    )

    quality_color = {

        "VALID": "success",
        "DEGRADED": "warning",
        "INVALID": "danger"

    }.get(quality, "neutral")

    status_row(
        "Telemetry Quality",
        quality,
        "Last reported measurement validity",
        quality_color if telemetry_fresh else "neutral",
        "shield"
    )

    for field, label in [

        ("battery_valid", "Battery measurements"),
        ("load_valid", "Load estimation"),
        ("soc_valid", "State of charge estimate"),
        ("solar_valid", "Solar measurements")

    ]:

        valid = telemetry.get(field) in (True, 1)

        if not telemetry:

            status = "NO DATA"
            color = "neutral"

        elif not telemetry_fresh:

            status = (
                "LAST: VALID"
                if valid else "LAST: UNAVAILABLE"
            )

            color = "neutral"

        else:

            status = (
                "VALID"
                if valid else "UNAVAILABLE"
            )

            color = (
                "success"
                if valid else "warning"
            )

        status_row(
            label,
            status,
            "Acquisition validity flag",
            color,
            "check"
        )

    if soc is not None and soc <= 10:

        st.error(
            "Critical battery reserve: "
            "SoC at or below 10%."
        )

    elif soc is not None and soc <= 20:

        st.warning(
            "Low battery energy: "
            "secondary load shedding threshold."
        )

    st.divider()

    st.caption(
        "AEGIS-EDGE SCADA V2 | "
        "IoT Microgrid Supervision | "
        "Master IISE 2026/2027"
    )