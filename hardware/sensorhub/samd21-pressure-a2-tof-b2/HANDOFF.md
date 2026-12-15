# K.E.V.I.N. SensorHub — teammate integration guide

**Start here.** This branch is for the app developer, not for debugging the failed chest IMU. Two firmware targets expose the same newline-delimited USB serial records. Training simulator only; no patient use.

## Choose a version

| Target | Physical sensors | Evidence |
| --- | --- | --- |
| `kevin_pressure_tof` (default) | Pressure A2 + VL6180X B1 | Simultaneous raw measurements demonstrated 22 Nov; intermittent contact/short-read faults occurred. Original source and original ToF header preserved here (only include filename changed). Rebuild and recheck repaired A2. |
| `kevin_pressure_tof_head` | Pressure A2 + VL6180X B1 + known-good head BHI360/BMM350 B2 | Head verified and streamed independently on 8 Dec. New three-sensor candidate incorporates verify-before-boot and a single boot attempt; full combined acceptance pending. |

Neither target uses a chest IMU. Do not connect it. Do not attach a device at 0x29 on B2 alongside the ToF at 0x29.

## Hardware

| Connector | Version 1 | Version 2 | Bus / 7-bit I2C address |
| --- | --- | --- | --- |
| A1 | Empty | Empty | SERCOM1 |
| A2 | MCP3426 pressure ADC | Same | SERCOM1 PA16 SDA / PA17 SCL; 0x68 |
| B1 | VL6180X | Same | SERCOM2 PA12 SDA / PA13 SCL; 0x29 |
| B2 | Empty | Known-good HEAD IMU | SERCOM2; BHI360 0x28, BMM350 0x14 |
| Backbone | Disconnected | Disconnected | Not used |

Both buses run at 100 kHz. Feather M0 Express is the PlatformIO build target, not the physical board model. Use verified keyed harnesses and confirm actual supply/pin order and ToF breakout voltage compatibility. Remove **all power** before any wiring change. A2 was repaired; inspect solder joints and confirm no shorts. Never hotplug. USB serial 115200 baud, 8-N-1.

## Setup

Install Git, Python 3.9+ and PlatformIO (VS Code extension or CLI). In a fresh checkout:
```powershell
git clone --branch handoff/sensorhub-integration --single-branch https://github.com/GabrielleOlivia/K.E.V.I.N.git KEVIN-Handoff
cd KEVIN-Handoff\hardware\sensorhub\samd21-pressure-a2-tof-b2
$pio = "$env:USERPROFILE\.platformio\penv\Scripts\platformio.exe"
if (!(Test-Path $pio)) { $pio = (Get-Command pio -ErrorAction Stop).Source }
$target = 'kevin_pressure_tof'
& $pio run -e $target
if ($LASTEXITCODE -ne 0) { throw 'Build failed' }
& $pio device list
```
For version 2 instead, run the pinned Bosch installer and select the other target:
```powershell
py -3 scripts/vendor_bhi360_four.py
if ($LASTEXITCODE -ne 0) { throw 'Bosch SDK install failed' }
$target = 'kevin_pressure_tof_head'
& $pio run -e $target
if ($LASTEXITCODE -ne 0) { throw 'Build failed' }
```
Upload the chosen firmware to the verified SensorHub port with other serial programs closed. For first flash keep modules disconnected; power down completely before attaching the selected fixture. Change COM3 to the actual USB port.
```powershell
& $pio run -e $target -t upload --upload-port COM3
if ($LASTEXITCODE -ne 0) { throw 'Upload failed' }
& $pio device monitor -p COM3 -b 115200 --eol CRLF -f send_on_enter -f log2file
```

## Manual startup — enter one command and Enter at a time

**Version 1:** `h`, `c`, `i`, `s`, `g`. Check the scan before sending g: A2 only 0x68, B-side only 0x29. Both targeted ACKs must be present. The old banner and diagnostic labels say B2; they refer to the shared B-side bus. The ToF is physically **B1**. Confirm model ID B4 and TOF_READY. To diagnose separately use a (pressure only) or b (ToF only) on a fresh cold boot with only that module connected.

**Version 2:** `h`, `c`, `i`, `i`, `s`, `m`, `g`. Both scans must report THREE_SCAN_OK consecutive=2, with A only 0x68 and B exactly 0x14,0x28,0x29. HEAD_IMU_IDS_OK required before m. Send m only once and proceed to g only after IMU_VERIFIED role=head, kernel 2380 and HEAD_IMU_READY. Stop if a fault occurs; save the first error. No chest firmware is uploaded. g starts pressure and ToF; head samples may already appear after m. Do not treat head XYZ as a measured relative neck angle (no physical chest reference).

`p` toggles pressure/ToF acquisition pause/resume; head sampling can continue in version 2. `h` shows help. To change configuration power down, change the fixture, and start again. Stop on unexpected addresses, failed IDs, PINMAP/PINMUX errors, held lines, hot components or hung monitor.

## App interface (same data record format in both versions)

Open the SensorHub USB serial port at 115200 baud and read complete newline-delimited lines. No CAN required. Only one program can own the serial port at a time; close PlatformIO monitor before the app opens it. Start the session using the same staged commands and check their responses, or have the operator use the app's serial console. Do not blindly send m/g without preflight. The app should offer explicit startup/arm controls; send ASCII commands with a newline and wait for the corresponding responses. If USB reconnects, discard partial lines, clear cached readings, and rerun setup as needed. A timestamp can reset after MCU reboot or wrap at 2^32 milliseconds.

