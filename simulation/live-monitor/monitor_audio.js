/* K.E.V.I.N. local training-monitor audio. All sounds synthesized in browser.
 * No prerecorded medical-device sounds, no audio downloads, no hardware output.
 * Beeps follow the SYNTHETIC perfusing-pulse model, never ECG activity alone.
 */
(function(root, factory) {
  const api = factory();
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  if (root) root.KevinMonitorAudio = api;
})(typeof window !== 'undefined' ? window : globalThis, function() {
  'use strict';

  function cueState(state) {
    const p = state?.patient || {};
    const synthPulse = !!(state?.read_enabled && p.running && p.pulse_present &&
      typeof p.hr === 'number' && p.hr > 0 && p.vital_sources?.hr !== 'OFF');
    const faults = ['pressure','tof','imu'].some(key =>
      state?.sensor_enabled?.[key] && state?.sensors?.[key]?.state === 'FAULT');
    const noBreath = state?.sensors?.pressure?.state === 'LIVE' &&
      state?.breathing?.status === 'NO BREATH DETECTED';
    const alarm = p.running && state?.read_enabled ?
      p.alert_level === 'critical' ? 'critical' :
      (p.alert_level === 'warning' || noBreath) ? 'warning' :
      faults ? 'technical' : null : null;
    return {pulse:synthPulse, bpm:synthPulse ? p.hr : 0, alarm,
      shockable:!!p.shock_enabled, charged:!!p.shock_charged,
      shocks:Number(p.shocks)||0, cprCount:Number(state?.cpr_motion?.count)||0,
      cprPhysical:!!(state?.links?.tof_cpr && state?.cpr_motion?.enabled && state?.cpr_motion?.fresh &&
        state?.source === 'serial'),
      pulseOxygen:p.spo2};
  }

  class MonitorAudio {
    constructor(contextFactory) {
      this.contextFactory = contextFactory || (() => {
        const Ctor = window.AudioContext || window.webkitAudioContext;
        if (!Ctor) throw new Error('Web Audio is not supported by this browser');
        return new Ctor();
      });
      this.ctx = null;
      this.master = null;
      this.enabled = false;
      this.volume = 60; // prominent default; user must opt in and can lower volume
      this.pulseEnabled = true;
      this.alarmsEnabled = true;
      this.shockEnabled = true;
      this.physicalCprEnabled = false;
      this.nextPulseMs = 0;
      this.nextAlarmMs = 0;
      this.prevCues = null;
      this.prevAlarm = null;
    }

    async start() {
      if (!this.ctx) {
        this.ctx = this.contextFactory();
        this.master = this.ctx.createGain();
        this.master.gain.value = this.volume / 100 * .42;
        this.master.connect(this.ctx.destination);
      }
      await this.ctx.resume();
      if (this.ctx.state !== 'running') throw new Error('Browser audio suspended: click again to enable');
      this.enabled = true;
      this.setVolume(this.volume);
      this.nextPulseMs = 0;
      this.nextAlarmMs = 0;
      this.prevCues = null; // do not replay past shock events when sound is enabled
      return true;
    }

    stop() {
      this.enabled = false;
      this.nextPulseMs = 0;
      this.nextAlarmMs = 0;
      this.prevCues = null;
      this.prevAlarm = null;
      if (this.master && this.ctx) {
        this.master.gain.cancelScheduledValues(this.ctx.currentTime);
        this.master.gain.setTargetAtTime(0, this.ctx.currentTime, .02);
      }
    }

    setVolume(number) {
      this.volume = Math.max(0, Math.min(100, Number(number) || 0));
      if (this.master && this.ctx) {
        this.master.gain.cancelScheduledValues(this.ctx.currentTime);
        this.master.gain.setTargetAtTime(this.enabled ? this.volume / 100 * .42 : 0, this.ctx.currentTime, .018);
      }
    }

    tone(hz, seconds, gain=.35, kind='sine', startDelay=0, endHz=null) {
      if (!this.enabled || !this.ctx || this.volume <= 0) return;
      const at = this.ctx.currentTime + startDelay;
      const osc = this.ctx.createOscillator(), amp = this.ctx.createGain();
      osc.type = kind;
      osc.frequency.setValueAtTime(hz, at);
      if (endHz !== null) osc.frequency.exponentialRampToValueAtTime(Math.max(20,endHz), at+seconds);
      amp.gain.setValueAtTime(.0001, at);
      amp.gain.exponentialRampToValueAtTime(Math.max(.0002, gain), at+.008);
      amp.gain.exponentialRampToValueAtTime(.0001, at+seconds);
      osc.connect(amp);amp.connect(this.master);
      osc.start(at);osc.stop(at+seconds+.015);
      osc.onended=()=>{try{osc.disconnect();amp.disconnect()}catch(_){}};
    }

    pulseBeep(saturation) {
      const spo2 = typeof saturation === 'number' ? saturation : 97;
      // Illustrative pulse-oximetry-like pitch; SpO2 itself is virtual in this build.
      const pitch = 740 + Math.max(-180,Math.min(170,(spo2-96)*24));
      this.tone(pitch,.09,.43,'sine');
    }

    alarmPattern(priority) {
      if (priority==='critical') {
        // Clearly distinct five-beep, two-burst high-priority TRAINING alarm.
        // Not a certified medical-device alarm or a copy of one.
        [0,.15,.30,.67,.82].forEach((delay,i)=>
          this.tone(i%2 ? 880 : 1120,.12,.60,'square',delay));
      } else if (priority==='warning') {
        [0,.22,.44].forEach((delay,i)=>
          this.tone(i===1 ? 710 : 810,.15,.48,'triangle',delay));
      } else if (priority==='technical') {
        [0,.27].forEach(delay=>this.tone(480,.13,.40,'triangle',delay));
      }
    }

    charging() {
      // Rising capacitor-charge inspired cue. Not a real device sound.
      this.tone(280,.80,.42,'sawtooth',0,1080);
      this.tone(1100,.13,.36,'sine',.82);
    }

    shock() {
      // Prominent but capped, fully synthetic discharge sound and decay.
      this.tone(220,.19,.72,'sawtooth',0,55);
      this.tone(880,.11,.42,'triangle',.02,180);
      if (this.ctx && this.enabled && this.volume>0 && this.ctx.createBuffer) {
        const len=Math.max(1,Math.round(this.ctx.sampleRate*.09));
        const buffer=this.ctx.createBuffer(1,len,this.ctx.sampleRate);
        const arr=buffer.getChannelData(0);
        let seed=84621;
        for (let i=0;i<len;i++) {
          seed=(Math.imul(seed,1664525)+1013904223)|0;
          arr[i]=((seed>>>0)/2147483648-1)*Math.pow(1-i/len,2)*.22;
        }
        const at=this.ctx.currentTime, src=this.ctx.createBufferSource(), gain=this.ctx.createGain();
        src.buffer=buffer;gain.gain.setValueAtTime(.60,at);gain.gain.exponentialRampToValueAtTime(.0001,at+.09);
        src.connect(gain);gain.connect(this.master);src.start(at);src.stop(at+.092);
        src.onended=()=>{try{src.disconnect();gain.disconnect()}catch(_){}};
      }
    }

    compressionClick() {
      this.tone(220,.045,.23,'triangle');
    }

    update(state, nowMs) {
      if (!this.enabled || !this.ctx || this.ctx.state !== 'running' || this.volume<=0) return;
      const cue=cueState(state), prev=this.prevCues;
      this.prevCues=cue;
      if (prev) {
        if (this.shockEnabled && cue.shocks>prev.shocks) this.shock();
        else if (this.shockEnabled && cue.charged && !prev.charged && cue.shockable) this.charging();
        if (this.physicalCprEnabled && cue.cprPhysical && cue.cprCount>prev.cprCount)
          this.compressionClick();
      }
      if (this.pulseEnabled && cue.pulse) {
        if (!this.nextPulseMs) this.nextPulseMs=nowMs;
        if (nowMs>=this.nextPulseMs) {
          this.pulseBeep(cue.pulseOxygen);
          this.nextPulseMs=nowMs+60000/Math.min(250,Math.max(30,cue.bpm));
        }
      } else this.nextPulseMs=0;
      if (this.alarmsEnabled && cue.alarm) {
        if (cue.alarm!==this.prevAlarm) this.nextAlarmMs=nowMs;
        if (nowMs>=this.nextAlarmMs) {
          this.alarmPattern(cue.alarm);
          this.nextAlarmMs=nowMs+(cue.alarm==='critical'?1900:cue.alarm==='warning'?3500:5000);
        }
      } else this.nextAlarmMs=0;
      this.prevAlarm=cue.alarm;
    }
  }
  return {MonitorAudio,cueState};
});
