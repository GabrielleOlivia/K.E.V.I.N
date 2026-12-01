import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from pressure_breaths import PressureBreaths

class BreathingTest(unittest.TestCase):
    def test_idle_healthy_sensor_shows_no_breath_and_zero_rate(self):
        p=PressureBreaths()
        for i in range(50): p.ingest(2511 + (i%3)-1, i*.16)
        out=p.snapshot(8.0,True)
        self.assertEqual('NO BREATH DETECTED',out['status'])
        self.assertEqual(0,out['rr_bpm'])
        self.assertEqual('initial_rest_assumption',out['reference_source'])
    def test_full_rise_and_return_counts_once(self):
        p=PressureBreaths()
        for i in range(16): p.ingest(2509, i*.15)
        self.assertEqual(2509,p.baseline)
        p.ingest(2559,3.0)
        p.ingest(2577,3.15)
        self.assertEqual(0,p.completed)
        p.ingest(2515,3.35)
        self.assertEqual(1,p.completed)
        p.ingest(2511,3.45)
        self.assertEqual(1,p.completed)
        self.assertEqual('WAITING / RECENT CYCLE',p.snapshot(4,True)['status'])
    def test_sensor_fault_is_not_apnea(self):
        p=PressureBreaths()
        for i in range(17):p.ingest(2500,i*.15)
        o=p.snapshot(7,False)
        self.assertEqual('SENSOR FAULT',o['status'])
        self.assertIsNone(o['rr_bpm'])
    def test_manual_zero_rejects_moving_target(self):
        p=PressureBreaths();p.zero()
        for i in range(30):p.ingest(2500+3*i,i*.15)
        self.assertIsNone(p.baseline)
        self.assertTrue(p.reference_error)
    def test_no_phantom_cycle_while_held(self):
        p=PressureBreaths()
        for i in range(16):p.ingest(2500,i*.15)
        for i in range(50):p.ingest(2600,3+i*.15)
        self.assertEqual(0,p.completed)
        p.ingest(2502,11)
        self.assertEqual(1,p.completed)

if __name__ == '__main__': unittest.main()
