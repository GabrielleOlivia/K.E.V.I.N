"""Offline regression tests for two-bus dual-IMU/ToF auto startup.

No hardware or network required: these tests never touch COM3.
"""
import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from serial_bridge import parse_line
from server import State


class FakeBridge:
    def __init__(self):
        self.connected = True
        self.commands = []

    def send(self, command):
        self.commands.append(command)
        return True


class SerialDualImuTests(unittest.TestCase):
    def test_parser_routes_both_imus_independently(self):
        head = '# accel,t_ms=100,sensor=head,x_raw=100,y_raw=0,z_raw=4096,valid=1'
        chest = '# accel,t_ms=102,sensor=chest,x_raw=0,y_raw=99,z_raw=4080,valid=1'
        self.assertEqual(('imu', (100, 0, 4096)), parse_line(head))
        self.assertEqual(('imu_chest', (0, 99, 4080)), parse_line(chest))
        self.assertEqual('invalid_imu_chest',
                         parse_line('# accel,t_ms=103,sensor=chest,valid=0')[0])

    def test_two_bus_auto_start_continues_after_chest_boot_failure(self):
        st = State()
        fake = FakeBridge()
        st.bridge = fake
        st.auto_connect = True
        st.auto_stage = 'CONNECTING'

        st.on_serial('info', 'CONNECTED COM3')
        self.assertEqual(['h'], fake.commands)

        st.on_serial('info', 'KEVIN DUAL IMU + ToF NO-PRESSURE v0.1 EXPERIMENTAL')
        self.assertEqual('dual_imu_tof', st.firmware_mode)
        self.assertFalse(st.enabled['pressure'])
        self.assertEqual('c', fake.commands[-1])

        st.on_serial('info', 'STATUS pressure_backbone_ack=off tof_B1_ack=1')
        self.assertEqual('i', fake.commands[-1])
        st.on_serial('info', 'TWO_BUS_SCAN_OK consecutive=1')
        self.assertEqual('i', fake.commands[-1])
        st.on_serial('info', 'TWO_BUS_SCAN_OK consecutive=2')
        self.assertEqual('s', fake.commands[-1])
        st.on_serial('info', 'FOUR_IMU_IDS_OK')
        self.assertEqual('m', fake.commands[-1])
        st.on_serial('info', 'IMU_BOOT_RESULT role=head ready=1')
        self.assertEqual('m', fake.commands[-1])  # don't acquire before chest outcome
        st.on_serial('info', 'IMU_FAULT role=chest stage=boot code=-5')
        st.on_serial('info', 'IMU_BOOT_RESULT role=chest ready=0')
        self.assertEqual('g', fake.commands[-1])
        st.on_serial('info', 'ACQUIRE_START head_ready=1 chest_ready=0 tof_ready=1')
        self.assertEqual('LIVE STREAMING', st.auto_stage)

        st.on_serial('imu', (100, 0, 4000))
        st.on_serial('tof', 75.0)
        snap = st.snapshot()
        self.assertEqual('LIVE', snap['sensors']['imu']['state'])
        self.assertEqual('LIVE', snap['sensors']['tof']['state'])
        self.assertEqual('FAULT', snap['sensors']['imu_chest']['state'])
        self.assertEqual('DEFAULT', snap['sensors']['pressure']['state'])

    def test_both_real_xyz_streams_appear_separately(self):
        st = State()
        fake = FakeBridge()
        st.bridge = fake
        st.on_serial('imu', (11, 12, 4000))
        st.on_serial('imu_chest', (21, 22, 4000))
        data = st.snapshot()
        self.assertEqual([11, 12, 4000], list(data['sensors']['imu']['value']))
        self.assertEqual([21, 22, 4000], list(data['sensors']['imu_chest']['value']))
        self.assertNotEqual(data['sensors']['imu']['value'],
                            data['sensors']['imu_chest']['value'])

    def test_failed_scan_never_sends_firmware_boot(self):
        st = State()
        fake = FakeBridge()
        st.bridge = fake
        st.auto_connect = True
        st.auto_stage = 'SCAN 1/2'
        st.firmware_mode = 'dual_imu_tof'
        st.on_serial('info', 'TWO_BUS_SCAN_OK consecutive=0')
        self.assertFalse(st.auto_connect)
        self.assertTrue(st.auto_stage.startswith('BLOCKED'))
        self.assertNotIn('m', fake.commands)


if __name__ == '__main__':
    unittest.main()
