#include <Arduino.h>
#include <WiFi.h>
#include <Wire.h>
#include <PubSubClient.h>
#include <ArduinoJson.h>
#include <math.h>

#include "config.h"
#include "../../00-Common/system_config.h"
#include "ina226_driver.h"
#include "battery_manager.h"
#include "solar_manager.h"
#include "load_estimator.h"
#include "simulation_config.h"
#include "simulation_engine.h"

SimulationEngine simulationEngine;
bool emulationMode = true;

// ==========================================
// MQTT TOPICS
// ==========================================

#ifndef TOPIC_NODE1_TELEMETRY
#define TOPIC_NODE1_TELEMETRY "aegis/node1/telemetry"
#endif

#ifndef TOPIC_NODE3_STATE
#define TOPIC_NODE3_STATE "aegis/node3/state"
#endif

// ==========================================
// OBJECTS
// ==========================================

TwoWire batteryWire(0);
TwoWire solarWire(1);

INA226Driver batterySensor(
    batteryWire,
    BAT_ADDRESS,
    BAT_SHUNT
);

INA226Driver solarSensor(
    solarWire,
    SOLAR_ADDRESS,
    SOLAR_SHUNT
);

BatteryManager batteryManager;
SolarManager solarManager;
LoadEstimator loadEstimator;

WiFiClient wifiClient;
PubSubClient mqttClient(wifiClient);

// ==========================================
// GLOBAL VARIABLES
// ==========================================

bool batterySensorReady = false;
bool solarSensorReady = false;

bool batteryValid = false;
bool solarValid = false;

float batteryVoltage = NAN;
float batteryCurrent = NAN;
float batteryPower = NAN;

float solarVoltage = NAN;
float solarCurrent = NAN;
float solarPower = NAN;

unsigned long lastMeasurement = 0;
unsigned long lastWiFiAttempt = 0;
unsigned long lastMQTTAttempt = 0;

uint32_t sequenceID = 0;

// ==========================================
// SENSOR INITIALIZATION
// ==========================================

void initializeSensors() {

    Serial.println("[I2C] Initializing buses...");

    batteryWire.begin(
        BAT_SDA,
        BAT_SCL,
        I2C_FREQUENCY
    );

    solarWire.begin(
        SOLAR_SDA,
        SOLAR_SCL,
        I2C_FREQUENCY
    );

    batteryWire.setTimeOut(50);
    solarWire.setTimeOut(50);

    batterySensorReady = batterySensor.begin();
    solarSensorReady = solarSensor.begin();

    Serial.println(
        batterySensorReady
        ? "[INA226 BAT] READY"
        : "[INA226 BAT] NOT AVAILABLE"
    );

    Serial.println(
        solarSensorReady
        ? "[INA226 SOLAR] READY"
        : "[INA226 SOLAR] NOT AVAILABLE"
    );
}

// ==========================================
// BATTERY ACQUISITION
// ==========================================

void readBattery() {

    batteryValid = false;

    batteryVoltage = NAN;
    batteryCurrent = NAN;
    batteryPower = NAN;

    if (!batterySensorReady) {
        batterySensorReady = batterySensor.begin();
    }

    if (batterySensorReady) {

        float voltage;
        float current;
        float power;

        if (batterySensor.read(
            voltage,
            current,
            power
        )) {

            current *= BAT_CURRENT_SIGN;

            if (isfinite(voltage) &&
                isfinite(current) &&
                voltage >= BATTERY_MIN_VOLTAGE &&
                voltage <= BATTERY_MAX_VOLTAGE &&
                fabs(current) <= 0.5f) {

                batteryVoltage = voltage;
                batteryCurrent = current;
                batteryPower = voltage * current;

                batteryValid = true;
            }

        } else {

            batterySensorReady = false;
        }
    }

    batteryManager.update(
        batteryVoltage,
        batteryCurrent,
        batteryValid
    );
}

// ==========================================
// SOLAR ACQUISITION
// ==========================================

void readSolar() {

    solarValid = false;

    solarVoltage = NAN;
    solarCurrent = NAN;
    solarPower = NAN;

    if (!solarSensorReady) {
        solarSensorReady = solarSensor.begin();
    }

    if (solarSensorReady) {

        float voltage;
        float current;
        float power;

        if (solarSensor.read(
            voltage,
            current,
            power
        )) {

            solarVoltage = voltage;
            solarCurrent = current;

            solarValid = true;

        } else {

            solarSensorReady = false;
        }
    }

    solarManager.update(
        solarVoltage,
        solarCurrent,
        solarValid
    );

    solarValid = solarManager.isValid();

    solarVoltage = solarManager.getVoltage();
    solarCurrent = solarManager.getCurrent();
    solarPower = solarManager.getPower();
}

