// Exercise the actual sketch, real Bosch C objects and checked firmware array.
// Only Wire, the serial port, GPIO and the clock are simulated.
#include <algorithm>
#include <cassert>
#include <iostream>
#include "../../src/main_imu_audit.cpp"

HostSerial Serial;
uint32_t clockMs;
Pin g_APinDescription[PINS_COUNT] = {};
HostPort hostPort;
HostPort *PORT = &hostPort;
Sercom sercom1 = {}, sercom2 = {};

uint8_t TwoWire::endTransmission(bool) {
  ++transactions;
  if (address != bhi && address != bmm) return 2;
  if (tx.empty()) return 0;
  reg = tx.front();
  if (tx.size() == 1) return 0;
  assert(address == bhi);
  if (reg == BHI360_REG_RESET_REQ) { ++resets; return 0; }
  if (reg == BHI360_REG_HOST_INTERRUPT_CTRL) { interruptConfigured = true; return 0; }
  assert(reg == BHI360_REG_CHAN_CMD);
  if (tx.size() == 5 && tx[1] == 3 && tx[2] == 0) {
    ++boots;
    verifiedBeforeBoot = verifyPolls >= 3 && !error && !verifyFlag && !neverVerifies;
  } else if (boots) {
    const uint16_t cmd = tx[1] | (tx[2] << 8);
    if (cmd & BHI360_PARAM_READ_MASK) parameter = cmd & ~BHI360_PARAM_READ_MASK;
    else assert(cmd == BHI360_CMD_CONFIG_SENSOR);
  } else {
    if (++uploadWrites == badWrite) { error = 0x44; return writeStatus; }
    channel.insert(channel.end(), tx.begin() + 1, tx.end());
    frameSizes.push_back(tx.size() - 1);
  }
  return 0;
}

uint8_t TwoWire::requestFrom(uint8_t addr, size_t n, bool) {
  rx.assign(n, 0);
  if (reg == shortReg) { rx.clear(); return 0; }
  if (addr == bmm) {
    assert(reg == 0 && n == 3);
    rx[2] = 0x33;
  } else if (reg == BHI360_REG_BOOT_STATUS) {
    if (failResetRead && resets) { failResetRead = false; rx.clear(); return 0; }
    if (failVerifyRead && channel.size() == kImageSize + 4) { rx.clear(); return 0; }
    rx[0] = 0x18;
    if (dropReadyAfterConfig && interruptConfigured) rx[0] = 0;
    if (channel.size() == kImageSize + 4 && ++verifyPolls >= 3) {
      if (badCrc) error = 0x11;
      else if (verifyFlag) rx[0] = 0x78; // done + error: error wins
      else if (!neverVerifies) rx[0] = 0x38;
    }
    if (boots && postBootTimeout) rx[0] = 0;
  } else if (reg == BHI360_REG_CHIP_ID) rx[0] = wrongId ? 0 : 0x7a;
  else if (reg == BHI360_REG_PRODUCT_ID) rx[0] = 0x89;
  else if (reg == BHI360_REG_REVISION_ID) rx[0] = revision;
  else if (reg == BHI360_REG_ROM_VERSION_0) { rx[0] = 0x2e; rx[1] = 0x14; }
  else if (reg == BHI360_REG_KERNEL_VERSION_0) { rx[0] = 0x4c; rx[1] = 9; }
  else if (reg == BHI360_REG_ERROR_VALUE) rx[0] = error;
  else if (reg == BHI360_REG_INT_STATUS) {
    if (parameter) rx[0] = BHI360_IST_MASK_STATUS;
    if (accelPending) rx[0] |= BHI360_IST_FIFO_NW_DRDY;
  } else if (reg == BHI360_REG_CHAN_FIFO_NW && accelPending) {
    if (n == 2) {
      rx[0] = 7; // FIFO length, in bytes
    } else {
      assert(n == 7);
      rx = {BHI360_SENSOR_ID_ACC, 0x00, 0x01, 0xFE, 0xFF, 0x00, 0x08};
      accelPending = false;
    }
  }
  else if (reg == BHI360_REG_CHAN_STATUS) {
    if (n == 4) {
      rx[0] = parameter & 0xff; rx[1] = parameter >> 8;
      rx[2] = parameter == 0x11f ? 32 : 28;
    } else {
      if (parameter == 0x11f) rx[0] = 1 << BHI360_SENSOR_ID_ACC;
      else { assert(parameter == 0x304); rx[20] = 7; }
      parameter = 0;
    }
  }
  return n;
}

void command(char key) { Serial.input = std::string(1, key) + '\n'; loop(); }
bool logged(const char *msg) { return Serial.log.str().find(msg) != std::string::npos; }

