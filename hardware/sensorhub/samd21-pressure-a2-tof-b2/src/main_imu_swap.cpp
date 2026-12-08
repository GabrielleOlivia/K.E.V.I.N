// K.E.V.I.N. CONTROLLED IMU A/B SWAP EXPERIMENT v0.1.
// Physical HEAD board is moved to A1 (SERCOM1) for the comparison.
// Physical CHEST board is moved to B2 (SERCOM2) for the comparison.
// B1 ToF DISCONNECTED to avoid possible 0x29 I2C address collision.
// A2 damaged: contacts must be inspected/made safe before powering.
// Backbone PRESSURE DISCONNECTED. Training-only diagnostic build.
// Address straps may follow board or connector; scan each bus independently.
// NO AUTO-RETRIES; firmware boot is allowed only after two clean scans + IDs.
// Compile-only unless verified same power/pinout, no short or bad cable.
#include <Arduino.h>
#include <Wire.h>
#include "wiring_private.h"
#include "bench_command.h"
#include "bhi360.h"
#include "bhi360_event_data.h"
#include "bhi360_virtual_sensor_conf_param.h"
#include "bhi360/Bosch_Shuttle3_BHI360_bsxsam_lite.fw.h"

namespace {
constexpr uint8_t kBusASda = 11; // PA16 SERCOM1 on Feather M0
constexpr uint8_t kBusAScl = 13; // PA17 SERCOM1
constexpr uint8_t kTofSda = 28;      // PA12 SERCOM2
constexpr uint8_t kTofScl = 39;      // PA13 SERCOM2
constexpr uint8_t kReadLimit = 32;   // Bosch virtual-sensor presence array
constexpr uint8_t kWriteLimit = 28;  // conservative small packets
constexpr uint8_t kBhiChipRegister = 0x2B;
constexpr uint8_t kBhiChipExpected = 0x7A;
constexpr uint8_t kBmmChipRegister = 0x00;
constexpr uint8_t kBmmChipExpected = 0x33;

TwoWire busA(&sercom1, kBusASda, kBusAScl);
TwoWire tofBus(&sercom2, kTofSda, kTofScl);
// No pressure/ToF driver or transfer in this diagnostic build.
bool busesInitialized = false;
bool acquisitionStarted = false;
bool streaming = false;
uint8_t wireStatus(TwoWire &bus, uint8_t address);

struct Imu {
  TwoWire &bus;
  uint8_t bhiAddr;
  uint8_t bmmAddr;
  const char *role;
  bhi360_dev dev = {};
  uint8_t fifo[256] = {};
  uint32_t lastPoll = 0;
  uint32_t lastSample = 0;
  uint32_t lastWarn = 0;
  uint32_t lastPrint = 0;
  bool ready = false;
  Imu(TwoWire &wire, uint8_t bhi, uint8_t bmm, const char *name)
      : bus(wire), bhiAddr(bhi), bmmAddr(bmm), role(name) {}
};
// Addresses below are placeholders; the scan discovers actual bus addresses.
Imu head(busA, 0x28, 0x14, "head");
Imu chest(tofBus, 0x29, 0x15, "chest");
uint8_t goodScans = 0;
bool idsVerified = false;
bool imuBootAttempted = false; // no retry without reset

bool readRegister(TwoWire &bus, uint8_t address, uint8_t reg, uint8_t *data, uint8_t length) {
  if (!data || !length) return false;
  bus.beginTransmission(address);
  bus.write(reg);
  if (bus.endTransmission(false) != 0) return false;
  const size_t count = bus.requestFrom(address, length, static_cast<uint8_t>(true));
  if (count != length) {
    while (bus.available()) (void)bus.read();
    return false;
  }
  for (uint8_t i=0; i<length; ++i) {
    if (!bus.available()) return false;
    data[i] = static_cast<uint8_t>(bus.read());
  }
  return true;
}
bool identity(const Imu &node) {
  uint8_t bhiId = 0, tmp[3] = {};
  // A BMM350 I2C register read includes TWO leading dummy bytes.
  const bool okBhi = readRegister(node.bus, node.bhiAddr, kBhiChipRegister, &bhiId, 1);
  const bool okBmm = readRegister(node.bus, node.bmmAddr, kBmmChipRegister, tmp, 3);
  Serial.print("# IMU_ID role="); Serial.print(node.role);
  Serial.print(" bhi="); if (okBhi) Serial.print(bhiId, HEX); else Serial.print("read_error");
  Serial.print(" bmm="); if (okBmm) Serial.print(tmp[2], HEX); else Serial.print("read_error");
  const bool good = okBhi && okBmm && bhiId == kBhiChipExpected &&
                    tmp[2] == kBmmChipExpected;
  Serial.print(" valid="); Serial.println(good ? 1 : 0);
  return good;
}
void checkIds() {
  const bool headIdOK = identity(head);
  const bool chestIdOK = identity(chest);
  idsVerified = headIdOK && chestIdOK;
  Serial.println(idsVerified ? "# FOUR_IMU_IDS_OK" : "# FOUR_IMU_IDS_FAILED");
}

int8_t busRead(uint8_t reg, uint8_t *data, uint32_t length, void *context) {
  Imu *node = static_cast<Imu *>(context);
  if (!node || !data || length == 0 || length > kReadLimit) {
    Serial.print("# IMU_IO_REJECT read_len="); Serial.println(length); return -1;
  }
  if (!readRegister(node->bus, node->bhiAddr, reg, data, static_cast<uint8_t>(length))) {
    Serial.print("# IMU_IO_FAIL read role="); Serial.print(node->role);
    Serial.print(" register=0x"); Serial.println(reg, HEX);
    return -1;
  }
  return 0;
}
int8_t busWrite(uint8_t reg, const uint8_t *data, uint32_t length, void *context) {
  Imu *node = static_cast<Imu *>(context);
  if (!node || !data || length == 0 || length > kWriteLimit) {
    Serial.print("# IMU_IO_REJECT write_len="); Serial.println(length);
    return -1;
  }
  node->bus.beginTransmission(node->bhiAddr);
  const size_t regWritten = node->bus.write(reg);
  const size_t payloadWritten = node->bus.write(data, length);
  if (regWritten != 1 || payloadWritten != length) {
    Serial.print("# IMU_IO_FAIL buffer role="); Serial.print(node->role);
    Serial.print(" address=0x"); Serial.print(node->bhiAddr, HEX);
    Serial.print(" register=0x"); Serial.print(reg, HEX);
    Serial.print(" reg_bytes="); Serial.print(regWritten);
    Serial.print(" payload_bytes="); Serial.print(payloadWritten);
    Serial.print(" expected="); Serial.println(length);
    (void)node->bus.endTransmission(true); // release bus; do not retry failed packet
    return -1;
  }
  const uint8_t result = node->bus.endTransmission(true);
  if (result) {
    Serial.print("# IMU_IO_FAIL write role="); Serial.print(node->role);
    Serial.print(" address=0x"); Serial.print(node->bhiAddr, HEX);
    Serial.print(" register=0x"); Serial.print(reg, HEX);
    Serial.print(" length="); Serial.print(length);
    Serial.print(" wire_status="); Serial.println(result);
    return -1;
  }
  return 0;
}
void boschDelay(uint32_t usec, void *) {
  if (usec >= 1000) delay((usec + 999) / 1000);
  else delayMicroseconds(usec);
}
void onAccelerometer(const bhi360_fifo_parse_data_info *frame, void *context) {
  Imu *node = static_cast<Imu *>(context);
  if (!node || !frame || !frame->data_ptr || frame->data_size != 7) return;
  bhi360_event_data_xyz xyz = {};
  bhi360_event_data_parse_xyz(frame->data_ptr, &xyz);
  const uint32_t now = millis();
  node->lastSample = now;
  if (now - node->lastPrint < 100) return; // about 10 updates/s per IMU
  node->lastPrint = now;
  Serial.print("# accel,t_ms="); Serial.print(now);
  Serial.print(",sensor="); Serial.print(node->role);
  Serial.print(",x_raw="); Serial.print(xyz.x);
  Serial.print(",y_raw="); Serial.print(xyz.y);
  Serial.print(",z_raw="); Serial.print(xyz.z);
  Serial.println(",valid=1");
}
void imuError(const Imu &node, const char *stage, int code) {
  Serial.print("# IMU_FAULT role="); Serial.print(node.role);
  Serial.print(" stage="); Serial.print(stage);
  Serial.print(" code="); Serial.println(code);
}

void dumpImuBootRegisters(const Imu &node) {
  // Read only: diagnose firmware-verification timeout, not sensor calibration.
  uint8_t boot = 0, error = 0, debug = 0;
  bool bootOK = readRegister(node.bus, node.bhiAddr,
                             BHI360_REG_BOOT_STATUS, &boot, 1);
  bool errorOK = readRegister(node.bus, node.bhiAddr,
                              BHI360_REG_ERROR_VALUE, &error, 1);
  bool debugOK = readRegister(node.bus, node.bhiAddr,
                              BHI360_REG_DEBUG_STATE, &debug, 1);
  Serial.print("# IMU_BOOT_DIAG role="); Serial.print(node.role);
  Serial.print(" boot_status=");
  if (bootOK) Serial.print(boot, HEX); else Serial.print("read_error");
  Serial.print(" verify_done=");
  if (bootOK) Serial.print((boot & BHI360_BST_HOST_FW_VERIFY_DONE) ? 1 : 0);
  else Serial.print("unknown");
  Serial.print(" verify_error=");
  if (bootOK) Serial.print((boot & BHI360_BST_HOST_FW_VERIFY_ERROR) ? 1 : 0);
  else Serial.print("unknown");
  Serial.print(" error_value=");
  if (errorOK) Serial.print(error, HEX); else Serial.print("read_error");
  Serial.print(" debug_state=");
  if (debugOK) Serial.println(debug, HEX); else Serial.println("read_error");
}

bool bootImu(Imu &node) {
  node.ready = false;
  int8_t rc = bhi360_init(BHI360_I2C_INTERFACE, busRead, busWrite,
                          boschDelay, kWriteLimit, &node, &node.dev);
  if (rc != BHI360_OK) { imuError(node, "init", rc); return false; }
  uint8_t chip = 0;
  rc = bhi360_get_chip_id(&chip, &node.dev);
  if (rc != BHI360_OK || chip != BHI360_CHIP_ID) {
    imuError(node, "chip_id", rc); return false;
  }
  rc = bhi360_soft_reset(&node.dev);
  if (rc != BHI360_OK) { imuError(node, "reset", rc); return false; }
  delay(100);
  uint8_t boot = 0;
  rc = bhi360_get_boot_status(&boot, &node.dev);
  if (rc != BHI360_OK || !(boot & BHI360_BST_HOST_INTERFACE_READY)) {
    imuError(node, "host_not_ready", rc); return false;
  }
  rc = bhi360_set_host_interrupt_ctrl(
    BHI360_ICTL_DISABLE_STATUS_FIFO | BHI360_ICTL_DISABLE_DEBUG, &node.dev);
  if (rc != BHI360_OK) { imuError(node, "interrupt_config", rc); return false; }

  const uint32_t fwSize = sizeof(bhi360_firmware_image);
  Serial.print("# IMU_UPLOAD_START role="); Serial.print(node.role);
  Serial.print(" bytes="); Serial.println(fwSize);
  for (uint32_t pos = 0; pos < fwSize; pos += 24) {
    const uint32_t n = fwSize - pos < 24 ? fwSize - pos : 24;
    if (n % 4) { imuError(node, "image_alignment", -1); return false; }
    rc = bhi360_upload_firmware_to_ram_partly(
      &bhi360_firmware_image[pos], fwSize, pos, n, &node.dev);
    if (rc != BHI360_OK) {
      Serial.print("# IMU_UPLOAD_STOP role="); Serial.print(node.role);
      Serial.print(" attempted_offset="); Serial.print(pos);
      Serial.print(" bytes_in_chunk="); Serial.println(n);
      imuError(node, "firmware_upload", rc); return false;
    }
    if (pos % 12288 == 0) {
      Serial.print("# IMU_UPLOAD role="); Serial.print(node.role);
      Serial.print(" offset="); Serial.println(pos);
    }
  }
  rc = bhi360_boot_from_ram(&node.dev);
  if (rc != BHI360_OK) {
    imuError(node, "boot", rc);
    dumpImuBootRegisters(node);
    return false;
  }
  delay(250);
  uint16_t kernel = 0;
  rc = bhi360_get_kernel_version(&kernel, &node.dev);
  if (rc != BHI360_OK || !kernel) {
    imuError(node, "kernel", rc); return false;
  }
  Serial.print("# IMU_KERNEL role="); Serial.print(node.role);
  Serial.print(" version="); Serial.println(kernel);
  return true;
}
bool enableImu(Imu &node) {
  int8_t rc = bhi360_register_fifo_parse_callback(
      BHI360_SENSOR_ID_ACC, onAccelerometer, &node, &node.dev);
  if (rc != BHI360_OK) { imuError(node, "callback", rc); return false; }
  rc = bhi360_get_and_process_fifo(node.fifo, sizeof(node.fifo), &node.dev);
  if (rc != BHI360_OK) { imuError(node, "clear_fifo", rc); return false; }
  rc = bhi360_update_virtual_sensor_list(&node.dev);
  if (rc != BHI360_OK) { imuError(node, "virtual_sensor_list", rc); return false; }
  if (!bhi360_is_sensor_available(BHI360_SENSOR_ID_ACC, &node.dev)) {
    imuError(node, "accelerometer_unavailable", BHI360_E_PARAM_NOT_SET);
    return false;
  }
  bhi360_virtual_sensor_conf_param_conf config = {};
  config.sample_rate = 25.0f;
  config.latency = 0;
  rc = bhi360_virtual_sensor_conf_param_set_cfg(
      BHI360_SENSOR_ID_ACC, &config, &node.dev);
  if (rc != BHI360_OK) {
    imuError(node, "enable_accelerometer", rc); return false;
  }
  node.ready = true;
  node.lastPoll = millis();
  node.lastSample = millis();
  node.lastWarn = millis();
  node.lastPrint = 0;
  Serial.print("# IMU_READY role="); Serial.println(node.role);
  return true;
}
void startBothImus() {
  if (head.ready || chest.ready) {
    Serial.println("# IMU_ALREADY_STARTED"); return;
  }
  if (imuBootAttempted) {
    Serial.println("# IMU_BOOT_RETRY_BLOCKED: cold power cycle and inspect wiring");
    return;
  }
  if (!busesInitialized || goodScans < 2 || !idsVerified || acquisitionStarted) {
    Serial.println("# SWAP_IMU_START_BLOCKED need c, two clean swap i, s, then m");
    return;
  }
  imuBootAttempted = true;
  // Independent, single boot attempts. Do not short-circuit if the head fails:
  // a fault in either IMU should not conceal diagnostic status of the other.
#ifdef KEVIN_CHEST_FIRST_BOOT
  Serial.println("# IMU_BOOT_ORDER chest_first_then_head diagnostic");
  const bool chestBootOK = bootImu(chest);
  const bool headBootOK = bootImu(head);
#else
  Serial.println("# IMU_BOOT_ORDER head_first_then_chest baseline");
  const bool headBootOK = bootImu(head);
  const bool chestBootOK = bootImu(chest);
#endif
  if (headBootOK) (void)enableImu(head);
  if (chestBootOK) (void)enableImu(chest);
  Serial.print("# IMU_BOOT_RESULT role=head ready=");
  Serial.println(head.ready ? 1 : 0);
  Serial.print("# IMU_BOOT_RESULT role=chest ready=");
  Serial.println(chest.ready ? 1 : 0);
  if (!head.ready || !chest.ready) {
    Serial.println("# IMU_PARTIAL_FAILURE no automatic retry; working IMU may still stream");
  } else {
    Serial.println("# SWAP_DUAL_IMU_READY physical_head=A1 physical_chest=B2 raw_accel_25hz");
  }
}
void serviceImu(Imu &node, uint32_t now) {
  if (!node.ready || now - node.lastPoll < 45) return;
  node.lastPoll = now;
  const int8_t rc = bhi360_get_and_process_fifo(node.fifo, sizeof(node.fifo), &node.dev);
  if (rc != BHI360_OK) {
    imuError(node, "read_fifo", rc);
    node.ready = false;
    return; // no stale values will be emitted as valid
  }
  // FIFO parsing may invoke onAccelerometer() and update lastSample after
  // the timestamp passed into serviceImu() was sampled. Using the earlier
  // timestamp in unsigned subtraction can wrap and cause false STALE reports
  // even when valid XYZ samples are arriving.
  const uint32_t checkedAt = millis();
  const uint32_t sampleAgeMs = checkedAt - node.lastSample;
  if (sampleAgeMs > 2000 && checkedAt - node.lastWarn > 2000) {
    node.lastWarn = checkedAt;
    Serial.print("# IMU_STALE role="); Serial.print(node.role);
    Serial.print(" age_ms="); Serial.println(sampleAgeMs);
  }
}

bool pinIs(uint8_t index, uint32_t port, uint32_t pin) {
  return index < PINS_COUNT &&
         static_cast<uint32_t>(g_APinDescription[index].ulPort) == port &&
         g_APinDescription[index].ulPin == pin;
}

uint8_t wireStatus(TwoWire &bus, uint8_t address) {
  bus.beginTransmission(address);
  return bus.endTransmission(true);
}


// During a physical A/B swap the BHI360 HSDO strap may track either the
// IMU module or its connector. Discover the two sensor addresses on each bus
// rather than baking in the unswapped wiring assumptions.
bool scanBus(TwoWire &bus, const char *name, Imu &node) {
  Serial.print("# SWAP_SCAN_START bus="); Serial.println(name);
  uint8_t count = 0, bhi = 0, bmm = 0, unexpected = 0;
  for (uint8_t addr = 0x08; addr <= 0x77; ++addr) {
    const uint8_t code = wireStatus(bus, addr);
    if (code == 0) {
      ++count;
      Serial.print("# SWAP_SCAN_FOUND bus="); Serial.print(name);
      Serial.print(" address=0x"); if (addr < 16) Serial.print('0');
      Serial.println(addr, HEX);
      if (addr == 0x28 || addr == 0x29) {
        if (bhi) ++unexpected; // no bus may contain two BHI360 devices
        bhi = addr;
      } else if (addr == 0x14 || addr == 0x15) {
        if (bmm) ++unexpected;
        bmm = addr;
      } else {
        ++unexpected;
      }
      if (unexpected >= 3) {
        Serial.println("# STOP_UNEXPECTED_DEVICE_OR_FALSE_ACK do not boot");
        return false;
      }
    } else if (code != 2 && code != 3) {
      Serial.print("# STOP_WIRE_ERROR bus="); Serial.print(name);
      Serial.print(" code="); Serial.println(code);
      return false;
    }
  }
  const bool ok = count == 2 && unexpected == 0 && bhi && bmm;
  if (ok) { node.bhiAddr = bhi; node.bmmAddr = bmm; }
  Serial.print("# SWAP_SCAN_END bus="); Serial.print(name);
  Serial.print(" role="); Serial.print(node.role);
  Serial.print(" count="); Serial.print(count);
  Serial.print(" pass="); Serial.println(ok ? 1 : 0);
  return ok;
}
void status() {
  Serial.print("# SWAP_STATUS two_buses_initialized=");
  Serial.print(busesInitialized ? 1 : 0);
  Serial.println(" pressure=DISCONNECTED tof=DISCONNECTED");
}
void help() {
#ifdef KEVIN_CHEST_FIRST_BOOT
  Serial.println("# KEVIN IMU A-B SWAP CHEST-FIRST DIAGNOSTIC v0.2; NOT FOR ORIGINAL LAYOUT");
  Serial.println("# EXPERIMENT: reverse boot order only; physical HEAD A1, CHEST B2");
#else
  Serial.println("# KEVIN IMU A-B SWAP DIAGNOSTIC v0.1; NOT FOR ORIGINAL LAYOUT");
#endif
  Serial.println("# PHYSICAL HEAD BOARD -> A1, PHYSICAL CHEST BOARD -> B2");
  Serial.println("# B1 ToF DISCONNECTED; Backbone pressure DISCONNECTED; A2 damaged make safe");
  Serial.println("# c=initialize two buses; i twice=discover two addresses per bus");
  Serial.println("# s=verify both BHI360+BMM350 identities; m=boot ONCE; d=read diagnostics; g=stream XYZ");
  Serial.println("# Do not use the firmware when modules have not been physically swapped.");
}
bool linesReleased(uint8_t sda, uint8_t scl, const char *name) {
  pinMode(sda, INPUT);
  pinMode(scl, INPUT);
  delay(1);
  if (digitalRead(sda) && digitalRead(scl)) return true;
  Serial.print("# STOP idle_line_low bus=");
  Serial.println(name);
  return false;
}

bool muxIsC(uint8_t index) {
  const auto &desc = g_APinDescription[index];
  const auto &port = PORT->Group[desc.ulPort];
  const uint8_t pin = desc.ulPin;
  const uint8_t shift = (pin & 1) ? 4 : 0;
  return port.PINCFG[pin].bit.PMUXEN &&
         ((port.PMUX[pin / 2].reg >> shift) & 0x0F) == PIO_SERCOM;
}

bool startBus(TwoWire &bus, uint8_t sda, uint8_t scl) {
  bus.begin();
  // begin() selects each Feather pin's default peripheral. Override it afterwards.
  if (pinPeripheral(sda, PIO_SERCOM) != 0 || pinPeripheral(scl, PIO_SERCOM) != 0)
    return false;
  bus.setClock(100000);
  return muxIsC(sda) && muxIsC(scl);
}

void selectStage(char c) {
  if (busesInitialized) {
    Serial.println("# Stage already selected. Power off before changing the wiring.");
    return;
  }
  if (c != 'c') {
    Serial.println("# ONLY_TWO_BUS_MODE send c"); return;
  }
  if (!linesReleased(kBusASda, kBusAScl, "A1") ||
      !linesReleased(kTofSda, kTofScl, "B1+B2")) {
    Serial.println("# STOP_IDLE_LINE_LOW power down and inspect");
    while (true) delay(1000);
  }
  if (!startBus(busA, kBusASda, kBusAScl) ||
      !startBus(tofBus, kTofSda, kTofScl)) {
    Serial.println("# STOP PINMUX_MISMATCH");
    while (true) delay(1000);
  }
  // Deliberately never begin Wire/SERCOM3: Backbone pressure is disconnected.
  busesInitialized = true;
  delay(200);
  status(); // address-only; no ADC/IMU/ToF configuration
}
void startAcquisition() {
  if (acquisitionStarted) return;
  if (!busesInitialized || goodScans < 2 || !idsVerified) {
    Serial.println("# ACQUIRE_BLOCKED need c, two clean two-bus scans and s");
    return;
  }
  // This bench variant emits raw accelerometer samples from whichever IMU
  // actually booted. No ToF or pressure transfers are performed.
  acquisitionStarted = true;
  streaming = true;
  Serial.println("# SWAP_ACQUIRE_START pressure=DISABLED tof=DISABLED");
  Serial.print("# IMU_STATUS physical_head_on_A1_ready=");
  Serial.print(head.ready ? 1 : 0);
  Serial.print(" physical_chest_on_B2_ready=");
  Serial.println(chest.ready ? 1 : 0);
}
} // namespace

