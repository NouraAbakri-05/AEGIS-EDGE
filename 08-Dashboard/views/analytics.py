import numpy as np
import pandas as pd
import streamlit as st
import plotly.graph_objects as go

from database import get_history

from components.cards import (
    page_header,
    section_header,
    kpi_card,
    source_indicator,
    format_number
)

from components.charts import (
    prepare_data,
    valid_series,
    apply_layout,
    empty_chart,
    render_chart,
    power_chart,
    voltage_chart,
    current_chart,
    soc_chart,
    energy_chart,
    load_chart,
    actuator_timeline,
    operating_mode_chart
)


# ==================================================
# 1. CONFIGURATION
# ==================================================

MAX_VALID_INTERVAL = 15

MAX_HISTORY_RECORDS = 100000

PERIODS = {
    "Last hour": 1,
    "Last 6 hours": 6,
    "Last 24 hours": 24,
    "Last 7 days": 168,
    "All available records": None
}


# ==================================================
# 2. TIME FILTERING
# ==================================================

def filter_period(df, hours):

    if df.empty or hours is None:
        return df.copy()

    end_time = pd.Timestamp.now(tz="UTC")

    start_time = (
        end_time - pd.Timedelta(hours=hours)
    )

    return df.loc[
        (df["received_at"] >= start_time)
        & (df["received_at"] <= end_time)
    ].copy().reset_index(drop=True)


# ==================================================
# 3. ENERGY INTEGRATION
# ==================================================

def integrate_energy(
    df,
    field,
    validity,
    direction="normal"
):

    if len(df) < 2:
        return None, 0.0

    values = valid_series(
        df,
        field,
        validity
    )

    values = values.where(
        np.isfinite(values)
    )

    if direction == "positive":

        values = values.clip(lower=0)

    elif direction == "negative":

        values = (
            -values
        ).clip(lower=0)

    dt_seconds = (
        df["received_at"]
        .diff()
        .dt.total_seconds()
    )

    previous = values.shift(1)

    valid_intervals = (

        values.notna()

        & previous.notna()

        & (dt_seconds > 0)

        & (dt_seconds <= MAX_VALID_INTERVAL)
    )

    # Exclude intervals across Node1 restarts
    if "uptime_ms" in df.columns:

        uptime = pd.to_numeric(
            df["uptime_ms"],
            errors="coerce"
        )

        valid_intervals &= (
            uptime.diff() > 0
        )

    if not valid_intervals.any():
        return None, 0.0

    interval_energy = (

        (values + previous) / 2

        * dt_seconds / 3600

    ).where(valid_intervals)

    total_energy = float(
        interval_energy.sum()
    )

    coverage_seconds = float(
        dt_seconds.where(
            valid_intervals
        ).sum()
    )

    return total_energy, coverage_seconds


# ==================================================
# 4. CUMULATIVE ENERGY SERIES
# ==================================================

def cumulative_energy(
    df,
    field,
    validity,
    direction="normal"
):

    values = valid_series(
        df,
        field,
        validity
    )

    values = values.where(
        np.isfinite(values)
    )

    if direction == "positive":

        values = values.clip(lower=0)

    elif direction == "negative":

        values = (
            -values
        ).clip(lower=0)

    dt_seconds = (
        df["received_at"]
        .diff()
        .dt.total_seconds()
    )

    previous = values.shift(1)

    valid = (

        values.notna()

        & previous.notna()

        & (dt_seconds > 0)

        & (dt_seconds <= MAX_VALID_INTERVAL)
    )

    if "uptime_ms" in df.columns:

        uptime = pd.to_numeric(
            df["uptime_ms"],
            errors="coerce"
        )

        valid &= uptime.diff() > 0

    increments = (

        (values + previous) / 2

        * dt_seconds / 3600

    ).where(valid)

    cumulative = (
        increments.fillna(0).cumsum()
    )

    return cumulative.where(valid)


# ==================================================
# 5. ENERGY BALANCE CHART
# ==================================================

