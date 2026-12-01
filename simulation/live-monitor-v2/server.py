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

ROOT = Path(__file__).resolve().parent
RECORDED = json.loads((ROOT / 'assets' / 'recorded_bench.json').read_text(encoding='utf-8'))
SENSORS = ('pressure', 'tof', 'imu')
STATIC = {'/': ('index.html', 'text/html'), '/app.js': ('app.js', 'application/javascript'),
          '/styles.css': ('styles.css', 'text/css')}


class State:
    def __init__(self):
        self.lock = threading.RLock()
        self.engine = Simulator()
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
        self.tof_link = False
        self.head_link = False
        self.head_zero = None
        self.head_axis = 'x'
        self.head_reverse = False
        self.manual_angle = 0
        self.tof_zero = None
        self.tof_pulse_latch = False
        self.tof_pulses = deque(maxlen=12)
        self.cpr_motion = CprMotion()
        self.cpr_motion.enabled = False
        self.cpr_target = 'hand'
        self.auto_stage = 'IDLE'
        self.auto_connect = False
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
        """Firmware's explicit responses gate the next benign init command.

        Fail closed on bad scans/IDs; never send g before BHI360 is ready.
        This does not control any actuator or shock hardware.
        """
        if not self.auto_connect:
            return
        if line.startswith('CONNECTED ') and self.auto_stage == 'CONNECTING':
            self.auto_stage = 'INIT BUSES'
            self.bridge.send('c')
        elif line.startswith('STATUS ') and self.auto_stage == 'INIT BUSES':
            self.auto_stage = 'SCAN 1/2'
            self.bridge.send('i')
        elif line.startswith('THREE_SCAN_OK consecutive=0') and self.auto_stage.startswith('SCAN'):
            self.auto_stage = 'BLOCKED: I2C SCAN FAILED'
            self.auto_connect = False
            self.log('AUTO INIT STOPPED: verify wiring, power and SensorHub ports before retrying.')
        elif line.startswith('THREE_SCAN_OK consecutive=1') and self.auto_stage == 'SCAN 1/2':
            self.auto_stage = 'SCAN 2/2'
            self.bridge.send('i')
        elif (line.startswith('THREE_SCAN_OK consecutive=2')
              and self.auto_stage == 'SCAN 2/2'):
            self.auto_stage = 'CHECK IMU IDS'
            self.bridge.send('s')
        elif line.startswith('HEAD_IMU_IDS_FAILED') and self.auto_stage == 'CHECK IMU IDS':
            self.auto_stage = 'BLOCKED: IMU ID FAILED'
            self.auto_connect = False
        elif line.startswith('HEAD_IMU_IDS_OK') and self.auto_stage == 'CHECK IMU IDS':
            self.auto_stage = 'BOOT HEAD IMU'
            self.bridge.send('m')
        elif line.startswith('IMU_READY role=head') and self.auto_stage == 'BOOT HEAD IMU':
            self.auto_stage = 'START ACQUISITION'
            self.bridge.send('g')
        elif line.startswith(('PRESSURE_PRESENT ', 'TOF_READY ')) and self.auto_stage == 'START ACQUISITION':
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
        if kind == 'imu':
            self.last[kind]['history'].append(list(val))
        else:
            self.last[kind]['history'].append(val)
        if kind == 'pressure':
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
        self.engine.pressure_link_breathing = self.pressure_link and ps['state'] in ('RECORDED','LIVE','DEMO')
        # Unavailable signal does not trigger apnoea: fall back to scenario physiology.
        if not self.engine.pressure_link_breathing:
            self.engine.pressure_breaths_armed = False
        # Instructor-only fault-injection shortcut. This is explicitly NOT
        # a medical inference and is OFF by default. User-disabled channels
        # or paused acquisition never inject apnea.
        if (self.fault_to_apnea_demo and self.source == 'serial'
                and self.reading and self.enabled['pressure'] and ps['state'] == 'FAULT'):
            if not self._fault_apnea_latched:
                self._fault_apnea_latched = True
                self.engine.set_scenario('respiratory_arrest')
                self.log('TRAINING FAULT INJECTION: pressure I2C loss -> simulated apnoea. This is NOT a diagnosis.')
        else:
            self._fault_apnea_latched = False
        # When not opted-in, the neck angle is purely manual/instructor controlled.
        angle = self.manual_angle
        if self.head_link and hs['value'] is not None:
            x,y,z = hs['value']
            raw_pitch = degrees(atan2(x if self.head_axis == 'x' else y, z))
            if self.head_zero is not None:
                angle = (raw_pitch-self.head_zero) * (-1 if self.head_reverse else 1)
        self.engine.neck_angle_deg = angle
        if self.tof_link:
            measured = self.cpr_motion.snapshot(now, ts['value'] is not None, self.source)
            self.engine.cpr = measured['detected']
            self.engine.cpr_rate = measured['rate_cpm']
        # In a physical CPR session, synthetic CPR cannot continue when ToF is missing.
        if self.engine.running:
            self.engine.tick(dt)

    def snapshot(self):
        with self.lock:
            self.update()
            info = self.engine.snapshot()
            ps, ts, hs = (self.sensor(k) for k in SENSORS)
            pd = None if ps['value'] is None or self.pressure_zero is None else ps['value'] - self.pressure_zero
            ps.update({'baseline': self.pressure_zero, 'delta': pd,
                       'classification': ('ZERO UNSET' if pd is None else 'BASELINE' if abs(pd)<=10 else
                                          'ABOVE BASELINE' if pd>10 else 'BELOW BASELINE')})
            hs['pitch_axis'] = self.head_axis
            hs['neutral_set'] = self.head_zero is not None
            return {'patient':info, 'source':self.source, 'read_enabled':self.reading,
                'serial_connected':self.bridge.connected, 'auto_stage':self.auto_stage,
                'sensors':{'pressure':ps,'tof':ts,'imu':hs},
                'sensor_enabled':self.enabled.copy(),
                'history':{k:list(self.last[k]['history'])[-48:] for k in SENSORS},
                'links':{'pressure':self.pressure_link,'head':self.head_link,'tof_cpr':self.tof_link},
                'manual_angle':self.manual_angle, 'head_axis':self.head_axis,
                'head_reverse':self.head_reverse, 'neutral_pitch_set': self.head_zero is not None,
                'pressure_breath_armed':self.engine.pressure_breaths_armed,
                'fault_to_apnea_demo':self.fault_to_apnea_demo,
                'pressure_zero_capturing':getattr(self,'_zero_capture',False),
                'tof_zero':self.cpr_motion.zero, 'cpr_target':self.cpr_target, 'cpr_motion':self.cpr_motion.snapshot(time.monotonic(),
                    self.tof_link and ts['value'] is not None, self.source), 'shock_outcome':self.shock_outcome,
                'events':list(self.events)[:16], 'scenarios':SCENARIOS,
                'replay_s': round((time.monotonic()-self.replay_start)% (RECORDED['duration_ms']/1000),1)}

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
                    self.tof_link=False
                    self.cpr_motion.enabled=False
                    self.cpr_motion.reset()
                    self.engine.cpr=False
                    if v == 'serial':
                        self.engine.speed=1
                    self.replay_start=time.monotonic()
                    self.replay_index=0
                    self.engine.pressure_breaths_armed=False
                    self.pressure_pulses.clear()
                    self.pressure_zero=None
                    for node in self.last.values():
                        node['wall']=0
                        node['value']=None
                        node['history'].clear()
                    self.log('Measurement source changed to '+v.upper())
                elif k=='reading' and isinstance(v,bool):
                    self.reading=v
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
                    if k=='sensor_pressure' and not v: self.engine.pressure_breaths_armed=False
                    self.log(f'{k[7:].upper()} sensor '+('ENABLED' if v else 'DEFAULT fallback'))
            return self.snapshot()

    def action(self, name, args):
        with self.lock:
            self.update()
            if name=='reset_patient':
                prev_source = self.source
                self.engine.reset()
                self.log('Patient physiology reset; source remains '+prev_source.upper())
            elif name=='zero_pressure':
                if self.sensor('pressure')['value'] is None:
                    self.log('Pressure zero blocked — require valid readings.')
                else:
                    self.pressure_zero_samples=[]
                    self._zero_capture=True
                    self.pressure_zero=None
                    self.log('Capturing 30 pressure samples. PORT MUST BE VENTED and untouched.')
            elif name=='zero_head':
                hs=self.sensor('imu')
                if hs['value'] is None:
                    self.log('Head neutral blocked — IMU not available.')
                else:
                    x,y,z=hs['value']
                    self.head_zero=degrees(atan2(x if self.head_axis=='x' else y,z))
                    self.log('Head board neutral recorded. Chest stationary is ASSUMED.')
            elif name=='zero_tof':
                ts=self.sensor('tof')
                if not self.tof_link or ts['value'] is None:
                    self.log('CPR ToF zero BLOCKED: enable ToF input and ensure valid live range.')
                else:
                    self.cpr_motion.start_zero()
                    self.log('ToF calibration: 12 distance samples; keep fixed sensor and target STILL.')
            elif name=='manual_breath':
                self.engine.pressure_breath_age=0
                self.engine.pressure_breaths_armed=True
                self.log('INSTRUCTOR simulated ventilation event; not measured airflow.')
            elif name=='charge_shock':
                if self.engine.scenario in ('vf','pvt'):
                    self.engine.shock_charged=True
                    self.log('VIRTUAL defibrillator CHARGED (software only).')
                else:
                    self.log('Charge blocked — rhythm not VF/pVT.')
            elif name=='deliver_shock':
                ok=self.engine.shock(self.shock_outcome)
                self.log(('SHOCK EVENT: ' if ok else 'BLOCKED: ')+self.engine.last_note)
            elif name in ('connect_serial','connect_serial_auto'):
                port=str(args.get('port','COM3')).strip()
                if not port or len(port)>60: raise ValueError('Invalid port')
                self.source='serial'
                self.reading=True
                self.auto_connect=(name=='connect_serial_auto')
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
