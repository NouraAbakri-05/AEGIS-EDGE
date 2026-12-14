#ifndef SOLAR_MANAGER_H
#define SOLAR_MANAGER_H

#include <Arduino.h>
#include <math.h>
#include "config.h"
#include "../../00-Common/system_config.h"

class SolarManager {

private:

    float voltage = NAN;
    float current = NAN;
    float power = NAN;

    bool valid = false;

    unsigned long lastUpdate = 0;

public:

    void reset() {

        voltage = NAN;
        current = NAN;
        power = NAN;

        valid = false;
        lastUpdate = 0;
    }

    bool update(
        float measuredVoltage,
        float measuredCurrent,
        bool measurementValid
    ) {

        if (!measurementValid ||
            !isfinite(measuredVoltage) ||
            !isfinite(measuredCurrent)) {

            reset();
            return false;
        }

        float correctedCurrent =
            measuredCurrent * SOLAR_CURRENT_SIGN;

        // Reject abnormal measurements

        if (measuredVoltage < 0.0f ||
            measuredVoltage > 10.0f ||
            correctedCurrent < -0.005f ||
            correctedCurrent > 0.5f) {

            reset();
            return false;
        }

        voltage = measuredVoltage;

        current = fmaxf(
            0.0f,
            correctedCurrent
        );

        power = voltage * current;

        valid = true;
        lastUpdate = millis();

        return true;
    }

    bool isValid() const {

        return valid &&
               (millis() - lastUpdate <=
                DATA_FRESHNESS_MS);
    }

    float getVoltage() const {

        return isValid() ? voltage : NAN;
    }

    float getCurrent() const {

        return isValid() ? current : NAN;
    }

    float getPower() const {

        return isValid() ? power : NAN;
    }

    float getAvailablePower() const {

        // Available solar power cannot be
        // determined from delivered power alone.

        return NAN;
    }

    bool isAvailablePowerValid() const {

        return false;
    }

    bool isSolarProducing() const {

        return isValid() && power > 0.01f;
    }

    const char* getMeasurementMethod() const {

        return "INA226_MEASURED";
    }

    const char* getStatus() const {

        if (!isValid()) {
            return "SENSOR_INVALID";
        }

        if (power <= 0.01f) {
            return "NO_DELIVERED_POWER";
        }

        return "PRODUCING";
    }

};

#endif