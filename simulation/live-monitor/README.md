# K.E.V.I.N. Physical-First Infant Monitor — v3 (experimental)

**For the HAN / WKZ / METS infant manikin TRAINING SIMULATOR only. Not a real patient monitor, diagnostic device, or clinical CPR assessment system.** The server receives genuine SAMD21 SensorHub measurements from COM3 when LIVE mode is connected; HR, ECG, SpO₂, BP and EtCO₂ remain clearly marked **SYNTHETIC** until actual corresponding hardware is added.

## Launch on Windows — no ZIP extraction

From an existing `KEVIN-Four` clone, check out branch `feature/live-simulator-v3-physical-first-2026-12-01` and use the permanently maintained folder `simulation/live-monitor`:

```powershell
cd "$env:USERPROFILE\Documents\KEVIN-Four"
git fetch origin "refs/heads/feature/live-simulator-v3-physical-first-2026-12-01:refs/remotes/origin/feature/live-simulator-v3-physical-first-2026-12-01"
git switch -c live-simulator-v3 FETCH_HEAD
# If this local branch already exists: git switch live-simulator-v3
cd simulation\live-monitor
py -3 -m pip install -r requirements-serial.txt
py -3 server.py
```

Once checked out, start it each time with:

```powershell
cd "$env:USERPROFILE\Documents\KEVIN-Four\simulation\live-monitor"
py -3 server.py
```

Open <http://127.0.0.1:8765/>. Stop with `Ctrl+C`. If port 8765 is already occupied: `py -3 server.py --port 8766` and visit port 8766. Close **PlatformIO Serial Monitor** before connecting the app: only one process should own COM3. The application opens the browser automatically unless `--no-open` is supplied.

The previous `simulation/live-monitor-v2` remains unchanged. This branch is experimental. **Firmware was not changed or flashed**.

## Physical hardware configuration

- Pressure A2: MCP3426 ADC I²C `0x68`, carrying an actual **MPXV5010GP** 0–10 kPa gauge transducer, uncalibrated ADC counts. Front PCB silk says MPXV7002GP, which **is not the fitted transducer**.
- ToF B1: VL6180X distance `0x29`. For hand motion tests, the board stays fixed on a table, facing a flat target or hand at roughly 40–80 mm; move hand toward sensor, release fully, calibrate rest position first. **This is hand movement, not measured manikin CPR depth/force.**
- Head IMU B2: BHI360 `0x28` plus BMM350 `0x14` in one board. A second chest IMU is **not installed**. Computed tilt is *relative board orientation to the saved neutral pose*, not measured anatomical head/neck angle.

Leave the physical devices connected during the existing firmware's initialization. The app ignores inputs disabled in the dashboard, but the **existing SAMD21 startup still requires two scans that detect all three modules**. For live startup, press **Connect + start sensors** in the Live Sensors tab. Firmware commands `c`, `i`, `i`, `s`, `m`, `g` are sent only after the appropriate readiness responses (including `IMU_READY`). Do not hotplug any sensor connectors while powered.

### Breathing detection from pressure input

- As soon as *valid* pressure ADC data arrive and the pressure input is enabled, the main respiration waveform switches from synthetic to a graph of **actual raw pressure changes**. It flattens when the ADC reading stops changing, not when a virtual oscillator says to.
- A reference is established from the first 16 sufficiently stable samples, marked as **`initial_rest_assumption`**. This assumes the port is vented/resting when the acquisition begins; it does not prove a true atmospheric zero. For deliberate room-air zero, ensure the port is vented and idle, then click **Zero pressure**. That captures 30 stable frames, refusing >20-count spread.
- Full bench pressure cycle: one reading rises at least **40 raw counts** above reference and returns to within **15 counts**. Only this complete rise-and-return increments the event counter. A rising plateau held indefinitely counts no completed cycle.
- If valid physical pressure remains without a completed cycle for **5 seconds**, respiratory rate displays **0** and the training UI says **`NO BREATH DETECTED`**. These are engineering settings, **not validated medical apnea criteria**. A measured pressure change is not the same as airflow or spontaneous breathing. Prior to a full cycle, RR=0; after only one cycle, RR cannot be precisely calculated until more complete cycles arrive.
- If A2 becomes stale or disconnects, UI says **`SENSOR FAULT`**, and *only the respiration model* falls back to default. Never interpret I²C data loss as infant respiratory arrest.
- When the physical pressure channel is valid, its detected cycles drive the pedagogical effective-ventilation proxy; lacking cycles can produce **simulated** SpO₂ and HR changes. The timescales are illustrative teaching parameters, not clinical prediction.
- **Do not blow or suck by mouth or apply syringe pressure until the pressure-module plumbing, electrical design and pneumatic limits have been checked.** The earlier MCP3426 reading reached its signed ADC rail; the PCB and transducer ratings must be distinguished.

