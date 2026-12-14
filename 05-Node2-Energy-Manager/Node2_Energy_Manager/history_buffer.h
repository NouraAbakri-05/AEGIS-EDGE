#ifndef HISTORY_BUFFER_H
#define HISTORY_BUFFER_H

#include <Arduino.h>
#include "energy_manager.h"
#include "../../00-Common/system_config.h"

// ==================================================
// 1. HISTORY SAMPLE
// ==================================================

struct HistorySample {

    float batteryCurrent;
    float batteryPower;
    float loadPower;
    float soc;

    unsigned long timestamp;
};

// ==================================================
// 2. CIRCULAR HISTORY BUFFER
// ==================================================

class HistoryBuffer {

private:

    static const int SIZE = ML_HISTORY_SAMPLES;

    HistorySample samples[SIZE];

    int head = 0;
    int count = 0;

    unsigned long lastTimestamp = 0;

public:

    // ----------------------------------------------
    // Reset history
    // ----------------------------------------------

    void reset() {

        head = 0;
        count = 0;
        lastTimestamp = 0;
    }

    // ----------------------------------------------
    // Number of available samples
    // ----------------------------------------------

    int available() const {

        return count;
    }

    // ----------------------------------------------
    // History readiness
    // ----------------------------------------------

    bool isReady() const {

        return count >= SIZE;
    }

    // ----------------------------------------------
    // Add new telemetry
    // ----------------------------------------------

    bool add(const Telemetry &t) {

        if (!t.batteryValid ||
            !t.loadValid ||
            !t.socValid ||
            !isfinite(t.batteryCurrent) ||
            !isfinite(t.batteryPower) ||
            !isfinite(t.loadPower) ||
            !isfinite(t.soc)) {

            reset();
            return false;
        }

        if (count > 0) {

            unsigned long interval =
                t.receivedAt - lastTimestamp;

            // Ignore duplicate or too-early samples
            if (interval < 8000UL)
                return false;

            // Reset after a missing observation
            if (interval > 12000UL)
                reset();
        }

        HistorySample sample;

        sample.batteryCurrent = t.batteryCurrent;
        sample.batteryPower = t.batteryPower;
        sample.loadPower = t.loadPower;
        sample.soc = t.soc;
        sample.timestamp = t.receivedAt;

        samples[head] = sample;

        head = (head + 1) % SIZE;

        if (count < SIZE)
            count++;

        lastTimestamp = t.receivedAt;

        return true;
    }

    // ----------------------------------------------
    // Access a previous sample
    // offset = 0: newest observation
    // offset = 30: oldest observation
    // ----------------------------------------------

    const HistorySample& get(int offset) const {

        int index =
            (head - 1 - offset + SIZE) % SIZE;

        return samples[index];
    }

    // ----------------------------------------------
    // Battery current mean - 5 minutes
    // ----------------------------------------------

    float meanBatteryCurrent() const {

        if (!isReady())
            return NAN;

        float sum = 0.0f;

        for (int i = 0; i < 30; i++)
            sum += get(i).batteryCurrent;

        return sum / 30.0f;
    }

    // ----------------------------------------------
    // Battery power mean - 5 minutes
    // ----------------------------------------------

    float meanBatteryPower() const {

        if (!isReady())
            return NAN;

        float sum = 0.0f;

        for (int i = 0; i < 30; i++)
            sum += get(i).batteryPower;

        return sum / 30.0f;
    }

    // ----------------------------------------------
    // Load power mean - 5 minutes
    // ----------------------------------------------

    float meanLoadPower() const {

        if (!isReady())
            return NAN;

        float sum = 0.0f;

        for (int i = 0; i < 30; i++)
            sum += get(i).loadPower;

        return sum / 30.0f;
    }

    // ----------------------------------------------
    // SoC variation over 5 minutes
    // ----------------------------------------------

    float socDelta() const {

        if (!isReady())
            return NAN;

        return get(0).soc - get(30).soc;
    }

    // ----------------------------------------------
    // Build TinyML input vector
    // ----------------------------------------------

    bool buildFeatures(
        const Telemetry &t,
        bool led1State,
        bool led2State,
        float features[ML_FEATURE_COUNT]
    ) const {

        if (!isReady() ||
            !t.batteryValid ||
            !t.loadValid ||
            !t.socValid)
            return false;

        // Ensure current telemetry belongs
        // to the latest history observation.

        if (t.receivedAt != get(0).timestamp)
            return false;

        // Exact training feature order

        features[0] = t.batteryVoltage;
        features[1] = t.batteryCurrent;
        features[2] = t.batteryPower;

        features[3] = t.soc;
        features[4] = t.usableEnergy;

        features[5] = t.loadVoltage;
        features[6] = t.loadCurrent;
        features[7] = t.loadPower;

        features[8] = led1State ? 1.0f : 0.0f;
        features[9] = led2State ? 1.0f : 0.0f;

        features[10] = meanBatteryCurrent();
        features[11] = meanBatteryPower();
        features[12] = meanLoadPower();

        features[13] = socDelta();

        // Final validation

        for (int i = 0; i < ML_FEATURE_COUNT; i++) {

            if (!isfinite(features[i]))
                return false;
        }

        return true;
    }
};

#endif