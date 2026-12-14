#ifndef BATTERY_MANAGER_H
#define BATTERY_MANAGER_H

#include <Arduino.h>
#include <math.h>
#include "../../00-Common/system_config.h"

class BatteryManager {

private:

    float soc = NAN;
    bool initialized = false;
    bool previousValid = false;

    unsigned long lastUpdate = 0;
    float previousCurrent = 0.0f;

    float estimateSOC(float voltage) {

        const float voltages[] = {
            3.00f, 3.30f, 3.45f, 3.55f,
            3.62f, 3.68f, 3.73f, 3.78f,
            3.85f, 3.95f, 4.08f, 4.14f,
            4.20f
        };

        const float percentages[] = {
            0.0f, 5.0f, 10.0f, 20.0f,
            30.0f, 40.0f, 50.0f, 60.0f,
            70.0f, 80.0f, 90.0f, 95.0f,
            100.0f
        };

        const int count = 13;

        if (voltage <= voltages[0]) {
            return 0.0f;
        }

        if (voltage >= voltages[count - 1]) {
            return 100.0f;
        }

        for (int i = 0; i < count - 1; i++) {

            if (voltage >= voltages[i] &&
                voltage <= voltages[i + 1]) {

                float ratio =
                    (voltage - voltages[i]) /
                    (voltages[i + 1] - voltages[i]);

                return percentages[i] +
                    ratio * (
                        percentages[i + 1] -
                        percentages[i]
                    );
            }
        }

        return NAN;
    }

public:

    void reset() {

        soc = NAN;
        initialized = false;
        previousValid = false;
        lastUpdate = 0;
        previousCurrent = 0.0f;
    }

    bool update(
        float voltage,
        float current,
        bool measurementValid
    ) {

        unsigned long now = millis();

        if (!measurementValid ||
            !isfinite(voltage) ||
            !isfinite(current) ||
            voltage < 3.0f ||
            voltage > 4.2f) {

            reset();
            return false;
        }

        // Positive current = charging
        // Negative current = discharging

        if (!initialized) {

            // Approximate open-circuit voltage compensation
            float estimatedOCV =
                voltage - current * 0.08f;

            soc = estimateSOC(estimatedOCV);

            if (!isfinite(soc)) {
                return false;
            }

            initialized = true;
            previousValid = true;
            previousCurrent = current;
            lastUpdate = now;

            return true;
        }

        unsigned long elapsed = now - lastUpdate;

        if (elapsed > DATA_FRESHNESS_MS) {

            reset();

            return update(
                voltage,
                current,
                measurementValid
            );
        }

        if (previousValid && elapsed > 0) {

            float dtHours =
                elapsed / 3600000.0f;

            float averageCurrent =
                (previousCurrent + current) / 2.0f;

            float deltaSOC =
                (averageCurrent * dtHours /
                 BATTERY_CAPACITY_AH) * 100.0f;

            soc = constrain(
                soc + deltaSOC,
                0.0f,
                100.0f
            );
        }

        lastUpdate = now;
        previousCurrent = current;
        previousValid = true;

        return true;
    }

    bool isValid() const {

        return initialized &&
               previousValid &&
               isfinite(soc) &&
               (millis() - lastUpdate <= DATA_FRESHNESS_MS);
    }

    float getSOC() const {

        return isValid() ? soc : NAN;
    }

    float getAvailableEnergy() const {

        if (!isValid()) {
            return NAN;
        }

        return BATTERY_CAPACITY_WH * soc / 100.0f;
    }

    float getUsableEnergy() const {

        if (!isValid()) {
            return NAN;
        }

        float usableSOC =
            fmaxf(0.0f, soc - SOC_LED1_OFF);

        return BATTERY_CAPACITY_WH *
               usableSOC / 100.0f;
    }

};

#endif