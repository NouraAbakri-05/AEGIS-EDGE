#ifndef SIMULATION_ENGINE_H
#define SIMULATION_ENGINE_H

#include <Arduino.h>
#include <math.h>
#include "simulation_config.h"

class SimulationEngine {

private:

    int scenario = 1;
    bool automatic = false;
    unsigned long cycleStart = 0;
    int phase = 0;
    float soc = 60.0f;
    float availableSolarPower = 0.0f;

    float batteryVoltage = 3.78f;
    float batteryCurrent = 0.0f;
    float batteryPower = 0.0f;

    float solarVoltage = 0.0f;
    float solarCurrent = 0.0f;
    float solarPower = 0.0f;

    float loadVoltage = 0.0f;
    float loadCurrent = 0.0f;
    float loadPower = 0.0f;

    bool r1 = false;
    bool r2 = false;
    bool r3 = false;
    bool r4 = false;

    bool led1 = false;
    bool led2 = false;

    bool feedbackReceived = false;

    unsigned long lastFeedback = 0;
    unsigned long lastUpdate = 0;

    float calculateOCV(float value) {

        const float socPoints[] = {
            0, 5, 10, 20, 30, 40, 50,
            60, 70, 80, 90, 95, 100
        };

        const float voltagePoints[] = {
            3.00, 3.30, 3.45, 3.55,
            3.62, 3.68, 3.73, 3.78,
            3.85, 3.95, 4.08, 4.14,
            4.20
        };

        value = constrain(value, 0.0f, 100.0f);

        for (int i = 0; i < 12; i++) {

            if (value <= socPoints[i + 1]) {

                float ratio =
                    (value - socPoints[i]) /
                    (socPoints[i + 1] - socPoints[i]);

                return voltagePoints[i] +
                    ratio * (
                        voltagePoints[i + 1] -
                        voltagePoints[i]
                    );
            }
        }

        return 4.20f;
    }

    void clearOutputs() {

        r1 = false;
        r2 = false;
        r3 = false;
        r4 = false;

        led1 = false;
        led2 = false;
    }

    bool validOutputs() {

        if (r1 && r3) return false;
        if (r1 && r4) return false;
        if (r1 && r2) return false;
        if (r2 != r4) return false;
        if (led2 && !led1) return false;

        if ((led1 || led2) && !(r1 || r4)) {
            return false;
        }

        return true;
    }

public:

    void begin(int selected = SIMULATION_SCENARIO, bool demo = false) {
        scenario = selected; automatic = demo; cycleStart = millis(); phase = 0;

        clearOutputs();

        feedbackReceived = false;

        switch (scenario) {

            case 1:
                soc = 50.0f;
                availableSolarPower = 1.5f;
                break;

            case 2:
                soc = 60.0f;
                availableSolarPower = 0.0f;
                break;

            case 3:
                soc = 15.0f;
                availableSolarPower = 0.0f;
                break;

            case 4:
                soc = 7.0f;
                availableSolarPower = 0.0f;
                break;

            default:
                soc = 50.0f;
                availableSolarPower = 0.0f;
                break;
        }

        if (automatic) { soc = 21.0f; availableSolarPower = 0.0f; }
        batteryVoltage = calculateOCV(soc);
        batteryCurrent = 0.0f;
        batteryPower = 0.0f;

        solarVoltage =
            availableSolarPower > 0 ? 6.0f : 0.0f;

        solarCurrent = 0.0f;
        solarPower = 0.0f;

        loadVoltage = 0.0f;
        loadCurrent = 0.0f;
        loadPower = 0.0f;

        lastUpdate = millis();

        Serial.printf(
            "[SIM] Scenario %d | SoC %.2f%% | PV %.2f W\n",
            scenario,
            soc,
            availableSolarPower
        );
    }

