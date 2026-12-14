#ifndef SIMULATION_CONFIG_H
#define SIMULATION_CONFIG_H

// false = Real INA226 acquisition
// true  = Simulated acquisition
#define SIMULATION_MODE false

// Available scenarios:
// 1 = Solar charging
// 2 = Normal battery
// 3 = Low battery
// 4 = Critical battery

#define SIMULATION_SCENARIO 1

#define SIM_BATTERY_CAPACITY_AH 3.2f
#define SIM_BATTERY_CAPACITY_WH 11.84f

#define SIM_LOAD_VOLTAGE 5.0f

#define SIM_LED1_POWER 0.068182f
#define SIM_LED2_POWER 0.063636f

#define SIM_CHARGE_EFFICIENCY 0.85f
#define SIM_BOOST_EFFICIENCY 0.85f
#define SIM_SOLAR_EFFICIENCY 0.80f

#define SIM_BOOST_IDLE_POWER 0.010f
#define SIM_SOLAR_IDLE_POWER 0.050f

#define SIM_INTERNAL_RESISTANCE 0.08f
#define SIM_MAX_CHARGE_CURRENT 0.30f

#define SIM_FEEDBACK_TIMEOUT_MS 15000UL

#endif