# New chest IMU BHI360 CRC diagnostic — 8 December 2026

**Context:** K.E.V.I.N. infant simulator bench hardware only. No clinical use. This source is **not yet compiled, uploaded or tested on physical hardware**.

## Actual physical evidence (user's 2026-12-08 15:18 local COM3 session)

Physical HEAD board on SensorHub A1 has BHI360 0x28 and BMM350 0x14. Physical replacement CHEST board on B2 has BHI360 0x29 and BMM350 0x15. Bus A and B scans passed twice; both chip IDs matched: BHI 0x7A, BMM 0x33. The head successfully uploaded the exact same 82,648-byte Bosch firmware, booted kernel 2380 and streamed valid XYZ. Chest upload logged progress at offsets 0 through 73,728, then `# IMU_FAULT role=chest stage=boot code=-5`; `# IMU_BOOT_DIAG role=chest boot_status=18 verify_done=0 verify_error=0 error_value=11 debug_state=B`; `ready=0`. These printed numerical register values are **hex**: `boot_status=0x18`, `error_value=0x11`, `debug_state=0x0B`.

**Bosch's published BHI360 datasheet Error Value Register (0x2E), table 30, defines 0x11 as "Firmware Upload Failed: Bad Header CRC".** This is a more specific clue than the earlier `0x1B` general fatal firmware error on a *different* old chest PCB. Debug state 0x0B is within bootloader range 0x00-0x0F. The firmware uploaded across I2C without a host-visible failure in the loop, but no successful on-chip verification or execution. Neither device identity reads nor I2C ACKs alone verify image contents. **No proof of failed silicon**, and not proof that the original firmware array is corrupt (the working head boots that image).

This result persisted without A2 pressure present, and after moving the replacement chest PCB from A1 to B2. It reduces the chance of an A1-only port defect or A2 bus load. The old and replacement chest boards used 0x29, versus the successful head board at 0x28; address selection/strap or board-specific details are confounders. The existing firmware always attempted head first and chest second. A host library or boot-order interaction is not ruled out.

## Single-variable test: reverse only boot order

This branch adds experimental `[env:kevin_imu_chest_first]` in `platformio.ini`. It compiles the original `src/main_imu_swap.cpp` with flag `-DKEVIN_CHEST_FIRST_BOOT=1`. The two IMU buses, addresses (automatically learned from scan), I2C clock, same firmware bytes, bus-write and upload functions, and read/stream logic remain unchanged. Only the order of `bootImu(chest)` and `bootImu(head)` reverses, and the banner/order marker differs. It does not configure pressure or ToF.

**Preconditions:** ALL USB/other power fully OFF before touching wiring. Verify the physical head is on A1, new chest is on B2, no cable pinout/polarity mismatches, and B1 ToF, A2 pressure and Backbone are **physically disconnected**. B1 0x29 ToF would collide with chest B2 0x29 if connected. Do not reconnect/disconnect powered connectors. Ensure no shorts on A2 header.

In PowerShell (preserve uncommitted changes before branch switch):

```powershell
cd "$env:USERPROFILE\Documents\KEVIN-Four"
git status --short
git fetch origin feature/imu-chest-first-crc-debug-2026-12-08
git switch -c imu-chest-first-20261208 FETCH_HEAD
cd hardware\sensorhub\samd21-pressure-a2-tof-b2
$pio = "$env:USERPROFILE\.platformio\penv\Scripts\platformio.exe"
& $pio run -e kevin_imu_chest_first
```

If Bosch SDK is not already vendored, run `py -3 scripts/vendor_bhi360_four.py` before building. Only after successful build and wiring checks, run:

```powershell
& $pio run -e kevin_imu_chest_first -t upload --upload-port COM3
& $pio device monitor -p COM3 -b 115200 -f send_on_enter -f log2file
```

Inside Serial Monitor run `h`, `c`, `i`, `i`, `s`; verify banner `# KEVIN IMU A-B SWAP CHEST-FIRST DIAGNOSTIC v0.2`, two clean scans per bus, `# SWAP_SCAN_OK consecutive=2`, `# FOUR_IMU_IDS_OK` and **no unexpected address**. Only then type `m` **ONCE**, followed by `d`. Do not retry `m` without power-down and inspection. Do not infer completion based only on progress offsets; require kernel + ready bit + valid frames.

Possible outcomes:

- Chest boots when **first**, head boots second: strong evidence initialization order or temporary interference matters.
- Chest fails first with 0x11, head boots second: stronger evidence failure relates to the **0x29 board/address/strap/physical path**, not primarily order. Inspect supply rail under startup, SCL/SDA edge quality and stable 3.3V with lab tools, cable and PCB then compare BHI revision/ROM and official image compatibility.
- Chest boots first, head fails second: especially strong **second-upload path** defect hypothesis.
- Both fail: inconclusive. Stop attempts, check rails, wiring, SDK version, firmware integrity, PCB documentation.

Avoid invasive strap modifications unless board schematic and a technician verify safe change. Existing firmware is not a clinical device.

## Actual chest-first run — 8 Dec 2026 14:27

User-provided physical log from `KEVIN IMU A-B SWAP CHEST-FIRST DIAGNOSTIC v0.2`, with ONLY physical HEAD PCB A1 (BHI 0x28 / BMM 0x14), NEW CHEST PCB B2 (BHI 0x29 / BMM 0x15), no pressure or ToF:

- Two `SWAP_SCAN_OK` passes; `consecutive=2`, both BHI chip IDs `0x7A`, both BMM chip IDs `0x33`, `FOUR_IMU_IDS_OK`.
- `# IMU_BOOT_ORDER chest_first_then_head diagnostic` proves **chest was attempted FIRST**.
- `# IMU_UPLOAD_START role=chest bytes=82648` then `# IMU_UPLOAD role=chest offset=0` (printed after first successful 24-byte transfer); next early write to `register=0x0` failed with `# IMU_FAULT role=chest stage=firmware_upload code=-3`.
- Head then uploaded firmware, booted kernel `2380`, `IMU_READY role=head`, `ready=1` and streamed valid XYZ.
- `# IMU_BOOT_DIAG role=chest boot_status=18 verify_done=0 verify_error=0 error_value=44 debug_state=B` (hex codes `0x18`, `0x44`, `0x0B`). Bosch's error register describes `0x44` as `Unhandled Interrupt Error / Exception / Postmortem Available`. Since this value is sampled after the aborted upload, **cannot establish whether it caused or resulted from the I2C write failure**.

**Conclusion:** chest failure does **not** depend on being second to boot. Head boots reliably on both A1/B2 positions, while new chest fails in both positions, with and without pressure attached. The earlier chest-on-B2, head-first completed all upload I2C calls but firmware verification failed with `0x11` (Bosch Bad Header CRC), whereas this chest-first test failed in the host I2C write callback early and later showed `0x44`. Do not falsely collapse these different errors into one root cause.

**Code instrumentation pushed after this physical log:** in this branch's `src/main_imu_swap.cpp`, the chest-first environment retains the same upload order and behavior but now prints `wire_status` (numeric `TwoWire.endTransmission` result), address, register, and length on write failures, and prints `IMU_UPLOAD_STOP ... attempted_offset=... bytes_in_chunk=...`. This instrumentation has **not** been built or flashed physically. Do not retry firmware uploading until a lab inspection of power/polarity/cable/physical connection; follow a normal cold-power-cycle, gated scan/check ID/one-time-upload workflow for any carefully supervised subsequent test. Distinguish memory-CRC and power/transport/strap faults, not assume a bad chip.
