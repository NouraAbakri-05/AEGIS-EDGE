# AEGIS-EDGE
**Autonomous Energy Grid Intelligence System with Edge AI**

An ESP32-based solar microgrid prototype combining embedded sensing, local machine learning, MQTT communication and energy-aware load management. Developed as a team project in the Master IISE programme, Faculty of Sciences, Ibn Zohr University, Agadir (2026–2027).

## Architecture
```mermaid
flowchart LR
  A[Battery and solar INA226] --> N1[ESP32 Node 1: acquisition]
  N1 -->|MQTT telemetry| N2[ESP32 Node 2: TinyML and energy manager]
  N2 -->|MQTT decision| N3[ESP32 Node 3: actuator control]
  N3 -->|MQTT logical feedback| N1
  N3 -->|MQTT logical feedback| N2
  N1 --> D[Streamlit dashboard and SQLite]
  N2 --> D
  N3 --> D
```

## Features
- Two INA226 interfaces; battery SoC estimated by OCV and coulomb counting.
- Local decision-tree inference forecasting energy state 15 minutes ahead.
- Solar-first energy management, load prioritisation, hysteresis and safe-state logic.
- MQTT telemetry every 10 seconds and actuator feedback every 5 seconds.
- Python/Streamlit monitoring with SQLite persistence.

## TinyML results
The classifier uses five inputs: solar power, SoC, battery voltage, battery current and load power. It predicts NORMAL, LOW or CRITICAL. Training and evaluation use **simulated energy data**, not physical prototype measurements.

| Metric | Value |
|---|---:|
| Dataset rows | 320,120 |
| Test samples | 34,450 |
| Test accuracy | 99.33% |
| Test macro F1 | 99.27% |
| Tree depth / leaves | 5 / 24 |

The exported C++ model and evaluation artifacts are included in `04-TinyML/`. These results do not establish real-world predictive accuracy.

## Repository layout
| Directory | Purpose |
|---|---|
| `00-Common` | Shared parameters |
| `01-Hardware` | Hardware documentation |
| `02-Node1-Acquisition` | Sensor acquisition and SoC |
| `03-Dataset`, `04-TinyML` | Dataset, training, evaluation and model |
| `05-Node2-Energy-Manager` | Inference and decision logic |
| `06-Node3-Control` | Actuator control and feedback |
| `07-MQTT` | Messaging contract |
| `08-Dashboard` | Monitoring application |
| `09-Integration-Tests` | Integration guidance |
| `10-Demonstration`, `11-Documentation` | Historical demonstration and documentation |

## Getting started
1. Install Arduino IDE, ESP32 board support, PubSubClient and ArduinoJson. Install Mosquitto and Python.
2. In each of the three sketch directories, copy `config.example.h` to `config.h` and enter local Wi-Fi and broker settings. Never commit these files.
3. With the power circuit disconnected, verify I2C addresses, shunt values and sensor readings. Upload the sketches and use the serial monitor at 115200 baud.
4. Start Mosquitto. From `08-Dashboard`, install dependencies and launch the collector and dashboard in separate terminals:
```sh
python -m pip install -r requirements.txt
python -u mqtt_collector.py
# In a second terminal:
python -m streamlit run dashboard.py
```
Open http://localhost:8501.

## Commissioning status and limitations
This release defaults to real acquisition; simulation is disabled and simulated telemetry is rejected. Physical outputs remain locked (`HARDWARE_OUTPUTS_ENABLED 0`). Logical feedback is not physical verification. SoC and load power are estimates. Automatic solar switching remains inhibited without valid available-power information. The standard XL6009 boost module cannot step 6 V down to 5 V; a suitable buck-boost is required. Verify wiring, current polarity, sensor calibration and power-stage safety before enabling outputs. See [REAL_ACQUISITION.md](REAL_ACQUISITION.md). Arduino compilation and independent physical validation were not performed during packaging. Older subsystem documents may describe earlier designs; this README and commissioning guide take precedence.

## Credits and reuse
Academic team project, Master IISE, supervised by Pr. Amine Rghioui. Confirm team attribution and permission to redistribute datasets and project materials before public release. No open-source license is granted by this package.
