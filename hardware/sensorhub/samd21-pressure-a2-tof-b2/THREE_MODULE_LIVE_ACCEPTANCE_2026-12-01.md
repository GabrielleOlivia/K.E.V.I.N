# K.E.V.I.N. three-module simultaneous acquisition milestone — 2026-12-01

**Status: ACHIEVED for a short training-simulator bench run.** Separate reliability/accuracy/calibration/pressure-response checks remain open.

## Physical arrangement

- Sensor A2, Bus A (SERCOM1): MCP3426 pressure ADC at `0x68`
- Sensor B1, Bus B (SERCOM2): ST VL6180X ToF at `0x29`, model ID `0xB4`
- Sensor B2, Bus B (SERCOM2): head role BHI360 (`0x28`) + BMM350 (`0x14`)
- No physical chest IMU. The later desktop simulation must clearly label any stationary-chest assumption; do not report an anatomical head-neck angle from one moving IMU alone.

## User-measured three-module run

The operator placed a target approximately 5 cm above B1 (not measured with a ruler), then moved the target up/down, leaving the pressure and head IMU stationary. The supplied 620-line PowerShell/Serial Monitor log includes frames from t_ms=298928 to 322408 (~23.5 seconds). Every entry below is based on the submitted log, not assumed.

| Stream | Frames | Valid frames | Values |
| --- | ---: | ---: | --- |
| B1 ToF | 230 | 212 (92.2%) | valid distance 32 to 190 mm, 18 invalid `err=13`, `raw_mm=255`, `valid=0` |
| A2 pressure | 154 | 154 (100%) | raw ADC 2486 to 2491, mean ~2488.27; `pressure_calibrated=0` |
| B2 head acceleration | 209 | 209 (100%) | X 165..176, Y 19..27, Z 4083..4096 raw, head stationary |

Valid B1 ranging occurred at ~100 ms intervals. Examples of a genuine movement:

```text
# pressure,t_ms=316087,raw_adc=2490,valid=1,pressure_calibrated=0
# tof,t_ms=316064,raw_mm=84,err=0,valid=1
# accel,t_ms=316069,sensor=head,x_raw=171,y_raw=23,z_raw=4093,valid=1
# tof,t_ms=316165,raw_mm=147,err=0,valid=1
# tof,t_ms=316270,raw_mm=255,err=13,valid=0
# tof,t_ms=316575,raw_mm=134,err=0,valid=1
# tof,t_ms=316678,raw_mm=82,err=0,valid=1
# tof,t_ms=316780,raw_mm=55,err=0,valid=1
```

In this run `err=13` occurred only when the target was being moved substantially farther than its initial 5-cm estimate, suggesting an out-of-range/algorithm rejection; the code properly marked those frames invalid, so `255` must never be treated as a measured range. No calibration has been completed, and precise target distance and accuracy were not independently measured.

## Earlier session context

- Initially the VL6180X produced a valid `0xB4` model ID but initialization failed; later it failed even I2C address ACK. A complete power cycle and connector recheck restored communication.
- After a successful init with nothing above B1, all emitted range frames were invalid (`err=6` or `11`), compatible with lack of a suitable optical target.
- This successful new test proves simultaneous **raw acquisition**, not long-term reliability under different power and loading conditions.

## Next acceptance steps

1. Characterize *physical pressure response* at A2 with a known safe, limited pressure source, then calibrate counts into a pressure unit and establish zero baseline.
2. Repeat VL6180X range test with a matte, flat target at independently measured 50, 75, 100 mm, including `valid`/`err` statistics. Never use raw_mm=255 when `valid=0`.
3. Do a 5–10-minute uninterrupted stability/fault and reconnection test after ensuring electrical/power safety; log scan errors and unexpected resets.
4. Implement a desktop GUI mode that accepts a *single head IMU* with an explicitly simulated stationary chest; distinguish head board tilt from anatomical neck angle.
5. Treat all measurements as training-manikins data; do not use on patients.