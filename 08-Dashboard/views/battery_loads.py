from components.html_renderer import render_html
import math
import streamlit as st
import pandas as pd

from database import get_history

from components.cards import (
    page_header,
    section_header,
    kpi_card,
    status_row,
    actuator_card,
    source_indicator
)

from components.charts import (
    render_chart,
    soc_gauge,
    soc_chart,
    voltage_chart,
    current_chart,
    energy_chart,
    load_chart,
    actuator_timeline
)

from components.energy_flow import valid_value

from views.overview import (
    is_fresh,
    scaled,
    soc_color
)


# ==================================================
# 1. HARDWARE CONFIGURATION
# ==================================================

BATTERY_MODEL = "LG MH1 18650"

BATTERY_CAPACITY_AH = 3.2

BATTERY_NOMINAL_VOLTAGE = 3.7

BATTERY_CAPACITY_WH = 11.84

BATTERY_MAX_VOLTAGE = 4.2

BATTERY_MIN_VOLTAGE = 3.0

MAX_CHARGE_CURRENT = 0.30

SOC_CRITICAL = 10

SOC_LOW = 20

SOC_LED1_RECOVERY = 15

SOC_LED2_RECOVERY = 25

LOAD_VOLTAGE = 5.0

LED1_RESISTANCE = 220

LED2_RESISTANCE = 220

LED1_VF = 2.0

LED2_VF = 2.2

LED1_CURRENT = (
    LOAD_VOLTAGE - LED1_VF
) / LED1_RESISTANCE

LED2_CURRENT = (
    LOAD_VOLTAGE - LED2_VF
) / LED2_RESISTANCE

LED1_POWER = LOAD_VOLTAGE * LED1_CURRENT

LED2_POWER = LOAD_VOLTAGE * LED2_CURRENT

BOOST_EFFICIENCY = 0.85

BOOST_IDLE_POWER = 0.010


# ==================================================
# 2. BATTERY CONDITION
# ==================================================

def battery_condition(current):

    if current is None:
        return "UNKNOWN", "neutral"

    if current > 0.001:
        return "CHARGING", "success"

    if current < -0.001:
        return "DISCHARGING", "electrical"

    return "IDLE", "neutral"


# ==================================================
# 3. AUTONOMY ESTIMATION
# ==================================================

def estimate_autonomy(
    usable_energy,
    battery_power,
    fresh
):

    if not fresh:
        return None

    if usable_energy is None:
        return None

    if battery_power is None:
        return None

    if usable_energy < 0:
        return None

    # Only estimate autonomy during discharge.
    if battery_power >= -0.001:
        return None

    return usable_energy / abs(battery_power)


def theoretical_autonomy(
    usable_energy,
    load_power
):

    if usable_energy is None:
        return None

    if usable_energy < 0:
        return None

    if load_power <= 0:
        return None

    battery_required_power = (

        load_power / BOOST_EFFICIENCY

        + BOOST_IDLE_POWER
    )

    return (
        usable_energy / battery_required_power
    )


# ==================================================
# 4. BATTERY PROTECTION STATUS
# ==================================================

def protection_status(
    soc,
    voltage,
    current,
    fresh
):

    if not fresh:

        return (
            "UNAVAILABLE",
            "neutral",
            "No recent battery telemetry"
        )

    if (
        soc is None
        or voltage is None
        or current is None
    ):

        return (
            "INVALID DATA",
            "warning",
            "Battery protection cannot be assessed"
        )

    if voltage > BATTERY_MAX_VOLTAGE:

        return (
            "OVERVOLTAGE",
            "danger",
            "Battery voltage above 4.2 V"
        )

    if voltage < BATTERY_MIN_VOLTAGE:

        return (
            "UNDERVOLTAGE",
            "danger",
            "Battery voltage below 3.0 V"
        )

    if current > MAX_CHARGE_CURRENT:

        return (
            "CHARGE LIMIT EXCEEDED",
            "danger",
            "Current above configured 300 mA"
        )

    if soc <= SOC_CRITICAL:

        return (
            "CRITICAL RESERVE",
            "danger",
            "Battery-powered loads must be disabled"
        )

    if soc <= SOC_LOW:

        return (
            "LOW BATTERY",
            "warning",
            "Secondary battery-powered load shedding"
        )

    return (
        "WITHIN CONFIGURED LIMITS",
        "success",
        "Reported values within configured limits"
    )


