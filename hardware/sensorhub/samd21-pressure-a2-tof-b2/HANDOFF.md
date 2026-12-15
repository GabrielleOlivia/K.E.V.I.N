# SensorHub application guide

[Project home](../../../README.md) · [PlatformIO configuration](platformio.ini) · [Bench evidence](../../../docs/engineering.md) · [Build results](https://github.com/GabrielleOlivia/K.E.V.I.N/actions/workflows/sensorhub-handoff.yml)

Both builds support the same pressure and distance records. Version 2 adds head acceleration. **Keep the chest board disconnected in both versions.** The current combined build still needs a physical test.

## Setup

For an isolated checkout on Windows, run the following in PowerShell. If you already have this branch, start in its project directory. Keep the same terminal for the examples below.

```powershell
git clone --branch handoff/sensorhub-integration --single-branch https://github.com/GabrielleOlivia/K.E.V.I.N.git KEVIN-Handoff
cd KEVIN-Handoff/hardware/sensorhub/samd21-pressure-a2-tof-b2
```

Use Python 3.10+ and Git. The examples below use `py -3` on Windows. Substitute `python3` on Linux or the Raspberry Pi.

## Develop without hardware

[The generator](examples/mock_stream.py) writes a synthetic header, measurements and optional diagnostics to stdout. Capture lines as ASCII or read them from a subprocess. PowerShell 5.1 can write UTF-16 with `>`, so specify ASCII for log files.

```powershell
py -3 examples/serial_reader.py --self-test
py -3 examples/mock_stream.py --self-test
py -3 examples/mock_stream.py --version 1 --seconds 30 | Set-Content -Encoding ascii mock-v1.log
py -3 examples/mock_stream.py --version 2 --seconds 30 --faults | Set-Content -Encoding ascii mock-v2.log
py -3 examples/mock_stream.py --version 2 --seconds 12 --faults --realtime
```

A minimal Python consumer from this directory can read either saved file.

```python
from examples.serial_reader import parse_line

with open("mock-v2.log", "rb") as stream:
    for line in stream:
        sample = parse_line(line)
        if sample is None:
            print("diagnostic", line.decode("ascii").strip())
        elif sample["valid"]:
            print(sample["kind"], sample["t_ms"], sample)
        else:
            print(sample["kind"], "unavailable")
```

Keep the source labelled **SIMULATION** for the entire session. Use `--realtime` for wall-clock freshness tests. In a 12-second fault run expect invalid distance at 3–4.5 s, a pressure gap at 6–8 s and, in version 2, a head gap at 9–11.5 s. Check that the application clears and recovers each affected channel independently. The generator does not emulate startup commands or hardware timing.

## USB records

Open one USB serial connection at **115200 baud, 8 data bits, no parity, 1 stop bit**. Buffer ASCII until LF and accept CRLF. Retain the leading `# `. The following lines illustrate the format.

```text
# pressure,t_ms=1234,raw_adc=2538,valid=1,pressure_calibrated=0
# tof,t_ms=1250,raw_mm=38,err=0,valid=1
# accel,t_ms=1260,sensor=head,x_raw=-44,y_raw=-103,z_raw=4094,valid=1
# tof,t_ms=1500,raw_mm=255,err=6,valid=0
```

| Prefix | Required fields after the prefix | Consumer behavior |
| --- | --- | --- |
| `# pressure,` | `t_ms, raw_adc, valid, pressure_calibrated` | Signed ADC counts. Both targets set `pressure_calibrated=0`. Version 2 flags clipped rails with `valid=0,reason=adc_rail_clipped`. |
| `# tof,` | `t_ms, raw_mm, err, valid` | Accept distance in mm only when `valid=1`, `err=0` and `raw_mm != 255`. |
| `# accel,` | `t_ms, sensor, x_raw, y_raw, z_raw, valid` | Version 2 only. Require `sensor=head`. XYZ values are signed raw counts. |

- Parse by prefix and key. Records are asynchronous. Version 1 schedules both streams every 250 ms. Version 2 schedules pressure every 150 ms, distance every 100 ms and prints head data at up to about 10 Hz. Actual intervals can vary.
- [`parse_line`](examples/serial_reader.py) accepts strings or bytes. It returns a dictionary with `kind` and typed fields, or `None` for a diagnostic or malformed line. Preserve diagnostics for troubleshooting. The example USB console outputs parsed JSON on stdout and diagnostic text on stderr. The device itself emits the text format above.
- Mark a channel unavailable immediately on an invalid frame or a corresponding fault. Track each channel's last valid receipt with a host monotonic clock. Start with a 1 s stale timeout and tune it after measuring intervals. Data loss can occur without a fault frame. Never fill gaps with zero, a previous reading or an unlabelled synthetic value.
- `t_ms` is an unsigned 32-bit device timestamp. It can wrap or restart. On disconnect or reboot discard partial lines, clear readings and repeat the operator checks. Keep version 1 head data unavailable.

## Build the firmware

Git and PlatformIO Core 6.1.18 match the [build workflow](../../../.github/workflows/sensorhub-handoff.yml). The SAMD21 uses the Feather M0 Express build definition, Arduino and `atmelsam@9.0.0`. The first build downloads packages. These commands only compile.

```powershell
py -3 -m pip install platformio==6.1.18
py -3 -m platformio run -e kevin_pressure_tof
```

Version 1 requires no Bosch SDK. For version 2 run the [pinned installer](scripts/vendor_bhi360_four.py) before building. It checks Bosch SensorAPI v2.3.1, commit `d8eb7711d3058634656f54eb12e69ed5fd73d436`, the 82,648-byte lite image and the staged sources. The build rechecks the digest. Generated dependencies stay under `lib/BHI360Vendor/`.

```powershell
py -3 scripts/vendor_bhi360_four.py
if ($LASTEXITCODE -ne 0) { throw 'Bosch SDK verification failed' }
py -3 -m platformio run -e kevin_pressure_tof_head
```

Each build writes `.pio/build/<environment>/firmware.bin`. Copy the first binary outside `.pio` before installing the Bosch SDK if you need both locally. PlatformIO can clear earlier builds when libraries change. The Actions artifact keeps one folder per target.

For VS Code, open the folder containing [this platformio.ini](platformio.ini). On a host with GCC and G++, run `python tests/imu_upload/test_imu_upload.py -v` after installing the SDK. It tests the isolated audit sketch on a simulated bus.

## Physical ports

| Socket | Version 1 | Version 2 | Bus and 7-bit addresses |
| --- | --- | --- | --- |
| A1 | Empty | Empty | SERCOM1 |
| A2 | MCP3426 pressure ADC | Same | SERCOM1, PA16 SDA / PA17 SCL, `0x68` |
| B1 | VL6180X distance | Same | SERCOM2, PA12 SDA / PA13 SCL, `0x29` |
| B2 | Empty | Known-good head only | SERCOM2, BHI360 `0x28` and BMM350 `0x14` |
| Backbone | Empty | Empty | Unused |

Both buses run at 100 kHz. The version 1 banner and B-side labels say B2 for historical reasons. **The ToF is physically on B1.** The replacement chest assembly would conflict with `0x29` on that bus. Remove all power before changing the fixture. Verify the repaired A2 joints, harness orientation, supply and logic compatibility before powering the hub.

## Operator startup

Only use this sequence later with an identified, correctly prepared hub. Close other serial tools. For the optional console install `pyserial`, then replace COM3 with the verified port.

```powershell
py -3 -m pip install pyserial==3.5
py -3 -m serial.tools.list_ports
py -3 examples/serial_reader.py COM3
```

Send **one ASCII command followed by a newline** and check the response before continuing. Never send a timed batch. Stop on a pin or bus fault, unexpected address, failed ID or failed verification. Save the first error.

| Stage | Version 1 · `kevin_pressure_tof` | Version 2 · `kevin_pressure_tof_head` |
| --- | --- | --- |
| Identify | `h` for help, then `c` to select both buses | Same |
| Scan | `i` once. Expect A only `0x68` and B only `0x29`. | `i` twice. Expect A only `0x68`, B exactly `0x14,0x28,0x29` and consecutive counts 1 then 2. |
| Preflight | `s` to confirm both ACKs | `s` to confirm both sensor paths and `HEAD_IMU_IDS_OK` |
| Head | Skip this stage | Send `m` **once**. Require `IMU_VERIFIED role=head`, `IMU_KERNEL role=head version=2380` and `HEAD_IMU_READY` before proceeding. Never retry a failed boot. |
| Acquire | `g` starts pressure and distance. Confirm model `0xB4` and `TOF_READY`. | Same. Head samples can start after `m`. |
| Pause | `p` toggles pressure and distance | Same. Head sampling may continue. |

## Bench acceptance

1. After separate sensor checks, capture at least 30 seconds with valid pressure and distance together. Check response to controlled pressure and a matte target moving between about 30 and 60 mm. Record dropouts and invalid frames.
2. Repeat with the verified head on B2. Require the full startup sequence, all three valid streams together for at least 30 seconds and changing XYZ during gentle movement. Stop on any IMU fault.
3. Save raw lines, commit SHA, environment, port and physical layout. Review the [prior observations](../../../docs/engineering.md) separately from this run. A successful build, address ACK or isolated head test cannot establish combined acceptance.