def energy_balance_chart(df):

    title = "Cumulative Energy Balance"

    if len(df) < 2:

        return empty_chart(
            title,
            "At least two valid samples are required"
        )

    fig = go.Figure()

    streams = [

        (
            "solar_power",
            "solar_valid",
            "normal",
            "Delivered solar power",
            "#F5B942"
        ),

        (
            "load_power",
            "load_valid",
            "normal",
            "Estimated load consumption",
            "#60A5FA"
        ),

        (
            "battery_power",
            "battery_valid",
            "positive",
            "Battery charge",
            "#34D399"
        ),

        (
            "battery_power",
            "battery_valid",
            "negative",
            "Battery discharge",
            "#A78BFA"
        )
    ]

    for field, validity, direction, label, color in streams:

        values = cumulative_energy(
            df,
            field,
            validity,
            direction
        )

        if not values.notna().any():
            continue

        fig.add_trace(

            go.Scatter(

                x=df["received_at"],
                y=values,

                name=label,

                mode="lines+markers",

                line={
                    "color": color,
                    "width": 2
                },

                marker={"size": 3},

                connectgaps=False,

                hovertemplate=(
                    "%{y:.4f} Wh"
                    "<extra>" + label + "</extra>"
                )
            )
        )

    if not fig.data:

        return empty_chart(
            title,
            "No valid consecutive measurements"
        )

    apply_layout(
        fig,
        title,
        height=420,
        y_title="Accumulated energy (Wh)"
    )

    fig.update_yaxes(
        rangemode="tozero"
    )

    return fig


# ==================================================
# 6. ELECTRICAL STATISTICS
# ==================================================

def calculate_statistics(df):

    parameters = [

        (
            "Battery voltage",
            "battery_voltage",
            "battery_valid",
            "V",
            1
        ),

        (
            "Battery current",
            "battery_current",
            "battery_valid",
            "mA",
            1000
        ),

        (
            "Battery power",
            "battery_power",
            "battery_valid",
            "mW",
            1000
        ),

        (
            "Battery SoC",
            "soc",
            "soc_valid",
            "%",
            1
        ),

        (
            "Stored energy",
            "energy_available_wh",
            "soc_valid",
            "Wh",
            1
        ),

        (
            "Usable energy",
            "usable_energy_wh",
            "soc_valid",
            "Wh",
            1
        ),

        (
            "Delivered solar power",
            "solar_power",
            "solar_valid",
            "W",
            1
        ),

        (
            "Estimated load voltage",
            "load_voltage",
            "load_valid",
            "V",
            1
        ),

        (
            "Estimated load current",
            "load_current",
            "load_valid",
            "mA",
            1000
        ),

        (
            "Estimated load power",
            "load_power",
            "load_valid",
            "mW",
            1000
        )
    ]

    rows = []

    for label, field, validity, unit, scale in parameters:

        values = (
            valid_series(
                df,
                field,
                validity
            ) * scale
        )

        values = values[
            np.isfinite(values)
        ]

        if values.empty:

            rows.append({

                "Parameter": label,
                "Unit": unit,

                "Minimum": None,
                "Average": None,
                "Maximum": None,
                "Std. deviation": None,

                "Valid samples": 0,
                "Coverage (%)": 0.0
            })

            continue

        rows.append({

            "Parameter": label,
            "Unit": unit,

            "Minimum": float(values.min()),

            "Average": float(values.mean()),

            "Maximum": float(values.max()),

            "Std. deviation": (
                float(values.std(ddof=0))
            ),

            "Valid samples": len(values),

            "Coverage (%)": (
                100 * len(values) / len(df)
            )
        })

    return pd.DataFrame(rows)


# ==================================================
# 7. BATTERY ENERGY DISTRIBUTION
# ==================================================

