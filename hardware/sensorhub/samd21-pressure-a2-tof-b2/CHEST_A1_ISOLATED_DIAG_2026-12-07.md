# A1 isolated chest IMU — firmware and electrical test

**Compile-only. Hardware/Backbone power verification and damaged A2 inspection required before powering.**

Previous four-sensor test: A1 ACKs 0x15,0x29; chip IDs BHI=7A, BMM=33; boot from RAM failed -5 after firmware upload, with boot_status=0x18, verify_done=0, verify_error=0, error_value=0x1B, debug_state=0x0B. This doesn't identify root cause.

Source is adapted from the B2-only IMU test, now SERCOM1 PA16/PA17, BHI 0x29, BMM 0x15.

Two PlatformIO environments:
- kevin_a1_chest_id_only: address-only scans and chip IDs, NO firmware writes.
- kevin_a1_chest_boot: optional single Bosch upload/boot attempt with post-failure register diagnostics. No pressure, ToF, or head setup.

Safety: Power off everything before moving cables. A2 snapped solder points may short Bus A, so have an electronics lab check/insulate them first. Have the current Backbone pressure connection verified for power/ground and pin mapping before powering again. For a physically isolated A1 test, remove pressure from Backbone, ToF from B1, head IMU from B2 (all only while unpowered). Keep chest on A1 only, with verified pinout. Do not hotplug. If any heat, power drop, USB resets or spurious scan addresses: stop. An I2C ACK never verifies supply voltage.

Compile only, after fetching the branch:
```powershell
cd "$env:USERPROFILE\Documents\KEVIN-Four\hardware\sensorhub\samd21-pressure-a2-tof-b2"
$pio = "$env:USERPROFILE\.platformio\penv\Scripts\platformio.exe"
& $pio run -e kevin_a1_chest_id_only
```

After physical safety gates are satisfied, upload ID-only and send `i`, `i`, `s`. Expect exactly 0x15 and 0x29 and chip IDs 0x33/0x7A.
Only if stable, compile `kevin_a1_chest_boot` (requires the already installed Bosch vendor library) and upload after electrical checks. Send `i`, `i`, `s`, `m` ONCE. `d` may read registers afterward; no `g` command.
