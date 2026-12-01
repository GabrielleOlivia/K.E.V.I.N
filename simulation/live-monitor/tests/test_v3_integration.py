import sys,time,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from server import State

class PhysicalPriorityTests(unittest.TestCase):
 def online(self):
  st=State();st.bridge.connected=True;st.source='serial'
  return st
 def test_pressure_flat_means_training_no_breath_not_sensor_fault(self):
  st=self.online()
  for i in range(25):st.on_serial('pressure',2510 + i%3-1)
  st.breaths.first_sample_at=time.monotonic()-6
  snap=st.snapshot()
  self.assertEqual('LIVE',snap['sensors']['pressure']['state'])
  self.assertEqual('NO BREATH DETECTED',snap['breathing']['status'])
  self.assertEqual(0,snap['patient']['rr'])
  self.assertEqual(0,snap['patient']['effective_ventilation'])
  self.assertTrue(snap['patient']['vital_sources']['rr'].startswith('PHYSICAL'))
 def test_flat_pressure_raises_warning_not_cardiac_arrest(self):
  st=self.online()
  for i in range(25):st.on_serial('pressure',2510 + i%3-1)
  st.breaths.first_sample_at=time.monotonic()-6
  snap=st.snapshot()
  self.assertEqual('NO BREATH DETECTED',snap['breathing']['status'])
  self.assertEqual('warning',snap['patient']['alert_level'])
  self.assertEqual('SINUS',snap['patient']['rhythm'])
  self.assertTrue(snap['patient']['pulse_present'])
 def test_pressure_disconnection_reverts_only_respiration_to_default(self):
  st=self.online()
  for i in range(17):st.on_serial('pressure',2510)
  st.on_serial('fault_pressure','# PRESSURE_FAULT reason=config_write')
  snap=st.snapshot()
  self.assertEqual('FAULT',snap['sensors']['pressure']['state'])
  self.assertEqual('SENSOR FAULT',snap['breathing']['status'])
  self.assertEqual('DEFAULT MODEL',snap['patient']['vital_sources']['rr'])
  self.assertEqual('SYNTHETIC MODEL',snap['patient']['vital_sources']['hr'])
 def test_sensor_disabled_returns_subsystem_to_default(self):
  st=self.online()
  for i in range(18):st.on_serial('pressure',2510)
  st.config({'sensor_pressure':False})
  snap=st.snapshot()
  self.assertEqual('DEFAULT',snap['sensors']['pressure']['state'])
  self.assertEqual('DEFAULT MODEL',snap['patient']['vital_sources']['rr'])
 def test_instructor_scenario_requires_explicit_activation_for_shock(self):
  st=self.online()
  st.config({'scenario':'vf'})
  self.assertFalse(st.snapshot()['patient']['shock_enabled'])
  st.action('charge_shock',{})
  self.assertFalse(st.snapshot()['patient']['shock_charged'])
  st.config({'scenario_enabled':True})
  self.assertTrue(st.snapshot()['patient']['shock_enabled'])
  st.action('charge_shock',{})
  self.assertTrue(st.snapshot()['patient']['shock_charged'])
 def test_per_vital_manual_override_only_one_channel(self):
  st=self.online()
  st.config({'virtual_mode_spo2':'manual','virtual_value_spo2':91})
  snap=st.snapshot()
  self.assertEqual(91,snap['patient']['spo2'])
  self.assertEqual('VIRTUAL MANUAL',snap['patient']['vital_sources']['spo2'])
  self.assertEqual('SYNTHETIC MODEL',snap['patient']['vital_sources']['hr'])
 def test_physical_cpr_not_linked_to_circulation_by_default(self):
  st=self.online()
  self.assertFalse(st.cpr_phys_link)
  st.cpr_motion.zero=70
  st.on_serial('tof',50)
  self.assertEqual(1,st.cpr_motion.count)
  self.assertFalse(st.snapshot()['patient']['cpr'])
  st.config({'cpr_phys_link':True})
  self.assertTrue(st.snapshot()['patient']['cpr'])

if __name__=='__main__':unittest.main()
