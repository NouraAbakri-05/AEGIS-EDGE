
#include <iostream>
#include "decision_tree_model.h"

int main() {

    float solar_power;
    float soc;
    float battery_voltage;
    float battery_current;
    float load_power;

    while (
        std::cin >> solar_power
                 >> soc
                 >> battery_voltage
                 >> battery_current
                 >> load_power
    ) {

        int prediction = predictEnergyState(
            solar_power,
            soc,
            battery_voltage,
            battery_current,
            load_power
        );

        std::cout << prediction << '\n';
    }

    return 0;
}
