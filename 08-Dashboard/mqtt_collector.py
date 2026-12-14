import json
import math
import os
import time

import paho.mqtt.client as mqtt

from database import (
    initialize_database,
    insert_telemetry,
    insert_decision,
    insert_feedback,
    insert_event,
    insert_manual_command,
    utc_now
)


# ==================================================
# 1. MQTT CONFIGURATION
# ==================================================

MQTT_HOST = os.getenv(
    "AEGIS_MQTT_HOST", "127.0.0.1"
)

MQTT_PORT = int(
    os.getenv("AEGIS_MQTT_PORT", "1883")
)

MQTT_CLIENT_ID = "AEGIS-COLLECTOR"

MQTT_USERNAME = os.getenv("AEGIS_MQTT_USERNAME")
MQTT_PASSWORD = os.getenv("AEGIS_MQTT_PASSWORD")

TOPIC_TELEMETRY = "aegis/node1/telemetry"
TOPIC_DECISION = "aegis/node2/decision"
TOPIC_FEEDBACK = "aegis/node3/state"
TOPIC_MANUAL = "aegis/control/manual"
TOPIC_ALERTS = "aegis/system/alerts"

TOPICS = [
    TOPIC_TELEMETRY,
    TOPIC_DECISION,
    TOPIC_FEEDBACK,
    TOPIC_MANUAL,
    TOPIC_ALERTS
]

MAX_PAYLOAD_SIZE = 8192


# ==================================================
# 2. SYSTEM STATISTICS
# ==================================================

stats = {
    "received": 0,
    "telemetry": 0,
    "decisions": 0,
    "feedback": 0,
    "manual": 0,
    "alerts": 0,
    "rejected": 0,
    "errors": 0
}


# ==================================================
# 3. VALIDATION UTILITIES
# ==================================================

def is_number(value):

    return (
        type(value) in (int, float)
        and math.isfinite(value)
    )


def valid_range(value, minimum, maximum):

    return (
        is_number(value)
        and minimum <= value <= maximum
    )


def valid_flags(payload, fields):

    return all(
        type(payload.get(field)) is bool
        for field in fields
    )


def valid_uint(value):

    return (
        type(value) is int
        and 0 <= value <= 4294967295
    )


def valid_source(payload):

    return payload.get("data_source") == "REAL"


# ==================================================
# 4. TELEMETRY VALIDATION
# ==================================================

def validate_telemetry(payload):

    if payload.get("node_id") != "NODE1":
        return False

    if not valid_uint(payload.get("sequence_id")):
        return False

    if not valid_uint(payload.get("uptime_ms")):
        return False

    if not valid_source(payload):
        return False

    flags = [
        "battery_valid",
        "load_valid",
        "soc_valid",
        "solar_valid"
    ]

    if not valid_flags(payload, flags):
        return False

    if payload["battery_valid"]:

        if not valid_range(
            payload.get("battery_voltage"), 0, 5
        ):
            return False

        if not valid_range(
            payload.get("battery_current"), -1, 1
        ):
            return False

        if not is_number(
            payload.get("battery_power")
        ):
            return False

    if payload["soc_valid"]:

        if not valid_range(
            payload.get("soc"), 0, 100
        ):
            return False

        if not valid_range(
            payload.get("energy_available_wh"),
            0, 11.84
        ):
            return False

        if not valid_range(
            payload.get("usable_energy_wh"),
            0, 10.656
        ):
            return False

    if payload["load_valid"]:

        if not valid_range(
            payload.get("load_voltage"), 0, 6
        ):
            return False

        if not valid_range(
            payload.get("load_current"), 0, 1
        ):
            return False

        if not valid_range(
            payload.get("load_power"), 0, 6
        ):
            return False

    if payload["solar_valid"]:

        if not valid_range(
            payload.get("solar_power"), 0, 3
        ):
            return False

    return True


# ==================================================
# 5. DECISION AND FEEDBACK VALIDATION
# ==================================================

ACTUATOR_FIELDS = [

    "relay1_state",
    "relay2_state",
    "relay3_state",
    "relay4_state",
    "led1_state",
    "led2_state"
]


def validate_decision(payload):
    if payload.get("node_id") != "NODE2":
        return False
    if not valid_uint(payload.get("decision_id")):
        return False
    if not valid_uint(payload.get("uptime_ms")):
        return False
    if not valid_source(payload) or not valid_flags(payload, ACTUATOR_FIELDS):
        return False
    if type(payload.get("prediction_valid")) is not bool:
        return False
    if payload["prediction_valid"]:
        classes = {0: "NORMAL", 1: "LOW", 2: "CRITICAL"}
        predicted_class = payload.get("predicted_class")
        if type(predicted_class) is not int or predicted_class not in classes:
            return False
        if payload.get("predicted_state") != classes[predicted_class]:
            return False
        if payload.get("prediction_horizon_minutes") != 15:
            return False
    return True


def validate_feedback(payload):
    if payload.get("node_id") != "NODE3":
        return False
    for field in ("sequence_id", "decision_id", "uptime_ms"):
        if not valid_uint(payload.get(field)):
            return False
    if not valid_source(payload) or not valid_flags(payload, ACTUATOR_FIELDS):
        return False
    return valid_flags(payload, [
        "hardware_enabled", "physical_feedback_verified",
        "decision_received", "safe_mode"
    ])


# ==================================================
# 6. MANUAL CONTROL VALIDATION
# ==================================================

def validate_manual(payload):

    mode = payload.get("mode")

    if mode == "AUTO":
        return True

    if mode == "MANUAL":

        return valid_flags(
            payload,
            ["led1_state", "led2_state"]
        )

    return False


# ==================================================
# 7. ALERT VALIDATION
# ==================================================

