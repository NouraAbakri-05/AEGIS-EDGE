import os
import json
import streamlit as st
import pandas as pd
import paho.mqtt.client as mqtt

from datetime import datetime, timezone

from database import get_history

from components.cards import (
    page_header,
    section_header,
    status_row,
    actuator_card,
    source_indicator
)

from components.charts import (
    actuator_timeline,
    render_chart
)

from views.overview import (
    is_fresh,
    record_age
)


# ==================================================
# 1. MQTT CONFIGURATION
# ==================================================

MQTT_HOST = os.getenv(
    "AEGIS_MQTT_HOST",
    "127.0.0.1"
)

MQTT_PORT = int(
    os.getenv("AEGIS_MQTT_PORT", "1883")
)

MQTT_USERNAME = os.getenv(
    "AEGIS_MQTT_USERNAME"
)

MQTT_PASSWORD = os.getenv(
    "AEGIS_MQTT_PASSWORD"
)

TOPIC_MANUAL_CONTROL = "aegis/control/manual"

COMMANDS_ENABLED = (
    os.getenv("AEGIS_ENABLE_CONTROL", "0") == "1"
)

CONTROLLER_TIMEOUT = 15

FEEDBACK_TIMEOUT = 15


# ==================================================
# 2. MQTT COMMAND PUBLICATION
# ==================================================

def publish_control_command(
    mode,
    led1,
    led2
):

    if not COMMANDS_ENABLED:

        return False, "Remote control is disabled."

    if mode not in ("AUTO", "MANUAL"):

        return False, "Invalid control mode."

    if type(led1) is not bool:

        return False, "Invalid LED1 request."

    if type(led2) is not bool:

        return False, "Invalid LED2 request."

    if mode == "MANUAL" and led2 and not led1:

        return False, (
            "LED2 cannot be requested "
            "without LED1."
        )

    payload = {

        "mode": mode,

        "led1_state": led1,

        "led2_state": led2
    }

    client = mqtt.Client(

        callback_api_version=(
            mqtt.CallbackAPIVersion.VERSION2
        ),

        protocol=mqtt.MQTTv311
    )

    if MQTT_USERNAME:

        client.username_pw_set(

            MQTT_USERNAME,

            MQTT_PASSWORD
        )

    started = False

    try:

        client.connect(

            MQTT_HOST,

            MQTT_PORT,

            keepalive=10
        )

        client.loop_start()

        started = True

        import time

        deadline = time.monotonic() + 3

        while not client.is_connected():

            if time.monotonic() >= deadline:

                return False, (
                    "MQTT connection timeout."
                )

            time.sleep(0.05)

        message = client.publish(

            TOPIC_MANUAL_CONTROL,

            json.dumps(payload),

            qos=0,

            retain=False
        )

        message.wait_for_publish(
            timeout=3
        )

        if (

            message.rc == mqtt.MQTT_ERR_SUCCESS

            and message.is_published()
        ):

            return True, (
                "Command transmitted. "
                "Controller acceptance is not yet confirmed."
            )

        return False, "MQTT publication failed."

    except Exception as exc:

        return False, str(exc)

    finally:

        try:

            client.disconnect()

        except Exception:

            pass

        if started:

            client.loop_stop()


# ==================================================
# 3. COMMAND ELIGIBILITY
# ==================================================

def control_availability(
    telemetry,
    decision,
    feedback,
    data_source
):

    if not COMMANDS_ENABLED:

        return False, (
            "Remote control is disabled "
            "by configuration."
        )

    if data_source != "REAL":

        return False, (
            "Physical control is unavailable "
            "in simulation mode."
        )

    for record in [

        telemetry,

        decision,

        feedback
    ]:

        if record.get("data_source") != "REAL":

            return False, (
                "Inconsistent or unavailable "
                "data source."
            )

    if not is_fresh(telemetry, 15):

        return False, (
            "No recent Node1 telemetry."
        )

    if not is_fresh(
        decision,
        CONTROLLER_TIMEOUT
    ):

        return False, (
            "No recent Node2 decision."
        )

    if not is_fresh(
        feedback,
        FEEDBACK_TIMEOUT
    ):

        return False, (
            "No recent Node3 feedback."
        )

    for flag in [

        "battery_valid",

        "load_valid",

        "soc_valid"
    ]:

        if telemetry.get(flag) not in (True, 1):

            return False, (
                f"Invalid telemetry flag: {flag}"
            )

    if feedback.get(
        "decision_received",
        feedback.get("command_received")
    ) not in (True, 1):

        return False, (
            "Node3 has no active command."
        )

    if feedback.get("hardware_enabled") not in (True, 1):
        return False, (
            "Node3 hardware outputs are disabled."
        )

    if feedback.get("physical_feedback_verified") not in (True, 1):
        return False, (
            "Physical actuator verification is required."
        )

    if feedback.get("safe_mode") in (True, 1):
        return False, (
            "Node3 is operating in safe mode."
        )

    if decision.get("decision_id") != feedback.get(
        "decision_id"
    ):

        return False, (
            "Waiting for matching Node3 feedback."
        )

    return True, (
        "Recent telemetry, controller decision "
        "and matching feedback available."
    )


