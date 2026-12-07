"""Read-only parser for SAMD21 three-module serial output; optional pyserial."""
from __future__ import annotations
import re
import threading
import time


def parse_line(line):
    s = line.strip().lstrip('# ').strip()
    if s.startswith(('pressure,', 'tof,', 'accel,')):
        fields = dict(re.findall(r'([a-z_]+)=([^,\s]+)', s))
        kind = s.split(',', 1)[0]
        if fields.get('valid') != '1':
            if kind == 'accel' and fields.get('sensor') == 'chest':
                return ('invalid_imu_chest', fields)
            return ('invalid_' + kind, fields)
        try:
            if kind == 'pressure':
                v = int(fields['raw_adc'])
                if v in (-32768, 32767):
                    return ('invalid_pressure', {'reason': 'adc_rail_clipped'})
                return ('pressure', v)
            if kind == 'tof' and fields.get('err') == '0':
                return ('tof', float(fields['raw_mm']))
            if kind == 'accel' and fields.get('sensor') in ('head', 'chest'):
                xyz = (int(fields['x_raw']), int(fields['y_raw']), int(fields['z_raw']))
                return ('imu' if fields['sensor'] == 'head' else 'imu_chest', xyz)
        except (ValueError, KeyError):
            return None
    if s.startswith('PRESSURE_SAMPLE_INVALID'):
        return ('invalid_pressure', {'reason':s})
    if s.startswith(('PRESSURE_FAULT', 'PRESSURE_ABSENT')):
        return ('fault_pressure', s)
    if s.startswith(('TOF_INIT_FAILED', 'TOF_ABSENT')):
        return ('fault_tof', s)
    if s.startswith(('IMU_READY', 'HEAD_IMU_READY')):
        return ('info', s)
    if s.startswith(('KEVIN ', 'STATUS ', 'SCAN_', 'THREE_SCAN_OK', 'TWO_BUS_SCAN_OK',
                     'TOF_READY', 'TOF_INIT_FAILED', 'PRESSURE_PRESENT', 'PRESSURE_DISABLED',
                     'HEAD_IMU_IDS_OK', 'HEAD_IMU_IDS_FAILED', 'HEAD_IMU_START_BLOCKED',
                     'FOUR_IMU_IDS_OK', 'FOUR_IMU_IDS_FAILED', 'IMU_BOOT_RESULT',
                     'IMU_PARTIAL_FAILURE', 'IMU_FAULT', 'IMU_BOOT_DIAG', 'ACQUIRE_START',
                     'ACQUIRE_BLOCKED', 'IMU_START_BLOCKED')):
        return ('info', s)
    return None


class SerialBridge:
    """COM is opened only after direct user action. No shock or actuator commands."""
    def __init__(self, callback):
        self.callback = callback
        self.connected = False
        self.handle = None
        self.thread = None
        self.stop_event = threading.Event()
        self.write_lock = threading.Lock()

    def connect(self, port='COM3'):
        if self.thread and self.thread.is_alive():
            return False
        self.stop_event.clear()
        self.thread = threading.Thread(target=self._read, args=(port,), daemon=True)
        self.thread.start()
        return True

    def _read(self, port):
        try:
            import serial  # optional, via pip install pyserial
            with serial.Serial(port, 115200, timeout=.2, write_timeout=1) as ser:
                self.handle = ser
                self.connected = True
                self.callback('info', 'CONNECTED ' + port)
                while not self.stop_event.is_set():
                    line = ser.readline().decode('utf-8', 'replace')
                    if not line:
                        continue
                    item = parse_line(line)
                    if item:
                        self.callback(*item)
        except Exception as exc:
            self.callback('info', 'SERIAL ERROR ' + str(exc))
        finally:
            self.handle = None
            self.connected = False
            self.callback('info', 'COM DISCONNECTED')

    def send(self, cmd):
        if cmd not in ('c', 'i', 's', 'm', 'g', 'p', 'h', 'z'):
            return False
        if not self.connected or self.handle is None:
            return False
        try:
            with self.write_lock:
                self.handle.write((cmd+'\n').encode('ascii'))
            return True
        except Exception as exc:
            self.callback('info', 'SEND ERROR ' + str(exc))
            return False

    def disconnect(self):
        self.stop_event.set()
        if self.thread and self.thread.is_alive():
            self.thread.join(timeout=1)
