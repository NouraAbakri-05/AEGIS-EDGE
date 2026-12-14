#include <Arduino.h>
#include <WiFi.h>
#include <PubSubClient.h>
#include <ArduinoJson.h>

#include "config.h"
#include "../../00-Common/system_config.h"

#include "energy_manager.h"
#include "tinyml_predictor.h"

// ==========================================
// SYSTEM OBJECTS
// ==========================================

WiFiClient wifiClient;
PubSubClient mqttClient(wifiClient);

EnergyManager energyManager;
TinyMLPredictor predictor;

Telemetry telemetry = {};

PredictionResult prediction = {
    ENERGY_INVALID,
    false,
    "NONE",
    "STARTUP"
};

EnergyDecision decision = {
    false, false, false, false,
    false, false,
    CRITICAL,
    "SAFE_STARTUP"
};

// ==========================================
// SYSTEM STATE
// ==========================================

bool telemetryReceived = false;
bool newTelemetry = false;
bool controlChanged = false;

bool actualLED1 = false;
bool actualLED2 = false;
bool feedbackReceived = false;

unsigned long lastFeedback = 0;
unsigned long lastWiFiAttempt = 0;
unsigned long lastMQTTAttempt = 0;
unsigned long lastDecisionTime = 0;
unsigned long lastManualCommand = 0;

uint32_t decisionSequence = 0;
uint32_t lastTelemetrySequence = 0;
uint32_t lastNode1Uptime = 0;

int operatingMode = MODE_AUTO;

bool requestedLED1 = true;
bool requestedLED2 = true;

String dataSource = "UNKNOWN";

// Keep false for official physical firmware.
// Enable only in a separate demonstration build.

const bool ALLOW_SIMULATION = false;

// Manual MQTT control disabled until secured.

const bool ALLOW_MANUAL_CONTROL = false;

// ==========================================
// JSON UTILITIES
// ==========================================

float readFloat(JsonVariantConst value) {

    if (value.isNull())
        return NAN;

    if (!value.is<float>())
        return NAN;

    return value.as<float>();
}

bool readFlag(JsonVariantConst value) {

    return value.is<bool>() &&
           value.as<bool>();
}

// ==========================================
// TELEMETRY RECEPTION
// ==========================================

void processTelemetry(JsonDocument &doc) {

    if (
        String(doc["node_id"] | "") != "NODE1"
    )
        return;

    if (
        !doc["sequence_id"].is<uint32_t>() ||
        !doc["uptime_ms"].is<uint32_t>()
    )
        return;

    String incomingSource =
        doc["data_source"] | "UNKNOWN";

    if (
        incomingSource != "REAL" &&
        !(ALLOW_SIMULATION &&
          incomingSource == "SIMULATED")
    ) {

        Serial.println(
            "[MQTT] Unsupported data source"
        );

        return;
    }

    uint32_t seq =
        doc["sequence_id"].as<uint32_t>();

    uint32_t uptime =
        doc["uptime_ms"].as<uint32_t>();

    if (incomingSource != dataSource) {

        energyManager.reset();

        telemetryReceived = false;
        feedbackReceived = false;
    }

    if (telemetryReceived) {

        if (uptime < lastNode1Uptime) {

            energyManager.reset();

            feedbackReceived = false;

            Serial.println(
                "[Node1] Restart detected"
            );

        } else if (seq <= lastTelemetrySequence) {

            Serial.println(
                "[MQTT] Duplicate telemetry"
            );

            return;
        }
    }

    lastTelemetrySequence = seq;
    lastNode1Uptime = uptime;

    telemetry.batteryVoltage =
        readFloat(doc["battery_voltage"]);

    telemetry.batteryCurrent =
        readFloat(doc["battery_current"]);

    telemetry.batteryPower =
        readFloat(doc["battery_power"]);

    telemetry.soc =
        readFloat(doc["soc"]);

    telemetry.energyAvailable =
        readFloat(doc["energy_available_wh"]);

    telemetry.usableEnergy =
        readFloat(doc["usable_energy_wh"]);

    telemetry.loadVoltage =
        readFloat(doc["load_voltage"]);

    telemetry.loadCurrent =
        readFloat(doc["load_current"]);

    telemetry.loadPower =
        readFloat(doc["load_power"]);

    telemetry.solarPower =
        readFloat(doc["solar_power"]);

    telemetry.solarAvailablePower =
        readFloat(doc["solar_available_power"]);

    telemetry.batteryValid =
        readFlag(doc["battery_valid"]);

    telemetry.loadValid =
        readFlag(doc["load_valid"]);

    telemetry.socValid =
        readFlag(doc["soc_valid"]);

    telemetry.solarValid =
        readFlag(doc["solar_valid"]);

    telemetry.solarAvailableValid =
        readFlag(doc["solar_available_valid"]);

    telemetry.receivedAt = millis();

    dataSource = incomingSource;

    telemetryReceived = true;
    newTelemetry = true;

    Serial.println(
        "[MQTT] Telemetry received"
    );
}

// ==========================================
// NODE3 FEEDBACK
// ==========================================

