# BHI360 upload failure on the replacement chest IMU

**Engineering finding, 8 December 2026.** The observed failure travels with the replacement chest assembly across the two SensorHub ports and both boot orders. There is also a demonstrable host sequencing defect. The partial uploader never waits for verification, and the previous sketch immediately sends Boot RAM. Fixing that sequence makes the full-transfer failure diagnosable. A later boot command cannot cause the earlier channel-write failure in the other runs. A unique physical cause remains open.

The test that best separates these possibilities uses one binary, one cable, A1 and one physical board at a time. Qualify the known-good head first. Then cold-swap only the PCB and run the replacement chest once. [PowerShell and bench procedure](#windows-bench-procedure)

## Evidence and limits

| Evidence | What it establishes |
|---|---|
| Two clean address scans, chip IDs BHI360 `0x7A` and BMM350 `0x33`, and the reported 60/60 short address checks | The addressed devices responded at those times. This exercises very little of the sustained data path, on-board RAM or ROM verifier. |
| Head runs on both A1 and B2, returns kernel 2380 and produces changing XYZ | Positive control for the shared image and for each port in at least one configuration. |
| Replacement chest failed on A1 with pressure removed and on B2 with ToF removed. Chest-first also failed before the head was started | Pressure, the B1 ToF, A1-only routing and the second initialization are unnecessary to reproduce the fault. The PCB, its strap configuration and any harness that traveled with it are still confounded. |
| Chest-first log prints `offset=0`, then an I/O failure and `-3` | The first 24 image bytes went through a successful API call. The capture lacks the offset of the later failure, the Wire return code and the number of bytes the sensor accepted in that packet. The detailed Wire logging was committed afterward. |
| Separate run reaches the boot stage, returns `-5`, later reads `0x18/0x11/0x0B` | Control flow proves all partial calls returned success. The ROM subsequently reported a bad firmware-header CRC. An ACK and the final progress checkpoint cannot certify RAM contents. |
| Other run reads `0x18/0x44/0x0B` after abort | The ROM reported an unhandled interrupt/exception with postmortem available. The capture cannot order the internal exception relative to the write failure. |
| Continuity on the tested paths and 3.3 V DC at the chest module | The meter checks continuity and static supply voltage. Rail dips, ground movement, reset pulses, slow edges and a stuck bus during upload remain unmeasured. |

`0x18` has host-ready set, verify-done clear and verify-error clear. Bits 0–3 are reserved in the cited register layout. A clear error bit together with clear done does not establish verification success. `0x0B` is in the bootloader range. The Error Value register is a separate observation. Table 30 distinguishes header CRC (`0x11`), image CRC (`0x13`), signature failure (`0x14`), expected-version mismatch (`0x10`) and ROM mismatch (`0x1A`). [Bosch datasheet, §8.2.1, §11.1.21 and tables 30–31](https://www.bosch-sensortec.com/media/boschsensortec/downloads/datasheets/bst-bhi360-ds000.pdf) · [SDK error definitions](https://github.com/boschsensortec/BHI360_SensorAPI/blob/d8eb7711d3058634656f54eb12e69ed5fd73d436/source/bhi360_defs.h#L652)

The archived November `status=3`, fourth write, ROM `0x142E`, and 4,300-byte postmortem belong to the **older chest PCB** and an upload with different packet boundaries. The December 7 swap note also records uncertainty about physical pressure wiring for that particular run. Use the December 8 replacement-board captures for the conclusions above. [November capture](../../imu/dual-motion/diagnostics/2026-11-16-chest-crash-v0.8.md) · [December 7 swap](IMU_AB_SWAP_TEST.md#L65) · [December 8 chest-first capture](IMU_CHEST_FIRST_CRC_DIAGNOSTIC_2026-12-08.md#L49) · [Restored-A2 branch record](https://github.com/GabrielleOlivia/K.E.V.I.N/blob/b1ca4bcd9994eac4d1a787da2a797ae3e8c2f9c9/hardware/sensorhub/samd21-pressure-a2-tof-b2/RESTORED_A2_FOUR_SENSORS_2026-12-08.md)

The on-chip verifier can start while bytes are still arriving. An internal exception can therefore precede a host-visible write failure. The first Wire failure and the immediate register snapshot are both needed to interpret the next capture. [Bosch datasheet, §8.2.1](https://www.bosch-sensortec.com/media/boschsensortec/downloads/datasheets/bst-bhi360-ds000.pdf)

## Ranked explanations

1. **A condition specific to the chest assembly or its electrical path.** A connector or cable, local VDD/VDDIO or reset integrity, and SDA/SCL margins can preserve short ID reads while disrupting a long transfer. An internal PCB/component/RAM fault also fits. The swap evidence ranks this group first. It cannot rank an external electrical problem versus failed silicon within this group.
2. **Different board configuration, silicon/ROM revision or image compatibility.** The chip ID alone cannot distinguish these. The two HSDO levels select valid 7-bit addresses. SensorAPI passes the address via the project callback, and the SAMD core supplies the R/W bit. Neither the SDK image nor the upload command changes between `0x28` and `0x29`. A shared address, hardware revision, power or strap implementation across chest boards remains a confounder. Lite is a reasonable accelerometer/gyro control. It does not exercise external BMM350 fusion. A different peripheral layout is more persuasive for a failure after successful verification than for a ROM header CRC. [I²C selection, table 7, and part identification, table 14](https://www.bosch-sensortec.com/media/boschsensortec/downloads/datasheets/bst-bhi360-ds000.pdf) · [Bosch firmware variants](https://github.com/boschsensortec/BHI360_SensorAPI#firmware-upload)
3. **Host handshaking and transport reporting.** The missing verification gate can issue Boot RAM too early or hide the phase in which the sensor stopped. Flushing a short local queue can send a truncated command. Neither has been demonstrated as the cause of the early physical write failure. No recorded failure shows that the 28-byte local buffer limit was exceeded.
4. **Shared bad bytes, global SDK mismatch, one bad SERCOM, or boot order alone.** The working head and controlled swaps argue against these as sole causes. The old installer prevents retrospective identification of the exact host checkout without its `UPSTREAM_COMMIT.txt`. A bad build common to both boards is less likely than a board-dependent interaction.

The supplied `MonitorHW(1).zip` includes the EAGLE SensorHub **1.2.5** schematic. Its MCU nets connect PA16/17 to Sensor1 SDA/SCL and PA12/13 to Sensor0 SDA/SCL. R1/R4 and R5/R6 are 4.7 kΩ pull-ups to 3.3 V respectively. The restored-A2 record identifies the photographed hub as **1.2.2**. The archive has no matching replacement IMU PCB schematic. These observations establish the reference design only. Actual fitted resistors, parallel module pull-ups, decoupling and reset/HSDO wiring still need board-specific evidence. Leave straps as fitted.

## Source audit

Project lines below refer to chest-first commit `d37e0e3`, except the indicated restored branch. The swap sketch is identical to `9262e77` for the older transfer behavior except for the later boot-order and logging changes documented in its history.

| Location | Finding and consequence |
|---|---|
| [Swap sketch, lines 191–209](src/main_imu_swap.cpp#L191) | The SDK binds callbacks and accepts the 28-byte word-aligned transfer limit. Soft reset issues one reset and polls host-ready up to 15 times at 10 ms. The sketch adds 100 ms and checks again before configuring host interrupts. The audit also checks ready immediately after configuration. The SDK reset poll can turn a failed status read into a timeout or supersede it with a later success. The audit latches the first transport failure and reports it as I/O. The old sketch could also print API success (0) on a status or ID mismatch. |
| [Swap sketch, lines 214–234](src/main_imu_swap.cpp#L214) | The pointer to the current slice, total byte count, byte offset and packet length are correct. The partial API uses a nonzero offset to select continuation mode, with no seek or offset field on the wire. The immediate call to Boot RAM skips the datasheet verification gate. The full Bosch uploader does include such a wait. |
| [Swap sketch, lines 109–136](src/main_imu_swap.cpp#L109) | The latest source checks both `Wire.write` counts and the return from `endTransmission`. On a short queue it calls `endTransmission(true)`, which starts and transmits whatever is queued. On this SAMD core a new `beginTransmission` clears the unsent queue. The audit aborts before transmission. |
| [Swap sketch, lines 61–75](src/main_imu_swap.cpp#L61) and [fault snapshot, line 165](src/main_imu_swap.cpp#L165) | The write of the register selector during reads was unchecked. Short reads lost their phase and count. A failed upload returned before any automatic register snapshot. The audit records local count, Wire status when available, raw peripheral flags and immediate read-only error registers before the peer is attempted. |
| [Swap scan, line 347](src/main_imu_swap.cpp#L347) and [command handling, line 491](src/main_imu_swap.cpp#L491) | Two valid scans could discover different address pairs and still arm the gate. The old scanner also treated status 3 as an empty address on a probe having no data phase. The audit requires matching sets, rejects unexpected scan errors and gates ID/diagnostic access. |
| [Restored-A2 sketch, lines 125–152 and 229–249](https://github.com/GabrielleOlivia/K.E.V.I.N/blob/b1ca4bcd9994eac4d1a787da2a797ae3e8c2f9c9/hardware/sensorhub/samd21-pressure-a2-tof-b2/src/main_four_a2_restored.cpp#L125), [dual-IMU/ToF source, line 125](src/main_dual_imu_tof.cpp#L125), [probe, line 179](src/main_probe.cpp#L179) | The restored variant shares the short-queue flush and the missing verification gate. The older dual/ToF variant drops the Wire status and also goes directly to Boot RAM. The probe checks identification only. Its role labels must be reconciled with the actual physical layout. Use the new audit environment for this test. |
| [Baseline vendor script, lines 25–32](https://github.com/GabrielleOlivia/K.E.V.I.N/blob/d37e0e3d9b56222f9890453359b30e98676af540/hardware/sensorhub/samd21-pressure-a2-tof-b2/scripts/vendor_bhi360_four.py#L25) | An unqualified shallow clone followed upstream HEAD. A pre-existing header plus stamp bypassed provenance checks, and the manifest labeled the result 2.3.1 regardless of checkout. The installer now checks the tag's immutable commit, raw image, emitted array and staged build inputs. The audit environment verifies those inputs again before compilation. |
| [Legacy SDK installer](scripts/vendor_bhi360.py) and [shared installer](scripts/vendor_bhi360_four.py) | Both commands use the same local `lib/BHI360Vendor` directory. Previously each installed only its own image. The original full-image setup also tried to build Bosch's host-only parser and exposed C99 initializers to the ARM C++ compiler. Both entry points now stage the pinned embedded sources and both official headers. The diagnostic includes only the 82,648-byte lite image. |

**Exact upload framing.** The reviewed v2.3.1 tag is `d8eb7711d3058634656f54eb12e69ed5fd73d436`. Its complete `source/` and `firmware/bhi360/` trees match the upstream HEAD inspected at `6b4696f`. The image is 82,648 bytes or 20,662 32-bit words. Its first two bytes are `2B 66` (little-endian magic `0x662B`). The SDK adds `02 00 B6 50` exactly once. On I²C the first write has register selector `00`, four command bytes and 24 image bytes. The next 3,442 writes have 24 image bytes each and the final one has 16 bytes at offset 82,632. All have a register selector and a STOP. Subsequent payloads start at the supplied pointer. No per-chunk delay, repeated command header or byte swap is prescribed on this path. [Partial API contract](https://github.com/boschsensortec/BHI360_SensorAPI/blob/d8eb7711d3058634656f54eb12e69ed5fd73d436/source/bhi360.h#L223) · [Command packing](https://github.com/boschsensortec/BHI360_SensorAPI/blob/d8eb7711d3058634656f54eb12e69ed5fd73d436/source/bhi360_hif.c#L70) · [Full/partial upload and Boot RAM](https://github.com/boschsensortec/BHI360_SensorAPI/blob/d8eb7711d3058634656f54eb12e69ed5fd73d436/source/bhi360_hif.c#L657)

**Three separate integrity checks.** The linked SAMD21 ELF contains an image byte-for-byte identical to Bosch's release binary, SHA-256 `cc84fe1600e07da6cf2658749f515c39f1ca9ab766b0ef95843566ea0f461d34`. The host checks magic and provenance and transmits the opaque image unchanged. Bosch ROM validates its internal header and image. The new `IMU_CHANNEL_CRC` is a read of the last DMA channel CRC at `0x18–0x1B`, before Boot RAM changes the stream. Compare that raw value only between complete, equivalently initialized transfers. A difference is a transport/channel-state clue. Agreement cannot establish correct program RAM or internal header verification. [Bosch datasheet, §11.1.14 and §12.1.2](https://www.bosch-sensortec.com/media/boschsensortec/downloads/datasheets/bst-bhi360-ds000.pdf)

**Interpreting the part identifiers.** Bosch datasheet revision 1.9 (BST-BHI360-DS000-06) gives Fuser2 ID `0x89` and ROM `0x142E`. Register `0x1D` normally reads `0x02` after reset and `0x03` after image load. Compare the boards at the same boot stage. That transition alone gives no evidence that the boards use different silicon. The replacement module's exact PCB revision, BOM and firmware requirements still need its supplier's documentation. [Bosch datasheet, §11.1.15–17](https://www.bosch-sensortec.com/media/boschsensortec/downloads/datasheets/bst-bhi360-ds000.pdf)

**Wire and SERCOM.** PlatformIO `atmelsam@9.0.0` resolved Adafruit SAMD 1.7.16. Its RX and TX rings have 256 slots each with 255 usable. The largest upload write queues 29 bytes including the register. A 32-byte sensor-list read fits. Wire status 2 reports an address/start failure that can include bus ownership or state. Status 3 reports a failure during register/data transmission and can include a bus error. A post-STOP STATUS/INTFLAG snapshot can corroborate a retained NACK, arbitration, bus or timeout flag. The core does not expose the exact failed byte. A short `requestFrom` exposes a byte count. Several low-level waits have no software deadline. The nominal five-second verification limit assumes each register read returns. A permanently held line can block this single MCU, including the peer. [Adafruit Wire](https://github.com/adafruit/ArduinoCore-samd/blob/9bb5b21093882f2f775c931d9650e5a2a2482f7f/libraries/Wire/Wire.cpp#L110) · [Wire buffers](https://github.com/adafruit/ArduinoCore-samd/blob/9bb5b21093882f2f775c931d9650e5a2a2482f7f/libraries/Wire/Wire.h#L74) · [SERCOM master implementation](https://github.com/adafruit/ArduinoCore-samd/blob/9bb5b21093882f2f775c931d9650e5a2a2482f7f/cores/arduino/SERCOM.cpp#L535)

Bosch specifies that the BHI360 host I²C interface operates without clock stretching. A prolonged low SCL on a scope during upload would warrant checking which device holds the line, the rise time and the controller state. HSDO selects the I²C address. The separate HCSB pin selects SPI if pulled low, which persists until reset. Successful I²C diagnostic reads after a fault weigh against a persistent switch to SPI in that run. HCSB, SCL and the local rails were not captured during the December uploads. [Bosch datasheet, host interface, p. 28](https://www.bosch-sensortec.com/media/boschsensortec/downloads/datasheets/bst-bhi360-ds000.pdf)

## Physical head-versus-chest control — 8 December 2026

**Actual bench results supplied by the user.** The one-board `kevin_imu_upload_audit` firmware was flashed on the SAMD21, with stage `a` (`mode=A1_only clock_hz=100000`) and a physical board on A1. Pressure, ToF and Backbone were not scanned or configured.

**HEAD reference board on A1 (I2C 0x28 BHI / 0x14 BMM):** two valid scans `IMU_SCAN_OK consecutive=2`, both chip IDs valid, pre-reset `chip=0x7A product=0x89 revision=0x2 rom=0x142E boot_before_reset=0x18 error_before_reset=0x0`. Transfer completed all 82,648 firmware bytes; `IMU_CHANNEL_CRC raw=0xFFFFFFFF` (not to be treated as validated transport integrity), `IMU_VERIFIED role=isolated`, kernel 2380, `IMU_READY`, `IMU_BOOT_RESULT role=isolated ready=1`. Repeated actual valid XYZ frames changed substantially when board moved.

**CHEST replacement board on A1 (I2C 0x29 BHI / 0x15 BMM):** user initially connected this board to B2 while selecting stage `a` and saw zero devices on A1, correctly blocked. The user corrected physical location to A1 and ran a fresh log with two successful 2-address scans, chip IDs valid and the same ROM/product/revision/clear error values as the working head. After a successful first 96 firmware bytes, the next upload operation at offset 96 failed:
```text
# IMU_IO_FAIL role=isolated bus=A addr=0x29 reg=0x0 phase=write_transfer reason=data_nack_flag expected=24 local_count=24 wire_status=3 sercom_status=0x24 intflag=0x0
# IMU_UPLOAD_STOP role=isolated prior_complete_image_bytes=96 attempted_offset=96 chunk_bytes=24
# IMU_FAULT role=isolated stage=firmware_upload code=-3
# IMU_BOOT_DIAG role=isolated phase=firmware_upload boot_status=0x18 error_value=0x44 error_aux=0x0 debug_value=0x0 debug_state=0xB
# IMU_BOOT_RESULT role=isolated ready=0
```
`local_count=24` means the local buffer accepted 24 data bytes, but hardware reported a data-phase NACK; the packet's actual device-accepted prefix is unknown. A post-failure `0x44` indicates an internal exception report, not proven causal timing. It is not a failure of the newly corrected verify-before-boot gate: the chest never finished the transfer.

The user backed up the local chest capture with `Copy-Item .\logs\device-monitor-261208-162725.log .\logs\CHEST-device-monitor-261208-162725.log` in worktree `C:\Users\olivi\Documents\KEVIN-IMU-Audit-20261208-162228`; the earlier `HEAD-` capture was also saved there. The experiment is **not** evidence that the earlier B2-only attempted stage was wired correctly. User reports continuity passed for tested chest connections and static DMM power measured 3.3V; dynamic voltage/signal traces were not acquired. Do not retry firmware uploads until independent power, reset/strap, PCB, and I2C signal integrity investigation. Use these two preserved bench captures for lab measurement planning.

## Windows bench procedure

### 1. Fetch and compile

Run this block once in PowerShell. A separate worktree keeps existing local edits, branches and generated dependencies available. Keep this PowerShell window open for the two captures.

```powershell
$ErrorActionPreference = 'Stop'
$repo = 'C:\Users\olivi\Documents\KEVIN-Four'
$branch = 'feature/imu-verified-upload-isolation-2026-12-08'
$work = Join-Path (Split-Path $repo) ('KEVIN-IMU-Audit-' + (Get-Date -Format 'yyyyMMdd-HHmmss'))
git -C $repo fetch origin "refs/heads/$branch"
if ($LASTEXITCODE -ne 0) { throw 'Fetch failed' }
git -C $repo worktree add --detach $work FETCH_HEAD
if ($LASTEXITCODE -ne 0) { throw 'Worktree creation failed' }
Set-Location (Join-Path $work 'hardware\sensorhub\samd21-pressure-a2-tof-b2')
git rev-parse HEAD
$pio = Join-Path $env:USERPROFILE '.platformio\penv\Scripts\platformio.exe'
if (!(Test-Path $pio)) { $pio = (Get-Command pio -ErrorAction Stop).Source }
py -3 .\scripts\vendor_bhi360_four.py
if ($LASTEXITCODE -ne 0) { throw 'Bosch SDK or image check failed' }
& $pio run -e kevin_imu_upload_audit
if ($LASTEXITCODE -ne 0) { throw 'Build failed' }
```

### 2. Flash the bare SensorHub once

With USB and every other supply removed, disconnect the IMUs, pressure, ToF and Backbone. Close the dashboard, Arduino Serial Monitor and any existing monitor sessions. Connect just the bare SensorHub over USB. Confirm it enumerates as COM3, then upload the SAMD21 diagnostic. This programs the hub. The Bosch RAM upload occurs only after the later serial command `m`.

```powershell
& $pio device list
& $pio run -e kevin_imu_upload_audit -t upload --upload-port COM3
if ($LASTEXITCODE -ne 0) { throw 'SensorHub upload failed' }
```

Stop if the listed device is different, the build environment is different, or the upload fails. After a successful upload, remove USB and all other power before attaching an IMU. The same hub firmware is used for both runs.

### 3. Run the head control, then the replacement chest

Use the known-good physical head on A1 first. Leave A2, B1, B2 and Backbone empty. Keep the hub, A1 connector, known-good four-wire harness, cable orientation, USB cable, supply and 100 kHz configuration fixed between runs. Confirm pin order and polarity against the actual hardware with power removed. If feasible, have a technician capture SCL/SDA and VDD at documented module test points during these same two attempts. With only a meter, the functional comparison is still worth doing.

Restore USB power, wait for COM3, then start the monitor. It prints the timestamped log path.

```powershell
& $pio device monitor -e kevin_imu_upload_audit -p COM3 -b 115200 --eol CRLF -f send_on_enter -f log2file
```

Enter **one character and Enter at a time**. Wait for the stated result before advancing.

| Command | Required result or action |
|---|---|
| `h`, then `a` | Banner `KEVIN BHI360 VERIFIED UPLOAD AUDIT v1`, then `mode=A1_only clock_hz=100000`. The B bus stays inactive. |
| `i`, then `i` | Exactly two addresses on A1 on both passes, `pass=1` and `IMU_SCAN_OK consecutive=2`. Expect head `0x28/0x14`, replacement chest `0x29/0x15`. Stop on any other pair, unexpected device, changed pair, idle-line or mux error. A scan cannot distinguish two devices sharing one address. |
| `s` | `IMU_ID role=isolated bhi=7A bmm=33 valid=1` and `IMU_IDS_OK`. Stop here on an invalid ID or a transport error. |
| `m` **once** | The diagnostic logs pre-reset product, revision, ROM and error. The qualified values are chip `0x7A`, Fuser2 `0x89`, revision 2 or 3, ROM `0x142E` and a clear error register. A mismatch or existing error stops the attempt before reset. Follow transfer, verification, boot and ready events in order. |
| `g` only after `ready=1` | Expect kernel `2380` for the known-good baseline and repeated `# accel,...sensor=isolated,...valid=1`. Gently tilt the board without pulling on the harness and look for changing components. An unexpected kernel, missing frames or a stale warning makes the control inconclusive. |
| On a returned fault | Save the first transport line, attempted offset, phase and immediate boot snapshot. Optionally type `d` once for a later read-only snapshot if the console is responsive. End the capture. Do not send another `m` or reset to repeat the run. |

If output and serial commands cease responding, allow up to **30 seconds with no new output** as an operator stop threshold. Preserve the partial capture, close the monitor and remove all power. A fixed timing threshold does not diagnose a stretch or voltage drop. Stop immediately for a suspected short, heat or intermittent power.

Exit the monitor with **Ctrl+C**. Label the completed capture in PowerShell (use `'head'` for the first run and `'chest'` for the second).

```powershell
$boardLabel = 'head'
$log = Get-ChildItem .\logs\device-monitor-*.log | Sort-Object LastWriteTime -Descending | Select-Object -First 1
Copy-Item -LiteralPath $log.FullName -Destination (Join-Path $log.DirectoryName ($boardLabel + '-' + $log.Name))
```

**Only after the head passes**, remove USB and every other supply. Leave the harness in A1 and exchange only the physical PCB at its far end. Reapply power, reopen the same monitor command and follow the same sequence for the chest. No reflash or strap change is needed. A failing head control ends the experiment before testing the chest.

### Interpret the first divergence

| Result | Interpretation and stopping point |
|---|---|
| Head passes, chest fails during `firmware_upload` | `prior_complete_image_bytes` counts bytes in prior successful API calls. The failing packet can have a partially accepted prefix. `local_buffer` means it was never sent. Wire status and hardware flags identify the phase when possible. Stop chest uploads. Use the paired captures to investigate the board/harness interface, rail and reset. |
| Both complete the transfer, only chest shows `verify_rejected` or `verify_timeout` | No Boot RAM command is issued on that chest run. Compare Fuser2/ROM, complete-transfer channel CRC, boot status and error. With matching identification/channel CRC, board-local verification, reset or RAM rises in priority. A module datasheet/BOM and waveforms can distinguish these further. |
| `IMU_VERIFIED` then `stage=boot code=-5` | Verification succeeded before Boot RAM. The SDK timed out waiting for the post-command status. This localizes the failure later than a verification timeout. |
| Both verify, return the expected kernel and stream | Isolated operation works with this build. Isolation and corrected sequencing changed relative to the earlier experiment, so this alone cannot assign causality. |
| Head fails, both fail, or IDs/revisions do not meet the gates | Inconclusive fixture/build or part selection. Preserve the logs and resolve the first difference before a further upload. |

In optional **dual** mode, fully power down, place the head on A1 and the chest on B2, and leave A2, B1 and Backbone empty. The B1 ToF would share `0x29` with that chest. Select `c` instead of `a`. Scans and IDs gate both buses, then one `m` attempts each board once. A returned chest fault is recorded immediately and the head still gets its own attempt. `g` emits data only from ready boards. This optional mode is a separate test after reviewing the isolated results.

## Verification performed off the bench

- PlatformIO Core 6.2.0 built and linked all 12 environments in this SensorHub project for the Feather M0 Express on Linux. The audit used 108,384 bytes of flash and 6,500 bytes of static RAM. Its executable contained the 82,648-byte Bosch lite image. The older live-sensor executable contained the 88,488-byte full image. Both matched their upstream binaries byte for byte.
- The [native regression](tests/imu_upload/test_imu_upload.py) compiles the actual sketch against six pinned Bosch C objects and a simulated Wire bus. Eighteen cases cover exact upload bytes and frame sizes, reset I/O, loss of ready after interrupt setup, missing IDs, changed address pairs, pre-existing faults, revision mismatch, short queues, first and last transfer boundaries, verification rejection and timeout, post-boot timeout and blocked repeat attempts. The peer case injects a chest write failure and checks that a synthetic head XYZ frame passes through the real Bosch FIFO parser to serial output. Run `python3 tests/imu_upload/test_imu_upload.py -v` from this project after installing the vendor files on a host with gcc/g++.
- The existing IMU guardrails (5), probe parser (4), live-monitor Python tests (35), patient simulator Python tests (22), integration tests with pySerial installed (89) and two live-monitor Node test files passed. Python syntax, native warnings-as-errors and Git whitespace checks also passed. Both vendor entry points produced the same audited sources in a fresh checkout with Git CRLF conversion enabled. Altering the staged image header changed the digest checked by the build.
- Physical USB flashing, the test on Windows/COM3, chest recovery, and analog signal/power measurements remain bench work. All physical observations in the evidence table are from the supplied historical logs or measurements.