int main(int argc, char **argv) {
  assert(argc == 2);
  const std::string mode = argv[1];
  assert(std::string(wireFailure(2, SERCOM_I2CM_STATUS_RXNACK)) == "address_nack_flag");
  assert(std::string(wireFailure(3, SERCOM_I2CM_STATUS_RXNACK)) == "data_nack_flag");
  assert(std::string(wireFailure(3, SERCOM_I2CM_STATUS_BUSERR)) == "bus_error_flag");
  assert(std::string(wireFailure(3, SERCOM_I2CM_STATUS_LOWTOUT)) == "sercom_timeout_flag");
  g_APinDescription[11].ulPin = 16; g_APinDescription[13].ulPin = 17;
  g_APinDescription[28].ulPin = 12; g_APinDescription[39].ulPin = 13;
  busB.bhi = 0x29; busB.bmm = 0x15;
  setup();
  const bool dual = mode == "peer";
  command(dual ? 'c' : 'a');
  command('s'); command('m');
  assert(!imuBootAttempted && !busA.resets);
  command('i');
  if (mode == "changed_scan") { busA.bhi = 0x29; busA.bmm = 0x15; }
  command('i');
  if (mode == "changed_scan") {
    assert(goodScans == 1); command('s'); command('m'); assert(!imuBootAttempted);
    command('i');
  }
  if (mode == "wrong_id") busA.wrongId = true;
  command('s');
  if (mode == "peer") busB.badWrite = 2;
  if (mode == "wire2" || mode == "wire3") {
    busA.badWrite = 2;
    busA.writeStatus = mode == "wire2" ? 2 : 3;
  }
  if (mode == "local_queue") busA.localLimit = 9;
  if (mode == "existing") busA.error = 0x44;
  if (mode == "unqualified") busA.revision = 8;
  if (mode == "bad_crc") busA.badCrc = true;
  if (mode == "verify_bit") busA.verifyFlag = true;
  if (mode == "verify_timeout") busA.neverVerifies = true;
  if (mode == "short_read") busA.shortReg = BHI360_REG_CRC_0;
  if (mode == "verify_io") busA.failVerifyRead = true;
  if (mode == "boot_timeout") busA.postBootTimeout = true;
  if (mode == "reset_io") busA.failResetRead = true;
  if (mode == "config_ready_lost") busA.dropReadyAfterConfig = true;
  if (mode == "last_nack") busA.badWrite = 3444;
  command('m');
  if (!dual) assert(busB.begins == 0 && busB.transactions == 0);
  if (mode == "wrong_id") { assert(!imuBootAttempted && !busA.resets); return 0; }
  assert(imuBootAttempted);
  if (mode == "wire2" || mode == "wire3") {
    assert(busA.uploadWrites == 2 && busA.channel.size() == 28 && busA.boots == 0);
    assert(logged("prior_complete_image_bytes=24 attempted_offset=24"));
    assert(logged(mode == "wire2" ? "address_or_bus_state" : "data_nack_or_bus_error"));
  } else if (mode == "last_nack") {
    assert(!busA.boots && busA.uploadWrites == 3444);
    assert(logged("prior_complete_image_bytes=82632 attempted_offset=82632 chunk_bytes=16"));
  } else if (mode == "local_queue") {
    assert(busA.uploadWrites == 0 && logged("local_buffer") && !busA.boots);
  } else if (mode == "existing" || mode == "unqualified") {
    assert(!busA.resets && !busA.uploadWrites && !busA.boots);
    assert(logged(mode == "existing" ? "preexisting_device_error" : "unqualified_rom"));
  } else if (mode == "reset_io" || mode == "config_ready_lost") {
    assert(busA.resets == 1 && !busA.uploadWrites && !busA.boots);
    assert(logged(mode == "reset_io" ? "stage=reset code=-3" : "stage=pre_upload_state"));
  } else {
    const std::vector<uint8_t> header = {0x02, 0x00, 0xb6, 0x50};
    assert(busA.channel.size() == kImageSize + 4);
    assert(std::equal(header.begin(), header.end(), busA.channel.begin()));
    assert(std::equal(busA.channel.begin() + 4, busA.channel.end(), bhi360_firmware_image));
    assert(busA.frameSizes.size() == 3444 && busA.frameSizes.front() == 28 && busA.frameSizes.back() == 16);
    assert(std::all_of(busA.frameSizes.begin()+1, busA.frameSizes.end()-1, [](size_t n){ return n == 24; }));
    if (mode == "bad_crc" || mode == "verify_bit") {
      assert(!busA.boots && logged("verify_rejected"));
    } else if (mode == "verify_timeout") {
      assert(!busA.boots && logged("stage=verify_timeout code=-5"));
    } else if (mode == "short_read") {
      assert(!busA.boots && logged("short_read") && logged("stage=channel_crc_io code=-3"));
    } else if (mode == "verify_io") {
      assert(!busA.boots && logged("stage=verify_io code=-3"));
    } else if (mode == "boot_timeout") {
      assert(busA.boots == 1 && busA.verifiedBeforeBoot && logged("stage=boot code=-5"));
    } else {
      assert(busA.boots == 1 && busA.verifiedBeforeBoot && slotA.ready);
      command('g'); assert(streaming);
      busA.accelPending = true;
      delay(150);
      loop();
      assert(!busA.accelPending);
      assert(logged(dual ? "sensor=head,x_raw=256,y_raw=-2,z_raw=2048,valid=1"
                         : "sensor=isolated,x_raw=256,y_raw=-2,z_raw=2048,valid=1"));
      if (dual) {
        assert(!slotB.ready && busB.uploadWrites == 2 && !busB.boots);
        assert(!logged("sensor=chest,"));
      }
    }
  }
  const auto writesA = busA.uploadWrites, writesB = busB.uploadWrites;
  const auto resets = busA.resets + busB.resets, boots = busA.boots + busB.boots;
  command('d'); command('m');
  assert(logged("IMU_BOOT_RETRY_BLOCKED"));
  assert(busA.uploadWrites == writesA && busB.uploadWrites == writesB);
  assert(busA.resets + busB.resets == resets && busA.boots + busB.boots == boots);
}
