#ifndef TINYML_PREDICTOR_H
#define TINYML_PREDICTOR_H

#include <Arduino.h>
#include "energy_manager.h"
#include "decision_tree_model.h"

struct PredictionResult {
    int energyClass;
    bool valid;
    const char* method;
    const char* status;
};

class TinyMLPredictor {

public:

    void begin() {
        Serial.println("[TinyML] Decision Tree ready");
        Serial.println("[TinyML] Features: 5");
        Serial.println("[TinyML] Horizon: 15 minutes");
    }

    bool isModelReady() const {
        return true;
    }

    PredictionResult predict(const Telemetry &t) {

        if (!t.batteryValid ||
            !t.socValid ||
            !t.solarValid ||
            !t.loadValid) {

            return {
                ENERGY_INVALID,
                false,
                "DECISION_TREE",
                "INVALID_INPUT"
            };
        }

        int result = predictEnergyState(
            t.solarPower,
            t.soc,
            t.batteryVoltage,
            t.batteryCurrent,
            t.loadPower
        );

        bool valid =
            result >= ENERGY_NORMAL &&
            result <= ENERGY_CRITICAL;

        return {
            result,
            valid,
            "DECISION_TREE",
            valid ? "OK" : "INVALID_PREDICTION"
        };
    }
};

#endif