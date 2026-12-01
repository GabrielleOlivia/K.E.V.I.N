# K.E.V.I.N. Live SensorHub + Physical Motion Monitor (v2.0 experimental)

**A local browser training simulator that can read physical SAMD21 A2 pressure, B1 VL6180X ToF distance and B2 head BHI360/BMM350 acceleration live over COM3 (115200 baud).** It displays real raw sensor measurements and can count *actual motion cycles* observed by a fixed ToF sensor while producing synthetic, linked monitor vital signs (ECG, HR, SpO2, RR, EtCO2, BP). No physical ECG, SpO2, flowmeter, force sensor or shock generator is connected. **Not for patients or real clinical assessment.**

## Git checkout (one time)
```powershell
cd "$env:USERPROFILE\Documents\KEVIN-Four"
git fetch origin
git switch feature/live-simulator-v2-2026-12-01
cd simulation\live-monitor-v2
py -3 -m pip install -r requirements-serial.txt
py -3 server.py
```
Browser: http://127.0.0.1:8765/. Stop the server with Ctrl+C. Close PlatformIO Serial Monitor first, because it competes for COM3.

## After the initial checkout (every day)
```powershell
cd "$env:USERPROFILE\Documents\KEVIN-Four\simulation\live-monitor-v2"
py -3 server.py
```
To fetch future simulator updates, from the Git repo root use `git pull --ff-only` on this branch. If you have local edits, commit or stash them before switching branches or pulling.

## Quick start on Windows (Python 3)

1. Clone or fetch the `feature/live-simulator-v2-2026-12-01` branch and open `simulation/live-monitor-v2` (no ZIP extraction required).
2. If you haven't installed it already, double-click `install_serial_windows.bat` or run `py -3 -m pip install pyserial`. This is needed for LIVE COM3 but not offline replay/demo.
3. Safely connect the SAMD21 SensorHub with the same checked electrical pinout as the bench tests (A2 pressure MCP3426 `0x68`, B1 ToF VL6180X `0x29`, B2 head BHI360 `0x28` and BMM350 `0x14`). **Power off before moving/reseating sensor leads; do not hotplug.**
4. **Close PlatformIO Serial Monitor** (`Ctrl+C`). COM3 cannot normally be used by both programs simultaneously.
5. Double-click `start_windows.bat`. A local website opens at `http://127.0.0.1:8765/`.
6. **LIVE COM3 is selected by default.** Click **Connect + start sensors**. The app opens COM3 and sends the existing firmware's initialization commands `c`, `i`, `i`, `s`, `m`, `g` automatically, **only after expected scan and IMU ready responses**. If a scan fails, the automatic sequence stops instead of acquiring with missing sensors. Use the event log to troubleshoot. You can also use the manual `c` / `i` / `s` / `m` / `g` buttons.
7. Watch the three sensor cards: green `LIVE` means fresh data actually received from hardware. `FAULT` means missing/stale/invalid samples (not respiratory arrest). `DEFAULT` means that input was deliberately switched off.

If port `8765` is already being used by the old monitor, stop the old PowerShell window first, or run `py -3 server.py --port 8766` and visit `http://127.0.0.1:8766/`.

### Make actual hand movement drive the CPR/motion display

**This is a motion-counting bench proof of concept, not a validated CPR compression-depth sensor.** Your ToF is the *only available physical displacement sensor*. An IMU attached to the baby's head cannot measure chest compressions. A hand moving over the ToF is only hand movement; it must not be labeled or graded as manikin CPR.

