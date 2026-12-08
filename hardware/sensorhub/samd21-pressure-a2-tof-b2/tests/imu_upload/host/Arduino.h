#pragma once
#include <cstddef>
#include <cstdint>
#include <ostream>
#include <sstream>
#include <string>

constexpr int HEX = 16, INPUT = 0, PORTA = 0, PIO_SERCOM = 2, PINS_COUNT = 40;
struct HostSerial {
  std::string input;
  std::ostringstream log;
  void begin(int) {}
  explicit operator bool() const { return true; }
  int available() const { return input.size(); }
  int read() { char c = input.front(); input.erase(0, 1); return c; }
  void print(const char *v) { log << v; }
  void print(char v) { log << v; }
  template<class T> void print(T v) { log << +v; }
  template<class T> void print(T v, int) { log << std::hex << +v << std::dec; }
  void println() { log << '\n'; }
  template<class... T> void println(T... v) { print(v...); println(); }
};
extern HostSerial Serial;
extern uint32_t clockMs;
inline uint32_t millis() { return clockMs; }
inline void delay(uint32_t ms) { clockMs += ms; }
inline void delayMicroseconds(uint32_t) {}
inline void pinMode(uint8_t, int) {}
inline int digitalRead(uint8_t) { return 1; }

struct Pin { uint32_t ulPort, ulPin; };
extern Pin g_APinDescription[PINS_COUNT];
struct HostPort {
  struct Group {
    struct { struct { unsigned PMUXEN; } bit; } PINCFG[32];
    struct { uint8_t reg; } PMUX[16];
  } Group[2];
};
extern HostPort *PORT;
inline int pinPeripheral(uint8_t index, int mux) {
  const auto pin = g_APinDescription[index].ulPin;
  PORT->Group[0].PINCFG[pin].bit.PMUXEN = 1;
  PORT->Group[0].PMUX[pin / 2].reg |= mux << (4 * (pin & 1));
  return 0;
}
struct Sercom {
  struct { struct { uint16_t reg; } STATUS; struct { uint8_t reg; } INTFLAG; } I2CM;
};
extern Sercom sercom1, sercom2;
#define SERCOM1 (&sercom1)
#define SERCOM2 (&sercom2)
constexpr uint16_t SERCOM_I2CM_STATUS_BUSERR = 1, SERCOM_I2CM_STATUS_ARBLOST = 2,
    SERCOM_I2CM_STATUS_RXNACK = 4, SERCOM_I2CM_STATUS_LOWTOUT = 64, SERCOM_I2CM_STATUS_MEXTTOUT = 256,
    SERCOM_I2CM_STATUS_SEXTTOUT = 512;