def validate_alert(payload):

    return (

        payload.get("node_id") in (
            "NODE1", "NODE2", "NODE3", "COLLECTOR"
        )

        and isinstance(
            payload.get("event"), str
        )

        and payload.get("severity") in (
            "INFO", "WARNING", "ERROR", "CRITICAL"
        )
    )


# ==================================================
# 8. REJECTED MESSAGE LOGGING
# ==================================================

def reject_message(topic, reason):

    stats["rejected"] += 1

    print(
        f"[REJECTED] {topic}: {reason}"
    )

    insert_event(
        {
            "node_id": "COLLECTOR",
            "severity": "WARNING",
            "event": "MESSAGE_REJECTED",
            "reason": reason
        },
        topic=topic
    )


# ==================================================
# 9. MQTT CONNECTION CALLBACK
# ==================================================

def on_connect(
    client,
    userdata,
    flags,
    reason_code,
    properties
):

    if reason_code == 0:

        print("[MQTT] Connected successfully")

        for topic in TOPICS:

            client.subscribe(topic, qos=0)

            print(f"[SUBSCRIBE] {topic}")

    else:

        print(
            f"[MQTT] Connection failed: {reason_code}"
        )


# ==================================================
# 10. MQTT DISCONNECTION CALLBACK
# ==================================================

def on_disconnect(
    client,
    userdata,
    disconnect_flags,
    reason_code,
    properties
):

    print(
        f"[MQTT] Disconnected: {reason_code}"
    )


# ==================================================
# 11. MESSAGE ROUTING
# ==================================================

ROUTES = {

    TOPIC_TELEMETRY: (
        validate_telemetry,
        insert_telemetry,
        "telemetry"
    ),

    TOPIC_DECISION: (
        validate_decision,
        insert_decision,
        "decisions"
    ),

    TOPIC_FEEDBACK: (
        validate_feedback,
        insert_feedback,
        "feedback"
    ),

    TOPIC_MANUAL: (
        validate_manual,
        insert_manual_command,
        "manual"
    ),

    TOPIC_ALERTS: (
        validate_alert,
        insert_event,
        "alerts"
    )
}


def reject_json_constant(value):

    raise ValueError(
        f"Invalid JSON constant: {value}"
    )


# ==================================================
# 12. MQTT MESSAGE CALLBACK
# ==================================================

def on_message(client, userdata, message):

    received_at = utc_now()

    stats["received"] += 1

    topic = message.topic

    try:

        if len(message.payload) > MAX_PAYLOAD_SIZE:

            reject_message(
                topic, "PAYLOAD_TOO_LARGE"
            )

            return

        if message.retain:

            reject_message(
                topic, "RETAINED_MESSAGE"
            )

            return

        payload = json.loads(

            message.payload.decode("utf-8"),

            parse_constant=reject_json_constant
        )

        if not isinstance(payload, dict):

            reject_message(
                topic, "INVALID_JSON_OBJECT"
            )

            return

        if topic not in ROUTES:

            reject_message(
                topic, "UNKNOWN_TOPIC"
            )

            return

        validator, inserter, stat_key = ROUTES[topic]

        if not validator(payload):

            reject_message(
                topic, "VALIDATION_FAILED"
            )

            return

        if topic == TOPIC_FEEDBACK:
            payload["command_received"] = payload["decision_received"]

        if topic == TOPIC_ALERTS:

            record_id = inserter(
                payload,
                received_at=received_at,
                topic=topic
            )

        else:

            record_id = inserter(
                payload,
                received_at=received_at
            )

        stats[stat_key] += 1

        print(
            f"[SAVED] {received_at} | "
            f"{stat_key.upper()} | "
            f"ID={record_id}"
        )

    except (UnicodeDecodeError, ValueError) as error:

        try:

            reject_message(
                topic,
                f"INVALID_PAYLOAD: {error}"
            )

        except Exception as log_error:

            stats["errors"] += 1
            print(f"[ERROR] {log_error}")

    except Exception as error:

        stats["errors"] += 1

        print(
            f"[ERROR] {topic}: {error}"
        )


# ==================================================
# 13. STATISTICS DISPLAY
# ==================================================

def print_stats():

    print("\n" + "=" * 45)
    print("AEGIS-EDGE | COLLECTOR STATISTICS")
    print("=" * 45)

    for name, value in stats.items():

        print(f"{name:15}: {value}")

    print("=" * 45 + "\n")


# ==================================================
# 14. MAIN PROGRAM
# ==================================================

def main():

    initialize_database()

    print("\nAEGIS-EDGE | MQTT COLLECTOR")
    print("=" * 45)

    client = mqtt.Client(

        mqtt.CallbackAPIVersion.VERSION2,

        client_id=MQTT_CLIENT_ID,

        protocol=mqtt.MQTTv311
    )

    if MQTT_USERNAME:

        client.username_pw_set(
            MQTT_USERNAME,
            MQTT_PASSWORD
        )

    client.on_connect = on_connect
    client.on_disconnect = on_disconnect
    client.on_message = on_message

    client.reconnect_delay_set(
        min_delay=1,
        max_delay=30
    )

    client.connect_async(
        MQTT_HOST,
        MQTT_PORT,
        keepalive=30
    )

    client.loop_start()

    print(
        f"[MQTT] Broker: {MQTT_HOST}:{MQTT_PORT}"
    )

    print("[COLLECTOR] Waiting for messages...")
    print("[COLLECTOR] Press Ctrl+C to stop")

    try:

        while True:

            time.sleep(30)

            print_stats()

    except KeyboardInterrupt:

        print("\n[COLLECTOR] Stopping...")

    finally:

        client.disconnect()
        client.loop_stop()

        print_stats()


if __name__ == "__main__":

    main()