from components.html_renderer import render_html
import html
import json
import paho.mqtt.publish as mqtt_publish
import os

from pathlib import Path
from datetime import datetime, timezone

import streamlit as st

from streamlit_option_menu import option_menu

from database import (
    initialize_database,
    get_latest
)

from views.overview import render_overview
from views.analytics import render_analytics
from views.battery_loads import render_battery_loads
from views.control_center import render_control_center
from views.events import render_events
from views.diagnostics import render_diagnostics


# ==================================================
# 1. APPLICATION CONFIGURATION
# ==================================================

st.set_page_config(
    page_title="AEGIS-EDGE | SCADA V2",
    layout="wide",
    initial_sidebar_state="expanded"
)

BASE_DIR = Path(__file__).resolve().parent

CSS_PATH = BASE_DIR / "assets" / "style.css"

APP_VERSION = "2.0.0"

APP_NAME = "AEGIS-EDGE"

MQTT_HOST = os.getenv(
    "AEGIS_MQTT_HOST",
    "127.0.0.1"
)

MQTT_PORT = os.getenv(
    "AEGIS_MQTT_PORT",
    "1883"
)


# ==================================================
# 2. DATABASE INITIALIZATION
# ==================================================

@st.cache_resource
def setup_database():

    initialize_database()

    return True


try:

    setup_database()

except Exception as exc:

    st.error(
        f"Database initialization failed: {exc}"
    )

    st.stop()


# ==================================================
# 3. LOAD DESIGN SYSTEM
# ==================================================

def load_css():

    if CSS_PATH.exists():

        css = CSS_PATH.read_text(
            encoding="utf-8"
        )

        render_html(f"<style>{css}</style>")

    else:

        st.warning(
            "Custom stylesheet not found."
        )


load_css()


# ==================================================
# 4. ADDITIONAL APPLICATION STYLES
# ==================================================

render_html("""
    <style>

    [data-testid="stSidebar"] {
        background: #0B1424;
        border-right: 1px solid #263449;
    }

    .sidebar-brand {
        display: flex;
        align-items: center;
        gap: 12px;
        padding: 15px 0 20px 0;
    }

    .sidebar-logo {
        width: 44px;
        height: 44px;
        display: flex;
        align-items: center;
        justify-content: center;
        background: rgba(245,185,66,0.10);
        border: 1px solid rgba(245,185,66,0.25);
        border-radius: 10px;
    }

    .sidebar-brand-name {
        font-size: 20px;
        font-weight: 750;
        letter-spacing: 0.8px;
        color: #F1F5F9;
    }

    .sidebar-brand-description {
        color: #94A3B8;
        font-size: 11px;
        letter-spacing: 1px;
    }

    .sidebar-section-label {
        color: #64748B;
        font-size: 10px;
        font-weight: 700;
        letter-spacing: 1.5px;
        margin: 18px 0 8px;
    }

    .sidebar-footer {
        border-top: 1px solid #263449;
        margin-top: 20px;
        padding-top: 16px;
        font-size: 11px;
        line-height: 1.9;
        color: #64748B;
    }

    .system-topbar {
        display: flex;
        align-items: center;
        justify-content: space-between;
        flex-wrap: wrap;
        gap: 12px;
        background: #111C2E;
        border: 1px solid #263449;
        border-radius: 8px;
        padding: 12px 18px;
        margin-bottom: 22px;
    }

    .topbar-title {
        font-size: 12px;
        color: #CBD5E1;
        font-weight: 600;
        letter-spacing: 0.5px;
    }

    .topbar-clock {
        font-size: 11px;
        color: #94A3B8;
        font-family: monospace;
    }

    .source-real {
        color: #34D399;
        font-size: 11px;
        font-weight: 600;
    }

    .source-simulated {
        color: #F5B942;
        font-size: 11px;
        font-weight: 600;
    }

    .app-footer {
        border-top: 1px solid #263449;
        margin-top: 30px;
        padding: 15px 0;
        color: #64748B;
        font-size: 11px;
        text-align: center;
    }

    </style>
    """)


