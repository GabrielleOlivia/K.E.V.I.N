"""K.E.V.I.N. local-only monitor: replay real bench data or receive SAMD21 COM3.

Python stdlib web server; optional pyserial for real hardware. Never controls
motors, electrical shocks, medical monitor outputs or other actuators.
"""
from __future__ import annotations
import argparse
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from math import atan2, degrees, sin, pi
from pathlib import Path
import threading
import time
from urllib.parse import urlparse

from engine import Simulator, SCENARIOS
from serial_bridge import SerialBridge
from cpr_motion import CprMotion
from pressure_breaths import PressureBreaths

ROOT = Path(__file__).resolve().parent
RECORDED = json.loads((ROOT / 'assets' / 'recorded_bench.json').read_text(encoding='utf-8'))
SENSORS = ('pressure', 'tof', 'imu', 'imu_chest')
STATIC = {'/': ('index.html', 'text/html'), '/app.js': ('app.js', 'application/javascript'),
          '/styles.css': ('styles.css', 'text/css'),
          '/monitor_audio.js': ('monitor_audio.js', 'application/javascript')}


class State:
    def __init__(self):
        self.lock = threading.RLock()
        self.engine = Simulator()
        self.engine.virtual_scenario_enabled = False
        self.breaths = PressureBreaths()
        self.virtual_modes = {name:'auto' for name in ('ecg','hr','spo2','rr','etco2','bp')}
        self.virtual_values = {'ecg':146,'hr':146,'spo2':98,'rr':36,'etco2':35,'sys_bp':78,'dia_bp':44}
        self.bridge = SerialBridge(self.on_serial)
        self.source = 'serial'  # live-first; no replay mistaken for physical measurements
        self.enabled = {k: True for k in SENSORS}
        self.reading = True
        self.last_tick = time.monotonic()
        self.replay_start = self.last_tick
        self.replay_index = 0
        self.last = {k: {'value': None, 'wall': 0, 'history': deque(maxlen=65)} for k in SENSORS}
        self.last_fault = {}
        self.events = deque(maxlen=35)
        self.pressure_zero = None
        self.pressure_zero_samples = []
        self.pressure_pulse_latch = False
        self.pressure_pulses = deque(maxlen=12)
        self.pressure_link = False
        self.fault_to_apnea_demo = False
        self._fault_apnea_latched = False
        self.tof_link = True
        self.head_link = True
        self.head_zero = None
        self.head_axis = 'x'
        self.head_reverse = False
        self.manual_angle = 0
        self.tof_zero = None
        self.tof_pulse_latch = False
        self.tof_pulses = deque(maxlen=12)
        self.cpr_motion = CprMotion()
        self.cpr_motion.enabled = True
        self.cpr_target = 'hand'
        self.cpr_phys_link = False
        self.auto_stage = 'IDLE'
        self.auto_connect = False
        self.firmware_mode = 'unknown'
        self.shock_outcome = 'no_conversion'
        self.log('LIVE COM3 mode selected. Connect + start sensors after verifying physical wiring. Recorded mode is optional.')

    def log(self, message):
        self.events.appendleft({'t': round(self.engine.time,1), 'text': str(message)[:230]})

    def on_serial(self, kind, value):
        with self.lock:
            if kind == 'info':
                self.log(value)
                self._auto_step(str(value))
            elif kind.startswith('fault_'):
                key=kind[6:]
                self.last_fault[key] = time.monotonic()
                if key == 'pressure':
                    self.breaths.reset()
                if key in self.last:
                    self.last[key]['value']=None
                    self.last[key]['wall']=0
                self.log(value)
            elif kind.startswith('invalid_') and self.source == 'serial':
                key={'accel':'imu'}.get(kind[8:],kind[8:])
                if key in self.last:
                    prior=self.last[key]['value']
                    self.last[key]['value']=None
                    self.last[key]['wall']=0
                    if prior is not None:
                        self.log(f'{key.upper()} invalid sample — missing target/data; not a medical event.')
            elif self.source == 'serial' and self.reading:
                self.ingest(kind, value)

    def _auto_step(self, line):
        """Gated auto-setup for three-module, no-pressure, and restored-A2
        four-physical-sensor firmware. Never bypass sensorhub safety gates.
        """
        if not self.auto_connect:
            return
        if line.startswith('CONNECTED ') and self.auto_stage == 'CONNECTING':
            # Ask firmware for a banner; unlike immediate c this works if
            # opening COM3 reset the SAMD21 before setup() finishes.
            self.auto_stage = 'GET FIRMWARE'
            self.bridge.send('h')
        elif line.startswith('KEVIN ') and self.auto_stage == 'GET FIRMWARE':
            if 'DUAL IMU + ToF NO-PRESSURE' in line:
                self.firmware_mode = 'dual_imu_tof'
                self.enabled['pressure'] = False
                self.log('NO-PRESSURE firmware: pressure absent; virtual respiration stays synthetic.')
            elif 'RESTORED A2 FOUR PHYSICAL SENSORS' in line:
                self.firmware_mode = 'four_a2_restored'
                self.enabled['pressure'] = True
                self.log('Restored-A2 four-sensor firmware detected; expecting real pressure and both IMUs.')
            elif 'THREE-MODULE BENCH' in line:
                self.firmware_mode = 'three_module'
            else:
                self.auto_stage = 'BLOCKED: UNSUPPORTED FIRMWARE'
                self.auto_connect = False
                self.log('Unsupported firmware banner. Inspect manually; no sensor start commands sent.')
                return
            self.auto_stage = 'INIT BUSES'
            self.bridge.send('c')
        elif line.startswith('STATUS ') and self.auto_stage == 'INIT BUSES':
            self.auto_stage = 'SCAN 1/2'
            self.bridge.send('i')
        elif self.auto_stage.startswith('SCAN') and line.startswith(
                'TWO_BUS_SCAN_OK' if self.firmware_mode in ('dual_imu_tof', 'four_a2_restored') else 'THREE_SCAN_OK'):
            try:
                consecutive = int(line.rsplit('=', 1)[1])
            except (ValueError, IndexError):
                return
            if consecutive == 0:
                self.auto_stage = 'BLOCKED: I2C SCAN FAILED'
                self.auto_connect = False
                self.log('AUTO INIT STOPPED: verify wiring, power and SensorHub ports.')
            elif consecutive == 1 and self.auto_stage == 'SCAN 1/2':
                self.auto_stage = 'SCAN 2/2'
                self.bridge.send('i')
            elif consecutive >= 2 and self.auto_stage == 'SCAN 2/2':
                self.auto_stage = 'CHECK IMU IDS'
                self.bridge.send('s')
        elif (line.startswith(('HEAD_IMU_IDS_FAILED', 'FOUR_IMU_IDS_FAILED'))
              and self.auto_stage == 'CHECK IMU IDS'):
            self.auto_stage = 'BLOCKED: IMU ID FAILED'
            self.auto_connect = False
        elif (line.startswith('HEAD_IMU_IDS_OK') and self.auto_stage == 'CHECK IMU IDS'
              and self.firmware_mode == 'three_module'):
            self.auto_stage = 'BOOT HEAD IMU'
            self.bridge.send('m')
        elif (line.startswith('FOUR_IMU_IDS_OK') and self.auto_stage == 'CHECK IMU IDS'
              and self.firmware_mode in ('dual_imu_tof', 'four_a2_restored')):
            self.auto_stage = 'BOOT BOTH IMUS'
            self.bridge.send('m')
        elif (line.startswith('IMU_READY role=head') and self.auto_stage == 'BOOT HEAD IMU'
              and self.firmware_mode == 'three_module'):
            self.auto_stage = 'START ACQUISITION'
            self.bridge.send('g')
        elif (line.startswith('IMU_BOOT_RESULT role=chest ') and self.auto_stage == 'BOOT BOTH IMUS'
              and self.firmware_mode in ('dual_imu_tof', 'four_a2_restored')):
            # Both independent boot attempts completed. Other validated
            # physical sensors remain available if one IMU fails.
            self.auto_stage = 'START ACQUISITION'
            self.bridge.send('g')
        elif (line.startswith(('PRESSURE_PRESENT ', 'TOF_READY ', 'ACQUIRE_START '))
              and self.auto_stage == 'START ACQUISITION'):
            self.auto_stage = 'LIVE STREAMING'
            self.auto_connect = False
        elif line.startswith('COM DISCONNECTED') and self.auto_stage not in ('IDLE', 'LIVE STREAMING'):
            self.auto_stage = 'DISCONNECTED'
            self.auto_connect = False

    def ingest(self, kind, val):
        if kind not in SENSORS or not self.enabled[kind]:
            return
        w = time.monotonic()
        self.last[kind]['value'] = val
        self.last[kind]['wall'] = w
        if kind in ('imu', 'imu_chest'):
            self.last[kind]['history'].append(list(val))
        else:
            self.last[kind]['history'].append(val)
        if kind == 'pressure':
            self.breaths.ingest(val,w)
            if self.pressure_zero_samples is not None and len(self.pressure_zero_samples) < 30:
                # Explicit zero command is required; otherwise samples list is empty.
                pass
            if getattr(self, '_zero_capture', False):
                self.pressure_zero_samples.append(val)
                if len(self.pressure_zero_samples) >= 30:
                    samples = self.pressure_zero_samples
                    self._zero_capture = False
                    if max(samples) - min(samples) <= 20:
                        self.pressure_zero = round(sum(samples) / len(samples))
                        self.breaths.zero() # explicit room-air reference requires new stable 30-frame capture
                        self.pressure_pulses.clear()
                        self.pressure_pulse_latch = False
                        self.log(f'Room-air reference set: {self.pressure_zero} raw counts, ±10 display band. Not kPa.')
                    else:
                        self.log('Pressure zero REFUSED: sample spread exceeds 20 counts.')
            if self.pressure_zero is not None:
                delta = val - self.pressure_zero
                if abs(delta) >= 180 and not self.pressure_pulse_latch:
                    self.pressure_pulse_latch = True
                    self.pressure_pulses.append(w)
                    # Wait for at least 2 actual pressure events before arming breath link.
                    if len(self.pressure_pulses) >= 2:
                        self.engine.pressure_breaths_armed = True
                    self.engine.pressure_breath_age = 0
                elif abs(delta) <= 65:
                    self.pressure_pulse_latch = False
        elif kind == 'tof':
            if self.tof_link:
                self.cpr_motion.ingest(val, w)

    def sensor(self, key):
        item = self.last[key]
        if not self.enabled[key]:
            return {'state': 'DEFAULT', 'value': None, 'age': None, 'reason': 'User disabled this sensor'}
        if not self.reading:
            return {'state': 'DEFAULT', 'value': None, 'age': None, 'reason': 'Acquisition paused'}
        if self.source == 'serial' and not self.bridge.connected:
            return {'state': 'FAULT', 'value': None, 'age': None, 'reason': 'COM port not connected; default fallback'}
        age = time.monotonic() - item['wall']
        if age > 2.5:
            return {'state': 'FAULT', 'value': None, 'age': round(age,1) if item['wall'] else None,
                    'reason': 'No recent samples; default fallback, not respiratory arrest'}
        label = {'replay':'RECORDED', 'serial':'LIVE', 'demo':'DEMO'}[self.source]
        return {'state': label, 'value': item['value'], 'age': round(age,2), 'reason':'Valid recent sample'}

    def _emit_replay(self, now):
        data = RECORDED['records']
        duration = RECORDED['duration_ms'] / 1000
        elapsed = now - self.replay_start
        if elapsed > duration:
            self.replay_start = now
            self.replay_index = 0
            elapsed = 0
            # clear data timestamps; new replay is a fresh segment
            self.log('Recorded bench segment restarted (37.4-second loop).')
        while self.replay_index < len(data) and data[self.replay_index][0]/1000 <= elapsed:
            _, kind, value = data[self.replay_index]
            self.ingest('imu' if kind == 'accel' else kind, value)
            self.replay_index += 1

    def update(self):
        now = time.monotonic()
        dt = max(0, min(.25, now-self.last_tick))
        self.last_tick = now
        if self.source == 'replay' and self.reading:
            self._emit_replay(now)
        if self.source == 'demo' and self.reading:
            t = now
            if self.enabled['pressure'] and now - self.last['pressure']['wall'] > .14:
                self.ingest('pressure', round(2511 + 3*sin(t*.4)))
            if self.enabled['tof'] and now - self.last['tof']['wall'] > .10:
                self.ingest('tof', round(60 + 8*sin(t*.8)))
            if self.enabled['imu'] and now - self.last['imu']['wall'] > .12:
                self.ingest('imu', [round(30*sin(t*.3)),120,4090])
        ps = self.sensor('pressure')
        ts = self.sensor('tof')
        hs = self.sensor('imu')
        # In live mode, a connected pressure module is the physical respiration
        # input. A complete ADC rise+return is one bench 'breath-like' cycle.
        pressure_live = (ps['value'] is not None and ps['state'] in ('LIVE','RECORDED')
                         and self.reading and self.enabled['pressure'])
        breath = self.breaths.snapshot(now,pressure_live)
        self.engine.physical_pressure_active = pressure_live and self.source != 'demo'
        self.engine.physical_breath_recent = bool(
            breath['last_cycle_age_s'] is not None and breath['last_cycle_age_s'] < breath['timeout_s'])
        self.engine.physical_breath_rr = float(breath['rr_bpm'] or 0)
        self.engine.pressure_link_breathing = False  # v3 uses full cycles, not v2 peak-only heuristic
        # Data loss always returns ONLY the affected subsystem to DEFAULT;
        # a disconnected ADC never becomes a synthetic emergency diagnosis.
        # When not opted-in, the neck angle is purely manual/instructor controlled.
        angle = self.manual_angle
        if self.head_link and hs['value'] is not None:
            x,y,z = hs['value']
            raw_pitch = degrees(atan2(x if self.head_axis == 'x' else y, z))
            if self.head_zero is None:
                self.head_zero = raw_pitch  # first live reading, assumed resting neutral
                self.log('Head IMU initial pose assumed neutral; recalibrate with button if needed.')
            if self.head_zero is not None:
                angle = (raw_pitch-self.head_zero) * (-1 if self.head_reverse else 1)
        self.engine.neck_angle_deg = angle
        if self.tof_link:
            measured = self.cpr_motion.snapshot(now, ts['value'] is not None, self.source)
            self.engine.cpr = measured['detected'] and self.cpr_phys_link
            self.engine.cpr_rate = measured['rate_cpm']
        # In a physical CPR session, synthetic CPR cannot continue when ToF is missing.
        if self.engine.running:
            self.engine.tick(dt)

    def snapshot(self):
        with self.lock:
            self.update()
            info = self.engine.snapshot()
            ps, ts, hs = (self.sensor(k) for k in ('pressure', 'tof', 'imu'))
            cs = self.sensor('imu_chest')
            pd = None if ps['value'] is None or self.pressure_zero is None else ps['value'] - self.pressure_zero
            breath = self.breaths.snapshot(time.monotonic(),ps['value'] is not None)
            ps.update({'baseline': breath['reference_adc'], 'delta': breath['delta_adc'],
                       'classification': breath['status'],
                       'breaths':breath['breaths'], 'observed_rr':breath['rr_bpm'],
                       'reference_source':breath['reference_source']})
            info = self._vitals(info, ps, breath)
            hs['pitch_axis'] = self.head_axis
            hs['neutral_set'] = self.head_zero is not None
            return {'patient':info, 'source':self.source, 'read_enabled':self.reading,
                'serial_connected':self.bridge.connected, 'auto_stage':self.auto_stage, 'firmware_mode':self.firmware_mode,
                'sensors':{'pressure':ps,'tof':ts,'imu':hs,'imu_chest':cs},
                'sensor_enabled':self.enabled.copy(),
                'breathing':breath, 'virtual_modes':self.virtual_modes.copy(),
                'virtual_values':self.virtual_values.copy(),
                'history':{k:list(self.last[k]['history'])[-48:] for k in SENSORS},
                'links':{'pressure':self.pressure_link,'head':self.head_link,'tof_cpr':self.tof_link},
                'manual_angle':self.manual_angle, 'head_axis':self.head_axis,
                'head_reverse':self.head_reverse, 'neutral_pitch_set': self.head_zero is not None,
                'pressure_breath_armed':self.engine.pressure_breaths_armed,
                'fault_to_apnea_demo':self.fault_to_apnea_demo, 'cpr_phys_link':self.cpr_phys_link,
                'pressure_zero_capturing':self.breaths.manual_capture,
                'tof_zero':self.cpr_motion.zero, 'cpr_target':self.cpr_target, 'cpr_motion':self.cpr_motion.snapshot(time.monotonic(),
                    self.tof_link and ts['value'] is not None, self.source), 'shock_outcome':self.shock_outcome,
                'events':list(self.events)[:16], 'scenarios':SCENARIOS,
                'replay_s': round((time.monotonic()-self.replay_start)% (RECORDED['duration_ms']/1000),1)}

    def _vitals(self, info, pressure, breath):
        """One per-channel virtual override panel; does not overwrite raw sensors."""
        info['vital_sources']={}
        mapping={'ecg':'ecg_rate','hr':'hr','spo2':'spo2','rr':'rr','etco2':'etco2'}
        limits={'ecg':(0,250),'hr':(0,250),'spo2':(0,100),'rr':(0,100),'etco2':(0,100)}
        for name,field in mapping.items():
            mode=self.virtual_modes[name]
            if mode=='off':
                info[field]=None
                info['vital_sources'][name]='OFF'
            elif mode=='manual':
                info[field]=round(self.virtual_values[name])
                info['vital_sources'][name]='VIRTUAL MANUAL'
            elif name=='rr' and pressure['value'] is not None and self.source!='demo':
                info['rr']=breath['rr_bpm'] if breath['rr_bpm'] is not None else 0
                info['vital_sources'][name]='PHYSICAL PRESSURE CYCLES · TRAINING PROXY'
            elif name=='rr':
                info[field]=round(info[field]) if info[field] is not None else 36
                info['vital_sources'][name]='DEFAULT MODEL'
            else:
                info['vital_sources'][name]='SYNTHETIC MODEL'
        mode=self.virtual_modes['bp']
        if mode=='off':
            info['bp']='--/--';info['vital_sources']['bp']='OFF'
        elif mode=='manual':
            info['bp']=f"{round(self.virtual_values['sys_bp'])}/{round(self.virtual_values['dia_bp'])}"
            info['vital_sources']['bp']='VIRTUAL MANUAL'
        else:
            info['vital_sources']['bp']='SYNTHETIC MODEL'
        if info['rr'] is None: info['rr']=None
        return info

    def config(self, settings):
        with self.lock:
            self.update()
            for k,v in settings.items():
                if k == 'source' and v in ('replay','serial','demo'):
                    if v != 'serial' and self.bridge.connected:
                        self.bridge.disconnect()
                    self.source=v
                    self.auto_connect=False
                    self.auto_stage='DISCONNECTED' if v=='serial' else 'NOT LIVE'
                    self.tof_link=(v=='serial' and self.enabled['tof'])
                    self.cpr_motion.enabled=self.tof_link
                    self.cpr_motion.reset()
                    self.engine.cpr=False
                    if v == 'serial':
                        self.engine.speed=1
                    self.replay_start=time.monotonic()
                    self.replay_index=0
                    self.engine.pressure_breaths_armed=False
                    self.pressure_pulses.clear()
                    self.pressure_zero=None
                    self.breaths.reset()
                    self.head_zero=None
                    self.firmware_mode='unknown'
                    for node in self.last.values():
                        node['wall']=0
                        node['value']=None
                        node['history'].clear()
                    self.log('Measurement source changed to '+v.upper())
                elif k=='reading' and isinstance(v,bool):
                    self.reading=v
                    if v and self.enabled['tof']:
                        self.tof_link=True
                        self.cpr_motion.enabled=True
                    if v and self.source=='replay':
                        self.replay_start=time.monotonic()
                        self.replay_index=0
                    if not v:
                        self.engine.pressure_breaths_armed=False
                        self.tof_link=False
                        self.cpr_motion.enabled=False
                        self.engine.cpr=False
                    self.log('Sensor acquisition '+('STARTED' if v else 'PAUSED'))
                elif k=='run' and isinstance(v,bool):
                    self.engine.running=v
                elif k=='scenario_enabled' and isinstance(v,bool):
                    self.engine.virtual_scenario_enabled=v
                    self.log('Instructor virtual scenario '+('ENABLED' if v else 'OFF — physical/default inputs active'))
                elif k.startswith('virtual_mode_') and k[13:] in self.virtual_modes and v in ('auto','manual','off'):
                    self.virtual_modes[k[13:]]=v
                elif k.startswith('virtual_value_') and k[14:] in self.virtual_values and type(v) in (float,int):
                    prop=k[14:]
                    lo,hi={'ecg':(0,250),'hr':(0,250),'spo2':(0,100),'rr':(0,100),'etco2':(0,100),'sys_bp':(0,180),'dia_bp':(0,130)}[prop]
                    self.virtual_values[prop]=max(lo,min(hi,float(v)))
                elif k=='scenario' and v in SCENARIOS:
                    self.engine.set_scenario(v)
                    if v == 'positional' and not self.head_link:
                        self.manual_angle = -43  # instructor example; NO clinical threshold
                    self.log(self.engine.last_note)
                elif k=='speed' and v in (1,2,4):
                    self.engine.speed=1 if self.source=='serial' else v
                elif k=='manual_angle' and type(v) in (int,float):
                    self.manual_angle=max(-60,min(60,float(v)))
                elif k=='neck_threshold_deg' and type(v) in (int,float):
                    self.engine.neck_threshold_deg=max(10,min(45,float(v)))
                elif k=='cpr_rate' and type(v) in (int,float):
                    self.engine.cpr_rate=int(max(60,min(160,v)))
                elif k=='cpr' and isinstance(v,bool):
                    self.tof_link=False
                    self.cpr_motion.enabled=False
                    self.engine.cpr=v
                    self.log('Manual simulated CPR '+('ON' if v else 'OFF'))
                elif k=='head_axis' and v in ('x','y'):
                    self.head_axis=v; self.head_zero=None
                elif k=='head_reverse' and isinstance(v,bool):
                    self.head_reverse=v
                elif k=='fault_to_apnea_demo' and isinstance(v,bool):
                    self.fault_to_apnea_demo=v
                    self._fault_apnea_latched=False
                    self.log('TRAINING fault-to-apnoea shortcut '+('ON (NOT CLINICAL)' if v else 'OFF'))
                elif k=='pressure_link' and isinstance(v,bool):
                    self.pressure_link=v
                    self.engine.pressure_breaths_armed=False
                    self.pressure_pulses.clear()
                    self.log('Experimental pressure-breath link '+('ON' if v else 'OFF'))
                elif k=='head_link' and isinstance(v,bool):
                    self.head_link=v
                elif k=='cpr_phys_link' and isinstance(v,bool):
                    self.cpr_phys_link=v
                    self.log('Physical CPR movement → virtual perfusion '+('ENABLED' if v else 'OFF'))
                elif k=='tof_link' and isinstance(v,bool):
                    self.tof_link=v
                    self.cpr_motion.enabled=v
                    self.cpr_motion.reset()
                    if not v: self.engine.cpr=False
                    self.log('ToF-driven CPR movement ' + ('ARMED: SET RESTING ZERO BEFORE MOTION' if v else 'OFF'))
                elif k=='tof_direction' and v in ('closer','farther'):
                    self.cpr_motion.direction=v
                    self.cpr_motion.reset()
                elif k=='cpr_target' and v in ('hand','manikin'):
                    self.cpr_target=v
                    self.cpr_motion.reset()
                elif k=='tof_threshold' and type(v) in (float,int):
                    self.cpr_motion.threshold=max(5.0,min(40.0,float(v)))
                    self.cpr_motion.reset()
                elif k=='shock_outcome' and v in ('no_conversion','pea','rosc'):
                    self.shock_outcome=v
                elif k.startswith('sensor_') and k[7:] in SENSORS and isinstance(v,bool):
                    self.enabled[k[7:]]=v
                    if k=='sensor_tof' and not v:
                        self.tof_link=False
                        self.cpr_motion.enabled=False
                        self.engine.cpr=False
                    if k=='sensor_pressure':
                        self.breaths.reset()
                        self.engine.pressure_breaths_armed=False
                    if k=='sensor_imu': self.head_zero=None
                    if k=='sensor_tof' and v:
                        self.tof_link=True
                        self.cpr_motion.enabled=True
                    self.log(f'{k[7:].upper()} sensor '+('ENABLED' if v else 'DEFAULT fallback'))
            return self.snapshot()

    def action(self, name, args):
        with self.lock:
            self.update()
            if name=='reset_patient':
                prev_source = self.source
                self.engine.reset()
                self.engine.virtual_scenario_enabled=False
                self.breaths.reset()
                self.log('Patient physiology reset; source remains '+prev_source.upper())
            elif name=='zero_pressure':
                if self.sensor('pressure')['value'] is None:
                    self.log('Pressure zero blocked — require valid readings.')
                else:
                    self.pressure_zero_samples=[]
                    self._zero_capture=True
                    self.pressure_zero=None
                    self.log('Capturing 30 pressure samples in breath detector. Port MUST BE VENTED and untouched.')
            elif name=='zero_head':
                hs=self.sensor('imu')
                if hs['value'] is None:
                    self.log('Head neutral blocked — IMU not available.')
                else:
                    x,y,z=hs['value']
                    self.head_zero=degrees(atan2(x if self.head_axis=='x' else y,z))
                    self.log('Head IMU neutral recorded. One IMU cannot measure real head/chest angle.')
            elif name=='zero_tof':
                ts=self.sensor('tof')
                if not self.tof_link or ts['value'] is None:
                    self.log('CPR ToF zero BLOCKED: enable ToF input and ensure valid live range.')
                else:
                    self.cpr_motion.start_zero()
                    self.log('ToF calibration: 12 distance samples; keep fixed sensor and target STILL.')
            elif name=='manual_breath':
                self.engine.assisted_ventilation_time=1.5
                self.log('INSTRUCTOR simulated ventilation event; not measured airflow.')
            elif name=='charge_shock':
                if self.engine.virtual_scenario_enabled and self.engine.scenario in ('vf','pvt'):
                    self.engine.shock_charged=True
                    self.log('VIRTUAL defibrillator CHARGED (software only).')
                else:
                    self.log('Charge blocked — rhythm not VF/pVT.')
            elif name=='deliver_shock':
                ok=self.engine.shock(self.shock_outcome) if self.engine.virtual_scenario_enabled else False
                self.log(('SHOCK EVENT: ' if ok else 'BLOCKED: ')+(self.engine.last_note if self.engine.virtual_scenario_enabled else 'Instructor scenario is OFF.'))
            elif name in ('connect_serial','connect_serial_auto'):
                port=str(args.get('port','COM3')).strip()
                if not port or len(port)>60: raise ValueError('Invalid port')
                self.source='serial'
                self.reading=True
                self.auto_connect=(name=='connect_serial_auto')
                self.firmware_mode='unknown'
                self.auto_stage='CONNECTING' if self.auto_connect else 'MANUAL INIT'
                self.cpr_motion.reset()
                if not self.bridge.connect(port):
                    self.log('COM port already connected. Disconnect before restarting initialization.')
                else:
                    self.log('Opening '+port+' at 115200; '+('automatic gated scans/IMU boot' if self.auto_connect else 'manual init')+'.')
            elif name=='disconnect_serial':
                self.auto_connect=False
                self.auto_stage='DISCONNECTED'
                self.tof_link=False
                self.cpr_motion.enabled=False
                self.engine.cpr=False
                self.bridge.disconnect()
                self.log('COM connection closed.')
            elif name=='serial_cmd':
                cmd=args.get('command','')
                if not self.bridge.send(cmd): self.log('COM command blocked or not connected: '+str(cmd))
                else: self.log('SAMD21 command sent: '+cmd)
            else:
                raise ValueError('Unknown action')
            return self.snapshot()


