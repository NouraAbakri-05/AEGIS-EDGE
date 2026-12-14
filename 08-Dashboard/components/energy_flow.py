from components.html_renderer import render_html
import math
import streamlit as st

from html import escape
from components.icons import icon
from components.cards import format_number


# ==================================================
# 1. COLOR SYSTEM
# ==================================================

SOLAR = "#F5B942"
BATTERY = "#34D399"
LOAD = "#60A5FA"
NEUTRAL = "#64748B"
DANGER = "#EF4444"
SURFACE = "#111C2E"
TEXT = "#E2E8F0"
MUTED = "#94A3B8"


# ==================================================
# 2. DATA UTILITIES
# ==================================================

def valid_value(record, field, validity=None):

    if validity is not None:

        if record.get(validity) not in (True, 1):
            return None

    value = record.get(field)

    try:

        value = float(value)

        if math.isfinite(value):
            return value

    except (ValueError, TypeError):
        pass

    return None


def display_value(value, unit="", decimals=2):

    formatted = format_number(
        value,
        decimals
    )

    if formatted == "N/A":
        return formatted

    return f"{formatted} {unit}".strip()


def get_state(record, field, fresh):

    if not fresh:
        return None

    value = record.get(field)

    if value in (True, 1):
        return True

    if value in (False, 0):
        return False

    return None


def state_label(state):

    if state is None:
        return "UNKNOWN"

    return "ON" if state else "OFF"


def path_state(*states):

    if any(state is False for state in states):
        return False

    if all(state is True for state in states):
        return True

    return None


# ==================================================
# 3. SVG NODE COMPONENT
# ==================================================

def svg_node(
    x,
    y,
    width,
    height,
    title,
    subtitle,
    value,
    icon_name,
    color=NEUTRAL
):

    title = escape(str(title))
    subtitle = escape(str(subtitle))
    value = escape(str(value))

    icon_svg = icon(
        icon_name,
        size=24,
        color=color
    )

    return f"""
    <g>

        <rect
            x="{x}"
            y="{y}"
            width="{width}"
            height="{height}"
            rx="10"
            fill="{SURFACE}"
            stroke="{color}"
            stroke-opacity="0.65"
            stroke-width="1.3"
        />

        <g transform="translate({x + 12},{y + 12})">
            {icon_svg}
        </g>

        <text
            x="{x + 44}"
            y="{y + 28}"
            fill="{color}"
            font-size="12"
            font-weight="600">
            {title}
        </text>

        <text
            x="{x + 12}"
            y="{y + 52}"
            fill="{MUTED}"
            font-size="11">
            {subtitle}
        </text>

        <text
            x="{x + 12}"
            y="{y + 76}"
            fill="{TEXT}"
            font-size="12"
            font-weight="600">
            {value}
        </text>

    </g>
    """


# ==================================================
# 4. SVG ENERGY PATH
# ==================================================

def svg_path(
    path,
    state,
    color,
    marker=None
):

    if state is True:

        stroke = color
        width = 3
        opacity = 1
        dash = "none"

    elif state is False:

        stroke = NEUTRAL
        width = 1.5
        opacity = 0.35
        dash = "none"

    else:

        stroke = NEUTRAL
        width = 1.5
        opacity = 0.7
        dash = "5 5"

    marker_html = ""

    if state is True and marker:

        marker_html = (
            f'marker-end="url(#{marker})"'
        )

    return f"""
    <path
        d="{path}"
        fill="none"
        stroke="{stroke}"
        stroke-width="{width}"
        stroke-opacity="{opacity}"
        stroke-dasharray="{dash}"
        stroke-linecap="round"
        stroke-linejoin="round"
        {marker_html}
    />
    """


# ==================================================
# 5. SVG ARROW MARKERS
# ==================================================

def arrow_markers():

    markers = ""

    for name, color in [
        ("solar-arrow", SOLAR),
        ("battery-arrow", BATTERY),
        ("load-arrow", LOAD)
    ]:

        markers += f"""
        <marker
            id="{name}"
            markerWidth="7"
            markerHeight="7"
            refX="6"
            refY="3.5"
            orient="auto">

            <path
                d="M0 0 L7 3.5 L0 7 Z"
                fill="{color}"
            />

        </marker>
        """

    return f"<defs>{markers}</defs>"


# ==================================================
# 6. ENERGY FLOW COMPONENT
# ==================================================