# ==================================================
# 4. COMMAND PIPELINE STATUS
# ==================================================

def render_command_pipeline(
    telemetry,
    decision,
    feedback
):

    section_header(

        "Command Execution Pipeline",

        "network"
    )

    status_row(

        "Dashboard Interface",

        "AVAILABLE",

        "Operator supervision and control requests",

        "success",

        "dashboard"
    )

    telemetry_recent = is_fresh(
        telemetry,
        15
    )

    status_row(

        "Node1 - Acquisition",

        "RECENT" if telemetry_recent
        else "UNAVAILABLE / STALE",

        "Battery measurements and estimated load",

        "success" if telemetry_recent
        else "neutral",

        "current"
    )

    controller_recent = is_fresh(

        decision,

        CONTROLLER_TIMEOUT
    )

    status_row(

        "Node2 - Energy Manager",

        "RECENT" if controller_recent
        else "UNAVAILABLE / STALE",

        "Safety validation and energy decisions",

        "success" if controller_recent
        else "neutral",

        "cpu"
    )

    feedback_recent = is_fresh(

        feedback,

        FEEDBACK_TIMEOUT
    )

    status_row(

        "Node3 - Actuator Controller",

        "RECENT" if feedback_recent
        else "UNAVAILABLE / STALE",

        "Reported relay and LED states",

        "success" if feedback_recent
        else "neutral",

        "relay"
    )

    decision_id = decision.get(
        "decision_id"
    )

    feedback_id = feedback.get(
        "decision_id"
    )

    matched = (

        controller_recent

        and feedback_recent

        and decision_id is not None

        and decision_id == feedback_id
    )

    status_row(

        "Decision / Feedback Correlation",

        "MATCHED" if matched
        else "NOT CONFIRMED",

        f"Decision: {decision_id} | "
        f"Feedback: {feedback_id}",

        "success" if matched
        else "neutral",

        "check"
    )


# ==================================================
# 5. LAST TRANSMITTED REQUEST
# ==================================================

def render_last_request(
    decision,
    feedback,
    data_source
):

    request = st.session_state.get(
        "last_control_request"
    )

    if not request:

        st.info(
            "No command transmitted "
            "during this dashboard session."
        )

        return

    if request["data_source"] != data_source:

        return

    section_header(

        "Last Operator Request",

        "clock"
    )

    st.dataframe(

        pd.DataFrame([request]),

        use_container_width=True,

        hide_index=True
    )

    request_time = datetime.fromisoformat(
        request["sent_at"]
    )

    try:

        decision_time = datetime.fromisoformat(
            decision["received_at"]
        )

        newer_decision = (
            decision_time >= request_time
        )

    except (KeyError, ValueError, TypeError):

        newer_decision = False

    mode_matches = (

        decision.get("control_mode")

        == request["mode"]
    )

    if (

        newer_decision

        and mode_matches

        and is_fresh(decision, 15)
    ):

        st.info(

            "A recent controller decision matches "
            "the requested control mode. "
            "This is an observed state match, "
            "not a unique command acknowledgement."
        )

        if request["mode"] == "MANUAL":

            requested_states = (

                request["led1_state"],

                request["led2_state"]
            )

            decided_states = (

                decision.get("led1_state"),

                decision.get("led2_state")
            )

            if requested_states != decided_states:

                st.warning(

                    "The reported decision differs "
                    "from the requested load states. "
                    "Safety restrictions or another "
                    "controller decision may apply."
                )

    else:

        st.info(

            "Awaiting a recent matching "
            "controller decision."
        )


# ==================================================
# 6. MAIN CONTROL CENTER PAGE
# ==================================================

