# Backbone pressure — Stage 1 diagnostic (7 Dec 2026)

**Purpose:** Investigate whether the MCP3426 pressure sensor can use the Backbone connector near Reset instead of the damaged A2 port. This is training-manikin hardware, not patient equipment.

## Safety gates before touching hardware

1. Disconnect USB and **all** other supplies. Keep A2 unplugged.
2. Have a technician inspect or repair/insulate the exposed A2 solder pads. A snapped connector can leave shorted or torn pads.
3. Have Johan or an electronics technician **verify the exact physical v1.2.2 Backbone connector pinout and cable** using a multimeter/continuity testing, not just the old v1.1 illustration or v1.2.5 schematic.
4. **Never plug a four-wire A2 sensor cable directly into Backbone.** It may also contain VSYS; the power order and physical keying differ. Wrong insertion can damage the pressure board and SAMD21.
5. The historical drawing suggests Backbone SDA/SCL use SAMD21 **PA22/PA23 (SERCOM3)**, which are the standard Arduino Feather M0 Wire pins. This is only a software hypothesis until the PCB nets are verified.
6. Confirm the pressure module's approved supply and signal levels. Do not rely on wire colors.

## Optional isolated firmware (no ADC readings)

PlatformIO environment: `kevin_backbone_probe`. Firmware file: `src/main_backbone_probe.cpp`. The existing default, three-sensor and four-sensor environments are unchanged.

It checks that the Arduino variant maps Wire to PA22/PA23, tests idle SDA/SCL, and only then initializes stock Wire at 100 kHz. Commands: `c` = initialize Backbone; `i` = bounded address-only scan, abort after eight unexpected ACKs; `t` = five address-only checks at 0x68; `h` = help. No sensor register writes, pressure conversions, Bosch firmware uploads or ToF initialization occur.

**It is safe to compile without connecting the sensor. Do not upload or connect a pressure-module adapter before the physical wiring has been checked.**

Build from PowerShell:

```powershell
cd "$env:USERPROFILE\Documents\KEVIN-Four\hardware\sensorhub\samd21-pressure-a2-tof-b2"
$pio = "$env:USERPROFILE\.platformio\penv\Scripts\platformio.exe"
& $pio run -e kevin_backbone_probe
```

Only after technician verification, you can separately choose to upload this **probe**, losing the existing three-module running firmware until it is reflashed:

```powershell
& $pio run -e kevin_backbone_probe -t upload
& $pio device monitor -p COM3 -b 115200 -f send_on_enter -f log2file
```

With correctly verified power/wiring and a pressure module on Backbone, send `c`, then `i`, then `t`, one command at a time. Expected: only 0x68 acknowledged; five 0x68 address-only checks with wire_status=0. Address acknowledgement does not prove a healthy ADC. STOP on any unexpected addresses, `STOP_*` error, heat or a USB disconnect.

## What comes next

Once the new connector is electrically validated, integrate **three independent I2C buses**: SERCOM1 for the A1 chest IMU, SERCOM2 for the B1 ToF and B2 head IMU, and SERCOM3 for the pressure module on Backbone. This will require a **new four-sensor firmware build** and host updates; a string change from A2 to Backbone is insufficient. Neither integration nor hardware tests have happened yet.