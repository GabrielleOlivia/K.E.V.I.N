// K.E.V.I.N. manual BHI360 bench diagnostic. A1/SERCOM1 and B2/SERCOM2.
// In the upload audit, 'a' operates A1 alone; 'c' uses the swapped dual layout.
// Only address scans, IMU registers, and the explicitly armed RAM upload use I2C.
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
constexpr uint8_t kBusBSda = 28; // PA12 SERCOM2
constexpr uint8_t kBusBScl = 39; // PA13 SERCOM2
constexpr uint8_t kReadLimit = 32;   // Bosch virtual-sensor presence array
constexpr uint8_t kWriteLimit = 28;  // conservative small packets
constexpr uint8_t kBhiChipRegister = 0x2B;
constexpr uint8_t kBhiChipExpected = 0x7A;
constexpr uint8_t kBmmChipRegister = 0x00;
constexpr uint8_t kBmmChipExpected = 0x33;

TwoWire busA(&sercom1, kBusASda, kBusAScl);
TwoWire busB(&sercom2, kBusBSda, kBusBScl);
// No pressure/ToF driver or transfer in this diagnostic build.
constexpr uint32_t kChunk = 24;
constexpr uint32_t kImageSize = sizeof(bhi360_firmware_image);
static_assert(kImageSize == 82648 && kImageSize % 4 == 0 && kImageSize / 4 <= 0xffff,
              "Unexpected Bosch image size or alignment");
static_assert(kChunk % 4 == 0 && kChunk + BHI360_COMMAND_HEADER_LEN <= kWriteLimit,
              "First partial upload must fit one callback");

bool busesInitialized = false;
bool isolated = false;
bool acquisitionStarted = false;
bool streaming = false;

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
  bool ioFailed = false; // first Bosch callback error is terminal for this attempt
  bool hasScan = false;
  Imu(TwoWire &wire, uint8_t bhi, uint8_t bmm, const char *name)
      : bus(wire), bhiAddr(bhi), bmmAddr(bmm), role(name) {}
};
// Addresses below are placeholders; the scan discovers actual bus addresses.
Imu slotA(busA, 0x28, 0x14, "head");
Imu slotB(busB, 0x29, 0x15, "chest");
uint8_t goodScans = 0;
bool idsVerified = false;
bool imuBootAttempted = false; // no retry without reset

Sercom *peripheral(TwoWire &bus) { return &bus == &busA ? SERCOM1 : SERCOM2; }

constexpr uint16_t kBusTimeouts = SERCOM_I2CM_STATUS_LOWTOUT |
    SERCOM_I2CM_STATUS_MEXTTOUT | SERCOM_I2CM_STATUS_SEXTTOUT;
constexpr uint16_t kBusFaults = kBusTimeouts | SERCOM_I2CM_STATUS_ARBLOST | SERCOM_I2CM_STATUS_BUSERR;

const char *wireFailure(uint8_t code, uint16_t status) {
  if (status & kBusTimeouts) return "sercom_timeout_flag";
  if (status & SERCOM_I2CM_STATUS_ARBLOST) return "arbitration_lost_flag";
  if (status & SERCOM_I2CM_STATUS_BUSERR) return "bus_error_flag";
  if (status & SERCOM_I2CM_STATUS_RXNACK) {
    if (code == 2) return "address_nack_flag";
    if (code == 3) return "data_nack_flag";
  }
  if (code == 2) return "address_or_bus_state";
  if (code == 3) return "data_nack_or_bus_error";
  return "other_wire_error";
}

