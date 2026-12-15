# Historical snapshots

[Branch guide](../BRANCHES.md) · [Engineering notes](engineering.md)

On 15 December 2026 we archived **41 of 44 branches**. Each [remote tag](https://github.com/GabrielleOlivia/K.E.V.I.N/tags) uses the name `archive/2026-12-15/<original-branch>` and points directly to its original tip. The [archive run](https://github.com/GabrielleOlivia/K.E.V.I.N/actions/runs/49526058414) created the tags. Git and the GitHub API confirmed all 41 matches before the [retirement run](https://github.com/GabrielleOlivia/K.E.V.I.N/actions/runs/49526257059) removed the branches. Two pairs shared tips, so 41 names refer to 39 distinct commits.

The three maintained histories already covered 206 of the original 295 commits. The tags retain the other 89. **Outside** counts commits missing from the maintained histories at review time. Counts overlap where branches share history. Each snapshot link includes the full commit ID.

## Inspect a snapshot

From an existing clone, the following commands open the original pressure and ToF baseline in a separate folder. They leave the current checkout unchanged.

```powershell
git fetch origin --tags
git worktree add --detach ../KEVIN-November refs/tags/archive/2026-12-15/backup/working-pressure-a2-tof-b1-2026-11-22
```

## Pull requests

- [#1](https://github.com/GabrielleOlivia/K.E.V.I.N/pull/1) supplied the legacy CSV logger. The handoff already includes its history and the [scenario lab fixture](../integration/firmware/pressure_legacy) preserves its inputs.
- [#2](https://github.com/GabrielleOlivia/K.E.V.I.N/pull/2) changed baseline handling and introduced a pressure slider. [#3](https://github.com/GabrielleOlivia/K.E.V.I.N/pull/3) extended it with a Windows demo. Both use pressure-only CSV. No dashboard code was merged into the current SensorHub interface.

## Pressure and application prototypes

| Original branch | Snapshot | Outside | Work preserved |
| --- | --- | ---: | --- |
| `feature/pressure-logging` | [`80d4b6915`](https://github.com/GabrielleOlivia/K.E.V.I.N/tree/80d4b6915a86d1c64f27daf8a2a1b0bb9d1dfbf2) | 0 | CSV logger, bench capture and three-push plot · PR #1 |
| `feature/respiratory-slider-ui` | [`80b2396aa`](https://github.com/GabrielleOlivia/K.E.V.I.N/tree/80b2396aac30e96e462609088eb53cd603e4921c) | 9 | Manual calibration and Flask sliders · PR #2 |
| `feature/pressure-demo-dashboard` | [`03a8af31c`](https://github.com/GabrielleOlivia/K.E.V.I.N/tree/03a8af31c4b360456947a810fa9c132b50ac0687) | 22 | Windows launchers and presentation dashboard · PR #3 |
| `feature/interactive-sensor-integration` | [`36865ad7f`](https://github.com/GabrielleOlivia/K.E.V.I.N/tree/36865ad7f6c23fbdc5c098905598b6cb29024d4d) | 0 | Sensor registry, serial adapter and interactive lab |
| `feature/patient-scenario-lab` | [`78ebe337c`](https://github.com/GabrielleOlivia/K.E.V.I.N/tree/78ebe337cf1098ab4bda519b1d5aba231baf1f6e) | 0 | Interactive patient scenarios and virtual airway controls |
| `feature/kevin-interactive-patient-simulator-v0.1` | [`e7165c393`](https://github.com/GabrielleOlivia/K.E.V.I.N/tree/e7165c393903eb8fc90f626be0eeb4c2bef0d8f9) | 0 | Initial standalone simulator |
| `feature/live-physical-sensors-v0.2` | [`f2a95c3d3`](https://github.com/GabrielleOlivia/K.E.V.I.N/tree/f2a95c3d3aec20fa375aa2e8ad3e9edb99d3d054) | 0 | Early live pressure and distance integration |
| `feature/live-simulator-v2-2026-12-01` | [`b937ba758`](https://github.com/GabrielleOlivia/K.E.V.I.N/tree/b937ba758844c411dadf0464ef46e29c1a4ff364) | 0 | Monitor with recorded bench replay |
| `feature/live-simulator-v3-physical-first-2026-12-01` | [`b3e3d02fa`](https://github.com/GabrielleOlivia/K.E.V.I.N/tree/b3e3d02fa830ce216c5b89a75be540a12540a397) | 0 | Physical-first UI, cadence display and optional audio |
| `feature/pressure-baseline-deadband-2026-12-01` | [`9d07bc57d`](https://github.com/GabrielleOlivia/K.E.V.I.N/tree/9d07bc57dc36ef7bec19bc6ed2814ee5814914a6) | 2 | Experimental ADC zero and deadband settings |

## SAMD21 pressure and distance

| Original branch | Snapshot | Outside | Work preserved |
| --- | --- | ---: | --- |
| `backup/working-pressure-a2-tof-b1-2026-11-22` | [`8df5f244b`](https://github.com/GabrielleOlivia/K.E.V.I.N/tree/8df5f244b16e74b4fb99fbaf75c8c1f9ad17aa9d) | 0 | Original A2 pressure and B1 distance baseline |
| `feature/samd21-a2-pressure-b1-tof-bench-2026-11-22` | [`8df5f244b`](https://github.com/GabrielleOlivia/K.E.V.I.N/tree/8df5f244b16e74b4fb99fbaf75c8c1f9ad17aa9d) | 0 | Same bench commit under its development name |
| `feature/samd21-vl6180x-tof-a1-diagnostic` | [`b76205ded`](https://github.com/GabrielleOlivia/K.E.V.I.N/tree/b76205ded0c3e2cc1d97c48853a0901ed3ab52fa) | 1 | VL6180X read-only identification and socket correction |
| `feature/samd21-vl6180x-a1-live-ranging` | [`0f58395ac`](https://github.com/GabrielleOlivia/K.E.V.I.N/tree/0f58395acc99bba6b018d9d7a4c18f991d7d5517) | 1 | Live ranging and corrected A2 test location |
| `feature/samd21-pressure-a2-tof-b1-live` | [`3f2e8e726`](https://github.com/GabrielleOlivia/K.E.V.I.N/tree/3f2e8e7268694c24143381792b06160302ce5ef4) | 0 | Early B1 live test and A2 address failure |
| `feature/samd21-pressure-a2-tof-b2-diagnostic` | [`becb92ffb`](https://github.com/GabrielleOlivia/K.E.V.I.N/tree/becb92ffba26a5259b5919c555f6bc35d2302245) | 0 | B2 connector map and two-bus diagnostic |
| `review/samd21-a2-b2-bench` | [`d58f48120`](https://github.com/GabrielleOlivia/K.E.V.I.N/tree/d58f481205af6a81543e5e65b624cb18f2f20a74) | 0 | Staged bench review and failed pressure ACK |
| `feature/samd21-a2-pressure-b1-tof-a1-bhi360-probe` | [`7d32bba69`](https://github.com/GabrielleOlivia/K.E.V.I.N/tree/7d32bba69bb42ca62606eb4fb2ffed558f6ceccc) | 8 | Read-only BHI360 probe on A1 with A2 and B1 |
| `checkpoint/three-module-i2c-scan-2026-11-23` | [`3f68afd40`](https://github.com/GabrielleOlivia/K.E.V.I.N/tree/3f68afd405d2f0e13cc73d9c71afe46a280b064b) | 0 | Three-module address scan |
| `feature/backbone-pressure-probe-2026-12-07` | [`2a947ba55`](https://github.com/GabrielleOlivia/K.E.V.I.N/tree/2a947ba55f825090b93da23972ca237dea1c88ab) | 0 | Guarded Backbone pressure probe |

## Motion and multi-sensor work

| Original branch | Snapshot | Outside | Work preserved |
| --- | --- | ---: | --- |
| `feature/bhi360-imu-diagnostics` | [`473a17f0c`](https://github.com/GabrielleOlivia/K.E.V.I.N/tree/473a17f0c23db55117245ca68d1b6c27a134b8d4) | 0 | First read-only IMU probe |
| `feature/dual-bhi360-motion` | [`936294c45`](https://github.com/GabrielleOlivia/K.E.V.I.N/tree/936294c4524345507f25228a0145bc2d307f6ff1) | 0 | Dual motion, crash dump and decoder correction |
| `feature/pressure-imu-integration` | [`03a65522e`](https://github.com/GabrielleOlivia/K.E.V.I.N/tree/03a65522e06b0915706659098e8c5c3e056e4a79) | 0 | Shared-bus diagnostics and firmware image inspection |
| `feature/b2-second-imu-xyz-test-2026-11-23` | [`aef08a1a6`](https://github.com/GabrielleOlivia/K.E.V.I.N/tree/aef08a1a681b89f11737f24517a9b3ec0d4157b5) | 0 | B2 identification and 32-byte read fix |
| `feature/four-sensor-live-integration-2026-11-23` | [`f54e1b2ad`](https://github.com/GabrielleOlivia/K.E.V.I.N/tree/f54e1b2ad5f1d94682aedd7594f72badbf9a0160) | 0 | Four-module data path and virtual patient response |
| `diagnostic/four-sensor-i2c-2026-11-30` | [`ae336c58b`](https://github.com/GabrielleOlivia/K.E.V.I.N/tree/ae336c58ba3c028a72742469800bb0aa34260edd) | 0 | Independent dual-bus address scanner |
| `feature/three-sensor-head-b2-2026-12-01` | [`b937ba758`](https://github.com/GabrielleOlivia/K.E.V.I.N/tree/b937ba758844c411dadf0464ef46e29c1a4ff364) | 0 | Head-only three-module experiment and earlier monitor |
| `feature/four-sensors-backbone-2026-12-07` | [`d34575b50`](https://github.com/GabrielleOlivia/K.E.V.I.N/tree/d34575b508a1f2aeb68d4d2405450c892c6d24fa) | 0 | Backbone experiment and boot diagnostics |
| `feature/chest-a1-isolated-diagnostic-2026-12-07` | [`47e4ef8e9`](https://github.com/GabrielleOlivia/K.E.V.I.N/tree/47e4ef8e9e8e32d53cfeb2fc64836bd01d200280) | 1 | Early isolated A1 test, before the verification fix |
| `feature/dual-imu-tof-no-pressure-2026-12-07` | [`83754ef23`](https://github.com/GabrielleOlivia/K.E.V.I.N/tree/83754ef231e5d773264fc827c119021c8a247cf0) | 0 | Two IMUs and distance, with pressure disconnected |
| `feature/restored-a2-four-sensors-2026-12-08` | [`b1ca4bcd9`](https://github.com/GabrielleOlivia/K.E.V.I.N/tree/b1ca4bcd9994eac4d1a787da2a797ae3e8c2f9c9) | 14 | A2 repair evidence, four-sensor variant and host tests |
| `feature/imu-ab-swap-test-2026-12-07` | [`9262e778c`](https://github.com/GabrielleOlivia/K.E.V.I.N/tree/9262e778c195d96d3f943f32637b79dc1d90e2a8) | 0 | Port swap and head control |
| `feature/imu-chest-first-crc-debug-2026-12-08` | [`d37e0e3d9`](https://github.com/GabrielleOlivia/K.E.V.I.N/tree/d37e0e3d9b56222f9890453359b30e98676af540) | 0 | Chest-first comparison, CRC and transport diagnostics |

## STM32F405 investigations

| Original branch | Snapshot | Outside | Work preserved |
| --- | --- | ---: | --- |
| `feature/stm32f405-sensorhub-bringup` | [`03ce42cd4`](https://github.com/GabrielleOlivia/K.E.V.I.N/tree/03ce42cd4e9597d064f5c7a0802ff99db0c2271c) | 3 | MicroMod heartbeat and pin mapping |
| `feature/stm32f405-pressure-tof-integration` | [`e7062e78e`](https://github.com/GabrielleOlivia/K.E.V.I.N/tree/e7062e78e12f10da0f75930529ebbbf7f6157226) | 15 | Distance-first integration with pressure disabled |
| `feature/stm32f405-pressure-tof-live-bench` | [`732479bec`](https://github.com/GabrielleOlivia/K.E.V.I.N/tree/732479bec89b5ffa8e6d05ef176da7a108935d23) | 21 | Two-bus measurements and intermittent pressure loss |
| `feature/stm32f405-pressure-porta-probe` | [`2060534b7`](https://github.com/GabrielleOlivia/K.E.V.I.N/tree/2060534b71e97bb16f8510efc0b6889230a14969) | 21 | Guarded Port A probe and supply requirements |
| `feature/stm32f405-pressure-shared-i2c1-test` | [`c46e64ef1`](https://github.com/GabrielleOlivia/K.E.V.I.N/tree/c46e64ef12b6784138bd4b34fa6c132871e516ed) | 26 | Shared I²C1 routing |
| `feature/stm32f405-pressure-only-porta-lower` | [`1341cc7f8`](https://github.com/GabrielleOlivia/K.E.V.I.N/tree/1341cc7f8fa87b6279ef886080070fcf15cf6cb1) | 30 | Lower connector ADC-only experiment |
| `feature/stm32f405-pressure-only-porta-lower-bench` | [`31a9dc5a4`](https://github.com/GabrielleOlivia/K.E.V.I.N/tree/31a9dc5a4d76ee103d3a8909a7a334c3c0b9a2c9) | 32 | Enabled lower connector test |
| `feature/stm32f405-pressure-only-porta-upper-bench` | [`bedb9d779`](https://github.com/GabrielleOlivia/K.E.V.I.N/tree/bedb9d77994613d1f4cf8fd9b9806a5ccdb49a24) | 34 | Upper connector variant |
