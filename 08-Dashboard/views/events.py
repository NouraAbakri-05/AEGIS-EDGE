import json
import pandas as pd
import streamlit as st
import plotly.graph_objects as go

from database import get_history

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

from components.energy_flow import valid_value

from views.overview import (
    is_fresh,
    record_age
)


# ==================================================
# 1. CONFIGURATION
# ==================================================

SEVERITIES = [
    "CRITICAL",
    "ERROR",
    "WARNING",
    "INFO"
]

SEVERITY_COLORS = {

    "CRITICAL": "#EF4444",
    "ERROR": "#FB923C",
    "WARNING": "#F5B942",
    "INFO": "#60A5FA",
    "UNKNOWN": "#64748B"
}

SEVERITY_RANK = {

    "CRITICAL": 0,
    "ERROR": 1,
    "WARNING": 2,
    "INFO": 3
}

MAX_EVENT_RECORDS = 10000

EVENT_PERIODS = {

    "Last hour": 1,

    "Last 6 hours": 6,

    "Last 24 hours": 24,

    "Last 7 days": 168,

    "All available events": None
}


# ==================================================
# 2. ACTIVE CONDITION STRUCTURE
# ==================================================

def create_condition(
    code,
    severity,
    node,
    message,
    detail
):

    return {

        "code": code,

        "severity": severity,

        "node": node,

        "message": message,

        "detail": detail
    }


# ==================================================
# 3. ACTIVE CONDITION DETECTION
# ==================================================