# ==================================================
# 5. PROTECTION THRESHOLD VISUALIZATION
# ==================================================

def render_thresholds(soc):

    marker = ""

    if soc is not None:

        try:

            value = float(soc)

            if math.isfinite(value):

                value = max(
                    0,
                    min(100, value)
                )

                marker = f"""
                <div style="
                    position:absolute;
                    left:{value}%;
                    top:-8px;
                    transform:translateX(-50%);
                    width:3px;
                    height:34px;
                    background:#E2E8F0;
                    border-radius:2px;">
                </div>
                """

        except (ValueError, TypeError):

            pass

    render_html(f"""
        <div class="scada-panel">

            <div class="panel-title">
                Battery Protection Thresholds
            </div>

            <div class="panel-subtitle">
                Battery-powered load management
            </div>

            <div style="
                position:relative;
                display:flex;
                height:18px;
                margin:30px 0 12px;
                border-radius:5px;">

                <div style="
                    width:10%;
                    background:#EF4444;
                    border-radius:5px 0 0 5px;">
                </div>

                <div style="
                    width:10%;
                    background:#F59E0B;">
                </div>

                <div style="
                    width:80%;
                    background:#34D399;
                    border-radius:0 5px 5px 0;">
                </div>

                {marker}

            </div>

            <div style="
                position:relative;
                height:22px;
                font-size:11px;
                color:#94A3B8;">

                <span style="
                    position:absolute;
                    left:0%;">
                    0%
                </span>

                <span style="
                    position:absolute;
                    left:10%;
                    transform:translateX(-50%);">
                    10%
                </span>

                <span style="
                    position:absolute;
                    left:20%;
                    transform:translateX(-50%);">
                    20%
                </span>

                <span style="
                    position:absolute;
                    right:0%;">
                    100%
                </span>

            </div>

        </div>
        """)

    status_row(
        "Normal Battery Region",
        "SOC > 20%",
        "Both loads may operate subject to hysteresis",
        "success",
        "battery"
    )

    status_row(
        "Low Battery Region",
        "10% < SOC <= 20%",
        "Secondary battery-powered load disabled",
        "warning",
        "shield"
    )

    status_row(
        "Critical Battery Region",
        "SOC <= 10%",
        "Battery-powered loads disabled",
        "danger",
        "alert"
    )

    st.caption(
        "Recovery thresholds: LED1 at 15% and "
        "LED2 at 25%. Solar-powered operation "
        "may remain available independently."
    )


# ==================================================
# 6. BATTERY SPECIFICATIONS
# ==================================================

def render_battery_specifications():

    specifications = [

        ("Cell model", BATTERY_MODEL),

        ("Technology", "Lithium-ion"),

        ("Nominal voltage", "3.7 V"),

        ("Nominal capacity", "3200 mAh"),

        ("Nominal energy", "11.84 Wh"),

        ("Maximum voltage", "4.2 V"),

        ("Configured minimum", "3.0 V"),

        ("Configured charge limit", "300 mA"),

        ("Protection circuit", "BMS 1S"),

        ("Charging controller", "CN3791"),

        ("Boost converter", "MT3608"),

        ("Current measurement", "INA226")
    ]

    df = pd.DataFrame(

        specifications,

        columns=["Parameter", "Specification"]
    )

    st.dataframe(

        df,

        hide_index=True,

        use_container_width=True,

        height=460
    )


# ==================================================
# 7. MAIN BATTERY & LOADS PAGE
# ==================================================

