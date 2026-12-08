"""Install the pinned Bosch SensorAPI and the two images used by this project."""
from __future__ import annotations
import hashlib
import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / "lib" / "BHI360Vendor"
URL = "https://github.com/boschsensortec/BHI360_SensorAPI.git"
TAG = "v2.3.1"
COMMIT = "d8eb7711d3058634656f54eb12e69ed5fd73d436"
IMAGE_SHA256 = "cc84fe1600e07da6cf2658749f515c39f1ca9ab766b0ef95843566ea0f461d34"
PORT_SHA256 = "b7ac3eef165a18be1d2f6f17a5f00fc72c4430d9ca109ee280dae34924ab5e56"
FIRMWARE = "Bosch_Shuttle3_BHI360_bsxsam_lite.fw.h"
LIVE_FIRMWARE = "Bosch_Shuttle3_BHI360_bsxsam.fw.h"
PATCH_STAMP = "KEVIN_BHI360_PLATFORMIO_PORT_v1.txt"
# Minimal embedded SensorAPI source files; omit Bosch's COINES/verbose host examples.
DRIVER_SOURCES = (
    "bhi360.c",
    "bhi360_hif.c",
    "bhi360_event_data.c",
    "bhi360_virtual_sensor_conf_param.c",
    "bhi360_system_param.c",
    "bhi360_virtual_sensor_info_param.c",
)

def source_digest(directory: Path) -> str:
    # Include the build manifest, the patched C++ header, all driver sources
    # and the firmware array. Normalize checkout line endings on Windows.
    digest = hashlib.sha256()
    sources = sorted((directory / "src").rglob("*"), key=lambda path: path.as_posix())
    files = [directory / "library.json", *sources]
    for path in files:
        if path.is_file():
            digest.update(path.relative_to(directory).as_posix().encode() + b"\0")
            data = path.read_bytes().replace(b"\r\n", b"\n")
            digest.update(hashlib.sha256(data).digest())
    return digest.hexdigest()


def main():
    if source_digest(DEST) == PORT_SHA256:
        print(f"Installed build inputs match Bosch {TAG} {COMMIT}, image SHA-256 {IMAGE_SHA256}")
        return
    # Stage beside the project so the final rename stays on one filesystem.
    with tempfile.TemporaryDirectory(dir=ROOT, prefix=".kevin-bhi360-") as tmp:
        repo = Path(tmp) / "upstream"
        subprocess.run(["git", "clone", "--depth", "1", "--quiet", "--branch", TAG, URL, str(repo)], check=True)
        commit = subprocess.check_output(["git", "-C", str(repo), "rev-parse", "HEAD"], text=True).strip()
        if commit != COMMIT:
            raise RuntimeError(f"Unexpected Bosch {TAG} commit: {commit}")
        source = repo / "source"
        fw = repo / "firmware" / "bhi360" / FIRMWARE
        if not ((source / "bhi360.h").is_file() and fw.is_file() and (repo / "LICENSE").is_file()):
            raise RuntimeError("Unexpected official Bosch repository layout; nothing installed")
        binary = fw.with_suffix("").read_bytes()
        body = fw.read_text(encoding="ascii").split("{", 1)[1].split("}", 1)[0]
        array = bytes(int(token.strip(), 16) for token in body.split(",") if token.strip())
        if array != binary or len(array) != 82648 or hashlib.sha256(binary).hexdigest() != IMAGE_SHA256:
            raise RuntimeError("Bosch firmware header/binary integrity check failed")
        staged = Path(tmp) / "staged"
        libsrc = staged / "src"
        libsrc.mkdir(parents=True)
        for pattern in ("*.c", "*.h"):
            for file in source.glob(pattern):
                shutil.copy2(file, libsrc / file.name)
        # Three upstream static C99 designated initializer tables are not
        # needed in the Arduino C++ translation unit. Keep them unchanged
        # for Bosch's C .c source files; hide them only from C++.
        header = libsrc / "bhi360_event_data_defs.h"
        content = header.read_text(encoding="utf-8")
        regex = re.compile(
            r"^static const char \* const "
            r"(?:bhi360_event_data_multi_tap_string_out|"
            r"bhi360_event_data_head_gesture_string_out|"
            r"bhi360_event_data_wrist_gesture_detect_output)"
            r"\[\] = \{.*?\};",
            flags=re.DOTALL | re.MULTILINE,
        )
        content, patched = regex.subn(
            lambda m: "#ifndef __cplusplus\n"
                      + m.group(0)
                      + "\n#endif /* K.E.V.I.N.: C-only lookup table */",
            content,
        )
        if patched != 3:
            raise RuntimeError(
                f"Unexpected Bosch header layout: patched {patched} tables, expected 3"
            )
        header.write_text(content, encoding="utf-8")
        images = libsrc / "bhi360"
        images.mkdir()
        shutil.copy2(fw, images / fw.name)
        # kevin_live_sensors shares this library directory and includes the full image.
        shutil.copy2(fw.with_name(LIVE_FIRMWARE), images / LIVE_FIRMWARE)
        shutil.copy2(repo / "LICENSE", staged / "LICENSE")
        (staged / "UPSTREAM_COMMIT.txt").write_text(
            f"{URL}\ncommit={commit}\nfirmware={FIRMWARE}\nlive_firmware={LIVE_FIRMWARE}\n",
            encoding="utf-8",
        )
        # Bosch's bhi360_parse.c requires verbose.h and coines.h;
        # it is not needed for the FIFO callback we registered.
        for name in DRIVER_SOURCES:
            if not (libsrc / name).is_file():
                raise RuntimeError(f"Missing required Bosch driver source: {name}")
        library = {
            "name": "BHI360Vendor",
            "version": "2.3.1",
            "build": {
                "srcDir": "src",
                "includeDir": "src",
                "srcFilter": ["-<*>"] + [f"+<{name}>" for name in DRIVER_SOURCES],
            },
        }
        (staged / "library.json").write_text(
            json.dumps(library, indent=2) + "\n", encoding="utf-8"
        )
        (staged / PATCH_STAMP).write_text(
            "K.E.V.I.N. Arduino PlatformIO subset v1\n"
            "C-only string tables hidden from C++ translation units.\n"
            "Only six embedded Bosch driver files compiled; COINES parser excluded.\n"
            f"Official upstream git commit: {commit}\n",
            encoding="utf-8",
        )
        if source_digest(staged) != PORT_SHA256:
            raise RuntimeError("Prepared Bosch sources differ from the audited build inputs")
        DEST.parent.mkdir(exist_ok=True)
        previous = Path(tmp) / "previous"
        if DEST.exists():
            DEST.rename(previous)
        try:
            staged.rename(DEST)
        except OSError:
            if previous.exists() and not DEST.exists():
                previous.rename(DEST)
            raise
        print("Installed PlatformIO-compatible Bosch SDK into", DEST)
        print("Bosch commit:", commit)
        print("Verified firmware SHA-256:", IMAGE_SHA256)

if __name__ == "__main__":
    main()