def detect_active_conditions(
    telemetry,
    decision,
    feedback,
    data_source
):

    conditions = []

    telemetry_fresh = is_fresh(
        telemetry,
        15
    )

    decision_fresh = is_fresh(
        decision,
        15
    )

    feedback_fresh = is_fresh(
        feedback,
        15
    )

    # ----------------------------------------------
    # NODE1 AVAILABILITY
    # ----------------------------------------------

    if not telemetry:

        conditions.append(

            create_condition(

                "NODE1_NO_DATA",

                "WARNING",

                "NODE1",

                "Telemetry unavailable",

                "No acquisition records "
                "for the selected data source."
            )
        )

    elif not telemetry_fresh:

        age = record_age(telemetry)

        detail = (

            f"Last telemetry age: {age:.1f} s"

            if age is not None

            else "Invalid receipt timestamp"
        )

        conditions.append(

            create_condition(

                "NODE1_STALE_DATA",

                "WARNING",

                "NODE1",

                "Telemetry freshness exceeded",

                detail
            )
        )

    # ----------------------------------------------
    # NODE2 AVAILABILITY
    # ----------------------------------------------

    if not decision:

        conditions.append(

            create_condition(

                "NODE2_NO_DATA",

                "WARNING",

                "NODE2",

                "Controller decision unavailable",

                "No energy management decision "
                "has been recorded."
            )
        )

    elif not decision_fresh:

        conditions.append(

            create_condition(

                "NODE2_STALE_DECISION",

                "WARNING",

                "NODE2",

                "Controller decision is stale",

                "No recent decision within "
                "the monitoring interval."
            )
        )

    # ----------------------------------------------
    # NODE3 AVAILABILITY
    # ----------------------------------------------

    if not feedback:

        conditions.append(

            create_condition(

                "NODE3_NO_FEEDBACK",

                "WARNING",

                "NODE3",

                "Actuator feedback unavailable",

                "No reported relay or load state."
            )
        )

    elif not feedback_fresh:

        conditions.append(

            create_condition(

                "NODE3_STALE_FEEDBACK",

                "WARNING",

                "NODE3",

                "Actuator feedback is stale",

                "Current actuator states "
                "cannot be confirmed."
            )
        )

    # ----------------------------------------------
    # DATA SOURCE CONSISTENCY
    # ----------------------------------------------

    for node, record in [

        ("NODE1", telemetry),

        ("NODE2", decision),

        ("NODE3", feedback)

    ]:

        if record and record.get(
            "data_source"
        ) != data_source:

            conditions.append(

                create_condition(

                    f"{node}_SOURCE_MISMATCH",

                    "ERROR",

                    node,

                    "Data source mismatch",

                    "Record source differs "
                    "from the selected source."
                )
            )

    # ----------------------------------------------
    # BATTERY AND SENSOR MONITORING
    # ----------------------------------------------

    if telemetry_fresh:

        for field, label in [

            (
                "battery_valid",
                "Battery measurements"
            ),

            (
                "load_valid",
                "Load estimation"
            ),

            (
                "soc_valid",
                "State of charge estimate"
            )

        ]:

            if telemetry.get(field) not in (
                True, 1
            ):

                conditions.append(

                    create_condition(

                        field.upper() + "_INVALID",

                        "ERROR",

                        "NODE1",

                        f"{label} unavailable",

                        "Acquisition validity "
                        "flag is not asserted."
                    )
                )

        if telemetry.get(
            "solar_valid"
        ) not in (True, 1):

            conditions.append(

                create_condition(

                    "SOLAR_UNAVAILABLE",

                    "INFO",

                    "NODE1",

                    "Solar measurement unavailable",

                    "Independent PV power "
                    "measurement is not available."
                )
            )

        soc = valid_value(

            telemetry,

            "soc",

            "soc_valid"
        )

        voltage = valid_value(

            telemetry,

            "battery_voltage",

            "battery_valid"
        )

        current = valid_value(

            telemetry,

            "battery_current",

            "battery_valid"
        )

        load_voltage = valid_value(

            telemetry,

            "load_voltage",

            "load_valid"
        )

        # ------------------------------------------
        # SOC THRESHOLDS
        # ------------------------------------------

        if soc is not None:

            if not 0 <= soc <= 100:

                conditions.append(

                    create_condition(

                        "SOC_OUT_OF_RANGE",

                        "ERROR",

                        "NODE1",

                        "Invalid SoC estimate",

                        f"Reported SoC: {soc:.2f}%"
                    )
                )

            elif soc <= 10:

                conditions.append(

                    create_condition(

                        "BATTERY_CRITICAL_SOC",

                        "CRITICAL",

                        "NODE1",

                        "Critical battery reserve",

                        f"SoC: {soc:.2f}% | "
                        "Battery load cutoff: 10%"
                    )
                )

            elif soc <= 20:

                conditions.append(

                    create_condition(

                        "BATTERY_LOW_SOC",

                        "WARNING",

                        "NODE1",

                        "Low battery energy",

                        f"SoC: {soc:.2f}% | "
                        "Secondary load threshold: 20%"
                    )
                )

        # ------------------------------------------
        # BATTERY VOLTAGE
        # ------------------------------------------

        if voltage is not None:

            if voltage > 4.2:

                conditions.append(

                    create_condition(

                        "BATTERY_OVERVOLTAGE",

                        "CRITICAL",

                        "NODE1",

                        "Battery overvoltage",

                        f"Voltage: {voltage:.3f} V | "
                        "Configured maximum: 4.2 V"
                    )
                )

            elif voltage < 3.0:

                conditions.append(

                    create_condition(

                        "BATTERY_UNDERVOLTAGE",

                        "CRITICAL",

                        "NODE1",

                        "Battery undervoltage",

                        f"Voltage: {voltage:.3f} V | "
                        "Configured minimum: 3.0 V"
                    )
                )

        # ------------------------------------------
        # CHARGING CURRENT
        # ------------------------------------------

        if current is not None:

            if current > 0.32:

                conditions.append(

                    create_condition(

                        "CHARGE_CURRENT_PROTECTION",

                        "CRITICAL",

                        "NODE1",

                        "Charging protection limit exceeded",

                        f"Current: {current * 1000:.1f} mA | "
                        "Controller trip threshold: 320 mA"
                    )
                )

            elif current > 0.30:

                conditions.append(

                    create_condition(

                        "CHARGE_CURRENT_HIGH",

                        "WARNING",

                        "NODE1",

                        "Configured charging current exceeded",

                        f"Current: {current * 1000:.1f} mA | "
                        "Configured limit: 300 mA"
                    )
                )

        # ------------------------------------------
        # Load voltage is estimated, not measured.
        # Physical bus overvoltage cannot be assessed.

    # ----------------------------------------------
    # NODE2 PREDICTION MONITORING
    # ----------------------------------------------

    if decision_fresh:

        if decision.get(
            "prediction_valid"
        ) not in (True, 1):

            conditions.append(

                create_condition(

                    "PREDICTION_UNAVAILABLE",

                    "WARNING",

                    "NODE2",

                    "Energy state classification unavailable",

                    str(
                        decision.get(
                            "prediction_status",
                            "Unknown prediction status"
                        )
                    )
                )
            )

        else:
            try:
                payload = json.loads(
                    decision.get("payload_json") or "{}"
                )
            except (TypeError, ValueError):
                payload = {}

            state = payload.get(
                "predicted_state",
                decision.get("predicted_state")
            )

            if state == "CRITICAL":
                conditions.append(
                    create_condition(
                        "PREDICTED_CRITICAL_STATE",
                        "WARNING",
                        "NODE2",
                        "Critical energy state predicted",
                        "Decision Tree predicts SoC "
                        "at or below 10% in 15 minutes."
                    )
                )

            elif state == "LOW":
                conditions.append(
                    create_condition(
                        "PREDICTED_LOW_STATE",
                        "WARNING",
                        "NODE2",
                        "Low energy state predicted",
                        "Decision Tree predicts SoC "
                        "between 10% and 20% in 15 minutes."
                    )
                )

        if decision.get(
            "tinyml_ready"
        ) not in (True, 1):

            conditions.append(

                create_condition(

                    "TINYML_NOT_READY",

                    "INFO",

                    "NODE2",

                    "Decision Tree model not ready",

                    "Model availability has "
                    "not been confirmed."
                )
            )

    # ----------------------------------------------
    # NODE3 ACTUATOR MONITORING
    # ----------------------------------------------

    if feedback_fresh:

        try:
            payload = json.loads(
                feedback.get("payload_json") or "{}"
            )
        except (TypeError, ValueError):
            payload = {}

        actuator_status = payload.get(
            "status",
            feedback.get("status")
        )

        if actuator_status == "DECISION_TIMEOUT":
            conditions.append(
                create_condition(
                    "NODE3_WATCHDOG_ACTIVE",
                    "ERROR",
                    "NODE3",
                    "Command watchdog activated",
                    "Node3 entered its safe state."
                )
            )

        elif actuator_status == "INTERLOCK_VIOLATION":
            conditions.append(
                create_condition(
                    "NODE3_INTERLOCK_REJECTION",
                    "CRITICAL",
                    "NODE3",
                    "Unsafe command rejected",
                    "Node3 reported an interlock violation."
                )
            )

        command_age = feedback.get(
            "decision_age_ms"
        )

        if (

            isinstance(command_age, (int, float))

            and command_age >= 30000
        ):

            conditions.append(

                create_condition(

                    "COMMAND_TIMEOUT",

                    "ERROR",

                    "NODE3",

                    "Actuator command timeout",

                    f"Reported command age: "
                    f"{command_age / 1000:.1f} s"
                )
            )

        fields = [

            "relay1_state",

            "relay2_state",

            "relay3_state",

            "relay4_state",

            "led1_state",

            "led2_state"
        ]

        states = [

            feedback.get(field)

            for field in fields
        ]

        if all(

            state in (True, False, 0, 1)

            for state in states
        ):

            r1, r2, r3, r4, led1, led2 = states

            violations = [

                (

                    r1 and r3,

                    "CHARGE_DISCHARGE_CONFLICT",

                    "Battery supply and charging "
                    "enabled simultaneously"
                ),

                (

                    r1 and r4,

                    "CONVERTER_CONFLICT",

                    "Both supply converters enabled"
                ),

                (

                    r1 and r2,

                    "BATTERY_SELECTOR_CONFLICT",

                    "Battery converter enabled "
                    "with solar source selected"
                ),

                (

                    bool(r2) != bool(r4),

                    "SOLAR_SELECTOR_CONFLICT",

                    "Solar selector and converter "
                    "states are inconsistent"
                ),

                (

                    led2 and not led1,

                    "PRIORITY_LOAD_CONFLICT",

                    "Secondary load enabled "
                    "without priority load"
                ),

                (

                    (led1 or led2)

                    and not (r1 or r4),

                    "LOAD_WITHOUT_SUPPLY",

                    "Load enabled without "
                    "an active supply path"
                )
            ]

            for violation, code, message in violations:

                if violation:

                    conditions.append(

                        create_condition(

                            code,

                            "CRITICAL",

                            "NODE3",

                            "Reported interlock violation",

                            message
                        )
                    )

        else:

            conditions.append(

                create_condition(

                    "INVALID_ACTUATOR_STATE",

                    "ERROR",

                    "NODE3",

                    "Invalid actuator feedback",

                    "One or more actuator states "
                    "are missing or invalid."
                )
            )

        if feedback.get(
            "hardware_enabled"
        ) not in (True, 1):

            conditions.append(

                create_condition(

                    "HARDWARE_OUTPUTS_DISABLED",

                    "INFO",

                    "NODE3",

                    "Physical outputs disabled",

                    "Controller is operating "
                    "with logical outputs."
                )
            )

    return sorted(

        conditions,

        key=lambda condition:

            SEVERITY_RANK.get(

                condition["severity"],

                99
            )
    )