def render_energy_flow(
    telemetry,
    decision,
    feedback,
    telemetry_fresh=False,
    feedback_fresh=False
):

    telemetry = telemetry or {}
    decision = decision or {}
    feedback = feedback or {}

    # ----------------------------------------------
    # Electrical measurements
    # ----------------------------------------------

    solar_power = valid_value(
        telemetry,
        "solar_power",
        "solar_valid"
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

    soc = valid_value(
        telemetry,
        "soc",
        "soc_valid"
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

    # ----------------------------------------------
    # Feedback source consistency
    # ----------------------------------------------

    source = telemetry.get(
        "data_source",
        "UNKNOWN"
    )

    same_source = (
        feedback.get("data_source") == source
    )

    feedback_fresh = (
        feedback_fresh and same_source
    )

    # ----------------------------------------------
    # Reported actuator states
    # ----------------------------------------------

    r1 = get_state(
        feedback,
        "relay1_state",
        feedback_fresh
    )

    r2 = get_state(
        feedback,
        "relay2_state",
        feedback_fresh
    )

    r3 = get_state(
        feedback,
        "relay3_state",
        feedback_fresh
    )

    r4 = get_state(
        feedback,
        "relay4_state",
        feedback_fresh
    )

    led1 = get_state(
        feedback,
        "led1_state",
        feedback_fresh
    )

    led2 = get_state(
        feedback,
        "led2_state",
        feedback_fresh
    )

    battery_selected = (
        None if r2 is None else not r2
    )

    solar_selected = r2

    battery_supply = path_state(
        r1,
        battery_selected
    )

    solar_supply = path_state(
        r4,
        solar_selected
    )

    if (
        battery_supply is True
        or solar_supply is True
    ):

        bus_enabled = True

    elif (
        battery_supply is False
        and solar_supply is False
    ):

        bus_enabled = False

    else:

        bus_enabled = None

    led1_path = path_state(
        bus_enabled,
        led1
    )

    led2_path = path_state(
        bus_enabled,
        led2
    )

    # ----------------------------------------------
    # Source selector
    # ----------------------------------------------

    if r2 is None:

        selector_label = "UNKNOWN"

    elif r2:

        selector_label = "SOLAR / NO"

    else:

        selector_label = "BATTERY / NC"

    # ----------------------------------------------
    # Battery operating condition
    # ----------------------------------------------

    if battery_current is None:

        battery_condition = "UNAVAILABLE"

    elif battery_current > 0.001:

        battery_condition = "CHARGING"

    elif battery_current < -0.001:

        battery_condition = "DISCHARGING"

    else:

        battery_condition = "IDLE"

    # ----------------------------------------------
    # SVG connections
    # ----------------------------------------------

    paths = ""

    # Solar -> MPPT charger
    paths += svg_path(
        "M115 120 V170",
        r3,
        SOLAR,
        "solar-arrow"
    )

    # MPPT charger -> Battery
    paths += svg_path(
        "M115 260 V310",
        r3,
        BATTERY,
        "battery-arrow"
    )

    # Solar -> XL6009
    paths += svg_path(
        "M210 75 H290",
        r4,
        SOLAR,
        "solar-arrow"
    )

    # XL6009 -> Source selector
    paths += svg_path(
        "M385 120 V170",
        solar_supply,
        SOLAR,
        "solar-arrow"
    )

    # Battery -> MT3608
    paths += svg_path(
        "M210 355 H290",
        r1,
        BATTERY,
        "battery-arrow"
    )

    # MT3608 -> Source selector
    paths += svg_path(
        "M385 310 V260",
        battery_supply,
        BATTERY,
        "battery-arrow"
    )

    # Source selector -> Load bus
    paths += svg_path(
        "M480 215 H560",
        bus_enabled,
        LOAD,
        "load-arrow"
    )

    # Load bus -> LED1
    paths += svg_path(
        "M655 170 V120",
        led1_path,
        LOAD,
        "load-arrow"
    )

    # Load bus -> LED2
    paths += svg_path(
        "M655 260 V310",
        led2_path,
        LOAD,
        "load-arrow"
    )

    # ----------------------------------------------
    # SVG equipment nodes
    # ----------------------------------------------

    nodes = ""

    nodes += svg_node(
        20, 30, 190, 90,
        "SOLAR PANEL",
        "Nominal: 6 V / 2 W",
        display_value(
            solar_power, "W", 3
        ),
        "solar",
        SOLAR
    )

    nodes += svg_node(
        20, 170, 190, 90,
        "CN3791 MPPT",
        "Battery charging path",
        f"R3: {state_label(r3)}",
        "charging",
        SOLAR if r3 else NEUTRAL
    )

    nodes += svg_node(
        20, 310, 190, 90,
        "LI-ION BATTERY",
        "18650 / 3200 mAh / BMS",
        (
            display_value(
                battery_voltage, "V"
            )
            + " | "
            + display_value(
                soc, "%", 1
            )
        ),
        "battery",
        BATTERY
    )

    nodes += svg_node(
        290, 30, 190, 90,
        "XL6009",
        "Solar DC/DC converter",
        f"R4: {state_label(r4)}",
        "power",
        SOLAR if r4 else NEUTRAL
    )

    nodes += svg_node(
        290, 170, 190, 90,
        "SOURCE SELECTOR",
        "Relay R2 / NC - NO",
        selector_label,
        "relay",
        NEUTRAL
    )

    nodes += svg_node(
        290, 310, 190, 90,
        "MT3608",
        "Battery boost converter",
        f"R1: {state_label(r1)}",
        "power",
        BATTERY if r1 else NEUTRAL
    )

    nodes += svg_node(
        560, 170, 190, 90,
        "DC LOAD BUS",
        "INA226 monitoring",
        (
            display_value(
                load_voltage, "V"
            )
            + " | "
            + display_value(
                None if load_power is None
                else load_power * 1000,
                "mW", 1
            )
        ),
        "voltage",
        LOAD
    )

    nodes += svg_node(
        560, 30, 190, 90,
        "LED 1",
        "Priority load / 220 ohm",
        state_label(led1),
        "load",
        LOAD if led1 else NEUTRAL
    )

    nodes += svg_node(
        560, 310, 190, 90,
        "LED 2",
        "Secondary load / 220 ohm",
        state_label(led2),
        "load",
        LOAD if led2 else NEUTRAL
    )

    # ----------------------------------------------
    # Complete SVG
    # ----------------------------------------------

    svg = f"""
    <svg
        xmlns="http://www.w3.org/2000/svg"
        viewBox="0 0 770 430"
        width="100%"
        style="display:block;
               font-family:Segoe UI,Arial,sans-serif;">

        {arrow_markers()}

        {paths}

        {nodes}

    </svg>
    """

    # ----------------------------------------------
    # Data provenance
    # ----------------------------------------------

    feedback_type = feedback.get(
        "feedback_type",
        "UNAVAILABLE"
    )

    physical_verified = (
        feedback_fresh
        and feedback.get(
            "physical_feedback_verified"
        ) in (True, 1)
    )

    if not feedback_fresh:

        feedback_status = (
            "No recent actuator feedback"
        )

    elif physical_verified:

        feedback_status = (
            "Physical feedback reported as verified"
        )

    else:

        feedback_status = (
            f"{feedback_type} — "
            "Physical switching not independently verified"
        )

    measurement_status = (
        "Recent telemetry"
        if telemetry_fresh
        else "Last stored telemetry / unavailable"
    )

    operating_mode = feedback.get(
        "operating_mode",
        "UNKNOWN"
    ) if feedback_fresh else "UNKNOWN"

    # ----------------------------------------------
    # HTML panel
    # ----------------------------------------------

    render_html(f"""
        <div class="scada-panel">

            <div class="panel-title">
                Microgrid Energy Flow
            </div>

            <div class="panel-subtitle">
                DC power routing and reported actuator states
            </div>

            {svg}

            <div style="
                display:flex;
                flex-wrap:wrap;
                gap:18px;
                justify-content:center;
                font-size:11px;
                color:{MUTED};
                padding:12px 0;
            ">

                <span style="color:{SOLAR}">
                    Solar path
                </span>

                <span style="color:{BATTERY}">
                    Battery path
                </span>

                <span style="color:{LOAD}">
                    Load path
                </span>

                <span style="color:{NEUTRAL}">
                    Inactive / unknown
                </span>

            </div>

            <div style="
                border-top:1px solid #263449;
                padding-top:12px;
                font-size:11px;
                color:{MUTED};
                line-height:1.8;
            ">

                Source: {escape(str(source))}
                <br>

                {escape(measurement_status)}
                <br>

                {escape(feedback_status)}

            </div>

        </div>
        """)

    # ----------------------------------------------
    # Additional energy flow details
    # ----------------------------------------------

    c1, c2, c3, c4 = st.columns(4)

    c1.metric(
        "Battery condition",
        battery_condition
    )

    c2.metric(
        "Battery power",
        display_value(
            None if battery_power is None
            else battery_power * 1000,
            "mW", 2
        )
    )

    c3.metric(
        "Load current",
        display_value(
            None if load_current is None
            else load_current * 1000,
            "mA", 2
        )
    )

    c4.metric(
        "Operating mode",
        operating_mode.replace("_", " ")
    )

    # ----------------------------------------------
    # Safety consistency monitoring
    # ----------------------------------------------

    if r1 is True and r3 is True:

        st.error(
            "Reported interlock violation: "
            "battery supply and charging enabled together."
        )

    if r1 is True and r4 is True:

        st.error(
            "Reported interlock violation: "
            "both DC/DC supply paths enabled."
        )

    if led2 is True and led1 is False:

        st.error(
            "Reported priority violation: "
            "LED2 enabled while LED1 is disabled."
        )

    if (
        bus_enabled is False
        and (led1 is True or led2 is True)
    ):

        st.error(
            "Reported actuator inconsistency: "
            "load enabled without a selected supply."
        )