### Physical CPR-like hand-motion events

- The VL6180X still directly measures physical distance, but the dedicated CPR panel now shows **detected pulses at the timestamps of actual ToF downstroke events**, not a synthetic sine wave and not a pulse borrowed from virtual CPR.
- Enable **Use PHYSICAL ToF up/down motion**, select **Toward ToF**, click **Calibrate rest position** while holding the hand still for 12 valid readings, then press and fully release the hand/target.
- The downstroke event threshold defaults to **8 mm** and re-arms only after sufficient recoil (40% of threshold). Shows count, last peak displacement, recoil status and observed cycles/min. Signal loss stops the detected activity; no fake ongoing events are generated.
- Optional **Link physical CPR to simulated circulation** is **OFF by default**. When enabled in a shockable or nonshockable arrest scenario, detected hand movement may produce **synthetic** perfusion changes. It never directly restores a spontaneous pulse and is not proof of effective CPR.

### Head IMU / airway

- When physical B2 is enabled and fresh, its acceleration vector controls the training-airway model. The first valid pose is assumed neutral; click **Set head neutral** again if you change the mount or orientation.
- Default uses the X component relative to Z (`atan2(X,Z)`), representing tilt *toward the X axis*. For **rotation around the physical X axis**, use **Rotation around X (Y/Z)** in the selector. These are not the same motion.
- **Training-only posture heuristic** in code: airway narrowing begins beyond ±20° relative to neutral and becomes severe by approximately ±38°. These are **not clinical airway-closure thresholds** and are deliberately not advertised in the UI as diagnostic numbers. 2025 RCUK advises neutral/slightly tilted infant head position; a small preterm study found a greater rate of airflow interruption at 45° flexion but does not establish a universal cutoff. A second chest IMU and physical mounting must be added to measure a true head-to-trunk pose.
- Missing or disabled B2 returns head position to default neutral (unless a virtual instructor scenario is explicitly enabled).

### Controls and tabs

- The **patient monitor stays visible on the left** at desktop width. The right sidebar has independent scrolling and three tabs: **Live Sensors**, **Virtual Simulation**, **Engineering**.
- The **software-only defibrillator lives beside the ECG**. Charging and delivering is blocked for nonshockable rhythms (asystole, PEA) and when the instructor scenario toggle is OFF. Only VF/pVT scenarios can be shocked, and shock results are set by the instructor. **No electrical output is generated.**
- **Virtual Simulation** holds *one control panel for all synthetic vitals*: ECG electrical rate, HR, SpO₂, respiratory rate, EtCO₂ and BP, each settable to `AUTO`, `MANUAL`, or `OFF`. AUTO uses physical respiration when A2 is valid, otherwise normal default. Manual overrides are explicitly synthetic and do not rewrite raw A2/B1/B2 records.
- Instructor scenarios are OFF by default and must be explicitly enabled. Selecting a scenario alone does not override physical sensor input. A button can inject a one-off **synthetic assisted ventilation** event; it does not change physical pressure detection.
- **Engineering** shows unmodified sensor values, traces and I²C/serial status. Sensor-specific disable returns only that channel to default behavior.


## v3.1 Monitor sound and arrest rhythms

**Audio starts muted, by design.** Click **🔇 Enable sound** in the always-visible toolbar. The **Virtual simulation** tab contains one *Monitor audio* subsection with a more prominent **60% default** volume slider and independent settings for pulse beeps, warnings/critical alarms, virtual charging/discharge sounds, and optional clicks following physical ToF downstroke events. Chrome/Edge require an explicit click to permit Web Audio. Switching browser tabs automatically mutes K.E.V.I.N.; click Enable sound again to resume. Browser/system volume and the application slider jointly control loudness. Start low with headphones. A more assertive five-note, two-burst critical alert now repeats about every 1.9 seconds; warnings use a distinct three-note pattern. **Test critical alarm** previews it with a user click; all audio remains optional and digitally capped.