def battery_distribution_chart(
    charged,
    discharged
):

    title = "Battery Energy Throughput"

    if charged is None or discharged is None:
        return empty_chart(title)

    if charged + discharged <= 0:

        return empty_chart(
            title,
            "No recorded energy transfer"
        )

    fig = go.Figure(

        go.Pie(

            labels=[
                "Charging",
                "Discharging"
            ],

            values=[
                charged,
                discharged
            ],

            hole=0.72,

            marker={
                "colors": [
                    "#34D399",
                    "#A78BFA"
                ]
            },

            textinfo="percent",

            hovertemplate=(
                "%{label}<br>"
                "%{value:.4f} Wh"
                "<extra></extra>"
            )
        )
    )

    fig.add_annotation(

        text=(
            f"{charged + discharged:.3f}"
            "<br>Wh"
        ),

        x=0.5,
        y=0.5,

        showarrow=False,

        font={
            "size": 17,
            "color": "#E2E8F0"
        }
    )

    apply_layout(
        fig,
        title,
        height=360
    )

    fig.update_layout(
        hovermode="closest"
    )

    return fig


# ==================================================
# 8. DATA QUALITY CHART
# ==================================================

def quality_chart(df):

    title = "Telemetry Data Quality"

    if df.empty:
        return empty_chart(title)

    if "data_quality" not in df.columns:
        return empty_chart(title)

    counts = (
        df["data_quality"]
        .fillna("UNKNOWN")
        .value_counts()
    )

    quality_colors = {

        "VALID": "#34D399",

        "DEGRADED": "#F5B942",

        "INVALID": "#EF4444",

        "UNKNOWN": "#64748B"
    }

    fig = go.Figure(

        go.Bar(

            x=counts.index,

            y=counts.values,

            marker_color=[
                quality_colors.get(
                    status,
                    "#64748B"
                )
                for status in counts.index
            ],

            text=counts.values,

            textposition="auto",

            hovertemplate=(
                "%{x}: %{y} records"
                "<extra></extra>"
            )
        )
    )

    apply_layout(
        fig,
        title,
        height=340,
        y_title="Number of records"
    )

    fig.update_xaxes(
        type="category",
        tickformat=None
    )

    return fig


# ==================================================
# 9. MAIN ANALYTICS PAGE
# ==================================================