1. **Keep the VL6180X rigidly stationary.** Place a flat, matte target in front of it with valid distance readings, ideally around 40–80 mm while resting. Keep the target roughly perpendicular to the optical axis. Typical ST specified ranging is up to about 100 mm; beyond that can work but is less reliable.
2. In **OPTIONAL CPR INPUT**, enable **Use PHYSICAL ToF up/down motion**. Choose **Your hand / test target** for a hand demo, or **Target attached to moving manikin chest** only if it physically follows the manikin chest.
3. Choose direction **Toward ToF** if the distance gets smaller when pressing; choose **Away from ToF** if pressing makes distance larger.
4. With the hand/target **stationary at its resting position**, press **Calibrate rest position**. The app captures 12 stable valid ToF frames (~1.2 seconds); if they vary >8 mm it refuses the reference.
5. Move the target up and down, each time **returning to the original resting position**. The **purple CPR motion graph shows the measured ToF displacement samples**; it is **NOT an animated synthetic sine wave**. The system counts a cycle only after displacement crosses the selected threshold (default 8 mm) and subsequently recoils below 40% of that threshold. It reports real cycle count, measured motion peak in mm, and rate calculated from the last six seconds of detected cycles.
6. If there are no valid ToF samples (target removed, out of range, COM3 disconnected), state changes to **NO VALID TARGET**, the detected CPR activity and rate automatically return to zero. A disconnected sensor does *not* cause respiratory arrest.
7. When motion is detected, the **simulated** CPR/circulation physiology can show synthetic perfusion effects in arrest scenarios; those **are not actually measured**. A hand demo is not evidence that the manikin chest was compressed or that adequate force/depth was achieved.

The 2025 AHA paediatric reference teaches **100–120 chest compressions/min** and approximately **one-third of an infant chest's anterior-posterior diameter (~4 cm)**. Our unvalidated VL6180X bench proxy cannot determine clinical compression quality, force, or true compression depth until mounting geometry and calibration are verified. We deliberately don't grade the motion against clinical CPR standards.

## Other linked controls

- **Sensor input toggles:** select all/any sensors; disabled channels explicitly show DEFAULT. `Stop reading` stops acquisition into the application; the SensorHub firmware may continue running. `Pause simulation` freezes synthetic physiology independently.
- **Head IMU:** set the board's neutral orientation at the desired resting head position, enable *Link head IMU to airway*. The app uses acceleration tilt relative to that baseline and **assumes the chest is stationary**. This is not a two-IMU true head/neck angle, and the obstruction-angle sensitivity is a deliberately instructor-configurable heuristic, not a clinical cutoff.
- **Pressure:** raw MCP3426 counts are real, but not calibrated to kPa. The installed transducer body is **MPXV5010GP** while the PCB silkscreen says **MPXV7002GP** (different model!). Press `Zero pressure` only after venting to room air, then choose optional experimental pressure pulse linking **only with a safe pneumatic setup**. Don't suck or blow into the pressure port again until the actual sensor's safe plumbing and board electronics are verified. No signal is NOT proof of no breathing.
- **Scenarios:** normal, respiratory arrest, partial/positional obstruction, choking, bradycardia, PEA, asystole, VF, pulseless VT, ROSC. The monitor responds to manual scenario settings, optional board tilt, optional pressure pulses and optional physical CPR motion; time trends are pedagogical, not clinical physiology predictions. A dedicated instructor fault-injection option can *pretend* pressure loss causes apnea, but is OFF by default and explicitly fictional.
- **Software-only defibrillator:** charges and animates a training shock only in VF or pVT; other rhythms are blocked. No electrical current, hardware shock signal or patient connection.
- **Recorded / Virtual source:** optional offline replay of 964 real bench samples, or synthetic demonstration. These are visibly labeled and never claimed to be live hardware.

## Verify / test

```powershell
py -3 -m unittest discover -s tests -v
```

Tests include ToF cycle counting and recoil hysteresis, missing-target handling, reversed distance polarity, zero stability rejection, gated serial initialization, unsafe rhythm shock blocking, serial frame parsing and sensor fault fallback.

### Medical and hardware sources

- [ST VL6180X product](https://www.st.com/en/imaging-and-photonics-solutions/vl6180x.html): typical measurement range up to 100 mm; returns depend on target and conditions.
- [AHA/AAP Pediatric BLS 2025](https://cpr.heart.org/en/resuscitation-science/cpr-and-ecc-guidelines/pediatric-basic-life-support): adult-vs-infant CPR distinction, compression rate/depth recommendations and ventilation priorities.
- User-supplied December 1, 2026 infant-physiology report: respiratory compromise and positional obstruction may change oxygenation/circulation; no universal timing or neck-angle diagnostic threshold.

**Limitations:** No hardware COM3 connection, manikin CPR calibration or clinical validation was possible in the development environment. The software-level simulated serial protocol and unit tests passed; the user must verify with their physically wired SensorHub. The software runs on loopback only; data stays local.
