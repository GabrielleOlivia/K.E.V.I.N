"""Offline regression for guarded restored-A2, four-physical-sensor startup.

This does not use hardware, serial ports or actual lab voltage/continuity.
"""
import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from server import State
from serial_bridge import parse_line


class FakeBridge:
    connected = True

    def __init__(self):
        self.sent = []

    def send(self, command):
        self.sent.append(command)
        return True


class RestoredFourTests(unittest.TestCase):
    def begin(self):
        st = State()
        fake = FakeBridge()
        st.bridge = fake
        st.auto_connect = True
        st.auto_stage = 'CONNECTING'
        st.on_serial('info', 'CONNECTED COM3')
        st.on_serial('info', 'KEVIN RESTORED A2 FOUR PHYSICAL SENSORS v0.1 EXPERIMENTAL')
        self.assertEqual('four_a2_restored', st.firmware_mode)
        self.assertTrue(st.enabled['pressure'])
        self.assertEqual(['h', 'c'], fake.sent)
        st.on_serial('info', 'STATUS pressure_A2_ack=1 tof_B1_ack=1')
        return st, fake

    def test_scans_and_ids_gate_boot_and_pressure_remains_live(self):
        st, fake = self.begin()
        self.assertEqual('i', fake.sent[-1])
        st.on_serial('info', 'TWO_BUS_SCAN_OK consecutive=1')
        self.assertEqual(['h', 'c', 'i', 'i'], fake.sent)
        st.on_serial('info', 'TWO_BUS_SCAN_OK consecutive=2')
        self.assertEqual('s', fake.sent[-1])
        st.on_serial('info', 'FOUR_IMU_IDS_OK')
        self.assertEqual('m', fake.sent[-1])
        st.on_serial('info', 'IMU_BOOT_RESULT role=head ready=1')
        self.assertEqual('m', fake.sent[-1])
        st.on_serial('info', 'IMU_BOOT_RESULT role=chest ready=1')
        self.assertEqual('g', fake.sent[-1])
        st.on_serial('info', 'PRESSURE_PRESENT A2 0x68')
        self.assertEqual('LIVE STREAMING', st.auto_stage)
        st.on_serial('pressure', 2540)
        st.on_serial('tof', 50.0)
        st.on_serial('imu', (1, 2, 4000))
        st.on_serial('imu_chest', (3, 4, 4000))
        snapshot = st.snapshot()
        for key in ('pressure', 'tof', 'imu', 'imu_chest'):
            self.assertEqual('LIVE', snapshot['sensors'][key]['state'])

    def test_missing_a2_address_blocks_autoboot(self):
        st, fake = self.begin()
        st.on_serial('info', 'TWO_BUS_SCAN_OK consecutive=0')
        self.assertTrue(st.auto_stage.startswith('BLOCKED'))
        self.assertNotIn('m', fake.sent)
        self.assertNotIn('g', fake.sent)

    def test_new_four_sensor_telemetry_parser(self):
        self.assertEqual(('pressure', 2540),
                         parse_line('# pressure,t_ms=20,raw_adc=2540,valid=1,pressure_calibrated=0'))
        self.assertEqual(('imu_chest', (10, 20, 4000)),
                         parse_line('# accel,t_ms=30,sensor=chest,x_raw=10,y_raw=20,z_raw=4000,valid=1'))
        self.assertEqual(('tof', 52.0),
                         parse_line('# tof,t_ms=60,raw_mm=52,err=0,valid=1'))


if __name__ == '__main__':
    unittest.main()
