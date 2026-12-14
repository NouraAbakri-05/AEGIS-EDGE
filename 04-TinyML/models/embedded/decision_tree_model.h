// AEGIS-EDGE - Embedded TinyML Model
// Automatically generated from scikit-learn
// Decision Tree Classifier
// Prediction horizon: 15 minutes
// Training data: simulated solar energy data

#ifndef DECISION_TREE_MODEL_H
#define DECISION_TREE_MODEL_H

#include <math.h>

enum EnergyState {
    ENERGY_INVALID = -1,
    ENERGY_NORMAL = 0,
    ENERGY_LOW = 1,
    ENERGY_CRITICAL = 2
};

inline int predictEnergyState(
    float solar_power,
    float soc,
    float battery_voltage,
    float battery_current,
    float load_power
) {

    // Input validation
    if (!isfinite(solar_power) ||
        !isfinite(soc) ||
        !isfinite(battery_voltage) ||
        !isfinite(battery_current) ||
        !isfinite(load_power)) {
        return ENERGY_INVALID;
    }

    if (soc < 0.0f || soc > 100.0f ||
        solar_power < 0.0f ||
        battery_voltage <= 0.0f ||
        load_power < 0.0f) {
        return ENERGY_INVALID;
    }

    // Decision Tree inference
    if (battery_voltage <= 3.54935562610626221e+00) {
        if (battery_voltage <= 3.44999575614929199e+00) {
            if (solar_power <= 1.41637504100799561e+00) {
                if (solar_power <= 7.63791203498840332e-01) {
                    if (solar_power <= 1.00313182920217514e-01) {
                        return ENERGY_CRITICAL;
                    } else {
                        return ENERGY_CRITICAL;
                    }
                } else {
                    if (battery_voltage <= 3.42131435871124268e+00) {
                        return ENERGY_CRITICAL;
                    } else {
                        return ENERGY_LOW;
                    }
                }
            } else {
                if (solar_power <= 1.42734825611114502e+00) {
                    if (soc <= 8.40508460998535156e+00) {
                        return ENERGY_LOW;
                    } else {
                        return ENERGY_LOW;
                    }
                } else {
                    return ENERGY_LOW;
                }
            }
        } else {
            if (battery_voltage <= 3.54822754859924316e+00) {
                if (soc <= 9.96675443649291992e+00) {
                    if (solar_power <= 3.53693991899490356e-01) {
                        return ENERGY_LOW;
                    } else {
                        return ENERGY_LOW;
                    }
                } else {
                    if (battery_voltage <= 3.54599404335021973e+00) {
                        return ENERGY_LOW;
                    } else {
                        return ENERGY_LOW;
                    }
                }
            } else {
                if (soc <= 2.00374193191528320e+01) {
                    if (solar_power <= 5.23547708988189697e-01) {
                        return ENERGY_LOW;
                    } else {
                        return ENERGY_LOW;
                    }
                } else {
                    if (battery_voltage <= 3.54850566387176514e+00) {
                        return ENERGY_LOW;
                    } else {
                        return ENERGY_LOW;
                    }
                }
            }
        }
    } else {
        if (soc <= 1.76570997238159180e+01) {
            return ENERGY_LOW;
        } else {
            if (battery_voltage <= 3.55184733867645264e+00) {
                if (soc <= 1.99958887100219727e+01) {
                    if (battery_voltage <= 3.55065393447875977e+00) {
                        return ENERGY_LOW;
                    } else {
                        return ENERGY_NORMAL;
                    }
                } else {
                    if (soc <= 2.01121292114257812e+01) {
                        return ENERGY_NORMAL;
                    } else {
                        return ENERGY_NORMAL;
                    }
                }
            } else {
                if (battery_voltage <= 3.55314171314239502e+00) {
                    if (soc <= 1.99795398712158203e+01) {
                        return ENERGY_NORMAL;
                    } else {
                        return ENERGY_NORMAL;
                    }
                } else {
                    if (soc <= 1.96153869628906250e+01) {
                        return ENERGY_NORMAL;
                    } else {
                        return ENERGY_NORMAL;
                    }
                }
            }
        }
    }
}

inline const char* energyStateName(int state) {
    switch (state) {
        case ENERGY_NORMAL: return "NORMAL";
        case ENERGY_LOW: return "LOW";
        case ENERGY_CRITICAL: return "CRITICAL";
        default: return "INVALID";
    }
}

#endif
