// K.E.V.I.N. SAMD21 two-bus READ-ONLY I2C COMMUNICATION DIAGNOSTIC.
// Independent of Bosch firmware, VL6180X/VL53L4CD driver, and MCP3426 config.
// Physical A1 and A2 share Bus A; physical B1 and B2 share Bus B.
// No command uploads IMU firmware or initializes pressure / distance measurement.
// WARNING: I2C chip-ID reads transmit only a register index (no configuration data).
// Power down all supplies before moving any sensor connector.
// Training simulator electronics; not medical equipment.
#include <Arduino.h>
#include <Wire.h>
#include <ctype.h>
#include "wiring_private.h"

namespace {
constexpr uint8_t A_SDA = 11;  // PA16 SERCOM1, Feather M0 variant index
constexpr uint8_t A_SCL = 13;  // PA17 SERCOM1
constexpr uint8_t B_SDA = 28;  // PA12 SERCOM2
constexpr uint8_t B_SCL = 39;  // PA13 SERCOM2
constexpr uint32_t SERIAL_BAUD = 115200;
constexpr uint32_t I2C_HZ = 100000;

TwoWire busA(&sercom1, A_SDA, A_SCL);
TwoWire busB(&sercom2, B_SDA, B_SCL);
bool ready = false;
bool blocked = false;

struct Candidate {
  char bus;
  uint8_t address;
  const char *description;
};
const Candidate CANDIDATES[] = {
  {'A',0x15,"head_BMM350_candidate"}, {'A',0x29,"head_BHI360_candidate"},
  {'A',0x68,"pressure_MCP3426_candidate"},
  {'B',0x14,"chest_BMM350_candidate"}, {'B',0x28,"chest_BHI360_candidate"},
  {'B',0x29,"ToF_candidate_VL6180X_or_VL53L4CD"}
};

TwoWire &selectBus(char id) { return id == 'A' ? busA : busB; }

void hexByte(uint8_t value) {
  Serial.print("0x");
  if (value < 16) Serial.print('0');
  Serial.print(value, HEX);
}
void printHelp() {
  Serial.println("# KEVIN TWO-BUS I2C PROBE v1 2026-11-30");
  Serial.println("# A_BUS = PHYSICAL A1+A2; B_BUS = PHYSICAL B1+B2");
  Serial.println("# c=initialize  i=scan both  t=target ACKs  r=10x target ACK stability");
  Serial.println("# d=IMU chip IDs only  h=help");
  Serial.println("# No m/g: NEVER starts sensors, loads Bosch firmware, or configures ToF/pressure");
  Serial.println("# ACK only means address responds, NOT device identity or functional data");
}

bool pinIs(uint8_t index, uint32_t port, uint32_t pin) {
  return index < PINS_COUNT &&
         static_cast<uint32_t>(g_APinDescription[index].ulPort) == port &&
         g_APinDescription[index].ulPin == pin;
}
bool linesHigh(uint8_t sda, uint8_t scl, char bus) {
  pinMode(sda, INPUT);
  pinMode(scl, INPUT);
  delay(2);
  if (digitalRead(sda) && digitalRead(scl)) return true;
  Serial.print("# STOP_IDLE_LINE_LOW bus="); Serial.println(bus);
  return false;
}
bool muxIsC(uint8_t index) {
  const auto &p = g_APinDescription[index];
  const auto &port = PORT->Group[p.ulPort];
  const uint8_t pin = p.ulPin;
  const uint8_t shift = (pin & 1) ? 4 : 0;
  return port.PINCFG[pin].bit.PMUXEN &&
         ((port.PMUX[pin / 2].reg >> shift) & 0x0F) == PIO_SERCOM;
}
bool initBus(TwoWire &wire, uint8_t sda, uint8_t scl, char id) {
  if (!linesHigh(sda, scl, id)) return false;
  wire.begin();
  const bool pinsOk =
      pinPeripheral(sda, PIO_SERCOM) == 0 &&
      pinPeripheral(scl, PIO_SERCOM) == 0 &&
      muxIsC(sda) && muxIsC(scl);
  if (!pinsOk) {
    Serial.print("# STOP_PINMUX bus="); Serial.println(id);
    return false;
  }
  wire.setClock(I2C_HZ);
  return true;
}
void initialize() {
  if (ready) { Serial.println("# ALREADY_INITIALIZED"); return; }
  if (blocked) {
    Serial.println("# STOP_PREVIOUS_FAILURE power_cycle_before_retry");
    return;
  }
  if (!pinIs(A_SDA, PORTA, 16) || !pinIs(A_SCL, PORTA, 17) ||
      !pinIs(B_SDA, PORTA, 12) || !pinIs(B_SCL, PORTA, 13)) {
    blocked = true;
    Serial.println("# STOP_PINMAP_MISMATCH");
    return;
  }
  if (!linesHigh(A_SDA, A_SCL, 'A') || !linesHigh(B_SDA, B_SCL, 'B')) {
    blocked = true;
    Serial.println("# STOP_BUS_NOT_IDLE power_off_and_check_cables");
    return;
  }
  if (!initBus(busA, A_SDA, A_SCL, 'A') ||
      !initBus(busB, B_SDA, B_SCL, 'B')) {
    blocked = true;
    Serial.println("# STOP_BUS_INIT_FAILED");
    return;
  }
  ready = true;
  Serial.println("# BUS_READY A=A1+A2 B=B1+B2 hz=100000");
}

uint8_t ack(TwoWire &bus, uint8_t address) {
  bus.beginTransmission(address);
  return bus.endTransmission(true);
}
void printTarget(const Candidate &target) {
  const uint8_t result = ack(selectBus(target.bus), target.address);
  Serial.print("# TARGET bus="); Serial.print(target.bus);
  Serial.print(" addr="); hexByte(target.address);
  Serial.print(" device="); Serial.print(target.description);
  Serial.print(" wire_status="); Serial.print(result);
  Serial.print(" ack="); Serial.println(result == 0 ? 1 : 0);
}
void probeTargets() {
  for (const auto &candidate : CANDIDATES) printTarget(candidate);
}

bool expected(char bus, uint8_t address) {
  for (const auto &candidate : CANDIDATES) {
    if (candidate.bus == bus && candidate.address == address) return true;
  }
  return false;
}
void scanOne(char label, TwoWire &bus) {
  Serial.print("# SCAN_START bus="); Serial.println(label);
  bool found[128] = {};
  uint16_t count = 0;
  for (uint8_t address = 0x08; address <= 0x77; ++address) {
    const uint8_t result = ack(bus, address);
    if (result == 0) {
      found[address] = true;
      ++count;
      Serial.print("# SCAN_FOUND bus="); Serial.print(label);
      Serial.print(" addr="); hexByte(address);
      Serial.print(" classification=");
      Serial.println(expected(label, address) ? "EXPECTED_ADDRESS" : "UNEXPECTED_ADDRESS");
    }
  }
  Serial.print("# SCAN_END bus="); Serial.print(label);
  Serial.print(" count="); Serial.println(count);
  for (const auto &candidate : CANDIDATES) {
    if (candidate.bus == label && !found[candidate.address]) {
      Serial.print("# MISSING bus="); Serial.print(label);
      Serial.print(" addr="); hexByte(candidate.address);
      Serial.print(" candidate="); Serial.println(candidate.description);
    }
  }
}
void scanBoth() {
  scanOne('A',busA);
  scanOne('B',busB);
  Serial.println("# SCAN_COMPLETE no_sensor_initialization_performed");
}
void repeatTargets() {
  for (uint8_t round = 1; round <= 10; ++round) {
    Serial.print("# TARGET_ROUND index="); Serial.println(round);
    probeTargets();
    delay(200);
  }
  Serial.println("# TARGET_ROUNDS_COMPLETE");
}

// Read the Bosch chip-ID register: address-only index set, then receive bytes.
// The BMM350 replies with TWO dummy bytes before its actual chip-ID byte.
bool readID(TwoWire &bus, uint8_t address, uint8_t registerIndex,
            uint8_t *buffer, uint8_t length) {
  if (!buffer || (length != 1 && length != 3)) return false;
  bus.beginTransmission(address);
  if (bus.write(registerIndex) != 1) return false;
  if (bus.endTransmission(false) != 0) return false;
  const size_t count = bus.requestFrom(address, length, static_cast<uint8_t>(true));
  if (count != length) {
    while (bus.available()) (void)bus.read();
    return false;
  }
  for (uint8_t i=0; i<length; ++i) {
    if (!bus.available()) return false;
    buffer[i] = static_cast<uint8_t>(bus.read());
  }
  return true;
}
void identifyImu(char busName, uint8_t bhiAddress, uint8_t bmmAddress) {
  TwoWire &bus = selectBus(busName);
  uint8_t bhi = 0;
  uint8_t bmm[3] = {};
  const bool bhiRead = (ack(bus,bhiAddress) == 0) &&
                       readID(bus,bhiAddress,0x2B,&bhi,1);
  const bool bmmRead = (ack(bus,bmmAddress) == 0) &&
                       readID(bus,bmmAddress,0x00,bmm,3);
  Serial.print("# IMU_ID bus="); Serial.print(busName);
  Serial.print(" bhi_address="); hexByte(bhiAddress);
  Serial.print(" bhi_id=");
  if (bhiRead) hexByte(bhi); else Serial.print("READ_FAILED");
  Serial.print(" bhi_match="); Serial.print(bhiRead && bhi == 0x7A ? 1 : 0);
  Serial.print(" bmm_address="); hexByte(bmmAddress);
  Serial.print(" bmm_id=");
  if (bmmRead) hexByte(bmm[2]); else Serial.print("READ_FAILED");
  Serial.print(" bmm_match="); Serial.println(bmmRead && bmm[2] == 0x33 ? 1 : 0);
}
void identify() {
  identifyImu('A',0x29,0x15);
  identifyImu('B',0x28,0x14);
  Serial.println("# PRESSURE_MCP3426 no_universal_chip_ID; test ACK at 0x68 only");
  Serial.println("# TOF_TYPE_UNKNOWN no_ST_ID_reads; verify module model FIRST");
  Serial.println("# IDENTIFICATION_COMPLETE non_configuring_chip_ID_reads_only");
}

char readCommand() {
  static char pending = 0;
  while (Serial.available()) {
    const int value = Serial.read();
    if (value == '\r' || value == '\n') {
      const char result = pending;
      pending = 0;
      if (result) return result;
    } else {
      pending = pending ? '?' : static_cast<char>(tolower(value));
    }
  }
  return 0;
}
}  // namespace

void SERCOM1_Handler() { busA.onService(); }
void SERCOM2_Handler() { busB.onService(); }

void setup() {
  Serial.begin(SERIAL_BAUD);
  const uint32_t start = millis();
  while (!Serial && millis() - start < 4000) delay(10);
  printHelp();
  Serial.println("# START_UNINITIALIZED type_c_then_i");
}
void loop() {
  const char command = readCommand();
  if (command == 'h' || command == '?') printHelp();
  else if (command == 'c') initialize();
  else if (command && !ready) Serial.println("# NOT_READY type_c_first");
  else if (command == 'i') scanBoth();
  else if (command == 't') probeTargets();
  else if (command == 'r') repeatTargets();
  else if (command == 'd') identify();
  else if (command) Serial.println("# UNKNOWN_OR_DISABLED_COMMAND no_sensor_writes");
  delay(5);
}
