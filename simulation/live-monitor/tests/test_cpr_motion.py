import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from cpr_motion import CprMotion
from server import State

class CprMotionTests(unittest.TestCase):
 def detector(self):
  d=CprMotion();d.enabled=True;d.start_zero()
  for i in range(12):d.ingest(60+(i%3)*.2,i*.1)
  self.assertFalse(d.calibrating);self.assertAlmostEqual(d.zero,60.2,delta=.1)
  return d
 def test_calibration_rejects_moving_target(self):
  d=CprMotion();d.enabled=True;d.start_zero()
  for i in range(12):d.ingest(50+(i%2)*12,i*.1)
  self.assertIsNone(d.zero);self.assertIn('unstable',d.calibration_error)
 def test_counts_only_after_recoil(self):
  d=self.detector();t=2.0
  for x in [60,53,49,44,40,40,41,43]:d.ingest(x,t);t+=.05
  self.assertEqual(d.count,1) # held compression is not multiple cycles
  d.ingest(59,t+.05)
  self.assertFalse(d.latched);self.assertGreaterEqual(d.last_peak,19)
  t+=.5
  d.ingest(50,t);d.ingest(40,t+.1);d.ingest(60,t+.2)
  self.assertEqual(d.count,2);self.assertGreater(d.snapshot(t+.2,True,'serial')['rate_cpm'],0)
 def test_stale_signal_stops_detected_cpr(self):
  d=self.detector();d.ingest(47,2.0);d.ingest(60,2.15)
  self.assertTrue(d.snapshot(2.2,True,'serial')['detected'])
  self.assertFalse(d.snapshot(4.0,False,'serial')['detected'])
  self.assertEqual(d.snapshot(4.0,False,'serial')['rate_cpm'],0)
 def test_direction_reverse(self):
  d=self.detector();d.direction='farther';d.reset()
  d.zero=60;d.ingest(73,5.);d.ingest(60,5.2)
  self.assertEqual(d.count,1)
 def test_manual_link_off_is_not_physical_cpr(self):
  s=State();s.cpr_motion.enabled=True;s.tof_link=True;s.config({'reading':False});
  self.assertFalse(s.tof_link)
  self.assertFalse(s.snapshot()['patient']['cpr'])
 def test_auto_initialization_refuses_failed_scans(self):
  s=State();sent=[];s.bridge.send=lambda v:sent.append(v) or True
  s.auto_connect=True;s.auto_stage='CONNECTING';s._auto_step('CONNECTED COM3');self.assertEqual(sent,['h'])
  # New startup recognizes the firmware before sending any bus commands.
  s._auto_step('KEVIN THREE-MODULE BENCH v0.1 EXPERIMENTAL');self.assertEqual(sent[-1],'c')
  s._auto_step('STATUS pressure_A2_ack=1');self.assertEqual(sent[-1],'i')
  s._auto_step('THREE_SCAN_OK consecutive=0')
  self.assertIn('BLOCKED',s.auto_stage);self.assertFalse(s.auto_connect)
  self.assertNotIn('g',sent)
 def test_auto_initialization_requires_two_scans_and_imu_ready(self):
  s=State();sent=[];s.bridge.send=lambda v:sent.append(v) or True
  s.auto_connect=True;s.auto_stage='CONNECTING'
  for msg in ['CONNECTED COM3','KEVIN THREE-MODULE BENCH v0.1 EXPERIMENTAL',
              'STATUS pressure_A2_ack=1','THREE_SCAN_OK consecutive=1',
              'THREE_SCAN_OK consecutive=2','HEAD_IMU_IDS_OK',
              'IMU_READY role=head','PRESSURE_PRESENT A2 0x68']:
   s._auto_step(msg)
  self.assertEqual(sent,['h','c','i','i','s','m','g']);self.assertEqual(s.auto_stage,'LIVE STREAMING')
class StreamInvalidationTests(unittest.TestCase):
 def test_valid_tof_then_invalid_clears_live_sample(self):
  st=State();st.bridge.connected=True
  st.on_serial('tof',60.0)
  self.assertEqual(st.sensor('tof')['state'],'LIVE')
  st.on_serial('invalid_tof',{'err':'7'})
  self.assertEqual(st.sensor('tof')['state'],'FAULT')
  self.assertEqual(st.sensor('tof')['value'],None)
 def test_sensor_fault_immediately_marks_transport_failed(self):
  st=State();st.bridge.connected=True;st.on_serial('pressure',2510)
  self.assertEqual(st.sensor('pressure')['state'],'LIVE')
  st.on_serial('fault_pressure','# PRESSURE_FAULT reason=config_write wire_status=2')
  self.assertEqual(st.sensor('pressure')['state'],'FAULT')

if __name__ == "__main__": unittest.main()