void logIo(const Imu &node, uint8_t address, uint8_t reg, const char *phase,
           const char *reason, size_t expected, size_t actual, int wireCode,
           uint16_t hwStatus, uint8_t flags) {
  Serial.print("# IMU_IO_FAIL role="); Serial.print(node.role);
  Serial.print(" bus="); Serial.print(&node.bus == &busA ? "A" : "B");
  Serial.print(" addr=0x"); Serial.print(address, HEX);
  Serial.print(" reg=0x"); Serial.print(reg, HEX);
  Serial.print(" phase="); Serial.print(phase);
  Serial.print(" reason="); Serial.print(reason);
  Serial.print(" expected="); Serial.print(expected);
  Serial.print(" local_count="); Serial.print(actual);
  Serial.print(" wire_status="); if (wireCode < 0) Serial.print("NA"); else Serial.print(wireCode);
  Serial.print(" sercom_status=0x"); Serial.print(hwStatus, HEX);
  Serial.print(" intflag=0x"); Serial.println(flags, HEX);
}

bool readRegister(const Imu &node, uint8_t address, uint8_t reg, uint8_t *data, uint8_t length) {
  if (!data || !length || length > kReadLimit) return false;
  TwoWire &bus = node.bus;
  auto &hw = peripheral(bus)->I2CM;
  bus.beginTransmission(address);
  if (bus.write(reg) != 1) {
    logIo(node, address, reg, "read_pointer", "local_buffer", 1, 0, -1, hw.STATUS.reg, hw.INTFLAG.reg);
    return false; // beginTransmission clears this unsent queue on the next access
  }
  const uint8_t code = bus.endTransmission(false);
  if (code) {
    const uint16_t status = hw.STATUS.reg;
    logIo(node, address, reg, "read_pointer", wireFailure(code, status), 1, 1, code, status, hw.INTFLAG.reg);
    return false;
  }
  const size_t count = bus.requestFrom(address, length, true);
  if (count != length) {
    logIo(node, address, reg, "read", "short_read", length, count, -1, hw.STATUS.reg, hw.INTFLAG.reg);
    while (bus.available()) (void)bus.read();
    return false;
  }
  for (uint8_t i = 0; i < length; ++i) {
    const int value = bus.read();
    if (value < 0) {
      logIo(node, address, reg, "read", "rx_underflow", length, i, -1, hw.STATUS.reg, hw.INTFLAG.reg);
      return false;
    }
    data[i] = static_cast<uint8_t>(value);
  }
  return true;
}

bool identity(const Imu &node) {
  uint8_t bhi = 0, bmm[3] = {};
  const bool bhiOK = readRegister(node, node.bhiAddr, kBhiChipRegister, &bhi, 1);
  // A BMM350 I2C read includes two leading dummy bytes.
  const bool bmmOK = readRegister(node, node.bmmAddr, kBmmChipRegister, bmm, 3);
  const bool good = bhiOK && bmmOK && bhi == kBhiChipExpected && bmm[2] == kBmmChipExpected;
  Serial.print("# IMU_ID role="); Serial.print(node.role);
  Serial.print(" bhi="); if (bhiOK) Serial.print(bhi, HEX); else Serial.print("read_error");
  Serial.print(" bmm="); if (bmmOK) Serial.print(bmm[2], HEX); else Serial.print("read_error");
  Serial.print(" valid="); Serial.println(good ? 1 : 0);
  return good;
}

void checkIds() {
  if (goodScans < 2) { Serial.println("# ID_BLOCKED need two matching scans"); return; }
  const bool aOK = identity(slotA);
  const bool bOK = isolated || identity(slotB);
  idsVerified = aOK && bOK;
  Serial.println(idsVerified ? "# IMU_IDS_OK" : "# IMU_IDS_FAILED");
}

int8_t busRead(uint8_t reg, uint8_t *data, uint32_t length, void *context) {
  Imu *node = static_cast<Imu *>(context);
  if (!node || node->ioFailed) return -1;
  if (!data || !length || length > kReadLimit) {
    Serial.print("# IMU_IO_REJECT read_len="); Serial.println(length);
    node->ioFailed = true;
    return -1;
  }
  if (readRegister(*node, node->bhiAddr, reg, data, static_cast<uint8_t>(length))) return 0;
  node->ioFailed = true;
  return -1;
}

