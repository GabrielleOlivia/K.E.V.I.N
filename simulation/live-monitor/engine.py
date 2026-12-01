"""Illustrative coupled infant physiology, for manikin training only.

No numerical progression, posture threshold, response time or waveform is a clinical
prediction. Synthetic ECG, vital signs, SpO2 and arterial pressure are NOT measured.
"""
from __future__ import annotations
from dataclasses import dataclass
from math import exp


def clamp(value, lo, hi):
    return max(lo, min(hi, value))


def approach(current, target, dt, tau):
    return current + (target - current) * (1 - exp(-dt / max(.05, tau)))


SCENARIOS = {
    'normal': 'Normal infant',
    'respiratory_arrest': 'Respiratory arrest / apnoea',
    'partial_obstruction': 'Partial airway obstruction',
    'positional': 'Positional airway obstruction',
    'choking': 'Severe choking / FBAO',
    'bradycardia': 'Bradycardia with pulse',
    'pea': 'Cardiac arrest — PEA',
    'asystole': 'Cardiac arrest — asystole',
    'vf': 'Cardiac arrest — VF',
    'pvt': 'Cardiac arrest — pulseless VT',
    'rosc': 'Post-ROSC recovery',
}
ARREST = {'pea', 'asystole', 'vf', 'pvt'}
SHOCKABLE = {'vf', 'pvt'}


