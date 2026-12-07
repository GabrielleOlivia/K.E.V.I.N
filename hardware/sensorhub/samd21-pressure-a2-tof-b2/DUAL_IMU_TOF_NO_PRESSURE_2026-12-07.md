# K.E.V.I.N. dual real IMUs + ToF, with pressure intentionally disconnected

**Status: source staged on GitHub, NOT yet compiled or uploaded on the user's Windows PC. No hardware verification of this new build. Training manikin only, not a medical device.**

## Why this build exists

On 7 Dec 2026 the full four-module firmware scanned:
- A1 chest: BHI360 `0x29`, BMM350 `0x15`, IDs `0x7A`, `0x33`.
- B1+B2: VL6180X ToF `0x29`, head BHI360 `0x28`, BMM350 `0x14`, IDs `0x7A`, `0x33`.
- Backbone pressure: `0x68` **missing** (`count=0`), so full `FOUR_SCAN_OK` remained zero and `m` was blocked.

The two-bus test removes the **pressure dependency** and tries both BHI360 RAM firmware boots independently. A chest failure is reported but does not suppress head boot results or block starting ToF. **This does not repair the chest IMU, does not prove its firmware works, and does not restore physical pressure acquisition.**

## Physical arrangement / mandatory precautions

| Connector | Device | Bus | 7-bit addresses |
|---|---|---|---|
| A1 | Chest BHI360 + BMM350 | SERCOM1 | 0x29 / 0x15 |
| A2 | DAMAGED, UNUSED, INSPECT AND MAKE SAFE | SERCOM1 | none |
| B1 | VL6180X ToF | SERCOM2 | 0x29 |
| B2 | Head BHI360 + BMM350 | SERCOM2 | 0x28 / 0x14 |
| Backbone | **No pressure cable** | SERCOM3 | not accessed |

**Do not power the assembly just to try this firmware while the A2 damaged contacts may short or power/pinout of connected modules is unverified.** Have a qualified lab technician inspect and make safe the damaged A2 contacts, cable polarity, supply and signal wiring. All power (USB and external supply) must be disconnected when changing plugs. Do not hotplug. If hardware gets hot, resets unexpectedly, or I2C shows spurious addresses, disconnect and inspect. This firmware does not initialize, scan or read Backbone.

## Download the separate GitHub branch (Windows PowerShell)

Stop the desktop simulator and PlatformIO Serial Monitor first. From the existing `KEVIN-Four` checkout, ensure you have no uncommitted changes:

```powershell
cd "$env:USERPROFILE\Documents\KEVIN-Four"
git status --short
git fetch origin "refs/heads/feature/dual-imu-tof-no-pressure-2026-12-07:refs/remotes/origin/feature/dual-imu-tof-no-pressure-2026-12-07"
git switch -c dual-imu-tof-20261207 --track origin/feature/dual-imu-tof-no-pressure-2026-12-07
cd hardware\sensorhub\samd21-pressure-a2-tof-b2
$pio = "$env:USERPROFILE\.platformio\penv\Scripts\platformio.exe"
py -3 scripts/vendor_bhi360_four.py
& $pio run -e kevin_dual_imu_tof_no_pressure
```

If the local branch already exists, use `git switch dual-imu-tof-20261207` instead. A successful **build is not a hardware test**.

Only **after** the hardware checks are completed and the Backbone pressure cable is physically disconnected, connect the three other modules in their verified ports, apply power, check `& $pio device list`, and upload using the SAMD21's actual detected COM port (example COM3):

```powershell
& $pio run -e kevin_dual_imu_tof_no_pressure -t upload --upload-port COM3
& $pio device monitor -p COM3 -b 115200 -f send_on_enter -f log2file
```

## Interactive sequence

Send **one command at a time** and read output before advancing.

1. `h`: banner must say `DUAL IMU + ToF NO-PRESSURE`. If not, stop — wrong firmware.
2. `c`: activate only Bus A and Bus B; status should report `pressure_backbone_ack=off`, not try Backbone.
3. `i`, `i`: both scans must show A1 exactly `0x15` and `0x29` and B1+B2 exactly `0x14`, `0x28`, `0x29`, then `# TWO_BUS_SCAN_OK consecutive=2`. Stop if spurious addresses or I2C errors.
4. `s`: expect valid IDs for **both** IMUs, `0x7A` and `0x33`. This alone does **not** prove IMU acceleration works.
5. `m`: **ONE attempt per cold power-up**. The head and chest will *both* be attempted, even if the first boot fails. Read `# IMU_BOOT_RESULT role=head ready=...` and `role=chest ready=...`. For a failing chest, capture `# IMU_FAULT role=chest ...` and `# IMU_BOOT_DIAG ...`. Do not send `m` repeatedly.
6. `g`: if earlier scans and IDs passed, begin ToF measurement with device model verification. This can operate if one IMU failed. Observe `# tof,...,valid=1` for a suitable flat target and `# accel,...sensor=head...` and `sensor=chest` only from IMUs that successfully initialized. There will be **no physical pressure frames** in this build. Stop on model-ID mismatch, wire failures, brownouts, or repeated resets.

Move one IMU gently at a time and check that its XYZ values change while the other's remain relatively stable. Rigid mounting/calibration is required before interpreting relative head/chest tilt. The ToF measures distance to a target, **not automatically chest-compression depth or force**.

## Simulator: newly added chest IMU telemetry (software only)

