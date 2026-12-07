// K.E.V.I.N. optional BACKBONE I2C communication probe, training hardware only.
// NO sensor measurements, NO sensor configuration, NO firmware upload to an IMU.
// IMPORTANT: Do not connect any sensor to Backbone until hardware pinout,
// power rail, cable and the broken A2 solder joints have been verified.
// A USB reset/reflash cannot prevent damage caused by wrong connector wiring.
#include <Arduino.h>
#include <Wire.h>
#include "wiring_private.h"

namespace {
constexpr uint8_t PRESSURE_ADDR = 0x68;
bool busReady = false;
bool blocked = false;

void help() {
  Serial.println("# KEVIN BACKBONE SERCOM3 PROBE v0.1 (NO ADC ACQUISITION)");
  Serial.println("# c=initialize Backbone only, i=short address-only scan, t=5x MCP3426 ACK check, h=help");
  Serial.println("# OBSERVE: no device may be connected until hardware wiring has been verified.");
  Serial.println("# Existing A1/A2/B1/B2 acquisition is NOT started by this firmware.");
}
bool pinsCorrect() {
  const auto &sda = g_APinDescription[PIN_WIRE_SDA];
  const auto &scl = g_APinDescription[PIN_WIRE_SCL];
  Serial.print("# WIRE_PINMAP SDA Arduino="); Serial.print(PIN_WIRE_SDA);
  Serial.print(" SAMD_PA="); Serial.print(sda.ulPin);
  Serial.print(" SCL Arduino="); Serial.print(PIN_WIRE_SCL);
  Serial.print(" SAMD_PA="); Serial.println(scl.ulPin);
  return sda.ulPort == PORTA && sda.ulPin == 22 &&
         scl.ulPort == PORTA && scl.ulPin == 23;
}
void selectBackbone() {
  if (blocked || busReady) {
    Serial.println(blocked ? "# STOP_IGNORED" : "# BACKBONE_ALREADY_INITIALIZED");
    return;
  }
  pinMode(PIN_WIRE_SDA, INPUT);
  pinMode(PIN_WIRE_SCL, INPUT);
  delay(3);
  const int sda = digitalRead(PIN_WIRE_SDA);
  const int scl = digitalRead(PIN_WIRE_SCL);
  Serial.print("# PREINIT_IDLE SDA="); Serial.print(sda);
  Serial.print(" SCL="); Serial.println(scl);
  if (!sda || !scl) {
    Serial.println("# STOP_BACKBONE_LINE_LOW or absent pull-ups; power down and inspect");
    blocked = true;
    return;
  }
  Wire.begin();
  Wire.setClock(100000);
  busReady = true;
  Serial.println("# BACKBONE_WIRE_READY (electrical wiring still NOT verified)");
}
uint8_t probe(uint8_t address) {
  Wire.beginTransmission(address);
  return Wire.endTransmission(true);
}
void scan() {
  if (!busReady || blocked) { Serial.println("# NOT_READY send c first"); return; }
  unsigned count=0, unexpected=0;
  Serial.println("# BACKBONE_SCAN_BEGIN 0x08..0x77");
  for (uint8_t addr=0x08; addr<=0x77; ++addr) {
    const uint8_t code=probe(addr);
    if (code==0) {
      ++count;
      Serial.print("# ACK address=0x");
      if (addr<16) Serial.print('0');
      Serial.println(addr,HEX);
      if (addr!=PRESSURE_ADDR) ++unexpected;
      if (unexpected>=8) {
        Serial.println("# STOP_FALSE_ACK_PATTERN eight unexpected addresses: inspect SDA, wiring and pullups");
        blocked=true;
        break;
      }
    } else if (code != 2 && code != 3) {
      Serial.print("# WIRE_ERROR address=0x"); Serial.print(addr,HEX);
      Serial.print(" code="); Serial.println(code);
      blocked=true;
      break;
    }
  }
  Serial.print("# BACKBONE_SCAN_END ack_count=");Serial.print(count);
  Serial.print(" stopped=");Serial.println(blocked?1:0);
}
void checkPressure() {
  if (!busReady || blocked) { Serial.println("# NOT_READY send c first"); return; }
  for (int i=0;i<5;++i) {
    uint8_t result=probe(PRESSURE_ADDR);
    Serial.print("# BACKBONE_PRESSURE_ACK index=");Serial.print(i+1);
    Serial.print(" address=0x68 wire_status=");Serial.println(result);
    if (result != 0 && result != 2 && result != 3) {
      Serial.println("# STOP_WIRE_ERROR");blocked=true;break;
    }
    delay(150);
  }
  Serial.println("# An address ACK does NOT identify, validate or calibrate the ADC.");
}
}
void setup() {
  Serial.begin(115200);
  const uint32_t started=millis();
  while(!Serial && millis()-started<4000)delay(10);
  help();
  if (!pinsCorrect()) {
    Serial.println("# STOP_PINMAP_MISMATCH (this firmware assumes Feather M0 SERCOM3 PA22/PA23)");
    blocked=true;
  }
}
void loop() {
  if(!Serial.available()) {delay(10);return;}
  const char cmd=Serial.read();
  if(cmd=='\r'||cmd=='\n'||cmd==' '||cmd=='\t')return;
  if(cmd=='h'||cmd=='?')help();
  else if(cmd=='c')selectBackbone();
  else if(cmd=='i')scan();
  else if(cmd=='t')checkPressure();
  else Serial.println("# UNKNOWN_COMMAND send h");
}