# ==================================================
# 5. SIDEBAR BRAND
# ==================================================

def render_sidebar_brand():

    render_html("""
        <div class="sidebar-brand">

            <div class="sidebar-logo">

                <svg
                    width="26"
                    height="26"
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="#F5B942"
                    stroke-width="1.8"
                    stroke-linecap="round"
                    stroke-linejoin="round">

                    <path d="M12 22s8-4 8-11V5l-8-3-8 3v6c0 7 8 11 8 11z"/>

                    <path d="m13 7-4 6h4l-2 4 5-7h-4z"/>

                </svg>

            </div>

            <div>

                <div class="sidebar-brand-name">
                    AEGIS-EDGE
                </div>

                <div class="sidebar-brand-description">
                    SCADA SYSTEM V2
                </div>

            </div>

        </div>
        """)


# ==================================================
# 6. SIDEBAR NAVIGATION
# ==================================================

with st.sidebar:

    render_sidebar_brand()

    render_html("""
        <div class="sidebar-section-label">
            SUPERVISION
        </div>
        """)

    selected_page = option_menu(

        menu_title=None,

        options=[

            "Overview",

            "Energy Analytics",

            "Battery & Loads",

            "Control Center",

            "Alarms & Events",

            "System Diagnostics"
        ],

        icons=[

            "grid-1x2",

            "graph-up-arrow",

            "battery-charging",

            "sliders",

            "shield-exclamation",

            "activity"
        ],

        default_index=0,

        orientation="vertical",

        key="main_navigation",

        styles={

            "container": {

                "padding": "0!important",

                "background-color": "#0B1424"
            },

            "icon": {

                "color": "#94A3B8",

                "font-size": "16px"
            },

            "nav-link": {

                "font-size": "13px",

                "font-weight": "500",

                "text-align": "left",

                "color": "#CBD5E1",

                "margin": "4px 0",

                "padding": "12px 10px",

                "border-radius": "7px",

                "--hover-color": "#162033"
            },

            "nav-link-selected": {

                "background-color": "#263449",

                "color": "#F5B942",

                "font-weight": "650"
            }
        }
    )

    st.divider()

    # ----------------------------------------------
    # DATA SOURCE
    # ----------------------------------------------

    render_html("""
        <div class="sidebar-section-label">
            DATA CONFIGURATION
        </div>
        """)

    data_source = "REAL"
    st.caption("Real INA226 acquisition only. Load power and SoC are estimates; actuator outputs locked until hardware validation.")

    # ----------------------------------------------
    # HISTORY WINDOW
    # ----------------------------------------------

    history_options = {

        "Last 60 records": 60,

        "Last 180 records": 180,

        "Last 360 records": 360,

        "Last 720 records": 720,

        "Last 2160 records": 2160,

        "Last 8640 records": 8640
    }

    history_selection = st.selectbox(

        "History window",

        list(history_options.keys()),

        index=2,

        key="history_window"
    )

    history_limit = history_options[
        history_selection
    ]

    # ----------------------------------------------
    # REFRESH CONFIGURATION
    # ----------------------------------------------

    st.divider()

    render_html("""
        <div class="sidebar-section-label">
            LIVE MONITORING
        </div>
        """)

    auto_refresh = st.toggle(

        "Automatic refresh",

        value=True,

        key="auto_refresh"
    )

    refresh_seconds = st.selectbox(

        "Refresh interval",

        options=[2, 5, 10, 15],

        index=1,

        format_func=lambda x: f"{x} seconds",

        disabled=not auto_refresh,

        key="refresh_interval"
    )

    st.button(

        "Refresh now",

        use_container_width=True,

        key="refresh_now"
    )

    # ----------------------------------------------
    # BROKER CONFIGURATION
    # ----------------------------------------------

    st.divider()

    render_html("""
        <div class="sidebar-section-label">
            INFRASTRUCTURE
        </div>
        """)

    st.caption("MQTT Broker")

    st.code(
        f"{MQTT_HOST}:{MQTT_PORT}",
        language=None
    )

    st.caption(
        "SQLite persistent storage"
    )

    # ----------------------------------------------
    # SIDEBAR FOOTER
    # ----------------------------------------------

    render_html(f"""
        <div class="sidebar-footer">

            <strong style="color:#CBD5E1;">
                AEGIS-EDGE
            </strong>

            <br>

            Intelligent Solar Microgrid

            <br>

            Master IISE — 2026/2027

            <br>

            Université Ibn Zohr

            <br>

            Software version {APP_VERSION}

        </div>
        """)


