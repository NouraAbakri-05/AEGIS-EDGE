#ifndef SYSTEM_CONFIG_H
#define SYSTEM_CONFIG_H

// ==================================================
// AEGIS-EDGE - Common System Configuration
// Version 2.0
// ==================================================

// Communication
#define MQTT_PORT 1883
#define MEASUREMENT_INTERVAL_MS 10000UL
#define DATA_FRESHNESS_MS 15000UL
#define COMMUNICATION_TIMEOUT_MS 30000UL

// Battery - LG MH1 18650
#define BATTERY_CAPACITY_AH 3.2f
#define BATTERY_NOMINAL_VOLTAGE 3.7f
#define BATTERY_CAPACITY_WH 11.84f
#define BATTERY_MAX_VOLTAGE 4.2f
#define BATTERY_MIN_VOLTAGE 3.0f
#define MAX_CHARGE_CURRENT_A 0.30f
#define BATTERY_INTERNAL_RESISTANCE 0.08f

// SoC protection and hysteresis
#define SOC_LED1_OFF 10.0f
#define SOC_LED1_ON 15.0f
#define SOC_LED2_OFF 20.0f
#define SOC_LED2_ON 25.0f

#define SOC_TAPER_START 90.0f

// Solar panel
#define PV_NOMINAL_POWER_W 2.0f
#define PV_NOMINAL_VOLTAGE 6.0f

// Loads
#define LOAD_VOLTAGE 5.0f

#define LED1_RESISTANCE_OHM 220.0f
#define LED2_RESISTANCE_OHM 220.0f


#define LED1_CURRENT_A 0.01363636f
#define LED2_CURRENT_A 0.01272727f

#define LED1_POWER_W 0.06818182f
#define LED2_POWER_W 0.06363636f

#define TOTAL_LOAD_POWER_W \
    (LED1_POWER_W + LED2_POWER_W)

// Energy model - assumed converter efficiencies
#define CHARGE_EFFICIENCY 0.85f
#define BATTERY_BOOST_EFFICIENCY 0.85f
#define SOLAR_CONVERTER_EFFICIENCY 0.80f

#define BATTERY_BOOST_IDLE_POWER_W 0.010f
#define SOLAR_CONVERTER_IDLE_POWER_W 0.050f

// TinyML - Decision Tree Classification
#define ML_FEATURE_COUNT 5
#define ML_HISTORY_SAMPLES 0
#define ML_PREDICTION_MINUTES 15
#define ML_TREE_MAX_DEPTH 5

// System operating modes
#define SYSTEM_MODE_REAL "REAL"
#define SYSTEM_MODE_SIMULATION "SIMULATION"
#define SYSTEM_MODE_DEMO "DEMO"

// Data provenance
#define DATA_SOURCE_REAL "REAL"
#define DATA_SOURCE_SIMULATED "SIMULATED"

// Automatic demonstration
#define DEMO_DURATION_MS 300000UL
#define DEMO_INITIAL_SOC 21.0f
#define DEMO_MAX_SOLAR_POWER_W 1.50f
#define DEMO_TIME_SCALE 10.0f

// MQTT topics
#define TOPIC_TELEMETRY "aegis/node1/telemetry"
#define TOPIC_DECISION "aegis/node2/decision"
#define TOPIC_ACTUATOR_STATE "aegis/node3/state"
#define TOPIC_MANUAL_CONTROL "aegis/control/manual"
#define TOPIC_ALERTS "aegis/system/alerts"

// Dynamic system control
#define TOPIC_SYSTEM_MODE "aegis/control/mode"
#define TOPIC_SIMULATION_CONTROL "aegis/control/simulation"
#define TOPIC_SYSTEM_STATUS "aegis/system/status"

// Compatibility aliases
#ifndef TOPIC_NODE1_TELEMETRY
#define TOPIC_NODE1_TELEMETRY TOPIC_TELEMETRY
#endif

#ifndef TOPIC_NODE3_STATE
#define TOPIC_NODE3_STATE TOPIC_ACTUATOR_STATE
#endif

#endif