(() => {
'use strict';
const $ = id => document.getElementById(id);
let state = null, lastSample = null, boot = performance.now(), shockFlashUntil = 0;
let lastTofCprEvent = null, physicalCprWasLive = false, cprFlashUntil = 0;
let busy = false;
const audio = new window.KevinMonitorAudio.MonitorAudio();
const css = {ecg:'#5de5a6',pleth:'#43c5e9',resp:'#f6c271',cpr:'#bea4fa',pressure:'#6de7b2',tof:'#54bded',imu:'#cbb5ff'};
const change = async obj => send('/api/config',obj);
const action = async (name,other={}) => send('/api/action',{action:name,...other});
async function send(path, payload) {
  try {
    const r=await fetch(path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});
    if(!r.ok){const txt=await r.text();throw new Error(txt)}
    const obj=await r.json();paint(obj);return obj;
  }catch(e){$('appStatus').textContent='REQUEST ERROR · '+e.message.slice(0,40);console.error(e)}
}
function num(v, units=''){return v===null||v===undefined?'--':String(v)+units}
function timefmt(sec){const s=Math.floor(sec||0);return `${String(Math.floor(s/60)).padStart(2,'0')}:${String(s%60).padStart(2,'0')}`}
function setText(id,val){const el=$(id);if(el)el.textContent=val}
function paint(s){
  state=s;const p=s.patient, inputs=s.sensors;
  setText('simTime',timefmt(p.sim_s));setText('scenarioChip',p.scenario_label.toUpperCase());
  if(document.activeElement!==$('scenario')) $('scenario').value=p.selected_scenario||p.scenario;
  $('scenarioChip').style.borderColor=p.alert_level==='critical'?'#d56877':p.alert_level==='warning'?'#d09a48':'#245c53';
  $('alertBar').className='alert-bar '+(p.alert_level==='normal'?'good':p.alert_level);
  setText('alertText',p.alert);setText('alertIcon',p.alert_level==='normal'?'●':'⚠');
  setText('rhythmLabel',p.rhythm);setText('ecgRate',num(p.ecg_rate));setText('spo2Num',num(p.spo2,'%'));
  setText('hrNum',num(p.hr));setText('pulseText',p.pulse_present?'YES':'NO');
  $('pulseText').style.color=p.pulse_present?'#8aebbd':'#ff8192';
  setText('rrNum',num(p.rr));setText('co2Num',num(p.etco2));setText('bpNum',p.bp);
  setText('airwayNum',p.airway+'%');setText('ventNum',p.effective_ventilation+'%');
  setText('defibRhythm',p.rhythm);setText('defibStatus',p.shock_enabled?'SHOCKABLE training rhythm':'NOT SHOCKABLE — PEA/asystole must not be shocked');
  $('chargeBtn').disabled=!p.shock_enabled;
  $('shockBtn').disabled=!p.shock_enabled||!p.shock_charged;
  $('shockBtn').textContent=p.shock_charged?'⚡ DELIVER SHOCK':'Deliver SIM shock';
  setText('simToggle',p.running?'Ⅱ Pause simulation':'▶ Resume simulation');
  setText('readToggle',s.read_enabled?'■ Stop reading':'▶ Start reading');
  const mc=s.cpr_motion, physical=s.links.tof_cpr;
  $('tofLink').checked=physical;
  $('cprPhysLink').checked=!!s.cpr_phys_link;
  $('tofTarget').value=s.cpr_target;
  $('tofDirection').value=mc.direction;
  if(document.activeElement!==$('tofThreshold'))$('tofThreshold').value=String(mc.threshold_mm);
  setText('tofThresholdValue',mc.threshold_mm+' mm');
  document.querySelector('.cpr-panel').classList.toggle('physical',physical);
  setText('cprLiveLabel',physical?(mc.detected?(s.source==='serial'?'LIVE MOTION':s.source==='replay'?'REPLAY MOTION':'DEMO MOTION'):'ToF '+mc.status):(p.cpr?'SIM CPR ON':'CPR OFF'));
  $('cprLiveLabel').style.color=physical?'#d7c6ff':p.cpr?'#c5b6ff':'#8c84a1';
  const cprRate = window.KevinCprRate.readout(s);
  setText('cprBpmNum',cprRate.value);
  setText('cprBpmSource',cprRate.source);
  setText('cprValue',cprRate.value==='—'?'CPR rate not yet measurable':`${cprRate.value} compressions/min · ${cprRate.source}`);
  const livePhysicalCpr = physical && s.source==='serial' && inputs.tof?.state==='LIVE' && mc.fresh &&
    mc.reference_mm!=null && s.read_enabled;
  const recentEvents = mc.pulse_events||[];
  const latestEvent = recentEvents.length ? recentEvents[recentEvents.length-1] : null;
  if (!livePhysicalCpr) {
    physicalCprWasLive = false;
    lastTofCprEvent = null;
    cprFlashUntil = 0;
  } else {
    // First live poll initializes the event marker; it must not replay old events.
    if (physicalCprWasLive && latestEvent != null && latestEvent !== lastTofCprEvent)
      cprFlashUntil = performance.now()+230;
    lastTofCprEvent = latestEvent;
    physicalCprWasLive = true;
  }
  setText('cprModeLabel',physical?(s.cpr_target==='hand'?'HAND PRESS EVENTS · FROM B1':'MANIKIN TARGET EVENTS · FROM B1'):'VIRTUAL CPR OFF UNLESS ACTIVATED');
  $('cprButton').textContent=p.cpr&&!physical?'■ Stop optional virtual CPR':'▶ Start optional virtual CPR';
  $('cprButton').disabled=physical;
  $('cprRate').disabled=physical;
  setText('cprCount',physical?mc.count:(p.cpr?Math.floor(p.sim_s*p.cpr_rate/60):0));
  setText('cprCounterTitle',physical?'DETECTED MOTION CYCLES':'SIMULATED CYCLES');
  setText('cprDepth',physical?(mc.last_peak_mm===null?'Peak movement: —':`Movement peak ${mc.last_peak_mm} mm · recoil ${mc.released?'YES':'NO'}`):'Instructor virtual CPR');
  setText('tofMotionStatus',physical?(mc.calibration_error||`${mc.status} · reference ${mc.reference_mm??'unset'} mm · current movement ${mc.displacement_mm??'—'} mm · counting requires downstroke + recoil. ${s.cpr_target==='hand'?'Hand movement is not manikin CPR.':'Unvalidated physical proxy, no force/depth certification.'}`):'Enable ToF physical motion, choose the correct direction, then calibrate with your hand/target STATIONARY.');
  $('cprRateValue').textContent=String($('cprRate').value);
  for(const key of ['pressure','tof','imu','imu_chest']){
    const item=inputs[key], id=key==='imu_chest'?'imuChest':key, el=$(id+'State');const status=item.state;
    el.textContent=status==='RECORDED'?'RECORDED':status==='LIVE'?'LIVE':status==='DEMO'?'DEMO':status==='FAULT'?'SENSOR FAULT':'DEFAULT';
    el.className='sensor-state '+(status==='FAULT'?'fault':status==='DEFAULT'?'default':'');
    if(key==='pressure'){
      setText('pressureVal',item.value===null?'—':num(item.value));
      setText('pressureDetail',item.state==='FAULT'?'No samples; NOT proof of apnoea':item.state==='DEFAULT'?'DEFAULT simulated rest · not measured':item.baseline===null?'Raw counts · baseline not captured':`Δ ${num(item.delta)} counts · ${item.classification}`);
    }else if(key==='tof'){
      setText('tofVal',item.value===null?'—':num(item.value));
      setText('tofDetail',item.state==='FAULT'?'Invalid / stale · no assumed range':item.state==='DEFAULT'?'DEFAULT distance · not measured':'Valid optical distance · not airflow');
    }else if(key==='imu'){
      setText('imuVal',item.value===null?'—':item.value.join(' / '));
      setText('imuDetail',item.state==='FAULT'?'Head IMU unavailable':item.state==='DEFAULT'?'DEFAULT head pose · not measured':'Raw head XYZ · does not itself measure anatomical neck angle');
    }else{
      setText('imuChestVal',item.value===null?'—':item.value.join(' / '));
      setText('imuChestDetail',item.state==='LIVE'?'LIVE chest XYZ · not yet used for relative angle':item.state==='DEFAULT'?'Chest input disabled':'Chest IMU not streaming; ToF/head can remain live');
    }
  }
  setText('sourceBadge',s.source==='replay'?'ACTUAL RECORDED BENCH DATA':s.source==='serial'?(s.serial_connected?'LIVE COM3 CONNECTED':'COM3 NOT CONNECTED'):'VIRTUAL DEMO');
  setText('sourceNote',s.source==='replay'?`Replaying real physical samples · ${s.replay_s}s / 37.4s (loops).`:s.source==='serial'?'SensorHub serial input · only this computer can access COM3.':'Synthetic demo inputs, not measured hardware.');
  const breath=s.breathing||{};
  setText('breathStatusControl',s.sensors.pressure.state==='DEFAULT'?'DEFAULT RESPIRATION':breath.status||'NO INPUT');
  setText('breathCountControl',`${breath.breaths||0} completed rise-and-return events`);
  setText('breathRateControl',`Observed RR: ${breath.rr_bpm??'—'}/min`);
  setText('breathDetect',p.vital_sources?.rr?.startsWith('PHYSICAL')?(breath.status||'PHYSICAL PRESSURE'):'DEFAULT / SIM RR');
  $('scenarioEnabled').checked=!!p.virtual_scenario_enabled;
  for(const e of document.querySelectorAll('[data-virtual-mode]')){if(document.activeElement!==e)e.value=s.virtual_modes[e.dataset.virtualMode]||'auto';}
  for(const e of document.querySelectorAll('[data-virtual-value]')){if(document.activeElement!==e)e.value=s.virtual_values[e.dataset.virtualValue];}
  for(const key of ['ecg','hr','spo2','rr','etco2','bp']){const el=$('source_'+key);if(el)el.textContent=p.vital_sources?.[key]||'SYNTHETIC';}
  setText('neckValue',`${p.neck_angle_deg}° relative tilt · ${s.links.head?'sensor-linked':'default'}`);
  setText('headAirwayState',s.sensors.imu.state==='LIVE'?'LIVE IMU TILT':s.sensors.imu.state==='RECORDED'?'RECORDED IMU TILT':'DEFAULT NEUTRAL');
  for(const [id,key] of [['sPressure','pressure'],['sTof','tof'],['sImu','imu'],['sImuChest','imu_chest']]){
    if($(id) && document.activeElement!==$(id)) $(id).checked=!!s.sensor_enabled[key];
  }
  $('serialBox').hidden=s.source!=='serial';
  $('connectBtn').textContent=s.serial_connected?'Connected':'Connect';
  $('speed').disabled=s.source==='serial';
  for(const [key,btn] of Object.entries({replay:'replay',serial:'serial',demo:'demo'}))
    document.querySelector(`[data-source="${key}"]`).classList.toggle('sel',s.source===key);
  $('systemLed').style.background = s.source==='serial'&&!s.serial_connected?'#f68c5d':'#58ebac';
  $('systemLed').style.boxShadow = s.source==='serial'&&!s.serial_connected?'0 0 12px #f68c5d':'0 0 12px #58ebac';
  setText('appStatus',s.source==='serial'?(s.serial_connected?'COM PORT CONNECTED':'COM NOT CONNECTED'):'LOCAL SIMULATOR ACTIVE');
  setText('initStage',s.auto_stage||'MANUAL');
  $('liveSetupBanner').classList.toggle('connected',s.source==='serial'&&s.serial_connected);
  setText('liveBannerMessage',s.source==='serial'?(s.serial_connected?`Physical setup: ${s.auto_stage}. ${s.firmware_mode==='dual_imu_tof'?'A1 chest, B1 ToF, B2 head; pressure deliberately OFF.':s.firmware_mode==='four_a2_restored'?'Four physical sensors: A1 chest, A2 pressure, B1 ToF, B2 head.':'Check the sensor status cards for live readings.'}`:'Select Connect + start sensors after closing PlatformIO Serial Monitor.'): 'NOT LIVE: replay/demo selected. Choose LIVE COM3 to measure physical motion.');
  $('bannerConnect').textContent=s.serial_connected&&s.source==='serial'?'● COM3 connected':'Connect + start sensors';
  $('bannerConnect').disabled=s.serial_connected&&s.source==='serial';
  $('connectBtn').disabled=s.serial_connected;
  $('disconnectBtn').disabled=!s.serial_connected;
  setText('sourceNote',s.source==='serial'?(s.serial_connected?'LIVE stream from SAMD21. Sensor states and freshness shown below.':`LIVE hardware selected · Connect & start to read physical COM3 measurements.`):s.source==='replay'?`HISTORICAL recording · ${s.replay_s}s / 37.4s (loops).`: 'Synthetic DEMO — no hardware.');
  if($('events').dataset.latest!==(s.events[0]?.text||'')){
    $('events').dataset.latest=s.events[0]?.text||'';
    $('events').replaceChildren(...s.events.slice(0,9).map(e=>{
      const row=document.createElement('div');row.className='event-row';
      const span=document.createElement('span');span.textContent='T+'+timefmt(e.t);
      row.append(span,document.createTextNode(e.text));return row;
    }));
  }
  // Draw on data arrival as well as requestAnimationFrame: useful when the
  // browser throttles background animation frames.
  const frameNow=performance.now();
  drawSignal('ecgCanvas','ecg',css.ecg,frameNow,p);
  drawSignal('plethCanvas','pleth',css.pleth,frameNow,p);
  drawRespiration(s,frameNow);
  if(physical)drawPhysicalCpr('cprCanvas',mc,css.cpr);else drawSignal('cprCanvas','cpr',css.cpr,frameNow,p);
  drawSpark('pressureChart',s.history.pressure,css.pressure);
  drawSpark('tofChart',s.history.tof,css.tof);
  drawSpark('imuChart',s.history.imu,css.imu);
  drawSpark('imuChestChart',s.history.imu_chest||[],css.imu);
  lastSample=frameNow;
}
async function poll(){if(busy)return;busy=true;try{const r=await fetch('/api/state',{cache:'no-store'});if(!r.ok)throw Error('HTTP '+r.status);paint(await r.json())}catch(e){$('appStatus').textContent='LOCAL SERVER OFFLINE'}finally{busy=false}}
function wire(){
  document.querySelectorAll('[data-source]').forEach(b=>b.addEventListener('click',()=>change({source:b.dataset.source})));
  ['Pressure','Tof','Imu'].forEach(k=>$( 's'+k).addEventListener('change',e=>change({['sensor_'+k.toLowerCase()]:e.target.checked})));
  $('sImuChest').addEventListener('change',e=>change({sensor_imu_chest:e.target.checked}));
  $('readToggle').onclick=()=>change({reading:!state.read_enabled});
  $('simToggle').onclick=()=>change({run:!state.patient.running});
  $('scenario').onchange=e=>change({scenario:e.target.value});
  $('scenarioEnabled').onchange=e=>change({scenario_enabled:e.target.checked});
  document.querySelectorAll('[data-panel]').forEach(btn=>btn.onclick=()=>{
    document.querySelectorAll('[data-panel]').forEach(b=>b.classList.toggle('selected',b===btn));
    document.querySelectorAll('[data-panel-view]').forEach(el=>{el.hidden=el.dataset.panelView!==btn.dataset.panel;el.classList.toggle('selected',!el.hidden)});
    document.querySelector('aside.controls').scrollTop=0;
  });
  document.querySelectorAll('[data-virtual-mode]').forEach(el=>el.onchange=e=>change({['virtual_mode_'+e.target.dataset.virtualMode]:e.target.value}));
  document.querySelectorAll('[data-virtual-value]').forEach(el=>el.onchange=e=>change({['virtual_value_'+e.target.dataset.virtualValue]:Number(e.target.value)}));
  $('speed').onchange=e=>change({speed:Number(e.target.value)});
  $('resetBtn').onclick=()=>action('reset_patient');
  $('zeroPressure').onclick=()=>action('zero_pressure');
  $('zeroHead').onclick=()=>action('zero_head');
  $('zeroTof').onclick=()=>action('zero_tof');
  $('headLink').onchange=e=>change({head_link:e.target.checked});
  $('tofLink').onchange=e=>change({tof_link:e.target.checked});
  $('cprPhysLink').onchange=e=>change({cpr_phys_link:e.target.checked});
  $('tofTarget').onchange=e=>change({cpr_target:e.target.value});
  $('tofDirection').onchange=e=>change({tof_direction:e.target.value});
  $('tofThreshold').oninput=e=>setText('tofThresholdValue',e.target.value+' mm');
  $('tofThreshold').onchange=e=>change({tof_threshold:Number(e.target.value)});
  $('axisSelect').onchange=e=>change({head_axis:e.target.value});
  $('reverseHead').onchange=e=>change({head_reverse:e.target.checked});
  $('cprRate').oninput=e=>setText('cprRateValue',e.target.value);
  $('cprRate').onchange=e=>change({cpr_rate:Number(e.target.value)});
  $('cprButton').onclick=()=>change({cpr:!state.patient.cpr});
  $('breathBtn').onclick=()=>action('manual_breath');
  $('shockOutcome').onchange=e=>change({shock_outcome:e.target.value});
  $('chargeBtn').onclick=()=>action('charge_shock');
  $('shockBtn').onclick=async()=>{const before=state?.patient?.shocks??0;const out=await action('deliver_shock');if((out?.patient?.shocks??0)>before)shockFlashUntil=performance.now()+700};
  const updateAudioUi = (message) => {
    $('audioToggle').classList.toggle('enabled', audio.enabled);
    $('audioToggle').setAttribute('aria-pressed',String(audio.enabled));
    $('audioToggle').textContent=audio.enabled?'🔊 Mute sounds':'🔇 Enable sound';
    setText('audioState',message|| (audio.enabled?`Browser monitor audio ON · ${audio.volume}% volume · synthetic signals`:'Audio off · click Enable sound'));
  };
  $('audioToggle').onclick=async()=>{
    if(audio.enabled){audio.stop();updateAudioUi();return}
    try{await audio.start();updateAudioUi()}catch(e){audio.stop();updateAudioUi('Audio unavailable: '+e.message)}
  };
  $('audioVolume').oninput=e=>{audio.setVolume(e.target.value);setText('audioVolumeText',String(audio.volume)+'%');if(audio.enabled)updateAudioUi()};
  $('audioTestAlarm').onclick=async()=>{
    try{
      if(!audio.enabled) await audio.start(); // the test itself is an explicit user interaction
      audio.alarmPattern('critical');
      updateAudioUi('Critical training alarm preview · reduce volume if uncomfortable');
    }catch(e){audio.stop();updateAudioUi('Audio unavailable: '+e.message)}
  };
  $('audioPulse').onchange=e=>audio.pulseEnabled=e.target.checked;
  $('audioAlarms').onchange=e=>audio.alarmsEnabled=e.target.checked;
  $('audioShock').onchange=e=>audio.shockEnabled=e.target.checked;
  $('audioCpr').onchange=e=>audio.physicalCprEnabled=e.target.checked;
  updateAudioUi();
  // Avoid continued audible alerts while the page is in a background tab.
  document.addEventListener('visibilitychange',()=>{if(document.hidden&&audio.enabled){audio.stop();updateAudioUi('Audio muted when tab was hidden; click Enable sound to resume.')}});
  $('connectBtn').onclick=()=>action('connect_serial_auto',{port:$('port').value});
  $('bannerConnect').onclick=async()=>{
    if(state?.source!=='serial')await change({source:'serial'});
    await action('connect_serial_auto',{port:$('port').value});
  };
  $('disconnectBtn').onclick=()=>action('disconnect_serial');
  document.querySelectorAll('[data-command]').forEach(b=>b.onclick=()=>action('serial_cmd',{command:b.dataset.command}));
}
function fit(canvas){const dpr=window.devicePixelRatio||1,r=canvas.getBoundingClientRect();const w=Math.max(50,r.width),h=Math.max(30,r.height);const bw=Math.round(w*dpr),bh=Math.round(h*dpr);if(canvas.width!==bw||canvas.height!==bh){canvas.width=bw;canvas.height=bh}const ctx=canvas.getContext('2d');ctx.setTransform(dpr,0,0,dpr,0,0);return {ctx,w,h}}
function drawSignal(id,kind,color,now,p){const {ctx,w,h}=fit($(id));ctx.clearRect(0,0,w,h);if((kind==='ecg'&&p.vital_sources?.ecg==='OFF')||(kind==='pleth'&&p.vital_sources?.spo2==='OFF'))return;ctx.strokeStyle=color;ctx.lineWidth=1.8;ctx.lineJoin='round';ctx.shadowColor=color;ctx.shadowBlur=5;const t=now/1000;let rate=(p.ecg_rate||145)/60;rate=Math.max(.15,rate);const shape=(k,sec)=>{
 if(k==='ecg'){
   if(p.rhythm==='ASYSTOLE')return .02*Math.sin(sec*7);
   if(p.rhythm==='VF')return .22*Math.sin(sec*34)+.18*Math.sin(sec*57+1.5)+.19*Math.sin(sec*19-1)+.09*Math.sin(sec*95);
   if(p.rhythm==='pVT')return .54*Math.sin(sec*22)+.12*Math.sin(sec*44);
   const ph=((sec*rate)%1+1)%1;
   const gauss=(center,width,amplitude)=>amplitude*Math.exp(-(((ph-center)/width)**2));
   const ecg=gauss(.17,.05,.11)+gauss(.36,.012,-.19)+gauss(.39,.012,1.05)+gauss(.43,.025,-.27)+gauss(.68,.09,.19);
   return ecg+(p.cpr?.12*Math.sin(sec*p.cpr_rate*Math.PI/30):0);
 }
 if(k==='pleth'){
   if(!p.pulse_present)return p.cpr?.12*Math.sin(sec*p.cpr_rate*Math.PI/30):0;
   const ph=((sec*rate)%1+1)%1;return .72*Math.pow(Math.sin(Math.PI*Math.pow(ph,.65)),2)*(1-.32*Math.max(0,ph-.5));
 }
 if(k==='resp'){
   if(p.effective_ventilation<3 || p.rr===0)return 0;
   const rp=p.rr/60,ph=((sec*rp)%1+1)%1;
   return (ph<.4?.65*(.5-.5*Math.cos(Math.PI*ph/.4)):.65*Math.exp(-(ph-.4)*4))*(p.effective_ventilation/100);
 }
 if(k==='cpr'){
   if(!p.cpr)return 0;
   const ph=((sec*p.cpr_rate/60)%1+1)%1;return Math.exp(-Math.pow((ph-.18)/.095,2))*.9;
 }return 0;
};let started=false;ctx.beginPath();for(let x=0;x<w;x+=2){const sec=t-(w-x)/110;const value=shape(kind,sec);const base=h*(kind==='ecg'?.68:kind==='cpr'?.78:.75);const y=base-value*h*(kind==='ecg'?.59:.68);if(!started){ctx.moveTo(x,y);started=true}else ctx.lineTo(x,y)}ctx.stroke();ctx.shadowBlur=0;}
// The ToF CPR trace is constructed solely from incoming valid optical samples.
// This must not synthesize a periodic compression waveform from an estimated rate.
function drawPhysicalCpr(id, motion, color){
  const {ctx,w,h}=fit($(id));ctx.clearRect(0,0,w,h);
  const baseline=h*.82;
  ctx.strokeStyle='#344055';ctx.beginPath();ctx.moveTo(0,baseline);ctx.lineTo(w,baseline);ctx.stroke();
  if(!motion.reference_mm){ctx.fillStyle='#8099b1';ctx.font='11px Segoe UI';ctx.fillText('Calibrate physical ToF rest → press and fully release hand',8,h/2);return;}
  const events=motion.pulse_events||[],end=(motion.clock_s??events.at(-1)??0),start=end-8;
  ctx.strokeStyle=color;ctx.lineWidth=2;ctx.shadowColor=color;ctx.shadowBlur=6;
  for(const t of events){if(t<start||t>end)continue;
    const x=(t-start)/8*w;
    ctx.beginPath();ctx.moveTo(x-9,baseline);ctx.lineTo(x-3,baseline-14);ctx.lineTo(x,baseline-46);ctx.lineTo(x+4,baseline-13);ctx.lineTo(x+11,baseline);ctx.stroke();
  }
  ctx.shadowBlur=0;ctx.fillStyle='#bea4fa';ctx.font='10px Segoe UI';ctx.fillText('Detected ToF compression events · physical timestamps only',6,11);
  if(!motion.fresh){ctx.fillStyle='#e99a9d';ctx.fillText('NO LIVE TARGET — events stopped',6,27)}
}
function drawRespiration(s,now){
 const source=s.patient.vital_sources?.rr||'';
 if(source==='OFF'){const {ctx,w,h}=fit($('respCanvas'));ctx.clearRect(0,0,w,h);ctx.strokeStyle='#64748b';ctx.beginPath();ctx.moveTo(0,h*.72);ctx.lineTo(w,h*.72);ctx.stroke();return;}
 if(!source.startsWith('PHYSICAL')){drawSignal('respCanvas','resp',css.resp,now,s.patient);return;}
 const {ctx,w,h}=fit($('respCanvas'));ctx.clearRect(0,0,w,h);
 const trace=s.breathing?.wave||[];
 const baseline=h*.70;ctx.strokeStyle='#496173';ctx.lineWidth=1;ctx.beginPath();ctx.moveTo(0,baseline);ctx.lineTo(w,baseline);ctx.stroke();
 if(!trace.length)return;
 const end=trace[trace.length-1][0],start=end-8;
 // fixed ADC-count-to-pixel scale; ±1-count electrical noise stays nearly flat.
 ctx.strokeStyle=css.resp;ctx.lineWidth=2;ctx.shadowColor=css.resp;ctx.shadowBlur=3;ctx.beginPath();
 let began=false;
 for(const [t,delta] of trace){if(t<start)continue;
   const x=(t-start)/8*w, y=baseline-Math.max(-500,Math.min(500,delta))/500*h*.54;
   if(!began){ctx.moveTo(x,y);began=true}else ctx.lineTo(x,y);
 }
 if(began)ctx.stroke();ctx.shadowBlur=0;
 ctx.font='9px Segoe UI';ctx.fillStyle='#f6cf84';ctx.fillText('REAL A2 ΔADC · full rise+return events counted',5,13);
}
function drawSpark(id, values, color){const {ctx,w,h}=fit($(id));ctx.clearRect(0,0,w,h);ctx.strokeStyle=color;ctx.lineWidth=1.5;if(!values||values.length<2)return;let a=values.map(v=>Array.isArray(v)?v[0]:v).filter(v=>Number.isFinite(v));if(a.length<2)return;let min=Math.min(...a),max=Math.max(...a);if(max-min<3){max+=2;min-=2}let px=0;ctx.beginPath();a.forEach((v,i)=>{const x=i/(a.length-1)*w,y=h-5-(v-min)/(max-min)*(h-10);if(i===0)ctx.moveTo(x,y);else ctx.lineTo(x,y);px=x});ctx.stroke()}
function loop(){if(state){const now=performance.now(),p=state.patient;$('cprBeatLed').classList.toggle('on',now<cprFlashUntil);audio.update(state,now);drawSignal('ecgCanvas','ecg',css.ecg,now,p);drawSignal('plethCanvas','pleth',css.pleth,now,p);drawRespiration(state,now);if(state.links.tof_cpr)drawPhysicalCpr('cprCanvas',state.cpr_motion,css.cpr);else drawSignal('cprCanvas','cpr',css.cpr,now,p);drawSpark('pressureChart',state.history.pressure,css.pressure);drawSpark('tofChart',state.history.tof,css.tof);drawSpark('imuChart',state.history.imu,css.imu);drawSpark('imuChestChart',state.history.imu_chest||[],css.imu);if(now<shockFlashUntil){$('alertBar').style.boxShadow='0 0 28px #ff8eac99'}else $('alertBar').style.boxShadow='none';}requestAnimationFrame(loop)}
wire();poll();setInterval(poll,260);requestAnimationFrame(loop);
})();
