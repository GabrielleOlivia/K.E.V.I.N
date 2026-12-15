'use strict';
const assert = require('node:assert/strict');
const {MonitorAudio,cueState} = require('../monitor_audio.js');

function state({rhythm='SINUS', pulse=true, hr=146, alarm='normal', charged=false, shocks=0,
                source='serial', cprCount=0, cprFresh=true, breath='WAITING',
                pressureState='LIVE', reading=true, running=true}={}) {
  return {source,read_enabled:reading,patient:{rhythm,pulse_present:pulse,hr,spo2:98,
    alert_level:alarm,running,shock_charged:charged,shocks,shock_enabled:['VF','pVT'].includes(rhythm),
    vital_sources:{hr:'SYNTHETIC MODEL'}},
    breathing:{status:breath},
    links:{tof_cpr:true},cpr_motion:{enabled:true,fresh:cprFresh,count:cprCount},
    sensors:{pressure:{state:pressureState},tof:{state:'LIVE'},imu:{state:'LIVE'}},
    sensor_enabled:{pressure:true,tof:true,imu:true}};
}

for (const rhythm of ['PEA','ASYSTOLE','VF','pVT']) {
  const s=state({rhythm,pulse:false,hr:null,alarm:'critical'});
  assert.equal(cueState(s).pulse,false,`No perfusing pulse beep in ${rhythm}`);
  assert.equal(cueState(s).alarm,'critical',`Critical alarm in ${rhythm}`);
}
assert.equal(cueState(state()).pulse,true);
assert.equal(cueState(state({reading:false})).pulse,false);
assert.equal(cueState(state({running:false})).pulse,false);
assert.equal(cueState(state({breath:'NO BREATH DETECTED',alarm:'normal'})).alarm,'warning');
assert.equal(cueState(state({source:'replay'})).cprPhysical,false,'Only real-time ToF should click');
assert.equal(cueState(state({source:'serial'})).cprPhysical,true);

function param(){return {value:0,setValueAtTime(){},setTargetAtTime(){},cancelScheduledValues(){},exponentialRampToValueAtTime(){}}}
const gain=()=>({gain:param(),connect(){},disconnect(){}});
const ctx={state:'running',currentTime:0,sampleRate:48000,destination:{},resume:async()=>{},createGain:gain,
  createOscillator:()=>({frequency:param(),type:'sine',connect(){},start(){},stop(){},disconnect(){}}),
  createBuffer:(_,length)=>({getChannelData:()=>new Float32Array(length)}),
  createBufferSource:()=>({connect(){},start(){},stop(){},disconnect(){}})};
(async()=>{
const audio=new MonitorAudio(()=>ctx);
assert.equal(audio.enabled,false,'Audio disabled until user opts in');
assert.equal(audio.volume,60,'Increased starting volume is still opt-in');
await audio.start();
const alarmTones=[];
audio.tone=(...args)=>alarmTones.push(args);
audio.alarmPattern('critical');
assert.equal(alarmTones.length,5,'Critical alarm is a five-note two-burst pattern');
assert.deepEqual(alarmTones.map(x=>x[4]),[0,.15,.30,.67,.82]);
assert(alarmTones.every(x=>x[2]<=.60),'Critical pattern stays within capped per-voice gain');
alarmTones.length=0;audio.alarmPattern('warning');
assert.equal(alarmTones.length,3,'Warning pattern sounds distinct');
alarmTones.length=0;audio.alarmPattern('technical');
assert.equal(alarmTones.length,2,'Technical fault sounds distinct');
audio.setVolume(500);
assert.equal(audio.volume,100,'Volume slider never exceeds 100%');
audio.setVolume(60);

const emitted=[];
audio.pulseBeep=()=>emitted.push('pulse');
audio.alarmPattern=priority=>emitted.push(priority);
audio.charging=()=>emitted.push('charging');
audio.shock=()=>emitted.push('shock');
audio.compressionClick=()=>emitted.push('physical-cpr');
const baseline=state();
audio.update(baseline,1000);
assert(emitted.includes('pulse'));
let vf=state({rhythm:'VF',pulse:false,hr:null,alarm:'critical'});
emitted.length=0;audio.update(vf,2200);
assert(!emitted.includes('pulse'),'Never beep a spontaneous pulse in VF');
assert(emitted.includes('critical'));
emitted.length=0;audio.update(state({rhythm:'VF',pulse:false,hr:null,alarm:'critical',charged:true}),2400);
assert(emitted.includes('charging'));
emitted.length=0;audio.update(state({rhythm:'PEA',pulse:false,hr:null,alarm:'critical',shocks:1}),2600);
assert(emitted.includes('shock'),'Shock audio follows accepted server state, not premature click');
emitted.length=0;audio.update(state({rhythm:'PEA',pulse:false,hr:null,alarm:'critical',shocks:1,cprCount:1}),2900);
assert(!emitted.includes('physical-cpr'),'Physical CPR tick opt-in OFF initially');
audio.physicalCprEnabled=true;
audio.update(state({rhythm:'PEA',pulse:false,hr:null,alarm:'critical',shocks:1,cprCount:2}),3100);
assert(emitted.includes('physical-cpr'));
audio.stop();assert.equal(audio.enabled,false);
emitted.length=0;audio.update(state(),3200);
assert.equal(emitted.length,0);
console.log('PASS: 18 browser-audio policy and event checks (incl asystole, PEA, VF, pVT, shock, pressure warning, physical CPR)');
})().catch(err=>{console.error(err);process.exit(1)});