The `simulation/live-monitor` files on THIS branch now accept `sensor=chest` separately from `sensor=head` and display both **raw XYZ vectors** in Engineering. Automatic COM3 setup recognizes the new two-bus firmware banner, runs `h → c → i → i → s → m → g`, and can continue to `g` if the chest BHI360 fails boot. The state displays pressure as **DEFAULT/synthetic** when this no-pressure firmware is identified.

**This code has not been runtime-tested on the user's PC.** Before connecting live hardware, compile the firmware; also run the desktop offline regression tests:

```powershell
cd "$env:USERPROFILE\Documents\KEVIN-Four\simulation\live-monitor"
py -3 -m pip install -r requirements-serial.txt
py -3 -m unittest discover -s tests -v
py -3 server.py
```

Open `http://127.0.0.1:8765/` (local computer). The simulator and PlatformIO monitor CANNOT use COM3 simultaneously; close the monitor with Ctrl+C first. In Live Sensors press **Connect + start sensors** (only after the electrical safety gates are met). In Engineering inspect **HEAD IMU · B2**, **CHEST IMU · A1**, and **ToF · B1** independent states and values. If the chest BHI360 boot fails, its card shows FAULT rather than made-up measurements, but the working head IMU and ToF can remain live. You may still use the instructor's synthetic vitals; that does not make the disconnected pressure sensor live.

**Do not interpret the chest XYZ as a clinically valid neck angle.** The current physiology model still uses head-board tilt relative to a neutral pose; real head-versus-chest orientation requires an explicit aligned-mount calibration and separate validation. Neither the engine nor the GUI has been verified against the real two-IMU physical hookup.

Do not let the desktop simulator and serial monitor both open COM3 simultaneously.

## Observed hardware outcome, 2026-12-07 13:31 (user's COM3 log)

The two-bus firmware started and passed two scans. IDs for both IMUs were valid. Real head BHI360 successfully loaded its 82,648-byte firmware and reported kernel 2380, then generated valid acceleration frames. The chest IMU accepted the same upload attempts but failed at `bhi360_boot_from_ram()`: `code=-5`, `boot_status=0x18`, `verify_done=0`, `verify_error=0`, `error_value=0x1B`, `debug_state=0x0B`. **This does not identify a proven component-level fault**; don't retry firmware boot repeatedly or swap unknown cables under power. `d` reads the existing boot/debug registers without a new upload and is the next diagnostic command, after the wiring/safety check.

The VL6180X correctly identified as model `0xB4` and initialized. The logged ranges were **invalid**, consistently `raw_mm=255`, errors 6, 7, or 11. Per ST VL6180X data sheet (DocID026171 Rev 7, Table 12), 6 is early convergence estimate failed, 7 is max convergence timeout, 11 is poor signal-to-noise/high ambient condition. These codes mean no trusted target distance, **not** a valid 255-mm reading. Before changing firmware thresholds or sensor wiring, check optical setup with an unobstructed VL6180X facing a stationary matte white card around 50 mm away, under moderate indirect light and with no bright lamp/sunlight on sensor. Keep the 5 cm distance measured from the sensor's optical window, not the board edge. Moving the **card only** avoids disturbing delicate cables. If no valid `err=0,valid=1` frames appear, inspect module alignment/cover, power and wiring at the lab; don't disable safeguards to force readings.

The previous `IMU_STALE role=head` messages were likely a false diagnostic: the code subtracted the callback-updated `lastSample` from the timestamp captured *before* FIFO parsing; when the callback sample time was later, the unsigned difference underflowed. Commit `9001511` now samples the check timestamp after FIFO callbacks and emits actual `age_ms` if a true stale condition occurs. This source fix has not yet been compiled or run on physical hardware.

**No physical pressure** was read in this test, by design. The dashboard should keep default/synthetic respiratory vitals visibly labeled.

## 13:41 physical hand-target test — ToF confirmed measuring distance

The user's next COM3 log showed repeated VL6180X **valid ranging** as a hand was placed in front of the sensor. Representative frames: `158, 167, 177, 179 mm`, then `87, 79, 46, 30, 50, 52 mm`, then a stable cluster of `24–30 mm`, all with `err=0,valid=1`. Retreating the hand returned values such as `49, 67, 74, 77, 117, 118 mm`. Thus **B1 is confirmed capable of physical distance measurement**, not merely replying on I2C. Earlier `255,valid=0` frames were invalid because ranging lacked usable optical returns; don't equate them to a sensor failure without controlling target and lighting. Hand movement is **not validated chest compression depth**.

Head B2 again streamed valid acceleration. Chest A1 again showed `stage=boot code=-5`, `boot_status=0x18`, `verify_done=0`, `error_value=0x1B`, `debug_state=0x0B`. Its read-only comparison after the failed boot showed head `boot_status=0x38 verify_done=1 error_value=0 debug_state=0xBF` vs chest `0x18 verify_done=0 error_value=0x1B debug_state=0x0B`. Per Bosch BHI360 datasheet, error value `0x1B` means **Fatal Firmware Error**, and debug state `0x0B` is within the **bootloader** range; this does not prove which electrical, transfer or on-chip fault caused it. See [Bosch sensor datasheet](https://www.bosch-sensortec.com/media/boschsensortec/downloads/datasheets/bst-bhi360-ds000.pdf) and [Bosch SensorAPI documentation](https://github.com/boschsensortec/BHI360_SensorAPI). Keep power/wiring safety gate, and do not silently substitute synthetic chest data.

## Rollback

The original four-sensor source, `src/main_four_backbone.cpp`, and build environment, `kevin_four_backbone`, are untouched. Switching branches does not flash a board. Do not flash the four-sensor build into an electrically unverified full hookup. No edits to device firmware were made remotely by creating this branch.