Illustrative records (not a new bench capture):
```text
# pressure,t_ms=1234,raw_adc=2538,valid=1,pressure_calibrated=0
# tof,t_ms=1250,raw_mm=38,err=0,valid=1
# accel,t_ms=1260,sensor=head,x_raw=-44,y_raw=-103,z_raw=4094,valid=1
# tof,t_ms=1500,raw_mm=255,err=6,valid=0
```
| Record prefix | Fields | Meaning |
| --- | --- | --- |
| # pressure, | t_ms, raw_adc, valid, pressure_calibrated | Signed ADC counts, not kPa/cmH2O, flow or volume. No baseline is supplied by these targets. |
| # tof, | t_ms, raw_mm, err, valid | Raw distance in mm. Accept only valid=1, err=0 and raw_mm != 255. |
| # accel, | t_ms, sensor, x_raw, y_raw, z_raw, valid | Head raw acceleration counts; available only in version 2. |
| other # lines | diagnostics / fault text | Preserve for troubleshooting, not numeric data. |

Parse by prefix and key name, not column order; all fields after prefix are key=value. Records are asynchronous (not one synchronized packet). Version 1 nominal scheduling is ~4 Hz for each stream; version 2 pressure starts every 150 ms, ToF every 100 ms and head serial output is rate-limited to about 10 Hz. Actual timing depends on I2C/loop scheduling. Track the host's monotonic receipt time separately for each channel. Do not use stale readings as live; a suggested initial app stale threshold is 1 s, to tune after measuring actual intervals. A fault or invalid frame marks that channel unavailable immediately. No pressure or IMU fault frame is guaranteed for every failed read, so also enforce the stale timer. Never replace missing data with zero or a simulated measurement unless visibly labelled synthetic.

See [examples/serial_reader.py](examples/serial_reader.py) for a minimal parser and serial reader. It is intentionally app-language independent at the protocol level; the Python sample is not a replacement for the teammate's application or an automatic startup controller. To use it, run the gated commands in the same session through its interactive stdin console. For integration into your own app, import parse_line and implement the same startup/freshness checks. Use `py -3 -m pip install pyserial` if needed.

To run the example after closing PlatformIO Serial Monitor:
```powershell
py -3 examples/serial_reader.py --self-test
py -3 -m pip install pyserial
py -3 examples/serial_reader.py COM3
```
The decoder's eight self-tests passed on a host copy whose Git blob hash matched the committed script exactly. The USB console itself has not been tested with the physical hub during this handoff.

## Develop without hardware

Use the [synthetic stream generator](examples/mock_stream.py) while the SensorHub is unavailable. It produces the exact record shapes used by both firmware targets, with clearly marked synthetic data. No USB connection, firmware or pyserial installation is required.

From this PlatformIO directory:
```powershell
py -3 examples/mock_stream.py --version 1 --seconds 30 > mock-v1.log
py -3 examples/mock_stream.py --version 2 --seconds 30 --faults > mock-v2.log
py -3 examples/mock_stream.py --version 1 --realtime --faults
py -3 examples/mock_stream.py --self-test
```

Read the saved file in your app or launch the Python generator as a subprocess and consume stdout instead of serial input. Keep the application visibly in SIMULATION mode; never mix mock and physical readings. The --faults option introduces invalid ToF frames, missing pressure samples and (version 2) missing head samples. Use these to exercise invalid/stale handling. Mock input is a data-stream fixture, not a simulator of the firmware startup commands or hardware timing.

The [GitHub Actions build checks](https://github.com/GabrielleOlivia/K.E.V.I.N/actions) are intended to compile both target environments and run the decoder and mock-stream tests. Check the latest run for this branch before treating a build as verified. No Actions test proves physical sensor acquisition.

## Acceptance checklist before calling a build working

- Version 1: after separate sensor checks and combined scan, collect >=30 s of simultaneous **valid** pressure and ToF samples. Apply a gentle known pressure change and move a matte white target between ~30 and 60 mm. Both streams must respond; reject invalid 255 mm / nonzero error frames, investigate dropouts. Pressure counts are not calibrated.
- Version 2: repeat version 1 checks, plus successful head verification/kernel, then tilt head gently and observe changing XYZ while the other streams remain valid. Record >=30 s together. Stop on any IMU fault; don't retry m.
- Save raw logs with commit, target, physical wiring, and serial port. A build/flash pass or an I2C ACK is not sufficient. Current repaired connector and combined setup must pass independently.
- If version 2 is not ready, use version 1 for the app integration. Missing head data must stay missing.

## Source and history

- `src/main_pressure_tof_handoff.cpp` + `include/vl6180x_bench_20261122.h`: preserved November bench implementation.
- `src/main_three_handoff.cpp` + `include/vl6180x.h`: three-sensor candidate with verification gate and no repeat head boot.
- `platformio.ini`: two teammate targets at the bottom, version 1 default. Other environments retained for developers/historical reproduction, not needed by app developer.
- [November two-sensor bench record](BENCH_PROGRESS_2026-11-22.md).
- [December IMU audit](IMU_UPLOAD_AUDIT.md), including the working head and suspect chest evidence.
- The new handoff targets have not been independently compiled or physically tested as part of this cleanup; run the checks above. No production or clinical claims.