// ==========================================
// NODE3 FEEDBACK
// ==========================================

void mqttCallback(
    char* topic,
    byte* payload,
    unsigned int length
) {

    if (strcmp(topic, "aegis/control/simulation") == 0) {
        StaticJsonDocument<256> command;
        if (deserializeJson(command, payload, length)) return;
        if (!SIMULATION_MODE) return;
        const char* mode = command["mode"] | "";
        int scenario = command["scenario"] | 1;
        if (scenario < 1 || scenario > 4) return;
        if (strcmp(mode, "SIMULATION") && strcmp(mode, "EMULATION")) return;
        emulationMode = !strcmp(mode, "EMULATION");
        simulationEngine.begin(emulationMode ? 2 : scenario, emulationMode);
        return;
    }
    if (strcmp(topic, TOPIC_NODE3_STATE) != 0) {
        return;
    }

    StaticJsonDocument<2048> doc;

    DeserializationError error =
        deserializeJson(doc, payload, length);

    if (error) {
        Serial.println("[MQTT] Invalid JSON");
        return;
    }

    const char* nodeID = doc["node_id"] | "";
    const char* source = doc["data_source"] | "";

    if (strcmp(nodeID, "NODE3") != 0) {
        return;
    }

    if (strcmp(source, SIMULATION_MODE ? "SIMULATED" : "REAL") != 0) {
        return;
    }

    if (!doc["led1_state"].is<bool>() ||
        !doc["led2_state"].is<bool>()) {
        return;
    }

    if (SIMULATION_MODE) {

        if (doc["hardware_enabled"] != false) {
            simulationEngine.resetFeedback();
            return;
        }

        const char* fields[] = {
            "relay1_state", "relay2_state",
            "relay3_state", "relay4_state",
            "led1_state", "led2_state"
        };

        for (const char* field : fields) {
            if (!doc[field].is<bool>()) {
                simulationEngine.resetFeedback();
                return;
            }
        }

        simulationEngine.updateFeedback(
            doc["relay1_state"].as<bool>(),
            doc["relay2_state"].as<bool>(),
            doc["relay3_state"].as<bool>(),
            doc["relay4_state"].as<bool>(),
            doc["led1_state"].as<bool>(),
            doc["led2_state"].as<bool>()
        );

        Serial.println("[SIM] Node3 feedback received");
        return;
    }

    loadEstimator.update(
        doc["led1_state"].as<bool>(),
        doc["led2_state"].as<bool>()
    );

    Serial.println("[NODE3] Feedback received");
}

// ==========================================
// NETWORK MANAGEMENT
// ==========================================

void maintainNetwork() {

    unsigned long now = millis();

    if (WiFi.status() != WL_CONNECTED) {

        loadEstimator.reset();
        if (SIMULATION_MODE) {
            simulationEngine.resetFeedback();
        }

        if (now - lastWiFiAttempt >= 20000UL) {

            lastWiFiAttempt = now;

            Serial.println("[WiFi] Reconnecting...");

            WiFi.reconnect();
        }

        return;
    }

    if (!mqttClient.connected()) {

        loadEstimator.reset();
        if (SIMULATION_MODE) {
            simulationEngine.resetFeedback();
        }

        if (now - lastMQTTAttempt >= 5000UL) {

            lastMQTTAttempt = now;

            Serial.print("[MQTT] Connecting... ");

            if (mqttClient.connect(MQTT_CLIENT_ID)) {

                Serial.println("Connected");

                Serial.print("[WiFi] IP: ");
                Serial.println(WiFi.localIP());

                mqttClient.subscribe(
                    TOPIC_NODE3_STATE
                );
                if (SIMULATION_MODE) mqttClient.subscribe("aegis/control/simulation");

            } else {

                Serial.printf(
                    "Error: %d\n",
                    mqttClient.state()
                );
            }
        }

        return;
    }

    mqttClient.loop();
}

// ==========================================
// JSON HELPER
// ==========================================

void addMeasurement(
    JsonDocument &doc,
    const char* key,
    float value,
    bool valid
) {

    if (valid && isfinite(value)) {
        doc[key] = value;
    } else {
        doc[key] = nullptr;
    }
}

// ==========================================
// TELEMETRY PUBLICATION
// ==========================================

