"""K.E.V.I.N. serial record decoder and operator-controlled USB console.

Usage: python serial_reader.py COM3
       python serial_reader.py --self-test
Install pyserial for the USB console; parse_line itself uses only stdlib.
The caller owns channel freshness, startup gates and fault handling.
"""
import argparse
import json
import sys
import threading
import time

FIELDS = {
    "pressure": ("t_ms", "raw_adc", "valid", "pressure_calibrated"),
    "tof": ("t_ms", "raw_mm", "err", "valid"),
    "accel": ("t_ms", "sensor", "x_raw", "y_raw", "z_raw", "valid"),
}


def parse_line(line):
    """Return one typed sensor record, or None for diagnostics/malformed lines."""
    if isinstance(line, bytes):
        try:
            line = line.decode("ascii")
        except UnicodeDecodeError:
            return None
    parts = line.strip().split(",")
    kind = parts[0].removeprefix("# ")
    if kind not in FIELDS or parts[0] != "# " + kind:
        return None
    fields = {}
    try:
        for part in parts[1:]:
            key, value = part.split("=", 1)
            if key in fields:
                return None
            fields[key] = value
        record = {"kind": kind}
        for key in FIELDS[kind]:
            record[key] = fields[key] if key == "sensor" else int(fields[key])
    except (ValueError, KeyError):
        return None
    if not 0 <= record["t_ms"] <= 0xFFFFFFFF or record["valid"] not in (0, 1):
        return None
    if kind == "pressure":
        if not -32768 <= record["raw_adc"] <= 32767 or record["pressure_calibrated"] not in (0, 1):
            return None
    elif kind == "tof":
        if not 0 <= record["raw_mm"] <= 255 or not 0 <= record["err"] <= 15:
            return None
        record["valid"] = int(record["valid"] == 1 and record["err"] == 0 and record["raw_mm"] != 255)
    elif kind == "accel":
        if record["sensor"] != "head" or any(not -32768 <= record[k] <= 32767 for k in ("x_raw", "y_raw", "z_raw")):
            return None
    return record


def self_test():
    assert parse_line("# pressure,t_ms=1234,raw_adc=-5,valid=1,pressure_calibrated=0")["raw_adc"] == -5
    assert parse_line("# tof,err=0,raw_mm=38,valid=1,t_ms=1250")["valid"] == 1
    assert parse_line("# tof,t_ms=1500,raw_mm=255,err=6,valid=1")["valid"] == 0
    assert parse_line("# accel,t_ms=1260,sensor=head,x_raw=-44,y_raw=-103,z_raw=4094,valid=1")["sensor"] == "head"
    assert parse_line("# pressure,t_ms=1,raw_adc=0,valid=2,pressure_calibrated=0") is None
    assert parse_line("# PRESSURE_FAULT reason=short_read") is None
    assert parse_line("# tof,t_ms=1,raw_mm=10,err=0,valid=1,valid=0") is None
    assert parse_line("# tof,t_ms=1,raw_mm=10,err=0") is None
    print("8 parser self-tests passed")


def console(port):
    import serial

    with serial.Serial(port, 115200, timeout=0.25, write_timeout=1) as ser:
        stop = threading.Event()

        def commands():
            # No automatic commands: the operator must follow HANDOFF.md.
            for line in sys.stdin:
                cmd = line.strip().lower()
                if cmd in ("h", "a", "b", "c", "i", "s", "m", "g", "p"):
                    try:
                        ser.write((cmd + "\n").encode("ascii"))
                    except (serial.SerialException, OSError):
                        stop.set()
                        return
                else:
                    print("Use one supported command per line.", file=sys.stderr)
            stop.set()

        print("Operator console: follow HANDOFF.md; Ctrl+C to exit.", file=sys.stderr)
        threading.Thread(target=commands, daemon=True).start()
        pending = bytearray()
        while not stop.is_set():
            pending.extend(ser.read(ser.in_waiting or 1))
            while b"\n" in pending:
                line, _, remaining = pending.partition(b"\n")
                pending = bytearray(remaining)
                record = parse_line(bytes(line))
                if record is None:
                    print(line.decode("ascii", errors="replace").strip(), file=sys.stderr, flush=True)
                else:
                    record["received_monotonic_s"] = time.monotonic()
                    print(json.dumps(record), flush=True)
            if len(pending) > 4096:
                pending.clear()
                print("Discarded overlong/incomplete serial frame.", file=sys.stderr)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("port", nargs="?")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        self_test()
    elif args.port:
        try:
            console(args.port)
        except KeyboardInterrupt:
            pass
    else:
        parser.error("Provide a serial port or --self-test.")
