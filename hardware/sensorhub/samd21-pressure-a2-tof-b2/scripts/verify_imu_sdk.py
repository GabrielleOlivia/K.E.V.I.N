"""Fail before compiling the audit env with a stale or modified vendor tree."""
from pathlib import Path
import runpy

Import("env")  # provided by PlatformIO's SCons runtime
vendor = runpy.run_path(str(Path(env["PROJECT_DIR"]) / "scripts" / "vendor_bhi360_four.py"))
if vendor["source_digest"](vendor["DEST"]) != vendor["PORT_SHA256"]:
    raise RuntimeError("Run py -3 scripts/vendor_bhi360_four.py to install the audited Bosch SDK")