void publishTelemetry() {

    bool socValid = batteryManager.isValid();
    bool loadValid = loadEstimator.isValid();

    bool solarAvailableValid =
        solarManager.isAvailablePowerValid();

    StaticJsonDocument<2048> doc;

    doc["node_id"] = "NODE1";
    doc["sequence_id"] = ++sequenceID;
    doc["uptime_ms"] = millis();

    doc["data_source"] = "REAL";
    doc["acquisition_mode"] = "INA226_REAL";

    if (batteryValid &&
        socValid &&
        solarValid &&
        loadValid) {

        doc["data_quality"] = "VALID";

    } else if (
        batteryValid ||
        solarValid ||
        loadValid
    ) {

        doc["data_quality"] = "DEGRADED";

    } else {

        doc["data_quality"] = "INVALID";
    }

    doc["battery_valid"] = batteryValid;
    doc["soc_valid"] = socValid;
    doc["solar_valid"] = solarValid;
    doc["load_valid"] = loadValid;

    doc["solar_available_valid"] =
        solarAvailableValid;

    // Battery

    addMeasurement(
        doc,
        "battery_voltage",
        batteryVoltage,
        batteryValid
    );

    addMeasurement(
        doc,
        "battery_current",
        batteryCurrent,
        batteryValid
    );

    addMeasurement(
        doc,
        "battery_power",
        batteryPower,
        batteryValid
    );

    addMeasurement(
        doc,
        "soc",
        batteryManager.getSOC(),
        socValid
    );

    addMeasurement(
        doc,
        "energy_available_wh",
        batteryManager.getAvailableEnergy(),
        socValid
    );

    addMeasurement(
        doc,
        "usable_energy_wh",
        batteryManager.getUsableEnergy(),
        socValid
    );

    // Solar

    addMeasurement(
        doc,
        "solar_voltage",
        solarVoltage,
        solarValid
    );

    addMeasurement(
        doc,
        "solar_current",
        solarCurrent,
        solarValid
    );

    addMeasurement(
        doc,
        "solar_power",
        solarPower,
        solarValid
    );

    addMeasurement(
        doc,
        "solar_available_power",
        solarManager.getAvailablePower(),
        solarAvailableValid
    );

    doc["solar_status"] =
        solarManager.getStatus();

    doc["solar_measurement_method"] =
        "INA226_MEASURED";

    // Loads

    addMeasurement(
        doc,
        "load_voltage",
        loadEstimator.getVoltage(),
        loadValid
    );

    addMeasurement(
        doc,
        "load_current",
        loadEstimator.getCurrent(),
        loadValid
    );

    addMeasurement(
        doc,
        "load_power",
        loadEstimator.getPower(),
        loadValid
    );

    doc["load_measurement_method"] =
        "ESTIMATED_FROM_NODE3_STATE";

    if (loadValid) {

        doc["led1_state"] =
            loadEstimator.getLED1State();

        doc["led2_state"] =
            loadEstimator.getLED2State();

    } else {

        doc["led1_state"] = nullptr;
        doc["led2_state"] = nullptr;
    }

    // Metadata

    doc["measurement_interval_ms"] =
        MEASUREMENT_INTERVAL_MS;

    doc["soc_estimation_method"] =
        "OCV_COULOMB_COUNTING";

    doc["physical_feedback_verified"] = false;

    // Serial output

    Serial.println();
    Serial.println("==============================");
    Serial.println("AEGIS-EDGE | NODE1 TELEMETRY");
    Serial.println("==============================");

    serializeJsonPretty(doc, Serial);

    Serial.println();

    // MQTT publication

    if (!mqttClient.connected()) {

        Serial.println("[MQTT] Not connected");

        return;
    }

    char payload[2048];

    if (doc.overflowed() ||
        measureJson(doc) >= sizeof(payload)) {

        Serial.println("[JSON] Payload too large");

        return;
    }

    size_t length = serializeJson(
        doc,
        payload,
        sizeof(payload)
    );

    bool success = mqttClient.publish(
        TOPIC_NODE1_TELEMETRY,
        (const uint8_t*)payload,
        length,
        false
    );

    Serial.println(
        success
        ? "[MQTT] Telemetry published"
        : "[MQTT] Publication failed"
    );
}

// ==========================================
// ACQUISITION CYCLE
// ==========================================

