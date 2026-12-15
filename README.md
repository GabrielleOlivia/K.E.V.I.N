# K.E.V.I.N.

**Infant Advanced Life Support Monitor training simulator** · HAN Embedded Systems Engineering

The ModularSim SAMD21 SensorHub sends pressure, distance and optional head motion to a training application over USB. The application can use the same record format with a synthetic source while the hardware is away. This project is for manikin training only.

[Application guide](hardware/sensorhub/samd21-pressure-a2-tof-b2/HANDOFF.md) · [Firmware project](hardware/sensorhub/samd21-pressure-a2-tof-b2/platformio.ini) · [Bench evidence](docs/engineering.md) · [Builds](https://github.com/GabrielleOlivia/K.E.V.I.N/actions/workflows/sensorhub-handoff.yml) · [Branch guide](BRANCHES.md)

## Start without hardware

Run these commands from the repository root in PowerShell with Python 3.10 or newer. No packages, USB port or firmware installation are needed.

```powershell
cd hardware/sensorhub/samd21-pressure-a2-tof-b2
py -3 examples/serial_reader.py --self-test
py -3 examples/mock_stream.py --version 1 --seconds 3
py -3 examples/mock_stream.py --version 2 --seconds 12 --faults --realtime
```

On Linux, use `python3` in place of `py -3`. Feed the generator's stdout into the same line reader as USB. Keep **SIMULATION** visible. [The decoder](hardware/sensorhub/samd21-pressure-a2-tof-b2/examples/serial_reader.py) returns one typed record per measurement. The [integration guide](hardware/sensorhub/samd21-pressure-a2-tof-b2/HANDOFF.md) explains timestamps, fault handling and operator commands.

## Choose a SensorHub build

| PlatformIO environment | Physical connections | Evidence |
| --- | --- | --- |
| [`kevin_pressure_tof`](hardware/sensorhub/samd21-pressure-a2-tof-b2/src/main_pressure_tof_handoff.cpp) · default | MCP3426 pressure on **A2**, VL6180X distance on **B1** | Simultaneous raw samples in November, with intermittent faults. Recheck the repaired A2 connector. |
| [`kevin_pressure_tof_head`](hardware/sensorhub/samd21-pressure-a2-tof-b2/src/main_three_handoff.cpp) | Same sensors plus the known-good BHI360 head board on **B2** | Head verified in isolation. Combined bench acceptance is pending. |

Both builds use **115200 baud, 8-N-1**. Leave the faulty chest IMU disconnected. The historical folder name ends in `tof-b2`. The physical ToF connector is **B1** in both builds.

## Project map

| Goal | Where to start |
| --- | --- |
| Connect an application or build either target | [SensorHub handoff](hardware/sensorhub/samd21-pressure-a2-tof-b2/HANDOFF.md) on [the integration branch](https://github.com/GabrielleOlivia/K.E.V.I.N/tree/handoff/sensorhub-integration) |
| Try a six-channel scenario with no hardware | [Scenario lab](integration/README.md) · run `python -m kevin --mode simulate` from `integration/` |
| Inspect the monitor UI and replay a capture | [Monitor prototype](simulation/live-monitor/README.md) · choose **Recorded** or **Virtual** |
| Review the BHI360 fix, bench records and remaining tests | [Engineering notes](docs/engineering.md) |
| Find an earlier experiment or recover a snapshot | [History index](docs/history.md) |

The lab's legacy CSV and JSONL adapters are separate from the current [SensorHub line protocol](hardware/sensorhub/samd21-pressure-a2-tof-b2/HANDOFF.md#usb-records). Pressure is in raw counts. Distance and head acceleration alone cannot establish chest compression depth or relative neck angle.