void processFeedback(JsonDocument &doc) {

    if (
        String(doc["node_id"] | "") != "NODE3"
    )
        return;

    if (
        String(doc["data_source"] | "") != dataSource
    )
        return;

    if (
        !doc["led1_state"].is<bool>() ||
        !doc["led2_state"].is<bool>()
    ) {

        feedbackReceived = false;

        return;
    }

    actualLED1 =
        doc["led1_state"].as<bool>();

    actualLED2 =
        doc["led2_state"].as<bool>();

    lastFeedback = millis();

    feedbackReceived = true;
}

bool isFeedbackValid() {

    return feedbackReceived &&
           millis() - lastFeedback <=
               DATA_FRESHNESS_MS;
}

// ==========================================
// MANUAL CONTROL
// ==========================================

void processManualControl(JsonDocument &doc) {

    if (!ALLOW_MANUAL_CONTROL)
        return;

    String mode = doc["mode"] | "";

    if (mode == "AUTO") {

        operatingMode = MODE_AUTO;

        requestedLED1 = true;
        requestedLED2 = true;

        controlChanged = true;

        Serial.println("[CONTROL] AUTO");

    } else if (mode == "MANUAL") {

        if (
            !doc["led1_state"].is<bool>() ||
            !doc["led2_state"].is<bool>()
        )
            return;

        operatingMode = MODE_MANUAL;

        requestedLED1 =
            doc["led1_state"].as<bool>();

        requestedLED2 =
            doc["led2_state"].as<bool>();

        lastManualCommand = millis();

        controlChanged = true;

        Serial.println("[CONTROL] MANUAL");
    }
}

// ==========================================
// MQTT CALLBACK
// ==========================================

void mqttCallback(
    char* topic,
    byte* payload,
    unsigned int length
) {

    StaticJsonDocument<2048> doc;

    DeserializationError error =
        deserializeJson(doc, payload, length);

    if (error) {

        Serial.println(
            "[MQTT] Invalid JSON"
        );

        return;
    }

    String receivedTopic = topic;

    if (receivedTopic == TOPIC_TELEMETRY)
        processTelemetry(doc);

    else if (receivedTopic == TOPIC_ACTUATOR_STATE)
        processFeedback(doc);

    else if (receivedTopic == TOPIC_MANUAL_CONTROL)
        processManualControl(doc);
}

// ==========================================
// DECISION PUBLICATION
// ==========================================

void publishDecision() {

    if (!mqttClient.connected())
        return;

    StaticJsonDocument<2048> doc;

    doc["node_id"] = "NODE2";

    doc["decision_id"] =
        ++decisionSequence;

    doc["telemetry_sequence_id"] =
        lastTelemetrySequence;

    doc["uptime_ms"] = millis();

    doc["data_source"] = dataSource;

    doc["control_mode"] =
        operatingMode == MODE_AUTO
        ? "AUTO"
        : "MANUAL";

    doc["operating_mode"] =
        EnergyManager::modeName(decision.mode);

    doc["reason"] = decision.reason;

    // Relay commands

    doc["relay1_state"] = decision.relay1;
    doc["relay2_state"] = decision.relay2;
    doc["relay3_state"] = decision.relay3;
    doc["relay4_state"] = decision.relay4;

    // Load commands

    doc["led1_state"] = decision.led1;
    doc["led2_state"] = decision.led2;

    // TinyML classification

    doc["prediction_valid"] =
        prediction.valid;

    doc["prediction_method"] =
        prediction.method;

    doc["prediction_status"] =
        prediction.status;

    doc["prediction_horizon_minutes"] = 15;

    if (prediction.valid) {

        doc["predicted_class"] =
            prediction.energyClass;

        doc["predicted_state"] =
            energyStateName(
                prediction.energyClass
            );

    } else {

        doc["predicted_class"] = nullptr;
        doc["predicted_state"] = "UNKNOWN";
    }

    // Legacy fields for dashboard compatibility

    doc["predicted_energy_15min_wh"] = nullptr;
    doc["predicted_soc_15min"] = nullptr;

    doc["history_samples"] = 0;
    doc["history_ready"] = false;

    // Diagnostics

    doc["tinyml_ready"] =
        predictor.isModelReady();

    doc["feedback_valid"] =
        isFeedbackValid();

    doc["solar_available_valid"] =
        telemetry.solarAvailableValid;

    doc["command_timeout_ms"] =
        COMMUNICATION_TIMEOUT_MS;

    char payload[2048];

    if (measureJson(doc) >= sizeof(payload)) {

        Serial.println(
            "[MQTT] Payload too large"
        );

        return;
    }

    serializeJson(
        doc,
        payload,
        sizeof(payload)
    );

    bool success = mqttClient.publish(
        TOPIC_DECISION,
        payload,
        false
    );

    Serial.println();

    Serial.println(
        "=============================="
    );

    Serial.println(
        "AEGIS-EDGE | NODE2 DECISION"
    );

    Serial.println(
        "=============================="
    );

    serializeJsonPretty(doc, Serial);

    Serial.println();

    Serial.println(
        success
        ? "[MQTT] Decision published"
        : "[MQTT] Publication failed"
    );

    lastDecisionTime = millis();
}

