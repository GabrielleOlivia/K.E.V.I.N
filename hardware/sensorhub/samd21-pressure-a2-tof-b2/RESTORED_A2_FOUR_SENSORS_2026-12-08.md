# Restored A2: new chest IMU + pressure + ToF + working head IMU (8 Dec 2026)

**Status:** Source implementation and offline test cases prepared; not yet compiled on user's Windows PC or flashed and **not tested on physical A2 or new IMU**. This is a training simulator, NOT a clinical measurement or patient-connected system.

## Relevant new photos and electrical concerns

The top-side photo shows the SensorHub v1.2.2 (Apr 2023) **physical Sensor A2** populated with a new straight four-pin header. The silkscreen near that header reads, from left to right when the board is viewed USB socket to the right: **SDA / SCL / 3.3V / GND**. A separate RobotPatient BMM/BHI 9DoF board (v1.1.08 Feb 2025) shows a matching SDA / SCL / 3V / GND label at its four-pin connector. The actual *orientation of a cable plug, mating order, solder joints on the reverse side,* and actual pressure board wiring are NOT established by the photographs. This is not a power-on clearance.

**No sensor should be connected/powered just because the connector visually fits.** With USB, batteries and other supplies disconnected:

- Inspect both sides of the SensorHub A2 solder joints with magnification, including the former broken connector footprint, pads/traces, mechanical anchor and bent pins. Check for bridges/lifted pads/flux residue.
- Meter the repair and cable **end-to-end**: A2 SDA to A1 SDA/known PA16; A2 SCL to A1 SCL/known PA17; A2 GND to known GND; A2 3.3V to known 3.3V test point. Verify **no crossed nets**, no direct short 3.3V→GND and no unintentional SDA↔SCL or signal↔supply short. Expect pull-up resistors/capacitances in circuit; interpreting resistance requires care.
- Identify the actual pressure board input pin order, 3.3V compatibility and cable cavity alignment independent of SensorHub silkscreen. Do not mix in Backbone's possibly VSYS/5V pins. If the analog transducer is MPXV5010GP, its supply requirements must be checked separately; raw ADC output does not itself prove a correctly powered pressure transducer.
- Check **actual** 3.3V and ground using lab-approved equipment/technique, including at the pressure and new IMU connectors after passive checks. Avoid probing tightly spaced live IC pads or turning on an unverified harness.
- Restore original known-good roles by physical board label, **not by whatever gets printed as head/chest in outdated firmware**. Leave Backbone **physically unplugged**.

## Intended connections and I2C addresses

| Physical port | Module | Bus | Expected 7-bit I2C addresses |
|---|---|---|---|
| A1 | NEW chest BHI360+BMM350 board | A: SERCOM1 PA16 SDA, PA17 SCL | BHI360 `0x28` or `0x29`, BMM350 `0x14` or `0x15`; auto-discovered and verified twice |
| A2 | Pressure MCP3426 ADC module | same Bus A | `0x68` |
| B1 | VL6180X ToF | B: SERCOM2 PA12 SDA, PA13 SCL | `0x29` |
| B2 | Previous known-good head BHI360+BMM350 | same Bus B | BHI360 `0x28`, BMM350 `0x14` |
| Backbone | **DISCONNECTED** | untouched | none |

The B2 head and B1 ToF addresses are **expected based on prior working hardware**, not measured for this restored setup. The new chest IMU may strap BHI360 to `0x28` or `0x29` and BMM350 to `0x14` or `0x15`; the new firmware **automatically detects each of these on Bus A** and requires the second scan to agree with the first. A1's actual addresses are therefore unknown until the real scan. No device collision occurs between `0x29` on Bus A and `0x29` on Bus B; a collision occurs only if two chips on the SAME bus share an address.

## Worktree setup: software build only

```powershell
cd "$env:USERPROFILE\Documents\KEVIN-Four"
git status --short
git fetch origin feature/restored-a2-four-sensors-2026-12-08
git switch -c four-a2-restored-20261208 FETCH_HEAD
cd hardware\sensorhub\samd21-pressure-a2-tof-b2
py -3 scripts/vendor_bhi360_four.py
$pio = "$env:USERPROFILE\.platformio\penv\Scripts\platformio.exe"
& $pio run -e kevin_four_a2_restored
```

