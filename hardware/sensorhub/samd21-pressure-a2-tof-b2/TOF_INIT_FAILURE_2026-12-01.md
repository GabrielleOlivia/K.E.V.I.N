# K.E.V.I.N. Three-module ToF initialization failure — 1 Dec 2026

**Hardware log from operator: actual recorded result, not a simulated output.**

Physical topology: A2 pressure MCP3426 at 0x68 on Bus A; B1 ToF VL6180X (0x29) and B2 BHI360+BMM350 head IMU (0x28/0x14) on Bus B; unused physical chest IMU, torso assumed stationary in desktop training model.

Observed same-day sensor stream after the user held pressure and head module steady and moved a hand above the ToF:

```text
# THREE_SCAN_OK consecutive=3
# IMU_ID role=head bhi=7A bmm=33 valid=1
# HEAD_IMU_IDS_OK
# HEAD_IMU_ALREADY_STARTED
# PRESSURE_PRESENT A2 0x68
# TOF_MODEL_ID value=0xB4 expected=0xB4 identified=1
# TOF_INIT_FAILED B1
# pressure,t_ms=354431,raw_adc=2504,valid=1,pressure_calibrated=0
# accel,t_ms=354460,sensor=head,x_raw=55,y_raw=-44,z_raw=4092,valid=1
# TOF_ABSENT B1 0x29
```

Pressure continued producing valid uncalibrated ADC readings around 2501..2505 and head IMU produced gravity-consistent stable XYZ readings while immobile. There are NO `# tof,t_ms=...` distance measurements in the supplied test; this does NOT show ability to detect a hand. Model-ID read 0xB4 shows VL6180X identity just before failure, but does NOT establish correct power, complete initialization or reliable ranging. Firmware had previously produced valid VL6180X ranging on this type of module in recorded 22 Nov separate pressure/ToF tests; same-time third-sensor coexistence remains unverified.

Analysis: The old VL6180X driver returned only boolean `tof.init()` and generic failure, with no stage or register diagnosis. After failure, the driver auto-probed repeatedly about every 2 seconds and reported address-level NACK. Possible (unproven) causes include cable or supply intermittency under operation, lost device state, or an I2C error during initialization writes. Do NOT infer software vs hardware root cause from `TOF_INIT_FAILED` alone.

Changes on the three-sensor feature branch:

- Preserve existing VL6180X init sequence/settings; no guesswork register changes.
- Instrument driver with init step, failing register, Wire transmission status (0=ACK, 2=address NACK, 3=data NACK, 4=other, 254=short read), and the reset-flag register value (255=unknown).
- On first `tof.init()` failure, report `# TOF_INIT_FAILED B1 stage=... reg=0x... wire_status=... fresh=...` and `# TOF_INIT_RETRY_DISABLED power_cycle_after_inspecting_log`.
- Latch that specific failure until MCU power-cycle so software does not repeatedly send writes to a device that may have become unresponsive.
- Existing verified live head accelerometer and A2 raw pressure measurements left intact.

**These patches have not been compiled or hardware-verified by the assistant.**

Operator next step: close COM3 reader, fetch `feature/three-sensor-head-b2-2026-12-01` into local branch, build `kevin_three_sensors`; only upload if SUCCESS. Check connector mapping and supply compatibility with all power off; connect USB, run `c`, `i`, `i`, `s`, `m`, and then `g` once. Save initial `TOF_*` lines immediately and check whether valid pressure and head accelerometer frames continue. Do not hot-plug or repeatedly issue `g` on failure. If ToF fails after the exact register/status message, test the ToF with the independent known-good bench routine with all supplies power-cycled and the head disconnected (power OFF before disconnect); consider connector continuity, 3.3-V supply and ground checks, and bus loading. A VL6180X model ID is necessary, not sufficient, for functional ranging.

Training infant manikin only; never use for actual patients or calibrate clinical thresholds based on this code.