    void updateFeedback(
        bool relay1,
        bool relay2,
        bool relay3,
        bool relay4,
        bool led1State,
        bool led2State
    ) {

        // Integrate the previous state before changing it.
        update();

        r1 = relay1;
        r2 = relay2;
        r3 = relay3;
        r4 = relay4;

        led1 = led1State;
        led2 = led2State;

        if (!validOutputs()) {

            clearOutputs();
            feedbackReceived = false;

            Serial.println(
                "[SIM] Invalid actuator combination"
            );

            return;
        }

        feedbackReceived = true;
        lastFeedback = millis();
    }

    void resetFeedback() {

        update();
        clearOutputs();
        feedbackReceived = false;
    }

    bool isFeedbackValid() const {

        return feedbackReceived &&
            millis() - lastFeedback <
            SIM_FEEDBACK_TIMEOUT_MS;
    }

    void update() {

        unsigned long now = millis();

        float dtHours =
            (now - lastUpdate) / 3600000.0f;

        lastUpdate = now;

        if (!isFeedbackValid()) {
            clearOutputs();
        }

        if (automatic) {
            unsigned long elapsed = now - cycleStart;
            int nextPhase = (elapsed / 300000UL) % 3;
            if (nextPhase != phase) {
                phase = nextPhase;
                // Independent test initial conditions, not physical discharge.
                soc = phase == 0 ? 21.0f : 19.0f;
                clearOutputs(); feedbackReceived = false; dtHours = 0;
            }
            float t = (elapsed % 300000UL) / 1000.0f;
            float variation = 0.65f*sinf(t/25.0f) + 0.35f*sinf(t/9.0f);
            availableSolarPower = phase == 0 ? 0.055f + 0.025f*variation : phase == 1 ? 0.025f + 0.015f*variation : 1.35f + 0.15f*variation;
        }
        float ocv = calculateOCV(soc);

        batteryCurrent = 0.0f;
        batteryPower = 0.0f;
        solarPower = 0.0f;
        loadPower = 0.0f;

        // Requested load power

        if (led1) {
            loadPower += SIM_LED1_POWER;
        }

        if (led2) {
            loadPower += SIM_LED2_POWER;
        }

        // Solar direct supply

        if (r2 && r4) {

            float requiredSolarPower =
                loadPower / SIM_SOLAR_EFFICIENCY +
                SIM_SOLAR_IDLE_POWER;

            if (
                availableSolarPower >= requiredSolarPower
            ) {

                solarPower = requiredSolarPower;

            } else {

                loadPower = 0.0f;

                solarPower = fminf(
                    availableSolarPower,
                    SIM_SOLAR_IDLE_POWER
                );
            }
        }

        // Battery supply

        else if (r1 && soc > 10.0f) {

            float requiredPower =
                loadPower / SIM_BOOST_EFFICIENCY +
                SIM_BOOST_IDLE_POWER;

            float discriminant =
                ocv * ocv -
                4.0f * SIM_INTERNAL_RESISTANCE *
                requiredPower;

            if (discriminant >= 0.0f) {

                float dischargeCurrent =
                    2.0f * requiredPower /
                    (ocv + sqrtf(discriminant));

                float terminalVoltage =
                    ocv -
                    dischargeCurrent *
                    SIM_INTERNAL_RESISTANCE;

                float maxDischargeCurrent =
                    dtHours > 0.0f
                    ? (soc - 10.0f) / 100.0f *
                      SIM_BATTERY_CAPACITY_AH / dtHours
                    : dischargeCurrent;

                if (
                    terminalVoltage >= 3.0f &&
                    dischargeCurrent <= maxDischargeCurrent
                ) {

                    batteryCurrent = -dischargeCurrent;

                } else {

                    loadPower = 0.0f;
                }

            } else {

                loadPower = 0.0f;
            }

        } else {

            loadPower = 0.0f;
        }

        // Solar battery charging

        if (r3 && !r1 && soc < 100.0f) {

            float remainingSolarPower = fmaxf(
                0.0f,
                availableSolarPower - solarPower
            );

            float chargingPower =
                remainingSolarPower *
                SIM_CHARGE_EFFICIENCY;

            float chargeCurrent =
                2.0f * chargingPower /
                (
                    ocv + sqrtf(
                        ocv * ocv +
                        4.0f * SIM_INTERNAL_RESISTANCE *
                        chargingPower
                    )
                );

            chargeCurrent = fminf(
                chargeCurrent,
                SIM_MAX_CHARGE_CURRENT
            );

            if (soc > 90.0f) {

                chargeCurrent = fminf(
                    chargeCurrent,
                    SIM_MAX_CHARGE_CURRENT *
                    (100.0f - soc) / 10.0f
                );
            }

            float voltageLimitedCurrent =
                fmaxf(
                    0.0f,
                    (4.2f - ocv) /
                    SIM_INTERNAL_RESISTANCE
                );

            chargeCurrent = fminf(
                chargeCurrent,
                voltageLimitedCurrent
            );

            if (dtHours > 0.0f) {

                float capacityLimitedCurrent =
                    (100.0f - soc) / 100.0f *
                    SIM_BATTERY_CAPACITY_AH / dtHours;

                chargeCurrent = fminf(
                    chargeCurrent,
                    capacityLimitedCurrent
                );
            }

            batteryCurrent = chargeCurrent;

            float chargingVoltage =
                ocv +
                chargeCurrent *
                SIM_INTERNAL_RESISTANCE;

            solarPower +=
                chargingVoltage * chargeCurrent /
                SIM_CHARGE_EFFICIENCY;
        }

        // Electrical measurements

        batteryVoltage =
            ocv +
            batteryCurrent *
            SIM_INTERNAL_RESISTANCE;

        batteryPower =
            batteryVoltage * batteryCurrent;

        if (automatic) {
            float t = ((now - cycleStart) % 300000UL) / 1000.0f;
            solarVoltage = phase == 0 ? 2.15f + 0.35f*sinf(t/25.0f) : phase == 1 ? 1.60f + 0.40f*sinf(t/30.0f) : 5.75f + 0.25f*sinf(t/35.0f);
        } else { solarVoltage = availableSolarPower > 0.0f ? 6.0f : 0.0f; }

        solarCurrent =
            solarVoltage > 0.0f
            ? solarPower / solarVoltage
            : 0.0f;

        loadVoltage =
            loadPower > 0.0f
            ? SIM_LOAD_VOLTAGE
            : 0.0f;

        loadCurrent =
            loadVoltage > 0.0f
            ? loadPower / loadVoltage
            : 0.0f;

        // Coulomb counting

        soc +=
            batteryCurrent * dtHours /
            SIM_BATTERY_CAPACITY_AH *
            100.0f;

        soc = constrain(soc, 0.0f, 100.0f);
    }

