#include <Arduino.h>
#include <WiFi.h>
#include <PubSubClient.h>
#include <ArduinoJson.h>

#include "config.h"
#include "../../00-Common/system_config.h"
#include "actuator_driver.h"

// ==========================================
// MQTT TOPICS
// ==========================================

#ifndef TOPIC_NODE2_DECISION
#define TOPIC_NODE2_DECISION "aegis/node2/decision"
#endif

#ifndef TOPIC_NODE3_STATE
#define TOPIC_NODE3_STATE "aegis/node3/state"
#endif

// ==========================================
// OBJECTS
// ==========================================

WiFiClient wifiClient;
PubSubClient mqttClient(wifiClient);

ActuatorDriver actuators;

// ==========================================
// GLOBAL VARIABLES
// ==========================================

unsigned long lastWiFiAttempt = 0;
unsigned long lastMQTTAttempt = 0;
unsigned long lastFeedback = 0;
unsigned long lastDecision = 0;

uint32_t lastDecisionID = 0;
uint32_t lastNode2Uptime = 0;
uint32_t feedbackSequence = 0;

bool decisionReceived = false;
bool safeMode = true;

String dataSource = "REAL";
String operatingMode = "CRITICAL";
String systemStatus = "SAFE_STARTUP";

// Simulation permitted only with hardware disabled

const bool ALLOW_SIMULATION = false;

// ==========================================
// FEEDBACK PUBLICATION
// ==========================================

void publishFeedback() {

    if (!mqttClient.connected()) {
        return;
    }

    ActuatorState state = actuators.getState();

    StaticJsonDocument<2048> doc;

    doc["node_id"] = "NODE3";
    doc["sequence_id"] = ++feedbackSequence;
    doc["decision_id"] = lastDecisionID;
    doc["uptime_ms"] = millis();

    doc["data_source"] = dataSource;
    doc["operating_mode"] = operatingMode;
    doc["status"] = systemStatus;

    doc["relay1_state"] = state.relay1;
    doc["relay2_state"] = state.relay2;
    doc["relay3_state"] = state.relay3;
    doc["relay4_state"] = state.relay4;

    doc["led1_state"] = state.led1;
    doc["led2_state"] = state.led2;

    doc["safe_mode"] = safeMode;
    doc["decision_received"] = decisionReceived;

    doc["hardware_enabled"] =
        actuators.hardwareEnabled();

    doc["physical_feedback_verified"] =
        actuators.physicalFeedbackVerified();

    doc["feedback_type"] =
        actuators.hardwareEnabled()
        ? "GPIO_COMMAND_STATE"
        : "LOGICAL_STATE";

    doc["command_timeout_ms"] =
        COMMUNICATION_TIMEOUT_MS;

    doc["feedback_interval_ms"] =
        FEEDBACK_INTERVAL_MS;

    if (decisionReceived) {

        doc["decision_age_ms"] =
            millis() - lastDecision;

    } else {

        doc["decision_age_ms"] = nullptr;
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
        TOPIC_NODE3_STATE,
        (const uint8_t*)payload,
        length,
        false
    );

    Serial.println();
    Serial.println("==============================");
    Serial.println("AEGIS-EDGE | NODE3 FEEDBACK");
    Serial.println("==============================");

    serializeJsonPretty(doc, Serial);

    Serial.println();

    Serial.println(
        success
        ? "[MQTT] Feedback published"
        : "[MQTT] Feedback failed"
    );

    lastFeedback = millis();
}

// ==========================================
// SAFE STATE
// ==========================================

void enterSafeState(const char* reason) {

    actuators.safeShutdown();

    safeMode = true;
    decisionReceived = false;

    operatingMode = "CRITICAL";
    systemStatus = reason;

    Serial.printf(
        "[SAFETY] %s\n",
        reason
    );

    publishFeedback();
}

// ==========================================
// DECISION PROCESSING
// ==========================================

