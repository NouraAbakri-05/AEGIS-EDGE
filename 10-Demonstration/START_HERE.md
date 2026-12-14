# Demonstration build

1. Edit config.h in each of the three node sketch directories: set Wi-Fi SSID, password and PC broker IP. Do not commit credentials.
2. Keep Node3 HARDWARE_OUTPUTS_ENABLED=0. Disconnect power circuitry; use USB only.
3. Compile and upload each sketch with Arduino IDE (ESP32 Dev Module, PubSubClient, ArduinoJson). Start Mosquitto on PC.
4. In PowerShell, enter 08-Dashboard, run `python -m pip install -r requirements.txt`, then `python mqtt_collector.py`. In another terminal run `python -m streamlit run dashboard.py`.
5. Select SIMULATION and a scenario, then Start selected mode. Or select REAL — Sensor Emulation and Start selected mode. The automatic cycle runs normal battery (60%), low battery (15%), solar charging (50%), five minutes each. SoC resets at each phase; these are independent synthetic tests, not a continuous physical discharge. All messages remain SIMULATED. Live status is shown in the dashboard. History includes both synthetic modes.
6. Physical records is a read-only view. For future real acquisition set SIMULATION_MODE false in simulation_config.h and recompile Node1. Validate sensors, wiring, source availability and actuator hardware before enabling physical outputs. This build does not validate the electrical system.

Python syntax checked; Arduino build and live MQTT tests must be performed on target. No real measurements claimed.
