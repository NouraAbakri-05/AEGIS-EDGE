import math
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from plotly.subplots import make_subplots


# ==================================================
# 1. CHART DESIGN SYSTEM
# ==================================================

COLORS = {
    "background": "#111C2E",
    "grid": "#263449",
    "text": "#E2E8F0",
    "muted": "#94A3B8",

    "solar": "#F5B942",
    "battery": "#34D399",
    "load": "#60A5FA",
    "prediction": "#A78BFA",

    "danger": "#EF4444",
    "warning": "#F59E0B"
}


CHART_CONFIG = {
    "displaylogo": False,
    "scrollZoom": True,
    "responsive": True,
    "modeBarButtonsToRemove": [
        "lasso2d",
        "select2d"
    ],
    "toImageButtonOptions": {
        "format": "png",
        "filename": "AEGIS_EDGE_Chart",
        "scale": 3
    }
}


# ==================================================
# 2. DATA PREPARATION
# ==================================================

def prepare_data(records):

    df = pd.DataFrame(records)

    if df.empty:
        return df

    if "received_at" not in df.columns:
        return pd.DataFrame()

    df["received_at"] = pd.to_datetime(
        df["received_at"],
        errors="coerce",
        utc=True
    )

    df = df.dropna(
        subset=["received_at"]
    )

    return df.sort_values(
        "received_at"
    ).reset_index(drop=True)


def numeric_series(df, column):

    if column not in df.columns:

        return pd.Series(
            float("nan"),
            index=df.index
        )

    return pd.to_numeric(
        df[column],
        errors="coerce"
    )


def valid_series(df, column, validity=None):

    values = numeric_series(df, column)

    if validity is not None:

        if validity not in df.columns:
            return values.where(False)

        valid = df[validity].isin([True, 1])

        values = values.where(valid)

    return values


# ==================================================
# 3. COMMON CHART LAYOUT
# ==================================================

def apply_layout(
    fig,
    title,
    height=340,
    y_title=None
):

    fig.update_layout(

        title={
            "text": title,
            "x": 0.02,
            "font": {
                "size": 15,
                "color": COLORS["text"]
            }
        },

        height=height,

        paper_bgcolor=COLORS["background"],
        plot_bgcolor=COLORS["background"],

        font={
            "family": "Segoe UI, Arial",
            "size": 12,
            "color": COLORS["muted"]
        },

        margin={
            "l": 55,
            "r": 25,
            "t": 60,
            "b": 55
        },

        hovermode="x unified",

        hoverlabel={
            "bgcolor": "#172437",
            "font_color": COLORS["text"],
            "bordercolor": COLORS["grid"]
        },

        legend={
            "orientation": "h",
            "y": -0.20,
            "x": 0,
            "font": {"size": 11}
        },

        xaxis={
            "showgrid": True,
            "gridcolor": COLORS["grid"],
            "zeroline": False,
            "tickformat": "%H:%M:%S"
        },

        yaxis={
            "showgrid": True,
            "gridcolor": COLORS["grid"],
            "zerolinecolor": "#475569",
            "title": y_title
        }
    )

    return fig


def empty_chart(title, message="No data available"):

    fig = go.Figure()

    fig.add_annotation(
        text=message,
        x=0.5,
        y=0.5,
        xref="paper",
        yref="paper",
        showarrow=False,
        font={
            "size": 13,
            "color": COLORS["muted"]
        }
    )

    apply_layout(fig, title)

    fig.update_xaxes(visible=False)
    fig.update_yaxes(visible=False)

    return fig


def render_chart(fig, key):

    st.plotly_chart(
        fig,
        use_container_width=True,
        config=CHART_CONFIG,
        key=key
    )


# ==================================================
# 4. GENERIC LINE TRACE
# ==================================================

def add_line(
    fig,
    df,
    column,
    label,
    color,
    unit,
    validity=None,
    dash="solid",
    multiplier=1.0
):

    values = valid_series(
        df,
        column,
        validity
    ) * multiplier

    if values.notna().sum() == 0:
        return False

    fig.add_trace(

        go.Scatter(

            x=df["received_at"],
            y=values,

            name=label,

            mode="lines+markers",

            line={
                "color": color,
                "width": 2,
                "dash": dash
            },

            marker={
                "size": 3
            },

            connectgaps=False,

            hovertemplate=(
                "%{y:.3f} " + unit +
                "<extra>" + label + "</extra>"
            )
        )
    )

    return True


