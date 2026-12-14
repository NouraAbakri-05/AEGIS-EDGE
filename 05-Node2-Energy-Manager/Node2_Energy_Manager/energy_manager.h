#ifndef ENERGY_MANAGER_H
#define ENERGY_MANAGER_H

#include <Arduino.h>
#include <math.h>

#include "config.h"
#include "../../00-Common/system_config.h"
#include "decision_tree_model.h"

// ==========================================
// OPERATING MODES
// ==========================================

enum EnergyMode {

    SOLAR_CHARGING = 0,
    SOLAR_ONLY = 1,
    SOLAR_LIMITED_CHG = 2,
    SOLAR_LIMITED = 3,
    BATTERY_NORMAL = 4,
    BATTERY_LOW = 5,
    CHARGING_ONLY = 6,
    CRITICAL = 7

};

// ==========================================
// TELEMETRY
// ==========================================

struct Telemetry {

    float batteryVoltage;
    float batteryCurrent;
    float batteryPower;

    float soc;
    float energyAvailable;
    float usableEnergy;

    float loadVoltage;
    float loadCurrent;
    float loadPower;

    float solarPower;
    float solarAvailablePower;

    bool batteryValid;
    bool socValid;
    bool loadValid;
    bool solarValid;
    bool solarAvailableValid;

    unsigned long receivedAt;

};

// ==========================================
// ENERGY DECISION
// ==========================================

struct EnergyDecision {

    bool relay1;
    bool relay2;
    bool relay3;
    bool relay4;

    bool led1;
    bool led2;

    EnergyMode mode;

    const char* reason;

};

// ==========================================
// ENERGY MANAGER
// ==========================================

class EnergyManager {

private:

    bool solarAll = false;
    bool solarLED1 = false;

    bool batteryLED1 = false;
    bool batteryLED2 = false;

    bool chargingEnabled = false;
    bool initialized = false;

    // ======================================
    // HYSTERESIS
    // ======================================

    void updateHysteresis(const Telemetry &t) {

        if (!initialized) {

            batteryLED1 = t.soc >= SOC_LED1_ON;
            batteryLED2 = t.soc >= SOC_LED2_ON;

            chargingEnabled = t.soc <= SOC_CHARGE_ON;

            initialized = true;
        }

        if (t.soc >= SOC_LED1_ON)
            batteryLED1 = true;

        else if (t.soc <= SOC_LED1_OFF)
            batteryLED1 = false;

        if (t.soc >= SOC_LED2_ON)
            batteryLED2 = true;

        else if (t.soc <= SOC_LED2_OFF)
            batteryLED2 = false;

        if (t.soc >= SOC_CHARGE_OFF)
            chargingEnabled = false;

        else if (t.soc <= SOC_CHARGE_ON)
            chargingEnabled = true;

        // Solar available power, not delivered power

        if (!t.solarAvailableValid ||
            !isfinite(t.solarAvailablePower) ||
            t.solarAvailablePower < 0.0f) {

            solarAll = false;
            solarLED1 = false;

            return;
        }

        if (t.solarAvailablePower >= SOLAR_ALL_ON_W)
            solarAll = true;

        else if (
            t.solarAvailablePower < SOLAR_ALL_OFF_W
        )
            solarAll = false;

        if (
            t.solarAvailablePower >= SOLAR_LED1_ON_W
        )
            solarLED1 = true;

        else if (
            t.solarAvailablePower < SOLAR_LED1_OFF_W
        )
            solarLED1 = false;
    }

public:

    // ======================================
    // SAFE STATE
    // ======================================

    EnergyDecision safeDecision(const char* reason) {

        return {
            false, false, false, false,
            false, false,
            CRITICAL,
            reason
        };
    }

    void reset() {

        solarAll = false;
        solarLED1 = false;

        batteryLED1 = false;
        batteryLED2 = false;

        chargingEnabled = false;
        initialized = false;
    }

    // ======================================
    // AUTOMATIC ENERGY MANAGEMENT
    // ======================================