# ==================================================
# 7. SYSTEM DATA LOADING
# ==================================================

def load_system_data(source):

    telemetry = get_latest(

        "telemetry",

        data_source=source
    )

    decision = get_latest(

        "decisions",

        data_source=source
    )

    feedback = get_latest(

        "actuator_feedback",

        data_source=source
    )

    for record in (telemetry, decision, feedback):
        if record:
            try:
                payload = json.loads(record.get("payload_json", "{}"))
                for key, value in payload.items():
                    record.setdefault(key, value)
            except (ValueError, TypeError):
                pass
    return {

        "telemetry": telemetry or {},

        "decision": decision or {},

        "feedback": feedback or {}
    }


# ==================================================
# 8. GLOBAL SYSTEM TOPBAR
# ==================================================

def render_topbar(source):

    current_time = datetime.now(

        timezone.utc

    ).strftime(
        "%Y-%m-%d | %H:%M:%S UTC"
    )

    source_class = (

        "source-real"

        if source == "REAL"

        else "source-simulated"
    )

    safe_source = html.escape(source)

    render_html(f"""
        <div class="system-topbar">

            <div class="topbar-title">
                INTELLIGENT SOLAR MICROGRID
            </div>

            <div class="{source_class}">
                DATA SOURCE: {safe_source}
            </div>

            <div class="topbar-clock">
                {current_time}
            </div>

        </div>
        """)


# ==================================================
# 9. PAGE ROUTING
# ==================================================

PAGE_RENDERERS = {

    "Overview": render_overview,

    "Energy Analytics": render_analytics,

    "Battery & Loads": render_battery_loads,

    "Control Center": render_control_center,

    "Alarms & Events": render_events,

    "System Diagnostics": render_diagnostics
}


# ==================================================
# 10. AUTOMATIC REFRESH
# ==================================================

# Control Center is deliberately excluded from
# automatic refresh to avoid interrupting operator
# interactions.

refresh_interval = (

    f"{refresh_seconds}s"

    if auto_refresh
    and selected_page != "Control Center"

    else None
)


@st.fragment(run_every=refresh_interval)
def render_active_page():

    render_topbar(data_source)

    try:

        system = load_system_data(
            data_source
        )

    except Exception as exc:

        st.error(
            f"Unable to load system data: {exc}"
        )

        return

    if selected_page == "Control Center":

        st.caption(
            "Automatic refresh is paused on this "
            "page. Use Refresh now to update "
            "the reported system state."
        )

    renderer = PAGE_RENDERERS.get(
        selected_page
    )

    if renderer is None:

        st.error(
            "Unknown application page."
        )

        return

    try:

        renderer(

            system,

            data_source,

            history_limit=history_limit
        )

    except Exception as exc:

        st.error(

            f"Page rendering failed: "
            f"{selected_page}"
        )

        st.exception(exc)

    render_html("""
        <div class="app-footer">

            AEGIS-EDGE SCADA V2.0
            &nbsp; | &nbsp;
            Embedded Intelligence
            &nbsp; | &nbsp;
            IoT Energy Management
            &nbsp; | &nbsp;
            2026/2027

        </div>
        """)


# ==================================================
# 11. APPLICATION ENTRY POINT
# ==================================================

render_active_page()