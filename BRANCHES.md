# Branch guide

| Branch | Purpose |
| --- | --- |
| [`main`](https://github.com/GabrielleOlivia/K.E.V.I.N/tree/main) | Project landing page, supported firmware and offline applications. Start here for a new checkout. |
| [`handoff/sensorhub-integration`](https://github.com/GabrielleOlivia/K.E.V.I.N/tree/handoff/sensorhub-integration) | Application integration and firmware checks. Both configurations live in one [PlatformIO project](hardware/sensorhub/samd21-pressure-a2-tof-b2/platformio.ini). |
| [`feature/imu-verified-upload-isolation-2026-12-08`](https://github.com/GabrielleOlivia/K.E.V.I.N/tree/feature/imu-verified-upload-isolation-2026-12-08) | [BHI360 isolation work](https://github.com/GabrielleOlivia/K.E.V.I.N/blob/940b715378380ef0d254a700591d6c343cac9818/hardware/sensorhub/samd21-pressure-a2-tof-b2/IMU_UPLOAD_AUDIT.md) and diagnostic sources. Keep separate from the application builds. |

Start changes to the sensor interface on the handoff branch. Run both builds and offline checks before promoting changes to `main`. Preserve the USB record fields and missing-data behavior. Capture separate physical evidence before reporting bench acceptance.

## Earlier work

The [history index](docs/history.md) maps the 41 earlier branch names to exact snapshots. For bench findings use the [engineering notes](docs/engineering.md). If an existing clone still lists retired remote branches, `git fetch origin --prune --tags` refreshes its remote references and downloads the archives. Local development branches remain in place.

The [original pressure firmware](https://github.com/GabrielleOlivia/K.E.V.I.N/blob/ebab6df89d7fffd9cad036b663a8db6e207929dc/src/main.cpp) and [September CSV logger](https://github.com/GabrielleOlivia/K.E.V.I.N/blob/80d4b6915a86d1c64f27daf8a2a1b0bb9d1dfbf2/src/main.cpp) used different serial formats. The scenario lab retains the latter as a [regression fixture](integration/firmware/pressure_legacy). Run the [current USB examples](hardware/sensorhub/samd21-pressure-a2-tof-b2/HANDOFF.md#develop-without-hardware) for application development.