@dataclass
class Simulator:
    scenario: str = 'normal'
    time: float = 0.0
    hr: float = 146.0
    rr: float = 36.0
    spo2: float = 98.0
    displayed_spo2: float = 98.0
    etco2: float = 35.0
    sys_bp: float = 78.0
    dia_bp: float = 44.0
    airway: float = 1.0
    ventilation: float = 1.0
    deficit: float = 0.0
    assisted_ventilation_time: float = 0.0
    cpr: bool = False
    cpr_rate: int = 110
    neck_angle_deg: float = 0.0
    neck_threshold_deg: float = 20.0
    virtual_scenario_enabled: bool = True  # State disables instructor scenarios by default
    physical_pressure_active: bool = False
    physical_breath_recent: bool = False
    physical_breath_rr: float = 0.0
    pressure_link_breathing: bool = False
    pressure_breaths_armed: bool = False
    pressure_breath_age: float = 0.0
    speed: float = 1.0
    running: bool = True
    shock_charged: bool = False
    shocks: int = 0
    last_note: str = 'Training only — simulated infant, not a patient.'

    def set_scenario(self, key):
        if key not in SCENARIOS:
            raise ValueError('Unknown scenario')
        self.scenario = key
        self.shock_charged = False
        self.last_note = f'Instructor scenario: {SCENARIOS[key]}'

    def shock(self, outcome):
        if self.scenario not in SHOCKABLE:
            self.shock_charged = False
            self.last_note = 'Shock BLOCKED: rhythm not VF/pulseless VT.'
            return False
        if not self.shock_charged:
            self.last_note = 'Charge the virtual defibrillator first.'
            return False
        if outcome not in ('no_conversion', 'pea', 'rosc'):
            raise ValueError('Invalid shock outcome')
        self.shock_charged = False
        self.shocks += 1
        self.last_note = 'SIMULATED SHOCK only — no hardware output. Resume CPR and assess rhythm.'
        if outcome == 'pea':
            self.scenario = 'pea'
        elif outcome == 'rosc':
            self.scenario = 'rosc'
        return True

    def reset(self):
        self.__dict__.update(Simulator().__dict__)

    def tick(self, dt):
        if not self.running:
            return
        dt = clamp(dt, 0, .35) * clamp(self.speed, 1, 4)
        self.time += dt
        s = self.scenario if self.virtual_scenario_enabled else 'normal'
        arrested = s in ARREST
        # A manual, relative-position slider or an opt-in head-board tilt drives
        # this TRAINER HEURISTIC. There is NO medically validated degree cutoff.
        beyond = max(0, abs(self.neck_angle_deg) - self.neck_threshold_deg)
        posture_airway = clamp(1.0 - beyond / 18.0, .05, 1.0) # 20° onset, ~38° severe, TRAINER ONLY
        if s == 'partial_obstruction':
            airway = .48
        elif s == 'positional':
            airway = posture_airway
        elif s == 'choking':
            airway = .025
        elif s in ('normal', 'bradycardia', 'respiratory_arrest', 'rosc'):
            airway = posture_airway
        else:
            airway = posture_airway
        self.airway = airway
        if self.physical_pressure_active:
            # Hardware has priority over instructor-defined respiratory rate.
            # Pressure cycling is an educational ventilation proxy, NOT airflow.
            effective = airway * float(self.physical_breath_recent)
            effort_rr = self.physical_breath_rr
        elif s == 'respiratory_arrest':
            effective = 0.0
            effort_rr = 0.0
        elif s == 'choking':
            effective = 0.0
            effort_rr = 30.0  # chest effort, not effective airflow
        elif arrested:
            effective = 0.0
            effort_rr = 0.0
        elif self.pressure_link_breathing and self.pressure_breaths_armed:
            effective = airway * float(self.pressure_breath_age < 5.5)
            effort_rr = 35.0 if self.pressure_breath_age < 5.5 else 0.0
        else:
            effective = airway
            effort_rr = (44.0 if airway < .75 else 36.0)
        # Explicit instructor rescue ventilation is synthetic, never alters
        # the physical breath count or pressure waveform.
        if self.assisted_ventilation_time > 0:
            effective = max(effective, airway*.9)
            self.assisted_ventilation_time = max(0.0, self.assisted_ventilation_time-dt)
        self.ventilation = effective
        self.rr = float(effort_rr) if self.physical_pressure_active else approach(self.rr, effort_rr, dt, 1.2)
        self.pressure_breath_age += dt
        self.deficit = clamp(self.deficit + dt * (1 - effective) * .023 - dt * effective * .043, 0, 1)
        # Directional response only: intentionally illustrative rate constants.
        target_ox = clamp(98 - 66 * self.deficit, 24, 98)
        self.spo2 = approach(self.spo2, target_ox, dt, 4)
        self.displayed_spo2 = approach(self.displayed_spo2, self.spo2, dt, 2.7)
        if arrested:
            hr_target = 0 if s in ('vf', 'asystole') else (85 if s == 'pea' else 225)
            bp_target = (31, 16) if self.cpr else (0, 0)
        elif s == 'bradycardia':
            hr_target = 70
            bp_target = (61, 34)
        elif s == 'rosc':
            hr_target = 154
            bp_target = (74, 40)
        else:
            # Early compensation, then hypoxic bradycardia as the oxygen deficit worsens.
            hr_target = 146 + (27 * min(1.0, self.deficit / .30)) if self.deficit < .30 else 173 - 135 * (self.deficit - .30) / .70
            bp_scale = clamp(1 - max(0, self.deficit - .25) * .80, .35, 1)
            bp_target = (78 * bp_scale, 44 * bp_scale)
        self.hr = approach(self.hr, hr_target, dt, 2.4)
        self.sys_bp = approach(self.sys_bp, bp_target[0], dt, 3.2)
        self.dia_bp = approach(self.dia_bp, bp_target[1], dt, 3.2)
        if arrested:
            self.etco2 = approach(self.etco2, 8 if self.cpr else 0, dt, 2)
        elif effective < .08:
            self.etco2 = approach(self.etco2, 0, dt, 1.6)  # absent exhaled signal != low blood CO2
        else:
            self.etco2 = approach(self.etco2, clamp(35 + (1-effective) * 22, 20, 57), dt, 4)

    def snapshot(self):
        s = self.scenario if self.virtual_scenario_enabled else 'normal'
        arrested = s in ARREST
        perfused = not arrested
        abnormal = (arrested or self.deficit > .27 or self.airway < .72 or s != 'normal'
                    or (self.physical_pressure_active and not self.physical_breath_recent))
        if arrested:
            if s == 'pea':
                rhythm, electrical = 'PEA', round(self.hr)
            elif s == 'pvt':
                rhythm, electrical = 'pVT', round(self.hr)
            elif s == 'vf':
                rhythm, electrical = 'VF', None
            else:
                rhythm, electrical = 'ASYSTOLE', 0
        else:
            rhythm, electrical = ('SINUS BRADY' if self.hr < 95 else 'SINUS'), round(self.hr)
        if arrested:
            alert = 'PULSELESS CARDIAC ARREST — CPR and rhythm assessment'
        elif s == 'choking':
            alert = 'SEVERE AIRWAY OBSTRUCTION — effort does not prove airflow'
        elif self.physical_pressure_active and not self.physical_breath_recent:
            alert = 'NO BREATH-LIKE PRESSURE CYCLE DETECTED — training proxy, not clinical diagnosis'
        elif self.ventilation < .08:
            alert = 'NO EFFECTIVE VENTILATION — synthetic deterioration'
        elif self.airway < .7:
            alert = 'AIRWAY NARROWING — training posture heuristic'
        elif self.deficit > .25:
            alert = 'OXYGENATION DETERIORATING — synthetic'
        elif s == 'rosc':
            alert = 'POST-ROSC — ongoing monitoring required'
        else:
            alert = 'STABLE — TRAINING SIMULATION'
        return {
            'sim_s': round(self.time, 1), 'scenario': s, 'selected_scenario': self.scenario,
            'virtual_scenario_enabled':self.virtual_scenario_enabled, 'scenario_label': SCENARIOS[s],
            'rhythm': rhythm, 'ecg_rate': electrical,
            'hr': round(self.hr) if perfused else None,
            'pulse_present': perfused,
            'rr': round(self.rr),
            'spo2': round(self.displayed_spo2) if perfused else None,
            'etco2': round(self.etco2) if (self.ventilation > .08 or (arrested and self.cpr)) else None,
            'bp': f'{round(self.sys_bp)}/{round(self.dia_bp)}' if perfused else '--/--',
            'airway': round(self.airway * 100), 'effective_ventilation': round(self.ventilation * 100),
            'oxygen_deficit': round(self.deficit, 3), 'alert': alert,
            'alert_level': 'critical' if arrested else ('warning' if abnormal else 'normal'),
            'cpr': self.cpr, 'cpr_rate': self.cpr_rate if self.cpr else 0,
            'neck_angle_deg': round(self.neck_angle_deg, 1),
            'shock_charged': self.shock_charged,
            'shock_enabled': s in SHOCKABLE,
            'shocks': self.shocks, 'shock_warning': 'VIRTUAL ONLY — no electrical output',
            'running': self.running, 'speed': self.speed, 'note': self.last_note,
        }
