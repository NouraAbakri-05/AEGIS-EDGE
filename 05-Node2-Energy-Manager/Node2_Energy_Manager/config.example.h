#ifndef NODE2_CONFIG_H
#define NODE2_CONFIG_H

// Wi-Fi
#define WIFI_SSID "YOUR_WIFI_SSID"
#define WIFI_PASSWORD "YOUR_WIFI_PASSWORD"

// MQTT
#define MQTT_SERVER "YOUR_BROKER_IPV4"
#define MQTT_CLIENT_ID "AEGIS-NODE2"

// Energy conversion efficiencies
#define ETA_CHARGE 0.85f
#define ETA_BOOST 0.85f
#define ETA_SOLAR_DIRECT 0.80f

// Converter idle consumption
#define MT3608_IDLE_POWER_W 0.010f
#define XL6009_IDLE_POWER_W 0.050f

// Solar management
#define SOLAR_SAFETY_MARGIN 1.20f
#define SOLAR_ALL_ON_W 0.2577f
#define SOLAR_ALL_OFF_W 0.21477f

#define SOLAR_LED1_ON_W 0.1623f
#define SOLAR_LED1_OFF_W 0.13523f

#define MIN_CHARGING_POWER_W 0.10f

// Battery charging hysteresis
#define SOC_CHARGE_ON 98.0f
#define SOC_CHARGE_OFF 100.0f

// Prediction protection thresholds
#define PREDICTED_CRITICAL_ENERGY_WH 0.20f
#define PREDICTED_LOW_ENERGY_WH 1.184f

// Operating modes
#define MODE_AUTO 0
#define MODE_MANUAL 1

// TinyML integration
#define TINYML_ENABLED 0

#endif
