#ifndef LOAD_ESTIMATOR_H
#define LOAD_ESTIMATOR_H

#include <Arduino.h>
#include <math.h>
#include "config.h"
#include "../../00-Common/system_config.h"

class LoadEstimator {

private:

    bool led1State = false;
    bool led2State = false;

    bool feedbackReceived = false;

    unsigned long lastFeedback = 0;

    float calculateLEDCurrent(
        float forwardVoltage,
        float resistance
    ) const {

        return fmaxf(
            0.0f,
            (LOAD_VOLTAGE - forwardVoltage) /
            resistance
        );
    }

public:

    void reset() {

        led1State = false;
        led2State = false;
        feedbackReceived = false;
        lastFeedback = 0;
    }

    void update(
        bool led1,
        bool led2
    ) {

        led1State = led1;
        led2State = led2;

        feedbackReceived = true;
        lastFeedback = millis();
    }

    bool isValid() const {

        return feedbackReceived &&
            (millis() - lastFeedback <=
             DATA_FRESHNESS_MS);
    }

    bool getLED1State() const {

        return led1State;
    }

    bool getLED2State() const {

        return led2State;
    }

    float getLED1Current() const {

        if (!isValid()) {
            return NAN;
        }

        if (!led1State) {
            return 0.0f;
        }

        return calculateLEDCurrent(
            LED1_FORWARD_VOLTAGE,
            LED1_RESISTANCE
        );
    }

    float getLED2Current() const {

        if (!isValid()) {
            return NAN;
        }

        if (!led2State) {
            return 0.0f;
        }

        return calculateLEDCurrent(
            LED2_FORWARD_VOLTAGE,
            LED2_RESISTANCE
        );
    }

    float getVoltage() const {

        if (!isValid()) {
            return NAN;
        }

        return (led1State || led2State)
            ? LOAD_VOLTAGE
            : 0.0f;
    }

    float getCurrent() const {

        if (!isValid()) {
            return NAN;
        }

        return getLED1Current() +
               getLED2Current();
    }

    float getPower() const {

        if (!isValid()) {
            return NAN;
        }

        return getVoltage() * getCurrent();
    }

    const char* getMeasurementMethod() const {

        return "ESTIMATED_FROM_NODE3_STATE";
    }

};

#endif