# ==================================================
# 5. POWER PROFILE
# ==================================================

def power_chart(records):

    df = prepare_data(records)

    title = "Energy Power Profile"

    if df.empty:
        return empty_chart(title)

    fig = go.Figure()

    add_line(
        fig, df,
        "solar_power",
        "Solar generation",
        COLORS["solar"],
        "W",
        "solar_valid"
    )

    add_line(
        fig, df,
        "battery_power",
        "Battery power",
        COLORS["battery"],
        "W",
        "battery_valid"
    )

    add_line(
        fig, df,
        "load_power",
        "Load consumption",
        COLORS["load"],
        "W",
        "load_valid"
    )

    if not fig.data:
        return empty_chart(
            title,
            "No valid power measurements"
        )

    fig.add_hline(
        y=0,
        line_color="#64748B",
        line_width=1
    )

    return apply_layout(
        fig,
        title,
        height=370,
        y_title="Power (W)"
    )


# ==================================================
# 6. BATTERY VOLTAGE
# ==================================================

def voltage_chart(records):

    df = prepare_data(records)

    title = "Battery Voltage Monitoring"

    if df.empty:
        return empty_chart(title)

    fig = go.Figure()

    added = add_line(
        fig, df,
        "battery_voltage",
        "Battery voltage",
        COLORS["load"],
        "V",
        "battery_valid"
    )

    if not added:
        return empty_chart(title)

    fig.add_hline(
        y=4.2,
        line_dash="dash",
        line_color=COLORS["warning"],
        annotation_text="Maximum: 4.2 V"
    )

    fig.add_hline(
        y=3.0,
        line_dash="dash",
        line_color=COLORS["danger"],
        annotation_text="Minimum: 3.0 V"
    )

    return apply_layout(
        fig,
        title,
        y_title="Voltage (V)"
    )


# ==================================================
# 7. BATTERY CURRENT
# ==================================================

def current_chart(records):

    df = prepare_data(records)

    title = "Battery Charge / Discharge Current"

    if df.empty:
        return empty_chart(title)

    fig = go.Figure()

    added = add_line(
        fig, df,
        "battery_current",
        "Battery current",
        COLORS["battery"],
        "mA",
        "battery_valid",
        multiplier=1000
    )

    if not added:
        return empty_chart(title)

    fig.add_hline(
        y=0,
        line_color="#64748B",
        line_dash="dash"
    )

    fig.add_hline(
        y=300,
        line_color=COLORS["warning"],
        line_dash="dot",
        annotation_text="Configured charge limit"
    )

    return apply_layout(
        fig,
        title,
        y_title="Current (mA)"
    )


# ==================================================
# 8. STATE OF CHARGE HISTORY
# ==================================================

def soc_chart(records):

    df = prepare_data(records)

    title = "Battery State of Charge History"

    if df.empty:
        return empty_chart(title)

    fig = go.Figure()

    added = add_line(
        fig, df,
        "soc",
        "Battery SoC",
        COLORS["battery"],
        "%",
        "soc_valid"
    )

    if not added:
        return empty_chart(title)

    fig.add_hrect(
        y0=0,
        y1=10,
        fillcolor=COLORS["danger"],
        opacity=0.08,
        line_width=0
    )

    fig.add_hrect(
        y0=10,
        y1=20,
        fillcolor=COLORS["warning"],
        opacity=0.08,
        line_width=0
    )

    fig.add_hline(
        y=10,
        line_color=COLORS["danger"],
        line_dash="dash",
        annotation_text="Critical reserve"
    )

    fig.add_hline(
        y=20,
        line_color=COLORS["warning"],
        line_dash="dash",
        annotation_text="Low battery"
    )

    apply_layout(
        fig,
        title,
        y_title="SoC (%)"
    )

    fig.update_yaxes(range=[0, 100])

    return fig


# ==================================================
# 9. INDUSTRIAL SOC GAUGE
# ==================================================