Preserve any modified files shown by `git status --short` before switching. Build does NOT upload.

## Bring-up after hardware checks

**Prefer isolated hardware checks before connecting all four.** Verify that the repaired A2 and pressure cable can reach address `0x68` with the known safe A2-only diagnostic, using only pressure connected, before combining it with the other modules. The existing `adafruit_feather_m0_express` and `a2_reachability` firmware are older diagnostic options. Do not send register writes to an unidentified pressure module, and don't reconnect wires while powered.

Then, with power removed, assemble the verified four-module topology above. Only after checks pass, flash the new image:

```powershell
& $pio run -e kevin_four_a2_restored -t upload --upload-port COM3
& $pio device monitor -p COM3 -b 115200 -f send_on_enter -f log2file
```

Inside **PlatformIO Serial Monitor**, NOT PowerShell:

1. `h`: verify banner `KEVIN RESTORED A2 FOUR PHYSICAL SENSORS`.
2. `c`: init Bus A and Bus B only.
3. `i` then `i`: two **clean** 3-address scans each; Bus A must see `0x68` plus **one** BHI360 address (`0x28`/`0x29`) and **one** BMM350 address (`0x14`/`0x15`); Bus B must see `0x14,0x28,0x29`. Confirm `TWO_BUS_SCAN_OK consecutive=2` and compare the two scans.
4. `s`: both IMUs must report BHI `0x7A`, BMM `0x33`, `valid=1`; `FOUR_IMU_IDS_OK`.
5. `m` **ONCE per cold power cycle**, after valid scans/identities: independently boots physical head B2 and new physical chest A1. Check both `IMU_BOOT_RESULT` values and `IMU_READY`.
6. `d` optionally reads both boot diagnostics.
7. `g`: initializes VL6180X after verifying model ID `0xB4`; starts pressure ADC and ToF even if an IMU fails, so faults remain distinguishable. Use a stationary matte optical target; if pressure is present, capture at-rest ADC counts first and test only within the module's validated pressure range.

Do not continue if a scan has unexpected addresses, I2C bus errors, chip ID failures, abnormal voltage, overheating, or solder instability. A successful ACK alone is not evidence the repaired connection will handle a sustained test.

Expected independent live lines:
```
# pressure,t_ms=...,raw_adc=...,valid=1,pressure_calibrated=0
# tof,t_ms=...,raw_mm=...,err=0,valid=1
# accel,t_ms=...,sensor=head,x_raw=...,y_raw=...,z_raw=...,valid=1
# accel,t_ms=...,sensor=chest,x_raw=...,y_raw=...,z_raw=...,valid=1
```

Only `valid=1` is live physical telemetry; no synthetic fallbacks should be presented as physical.

## Live monitor application

The feature branch updates `simulation/live-monitor/server.py` automatic setup to recognize this exact banner and perform guarded `h,c,i,i,s,m,g`. `app.js` labels the restored A2 topology. To use it after manually completing hardware validation, **close PlatformIO Serial Monitor first** (only one app can own COM3). Run `py -3 -m unittest discover -s tests -v` and `py -3 server.py` from `simulation/live-monitor`, open http://127.0.0.1:8765/, choose LIVE COM3 and Connect + start sensors.

**Unverified:** no new physical results, no new IMU address, no proven pressure reconnection at A2, and no new firmware compile result in the current repository tools. Please preserve and share new logs rather than inventing any outcomes.

## Real hardware checkpoint — 8 Dec 2026, 14:00 (COM3 diagnostic)

The user uploaded the actual `KEVIN TWO-BUS I2C PROBE v1 2026-11-30` output after repairing A2 and replacing one IMU:

