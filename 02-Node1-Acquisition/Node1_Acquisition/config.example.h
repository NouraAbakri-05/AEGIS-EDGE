#ifndef NODE1_CONFIG_H
#define NODE1_CONFIG_H

// Wi-Fi
#define WIFI_SSID "YOUR_WIFI_SSID"
#define WIFI_PASSWORD "YOUR_WIFI_PASSWORD"

// MQTT
#define MQTT_SERVER "YOUR_BROKER_IPV4"
#define MQTT_CLIENT_ID "AEGIS-NODE1"

// INA226 - Battery
#define BAT_SDA 32
#define BAT_SCL 33
#define BAT_ADDRESS 0x41
#define BAT_SHUNT_OHM 0.1f

// INA226 - Solar
#define SOLAR_SDA 25
#define SOLAR_SCL 26
#define SOLAR_ADDRESS 0x40
#define SOLAR_SHUNT_OHM 0.1f

// I2C
#define I2C_FREQUENCY 50000UL

// INA226 conversion
#define BUS_VOLTAGE_LSB 0.00125f
#define SHUNT_VOLTAGE_LSB 0.0000025f

// Current direction
#define BAT_CURRENT_SIGN 1.0f
#define SOLAR_CURRENT_SIGN 1.0f

// LED characteristics
#define LED1_RESISTANCE 220.0f
#define LED2_RESISTANCE 1000.0f

#define LED1_FORWARD_VOLTAGE 2.0f
#define LED2_FORWARD_VOLTAGE 2.2f

// Safety
#define ALLOW_SIMULATION false
#ifndef BAT_SHUNT
#define BAT_SHUNT 0.1f
#endif

#ifndef SOLAR_SHUNT
#define SOLAR_SHUNT 0.1f
#endif
#endif
