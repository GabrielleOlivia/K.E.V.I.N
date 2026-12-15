"""Synthetic K.E.V.I.N. wire-format stream, for app development without hardware.

Never use this output as evidence of a physical sensor test.
Examples:
  python examples/mock_stream.py --version 1 --seconds 30 > mock-v1.log
  python examples/mock_stream.py --version 2 --seconds 30 --faults
  python examples/mock_stream.py --self-test
"""
import argparse
import math
import time

from serial_reader import parse_line


def records(version=1, seconds=30, faults=False):
    """Yield (timestamp_ms, line) in chronological order; no real hardware."""
    if version not in (1, 2) or seconds < 1:
        raise ValueError("version must be 1 or 2 and seconds must be positive")
    yield 0, "# SYNTHETIC_DATA source=mock_stream not_hardware=1"
    for t in range(0, seconds * 1000, 50):
        phase = 2 * math.pi * t / 3000
        # Simulated raw ADC counts and ToF distance only; not physiology.
        pressure_period = 250 if version == 1 else 150
        tof_period = 250 if version == 1 else 100
        if t % pressure_period == 0:
            if faults and 6000 <= t < 8000:
                if t == 6000:
                    yield t, "# PRESSURE_SAMPLE_INVALID reason=short_read rx_count=0"
            else:
                raw = round(2538 + 350 * max(0, math.sin(phase)))
                yield t, f"# pressure,t_ms={t},raw_adc={raw},valid=1,pressure_calibrated=0"
        if t % tof_period == 0:
            if faults and 3000 <= t < 4500:
                yield t, f"# tof,t_ms={t},raw_mm=255,err=6,valid=0"
            else:
                mm = round(45 + 12 * math.sin(phase))
                yield t, f"# tof,t_ms={t},raw_mm={mm},err=0,valid=1"
        if version == 2 and t % 100 == 0:
            if faults and 9000 <= t < 11500:
                if t == 9000:
                    yield t, "# IMU_STALE role=head"
            else:
                angle = 0.3 * math.sin(phase)
                x = round(4096 * math.sin(angle))
                z = round(4096 * math.cos(angle))
                yield t, f"# accel,t_ms={t},sensor=head,x_raw={x},y_raw=0,z_raw={z},valid=1"


def self_test():
    for version in (1, 2):
        data = [(t, parse_line(line)) for t, line in records(version, 12, True)]
        decoded = [(t, r) for t, r in data if r is not None]
        assert all(t == r["t_ms"] for t, r in decoded)
        assert {r["kind"] for _, r in decoded} == ({"pressure", "tof", "accel"} if version == 2 else {"pressure", "tof"})
        assert any(r["kind"] == "tof" and not r["valid"] for _, r in decoded)
        assert not any(r["kind"] == "pressure" for t, r in decoded if 6000 <= t < 8000)
        if version == 2:
            assert not any(r["kind"] == "accel" for t, r in decoded if 9000 <= t < 11500)
        assert any(r["kind"] == "pressure" and t >= 8000 for t, r in decoded)
    print("Mock stream contract tests passed (both versions).")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", type=int, choices=(1, 2), default=1)
    parser.add_argument("--seconds", type=int, default=30)
    parser.add_argument("--faults", action="store_true")
    parser.add_argument("--realtime", action="store_true", help="Pace records by their synthetic timestamps")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        self_test()
        return
    if args.seconds < 1:
        parser.error("--seconds must be positive")
    start = time.monotonic()
    for t, line in records(args.version, args.seconds, args.faults):
        if args.realtime:
            time.sleep(max(0, start + t / 1000 - time.monotonic()))
        print(line, flush=True)


if __name__ == "__main__":
    main()