- `# BUS_READY A=A1+A2 B=B1+B2 hz=100000`.
- Bus A addresses `0x15,0x29,0x68`; Bus B addresses `0x14,0x28,0x29`; counts three on each bus. The repaired A2 pressure module is the only expected `0x68` source on Bus A.
- Chip identity read on Bus A `bhi_id=0x7A bhi_match=1 bmm_id=0x33 bmm_match=1`; on Bus B `bhi_id=0x7A bhi_match=1 bmm_id=0x33 bmm_match=1`.
- Ten consecutive targeted address-ACK rounds for all six addresses; **60/60 ACKs**, all `wire_status=0 ack=1`.
- Historical PROBE labels `head_BHI360_candidate` on Bus A and `chest_BHI360_candidate` on Bus B do NOT correspond to the **current** physical intended roles: new chest on A1, known-good head on B2. Probe prints those fixed old labels, unrelated to what was physically mounted.
- Probe explicitly performs **no Bosch firmware upload, no pressure ADC conversion, no ToF model identification and no ranging**. No actual 4-sensor acquisition has yet been confirmed. `0x68` ACK and 60/60 short-term checks are highly encouraging evidence for A2 digital reachability but not proof of repaired solder reliability under mechanical stress or accurate pressure measurement.
- Older physical ToF identified as VL6180X (ID `0xB4`) and passed live hand-ranging in the 7 Dec separate experiment, but it still requires a current identity/ranging test in the combined setup.
- After checking the solder repair/wiring/rail again before changed wiring or new flash, use PlatformIO `kevin_four_a2_restored` with guarded `h,c,i,i,s,m,d,g`. Both IMUs must report independent boot statuses; record actual valid raw ADC, ToF and both accelerometer frames before claiming integration success.

## Later 8 Dec 2026 four-sensor firmware — A2 pressure missing, integration blocked

User's physical serial output from the new **KEVIN RESTORED A2 FOUR PHYSICAL SENSORS v0.1** firmware (two Bus A/B, not Backbone) shows:

```text
# STATUS pressure_A2_ack=0 tof_B1_ack=1 tof_initialized=0 pressure_wire=2 tof_wire=0
# SCAN_START bus=A1+A2
# SCAN_FOUND bus=A1+A2 address=0x15
# SCAN_FOUND bus=A1+A2 address=0x29
# SCAN_END bus=A1+A2 count=2 pass=0
# SCAN_START bus=B1+B2
# SCAN_FOUND bus=B1+B2 address=0x14
# SCAN_FOUND bus=B1+B2 address=0x28
# SCAN_FOUND bus=B1+B2 address=0x29
# SCAN_END bus=B1+B2 count=3 pass=1
# TWO_BUS_SCAN_OK consecutive=0
# IMU_ID role=head bhi=7A bmm=33 valid=1
# IMU_ID role=chest bhi=7A bmm=33 valid=1
# FOUR_IMU_IDS_OK
# IMU_START_BLOCKED need c, two clean i (2 buses), s, then m
```

The second scan was identical. **No 0x68 ACK**; Wire code 2 is address-phase NACK; firmware gate correctly refused BHI360 firmware upload. No sensor acquisition has run. The same physical arrangement using the previous **KEVIN TWO-BUS I2C PROBE** image had 0x68 consistently ACK in 10/10 targeted checks, along with two valid IMU chip IDs. These data do not establish whether source/image, a reset/boot sequence, intermittent cable/solder, power delivery, or another transient caused the difference. Comparing the implementations showed both use A-side PA16/PA17 SERCOM1, 100 kHz, and address-only I2C scanning; restored firmware intentionally does **not** configure the pressure ADC before the first `c,i` checks.

**Next controlled A/B experiment:** keep the exact connected hardware and cables unchanged after verifying electrical safety; close Serial Monitor; reflash only `kevin_i2c_probe` with PlatformIO; open monitor and run `c,i,r` (non-configuring). If 0x68 ACK returns, suspect image-dependent initialization/reset/timing, not proven hardware repair. If 0x68 remains missing, power down, inspect A2 header/cable continuity, 3.3V and ground and test the pressure board alone only after verified cable/power. Avoid repeated BHI firmware upload `m` while the pressure address is missing. Do NOT infer pressure or air volume from ACKs.

## Restored-A2 integration, 8 Dec 2026 14:08 — pressure and head live; new chest upload fails