void SERCOM1_Handler() { busA.onService(); }
void SERCOM2_Handler() { tofBus.onService(); }

void setup() {
  Serial.begin(115200);
  const uint32_t started = millis();
  while (!Serial && millis() - started < 4000) delay(10);
  help();
  if (!pinIs(kBusASda, PORTA, 16) || !pinIs(kBusAScl, PORTA, 17) ||
      !pinIs(kTofSda, PORTA, 12) || !pinIs(kTofScl, PORTA, 13)) {
    Serial.println("# STOP PINMAP_MISMATCH");
    while (true) delay(1000);
  }
}

void loop() {
  const char c = readBenchCommand();
  if (c == 'c') selectStage(c);
  else if (c == 'h' || c == '?') help();
  else if (c && !busesInitialized) Serial.println("# Select c first");
  else if (c == 's') { status(); checkIds(); }
  else if (c == 'm') startBothImus();
  else if (c == 'd') {
    if (busesInitialized) {
      dumpImuBootRegisters(head);
      dumpImuBootRegisters(chest);
    } else Serial.println("# DIAG_BLOCKED initialize with c first");
  }
  else if (c == 'i') {
    if (busesInitialized) {
      const bool okA = scanBus(busA, "A1", head);
      const bool okB = scanBus(tofBus, "B2", chest);
      goodScans = okA && okB ? (goodScans < 3 ? goodScans + 1 : 3) : 0;
      idsVerified = false;
      Serial.print("# SWAP_SCAN_OK consecutive="); Serial.println(goodScans);
    } else Serial.println("# SELECT_BOTH_BUSES_FIRST c");
  } else if (c == 'g') startAcquisition();
  else if (c == 'p' && acquisitionStarted) {
    streaming = !streaming;
    Serial.println(streaming ? "# STREAM_RUNNING" : "# STREAM_PAUSED");
  }
  // Deliberately do not poll disconnected pressure/ToF modules.
  serviceImu(head, millis());
  serviceImu(chest, millis());
  delay(5);
}
