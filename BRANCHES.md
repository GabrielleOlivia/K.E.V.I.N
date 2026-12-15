# Branch guide — 15 December 2026

For normal teamwork, use **main** as the project landing page and **handoff/sensorhub-integration** for sensor/app integration. The latter has both firmware versions; no extra branch per sensor combination.

| Branch | Purpose |
| --- | --- |
| [main](https://github.com/GabrielleOlivia/K.E.V.I.N/tree/main) | Project landing page; original history retained |
| [handoff/sensorhub-integration](https://github.com/GabrielleOlivia/K.E.V.I.N/tree/handoff/sensorhub-integration) | Current app-facing firmware targets and protocol |
| [backup/working-pressure-a2-tof-b1-2026-11-22](https://github.com/GabrielleOlivia/K.E.V.I.N/tree/backup/working-pressure-a2-tof-b1-2026-11-22) | Historical pressure/ToF bench baseline; preserve |
| [feature/imu-verified-upload-isolation-2026-12-08](https://github.com/GabrielleOlivia/K.E.V.I.N/tree/feature/imu-verified-upload-isolation-2026-12-08) | Corrected boot diagnostic and failed-chest evidence; preserve |
| [feature/restored-a2-four-sensors-2026-12-08](https://github.com/GabrielleOlivia/K.E.V.I.N/tree/feature/restored-a2-four-sensors-2026-12-08) | Repair and four-sensor research; not app-ready |
| [feature/three-sensor-head-b2-2026-12-01](https://github.com/GabrielleOlivia/K.E.V.I.N/tree/feature/three-sensor-head-b2-2026-12-01) | Historical source for three-sensor candidate |

Other branches contain earlier diagnostics, STM32 work, host simulator/UI variants and pressure research. They are **not prerequisites for app integration**. They have not been deleted or force-pushed, and some may belong to teammates or contain unmerged work.

Before pruning a branch, obtain agreement from the team, record its full tip SHA and whether it is merged or contains unique commits, create a permanent archive tag pointing to that SHA, and verify the tag remotely. Never delete branches solely because their names appear old. Preserve bench logs and the working baseline. Remote deletion is not part of this handoff. The handoff branch retains earlier source files and environments for reproducibility; only its two named targets are intended for the teammate.
