#ifndef NODE3_CONFIG_H
#define NODE3_CONFIG_H

// Wi-Fi
#define WIFI_SSID "YOUR_WIFI_SSID"
#define WIFI_PASSWORD "YOUR_WIFI_PASSWORD"

// MQTT
#define MQTT_SERVER "YOUR_BROKER_IPV4"
#define MQTT_CLIENT_ID "AEGIS-NODE3"

// Relay GPIO
#define RELAY1_PIN 25
#define RELAY2_PIN 26
#define RELAY3_PIN 27
#define RELAY4_PIN 33

// LED GPIO
#define LED1_PIN 18
#define LED2_PIN 19

// Output configuration
#define RELAY_ACTIVE_LOW true
#define LED_ACTIVE_LOW false

// Timing
#define RELAY_DEAD_TIME_MS 300UL
#define SOURCE_STABILIZATION_MS 500UL
#define FEEDBACK_INTERVAL_MS 5000UL

// Safety configuration
#define HARDWARE_OUTPUTS_ENABLED 0

#endif