def render_control_center(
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

    decision_fresh = is_fresh(
        decision,
        CONTROLLER_TIMEOUT
    )

    feedback_fresh = is_fresh(
        feedback,
        FEEDBACK_TIMEOUT
    )

    # ----------------------------------------------
    # PAGE HEADER
    # ----------------------------------------------

    header, source = st.columns([4, 1])

    with header:

        page_header(

            "Control Center",

            "Remote operation, manual load requests "
            "and automatic energy management"
        )

    with source:

        source_indicator(data_source)

    # ----------------------------------------------
    # CONTROLLER STATUS
    # ----------------------------------------------

    section_header(

        "Controller Status",

        "cpu"
    )

    c1, c2, c3 = st.columns(3)

    c1.metric(

        "Control Mode",

        decision.get("control_mode", "UNKNOWN")

        if decision_fresh

        else "UNKNOWN"
    )

    c2.metric(

        "Operating Mode",

        decision.get(
            "operating_mode",
            "UNKNOWN"
        ).replace("_", " ")

        if decision_fresh

        else "UNKNOWN"
    )

    c3.metric(

        "Controller",

        "RECENT" if decision_fresh
        else "UNAVAILABLE"
    )

    st.caption(

        f"MQTT broker: {MQTT_HOST}:{MQTT_PORT} | "

        f"Command topic: {TOPIC_MANUAL_CONTROL}"
    )

    # ----------------------------------------------
    # CONTROL AVAILABILITY
    # ----------------------------------------------

    available, availability_reason = (
        control_availability(

            telemetry,

            decision,

            feedback,

            data_source
        )
    )

    status_row(

        "Remote Control",

        "AVAILABLE" if available
        else "LOCKED",

        availability_reason,

        "success" if available
        else "warning",

        "shield"
    )

    # ----------------------------------------------
    # CONTROL MODE SELECTION
    # ----------------------------------------------

    section_header(

        "Operation Mode Selection",

        "settings"
    )

    c1, c2 = st.columns(2)

    with c1:

        st.markdown("**Automatic Mode**")

        st.caption(

            "Node2 selects energy sources and loads "
            "using telemetry, energy thresholds "
            "and predictive management."
        )

    with c2:

        st.markdown("**Manual Mode**")

        st.caption(

            "Manual requests require firmware authorization. "
            "The operator requests load states. "
            "Node2 retains authority over safety "
            "and energy availability."
        )

    selected_mode = st.radio(

        "Requested control mode",

        ["AUTO", "MANUAL"],

        horizontal=True,

        key="control_requested_mode"
    )

    # ----------------------------------------------
    # MANUAL LOAD REQUESTS
    # ----------------------------------------------

    section_header(

        "Manual Load Requests",

        "load"
    )

    manual_mode = (
        selected_mode == "MANUAL"
    )

    c1, c2 = st.columns(2)

    with c1:

        actuator_card(

            "LED1 - Priority Load",

            feedback.get("led1_state"),

            "Reported Node3 state",

            icon_name="load",

            fresh=feedback_fresh
        )

        led1_request = st.toggle(

            "Request LED1 ON",

            value=True,

            disabled=not manual_mode or not available,

            key="control_led1_request"
        )

        st.caption(

            "Theoretical consumption: 68.18 mW"
        )

    with c2:

        actuator_card(

            "LED2 - Secondary Load",

            feedback.get("led2_state"),

            "Reported Node3 state",

            icon_name="load",

            fresh=feedback_fresh
        )

        led2_request = st.toggle(

            "Request LED2 ON",

            value=True,

            disabled=(
                not manual_mode
                or not available
                or not led1_request
            ),

            key="control_led2_request"
        )

        st.caption(

            "Theoretical consumption: 63.64 mW"
        )

    if not led1_request:

        led2_request = False

    if selected_mode == "AUTO":

        led1_request = True

        led2_request = True

    # ----------------------------------------------
    # COMMAND PREVIEW
    # ----------------------------------------------

    section_header(

        "Command Preview",

        "terminal"
    )

    payload = {

        "mode": selected_mode,

        "led1_state": bool(led1_request),

        "led2_state": bool(led2_request)
    }

    st.code(

        json.dumps(payload, indent=4),

        language="json"
    )

    confirmed = st.checkbox(

        "I confirm this control request.",

        key="control_confirmation",

        disabled=not available
    )

    if st.button(

        "Apply Control Request",

        type="primary",

        use_container_width=True,

        disabled=(
            not available
            or not confirmed
        ),

        key="control_apply"
    ):

        # Refresh database state before transmission.
        from database import get_latest

        latest_telemetry = get_latest(
            "telemetry",
            data_source=data_source
        ) or {}

        latest_decision = get_latest(
            "decisions",
            data_source=data_source
        ) or {}

        latest_feedback = get_latest(
            "actuator_feedback",
            data_source=data_source
        ) or {}

        still_available, reason = (
            control_availability(

                latest_telemetry,

                latest_decision,

                latest_feedback,

                data_source
            )
        )

        if not still_available:

            st.error(reason)

        else:

            success, message = (
                publish_control_command(

                    selected_mode,

                    bool(led1_request),

                    bool(led2_request)
                )
            )

            if success:

                st.session_state[
                    "last_control_request"
                ] = {

                    "sent_at": datetime.now(
                        timezone.utc
                    ).isoformat(),

                    "data_source": data_source,

                    **payload
                }

                st.success(message)

            else:

                st.error(message)

    render_last_request(

        decision,

        feedback,

        data_source
    )

    # ----------------------------------------------
    # REPORTED ACTUATOR STATES
    # ----------------------------------------------

    section_header(

        "Relay Supervision",

        "relay"
    )

    relay_fields = [

        (
            "R1 - Battery",
            "relay1_state",
            "Battery converter"
        ),

        (
            "R2 - Source",
            "relay2_state",
            "NC battery / NO solar"
        ),

        (
            "R3 - Charging",
            "relay3_state",
            "CN3791 charger"
        ),

        (
            "R4 - Solar",
            "relay4_state",
            "XL6009 converter"
        )
    ]

    columns = st.columns(4)

    for column, relay in zip(

        columns,

        relay_fields
    ):

        name, field, description = relay

        with column:

            actuator_card(

                name,

                feedback.get(field),

                description,

                icon_name="relay",

                fresh=feedback_fresh
            )

    st.caption(

        "Relay states are read-only. "
        "Direct relay switching from the "
        "dashboard is intentionally prohibited."
    )

    # ----------------------------------------------
    # COMMAND EXECUTION PIPELINE
    # ----------------------------------------------

    render_command_pipeline(

        telemetry,

        decision,

        feedback
    )

    # ----------------------------------------------
    # SAFETY CONSTRAINTS
    # ----------------------------------------------

    section_header(

        "Safety Constraints",

        "shield"
    )

    constraints = [

        (
            "Critical Battery Reserve",
            "10%",
            "Battery-powered loads disabled"
        ),

        (
            "Secondary Load Shedding",
            "20%",
            "LED2 battery supply disabled"
        ),

        (
            "Priority Load Recovery",
            "15%",
            "LED1 recovery threshold"
        ),

        (
            "Secondary Load Recovery",
            "25%",
            "LED2 recovery threshold"
        ),

        (
            "Telemetry Freshness",
            "15 s",
            "Node2 stale data protection"
        ),

        (
            "Communication Timeout",
            "30 s",
            "Node3 command watchdog"
        ),

        (
            "Source Switching",
            "INTERLOCKED",
            "No simultaneous converter supply"
        ),

        (
            "Manual Mode",
            "RESTRICTED",
            "Cannot override Node2 safety logic"
        )
    ]

    for name, value, detail in constraints:

        status_row(

            name,

            value,

            detail,

            "electrical",

            "shield"
        )

    st.caption(

        "These are configured software constraints. "
        "Physical protection and relay switching "
        "still require independent hardware validation."
    )

    # ----------------------------------------------
    # ACTUATOR HISTORY
    # ----------------------------------------------

    section_header(

        "Actuator History",

        "chart"
    )

    feedback_history = get_history(

        "actuator_feedback",

        limit=history_limit,

        data_source=data_source
    )

    render_chart(

        actuator_timeline(feedback_history),

        key="control_actuator_timeline"
    )

    # ----------------------------------------------
    # DECISION HISTORY
    # ----------------------------------------------

    section_header(

        "Controller Decision History",

        "database"
    )

    decisions = get_history(

        "decisions",

        limit=100,

        data_source=data_source
    )

    if decisions:

        df = pd.DataFrame(decisions)

        def extract_prediction(row):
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

            if valid in (True, 1) and state in (
                "NORMAL", "LOW", "CRITICAL"
            ):
                return state

            return "UNAVAILABLE"

        df["predicted_state"] = df.apply(
            extract_prediction,
            axis=1
        )

        fields = [

            "received_at",

            "decision_id",

            "control_mode",

            "operating_mode",

            "reason",

            "led1_state",

            "led2_state",

            "prediction_method",
            "predicted_state"
        ]

        available_fields = [

            field for field in fields

            if field in df.columns
        ]

        st.dataframe(

            df[available_fields].iloc[::-1],

            use_container_width=True,

            hide_index=True
        )

    else:

        st.info(
            "No controller decisions recorded."
        )

    st.divider()

    st.caption(

        "AEGIS-EDGE SCADA V2 | "
        "Supervisory Control Interface"
    )