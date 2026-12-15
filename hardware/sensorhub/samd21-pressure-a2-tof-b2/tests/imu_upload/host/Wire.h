#pragma once
#include "Arduino.h"
#include <vector>

// Deterministic host double. Each instance represents one physical bus.
struct TwoWire {
  uint8_t bhi = 0x28, bmm = 0x14, address = 0, reg = 0, error = 0, revision = 2;
  size_t begins = 0, transactions = 0, resets = 0, boots = 0, uploadWrites = 0, verifyPolls = 0;
  size_t badWrite = 0, localLimit = 255;
  uint8_t writeStatus = 3, shortReg = 0xff;
  bool badCrc = false, verifyFlag = false, neverVerifies = false, wrongId = false;
  bool failVerifyRead = false, postBootTimeout = false;
  bool failResetRead = false, dropReadyAfterConfig = false, interruptConfigured = false;
  bool accelPending = false;
  bool verifiedBeforeBoot = false;
  uint16_t parameter = 0;
  std::vector<uint8_t> tx, rx, channel;
  std::vector<size_t> frameSizes;
  TwoWire(Sercom *, uint8_t, uint8_t) {}
  void begin() { ++begins; }
  void setClock(uint32_t) {}
  void onService() {}
  void beginTransmission(uint8_t addr) { address = addr; tx.clear(); }
  size_t write(uint8_t value) {
    if (tx.size() == localLimit) return 0;
    tx.push_back(value); return 1;
  }
  size_t write(const uint8_t *data, size_t count) {
    size_t i = 0;
    while (i < count && write(data[i])) ++i;
    return i;
  }
  uint8_t endTransmission(bool);
  uint8_t requestFrom(uint8_t, size_t, bool);
  size_t available() const { return rx.size(); }
  int read() {
    if (rx.empty()) return -1;
    const auto value = rx.front(); rx.erase(rx.begin()); return value;
  }
};