All tones are locally generated with the browser's Web Audio API (no copyrighted recordings, downloads, or actual shock circuit). They are **monitor-style training cues, not certified sounds or alarms from a medical device**. A pulse beep follows the **synthetic perfusing pulse** in this build. It must not continue merely because an ECG rhythm exists during PEA, VF or pVT. During arrest, a priority alarm replaces spontaneous-pulse beeps. A healthy flat A2 pressure trace with `NO BREATH DETECTED` now raises a training warning; disconnected hardware is distinguished as a technical fault.

For **asystole**, the electrical ECG trace is effectively flat and the perfusing HR is unavailable ("--", no pulse). For **PEA**, an organized ECG may continue while the perfusing pulse remains absent. **VF** displays a chaotic rhythm, **pulseless VT** a rapid abnormal rhythm; neither implies effective circulation. Virtual defibrillation is enabled only with the instructor scenario explicitly on and rhythm VF/pVT. Click **Charge**, then **Deliver SIM shock**; the rising charge sound and brief discharge cue play only when the server confirms the relevant event. A shock never physically energizes electrodes. The instructor selects unchanged rhythm, PEA or a simulated ROSC outcome.

**Actual hand-motion CPR demo:** Close PlatformIO Serial Monitor; connect the live SensorHub on COM3. In **Live sensors** toggle **Use PHYSICAL ToF up/down motion**, select **Toward ToF**, hold a flat white target or hand steady ~70 mm above the fixed upward-facing ToF, and click **Calibrate rest position**. Hold still for 12 valid samples. Then move ~20–30 mm toward the sensor and fully recoil to ~70 mm. Each detected downstroke increments the physical-motion counter once; recoil re-arms it. Keep the 8 mm threshold initially. The **Physical CPR detection click** sound is optional and plays only for **new live COM3 events**, never a synthetic CPR rate. **Link physical CPR to simulated circulation** is a separate voluntary training switch. Hand displacement is not validated manikin chest-compression depth or force.

### Audio checks

```powershell
node tests/test_monitor_audio.js
py -3 -m unittest discover -s tests -v
```

The JavaScript audio policy/event tests and Python unit tests are runnable without connecting COM3. Browser controls and Web Audio activation have been checked in a headless browser, but speaker loudness and the real ToF signal still require a test on your Windows computer.

## Local checks

```powershell
py -3 -m unittest discover -s tests -v
```

The software has unit/integration tests for pressure no-breath vs disconnect, full pressure-cycle detection, individual virtual overrides, shockable rhythm restrictions, ToF physical motion detection, head/pressure scenario coupling and serial startup gating. It was tested through the local JSON API and a browser rendering mock; **real COM3 hardware operation still requires on-bench acceptance testing**.

## Clinical references

- [Resuscitation Council UK, 2025 Paediatric Life Support](https://www.resus.org.uk/professional-library/2025-resuscitation-guidelines/paediatric-basic-life-support-guidelines)
- [AHA/AAP, 2025 Pediatric Basic Life Support](https://cpr.heart.org/en/resuscitation-science/cpr-and-ecc-guidelines/pediatric-basic-life-support)
- [Influence of head-neck posture in preterm neonates](https://pubmed.ncbi.nlm.nih.gov/8196994/)
- User-supplied infant-physiology review (December 2026), a supporting discussion of expected physiologic *trends*, not specific minute-by-minute predictions or universal airway angles.

## CPR rhythm / BPM readout (v3.2)

The large **CPR RHYTHM** value next to the CPR trace is displayed in **BPM** for the training UI, but represents **compressions per minute (CPM)**, *not the ECG heart rate or spontaneous pulse*.

- **Physical ToF mode:** after calibration and at least two detected downstroke events, the number is the live ToF-derived measured cycles/min. It estimates the rate from recent detection timestamps; the glowing dot flashes only when a NEW event is received from LIVE COM3. The pulse is never fabricated at the estimated rate. It shows `—` while waiting for calibration, a live target, or two real events. Once the hand stops and past events age out it reads **0 BPM**; sensor loss displays `—` instead of a misleading zero.
- **Virtual CPR mode:** when instructor virtual CPR is enabled, the number shows the chosen **SIMULATED SET RATE** from the virtual rate slider. When it is disabled, the value is `—`.
- Recorded or demo data are explicitly labelled **REPLAYED ToF** or **DEMO ToF**; they are not labelled as real-time physical signals.
- The ToF's ~10 Hz update rate limits accuracy at faster movement speeds, and hand motion does not measure clinical CPR force/depth.

Check the display logic with `node tests/test_cpr_rate_display.js` alongside the existing test suite.