def render_battery_loads(
    system,
    data_source,
    history_limit=360
):

    telemetry = system.get("telemetry") or {}

    decision = system.get("decision") or {}

    feedback = system.get("feedback") or {}

    telemetry_fresh = is_fresh(
        telemetry,
        15
    )

    feedback_fresh = (

        is_fresh(feedback, 15)

        and feedback.get("data_source") == data_source
    )

    # ----------------------------------------------
    # PAGE HEADER
    # ----------------------------------------------

    header, source = st.columns([4, 1])

    with header:

        page_header(

            "Battery & Loads",

            "Battery storage supervision, protection "
            "and priority load management"
        )

    with source:

        source_indicator(data_source)

    if not telemetry:

        st.warning(
            "No battery telemetry available."
        )

    elif not telemetry_fresh:

        st.warning(
            "Telemetry is stale. Historical values "
            "are displayed for reference only."
        )

    # ----------------------------------------------
    # ELECTRICAL MEASUREMENTS
    # ----------------------------------------------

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

    power = valid_value(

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

    load_power = valid_value(

        telemetry,

        "load_power",

        "load_valid"
    )

    load_current = valid_value(

        telemetry,

        "load_current",

        "load_valid"
    )

    condition, condition_color = battery_condition(
        current
    )

    autonomy = estimate_autonomy(

        usable_energy,

        power,

        telemetry_fresh
    )

    # ----------------------------------------------
    # BATTERY OVERVIEW
    # ----------------------------------------------

    section_header(
        "Battery Storage Overview",
        "battery"
    )

    left, right = st.columns([1, 2])

    with left:

        render_chart(

            soc_gauge(soc),

            key="battery_soc_gauge"
        )

        status_row(

            "Battery Condition",

            condition if telemetry_fresh
            else f"LAST: {condition}",

            "Based on signed battery current",

            condition_color if telemetry_fresh
            else "neutral",

            "battery"
        )

    with right:

        render_battery_specifications()

    # ----------------------------------------------
    # ELECTRICAL KPI CARDS
    # ----------------------------------------------

    c1, c2, c3, c4 = st.columns(4)

    with c1:

        kpi_card(

            "Battery Voltage",

            voltage,

            "V",

            "voltage",

            "electrical",

            "Configured range: 3.0 - 4.2 V",

            decimals=3
        )

    with c2:

        kpi_card(

            "Battery Current",

            scaled(current, 1000),

            "mA",

            "current",

            "battery",

            "Positive charge / negative discharge",

            decimals=2
        )

    with c3:

        kpi_card(

            "Battery Power",

            scaled(power, 1000),

            "mW",

            "power",

            "battery",

            "Signed terminal power",

            decimals=2
        )

    with c4:

        kpi_card(

            "State of Charge",

            soc,

            "%",

            "battery",

            soc_color(soc),

            "Estimated remaining charge",

            decimals=1,

            progress=soc
        )

    c1, c2, c3, c4 = st.columns(4)

    with c1:

        kpi_card(

            "Stored Energy",

            stored_energy,

            "Wh",

            "energy",

            "electrical",

            "Estimated nominal stored energy",

            decimals=3
        )

    with c2:

        kpi_card(

            "Usable Energy",

            usable_energy,

            "Wh",

            "charging",

            "battery",

            "Above 10% protection reserve",

            decimals=3
        )

    with c3:

        kpi_card(

            "Remaining Capacity",

            None if soc is None
            else BATTERY_CAPACITY_AH * soc / 100,

            "Ah",

            "battery",

            "battery",

            "Estimated remaining charge",

            decimals=3
        )

    with c4:

        kpi_card(

            "Estimated Autonomy",

            autonomy,

            "h",

            "clock",

            "purple",

            "At current battery discharge power",

            decimals=2
        )

    st.caption(

        "Autonomy assumes constant battery discharge "
        "power. It is not a measured runtime or a "
        "TinyML prediction."
    )

    # ----------------------------------------------
    # BATTERY PROTECTION
    # ----------------------------------------------

    section_header(

        "Battery Protection Monitoring",

        "shield"
    )

    protection, color, detail = protection_status(

        soc,

        voltage,

        current,

        telemetry_fresh
    )

    status_row(

        "Battery Protection Assessment",

        protection,

        detail,

        color,

        "shield"
    )

    render_thresholds(soc)

    st.caption(

        "This dashboard assesses reported values. "
        "It does not independently verify BMS "
        "protection or hardware switching."
    )

    # ----------------------------------------------
    # BATTERY HISTORY
    # ----------------------------------------------

    history = get_history(

        "telemetry",

        limit=history_limit,

        data_source=data_source
    )

    feedback_history = get_history(

        "actuator_feedback",

        limit=history_limit,

        data_source=data_source
    )

    section_header(

        "Battery Performance History",

        "chart"
    )

    tab1, tab2, tab3 = st.tabs([

        "State of Charge",

        "Voltage & Current",

        "Energy Storage"
    ])

    with tab1:

        render_chart(

            soc_chart(history),

            key="battery_soc_history"
        )

    with tab2:

        c1, c2 = st.columns(2)

        with c1:

            render_chart(

                voltage_chart(history),

                key="battery_voltage_history"
            )

        with c2:

            render_chart(

                current_chart(history),

                key="battery_current_history"
            )

    with tab3:

        render_chart(

            energy_chart(history),

            key="battery_energy_history"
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

            "LED1 - Priority P1",

            feedback.get("led1_state"),

            "Reported state | Higher energy priority",

            icon_name="load",

            fresh=feedback_fresh
        )

        kpi_card(

            "LED1 Theoretical Power",

            LED1_POWER * 1000,

            "mW",

            "power",

            "electrical",

            f"Estimated current: "
            f"{LED1_CURRENT * 1000:.2f} mA",

            decimals=2
        )

    with c2:

        actuator_card(

            "LED2 - Secondary P2",

            feedback.get("led2_state"),

            "Reported state | Energy shedding",

            icon_name="load",

            fresh=feedback_fresh
        )

        kpi_card(

            "LED2 Theoretical Power",

            LED2_POWER * 1000,

            "mW",

            "power",

            "electrical",

            f"Estimated current: "
            f"{LED2_CURRENT * 1000:.2f} mA",

            decimals=2
        )

    st.caption(

        "Individual LED power values are theoretical "
        "estimates using 220-ohm resistors and assumed "
        "forward voltages. Node1 estimates the "
        "combined load from reported Node3 states. ""No dedicated load INA226 is used."
    )

    # ----------------------------------------------
    # TOTAL LOAD MEASUREMENTS
    # ----------------------------------------------

    c1, c2, c3 = st.columns(3)

    with c1:

        kpi_card(

            "Estimated Load Power",

            scaled(load_power, 1000),

            "mW",

            "power",

            "electrical",

            "Estimated from Node3 actuator states",

            decimals=2
        )

    with c2:

        kpi_card(

            "Estimated Load Current",

            scaled(load_current, 1000),

            "mA",

            "current",

            "electrical",

            "Estimated combined branch current",

            decimals=2
        )

    with c3:

        kpi_card(

            "Nominal Maximum Load",

            (LED1_POWER + LED2_POWER) * 1000,

            "mW",

            "load",

            "solar",

            "Theoretical LED1 + LED2 consumption",

            decimals=2
        )

    render_chart(

        load_chart(history),

        key="battery_load_history"
    )

    # ----------------------------------------------
    # AUTONOMY SCENARIOS
    # ----------------------------------------------

    section_header(

        "Theoretical Autonomy Scenarios",

        "clock"
    )

    scenarios = [

        (
            "Priority load only",
            LED1_POWER
        ),

        (
            "Both loads enabled (theoretical)",
            LED1_POWER + LED2_POWER
        )
    ]

    rows = []

    for name, scenario_power in scenarios:

        required_power = (

            scenario_power / BOOST_EFFICIENCY

            + BOOST_IDLE_POWER
        )

        runtime = theoretical_autonomy(

            usable_energy,

            scenario_power
        )

        rows.append({

            "Scenario": name,

            "Load power (mW)": round(
                scenario_power * 1000,
                2
            ),

            "Battery power required (mW)": round(
                required_power * 1000,
                2
            ),

            "Estimated autonomy (h)": (
                None if runtime is None
                else round(runtime, 2)
            )
        })

    st.dataframe(

        pd.DataFrame(rows),

        use_container_width=True,

        hide_index=True
    )

    st.caption(

        "Model assumptions: MT3608 efficiency 85%, "
        "idle power 10 mW, constant load, no solar "
        "charging. These parameters are not yet "
        "experimentally calibrated. External USB "
        "consumption is excluded."
    )

    # ----------------------------------------------
    # RELAY SUPERVISION
    # ----------------------------------------------

    section_header(

        "Relay & Source Management",

        "relay"
    )

    c1, c2, c3, c4 = st.columns(4)

    relay_configuration = [

        (
            "R1 - Battery",
            "relay1_state",
            "MT3608 battery supply enable"
        ),

        (
            "R2 - Source",
            "relay2_state",
            "ON: Solar / OFF: Battery selection"
        ),

        (
            "R3 - Charging",
            "relay3_state",
            "CN3791 charging path"
        ),

        (
            "R4 - Solar",
            "relay4_state",
            "XL6009 direct solar supply"
        )
    ]

    for column, configuration in zip(

        [c1, c2, c3, c4],

        relay_configuration
    ):

        name, field, description = configuration

        with column:

            actuator_card(

                name,

                feedback.get(field),

                description,

                icon_name="relay",

                fresh=feedback_fresh
            )

    if feedback_fresh:

        feedback_type = feedback.get(

            "feedback_type",

            "UNKNOWN"
        )

        physical_verified = (

            feedback.get(
                "physical_feedback_verified"
            ) in (True, 1)
        )

        status_row(

            "Actuator Feedback",

            feedback_type,

            (
                "Physical feedback reported as verified"

                if physical_verified

                else "Physical switching not independently verified"
            ),

            "success" if physical_verified
            else "warning",

            "relay"
        )

    else:

        status_row(

            "Actuator Feedback",

            "UNAVAILABLE / STALE",

            "Awaiting recent Node3 feedback",

            "neutral",

            "network"
        )

    # ----------------------------------------------
    # ACTUATOR HISTORY
    # ----------------------------------------------

    render_chart(

        actuator_timeline(feedback_history),

        key="battery_actuator_timeline"
    )

    # ----------------------------------------------
    # REPORTED SAFETY INTERLOCKS
    # ----------------------------------------------

    section_header(

        "Actuator Safety Interlocks",

        "shield"
    )

    if not feedback_fresh:

        st.info(

            "Interlock assessment requires "
            "recent actuator feedback."
        )

    else:

        r1 = feedback.get("relay1_state")

        r2 = feedback.get("relay2_state")

        r3 = feedback.get("relay3_state")

        r4 = feedback.get("relay4_state")

        led1 = feedback.get("led1_state")

        led2 = feedback.get("led2_state")

        states = [

            r1, r2, r3, r4, led1, led2
        ]

        if any(

            value not in (0, 1, False, True)

            for value in states
        ):

            st.warning(

                "Incomplete or invalid actuator states."
            )

        else:

            checks = [

                (

                    "Battery charge/discharge interlock",

                    not (r1 and r3),

                    "R1 and R3 must not be enabled together"
                ),

                (

                    "Source converter interlock",

                    not (r1 and r4),

                    "R1 and R4 must not be enabled together"
                ),

                (

                    "Battery source selection",

                    not (r1 and r2),

                    "Battery converter requires NC selection"
                ),

                (

                    "Solar source selection",

                    bool(r2) == bool(r4),

                    "R2 solar selection must match R4"
                ),

                (

                    "Priority load interlock",

                    not (led2 and not led1),

                    "LED2 requires LED1"
                ),

                (

                    "Load supply availability",

                    not (

                        (led1 or led2)

                        and not (r1 or r4)
                    ),

                    "Loads require an enabled supply"
                )
            ]

            for name, passed, description in checks:

                status_row(

                    name,

                    "PASS" if passed else "VIOLATION",

                    description,

                    "success" if passed else "danger",

                    "shield"
                )

            st.caption(

                "Checks apply to reported logical states, "
                "not independent electrical measurements."
            )