A repeat of the **same restored-A2 four-sensor firmware** (after the earlier no-ACK run) produced two clean 3+3 address scans, Bus A `0x15,0x29,0x68`, Bus B `0x14,0x28,0x29`; `TWO_BUS_SCAN_OK consecutive=2`; both IMU IDs `bhi=0x7A bmm=0x33 valid=1`; `FOUR_IMU_IDS_OK`.

Physical **HEAD B2** firmware upload of 82,648 bytes completed, kernel `2380` returned, `IMU_READY role=head`, `IMU_BOOT_RESULT role=head ready=1`, repeated **real valid head XYZ frames** (stationary approximately x 10, y −2430, z −3300 raw counts); boot diagnostic `0x38, verify_done=1, verify_error=0, error_value=0, debug_state=0xBF`.

Physical **NEW CHEST A1** BHI360 chip identity still passed, but first attempt to upload Bosch firmware exited immediately with `# IMU_IO_FAIL write role=chest register=0x0`, `# IMU_FAULT role=chest stage=firmware_upload code=-3`, `# IMU_BOOT_RESULT role=chest ready=0`; `# IMU_BOOT_DIAG role=chest boot_status=18 verify_done=0 verify_error=0 error_value=44 debug_state=B`. Bosch identifies register `0x00` as firmware command/upload stream, `-3` as an I/O bus write failure; the later device error register `0x44` indicates an unhandled interrupt / exception / postmortem available (fatal), but this **does not uniquely identify** whether physical silicon, cabling, power integrity or upload timing caused the observed failure. Previous old physical chest board had different fault `0x1B`, so do **not** assume the new board failed for precisely the same reason. No automatic retry is attempted or advised without cold power cycle and inspection.

Physical **PRESSURE A2**: `# PRESSURE_PRESENT A2 0x68` with repeated `valid=1,pressure_calibrated=0` raw ADC ~`443–445` (functional ADC acquisition in the observed run, but not measured pressure or airflow). Note the intermittent `0x68` loss on the previous run is still unexplained, and output is not calibrated; an ADC reading may reflect a baseline unrelated to applied breath pressure.

Physical **ToF B1**: actual model identified `0xB4` (VL6180X), `TOF_READY`, but every observed distance sample was `raw_mm=255,err=6/11,valid=0`. Optical ranging is **not currently confirmed**; first try a white matte target about 30–80 mm from the front with hardware otherwise stationary; only valid `err=0,valid=1` counts. Do not treat 255 mm as valid distance.

**Most discriminating controlled next test:** Shut down all USB and any external supplies, verify solder joints, pinout, power and cable mapping again, physically unplug only A2 pressure (keep new chest on A1, ToF on B1, working head on B2), flash **existing unchanged** known-good `kevin_dual_imu_tof_no_pressure` firmware (do not use current four-sensor firmware, which requires the pressure `0x68` to scan), and run `c,i,i,s,m,d,g` gated (only one `m` per cold power cycle; only if both buses/IDs valid). This isolates *Bus A pressure load* from new A1 chest IMU boot. If the new chest boots, investigate A2 cable/power pull-ups and interaction; if it still fails, investigate A1/new board/cable/host upload transport independent of pressure. Keep ToF physically connected (B1 `0x29` is on Bus B, head B2 `0x28` so no address conflict). Firmware branch was instrumented *after this test* to print exact I²C `wire_status`, payload length and firmware-upload failed offset; this patch has not been built or flashed on real hardware. Do not claim four sensors fully functional yet.

## Chest upload fails with pressure physically removed — 8 Dec 2026 14:14

**New physically supplied user log** `Pasted text(20261208-141415).txt`: using existing `KEVIN DUAL IMU + ToF NO-PRESSURE v0.1 EXPERIMENTAL` firmware with pressure no longer present on Bus A. Bus A scan twice showed only `0x15,0x29` (count 2 pass 1) and Bus B `0x14,0x28,0x29` (count 3 pass 1). `TWO_BUS_SCAN_OK consecutive=2`, two correct BHI360 IDs `7A`, both BMM350 IDs `33`, `FOUR_IMU_IDS_OK`.

