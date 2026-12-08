"""Run on a host with gcc/g++, after scripts/vendor_bhi360_four.py."""
import pathlib
import runpy
import shutil
import subprocess
import tempfile
import unittest

HERE = pathlib.Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
VENDOR = runpy.run_path(str(PROJECT / "scripts" / "vendor_bhi360_four.py"))


class UploadContract(unittest.TestCase):
    def test_sketch_with_real_bosch_driver(self):
        self.assertEqual(VENDOR["source_digest"](VENDOR["DEST"]), VENDOR["PORT_SHA256"])
        self.assertTrue(shutil.which("gcc") and shutil.which("g++"), "Host gcc/g++ required")
        src = VENDOR["DEST"] / "src"
        with tempfile.TemporaryDirectory() as tmp:
            objects = []
            for name in VENDOR["DRIVER_SOURCES"]:
                obj = pathlib.Path(tmp) / (name + ".o")
                subprocess.run(["gcc", "-std=c99", "-I", src, "-c", src / name, "-o", obj], check=True)
                objects.append(obj)
            binary = pathlib.Path(tmp) / "host_bench"
            subprocess.run(["g++", "-std=c++11", "-Wall", "-Wextra", "-Werror",
                            "-I", HERE / "host", "-I", PROJECT / "include", "-I", src,
                            HERE / "host_bench.cpp", *objects, "-o", binary], check=True)
            for case in ("success", "changed_scan", "wrong_id", "existing", "unqualified", "peer",
                         "wire2", "wire3", "local_queue", "bad_crc", "verify_bit", "verify_timeout",
                         "short_read", "verify_io", "boot_timeout", "last_nack",
                         "reset_io", "config_ready_lost"):
                with self.subTest(case=case):
                    subprocess.run([binary, case], check=True, timeout=10)


if __name__ == "__main__":
    unittest.main()