# ==================================================
# 4. EVENT FILTERING
# ==================================================

def filter_events(
    df,
    hours,
    severities,
    nodes,
    search
):

    if df.empty:
        return df

    result = df.copy()

    if hours is not None:

        now = pd.Timestamp.now(
            tz="UTC"
        )

        start = (

            now - pd.Timedelta(hours=hours)
        )

        result = result.loc[

            (result["received_at"] >= start)

            & (result["received_at"] <= now)
        ]

    if "severity" in result.columns:

        result = result.loc[

            result["severity"].isin(severities)
        ]

    if "node_id" in result.columns:

        result = result.loc[

            result["node_id"].isin(nodes)
        ]

    if search.strip():

        text = (

            result["event"]

            .fillna("")

            .astype(str)
        )

        result = result.loc[

            text.str.contains(

                search.strip(),

                case=False,

                regex=False,

                na=False
            )
        ]

    return result.reset_index(drop=True)


# ==================================================
# 5. EVENT DISTRIBUTION CHART
# ==================================================

def event_distribution_chart(df):

    title = "Event Severity Distribution"

    if df.empty:
        return empty_chart(
            title,
            "No logged events"
        )

    counts = (

        df["severity"]

        .value_counts()

        .reindex(SEVERITIES, fill_value=0)
    )

    fig = go.Figure(

        go.Bar(

            x=counts.index,

            y=counts.values,

            marker_color=[

                SEVERITY_COLORS[level]

                for level in counts.index
            ],

            text=counts.values,

            textposition="auto",

            hovertemplate=(

                "%{x}: %{y} events"

                "<extra></extra>"
            )
        )
    )

    apply_layout(

        fig,

        title,

        height=340,

        y_title="Event count"
    )

    fig.update_xaxes(

        type="category",

        tickformat=None
    )

    fig.update_yaxes(
        rangemode="tozero"
    )

    return fig


