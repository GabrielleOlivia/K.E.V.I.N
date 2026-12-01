import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from engine import Simulator, SCENARIOS
from serial_bridge import parse_line
from server import State, RECORDED

class EngineTests(unittest.TestCase):
 def test_shock_is_blocked_for_nonshockable(self):
  p=Simulator();p.set_scenario('asystole');p.shock_charged=True
  self.assertFalse(p.shock('rosc'));self.assertEqual(p.scenario,'asystole')
  p.set_scenario('pea');p.shock_charged=True
  self.assertFalse(p.shock('rosc'));self.assertEqual(p.scenario,'pea')
 def test_shock_only_software_vf_pvt(self):
  p=Simulator();p.set_scenario('vf');p.shock_charged=True
  self.assertTrue(p.shock('pea'));self.assertEqual(p.scenario,'pea');self.assertEqual(p.shocks,1)
 def test_ecg_electrical_activity_is_not_perfusion_during_arrest(self):
  for rhythm in ('pea','asystole','vf','pvt'):
   p=Simulator();p.set_scenario(rhythm)
   snap=p.snapshot()
   self.assertIsNone(snap['hr'],rhythm)
   self.assertFalse(snap['pulse_present'],rhythm)
   self.assertEqual('critical',snap['alert_level'],rhythm)
  p=Simulator();p.set_scenario('asystole')
  self.assertEqual(0,p.snapshot()['ecg_rate'])
  p=Simulator();p.set_scenario('pea')
  self.assertIsNotNone(p.snapshot()['ecg_rate'])
 def test_apnea_oxygen_decline_and_delayed_spo2(self):
  p=Simulator();p.set_scenario('respiratory_arrest')
  for _ in range(250):p.tick(.2)
  self.assertLess(p.spo2,95);self.assertLessEqual(p.displayed_spo2,98)
  self.assertLess(p.hr,146)
 def test_airway_tilt_training_heuristic(self):
  p=Simulator(scenario='positional');p.neck_angle_deg=0;p.tick(.1);a=p.airway
  p.neck_angle_deg=-48;p.tick(.1)
  self.assertLess(p.airway,a)
 def test_cpr_does_not_restore_spontaneous_pulse(self):
  p=Simulator();p.set_scenario('vf');p.cpr=True
  for _ in range(90):p.tick(.2)
  self.assertFalse(p.snapshot()['pulse_present']);self.assertIsNone(p.snapshot()['spo2'])
 def test_parser_real_frame(self):
  self.assertEqual(parse_line('# pressure,t_ms=384312,raw_adc=2512,valid=1,pressure_calibrated=0'),('pressure',2512))
  self.assertEqual(parse_line('# accel,t_ms=384387,sensor=head,x_raw=-3,y_raw=109,z_raw=4091,valid=1'),('imu',(-3,109,4091)))
  self.assertEqual(parse_line('# tof,t_ms=384334,raw_mm=54,err=0,valid=1'),('tof',54.0))
  self.assertEqual(parse_line('# tof,t_ms=1,raw_mm=255,err=7,valid=0')[0],'invalid_tof')
 def test_replay_contains_actual_data(self):
  self.assertEqual(len(RECORDED['records']),964)
  self.assertGreater(RECORDED['duration_ms'],37000)
 def test_disabled_channel_uses_default(self):
  p=State();p.config({'sensor_pressure':False});self.assertEqual(p.snapshot()['sensors']['pressure']['state'],'DEFAULT')
 def test_stale_channel_fault_not_apnea(self):
  p=State();p.config({'source':'serial'});snap=p.snapshot()
  self.assertEqual(snap['sensors']['pressure']['state'],'FAULT')
  self.assertEqual(snap['patient']['scenario'],'normal')

if __name__=='__main__':unittest.main()
