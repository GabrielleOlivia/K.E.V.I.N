# K.E.V.I.N. B2 HEAD IMU motion checkpoint — 1 December 2026

**Hardware-proven at this stage:** On the 3-module physical setup (pressure A2, ToF B1, head IMU B2, chest unconnected), user-recorded serial output confirms Bosch firmware RAM boot and actual changing raw accelerometer samples from the B2 BHI360. This does NOT yet prove live concurrent pressure and distance measurements.

## Exact operator-supplied success markers

```text
# IMU_UPLOAD_START role=head bytes=82648
# IMU_KERNEL role=head version=2380
# IMU_READY role=head
# HEAD_IMU_READY physical=B2 role=head reference_chest=stationary
# accel,t_ms=244200,sensor=head,x_raw=282,y_raw=3337,z_raw=2430,valid=1
# accel,t_ms=245766,sensor=head,x_raw=316,y_raw=4130,z_raw=237,valid=1
# accel,t_ms=247475,sensor=head,x_raw=132,y_raw=3498,z_raw=-2312,valid=1
# accel,t_ms=265697,sensor=head,x_raw=3,y_raw=273,z_raw=4084,valid=1
```

The photo identifies +X right, +Y up, +Z perpendicular to the PCB. During a rotation predominantly **about board X**, X acceleration stays smaller and Y/Z change strongly. For instance, using atan2(Y,Z) the gravity-derived X-axis roll estimate changes approx 54 deg -> 87 deg -> 124 deg -> 4 deg. This is sensor-frame, not anatomical head/neck angle; it must be neutral-referenced after mounting with the torso stationary. Do not equate illustrative simulator airway thresholds with clinical physiology.

Output cadence is approximately 143 ms between printed accelerator frames (not the configured internal 25 Hz sampling rate). The user supplied more than 160 valid samples across ~23 seconds. At the end, steady readings around x=0, y=275, z=4086 approximate the gravity norm of 4095 raw counts.

## Firmware issue discovered and patched

The user's live log repeatedly displayed `# IMU_STALE role=head` while live `# accel ... valid=1` samples were arriving. In `src/main_three.cpp`, `serviceImu(Imu &node, uint32_t now)` computed `now` **before** calling `bhi360_get_and_process_fifo`, while `onAccelerometer` updated `node.lastSample=millis()` during FIFO parsing. Unsigned subtraction `now - node.lastSample` underflowed when the callback timestamp was slightly later, producing false stale warnings. Patched by taking a fresh `afterPoll = millis()` after FIFO processing and using that for stale check/lastWarn. Committed after the user's build/test, thus **this fix has not yet been compiled or hardware-verified**. Earlier physical measurements remain valid despite the incorrect warning; do not infer actual stale sensor data from the warning.

## Next acceptance checks

1. Source patch should be rebuilt/flashed and the false stale messages checked against fresh accel data.
2. Confirm ST ToF actual chip model (VL6180X or VL53L4CD) before issuing the VL6180X `g` driver: I2C ACK at 0x29 is not chip ID.
3. Verify A2 pressure raw ADC frames and B1 ToF raw millimeters concurrently with B2 head accelerometer frames, with signal validity and fault logging.
4. Add a dedicated desktop `head-only / fixed chest` mode; existing Python GUI on this branch still expects two physical IMUs and cannot properly zero one head IMU.

Bench manikin simulator only, not for patient use.