# ==================================================
# 6. EVENT TIMELINE
# ==================================================

def event_timeline_chart(df):

    title = "System Event Timeline"

    if df.empty:
        return empty_chart(title)

    fig = go.Figure()

    for severity in SEVERITIES:

        subset = df.loc[

            df["severity"] == severity
        ]

        if subset.empty:
            continue

        fig.add_trace(

            go.Scatter(

                x=subset["received_at"],

                y=[severity] * len(subset),

                mode="markers",

                name=severity,

                marker={

                    "size": 9,

                    "color": SEVERITY_COLORS[
                        severity
                    ]
                },

                customdata=subset[

                    ["node_id", "event"]

                ].to_numpy(),

                hovertemplate=(

                    "Node: %{customdata[0]}<br>"

                    "Event: %{customdata[1]}"

                    "<extra></extra>"
                )
            )
        )

    if not fig.data:
        return empty_chart(title)

    apply_layout(

        fig,

        title,

        height=340
    )

    fig.update_layout(
        hovermode="closest"
    )

    fig.update_yaxes(

        categoryorder="array",

        categoryarray=[

            "INFO",

            "WARNING",

            "ERROR",

            "CRITICAL"
        ]
    )

    return fig


# ==================================================
# 7. MAIN ALARMS & EVENTS PAGE
# ==================================================

