"""Experimental breath-like pressure cycle detector for MPXV5010GP raw ADC frames.

This is NOT a respiratory monitor: a pressure port does not measure airflow,
exhalation, or spontaneous breathing. A full event means rise + return to the
assumed room-air ADC reference only, suitable as an infant manikin interaction.
"""
from collections import deque
from statistics import median


class PressureBreaths:
    def __init__(self):
        self.trigger_counts = 40
        self.release_counts = 15
        self.no_breath_timeout_s = 5.0
        self.reset()

    def reset(self):
        self.baseline = None
        self.reference_source = None
        self.capturing = []
        self.manual_capture = False
        self.latched = False
        self.peak = 0
        self.completed = 0
        self.events = deque(maxlen=50)
        self.latest_sample_at = None
        self.first_sample_at = None
        self.last_cycle_at = None
        self.raw = None
        self.delta = None
        self.reference_error = ''
        self.wave = deque(maxlen=180)

    def zero(self):
        self.reset()
        self.manual_capture = True

    def ingest(self, raw, now):
        if not isinstance(raw, (int,float)) or abs(raw) >= 32767:
            return
        raw = int(raw)
        self.raw = raw
        self.latest_sample_at = now
        if self.first_sample_at is None:
            self.first_sample_at = now
        if self.baseline is None:
            self.capturing.append(raw)
            count = 30 if self.manual_capture else 16
            if len(self.capturing) == count:
                spread = max(self.capturing)-min(self.capturing)
                if spread <= 20:
                    self.baseline = round(median(self.capturing))
                    self.reference_source = 'manual_room_air' if self.manual_capture else 'initial_rest_assumption'
                    self.manual_capture = False
                    self.reference_error = ''
                else:
                    self.reference_error = 'Unstable rest; no pressure reference yet'
                    # No sample can be silently redefined as zero after movement;
                    # only first still part of the window can be retried.
                    if self.manual_capture:
                        self.manual_capture = False
                        self.capturing = []
                    else:
                        self.capturing = self.capturing[8:]
            self.wave.append([round(now,3),0])
            return
        self.delta = raw - self.baseline
        self.wave.append([round(now,3),self.delta])
        if self.latched:
            self.peak = max(self.peak, self.delta)
            if self.delta <= self.release_counts:
                self.latched = False
                self.completed += 1
                self.last_cycle_at = now
                self.events.append(now)
        elif self.delta >= self.trigger_counts:
            self.latched = True
            self.peak = self.delta

    def snapshot(self, now, valid):
        if not valid or self.latest_sample_at is None or now-self.latest_sample_at>2.5:
            status = 'SENSOR FAULT'
            rr = None
        elif self.baseline is None:
            status = 'REFERENCE PENDING'
            rr = 0
        else:
            since = now-(self.last_cycle_at if self.last_cycle_at is not None else self.first_sample_at)
            if self.latched:
                status = 'PRESSURE RISE'
            elif since >= self.no_breath_timeout_s:
                status = 'NO BREATH DETECTED'
            else:
                status = 'WAITING / RECENT CYCLE' if self.completed else 'WAITING FOR FIRST CYCLE'
            recent = [t for t in self.events if now-t<=15.0]
            if since >= self.no_breath_timeout_s:
                rr = 0
            elif len(recent)>=2:
                intervals = [b-a for a,b in zip(recent,recent[1:]) if b>a]
                rr = max(0,min(100,round(60/(sum(intervals)/len(intervals))))) if intervals else 0
            else:
                rr = 0  # one event is not enough to estimate a rate
        return {'status': status, 'breaths':self.completed, 'rr_bpm':rr,
                'reference_adc':self.baseline,'reference_source':self.reference_source,
                'raw_adc':self.raw if valid else None,'delta_adc':self.delta if valid else None,
                'last_cycle_age_s':round(now-self.last_cycle_at,1) if self.last_cycle_at is not None else None,
                'wave':list(self.wave), 'reference_error':self.reference_error,
                'active_rise':self.latched if valid else False,
                'timeout_s':self.no_breath_timeout_s}
