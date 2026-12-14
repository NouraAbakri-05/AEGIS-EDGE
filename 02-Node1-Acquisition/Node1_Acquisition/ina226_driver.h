#ifndef INA226_DRIVER_H
#define INA226_DRIVER_H

#include <Arduino.h>
#include <Wire.h>
#include <math.h>
#include "config.h"

class INA226Driver {

private:

    TwoWire &wire;
    uint8_t address;
    float shuntResistance;
    bool initialized = false;

    bool writeRegister(uint8_t reg, uint16_t value) {

        wire.beginTransmission(address);

        wire.write(reg);
        wire.write((value >> 8) & 0xFF);
        wire.write(value & 0xFF);

        return wire.endTransmission() == 0;
    }

    bool readRegister(uint8_t reg, uint16_t &value) {

        wire.beginTransmission(address);
        wire.write(reg);

        if (wire.endTransmission(false) != 0) {
            return false;
        }

        if (wire.requestFrom(address, (uint8_t)2) != 2) {
            return false;
        }

        uint8_t highByte = wire.read();
        uint8_t lowByte = wire.read();

        value = ((uint16_t)highByte << 8) | lowByte;

        return true;
    }

public:

    INA226Driver(
        TwoWire &bus,
        uint8_t deviceAddress,
        float resistance
    ) : wire(bus),
        address(deviceAddress),
        shuntResistance(resistance) {}

    bool begin() {

        initialized = false;

        uint16_t manufacturerID;
        uint16_t dieID;

        if (!readRegister(0xFE, manufacturerID)) {
            return false;
        }

        if (!readRegister(0xFF, dieID)) {
            return false;
        }

        if (manufacturerID != 0x5449) {
            return false;
        }

        if ((dieID & 0xFFF0) != 0x2260) {
            return false;
        }

        // Continuous bus and shunt measurements
        // 16 averages, 8.244 ms conversion times

        if (!writeRegister(0x00, 0x45FF)) {
            return false;
        }

        delay(300);

        uint16_t configuration;

        if (!readRegister(0x00, configuration)) {
            return false;
        }

        if (configuration != 0x45FF) {
            return false;
        }

        initialized = true;

        return true;
    }

    bool isReady() const {
        return initialized;
    }

    bool read(
        float &voltage,
        float &current,
        float &power
    ) {

        voltage = NAN;
        current = NAN;
        power = NAN;

        if (!initialized) {
            return false;
        }

        uint16_t rawBus;
        uint16_t rawShunt;

        if (!readRegister(0x02, rawBus) ||
            !readRegister(0x01, rawShunt)) {

            initialized = false;
            return false;
        }

        int16_t signedShunt = (int16_t)rawShunt;

        // Reject saturated shunt measurements

        if (signedShunt == 32767 ||
            signedShunt == -32768) {

            return false;
        }

        float measuredVoltage =
            rawBus * BUS_VOLTAGE_LSB;

        float shuntVoltage =
            signedShunt * SHUNT_VOLTAGE_LSB;

        float measuredCurrent =
            shuntVoltage / shuntResistance;

        float measuredPower =
            measuredVoltage * measuredCurrent;

        if (!isfinite(measuredVoltage) ||
            !isfinite(measuredCurrent) ||
            !isfinite(measuredPower)) {

            return false;
        }

        if (measuredVoltage < 0.0f ||
            measuredVoltage > 36.0f) {

            return false;
        }

        voltage = measuredVoltage;
        current = measuredCurrent;
        power = measuredPower;

        return true;
    }

};

#endif