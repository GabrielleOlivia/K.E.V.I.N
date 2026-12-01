# K.E.V.I.N. three-module B2 HEAD — bench firmware, 1 Dec 2026

**EXPERIMENTAL: source prepared but not yet compiled on user's PC or tested on their SensorHub.** The original four-module firmware and independent I2C scanner are preserved.

## Physical hardware

| Physical port | Module | Bus | 7-bit I2C |
|---|---|---|---|
| A1 | DISCONNECTED | A | — |
| A2 | MCP3426 pressure ADC | SERCOM1, PA16 SDA / PA17 SCL | 0x68 |
| B1 | VL6180X range ToF (verify exact ST chip model before g) | SERCOM2, PA12 SDA / PA13 SCL | 0x29 |
| B2 | Head BHI360+BMM350 IMU (formerly labeled chest) | same Bus B | 0x28 / 0x14 |
| no connector | Chest is NOT connected | software stationary/chest-level assumption only | — |

The operator reported 2026-12-01 I2C diagnostic scans with Bus A 0x68 and Bus B 0x14,0x28,0x29. Each expected address on those buses ACKed **10/10** targeted probes. This is I2C electrical communication, NOT yet pressure, ranging, or live accelerometer data. We do NOT infer correct ST model ID from address ACK. Optional independent scanner d verifies BHI360 ID 0x7A, BMM350 ID 0x33 on Bus B; historical Bus B identity passes are not a substitute for a fresh test on this specific hookup.

The numerical model in any host simulator is an illustrative infant-manikin training model. Raw pressure ADC counts do NOT yield pressure kPa or delivered air volume; ToF relative distance is NOT calibrated CPR displacement; BHI accelerometer gravity pitch/roll is NOT anatomical neck angle. Without a physical chest IMU, the software cannot compensate for a tilted/moving torso; chest stays assumed level only if operator keeps the manikin in its calibrated stationary pose.

## Source and build

Firmware: src/main_three.cpp, PlatformIO env kevin_three_sensors, uses Bosch vendor setup script scripts/vendor_bhi360_four.py. The kevin_i2c_probe diagnostic env is unchanged. The compiled kevin_four_sensors env is unchanged; do not use it with this three-module topology because it requires a fourth IMU.

After safely verifying actual connector pinout and 3.3-V-safe sensor inputs, exit PlatformIO Serial Monitor (Ctrl+C). Connect/reseat sensors ONLY with USB + all supplies disconnected. In Windows PowerShell, from the existing repository:

    cd "$env:USERPROFILE\Documents\KEVIN-Four"
    git fetch origin feature/three-sensor-head-b2-2026-12-01:refs/remotes/origin/feature/three-sensor-head-b2-2026-12-01
    git switch -c three-20261201 --track origin/feature/three-sensor-head-b2-2026-12-01
    cd hardware\sensorhub\samd21-pressure-a2-tof-b2
    $pio = "$env:USERPROFILE\.platformio\penv\Scripts\platformio.exe"
    py -3 scripts/vendor_bhi360_four.py
    & $pio run -e kevin_three_sensors

If build FAILS, DO NOT UPLOAD; share exact error. If successful, after connector safety checks and closing any COM3 readers:

    & $pio run -e kevin_three_sensors -t upload --upload-port COM3
    & $pio device monitor -p COM3 -b 115200 -f send_on_enter -f log2file

Once Serial Monitor opens, type one command and Enter at a time:

1. c — initialize both buses.
2. i, then i — require two consecutive clean full scans. Expected only A 0x68, B 0x14 0x28 0x29; firmware prints # THREE_SCAN_OK consecutive=2.
3. s — check address status and HEAD chip IDs. Expect # HEAD_IMU_IDS_OK; check pressure & ToF ACK.
4. m — boots only the B2 head BHI360 with Bosch RAM firmware and enables accelerometer. Large upload; if any error, stop, do not repeat until power-off and wiring checked. Only continue if # IMU_READY role=head and fresh # accel,t_ms=...,sensor=head,...,valid=1 are actually printed and change when head is moved slowly.
5. g — OPTIONAL only after confirming the ToF is the VL6180X by module identity/reference; firmware checks 0xB4 before writing VL6180X config and fails closed on wrong ID. Pressure raw counts / ToF raw millimeters should then stream. A prior project also referred to a VL53L4CD breakout: do not use VL6180X ranging commands on an unverified ST model.

p pauses/resumes acquisition, h prints help. If scans fail, stop rather than repeatedly restarting m or g.

## Current desktop app status

The existing software/kevin_patient_simulator version from the FOUR-sensor branch still requires both physical head and chest IMU streams. This branch's new firmware emits only sensor=head. The old app's automatic two-IMU calibration/motion UI therefore does NOT yet implement the requested stationary-chest workaround; do not claim a working GUI until a dedicated head-only reference mode is added and tested. Pressure and ToF CSV are backward-compatible, but reactive physiology is blocked by the old GUI's chest validity check.