def render_events(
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

            "Alarms & Events",

            "System protection, incident monitoring "
            "and historical event analysis"
        )

    with source:

        source_indicator(data_source)

    # ----------------------------------------------
    # ACTIVE CONDITIONS
    # ----------------------------------------------

    conditions = detect_active_conditions(

        telemetry,

        decision,

        feedback,

        data_source
    )

    section_header(

        "Active Condition Summary",

        "alert"
    )

    counts = {

        severity: sum(

            condition["severity"] == severity

            for condition in conditions
        )

        for severity in SEVERITIES
    }

    cards = [

        (
            "Critical Conditions",
            "CRITICAL",
            "danger",
            "alert"
        ),

        (
            "System Errors",
            "ERROR",
            "warning",
            "alert"
        ),

        (
            "Warnings",
            "WARNING",
            "warning",
            "shield"
        ),

        (
            "Information",
            "INFO",
            "electrical",
            "network"
        )
    ]

    columns = st.columns(4)

    for column, card in zip(columns, cards):

        label, severity, color, icon_name = card

        with column:

            kpi_card(

                label,

                counts[severity],

                "",

                icon_name,

                color,

                "Current detected conditions",

                decimals=0
            )

    if counts["CRITICAL"] > 0:

        st.error(

            "Critical conditions detected. "
            "Inspect the reported system state "
            "before physical operation."
        )

    elif counts["ERROR"] > 0:

        st.warning(

            "Functional errors detected. "
            "Inspect acquisition and control status."
        )

    elif counts["WARNING"] > 0:

        st.warning(

            "The system has degraded or "
            "unavailable monitoring conditions."
        )

    else:

        st.info(

            "No critical, error or warning conditions "
            "detected in the available records. "
            "This does not establish hardware safety."
        )

    # ----------------------------------------------
    # ACTIVE CONDITION DETAILS
    # ----------------------------------------------

    section_header(

        "Active System Conditions",

        "shield"
    )

    severity_styles = {

        "CRITICAL": "danger",

        "ERROR": "danger",

        "WARNING": "warning",

        "INFO": "electrical"
    }

    if conditions:

        for condition in conditions:

            status_row(

                condition["message"],

                condition["severity"],

                (

                    condition["node"]

                    + " | "

                    + condition["detail"]
                ),

                severity_styles.get(

                    condition["severity"],

                    "neutral"
                ),

                "alert"
            )

    else:

        st.info(
            "No active conditions detected."
        )

    st.caption(

        "Active conditions are evaluated dynamically "
        "from the selected telemetry stream. "
        "They are not automatically inserted into "
        "the persistent event journal."
    )

    # ----------------------------------------------
    # EVENT JOURNAL
    # ----------------------------------------------

    section_header(

        "Persistent Event Journal",

        "database"
    )

    records = get_history(

        "events",

        limit=MAX_EVENT_RECORDS
    )

    df = prepare_data(records)

    st.caption(

        "The current event schema does not include "
        "a dedicated data-source field. This journal "
        "therefore contains events from all sources."
    )

    if df.empty:

        st.info(

            "No MQTT events have been "
            "recorded in SQLite."
        )

        c1, c2 = st.columns(2)

        with c1:

            render_chart(

                empty_chart(

                    "Event Severity Distribution",

                    "No logged events"
                ),

                key="events_empty_distribution"
            )

        with c2:

            render_chart(

                empty_chart(

                    "System Event Timeline",

                    "No logged events"
                ),

                key="events_empty_timeline"
            )

        return

    # ----------------------------------------------
    # NORMALIZE EVENT FIELDS
    # ----------------------------------------------

    df["severity"] = (

        df["severity"]

        .fillna("UNKNOWN")

        .astype(str)

        .str.upper()
    )

    df["node_id"] = (

        df["node_id"]

        .fillna("UNKNOWN")

        .astype(str)
    )

    df["event"] = (

        df["event"]

        .fillna("UNKNOWN")

        .astype(str)
    )

    if len(records) >= MAX_EVENT_RECORDS:

        st.warning(

            "The journal reached its query limit. "
            "Older events may not be included."
        )

    # ----------------------------------------------
    # FILTER CONTROLS
    # ----------------------------------------------

    c1, c2, c3 = st.columns(3)

    with c1:

        period = st.selectbox(

            "Event period",

            list(EVENT_PERIODS.keys()),

            index=2,

            key="events_period"
        )

    with c2:

        severity_options = list(

            dict.fromkeys(

                SEVERITIES

                + df["severity"].unique().tolist()
            )
        )

        selected_severities = st.multiselect(

            "Severity",

            severity_options,

            default=severity_options,

            key="events_severity"
        )

    with c3:

        node_options = sorted(

            df["node_id"].unique().tolist()
        )

        selected_nodes = st.multiselect(

            "Source node",

            node_options,

            default=node_options,

            key="events_nodes"
        )

    search = st.text_input(

        "Search event",

        placeholder="Event name or error code",

        key="events_search"
    )

    filtered = filter_events(

        df,

        EVENT_PERIODS[period],

        selected_severities,

        selected_nodes,

        search
    )

    st.caption(

        f"Showing {len(filtered):,} "
        f"of {len(df):,} available events."
    )

    # ----------------------------------------------
    # LOGGED EVENT COUNTS
    # ----------------------------------------------

    section_header(

        "Logged Event Statistics",

        "chart"
    )

    columns = st.columns(4)

    for column, card in zip(columns, cards):

        label, severity, color, icon_name = card

        count = int(

            (filtered["severity"] == severity).sum()
        )

        with column:

            kpi_card(

                f"Logged {severity}",

                count,

                "",

                icon_name,

                color,

                "Filtered persistent events",

                decimals=0
            )

    # ----------------------------------------------
    # EVENT CHARTS
    # ----------------------------------------------

    c1, c2 = st.columns(2)

    with c1:

        render_chart(

            event_distribution_chart(filtered),

            key="events_distribution"
        )

    with c2:

        render_chart(

            event_timeline_chart(filtered),

            key="events_timeline"
        )

    # ----------------------------------------------
    # EVENT TABLE
    # ----------------------------------------------

    section_header(

        "Event History",

        "clock"
    )

    display_columns = [

        "id",

        "received_at",

        "severity",

        "node_id",

        "event",

        "operating_mode",

        "topic"
    ]

    available_columns = [

        column

        for column in display_columns

        if column in filtered.columns
    ]

    st.dataframe(

        filtered[available_columns]

        .sort_values(

            "received_at",

            ascending=False
        ),

        use_container_width=True,

        hide_index=True
    )

    # ----------------------------------------------
    # EVENT PAYLOAD INSPECTION
    # ----------------------------------------------

    if not filtered.empty:

        with st.expander(
            "Inspect event payload"
        ):

            event_ids = (

                filtered["id"]

                .iloc[::-1]

                .tolist()
            )

            selected_id = st.selectbox(

                "Event ID",

                event_ids,

                key="events_payload_id"
            )

            event = filtered.loc[

                filtered["id"] == selected_id

            ].iloc[0]

            payload = event.get(
                "payload_json"
            )

            try:

                st.json(

                    json.loads(payload)
                )

            except (

                TypeError,

                ValueError
            ):

                st.text(str(payload))

    # ----------------------------------------------
    # EXPORT
    # ----------------------------------------------

    section_header(

        "Event Journal Export",

        "database"
    )

    export_date = pd.Timestamp.now(

        tz="UTC"

    ).strftime("%Y%m%d_%H%M%S")

    st.download_button(

        "Export Filtered Events CSV",

        data=filtered.to_csv(

            index=False

        ).encode("utf-8"),

        file_name=(

            f"AEGIS_EVENTS_{export_date}.csv"
        ),

        mime="text/csv",

        disabled=filtered.empty,

        key="events_export"
    )

    st.divider()

    st.caption(

        "AEGIS-EDGE SCADA V2 | "
        "Alarm Monitoring & Event Journal"
    )