// ==========================================
// SAFE STATE
// ==========================================

void enterSafeState(const char* reason) {

    decision =
        energyManager.safeDecision(reason);

    prediction = {
        ENERGY_INVALID,
        false,
        "NONE",
        reason
    };

    energyManager.reset();

    publishDecision();
}

// ==========================================
// NETWORK MANAGEMENT
// ==========================================

void maintainNetwork() {

    unsigned long now = millis();

    if (WiFi.status() != WL_CONNECTED) {

        if (
            now - lastWiFiAttempt >= 10000UL
        ) {

            lastWiFiAttempt = now;

            WiFi.reconnect();
        }

        return;
    }

    if (!mqttClient.connected()) {

        if (
            now - lastMQTTAttempt >= 5000UL
        ) {

            lastMQTTAttempt = now;

            if (
                mqttClient.connect(MQTT_CLIENT_ID)
            ) {

                Serial.println(
                    "[MQTT] Connected"
                );

                mqttClient.subscribe(
                    TOPIC_TELEMETRY
                );

                mqttClient.subscribe(
                    TOPIC_ACTUATOR_STATE
                );

                mqttClient.subscribe(
                    TOPIC_MANUAL_CONTROL
                );

                telemetryReceived = false;
                newTelemetry = false;
                feedbackReceived = false;

                operatingMode = MODE_AUTO;

                enterSafeState(
                    "MQTT_RECONNECTED"
                );

            } else {

                Serial.print("[MQTT] Error: ");

                Serial.println(
                    mqttClient.state()
                );
            }
        }
    }

    if (mqttClient.connected())
        mqttClient.loop();
}

// ==========================================
// ENERGY MANAGEMENT CYCLE
// ==========================================

void runEnergyManagement() {

    if (!telemetryReceived) {

        enterSafeState(
            "WAITING_FOR_TELEMETRY"
        );

        return;
    }

    if (
        millis() - telemetry.receivedAt >
        DATA_FRESHNESS_MS
    ) {

        enterSafeState(
            "STALE_TELEMETRY"
        );

        return;
    }

    // TinyML inference

    unsigned long start = micros();

    prediction =
        predictor.predict(telemetry);

    unsigned long inferenceTime =
        micros() - start;

    Serial.printf(
        "[TinyML] State: %s | Time: %lu us\n",
        prediction.valid
            ? energyStateName(
                prediction.energyClass
              )
            : "UNKNOWN",
        inferenceTime
    );

    // Automatic energy decision

    EnergyDecision automaticDecision =
        energyManager.decide(
            telemetry,
            prediction.energyClass,
            prediction.valid
        );

    // Restricted manual control

    if (operatingMode == MODE_MANUAL) {

        decision =
            energyManager.manualDecision(
                automaticDecision,
                requestedLED1,
                requestedLED2
            );

    } else {

        decision = automaticDecision;
    }

    publishDecision();
}

// ==========================================
// SETUP
// ==========================================

void setup() {

    Serial.begin(115200);

    delay(1000);

    Serial.println(
        "=============================="
    );

    Serial.println("AEGIS-EDGE V2");

    Serial.println(
        "NODE2 - INTELLIGENT ENERGY MANAGER"
    );

    Serial.println(
        "Decision Tree | 5 Features"
    );

    Serial.println(
        "Prediction Horizon: 15 Minutes"
    );

    Serial.println(
        "=============================="
    );

    energyManager.reset();

    predictor.begin();

    WiFi.mode(WIFI_STA);

    WiFi.begin(
        WIFI_SSID,
        WIFI_PASSWORD
    );

    mqttClient.setServer(
        MQTT_SERVER,
        MQTT_PORT
    );

    mqttClient.setCallback(
        mqttCallback
    );

    mqttClient.setBufferSize(3072);

    mqttClient.setSocketTimeout(2);

    mqttClient.setKeepAlive(15);

    lastDecisionTime = millis();
}

// ==========================================
// MAIN LOOP
// ==========================================

void loop() {

    maintainNetwork();

    if (
        WiFi.status() != WL_CONNECTED ||
        !mqttClient.connected()
    ) {

        telemetryReceived = false;
        newTelemetry = false;
        feedbackReceived = false;

        operatingMode = MODE_AUTO;

        energyManager.reset();

        delay(10);

        return;
    }

    unsigned long now = millis();

    if (
        operatingMode == MODE_MANUAL &&
        now - lastManualCommand >
            COMMUNICATION_TIMEOUT_MS
    ) {

        operatingMode = MODE_AUTO;

        controlChanged = true;
    }

    if (newTelemetry || controlChanged) {

        runEnergyManagement();

        newTelemetry = false;
        controlChanged = false;

    } else if (
        telemetryReceived &&
        now - telemetry.receivedAt >
            DATA_FRESHNESS_MS
    ) {

        telemetryReceived = false;

        enterSafeState(
            "TELEMETRY_TIMEOUT"
        );

    } else if (
        now - lastDecisionTime >=
            MEASUREMENT_INTERVAL_MS
    ) {

        runEnergyManagement();
    }

    delay(10);
}