def soc_gauge(value):

    title = "Battery State of Charge"

    try:
        value = float(value)

        if not math.isfinite(value):
            return empty_chart(title)

        if not 0 <= value <= 100:
            return empty_chart(
                title,
                "Invalid SoC value"
            )

    except (ValueError, TypeError):

        return empty_chart(title)

    if value <= 10:
        accent = COLORS["danger"]

    elif value <= 20:
        accent = COLORS["warning"]

    else:
        accent = COLORS["battery"]

    fig = go.Figure(

        go.Indicator(

            mode="gauge+number",

            value=value,

            number={
                "suffix": "%",
                "font": {
                    "size": 42,
                    "color": accent
                }
            },

            title={
                "text": "STATE OF CHARGE",
                "font": {
                    "size": 12,
                    "color": COLORS["muted"]
                }
            },

            gauge={

                "axis": {
                    "range": [0, 100],
                    "tickwidth": 1,
                    "tickcolor": COLORS["muted"]
                },

                "bar": {
                    "color": accent,
                    "thickness": 0.28
                },

                "bgcolor": COLORS["background"],

                "borderwidth": 0,

                "steps": [
                    {
                        "range": [0, 10],
                        "color": "#48212B"
                    },
                    {
                        "range": [10, 20],
                        "color": "#493A21"
                    },
                    {
                        "range": [20, 100],
                        "color": "#203A39"
                    }
                ],

                "threshold": {
                    "line": {
                        "color": COLORS["danger"],
                        "width": 3
                    },
                    "value": 10
                }
            }
        )
    )

    fig.update_layout(

        height=290,

        paper_bgcolor=COLORS["background"],

        font={
            "family": "Segoe UI, Arial",
            "color": COLORS["text"]
        },

        margin={
            "l": 30,
            "r": 30,
            "t": 55,
            "b": 25
        }
    )

    return fig


# ==================================================
# 10. ENERGY STORAGE HISTORY
# ==================================================

def energy_chart(records):

    df = prepare_data(records)

    title = "Battery Energy Storage"

    if df.empty:
        return empty_chart(title)

    fig = go.Figure()

    add_line(
        fig, df,
        "energy_available_wh",
        "Estimated stored energy",
        COLORS["load"],
        "Wh",
        "soc_valid"
    )

    add_line(
        fig, df,
        "usable_energy_wh",
        "Usable energy",
        COLORS["battery"],
        "Wh",
        "soc_valid"
    )

    if not fig.data:
        return empty_chart(title)

    apply_layout(
        fig,
        title,
        y_title="Energy (Wh)"
    )

    fig.update_yaxes(
        range=[0, 12.5]
    )

    return fig


# ==================================================
# 11. LOAD MONITORING
# ==================================================

def load_chart(records):

    df = prepare_data(records)

    title = "DC Load Monitoring"

    if df.empty:
        return empty_chart(title)

    fig = make_subplots(
        specs=[[{"secondary_y": True}]]
    )

    power = valid_series(
        df,
        "load_power",
        "load_valid"
    ) * 1000

    current = valid_series(
        df,
        "load_current",
        "load_valid"
    ) * 1000

    if power.notna().any():

        fig.add_trace(

            go.Scatter(
                x=df["received_at"],
                y=power,
                name="Load power",
                mode="lines+markers",
                line={
                    "color": COLORS["solar"],
                    "width": 2
                },
                connectgaps=False,
                hovertemplate="%{y:.2f} mW"
            ),

            secondary_y=False
        )

    if current.notna().any():

        fig.add_trace(

            go.Scatter(
                x=df["received_at"],
                y=current,
                name="Load current",
                mode="lines+markers",
                line={
                    "color": COLORS["load"],
                    "width": 2
                },
                connectgaps=False,
                hovertemplate="%{y:.2f} mA"
            ),

            secondary_y=True
        )

    if not fig.data:
        return empty_chart(title)

    apply_layout(fig, title)

    fig.update_yaxes(
        title_text="Power (mW)",
        secondary_y=False
    )

    fig.update_yaxes(
        title_text="Current (mA)",
        showgrid=False,
        secondary_y=True
    )

    return fig


# ==================================================
# 12. TINYML PREDICTION HISTORY
# ==================================================

