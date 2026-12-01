# Pressure baseline classification (experimental; requires bench verification)

## Physical hardware identified from photos on 2026-12-01

- Installed sensor body marked **MPXV5010GP** — 0–10 kPa positive gauge, nominal 5 V analog transducer. This is the fitted component; use its transfer specification, not that of the PCB label.
- PCB silkscreen says **MPXV7002GP**, while the backside reads `SimModule Pressure Infant CPR Manikin v2.0.0 Jan 2026`. The marked MPXV7002GP is a different ±2 kPa sensor, so never use its zero-voltage or pressure conversion formula for the fitted MPXV5010GP.
- The board-level wiring, resistive voltage divider, supply and ADC input have not been independently established from a matching 2026 schematic. Therefore **do not convert raw ADC to kPa** yet.

## Bench data

- 2026-12-01 stationary run ~37.4 s: 245 A2 `valid=1` samples, counts **2508..2514**, mean **2510.87**, no A2 transport failures in that log.
- Other separate runs have visibly different resting centers (~2488, 2503, 2511, 2534), so a universal raw zero of `2500` would be incorrect.
- Previous oral-blowing run hit MCP3426 code `32767` for 11 samples, which is an ADC rail. This shows data clipping, NOT an independently known pressure or transducer survival limit.
- Avoid further mouth-blowing, vacuum/suction, and sealed-syringe pressurization until pneumatic limits and the 2026 board schematic are verified.

## Opt-in software change (this branch only)

`src/main_three.cpp` adds a **manual room-air zero capture** with command `z`. Only run it when the transducer air port is actually open to atmosphere, tubing drained/vented, and physical sensors/cables held still.

1. With powered-off verified cable routing and safe board voltages, boot three modules as before: `c`, `i`, `i`, `s`, `m`, `g`.
2. Once A2 streams valid samples, do not blow or suck and make sure its port is vented to room air. Send `z` then Enter.
3. Firmware records 30 non-clipped ADC samples (~4.5 s). If spread is greater than 20 counts or an ADC rail occurs, it rejects the zero capture.
4. If accepted, prints `# PRESSURE_ZERO_READY baseline_adc=... margin_adc=10 observed_range_adc=...` and appends `pressure_state` on future pressure frames:
   - `BASELINE` for |raw-baseline| <= 10 raw ADC counts
   - `ABOVE_BASELINE` for raw-baseline > +10
   - `BELOW_BASELINE` for raw-baseline < -10
   - `ZERO_UNSET` or `ZERO_CAPTURING` before a valid room-air reference exists
   - `CLIPPED` and `valid=0` for raw signed 16-bit ADC rail samples.
5. When baseline exists, original `raw_adc`, `valid`, and `pressure_calibrated=0` remain available. Extra fields `baseline_adc` and `delta_adc` are for diagnostics. The baseline does **not** drift toward a sustained pressure; no automatic re-zero.
6. A pressure I²C fault or reconnection invalidates the reference; manually zero again only after confirming room-air conditions.

**Limitations:** A stable nonzero pressure present at the moment of `z` would be incorrectly adopted as zero; the software cannot detect this. Changes of 11+ counts may be small electrical offsets rather than genuine pressure changes. `BELOW_BASELINE` does not mean valid suction measurements: MPXV5010GP is not specified for negative pressure calibration. Not a clinical patient-monitoring algorithm.

**Development state:** This feature branch was updated on GitHub, not built or flashed to physical hardware in this assistant session. Keep the existing working branch and binary untouched until this candidate can be built, flashed and tested in a separate bench exercise.