int8_t busWrite(uint8_t reg, const uint8_t *data, uint32_t length, void *context) {
  Imu *node = static_cast<Imu *>(context);
  if (!node || node->ioFailed) return -1;
  if (!data || !length || length > kWriteLimit) {
    Serial.print("# IMU_IO_REJECT write_len="); Serial.println(length);
    node->ioFailed = true;
    return -1;
  }
  TwoWire &bus = node->bus;
  auto &hw = peripheral(bus)->I2CM;
  bus.beginTransmission(node->bhiAddr);
  const size_t prefix = bus.write(reg);
  const size_t queued = prefix == 1 ? bus.write(data, length) : 0;
  if (prefix != 1 || queued != length) {
    logIo(*node, node->bhiAddr, reg, "write_queue", "local_buffer", 1 + length, prefix + queued,
          -1, hw.STATUS.reg, hw.INTFLAG.reg);
    node->ioFailed = true;
    return -1; // endTransmission would transmit the truncated command
  }
  const uint8_t code = bus.endTransmission(true);
  if (code == 0) return 0;
  const uint16_t status = hw.STATUS.reg;
  logIo(*node, node->bhiAddr, reg, "write_transfer", wireFailure(code, status), length, queued,
        code, status, hw.INTFLAG.reg); // queued bytes, not a count of on-wire ACKs
  node->ioFailed = true;
  return -1;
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
  if (!streaming || now - node->lastPrint < 100) return; // about 10 updates/s per IMU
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

void printHexField(const char *label, bool valid, uint32_t value) {
  Serial.print(label);
  if (valid) { Serial.print("0x"); Serial.print(value, HEX); }
  else Serial.print("read_error");
}

// These reads bypass the SDK I/O latch solely to collect evidence after a fault.
void dumpImuBootRegisters(const Imu &node, const char *phase) {
  uint8_t boot = 0, diag[4] = {};
  const bool bootOK = readRegister(node, node.bhiAddr, BHI360_REG_BOOT_STATUS, &boot, 1);
  bool valid[4];
  for (uint8_t i = 0; i < sizeof(diag); ++i)
    valid[i] = readRegister(node, node.bhiAddr, BHI360_REG_ERROR_VALUE + i, &diag[i], 1);
  Serial.print("# IMU_BOOT_DIAG role="); Serial.print(node.role);
  Serial.print(" phase="); Serial.print(phase);
  printHexField(" boot_status=", bootOK, boot);
  printHexField(" error_value=", valid[0], diag[0]);
  printHexField(" error_aux=", valid[1], diag[1]);
  printHexField(" debug_value=", valid[2], diag[2]);
  printHexField(" debug_state=", valid[3], diag[3]);
  Serial.println();
}

bool bootFault(const Imu &node, const char *stage, int8_t rc) {
  imuError(node, stage, node.ioFailed ? BHI360_E_IO : rc);
  dumpImuBootRegisters(node, stage);
  return false;
}

bool preflight(Imu &node) {
  uint8_t chip = 0, product = 0, revision = 0, error = 0, boot = 0;
  uint16_t rom = 0;
  int8_t rc = bhi360_get_chip_id(&chip, &node.dev);
  if (rc == BHI360_OK) rc = bhi360_get_product_id(&product, &node.dev);
  if (rc == BHI360_OK) rc = bhi360_get_revision_id(&revision, &node.dev);
  if (rc == BHI360_OK) rc = bhi360_get_rom_version(&rom, &node.dev);
  if (rc == BHI360_OK) rc = bhi360_get_boot_status(&boot, &node.dev);
  if (rc == BHI360_OK) rc = bhi360_get_error_value(&error, &node.dev);
  if (rc != BHI360_OK) return bootFault(node, "pre_reset_read", rc);

  Serial.print("# IMU_ROM role="); Serial.print(node.role);
  printHexField(" chip=", true, chip); printHexField(" product=", true, product);
  printHexField(" revision=", true, revision); printHexField(" rom=", true, rom);
  printHexField(" boot_before_reset=", true, boot); printHexField(" error_before_reset=", true, error);
  Serial.println();
  if (chip != BHI360_CHIP_ID || product != BHI360_PRODUCT_ID ||
      (revision != 2 && revision != 3) || rom != 5166)
    return bootFault(node, "unqualified_rom", BHI360_E_INVALID_DATA); // Bosch table 14
  if (error || (boot & BHI360_BST_HOST_FW_VERIFY_ERROR))
    return bootFault(node, "preexisting_device_error", BHI360_E_INVALID_DATA);
  if (!(boot & BHI360_BST_HOST_INTERFACE_READY))
    return bootFault(node, "pre_reset_host_not_ready", BHI360_E_INVALID_DATA);
  return true;
}

bool verifyImage(Imu &node) {
  // The partial API sends bytes only. Bosch section 8.2.1 requires this gate
  // before command 0x0003. Use the same polling budget as Bosch's full uploader.
  const uint8_t readyDone = BHI360_BST_HOST_INTERFACE_READY | BHI360_BST_HOST_FW_VERIFY_DONE;
  for (uint16_t i = 0; i < BHI360_BST_CHECK_RETRY; ++i) {
    delay(50);
    uint8_t status = 0, error = 0;
    int8_t rc = bhi360_get_boot_status(&status, &node.dev);
    if (rc == BHI360_OK) rc = bhi360_get_error_value(&error, &node.dev);
    if (rc != BHI360_OK) return bootFault(node, "verify_io", rc);
    if (error || (status & BHI360_BST_HOST_FW_VERIFY_ERROR)) {
      Serial.print("# IMU_VERIFY_REJECT role="); Serial.print(node.role);
      printHexField(" boot_status=", true, status); printHexField(" error_value=", true, error);
      Serial.println();
      return bootFault(node, "verify_rejected", BHI360_E_INVALID_DATA);
    }
    if ((status & readyDone) == readyDone) {
      Serial.print("# IMU_VERIFIED role="); Serial.println(node.role);
      return true;
    }
  }
  return bootFault(node, "verify_timeout", BHI360_E_TIMEOUT);
}

bool readyForUpload(uint8_t boot) {
  const uint8_t mask = BHI360_BST_HOST_INTERFACE_READY | BHI360_BST_HOST_FW_VERIFY_DONE |
                       BHI360_BST_HOST_FW_VERIFY_ERROR;
  return (boot & mask) == BHI360_BST_HOST_INTERFACE_READY;
}

bool bootImu(Imu &node) {
  int8_t rc = bhi360_init(BHI360_I2C_INTERFACE, busRead, busWrite,
                          boschDelay, kWriteLimit, &node, &node.dev);
  if (rc != BHI360_OK) return bootFault(node, "init", rc);
  if (!preflight(node)) return false;
  rc = bhi360_soft_reset(&node.dev); // SDK polls HOST_INTERFACE_READY internally
  if (rc != BHI360_OK || node.ioFailed) return bootFault(node, "reset", rc);
  delay(100); // retain the baseline settling time for the fixture comparison
  uint8_t boot = 0, error = 0;
  rc = bhi360_get_boot_status(&boot, &node.dev);
  if (rc == BHI360_OK) rc = bhi360_get_error_value(&error, &node.dev);
  if (rc != BHI360_OK) return bootFault(node, "post_reset_read", rc);
  if (error || !readyForUpload(boot))
    return bootFault(node, "post_reset_state", BHI360_E_INVALID_DATA);
  rc = bhi360_set_host_interrupt_ctrl(
      BHI360_ICTL_DISABLE_STATUS_FIFO | BHI360_ICTL_DISABLE_DEBUG, &node.dev);
  if (rc != BHI360_OK) return bootFault(node, "interrupt_config", rc);
  // The SDK already saw host-ready after reset. Check it again after configuring
  // interrupts, immediately before sending the first command to channel 0.
  rc = bhi360_get_boot_status(&boot, &node.dev);
  if (rc != BHI360_OK) return bootFault(node, "pre_upload_read", rc);
  if (!readyForUpload(boot))
    return bootFault(node, "pre_upload_state", BHI360_E_INVALID_DATA);

  Serial.print("# IMU_UPLOAD_START role="); Serial.print(node.role);
  Serial.print(" bytes="); Serial.println(kImageSize);
  for (uint32_t pos = 0; pos < kImageSize; pos += kChunk) {
    const uint32_t count = kImageSize - pos < kChunk ? kImageSize - pos : kChunk;
    rc = bhi360_upload_firmware_to_ram_partly(
        &bhi360_firmware_image[pos], kImageSize, pos, count, &node.dev);
    if (rc != BHI360_OK) {
      Serial.print("# IMU_UPLOAD_STOP role="); Serial.print(node.role);
      Serial.print(" prior_complete_image_bytes="); Serial.print(pos);
      Serial.print(" attempted_offset="); Serial.print(pos);
      Serial.print(" chunk_bytes="); Serial.println(count);
      return bootFault(node, "firmware_upload", rc);
    }
    if (pos % 12288 == 0) {
      Serial.print("# IMU_UPLOAD role="); Serial.print(node.role);
      Serial.print(" complete_image_bytes="); Serial.println(pos + count);
    }
  }
  Serial.print("# IMU_TRANSFER_COMPLETE role="); Serial.print(node.role);
  Serial.print(" image_bytes="); Serial.println(kImageSize);
  // Sample the DMA channel CRC before 0x0003 changes the command stream.
  // This is a comparator between complete transfers, not the image-header CRC.
  uint8_t crc[4] = {};
  rc = bhi360_get_regs(BHI360_REG_CRC_0, crc, sizeof(crc), &node.dev);
  if (rc != BHI360_OK) return bootFault(node, "channel_crc_io", rc);
  Serial.print("# IMU_CHANNEL_CRC role="); Serial.print(node.role);
  printHexField(" raw=", true, BHI360_LE2U32(crc));
  Serial.println();
  if (!verifyImage(node)) return false;
  rc = bhi360_boot_from_ram(&node.dev); // sends 0x0003, then checks post-boot status
  if (rc != BHI360_OK) return bootFault(node, "boot", rc);
  delay(250); // same post-boot delay as the known-good head setup
  uint16_t kernel = 0;
  rc = bhi360_get_kernel_version(&kernel, &node.dev);
  if (rc != BHI360_OK) return bootFault(node, "kernel_read", rc);
  if (!kernel) return bootFault(node, "kernel_zero", BHI360_E_INVALID_DATA);
  Serial.print("# IMU_KERNEL role="); Serial.print(node.role);
  Serial.print(" version="); Serial.println(kernel);
  return true;
}
bool enableImu(Imu &node) {
  int8_t rc = bhi360_register_fifo_parse_callback(
      BHI360_SENSOR_ID_ACC, onAccelerometer, &node, &node.dev);
  if (rc != BHI360_OK) return bootFault(node, "callback", rc);
  rc = bhi360_get_and_process_fifo(node.fifo, sizeof(node.fifo), &node.dev);
  if (rc != BHI360_OK || node.ioFailed) return bootFault(node, "clear_fifo", rc);
  rc = bhi360_update_virtual_sensor_list(&node.dev);
  if (rc != BHI360_OK || node.ioFailed) return bootFault(node, "virtual_sensor_list", rc);
  if (!bhi360_is_sensor_available(BHI360_SENSOR_ID_ACC, &node.dev)) {
    return bootFault(node, "accelerometer_unavailable", BHI360_E_PARAM_NOT_SET);
  }
  bhi360_virtual_sensor_conf_param_conf config = {};
  config.sample_rate = 25.0f;
  config.latency = 0;
  rc = bhi360_virtual_sensor_conf_param_set_cfg(
      BHI360_SENSOR_ID_ACC, &config, &node.dev);
  if (rc != BHI360_OK || node.ioFailed) return bootFault(node, "enable_accelerometer", rc);
  node.ready = true;
  node.lastPoll = millis();
  node.lastSample = millis();
  node.lastWarn = millis();
  node.lastPrint = 0;
  Serial.print("# IMU_READY role="); Serial.println(node.role);
  return true;
}
void finishBoot(Imu &node, bool booted) {
  if (booted) (void)enableImu(node);
  Serial.print("# IMU_BOOT_RESULT role="); Serial.print(node.role);
  Serial.print(" ready="); Serial.println(node.ready ? 1 : 0);
}

void startImus() {
  if (imuBootAttempted) {
    Serial.println("# IMU_BOOT_RETRY_BLOCKED"); return;
  }
  if (!busesInitialized || goodScans < 2 || !idsVerified) {
    Serial.println("# IMU_START_BLOCKED need mode, two matching scans, valid IDs"); return;
  }
  imuBootAttempted = true; // set before the first reset or command write
  if (isolated) {
    Serial.println("# IMU_BOOT_ORDER isolated_A1_only");
    finishBoot(slotA, bootImu(slotA));
    return;
  }
  Serial.println("# IMU_BOOT_ORDER chest_first_then_head");
  const bool chestBooted = bootImu(slotB);
  const bool headBooted = bootImu(slotA);
  finishBoot(slotA, headBooted);
  finishBoot(slotB, chestBooted);
  if (slotA.ready && slotB.ready) Serial.println("# DUAL_IMU_READY");
  else Serial.println("# IMU_PARTIAL_FAILURE check per-board results");
}
void serviceImu(Imu &node, uint32_t now) {
  if (!node.ready || now - node.lastPoll < 45) return;
  node.lastPoll = now;
  const int8_t rc = bhi360_get_and_process_fifo(node.fifo, sizeof(node.fifo), &node.dev);
  if (rc != BHI360_OK || node.ioFailed) {
    imuError(node, "read_fifo", node.ioFailed ? BHI360_E_IO : rc);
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
bool scanBus(TwoWire &bus, const char *name, Imu &node, bool &changed) {
  Serial.print("# IMU_SCAN_START bus="); Serial.println(name);
  uint8_t count = 0, bhi = 0, bmm = 0, unexpected = 0;
  for (uint8_t addr = 0x08; addr <= 0x77; ++addr) {
    const uint8_t code = wireStatus(bus, addr);
    if (code == 0) {
      ++count;
      Serial.print("# IMU_SCAN_FOUND bus="); Serial.print(name);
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
    } else if (code != 2 || (peripheral(bus)->I2CM.STATUS.reg & kBusFaults)) {
      // An empty address probe has no data phase. Only a normal address miss is expected.
      const auto &hw = peripheral(bus)->I2CM;
      const uint16_t status = hw.STATUS.reg;
      Serial.print("# STOP_WIRE_ERROR bus="); Serial.print(name);
      Serial.print(" addr=0x"); Serial.print(addr, HEX);
      Serial.print(" code="); Serial.print(code);
      Serial.print(" reason="); Serial.print(wireFailure(code, status));
      printHexField(" sercom_status=", true, status); Serial.println();
      return false;
    }
  }
  const bool ok = count == 2 && unexpected == 0 && bhi && bmm;
  if (ok) {
    if (node.hasScan && (bhi != node.bhiAddr || bmm != node.bmmAddr)) {
      changed = true;
      Serial.println("# IMU_SCAN_PAIR_CHANGED");
    }
    node.bhiAddr = bhi; node.bmmAddr = bmm; node.hasScan = true;
  }
  Serial.print("# IMU_SCAN_END bus="); Serial.print(name);
  Serial.print(" role="); Serial.print(node.role);
  Serial.print(" count="); Serial.print(count);
  Serial.print(" pass="); Serial.println(ok ? 1 : 0);
  return ok;
}
void status() {
  Serial.print("# IMU_FIXTURE mode="); Serial.print(isolated ? "A1_only" : "head_A1_chest_B2");
  Serial.println(" clock_hz=100000 pressure_driver=off tof_driver=off");
}
void help() {
  Serial.println("# KEVIN BHI360 VERIFIED UPLOAD AUDIT v1");
  Serial.println("# a=single board on A1 only, c=physical head A1 + chest B2");
  Serial.println("# Disconnect pressure, ToF and Backbone with all power removed.");
  Serial.println("# i twice=matching scans, s=IDs, m=one RAM load, d=read diagnostics, g=stream, p=pause");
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
  isolated = c == 'a';
  if (!linesReleased(kBusASda, kBusAScl, "A") ||
      (!isolated && !linesReleased(kBusBSda, kBusBScl, "B"))) {
    Serial.println("# STOP_IDLE_LINE_LOW power down and inspect");
    while (true) delay(1000);
  }
  if (!startBus(busA, kBusASda, kBusAScl) ||
      (!isolated && !startBus(busB, kBusBSda, kBusBScl))) {
    Serial.println("# STOP PINMUX_MISMATCH");
    while (true) delay(1000);
  }
  if (isolated) slotA.role = "isolated";
  busesInitialized = true;
  delay(200);
  status();
}
void startAcquisition() {
  if (acquisitionStarted) return;
  if (!imuBootAttempted || !(slotA.ready || slotB.ready)) {
    Serial.println("# ACQUIRE_BLOCKED no ready IMU"); return;
  }
  acquisitionStarted = streaming = true;
  Serial.println("# IMU_ACQUIRE_START pressure=DISABLED tof=DISABLED");
}
} // namespace

void SERCOM1_Handler() { busA.onService(); }
void SERCOM2_Handler() { busB.onService(); }

void setup() {
  Serial.begin(115200);
  const uint32_t started = millis();
  while (!Serial && millis() - started < 4000) delay(10);
  help();
  if (!pinIs(kBusASda, PORTA, 16) || !pinIs(kBusAScl, PORTA, 17) ||
      !pinIs(kBusBSda, PORTA, 12) || !pinIs(kBusBScl, PORTA, 13)) {
    Serial.println("# STOP PINMAP_MISMATCH");
    while (true) delay(1000);
  }
}

void loop() {
  const char c = readBenchCommand();
  if (c == 'a' || c == 'c') selectStage(c);
  else if (c == 'h' || c == '?') help();
  else if (c && !busesInitialized) Serial.println("# Select the physical fixture first");
  else if ((c == 's' || c == 'i') && imuBootAttempted) Serial.println("# PREFLIGHT_LOCKED");
  else if (c == 's') checkIds();
  else if (c == 'm') startImus();
  else if (c == 'd') {
    if (!idsVerified) Serial.println("# DIAG_BLOCKED verify IDs first");
    else {
      dumpImuBootRegisters(slotA, "manual");
      if (!isolated) dumpImuBootRegisters(slotB, "manual");
    }
  } else if (c == 'i') {
    bool changed = false;
    const bool okA = scanBus(busA, "A1", slotA, changed);
    const bool okB = isolated || scanBus(busB, "B2", slotB, changed);
    if (!okA || !okB) goodScans = 0;
    else if (changed) goodScans = 1;
    else if (goodScans < 2) ++goodScans;
    idsVerified = false;
    Serial.print("# IMU_SCAN_OK consecutive="); Serial.println(goodScans);
  } else if (c == 'g') startAcquisition();
  else if (c == 'p' && acquisitionStarted) {
    streaming = !streaming;
    Serial.println(streaming ? "# STREAM_RUNNING" : "# STREAM_PAUSED");
  }
  serviceImu(slotA, millis());
  if (!isolated) serviceImu(slotB, millis());
  delay(5);
}