STATE = State()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass

    def _response(self, code, body, content_type):
        self.send_response(code)
        self.send_header('Content-Type', content_type)
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        url=urlparse(self.path).path
        if url=='/api/state':
            return self._response(200,json.dumps(STATE.snapshot()).encode(),'application/json; charset=utf-8')
        if url in STATIC:
            filename,ctype=STATIC[url]
            return self._response(200,(ROOT/filename).read_bytes(),ctype+'; charset=utf-8')
        return self._response(404,b'Not found','text/plain')

    def do_POST(self):
        if self.path not in ('/api/config','/api/action'):
            return self._response(404,b'Not found','text/plain')
        try:
            n=int(self.headers.get('Content-Length', '0'))
            if not (0<n<=12000): raise ValueError('Invalid request size')
            obj=json.loads(self.rfile.read(n))
            if not isinstance(obj,dict): raise ValueError('JSON object required')
            if self.path=='/api/config': result=STATE.config(obj)
            else: result=STATE.action(str(obj.get('action','')),obj)
            return self._response(200,json.dumps(result).encode(),'application/json')
        except (ValueError,TypeError) as exc:
            return self._response(400,json.dumps({'error':str(exc)}).encode(),'application/json')


def main():
    ap=argparse.ArgumentParser(description='K.E.V.I.N. interactive local monitor (training only)')
    ap.add_argument('--port',type=int,default=8765)
    ap.add_argument('--no-open',action='store_true')
    args=ap.parse_args()
    host='127.0.0.1'
    server=ThreadingHTTPServer((host,args.port),Handler)
    url=f'http://{host}:{args.port}/'
    print('K.E.V.I.N. training simulator: '+url,flush=True)
    print('Close PlatformIO serial monitor before Connect COM. Ctrl+C to stop.',flush=True)
    if not args.no_open:
        threading.Timer(.6,lambda: __import__('webbrowser').open(url)).start()
    try:
        server.serve_forever(poll_interval=.3)
    except KeyboardInterrupt:
        pass
    finally:
        STATE.bridge.disconnect()
        server.server_close()


if __name__=='__main__':
    main()
