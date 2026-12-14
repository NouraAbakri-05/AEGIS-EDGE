import json
import paho.mqtt.publish as publish

payload = {
    "node_id": "NODE1",
    "sequence_id": 1,
    "uptime_ms": 10000,

    "data_source": "SIMULATED",
    "data_quality": "VALID",

    "battery_valid": True,
    "load_valid": True,
    "soc_valid": True,
    "solar_valid": False,

    "battery_voltage": 3.78,
    "battery_current": -0.044,
    "battery_power": -0.16632,

    "soc": 60.0,
    "energy_available_wh": 7.104,
    "usable_energy_wh": 5.92,

    "load_voltage": 5.0,
    "load_current": 0.02636,
    "load_power": 0.1318,

    "solar_power": None
}

publish.single(
    topic="aegis/node1/telemetry",
    payload=json.dumps(payload),
    hostname="127.0.0.1",
    port=1883,
    qos=0,
    retain=False
)

print("[TEST] Simulated telemetry published")