# Four-sensor firmware: pressure on Backbone (7 Dec 2026)

STAGING ONLY: not uploaded, not tested with physical hardware. Training manikin, not clinical use.

| Connector | Sensor | Bus | Expected 7-bit addresses |
|---|---|---|---|
| A1 | Chest BHI360 + BMM350 | SERCOM1 PA16/PA17 | 0x29, 0x15 |
| A2 | Damaged; unused | SERCOM1 | None |
| B1 | VL6180X ToF | SERCOM2 PA12/PA13 | 0x29 |
| B2 | Head BHI360 + BMM350 | SERCOM2 PA12/PA13 | 0x28, 0x14 |
| Backbone | MCP3426 pressure ADC | Wire SERCOM3 PA22/PA23 (software hypothesis) | 0x68 |

**Safety gate:** An address ACK at 0x68 with both idle lines high is not proof of correct sensor supply, ground, pin order, or PCB integrity. Damaged A2 connector pads could short. Have lab staff verify the *physical v1.2.2* Backbone connector and pressure cable with continuity and voltage measurements before powering the current four-sensor setup again; Backbone may expose VSYS. Firmware cannot correct an incorrectly wired supply.

## Compile only (do not upload yet)

```powershell
cd "$env:USERPROFILE\Documents\KEVIN-Four\hardware\sensorhub\samd21-pressure-a2-tof-b2"
$pio = "$env:USERPROFILE\.platformio\penv\Scripts\platformio.exe"
py -3 scripts/vendor_bhi360_four.py
& $pio run -e kevin_four_backbone
```

vendor_bhi360_four.py installs the official Bosch SensorAPI and RAM firmware header into the local PlatformIO library folder without programming the SAMD21. The original source and existing firmware environments remain unchanged.

## After independent electrical verification only

c = initialize three buses; i = scan all three (twice); s = read both IMU IDs; m = boot both IMUs; g = start raw pressure and ToF acquisition; p = pause/resume pressure and ToF. Each bus scan must find its exact expected addresses. The scanner aborts a false-ACK burst before reporting 112 spurious devices.

Pressure output remains: # pressure,t_ms=...,raw_adc=...,valid=1,pressure_calibrated=0. IMU streams: # accel,t_ms=...,sensor=head|chest,x_raw=...,y_raw=...,z_raw=...,valid=1. ToF stream: # tof,t_ms=...,raw_mm=...,err=...,valid=....

The v3 simulator currently parses only sensor=head and ignores sensor=chest; host integration of measured relative head/chest tilt remains separate. Do not equate acceleration tilt with a medically valid airway obstruction threshold.