void publishSimulatedTelemetry() {

    simulationEngine.update();

    StaticJsonDocument<2048> doc;

    doc["node_id"] = "NODE1";
    doc["sequence_id"] = ++sequenceID;
    doc["uptime_ms"] = millis();

    doc["data_source"] = "SIMULATED";
    doc["data_quality"] = "VALID";

    doc["battery_valid"] = true;
    doc["soc_valid"] = true;
    doc["solar_valid"] = true;
    doc["load_valid"] = true;
    doc["solar_available_valid"] = true;

    doc["battery_voltage"] =
        simulationEngine.getBatteryVoltage();

    doc["battery_current"] =
        simulationEngine.getBatteryCurrent();

    doc["battery_power"] =
        simulationEngine.getBatteryPower();

    doc["soc"] =
        simulationEngine.getSOC();

    doc["energy_available_wh"] =
        simulationEngine.getAvailableEnergy();

    doc["usable_energy_wh"] =
        simulationEngine.getUsableEnergy();

    doc["solar_voltage"] =
        simulationEngine.getSolarVoltage();

    doc["solar_current"] =
        simulationEngine.getSolarCurrent();

    doc["solar_power"] =
        simulationEngine.getSolarPower();

    doc["solar_available_power"] =
        simulationEngine.getAvailableSolarPower();

    doc["solar_status"] =
        simulationEngine.getSolarPower() > 0.01f
        ? "PRODUCING"
        : "NO_DELIVERED_POWER";

    doc["solar_measurement_method"] =
        "SIMULATED_ENERGY_MODEL";

    doc["load_voltage"] =
        simulationEngine.getLoadVoltage();

    doc["load_current"] =
        simulationEngine.getLoadCurrent();

    doc["load_power"] =
        simulationEngine.getLoadPower();

    doc["load_measurement_method"] =
        "SIMULATED_FROM_NODE3_STATE";

    doc["led1_state"] =
        simulationEngine.getLED1State();

    doc["led2_state"] =
        simulationEngine.getLED2State();

    doc["measurement_interval_ms"] =
        MEASUREMENT_INTERVAL_MS;

    doc["soc_estimation_method"] =
        "SIMULATED_COULOMB_COUNTING";

    doc["physical_feedback_verified"] = false;

    doc["simulation_scenario"] =
        simulationEngine.getScenario();
    doc["acquisition_mode"] = emulationMode ? "SENSOR_EMULATION" : "SIMULATION";
    doc["demo_phase"] = emulationMode ? simulationEngine.getPhase() : 0;

    doc["simulation_feedback_valid"] =
        simulationEngine.isFeedbackValid();

    Serial.println();
    Serial.println("==============================");
    Serial.println("AEGIS-EDGE | SIMULATED TELEMETRY");
    Serial.println("==============================");

    serializeJsonPretty(doc, Serial);
    Serial.println();

    if (!mqttClient.connected()) {
        Serial.println("[MQTT] Not connected");
        return;
    }

    char payload[2048];

    if (doc.overflowed() ||
        measureJson(doc) >= sizeof(payload)) {

        Serial.println("[JSON] Payload too large");
        return;
    }

    size_t length = serializeJson(
        doc,
        payload,
        sizeof(payload)
    );

    bool success = mqttClient.publish(
        TOPIC_NODE1_TELEMETRY,
        (const uint8_t*)payload,
        length,
        false
    );

    Serial.println(
        success
        ? "[MQTT] Simulated telemetry published"
        : "[MQTT] Publication failed"
    );
}

void acquireMeasurements() {

    if (SIMULATION_MODE) {
        publishSimulatedTelemetry();
        return;
    }


    readBattery();

    readSolar();

    publishTelemetry();
}

// ==========================================
// SETUP
// ==========================================

void setup() {

    Serial.begin(115200);

    delay(1000);

    Serial.println("==============================");
    Serial.println("AEGIS-EDGE V2");
    Serial.println("NODE1 - ACQUISITION");
    Serial.println(
        SIMULATION_MODE
        ? "SIMULATED ENERGY MODEL"
        : "INA226 BAT + INA226 SOLAR"
    );
    Serial.println("Measurement Interval: 10 s");
    Serial.println("==============================");

    batteryManager.reset();
    solarManager.reset();
    loadEstimator.reset();

    if (SIMULATION_MODE) {

        Serial.println("[MODE] REAL - SENSOR EMULATION (automatic demo)");
        simulationEngine.begin(2, emulationMode);

    } else {

        Serial.println("[MODE] REAL");
        initializeSensors();
    }

    WiFi.mode(WIFI_STA);

    WiFi.setAutoReconnect(true);

    WiFi.begin(
        WIFI_SSID,
        WIFI_PASSWORD
    );

    lastWiFiAttempt = millis();

    mqttClient.setServer(
        MQTT_SERVER,
        MQTT_PORT
    );

    mqttClient.setCallback(mqttCallback);

    mqttClient.setBufferSize(3072);
    mqttClient.setSocketTimeout(2);
    mqttClient.setKeepAlive(15);

    Serial.println("[SYSTEM] Node1 initialized");
}

// ==========================================
// MAIN LOOP
// ==========================================

void loop() {

    maintainNetwork();

    unsigned long now = millis();

    if (now - lastMeasurement >=
        MEASUREMENT_INTERVAL_MS) {

        lastMeasurement = now;

        acquireMeasurements();
    }

    delay(10);
}