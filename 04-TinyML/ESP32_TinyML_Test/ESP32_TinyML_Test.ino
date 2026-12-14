#include <Arduino.h>
#include "decision_tree_model.h"

struct TestSample {
    float solar_power;
    float soc;
    float battery_voltage;
    float battery_current;
    float load_power;
};

TestSample samples[] = {
    {1.50f, 65.0f, 3.85f, 0.25f, 0.131818f},
    {0.00f, 60.0f, 3.78f, -0.044f, 0.131818f},
    {0.00f, 15.0f, 3.50f, -0.025f, 0.068182f},
    {0.00f, 7.0f, 3.36f, 0.00f, 0.00f},
    {0.80f, 19.5f, 3.55f, 0.15f, 0.068182f},
    {0.00f, 10.2f, 3.45f, -0.025f, 0.068182f}
};

const int SAMPLE_COUNT =
    sizeof(samples) / sizeof(samples[0]);

void setup() {

    Serial.begin(115200);
    delay(2000);

    Serial.println();
    Serial.println("================================");
    Serial.println("AEGIS-EDGE - ESP32 TinyML Test");
    Serial.println("Decision Tree Classifier");
    Serial.println("Prediction horizon: 15 minutes");
    Serial.println("Data source: SYNTHETIC TEST");
    Serial.println("================================");
}

void loop() {

    for (int i = 0; i < SAMPLE_COUNT; i++) {

        TestSample s = samples[i];

        uint32_t start = micros();

        int prediction = predictEnergyState(
            s.solar_power,
            s.soc,
            s.battery_voltage,
            s.battery_current,
            s.load_power
        );

        uint32_t elapsed = micros() - start;

        Serial.println();
        Serial.printf("TEST %d\n", i + 1);

        Serial.printf(
            "Solar power     : %.4f W\n",
            s.solar_power
        );

        Serial.printf(
            "Battery SoC     : %.2f %%\n",
            s.soc
        );

        Serial.printf(
            "Battery voltage : %.3f V\n",
            s.battery_voltage
        );

        Serial.printf(
            "Battery current : %.4f A\n",
            s.battery_current
        );

        Serial.printf(
            "Load power      : %.6f W\n",
            s.load_power
        );

        Serial.printf(
            "Predicted class : %d\n",
            prediction
        );

        Serial.printf(
            "Future state    : %s\n",
            energyStateName(prediction)
        );

        Serial.printf(
            "Inference time  : %lu us\n",
            (unsigned long)elapsed
        );

        Serial.println("--------------------------------");

        delay(2000);
    }

    Serial.println();
    Serial.println("ALL TEST SAMPLES PROCESSED");

    delay(10000);
}