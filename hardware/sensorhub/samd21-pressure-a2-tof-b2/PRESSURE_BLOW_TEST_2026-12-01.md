# K.E.V.I.N. A2 pressure response and ToF init fault — 2026-12-01

**Operator's test:** Operator placed hand over B1 ToF first, then blew air into A2 pressure sensor. Did not report using the previously mentioned syringe. This is a training-simulator bench observation, *not* safe pressure calibration or measured pressure in kPa/cmH2O. Do not instruct repeated oral blowing or syringe pressurization without the fitted transducer identity, plumbing and limits.

## Observations directly from uploaded COM3 log

- `# THREE_SCAN_OK consecutive=2` after discovering Bus A `0x68` and Bus B `0x14,0x28,0x29`.
- B2 BHI360 head firmware loaded, `# IMU_READY role=head` and continued emitting valid acceleration throughout the recording.
- B1 VL6180X identified `0xB4` but init failed: `# TOF_INIT_FAILED B1 stage=write_initialization_setting reg=0x14 wire_status=3 fresh=1`, immediately followed by `# TOF_INIT_RETRY_DISABLED power_cycle_after_inspecting_log`. No `# tof,t_ms` frames in this run; covering B1 was not necessary for the independent A2 pressure ADC acquisition. Note `reg=0x14` means the ToF's 16-bit **register address 0x0014**, NOT the BMM350 chip's I2C device address 0x14.
- 142 valid-flagged pressure samples under the original firmware, 176 valid head accel samples; pressure baseline before test approximately 2508 raw counts, baseline after test approx 2510 raw counts.
- Pressure response started around t_ms=42776, 2513 -> 2526 -> 2714 -> 2666 -> 2728.
- At t_ms 43544..45066, **11 consecutive raw samples = 32767** (positive signed 16-bit ADC rail), originally emitted `valid=1`; the magnitude of the real applied pressure cannot be inferred. Rail clipping can reflect ADC/input saturation, and does not by itself establish that the pneumatic transducer's rated pressure was exceeded.
- A later dip in pressure counts from 2534/2555 through 2176/1781/1632 down to **576** at t_ms 50389..50696 (3 frames), followed by recovery; the minimum 576 is NOT a known signed ADC rail and must not be called confirmed clipping. Polarity depends on the fitted transducer, tubing and measurement electronics. This dip could reflect suction, handling or analog behavior; the user's typed observation does not identify a separate negative-pressure action.
- Many head accel values fluctuated during handling (e.g. transient X from ~100 to −493), while Z stayed near the gravity norm; the head board was not entirely motionless. Do not treat this sequence as a controlled pressure-only response validation.

## Safety and code follow-up

- **Stop oral blowing and do not compress a sealed syringe** until sensor markings/model, pneumatic port and maximum differential pressure are confirmed and a low-pressure-limited, independently monitored test fixture exists.
- The firmware was patched on this feature branch after the test: `src/main_three.cpp` now marks the MCP3426 signed 16-bit ADC endpoints (+32767, −32768) `valid=0,pressure_calibrated=0,reason=adc_rail_clipped` to prevent downstream use of a clipped ADC value. No pressure conversion, cutoff or protection has been claimed. Patch has NOT been locally built or hardware verified by assistant.
- Investigate periodic B1 ToF init NACK (`wire_status=3`, data NACK during register 0x0014 write), including shared-bus electrical margins, wiring and reset state. Previous 3-module test DID achieve 212/230 valid distance frames with moving target, so diagnosis must not overwrite those results.
- For true pressure calibration require actual installed pressure transducer datasheet, safe reference manometer and pressure-limited source; plunger volume alone cannot specify pressure or air volume actually delivered to the manikin.