"""Experimental ToF compression/motion detector for the training MANIKIN.

This never equates free-hand displacement or mounting motion with clinical
chest-compression depth or force. A fixed VL6180X should face a target rigidly
attached to the moving manikin part; calibrate at physical rest and keep still.
"""
from collections import deque
from statistics import median


class CprMotion:
    def __init__(self):
        self.threshold = 8.0   # relative movement event threshold in mm, not clinical CPR quality
        self.direction = 'closer'  # or 'farther'
        self.enabled = False
        self.reset()

    def reset(self):
        self.zero = None
        self.calibrating = False
        self.samples = []
        self.latched = False
        self.count = 0
        self.peak = 0.0
        self.last_peak = None
        self.displacement = None
        self.events = deque(maxlen=32)
        self.history = deque(maxlen=150)
        self.last_event_s = None
        self.last_sample_s = None
        self.current_rate = 0
        self.calibration_error = ''

    def start_zero(self):
        self.reset()
        self.calibrating = True

    def ingest(self, distance_mm, at_s):
        if not self.enabled:
            return
        raw = float(distance_mm)
        if not (0 <= raw < 255):
            return
        self.last_sample_s = at_s
        if self.calibrating:
            self.samples.append(raw)
            if len(self.samples) >= 12:
                if max(self.samples) - min(self.samples) <= 8:
                    self.zero = float(median(self.samples))
                    self.calibration_error = ''
                else:
                    self.calibration_error = 'Resting target moved or range was unstable (>8 mm spread).'
                self.calibrating = False
            return
        if self.zero is None:
            return
        depth = self.zero - raw if self.direction == 'closer' else raw - self.zero
        self.displacement = round(max(0.0, depth), 1)
        self.history.append([round(at_s, 3), round(max(0., depth), 1)])
        if self.latched:
            self.peak = max(self.peak, depth)
            if depth <= self.threshold * 0.4:
                self.latched = False
                self.last_peak = round(max(0., self.peak), 1)
                self.peak = 0.0
        elif depth >= self.threshold:
            # Count once per *full* downstroke, require an intervening recoil.
            if self.last_event_s is None or at_s - self.last_event_s >= .28:
                self.events.append(at_s)
                self.last_event_s = at_s
                self.count += 1
                self.latched = True
                self.peak = depth
        self._rate(at_s)

    def _rate(self, now):
        recent = [t for t in self.events if now-t <= 6.0]
        if len(recent) >= 2:
            intervals = [b-a for a,b in zip(recent, recent[1:]) if b>a]
            self.current_rate = round(60.0 / (sum(intervals)/len(intervals))) if intervals else 0
        else:
            self.current_rate = 0

    def snapshot(self, now, valid_sensor, active_source):
        fresh = self.last_sample_s is not None and (now-self.last_sample_s) <= .65
        active = (self.enabled and self.zero is not None and fresh and valid_sensor and
                  self.last_event_s is not None and now-self.last_event_s <= 1.0)
        if not active:
            # No estimated live compression rate when it stops or sensor is missing.
            display_rate = 0
        else:
            display_rate = self.current_rate
        status = ('OFF' if not self.enabled else 'CALIBRATING' if self.calibrating else
                  'NEED RESTING ZERO' if self.zero is None else
                  'NO VALID TARGET' if not valid_sensor or not fresh else
                  'MOTION DETECTED' if active else 'ARMED / WAITING')
        return {'enabled':self.enabled, 'status':status, 'source':active_source,
                'reference_mm':self.zero,'displacement_mm':self.displacement if fresh and valid_sensor else None,
                'last_peak_mm':self.last_peak,'count':self.count,'rate_cpm':display_rate,
                'detected':bool(active), 'released':not self.latched,'direction':self.direction,
                'threshold_mm':self.threshold,'calibration_error':self.calibration_error,
                'trace':list(self.history), 'pulse_events':[round(t,3) for t in self.events],
                'clock_s':round(now,3),'fresh':fresh}
