from components.html_renderer import render_html
import math
import streamlit as st

from html import escape
from components.icons import icon


# ==================================================
# 1. COLOR SYSTEM
# ==================================================

COLORS = {

    "solar": "#F5B942",
    "battery": "#34D399",
    "electrical": "#60A5FA",
    "purple": "#A78BFA",

    "success": "#22C55E",
    "warning": "#F59E0B",
    "danger": "#EF4444",

    "neutral": "#94A3B8",
    "muted": "#64748B"
}


def get_color(name):

    return COLORS.get(
        name,
        COLORS["neutral"]
    )


# ==================================================
# 2. VALUE FORMATTING
# ==================================================

def format_number(value, decimals=2):

    if value is None:
        return "N/A"

    try:

        number = float(value)

        if not math.isfinite(number):
            return "N/A"

        return f"{number:,.{decimals}f}"

    except (ValueError, TypeError):

        return "N/A"


# ==================================================
# 3. BRAND COMPONENT
# ==================================================

def brand():

    render_html(f"""
        <div class="brand-container">

            <div class="brand-icon">
                {icon("power", 26)}
            </div>

            <div>
                <div class="brand-name">
                    AEGIS-EDGE
                </div>

                <div class="brand-subtitle">
                    Microgrid SCADA
                </div>
            </div>

        </div>
        """)


# ==================================================
# 4. PAGE HEADER
# ==================================================

def page_header(title, subtitle=""):

    render_html(f"""
        <div class="page-header">

            <div class="page-title">
                {escape(str(title))}
            </div>

            <div class="page-subtitle">
                {escape(str(subtitle))}
            </div>

        </div>
        """)


# ==================================================
# 5. SECTION HEADER
# ==================================================

def section_header(title, icon_name="chart"):

    render_html(f"""
        <div class="section-header">

            {icon(icon_name, 19)}

            <span>{escape(str(title))}</span>

        </div>
        """)


# ==================================================
# 6. KPI CARD
# ==================================================

def kpi_card(
    label,
    value,
    unit="",
    icon_name="power",
    color="solar",
    description="",
    decimals=2,
    progress=None
):

    accent = get_color(color)

    display_value = format_number(
        value,
        decimals
    )

    if display_value == "N/A":

        accent = get_color("neutral")
        unit = ""

    progress_html = ""

    if progress is not None:

        try:

            progress = float(progress)

            if math.isfinite(progress):

                progress = max(
                    0,
                    min(100, progress)
                )

                progress_html = f"""
                <div class="kpi-progress">

                    <div class="kpi-progress-fill"
                         style="width:{progress}%;
                                background:{accent};">
                    </div>

                </div>
                """

        except (ValueError, TypeError):

            pass

    render_html(f"""
        <div class="kpi-card">

            <div class="kpi-header">

                <div class="kpi-label">
                    {escape(str(label))}
                </div>

                <div class="kpi-icon"
                     style="background:{accent}18;">

                    {icon(icon_name, 21, accent)}

                </div>

            </div>

            <div class="kpi-value"
                 style="color:{accent};">

                {display_value}

                <span class="kpi-unit">
                    {escape(str(unit))}
                </span>

            </div>

            {progress_html}

            <div class="kpi-description">
                {escape(str(description))}
            </div>

        </div>
        """)


# ==================================================
# 7. STATUS PILL
# ==================================================

def status_pill(label, color="neutral"):

    accent = get_color(color)

    return f"""
    <span class="status-pill"
          style="color:{accent};
                 background:{accent}18;
                 border:1px solid {accent}35;">

        <span class="status-dot"
              style="background:{accent};">
        </span>

        {escape(str(label))}

    </span>
    """


# ==================================================
# 8. STATUS ROW
# ==================================================

def status_row(
    label,
    status,
    detail="",
    color="neutral",
    icon_name="network"
):

    render_html(f"""
        <div class="status-row">

            <div style="display:flex;
                        align-items:center;
                        gap:12px;">

                {icon(icon_name, 21, "#94A3B8")}

                <div>

                    <div class="status-label">
                        {escape(str(label))}
                    </div>

                    <div class="status-detail">
                        {escape(str(detail))}
                    </div>

                </div>

            </div>

            {status_pill(status, color)}

        </div>
        """)


# ==================================================
# 9. ACTUATOR CARD
# ==================================================

def actuator_card(
    name,
    state,
    description="",
    icon_name="relay",
    fresh=False
):

    if state is None:

        label = "UNKNOWN"
        color = "neutral"

    elif state not in (0, 1, False, True):

        label = "INVALID"
        color = "warning"

    elif bool(state):

        label = "ON"
        color = "success"

    else:

        label = "OFF"
        color = "muted"

    if state is not None and not fresh:

        label = f"LAST: {label}"
        color = "neutral"

    accent = get_color(color)

    render_html(f"""
        <div class="actuator-card">

            <div class="kpi-header">

                <div class="actuator-name">
                    {escape(str(name))}
                </div>

                {icon(icon_name, 22, accent)}

            </div>

            <div class="actuator-state"
                 style="color:{accent};">

                {label}

            </div>

            <div class="actuator-description">
                {escape(str(description))}
            </div>

        </div>
        """)


# ==================================================
# 10. DATA SOURCE INDICATOR
# ==================================================

def source_indicator(source):

    if source == "REAL":

        label = "PHYSICAL ACQUISITION"
        color = "electrical"

    elif source == "SIMULATED":

        label = "DEMONSTRATION MODE"
        color = "warning"

    else:

        label = "UNKNOWN SOURCE"
        color = "neutral"

    render_html(status_pill(label, color))