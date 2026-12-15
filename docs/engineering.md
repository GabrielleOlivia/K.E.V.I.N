# SensorHub engineering notes

[Application guide](../hardware/sensorhub/samd21-pressure-a2-tof-b2/HANDOFF.md) · [Branch snapshots](history.md) · [Build workflow](../.github/workflows/sensorhub-handoff.yml)

## Signal path

The ModularSim SAMD21 uses independent 100 kHz I²C buses. On SERCOM1, the MCP3426 on A2 digitizes the pressure signal. On SERCOM2, the VL6180X on B1 shares the bus with the optional B2 head assembly. USB carries independent, timestamped lines at 115200 baud. The host tracks freshness per channel. This path requires no CAN adapter.

| Input | Address | Firmware output | Interpretation |
| --- | --- | --- | --- |
| A2 · PA16/PA17 | `0x68` | `# pressure,` | Raw ADC counts. The [transducer notes](https://github.com/GabrielleOlivia/K.E.V.I.N/blob/9d07bc57dc36ef7bec19bc6ed2814ee5814914a6/hardware/sensorhub/samd21-pressure-a2-tof-b2/PRESSURE_BASELINE_CLASSIFICATION_2026-12-01.md) identify a fitted MPXV5010GP despite different board text. No conversion to flow or delivered volume. |
| B1 · PA12/PA13 | `0x29` | `# tof,` | Raw target distance in mm. Reject error frames and 255 mm. |
| B2 · PA12/PA13 | `0x28` and `0x14` | `# accel,` | Version 2 uses the head board only. No physical chest reference is available for a relative angle. |

## Bench evidence

These records refer to earlier fixtures. Follow the [acceptance checklist](../hardware/sensorhub/samd21-pressure-a2-tof-b2/HANDOFF.md#bench-acceptance) for each current build.

| Date in 2026 | Evidence | Limit |
| --- | --- | --- |
| 22 Sep | [Pressure capture](https://github.com/GabrielleOlivia/K.E.V.I.N/blob/80d4b6915a86d1c64f27daf8a2a1b0bb9d1dfbf2/data/pressure_20260922_145124.txt) and [three-push plot](https://github.com/GabrielleOlivia/K.E.V.I.N/blob/80d4b6915a86d1c64f27daf8a2a1b0bb9d1dfbf2/plots/pressure_20260922_145124_three_push.png) | Legacy pressure-only CSV. The [initial proof of concept](https://github.com/GabrielleOlivia/K.E.V.I.N/blob/ebab6df89d7fffd9cad036b663a8db6e207929dc/README.md) predates this logger. |
| 16–17 Nov | [Older chest crash dump](https://github.com/GabrielleOlivia/K.E.V.I.N/blob/936294c4524345507f25228a0145bc2d307f6ff1/hardware/imu/dual-motion/diagnostics/2026-11-16-chest-crash-v0.8.md) and [STM32F405 bench notes](https://github.com/GabrielleOlivia/K.E.V.I.N/blob/732479bec89b5ffa8e6d05ef176da7a108935d23/hardware/sensorhub/stm32f405-pressure-tof/README.md) | Earlier PCB and controller experiments. Keep separate from the replacement chest results. |
| 22 Nov | [Pressure and ToF together](https://github.com/GabrielleOlivia/K.E.V.I.N/blob/8df5f244b16e74b4fb99fbaf75c8c1f9ad17aa9d/hardware/sensorhub/samd21-pressure-a2-tof-b2/BENCH_PROGRESS_2026-11-22.md) · [original source](https://github.com/GabrielleOlivia/K.E.V.I.N/blob/8df5f244b16e74b4fb99fbaf75c8c1f9ad17aa9d/hardware/sensorhub/samd21-pressure-a2-tof-b2/src/main.cpp) · [original driver](https://github.com/GabrielleOlivia/K.E.V.I.N/blob/8df5f244b16e74b4fb99fbaf75c8c1f9ad17aa9d/hardware/sensorhub/samd21-pressure-a2-tof-b2/include/vl6180x.h) | Physical B1 despite the B2 text in the banner. Intermittent faults occurred. The default [source](../hardware/sensorhub/samd21-pressure-a2-tof-b2/src/main_pressure_tof_handoff.cpp) changes only the driver include name. |
| 1 Dec | [Older three-module run](https://github.com/GabrielleOlivia/K.E.V.I.N/blob/b937ba758844c411dadf0464ef46e29c1a4ff364/hardware/sensorhub/samd21-pressure-a2-tof-b2/THREE_MODULE_LIVE_ACCEPTANCE_2026-12-01.md) · [head motion](https://github.com/GabrielleOlivia/K.E.V.I.N/blob/b937ba758844c411dadf0464ef46e29c1a4ff364/hardware/sensorhub/samd21-pressure-a2-tof-b2/HEAD_IMU_MOTION_CHECK_2026-12-01.md) · [ToF startup fault](https://github.com/GabrielleOlivia/K.E.V.I.N/blob/b937ba758844c411dadf0464ef46e29c1a4ff364/hardware/sensorhub/samd21-pressure-a2-tof-b2/TOF_INIT_FAILURE_2026-12-01.md) | Earlier firmware and fixture. The newer boot sequence still needs combined acceptance. |
| 7–8 Dec | [Restored A2 and replacement board](https://github.com/GabrielleOlivia/K.E.V.I.N/blob/b1ca4bcd9994eac4d1a787da2a797ae3e8c2f9c9/hardware/sensorhub/samd21-pressure-a2-tof-b2/RESTORED_A2_FOUR_SENSORS_2026-12-08.md) · [port swap](https://github.com/GabrielleOlivia/K.E.V.I.N/blob/9262e778c195d96d3f943f32637b79dc1d90e2a8/hardware/sensorhub/samd21-pressure-a2-tof-b2/IMU_AB_SWAP_TEST.md) · [chest-first test](https://github.com/GabrielleOlivia/K.E.V.I.N/blob/d37e0e3d9b56222f9890453359b30e98676af540/hardware/sensorhub/samd21-pressure-a2-tof-b2/IMU_CHEST_FIRST_CRC_DIAGNOSTIC_2026-12-08.md) | The fault followed the replacement assembly. Successful scans alone do not demonstrate sustained operation. |
| 8 Dec | [Isolated A1 comparison and logs](https://github.com/GabrielleOlivia/K.E.V.I.N/blob/940b715378380ef0d254a700591d6c343cac9818/hardware/sensorhub/samd21-pressure-a2-tof-b2/IMU_UPLOAD_AUDIT.md) | Head verified, returned kernel 2380 and streamed XYZ. The replacement chest completed 96 bytes, then reported a data NACK at offset 96. Root cause remains open. |

## BHI360 verification

[Astra's correction](https://github.com/GabrielleOlivia/K.E.V.I.N/commit/d76260489d2546878573a7769d932cd4d560adfd) separates transfer completion from device verification. The [head target](../hardware/sensorhub/samd21-pressure-a2-tof-b2/src/main_three_handoff.cpp) waits for host-ready and verify-done, aborts on errors or timeout and permits one boot attempt. The chest failure occurred during transfer, before that gate. Do not retry the faulty board or connect it to either application configuration.

The [host regression](../hardware/sensorhub/samd21-pressure-a2-tof-b2/tests/imu_upload/test_imu_upload.py) exercises the original isolation sketch with the pinned Bosch C driver and simulated I²C. It covers 18 cases, including failed writes, CRC rejection, verification timeout and repeat attempts. It does not exercise the physical combined fixture.

## Build and test scope

- [SensorHub checks](https://github.com/GabrielleOlivia/K.E.V.I.N/actions/workflows/sensorhub-handoff.yml) build version 1 without Bosch, verify the pinned SDK, build version 2, test the parser, synthetic streams and isolated audit, then publish both binaries. [Run 49521793233](https://github.com/GabrielleOlivia/K.E.V.I.N/actions/runs/49521793233) is the original pre-cleanup result.
- [Host checks](https://github.com/GabrielleOlivia/K.E.V.I.N/actions/workflows/integration-host-tests.yml) cover the [scenario lab](../integration/README.md) and [monitor prototype](../simulation/live-monitor/README.md). Their older serial adapters have different startup assumptions. Use the [current decoder](../hardware/sensorhub/samd21-pressure-a2-tof-b2/examples/serial_reader.py) for the application.
- Six historical workflows run when their own definitions change on `main` or when selected manually under [Actions](https://github.com/GabrielleOlivia/K.E.V.I.N/actions). They check out the [diagnostic snapshot](https://github.com/GabrielleOlivia/K.E.V.I.N/tree/940b715378380ef0d254a700591d6c343cac9818) to keep their original projects and build environments available. They do not publish application builds.
