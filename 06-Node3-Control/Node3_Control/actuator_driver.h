#ifndef ACTUATOR_DRIVER_H
#define ACTUATOR_DRIVER_H

#include <Arduino.h>
#include "config.h"

struct ActuatorState {

    bool relay1;
    bool relay2;
    bool relay3;
    bool relay4;

    bool led1;
    bool led2;
};

class ActuatorDriver {

private:

    ActuatorState state = {
        false, false, false,
        false, false, false
    };

    void writeRelay(uint8_t pin, bool enabled) {

#if HARDWARE_OUTPUTS_ENABLED

        digitalWrite(
            pin,
            RELAY_ACTIVE_LOW
                ? !enabled
                : enabled
        );

#endif
    }

    void writeLED(uint8_t pin, bool enabled) {

#if HARDWARE_OUTPUTS_ENABLED

        digitalWrite(
            pin,
            LED_ACTIVE_LOW
                ? !enabled
                : enabled
        );

#endif
    }

    void setRelay1(bool enabled) {
        writeRelay(RELAY1_PIN, enabled);
        state.relay1 = enabled;
    }

    void setRelay2(bool enabled) {
        writeRelay(RELAY2_PIN, enabled);
        state.relay2 = enabled;
    }

    void setRelay3(bool enabled) {
        writeRelay(RELAY3_PIN, enabled);
        state.relay3 = enabled;
    }

    void setRelay4(bool enabled) {
        writeRelay(RELAY4_PIN, enabled);
        state.relay4 = enabled;
    }

    void setLED1(bool enabled) {
        writeLED(LED1_PIN, enabled);
        state.led1 = enabled;
    }

    void setLED2(bool enabled) {
        writeLED(LED2_PIN, enabled);
        state.led2 = enabled;
    }

public:

    void begin() {

#if HARDWARE_OUTPUTS_ENABLED

        const uint8_t relayPins[] = {
            RELAY1_PIN,
            RELAY2_PIN,
            RELAY3_PIN,
            RELAY4_PIN
        };

        for (uint8_t pin : relayPins) {

            digitalWrite(
                pin,
                RELAY_ACTIVE_LOW ? HIGH : LOW
            );

            pinMode(pin, OUTPUT);
        }

        digitalWrite(
            LED1_PIN,
            LED_ACTIVE_LOW ? HIGH : LOW
        );

        digitalWrite(
            LED2_PIN,
            LED_ACTIVE_LOW ? HIGH : LOW
        );

        pinMode(LED1_PIN, OUTPUT);
        pinMode(LED2_PIN, OUTPUT);

#endif

        safeShutdown();

        Serial.println("[ACTUATORS] Initialized");

#if HARDWARE_OUTPUTS_ENABLED

        Serial.println("[MODE] HARDWARE ENABLED");

#else

        Serial.println("[MODE] LOGICAL OUTPUTS ONLY");

#endif
    }

    bool validate(const ActuatorState &target) {

        // Battery discharge and charging
        // must not operate simultaneously.

        if (target.relay1 && target.relay3) {
            return false;
        }

        // Battery and solar converters
        // must not supply loads simultaneously.

        if (target.relay1 && target.relay4) {
            return false;
        }

        if (target.relay1 && target.relay2) {
            return false;
        }

        // Solar source selection must match
        // the solar converter state.

        if (target.relay2 != target.relay4) {
            return false;
        }

        // LED1 has priority over LED2.

        if (target.led2 && !target.led1) {
            return false;
        }

        // Loads require an active source.

        if ((target.led1 || target.led2) &&
            !target.relay1 &&
            !target.relay4) {

            return false;
        }

        return true;
    }

    void safeShutdown() {

        setLED2(false);
        setLED1(false);

        setRelay1(false);
        setRelay3(false);
        setRelay4(false);

        delay(RELAY_DEAD_TIME_MS);

        setRelay2(false);

        Serial.println("[SAFETY] All outputs OFF");
    }

    bool apply(const ActuatorState &target) {

        if (!validate(target)) {

            Serial.println(
                "[SAFETY] Invalid actuator command"
            );

            safeShutdown();

            return false;
        }

        bool relayChanged =
            state.relay1 != target.relay1 ||
            state.relay2 != target.relay2 ||
            state.relay3 != target.relay3 ||
            state.relay4 != target.relay4;

        if (relayChanged) {

            // Step 1: Disconnect loads.

            setLED2(false);
            setLED1(false);

            // Step 2: Disable energy sources.

            setRelay1(false);
            setRelay3(false);
            setRelay4(false);

            delay(RELAY_DEAD_TIME_MS);

            // Step 3: Select energy source.

            setRelay2(target.relay2);

            delay(RELAY_DEAD_TIME_MS);

            // Step 4: Enable selected converter.

            setRelay1(target.relay1);
            setRelay4(target.relay4);

            delay(SOURCE_STABILIZATION_MS);

            // Step 5: Enable charging if requested.

            setRelay3(target.relay3);
        }

        // Step 6: Apply load priorities.

        if (!target.led2) {
            setLED2(false);
        }

        setLED1(target.led1);
        setLED2(target.led2);

        Serial.println("[ACTUATORS] Command applied");

        return true;
    }

    ActuatorState getState() const {
        return state;
    }

    bool hardwareEnabled() const {
        return HARDWARE_OUTPUTS_ENABLED != 0;
    }

    bool physicalFeedbackVerified() const {
        return false;
    }

    void printState() const {

        Serial.println("========================");
        Serial.println("NODE3 - ACTUATOR STATE");
        Serial.println("========================");

        Serial.printf(
            "Relay 1 : %s\n",
            state.relay1 ? "ON" : "OFF"
        );

        Serial.printf(
            "Relay 2 : %s\n",
            state.relay2 ? "SOLAR" : "BATTERY"
        );

        Serial.printf(
            "Relay 3 : %s\n",
            state.relay3 ? "ON" : "OFF"
        );

        Serial.printf(
            "Relay 4 : %s\n",
            state.relay4 ? "ON" : "OFF"
        );

        Serial.printf(
            "LED1    : %s\n",
            state.led1 ? "ON" : "OFF"
        );

        Serial.printf(
            "LED2    : %s\n",
            state.led2 ? "ON" : "OFF"
        );
    }
};

#endif