    EnergyDecision decide(
        const Telemetry &t,
        int predictedClass,
        bool predictionValid
    ) {

        // ==================================
        // PRIORITY 1: DATA VALIDATION
        // ==================================

        if (
            millis() - t.receivedAt >
            DATA_FRESHNESS_MS
        ) {

            reset();

            return safeDecision(
                "STALE_TELEMETRY"
            );
        }

        if (!t.batteryValid ||
            !t.loadValid ||
            !t.socValid ||
            !isfinite(t.soc) ||
            !isfinite(t.batteryVoltage) ||
            !isfinite(t.batteryCurrent) ||
            !isfinite(t.loadPower) ||
            t.loadPower < 0.0f ||
            t.soc < 0.0f ||
            t.soc > 100.0f) {

            reset();

            return safeDecision(
                "INVALID_TELEMETRY"
            );
        }

        // ==================================
        // PRIORITY 2: ELECTRICAL PROTECTION
        // ==================================

        if (
            t.batteryVoltage < BATTERY_MIN_VOLTAGE ||
            t.batteryVoltage > BATTERY_MAX_VOLTAGE
        ) {

            reset();

            return safeDecision(
                "BATTERY_VOLTAGE_PROTECTION"
            );
        }

        if (
            t.batteryCurrent >
            MAX_CHARGE_CURRENT_A + 0.02f
        ) {

            reset();

            return safeDecision(
                "CHARGE_OVERCURRENT"
            );
        }

        updateHysteresis(t);

        // ==================================
        // PRIORITY 3: TINYML PROTECTION
        // ==================================

        bool allowLED1 = batteryLED1;
        bool allowLED2 = batteryLED2;

        if (predictionValid) {

            if (predictedClass == ENERGY_LOW) {

                allowLED2 = false;

            } else if (
                predictedClass == ENERGY_CRITICAL
            ) {

                allowLED1 = false;
                allowLED2 = false;
            }
        }

        // ==================================
        // PRIORITY 4: SOURCE SELECTION
        // ==================================

        EnergyDecision d =
            safeDecision("INSUFFICIENT_ENERGY");

        float solarUsed = 0.0f;

        // Solar supply: both loads

        if (solarAll) {

            d.relay2 = true;
            d.relay4 = true;

            d.led1 = true;
            d.led2 = true;

            d.mode = SOLAR_ONLY;

            d.reason =
                "SOLAR_POWER_SUFFICIENT";

            solarUsed =
                (LED1_POWER_W + LED2_POWER_W)
                / ETA_SOLAR_DIRECT
                + XL6009_IDLE_POWER_W;
        }

        // Solar supply: priority load

        else if (solarLED1) {

            d.relay2 = true;
            d.relay4 = true;

            d.led1 = true;
            d.led2 = false;

            d.mode = SOLAR_LIMITED;

            d.reason =
                "SOLAR_POWER_LIMITED";

            solarUsed =
                LED1_POWER_W
                / ETA_SOLAR_DIRECT
                + XL6009_IDLE_POWER_W;
        }

        // Battery supply

        else if (allowLED1) {

            d.relay1 = true;

            d.led1 = true;
            d.led2 = allowLED2;

            if (allowLED2) {

                d.mode = BATTERY_NORMAL;

                d.reason =
                    "BATTERY_ENERGY_SUFFICIENT";

            } else {

                d.mode = BATTERY_LOW;

                d.reason =
                    predictionValid &&
                    predictedClass == ENERGY_LOW
                    ? "TINYML_LOAD_SHEDDING"
                    : "PRIORITY_LOAD_ONLY";
            }
        }

        else if (
            predictionValid &&
            predictedClass == ENERGY_CRITICAL
        ) {

            d.reason =
                "TINYML_CRITICAL_PROTECTION";
        }

        // ==================================
        // PRIORITY 5: SOLAR CHARGING
        // ==================================

        if (
            t.solarAvailableValid &&
            isfinite(t.solarAvailablePower) &&
            t.solarAvailablePower >= 0.0f &&
            !d.relay1 &&
            chargingEnabled &&
            t.batteryVoltage < BATTERY_MAX_VOLTAGE
        ) {

            float surplus = max(
                0.0f,
                t.solarAvailablePower - solarUsed
            );

            if (
                surplus >= MIN_CHARGING_POWER_W
            ) {

                d.relay3 = true;

                if (d.relay4 && d.led2) {

                    d.mode = SOLAR_CHARGING;

                    d.reason =
                        "SOLAR_LOADS_AND_CHARGING";

                } else if (d.relay4) {

                    d.mode = SOLAR_LIMITED_CHG;

                    d.reason =
                        "PRIORITY_LOAD_AND_CHARGING";

                } else {

                    d.mode = CHARGING_ONLY;

                    d.reason =
                        "BATTERY_RECOVERY";
                }
            }
        }

        // ==================================
        // FINAL SAFETY INTERLOCKS
        // ==================================

        if (
            d.relay1 &&
            (d.relay2 || d.relay3 || d.relay4)
        ) {

            return safeDecision(
                "SOURCE_CONFLICT"
            );
        }

        if (d.relay2 != d.relay4) {

            return safeDecision(
                "SOLAR_RELAY_CONFLICT"
            );
        }

        if (d.led2 && !d.led1) {

            return safeDecision(
                "LOAD_PRIORITY_CONFLICT"
            );
        }

        if (
            (d.led1 || d.led2) &&
            !d.relay1 &&
            !d.relay4
        ) {

            return safeDecision(
                "NO_POWER_SOURCE"
            );
        }

        return d;
    }

    // ======================================
    // MANUAL CONTROL
    // ======================================

    EnergyDecision manualDecision(
        const EnergyDecision &automatic,
        bool requestedLED1,
        bool requestedLED2
    ) {

        EnergyDecision d = automatic;

        d.led1 =
            automatic.led1 && requestedLED1;

        d.led2 =
            automatic.led2 &&
            requestedLED2 &&
            d.led1;

        if (!d.led1 && !d.led2) {

            d.relay1 = false;
            d.relay2 = false;
            d.relay4 = false;

            d.mode = d.relay3
                ? CHARGING_ONLY
                : CRITICAL;

        } else if (!d.led2) {

            if (d.relay1)
                d.mode = BATTERY_LOW;

            else if (d.relay4)
                d.mode = d.relay3
                    ? SOLAR_LIMITED_CHG
                    : SOLAR_LIMITED;
        }

        d.reason = "MANUAL_CONTROL_SAFE";

        return d;
    }

    // ======================================
    // MODE NAMES
    // ======================================

    static const char* modeName(EnergyMode mode) {

        switch (mode) {

            case SOLAR_CHARGING:
                return "SOLAR_CHARGING";

            case SOLAR_ONLY:
                return "SOLAR_ONLY";

            case SOLAR_LIMITED_CHG:
                return "SOLAR_LIMITED_CHG";

            case SOLAR_LIMITED:
                return "SOLAR_LIMITED";

            case BATTERY_NORMAL:
                return "BATTERY_NORMAL";

            case BATTERY_LOW:
                return "BATTERY_LOW";

            case CHARGING_ONLY:
                return "CHARGING_ONLY";

            default:
                return "CRITICAL";
        }
    }
};

#endif