def prediction_chart(
    telemetry_records,
    decision_records
):

    telemetry = prepare_data(
        telemetry_records
    )

    decisions = prepare_data(
        decision_records
    )

    title = "15-Minute Energy Forecast"

    fig = go.Figure()

    if not telemetry.empty:

        add_line(
            fig,
            telemetry,
            "usable_energy_wh",
            "Estimated usable energy",
            COLORS["battery"],
            "Wh",
            "soc_valid"
        )

    if not decisions.empty:

        predictions = valid_series(
            decisions,
            "predicted_energy_15min_wh",
            "prediction_valid"
        )

        if predictions.notna().any():

            forecast_time = (
                decisions["received_at"] +
                pd.Timedelta(minutes=15)
            )

            fig.add_trace(

                go.Scatter(

                    x=forecast_time,
                    y=predictions,

                    name="Forecast (+15 min)",

                    mode="lines+markers",

                    line={
                        "color": COLORS["prediction"],
                        "width": 2,
                        "dash": "dash"
                    },

                    marker={"size": 4},

                    connectgaps=False,

                    hovertemplate=(
                        "%{y:.3f} Wh"
                        "<extra>Forecast</extra>"
                    )
                )
            )

    if not fig.data:
        return empty_chart(title)

    apply_layout(
        fig,
        title,
        height=370,
        y_title="Usable energy (Wh)"
    )

    fig.update_yaxes(
        range=[0, 11]
    )

    return fig


# ==================================================
# 13. ACTUATOR STATE TIMELINE
# ==================================================

def actuator_timeline(records):

    df = prepare_data(records)

    title = "Actuator Reported-State Timeline"

    if df.empty:
        return empty_chart(title)

    fields = {

        "relay1_state": "R1 - Battery",
        "relay2_state": "R2 - Source",
        "relay3_state": "R3 - Charging",
        "relay4_state": "R4 - Solar",
        "led1_state": "LED1 - Priority",
        "led2_state": "LED2 - Secondary"
    }

    fig = go.Figure()

    tick_values = []
    tick_labels = []

    for index, (field, label) in enumerate(
        fields.items()
    ):

        values = numeric_series(df, field)

        values = values.where(
            values.isin([0, 1])
        )

        if values.notna().sum() == 0:
            continue

        offset = index * 2

        displayed = (
            values * 0.75 + offset
        )

        color = (
            COLORS["solar"]
            if field.startswith("relay")
            else COLORS["battery"]
        )

        fig.add_trace(

            go.Scatter(

                x=df["received_at"],
                y=displayed,

                name=label,

                mode="lines+markers",

                line={
                    "color": color,
                    "width": 2,
                    "shape": "hv"
                },

                marker={"size": 3},

                customdata=values,

                connectgaps=False,

                hovertemplate=(
                    label +
                    ": %{customdata:.0f}"
                    "<extra></extra>"
                )
            )
        )

        tick_values.append(offset + 0.375)
        tick_labels.append(label)

    if not fig.data:
        return empty_chart(title)

    apply_layout(
        fig,
        title,
        height=380
    )

    fig.update_yaxes(
        tickmode="array",
        tickvals=tick_values,
        ticktext=tick_labels,
        showgrid=True
    )

    fig.update_layout(
        showlegend=False,
        margin={
            "l": 135,
            "r": 20,
            "t": 60,
            "b": 40
        }
    )

    return fig


# ==================================================
# 14. OPERATING MODE DISTRIBUTION
# ==================================================

def operating_mode_chart(records):

    df = prepare_data(records)

    title = "Operating Mode Distribution"

    if df.empty:
        return empty_chart(title)

    if "operating_mode" not in df.columns:
        return empty_chart(title)

    counts = (
        df["operating_mode"]
        .dropna()
        .value_counts()
    )

    if counts.empty:
        return empty_chart(title)

    mode_colors = {

        "SOLAR_CHARGING": "#F5B942",
        "SOLAR_ONLY": "#EAB308",
        "SOLAR_LIMITED_CHG": "#FB923C",
        "SOLAR_LIMITED": "#F97316",

        "BATTERY_NORMAL": "#34D399",
        "BATTERY_LOW": "#60A5FA",

        "CHARGING_ONLY": "#A78BFA",
        "CRITICAL": "#EF4444"
    }

    fig = go.Figure(

        go.Pie(

            labels=counts.index.tolist(),
            values=counts.values.tolist(),

            hole=0.72,

            marker={
                "colors": [
                    mode_colors.get(
                        mode,
                        "#64748B"
                    )
                    for mode in counts.index
                ]
            },

            textinfo="percent",

            hovertemplate=(
                "%{label}<br>"
                "%{value} records<br>"
                "%{percent}<extra></extra>"
            )
        )
    )

    fig.add_annotation(
        text=f"{counts.sum()}<br>Records",
        x=0.5,
        y=0.5,
        showarrow=False,
        font={
            "size": 15,
            "color": COLORS["text"]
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