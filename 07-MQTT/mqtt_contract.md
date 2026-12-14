# AEGIS-EDGE — MQTT Communication Contract

Version: 2.0
Status: Draft — Pending integration validation

## 1. Broker Configuration

- Protocol: MQTT 3.1.1
- Broker: Eclipse Mosquitto
- Host: 192.168.100.3
- Port: 1883
- Encoding: UTF-8
- Message format: JSON
- Current firmware QoS: 0
- Retained messages: false

The broker address is configurable.

## 2. MQTT Topics

| Topic | Publisher | Subscribers |
|---|---|---|
| aegis/node1/telemetry | Node1 | Node2, Collector |
| aegis/node2/decision | Node2 | Node3, Collector |
| aegis/node3/state | Node3 | Node2, Collector |
| aegis/control/manual | Dashboard | Node2, Collector |
| aegis/system/alerts | Node3 | Collector |

## 3. Node1 — Telemetry

Topic: aegis/node1/telemetry

Publication interval: 10 seconds.

Example:

```json
{
  "node_id": "NODE1",
  "sequence_id": 1,
  "uptime_ms": 10000,
  "data_source": "REAL",
  "battery_valid": true,
  "load_valid": true,
  "soc_valid": true,
  "battery_voltage": 3.78,
  "battery_current": -0.044,
  "battery_power": -0.16632,
  "soc": 60.0,
  "energy_available_wh": 7.104,
  "usable_energy_wh": 5.92,
  "load_voltage": 5.0,
  "load_current": 0.02636,
  "load_power": 0.1318,
  "solar_power": null,
  "solar_valid": false,
  "data_quality": "VALID"
}
```

### Units and conventions

- Voltage: V
- Current: A
- Power: W
- Energy: Wh
- SoC: %
- Time: ms
- Positive battery current: charging
- Negative battery current: discharging
- Unavailable measurements: null

### Data quality

- VALID: all required battery and load data valid.
- DEGRADED: partial sensor availability.
- INVALID: required measurements unavailable.

Solar power is not directly measured in the
current two-INA226 hardware architecture.

## 4. Node2 — Energy Decision

Topic: aegis/node2/decision

Publication interval: approximately 10 seconds,
or immediately following a control or safety event.

Example:

```json
{
  "node_id": "NODE2",
  "decision_id": 1,
  "telemetry_sequence_id": 1,
  "uptime_ms": 11000,
  "data_source": "REAL",
  "control_mode": "AUTO",
  "operating_mode": "BATTERY_NORMAL",
  "reason": "BATTERY_ENERGY_SUFFICIENT",
  "relay1_state": true,
  "relay2_state": false,
  "relay3_state": false,
  "relay4_state": false,
  "led1_state": true,
  "led2_state": true,
  "prediction_valid": true,
  "prediction_method": "PHYSICAL_BASELINE",
  "prediction_status": "MODEL_NOT_AVAILABLE",
  "predicted_energy_15min_wh": 5.8793,
  "predicted_soc_15min": 59.65625,
  "history_samples": 1,
  "history_ready": false,
  "tinyml_ready": false,
  "feedback_valid": false,
  "command_timeout_ms": 30000
}
```

### Prediction methods

- NONE
- PHYSICAL_BASELINE
- TINYML_MLP

### Operating modes

- SOLAR_CHARGING
- SOLAR_ONLY
- SOLAR_LIMITED_CHG
- SOLAR_LIMITED
- BATTERY_NORMAL
- BATTERY_LOW
- CHARGING_ONLY
- CRITICAL

## 5. Node3 — Actuator Feedback

Topic: aegis/node3/state

Publication interval: 5 seconds and after
application of a new decision.

Example:

```json
{
  "node_id": "NODE3",
  "uptime_ms": 12000,
  "decision_id": 1,
  "data_source": "REAL",
  "operating_mode": "BATTERY_NORMAL",
  "control_mode": "AUTO",
  "system_status": "LOGICAL_COMMAND_APPLIED",
  "relay1_state": true,
  "relay2_state": false,
  "relay3_state": false,
  "relay4_state": false,
  "led1_state": true,
  "led2_state": true,
  "hardware_enabled": false,
  "feedback_type": "LOGICAL_STATE",
  "physical_feedback_verified": false,
  "command_received": true,
  "command_age_ms": 0,
  "wifi_rssi_dbm": -55
}
```

Logical feedback confirms software state,
not physical relay contact position.

## 6. Manual Control

Topic: aegis/control/manual

Automatic mode:

```json
{
  "mode": "AUTO"
}
```

Manual mode:

```json
{
  "mode": "MANUAL",
  "led1_state": true,
  "led2_state": false
}
```

Manual control cannot override safety restrictions.

## 7. System Alerts

Topic: aegis/system/alerts

Example:

```json
{
  "node_id": "NODE3",
  "uptime_ms": 45000,
  "severity": "WARNING",
  "event": "COMMAND_TIMEOUT",
  "operating_mode": "CRITICAL"
}
```

Possible events:

- COMMAND_TIMEOUT
- WIFI_DISCONNECTED
- MQTT_DISCONNECTED
- INVALID_COMMAND
- INVALID_JSON
- INVALID_DATA_SOURCE
- INTERLOCK_VIOLATION
- ACTUATOR_ERROR
- NODE2_RESTART_DETECTED

## 8. Timing Requirements

| Parameter | Value |
|---|---|
| Acquisition interval | 10 s |
| Telemetry freshness | 15 s |
| Command timeout | 30 s |
| Feedback interval | 5 s |
| TinyML history | 31 samples |
| Prediction horizon | 15 min |
| Relay dead time | 300 ms |
| Source stabilization | 500 ms |

## 9. Safety Requirements

- Safe startup with all outputs disabled.
- No simultaneous battery discharge and charging.
- No simultaneous battery and solar supply.
- LED2 cannot operate without LED1.
- Invalid commands trigger safe shutdown.
- Stale telemetry triggers a safe decision.
- Communication loss triggers actuator protection.
- Manual control cannot bypass protection rules.

## 10. Data Provenance

REAL:
Physical sensor acquisition.

SIMULATED:
Synthetic measurements used in a separate
simulation or integration test environment.

The official firmware accepts REAL telemetry only.

Data provenance does not imply physical
actuator validation.

## 11. Database Requirements

The MQTT collector shall store:

- UTC reception timestamp
- MQTT topic
- Node identifier
- Sequence or decision identifier
- Data source
- Complete JSON payload
- Parsed measurements and actuator states

Telemetry, decisions, feedback and alerts
shall be stored separately.

## 12. Security

Development configuration only.

Before enabling physical outputs:

- Configure MQTT authentication.
- Configure topic-based access control.
- Restrict broker access to the local network.
- Reject retained actuator commands.
- Add session identifiers and replay protection.
- Never commit Wi-Fi or MQTT credentials.

## 13. Validation Status

All JSON messages in this document are
illustrative examples.

Firmware compilation, network integration,
physical measurements and actuator validation
remain pending.