The head B2 fully uploaded 82,648-byte firmware and booted kernel `2380`, `IMU_READY role=head`; hundreds of actual `valid=1` XYZ samples followed. The **replacement chest board on A1** failed again immediately after `IMU_UPLOAD role=chest offset=0` with `IMU_IO_FAIL write role=chest register=0x0`, `IMU_FAULT role=chest stage=firmware_upload code=-3`; `IMU_BOOT_RESULT role=head ready=1`, `role=chest ready=0`. Chest diagnostics `boot_status=0x18 verify_done=0 verify_error=0 error_value=0x44 debug_state=0x0B`; head `boot_status=0x38 verify_done=1 verify_error=0 error_value=0 debug_state=0xBF`.

**Conclusive narrow finding:** the chest firmware-write failure recurs even without A2 pressure module detected or accessed; the pressure module is **not necessary** for this failure. Cannot conclude it never affects the other intermittent A2 issue. Do not equate ACK and ID success with RAM firmware upload working. The first offset-0 line is printed after the first packet of 24 bytes succeeded; the failure was at a subsequent early register-0 write, exact offset not printed in this **older** firmware. Do not claim first chunk failed. The new restored A2 firmware has additional `wire_status` and upload position instrumentation, not exercised here.

**Best discriminating next physical test** (only after fully powered off and electrically verified): re-use the previously prepared `feature/imu-ab-swap-test-2026-12-07` firmware and swap *physical* IMU boards to put known-good head on A1 and new chest on B2, keeping the wiring/port harnesses at the ports to differentiate cable problems. ToF on B1 **MUST BE PHYSICALLY DISCONNECTED** (new chest may take address `0x29`, colliding with ToF `0x29` on same Bus B); pressure on A2 and Backbone both physically disconnected; verify compatible 4-pin voltage, GND, SDA, SCL, polarity and no solder shorts. Boot only once after `c,i,i,s` returns two clean scans and IDs. This compares the new board on known-good B2 and known-good head on A1. Alternatively, lab technician checks VDD, continuity, cable, and reset before further firmware uploads. After test restore original physical layout with power off.

## Replacement chest IMU moved to B2; Bosch CRC header error — 8 Dec 2026 14:20

The user's `KEVIN IMU A-B SWAP DIAGNOSTIC v0.1` log (physical known-good HEAD on A1 `0x28/0x14`, replacement CHEST on B2 `0x29/0x15`, no pressure `0x68` or ToF seen on scans) recorded two clean `SWAP_SCAN_OK consecutive=2` and both `BHI=7A/BMM=33` chip IDs. Working head loaded 82,648-byte firmware, booted kernel `2380`, and streamed valid XYZ. Replacement chest sent all 82,648 firmware bytes according to upload-loop returns and final offset progress, but `bhi360_boot_from_ram()` returned `-5`; `boot_status=0x18 verify_done=0 verify_error=0 error_value=0x11 debug_state=0x0B`, ready 0. **Bosch BHI360 datasheet Error Value Register Table 30: 0x11 = Firmware Upload Failed: Bad Header CRC (fatal).** The firmware bytes had not passed the on-chip validation despite host-side progress. The error now follows replacement physical chest to B2, while known-good head boots on A1. No logical reason yet to discard replacement board: two different chest boards share strap 0x29 while head uses 0x28; all prior tests booted head first. Host upload order, address/strap, electrical integrity and board-specific differences remain to isolate.

New separate source branch `feature/imu-chest-first-crc-debug-2026-12-08` contains `[env:kevin_imu_chest_first]`: identical swapped-bus firmware except boot order **chest-first, then head**, with distinct banner `KEVIN IMU A-B SWAP CHEST-FIRST DIAGNOSTIC v0.2`, plus runbook `IMU_CHEST_FIRST_CRC_DIAGNOSTIC_2026-12-08.md`. This was only written to GitHub; **not compiled or physically tested**. Keep the same safe swapped wiring: HEAD A1, CHEST B2, B1 ToF physically disconnected, A2 pressure physically disconnected, Backbone physically disconnected. One `m` only after cold power and two clean scans+IDs. Compare whether failure occurs on the second device regardless of role, or persists on CHEST/0x29 when it boots first.