def render_analytics(
    system,
    data_source,
    history_limit=360
):

    header, source = st.columns([4, 1])

    with header:

        page_header(

            "Energy Analytics",

            "Historical electrical performance, "
            "energy balance and predictive analysis"
        )

    with source:

        source_indicator(data_source)

    # ----------------------------------------------
    # TIME SELECTION
    # ----------------------------------------------

    period = st.radio(

        "Analysis period",

        list(PERIODS.keys()),

        index=2,

        horizontal=True,

        key="analytics_period"
    )

    hours = PERIODS[period]

    # ----------------------------------------------
    # LOAD DATA FROM SQLITE
    # ----------------------------------------------

    telemetry = get_history(

        "telemetry",

        limit=MAX_HISTORY_RECORDS,

        data_source=data_source
    )

    decisions = get_history(

        "decisions",

        limit=MAX_HISTORY_RECORDS,

        data_source=data_source
    )

    feedback = get_history(

        "actuator_feedback",

        limit=MAX_HISTORY_RECORDS,

        data_source=data_source
    )

    df = filter_period(
        prepare_data(telemetry),
        hours
    )

    df_decisions = filter_period(
        prepare_data(decisions),
        hours
    )

    df_feedback = filter_period(
        prepare_data(feedback),
        hours
    )

    if df.empty:

        st.warning(

            "No telemetry records available "
            "for the selected period."
        )

        return

    # ----------------------------------------------
    # DATA COVERAGE
    # ----------------------------------------------

    first_time = df["received_at"].min()

    last_time = df["received_at"].max()

    duration_hours = (

        last_time - first_time

    ).total_seconds() / 3600

    st.caption(

        f"{len(df):,} telemetry records | "

        f"{first_time:%Y-%m-%d %H:%M:%S} "

        f"to {last_time:%Y-%m-%d %H:%M:%S} UTC"
    )

    if len(telemetry) >= MAX_HISTORY_RECORDS:

        st.warning(

            "History query reached its record limit. "
            "Older records may not be included."
        )

    # ----------------------------------------------
    # ENERGY CALCULATIONS
    # ----------------------------------------------

    solar_energy, solar_coverage = integrate_energy(

        df,

        "solar_power",

        "solar_valid"
    )

    load_energy, load_coverage = integrate_energy(

        df,

        "load_power",

        "load_valid"
    )

    battery_charge, charge_coverage = integrate_energy(

        df,

        "battery_power",

        "battery_valid",

        direction="positive"
    )

    battery_discharge, discharge_coverage = integrate_energy(

        df,

        "battery_power",

        "battery_valid",

        direction="negative"
    )

    # ----------------------------------------------
    # ENERGY KPI CARDS
    # ----------------------------------------------

    section_header(
        "Energy Balance",
        "energy"
    )

    c1, c2, c3, c4 = st.columns(4)

    with c1:

        kpi_card(

            "Delivered Solar Energy",

            solar_energy,

            "Wh",

            "solar",

            "solar",

            f"Valid coverage: {solar_coverage / 3600:.3f} h",

            decimals=4
        )

    with c2:

        kpi_card(

            "Estimated Load Consumption",

            load_energy,

            "Wh",

            "load",

            "electrical",

            f"Valid coverage: {load_coverage / 3600:.3f} h",

            decimals=4
        )

    with c3:

        kpi_card(

            "Battery Charge",

            battery_charge,

            "Wh",

            "charging",

            "battery",

            "Integrated positive battery power",

            decimals=4
        )

    with c4:

        kpi_card(

            "Battery Discharge",

            battery_discharge,

            "Wh",

            "battery",

            "purple",

            "Integrated negative battery power",

            decimals=4
        )

    # ----------------------------------------------
    # ADDITIONAL STATISTICS
    # ----------------------------------------------

    net_battery_energy = None

    if (
        battery_charge is not None
        and battery_discharge is not None
    ):

        net_battery_energy = (

            battery_charge - battery_discharge
        )

    coverage_percent = None

    if duration_hours > 0:

        coverage_percent = (

            100 * load_coverage

            / (duration_hours * 3600)
        )

    c1, c2, c3 = st.columns(3)

    with c1:

        kpi_card(

            "Net Battery Energy",

            net_battery_energy,

            "Wh",

            "energy",

            "battery",

            "Charge minus discharge",

            decimals=4
        )

    with c2:

        kpi_card(

            "Observation Span",

            duration_hours,

            "h",

            "clock",

            "electrical",

            "First to last stored timestamp",

            decimals=3
        )

    with c3:

        kpi_card(

            "Load Data Coverage",

            coverage_percent,

            "%",

            "database",

            "electrical",

            "Valid intervals / observation span",

            decimals=1,

            progress=coverage_percent
        )

    st.caption(

        "Energy integration excludes invalid samples, "
        "intervals longer than 15 seconds and detected "
        "Node1 restarts. Missing intervals are not "
        "assumed to have zero consumption."
    )

    # ----------------------------------------------
    # CONVERT DATAFRAMES FOR CHART COMPONENTS
    # ----------------------------------------------

    telemetry_records = df.to_dict("records")

    decision_records = df_decisions.to_dict("records")

    feedback_records = df_feedback.to_dict("records")

    # ----------------------------------------------
    # ANALYTICS TABS
    # ----------------------------------------------

    section_header(
        "Performance Analysis",
        "chart"
    )

    tab1, tab2, tab3, tab4, tab5 = st.tabs([

        "Energy Balance",

        "Electrical Signals",

        "Battery Performance",

        "Edge Intelligence",

        "Data Quality"
    ])

    # ==============================================
    # TAB 1 - ENERGY BALANCE
    # ==============================================

    with tab1:

        render_chart(

            energy_balance_chart(df),

            key="analytics_energy_balance"
        )

        render_chart(

            power_chart(telemetry_records),

            key="analytics_power_profile"
        )

        left, right = st.columns(2)

        with left:

            render_chart(

                battery_distribution_chart(

                    battery_charge,

                    battery_discharge
                ),

                key="analytics_battery_distribution"
            )

        with right:

            render_chart(

                operating_mode_chart(

                    decision_records
                ),

                key="analytics_operating_modes"
            )

        st.caption(

            "Operating mode distribution is based "
            "on decision record counts, not duration."
        )

    # ==============================================
    # TAB 2 - ELECTRICAL SIGNALS
    # ==============================================

    with tab2:

        left, right = st.columns(2)

        with left:

            render_chart(

                voltage_chart(telemetry_records),

                key="analytics_voltage"
            )

        with right:

            render_chart(

                current_chart(telemetry_records),

                key="analytics_current"
            )

        render_chart(

            load_chart(telemetry_records),

            key="analytics_load"
        )

        render_chart(

            actuator_timeline(feedback_records),

            key="analytics_actuator_timeline"
        )

    # ==============================================
    # TAB 3 - BATTERY PERFORMANCE
    # ==============================================

    with tab3:

        render_chart(

            soc_chart(telemetry_records),

            key="analytics_soc"
        )

        render_chart(

            energy_chart(telemetry_records),

            key="analytics_stored_energy"
        )

        st.caption(

            "Stored and usable energy are estimates "
            "based on nominal battery capacity and SoC."
        )

    # ==============================================
    # TAB 4 - EDGE INTELLIGENCE
    # ==============================================

    with tab4:

        section_header(
            "Energy State Prediction",
            "cpu"
        )

        st.caption(
            "Decision Tree | 5 input features | "
            "15-minute prediction horizon"
        )

        classes = ["NORMAL", "LOW", "CRITICAL"]

        colors = {
            "NORMAL": "#34D399",
            "LOW": "#F5B942",
            "CRITICAL": "#EF4444"
        }

        predictions = df_decisions.copy()

        def extract_state(row):
            import json

            try:
                payload = json.loads(
                    row.get("payload_json") or "{}"
                )
            except (TypeError, ValueError):
                payload = {}

            valid = payload.get(
                "prediction_valid",
                row.get("prediction_valid", False)
            )

            state = payload.get(
                "predicted_state",
                row.get("predicted_state")
            )

            if valid in (True, 1) and state in classes:
                return state

            return "UNAVAILABLE"

        if not predictions.empty:

            predictions["energy_state"] = predictions.apply(
                extract_state,
                axis=1
            )

            valid_predictions = predictions[
                predictions["energy_state"].isin(classes)
            ].copy()

            total = len(predictions)
            valid_count = len(valid_predictions)
            unavailable = total - valid_count

            c1, c2, c3 = st.columns(3)

            with c1:
                kpi_card(
                    "Decision Records",
                    total,
                    "",
                    "cpu",
                    "electrical",
                    "Stored Node2 decisions",
                    decimals=0
                )

            with c2:
                kpi_card(
                    "Valid Predictions",
                    valid_count,
                    "",
                    "check",
                    "battery",
                    "Valid classification results",
                    decimals=0
                )

            with c3:
                kpi_card(
                    "Unavailable Predictions",
                    unavailable,
                    "",
                    "alert",
                    "warning",
                    "Invalid or missing model inputs",
                    decimals=0
                )

            if not valid_predictions.empty:

                counts = (
                    valid_predictions["energy_state"]
                    .value_counts()
                    .reindex(classes, fill_value=0)
                )

                fig = go.Figure(
                    go.Bar(
                        x=classes,
                        y=counts.values,
                        marker_color=[
                            colors[c] for c in classes
                        ],
                        text=counts.values,
                        textposition="auto"
                    )
                )

                apply_layout(
                    fig,
                    "Predicted Energy State Distribution",
                    height=340,
                    y_title="Prediction records"
                )

                fig.update_xaxes(
                    type="category",
                    tickformat=None
                )

                render_chart(
                    fig,
                    key="analytics_class_distribution"
                )

                class_map = {
                    "CRITICAL": 0,
                    "LOW": 1,
                    "NORMAL": 2
                }

                fig = go.Figure()

                for state in classes:

                    subset = valid_predictions[
                        valid_predictions["energy_state"] == state
                    ]

                    fig.add_trace(
                        go.Scatter(
                            x=subset["received_at"],
                            y=subset["energy_state"].map(class_map),
                            mode="markers",
                            name=state,
                            marker={
                                "color": colors[state],
                                "size": 7
                            }
                        )
                    )

                apply_layout(
                    fig,
                    "Energy State Prediction Timeline",
                    height=360,
                    y_title="Predicted state"
                )

                fig.update_yaxes(
                    tickmode="array",
                    tickvals=[0, 1, 2],
                    ticktext=["CRITICAL", "LOW", "NORMAL"],
                    range=[-0.5, 2.5]
                )

                render_chart(
                    fig,
                    key="analytics_class_timeline"
                )

            else:
                st.info(
                    "No valid classification results "
                    "for the selected period."
                )

            if "prediction_method" in predictions.columns:

                methods = (
                    predictions["prediction_method"]
                    .fillna("UNKNOWN")
                    .value_counts()
                    .rename_axis("Inference method")
                    .reset_index(name="Records")
                )

                st.dataframe(
                    methods,
                    use_container_width=True,
                    hide_index=True
                )

        else:
            st.info("No prediction history available.")

        st.caption(
            "NORMAL: future SoC above 20%. "
            "LOW: above 10% and at or below 20%. "
            "CRITICAL: at or below 10%."
        )

        st.caption(
            "Timeline timestamps represent decision receipt "
            "times. Each prediction targets the next 15 minutes. "
            "Prediction counts do not establish model accuracy."
        )

    # ==============================================
    # ==============================================
    # TAB 5 - DATA QUALITY
    # ==============================================

    with tab5:

        render_chart(

            quality_chart(df),

            key="analytics_quality"
        )

        statistics = calculate_statistics(df)

        st.dataframe(

            statistics,

            use_container_width=True,

            hide_index=True,

            column_config={

                "Minimum":
                    st.column_config.NumberColumn(
                        format="%.4f"
                    ),

                "Average":
                    st.column_config.NumberColumn(
                        format="%.4f"
                    ),

                "Maximum":
                    st.column_config.NumberColumn(
                        format="%.4f"
                    ),

                "Std. deviation":
                    st.column_config.NumberColumn(
                        format="%.4f"
                    ),

                "Coverage (%)":
                    st.column_config.NumberColumn(
                        format="%.1f%%"
                    )
            }
        )

    # ----------------------------------------------
    # ELECTRICAL STATISTICS
    # ----------------------------------------------

    section_header(

        "Electrical Statistics Summary",

        "current"
    )

    statistics = calculate_statistics(df)

    st.dataframe(

        statistics.round(4),

        use_container_width=True,

        hide_index=True
    )

    st.caption(

        "Average values are arithmetic means "
        "of valid recorded samples."
    )

    # ----------------------------------------------
    # DATA EXPORT
    # ----------------------------------------------

    section_header(

        "Historical Data Export",

        "database"
    )

    export_df = df.drop(

        columns=["payload_json"],

        errors="ignore"
    )

    export_date = pd.Timestamp.now(

        tz="UTC"

    ).strftime("%Y%m%d_%H%M%S")

    c1, c2, c3 = st.columns(3)

    with c1:

        st.download_button(

            "Export Telemetry CSV",

            data=export_df.to_csv(

                index=False

            ).encode("utf-8"),

            file_name=(

                f"AEGIS_TELEMETRY_"

                f"{data_source}_{export_date}.csv"
            ),

            mime="text/csv",

            key="analytics_export_telemetry"
        )

    with c2:

        st.download_button(

            "Export Statistics CSV",

            data=statistics.to_csv(

                index=False

            ).encode("utf-8"),

            file_name=(

                f"AEGIS_STATISTICS_"

                f"{data_source}_{export_date}.csv"
            ),

            mime="text/csv",

            key="analytics_export_statistics"
        )

    with c3:

        st.download_button(

            "Export Decisions CSV",

            data=df_decisions.drop(

                columns=["payload_json"],

                errors="ignore"

            ).to_csv(

                index=False

            ).encode("utf-8"),

            file_name=(

                f"AEGIS_DECISIONS_"

                f"{data_source}_{export_date}.csv"
            ),

            mime="text/csv",

            key="analytics_export_decisions",

            disabled=df_decisions.empty
        )

    with st.expander(

        "Inspect raw telemetry records"
    ):

        st.dataframe(

            export_df.tail(1000),

            use_container_width=True,

            hide_index=True
        )