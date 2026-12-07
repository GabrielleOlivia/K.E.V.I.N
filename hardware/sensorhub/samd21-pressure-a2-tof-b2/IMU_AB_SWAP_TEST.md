# Physical head/chest IMU A/B swap diagnostic

**Status: source prepared in GitHub; NOT compiled on the user's Windows PC or flashed. Do not treat this as successful hardware testing. Training simulator only.**

## Why this test

2026-12-07 live log shows physical head IMU on B2 boots Bosch BHI360 firmware (`kernel=2380`) and streams raw XYZ, whereas physical chest IMU on A1 answers both chip IDs but repeatedly fails `bhi360_boot_from_ram()` (`code=-5`, `boot_status=0x18`, `error_value=0x1B`). This test asks whether the fault follows the **physical PCB** or the **SensorHub A1/B2 position**.

## Mandatory preconditions

1. **Power down fully: unplug SensorHub USB and any battery/external supply. Do not hotplug.**
2. Have a technician inspect and make safe the broken A2 connector contacts before another powered test. Inspect both boards, their supply and signal connector pins, and verify **same pinout, voltage and polarity**; neither LED nor I2C ACK verifies safe power.
3. Identify the **physical** PCB labels (attach nonconductive labels `HEAD PCB` and `CHEST PCB`). Keep track of which PCB moved; ideally leave port cables in place so the test swaps modules, not suspect cables.
4. **Disconnect B1 ToF physically while power is off.** Its I2C default `0x29` would collide with a BHI360 at `0x29` on B2 if the address strap follows the CHEST board. Do not rely on an I2C scanner to reveal two chips at the same address.
5. Keep **Backbone pressure disconnected** and **A2 unused**.
6. Only after inspection and power-off rewiring: place **physical HEAD PCB into A1** and **physical CHEST PCB into B2**, without swapping power/ground. If ports/connectors are not electrically equivalent, **do not swap**.
7. Only then reconnect power, use the special **kevin_imu_ab_swap** firmware. Do not flash/reuse the normal dual-IMU+ToF build against the swapped topology.

## Get and compile (Windows PowerShell, compile only)

```powershell
cd "$env:USERPROFILE\Documents\KEVIN-Four"
git status --short
git fetch origin feature/imu-ab-swap-test-2026-12-07
git switch -c imu-ab-swap-20261207 FETCH_HEAD
cd hardware\sensorhub\samd21-pressure-a2-tof-b2
py -3 scripts/vendor_bhi360_four.py
$pio = "$env:USERPROFILE\.platformio\penv\Scripts\platformio.exe"
& $pio run -e kevin_imu_ab_swap
```

If `git status --short` shows edits, save/commit or otherwise preserve them before switching. Stop if build fails. **Compiling is safe software work and does not change board firmware.**

## After mandatory electrical safety checks only: upload and test

```powershell
& $pio run -e kevin_imu_ab_swap -t upload --upload-port COM3
& $pio device monitor -p COM3 -b 115200 -f send_on_enter -f log2file
```

Inside **PlatformIO Serial Monitor**, not PowerShell:

1. `h`: banner must be `KEVIN IMU A-B SWAP DIAGNOSTIC` — otherwise stop.
2. `c`: initialize the two I2C buses, not pressure/ToF.
3. `i`, `i`: expect exactly **two sensor addresses per bus** (one BHI360 at `0x28` or `0x29`, one BMM350 at `0x14` or `0x15`). Firmware automatically learns whichever addresses are actually present. Expect `# SWAP_SCAN_OK consecutive=2`. Stop on unexpected I2C addresses, false-ACK patterns, shorted/low SDA/SCL.
4. `s`: verify both physical boards' IDs: `bhi=7A bmm=33 valid=1`. No firmware upload yet.
5. `m` **once**: attempts physical head board on A1, then physical chest board on B2, independently; records `IMU_BOOT_RESULT`, `IMU_FAULT`, and `IMU_BOOT_DIAG`.
6. `d`: optional read-only boot diagnostics. Do **not** retry `m`.
7. `g`: if IDs and scans passed, stream raw XYZ from whichever real IMU successfully booted. No pressure or ToF reading in this firmware.

Power down fully before returning sensors to their original configuration and then rebuild/upload the normal firmware after verifying wiring.

## Interpret results

| Physical HEAD PCB on A1 | Physical CHEST PCB on B2 | Interpretation |
|---|---|---|
| Boots and streams | Still fails to boot | Problem **follows chest PCB**: suspect its onboard hardware, reset/power integrity or configuration rather than A1 alone |
| Fails | Boots and streams | Problem **follows A1 position**: suspect A1 power/signal path/connection |
| Boots | Boots | Intermittent mechanical contact, configuration, physical stress or an interaction in original layout; does not prove a permanent repair |
| Fails | Fails | Inconclusive; check both connectors, supply, address discovery and configuration before further experiments |

The result is suggestive, not definitive: original cabling may move with the PCB, the addressed HSDO strap may depend on the connection, and both positions may share unseen failures. Avoid changing additional factors during the test.

For context: BHI360 chooses address `0x28/0x29` using HSDO (Bosch BHI360 datasheet), while VL6180X defaults to `0x29` (ST VL6180X datasheet). **B1 must remain unplugged for this build**.

## Actual A/B swap test, 2026-12-07 14:10 — physical outcomes

User confirmed **B1 VL6180X ToF unplugged** for this run, but later clarified **pressure module still physically connected** (its exact port not established in the latest message). **The printed `pressure=DISCONNECTED` is only a software statement; it does not prove a cable or supply has been disconnected.** Halt further power-on tests until technician confirms pressure port, power/pinout and makes the damaged A2 area safe. In particular, if connected to an electrically unverified Backbone, its powered connection remains an uncontrolled electrical variable even though the firmware never starts its I2C bus.

With physical HEAD PCB moved B2→A1 and physical CHEST PCB moved A1→B2:
- Two clean scans on A1 and B2 (`SWAP_SCAN_OK consecutive=2`).
- Head BHI360 `0x28` ID `0x7A`, BMM350 `0x14` ID `0x33`: valid.
- Chest BHI360 `0x29` ID `0x7A`, BMM350 `0x15` ID `0x33`: valid.
- Both 82,648-byte firmware upload attempts reached their final offsets, but those offsets alone do **not** establish verified RAM contents.
- Head BHI360 on A1 successfully returned kernel `2380`, `IMU_READY`, `ready=1`; raw XYZ frames actually streamed.
- Chest BHI360 on B2 returned `stage=boot code=-5`, `boot_status=0x18 verify_done=0 verify_error=0 error_value=0x1B debug_state=0x0B`, `ready=0`.
- Read-only `d` check: head `boot_status=0x38 verify_done=1 verify_error=0 error_value=0 debug_state=0xBF`; chest remained `0x18,verify_done=0,error_value=0x1B,debug_state=0x0B`.

**Evidence-based conclusion:** in the tested setup the failure followed the physical **CHEST PCB** from A1 to B2 while physical HEAD PCB booted on both ports. This substantially reduces likelihood of an A1-only firmware/pin-mux defect. It does **not** uniquely identify failed silicon: board-mounted passives/regulation, cabling, strap signal, power drop during upload, soldering, or persistent board-specific firmware configuration remain possible. Further investigation should be under lab supervision with a known verified isolated supply/cable and a measurement of voltage integrity during boot, rather than repeated upload attempts. Physical pressure cable must be addressed before more powered comparisons.