    int getScenario() const { return automatic ? (phase == 0 ? 2 : phase == 1 ? 3 : 1) : scenario; }
    bool isAutomatic() const { return automatic; }
    int getPhase() const { return phase + 1; }
    float getSOC() const {
        return soc;
    }

    float getBatteryVoltage() const {
        return batteryVoltage;
    }

    float getBatteryCurrent() const {
        return batteryCurrent;
    }

    float getBatteryPower() const {
        return batteryPower;
    }

    float getSolarVoltage() const {
        return solarVoltage;
    }

    float getSolarCurrent() const {
        return solarCurrent;
    }

    float getSolarPower() const {
        return solarPower;
    }

    float getAvailableSolarPower() const {
        return availableSolarPower;
    }

    float getLoadVoltage() const {
        return loadVoltage;
    }

    float getLoadCurrent() const {
        return loadCurrent;
    }

    float getLoadPower() const {
        return loadPower;
    }

    float getAvailableEnergy() const {

        return SIM_BATTERY_CAPACITY_WH *
            soc / 100.0f;
    }

    float getUsableEnergy() const {

        return SIM_BATTERY_CAPACITY_WH *
            fmaxf(0.0f, soc - 10.0f) / 100.0f;
    }

    bool getLED1State() const {
        return led1;
    }

    bool getLED2State() const {
        return led2;
    }
};

#endif