void processDecision(JsonDocument &doc) {

    const char* nodeID =
        doc["node_id"] | "";

    const char* source =
        doc["data_source"] | "";

    if (strcmp(nodeID, "NODE2") != 0) {
        return;
    }

    bool realSource =
        strcmp(source, "REAL") == 0;

    bool simulatedSource =
        strcmp(source, "SIMULATED") == 0;

    if (!realSource && !simulatedSource) {

        enterSafeState("INVALID_DATA_SOURCE");
        return;
    }

    if (simulatedSource &&
        (!ALLOW_SIMULATION ||
         actuators.hardwareEnabled())) {

        enterSafeState("SIMULATION_REJECTED");
        return;
    }

    if (!doc["decision_id"].is<uint32_t>() ||
        !doc["uptime_ms"].is<uint32_t>()) {

        enterSafeState("INVALID_DECISION_ID");
        return;
    }

    uint32_t decisionID =
        doc["decision_id"].as<uint32_t>();

    uint32_t node2Uptime =
        doc["uptime_ms"].as<uint32_t>();

    // Detect Node2 restart or source change

    if (String(source) != dataSource ||
        node2Uptime < lastNode2Uptime) {

        actuators.safeShutdown();

        decisionReceived = false;
        lastDecisionID = 0;
    }

    // Reject duplicate or older decisions

    if (decisionID <= lastDecisionID) {

        Serial.println(
            "[MQTT] Duplicate or old decision ignored"
        );

        return;
    }

    // Validate all actuator fields

    const char* requiredFields[] = {

        "relay1_state",
        "relay2_state",
        "relay3_state",
        "relay4_state",
        "led1_state",
        "led2_state"
    };

    for (const char* field : requiredFields) {

        if (!doc[field].is<bool>()) {

            enterSafeState(
                "INVALID_ACTUATOR_FIELDS"
            );

            return;
        }
    }

    ActuatorState target;

    target.relay1 =
        doc["relay1_state"].as<bool>();

    target.relay2 =
        doc["relay2_state"].as<bool>();

    target.relay3 =
        doc["relay3_state"].as<bool>();

    target.relay4 =
        doc["relay4_state"].as<bool>();

    target.led1 =
        doc["led1_state"].as<bool>();

    target.led2 =
        doc["led2_state"].as<bool>();

    dataSource = source;

    lastDecisionID = decisionID;
    lastNode2Uptime = node2Uptime;

    if (!actuators.validate(target)) {

        enterSafeState(
            "INTERLOCK_VIOLATION"
        );

        return;
    }

    Serial.printf(
        "[NODE2] Decision received: %lu\n",
        (unsigned long)decisionID
    );

    if (!actuators.apply(target)) {

        enterSafeState(
            "ACTUATOR_COMMAND_FAILED"
        );

        return;
    }

    operatingMode =
        doc["operating_mode"] | "UNKNOWN";

    lastDecision = millis();

    decisionReceived = true;

    safeMode =
        !target.relay1 &&
        !target.relay2 &&
        !target.relay3 &&
        !target.relay4 &&
        !target.led1 &&
        !target.led2;

    systemStatus = safeMode
        ? "SAFE_OUTPUTS"
        : "COMMAND_APPLIED";

    actuators.printState();

    publishFeedback();
}

// ==========================================
// MQTT CALLBACK
// ==========================================

void mqttCallback(
    char* topic,
    byte* payload,
    unsigned int length
) {

    if (strcmp(
        topic,
        TOPIC_NODE2_DECISION
    ) != 0) {

        return;
    }

    StaticJsonDocument<2048> doc;

    DeserializationError error =
        deserializeJson(
            doc,
            payload,
            length
        );

    if (error) {

        enterSafeState("INVALID_JSON");
        return;
    }

    processDecision(doc);
}

// ==========================================
// NETWORK MANAGEMENT
// ==========================================

void maintainNetwork() {

    unsigned long now = millis();

    if (WiFi.status() != WL_CONNECTED) {

        if (systemStatus != "WIFI_DISCONNECTED") {

            enterSafeState(
                "WIFI_DISCONNECTED"
            );
        }

        if (now - lastWiFiAttempt >= 20000UL) {

            lastWiFiAttempt = now;

            Serial.println(
                "[WiFi] Reconnecting..."
            );

            WiFi.reconnect();
        }

        return;
    }

    if (!mqttClient.connected()) {

        if (systemStatus != "MQTT_DISCONNECTED") {

            enterSafeState(
                "MQTT_DISCONNECTED"
            );
        }

        if (now - lastMQTTAttempt >= 5000UL) {

            lastMQTTAttempt = now;

            Serial.print(
                "[MQTT] Connecting... "
            );

            if (mqttClient.connect(
                MQTT_CLIENT_ID
            )) {

                Serial.println("Connected");

                Serial.print("[WiFi] IP: ");
                Serial.println(WiFi.localIP());

                mqttClient.subscribe(
                    TOPIC_NODE2_DECISION
                );

                enterSafeState(
                    "MQTT_CONNECTED_SAFE"
                );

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
// WATCHDOG
// ==========================================

void checkWatchdog() {

    if (!decisionReceived) {
        return;
    }

    if (millis() - lastDecision >=
        COMMUNICATION_TIMEOUT_MS) {

        enterSafeState(
            "DECISION_TIMEOUT"
        );
    }
}

// ==========================================
// SETUP
// ==========================================

void setup() {

    Serial.begin(115200);

    delay(1000);

    Serial.println("==============================");
    Serial.println("AEGIS-EDGE V2");
    Serial.println("NODE3 - ACTUATOR CONTROL");
    Serial.println("==============================");

    actuators.begin();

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

    Serial.println(
        "[SYSTEM] Node3 initialized"
    );
}

// ==========================================
// MAIN LOOP
// ==========================================

void loop() {

    maintainNetwork();

    checkWatchdog();

    if (mqttClient.connected() &&
        millis() - lastFeedback >=
        FEEDBACK_INTERVAL_MS) {

        publishFeedback();
    }

    delay(10);
}