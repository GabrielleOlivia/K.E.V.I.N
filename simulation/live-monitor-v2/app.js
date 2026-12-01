(() => {
'use strict';
const $ = id => document.getElementById(id);
let state = null, lastSample = null, boot = performance.now(), shockFlashUntil = 0;
let busy = false;
const css = {ecg:'#5de5a6',pleth:'#43c5e9',resp:'#f6c271',cpr:'#bea4fa',pressure:'#6de7b2',tof:'#54bded',imu:'#cbb5ff'};
const change = async obj => send('/api/config',obj);
const action = async (name,other={}) => send('/api/action',{action:name,...other});
async function send(path, payload) {
  try {
    const r=await fetch(path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});
    if(!r.ok){const txt=await r.text();throw new Error(txt)}
    const obj=await r.json();paint(obj);
  }catch(e){$('appStatus').textContent='REQUEST ERROR · '+e.message.slice(0,40);console.error(e)}
}
function num(v, units=''){return v===null||v===undefined?'--':String(v)+units}
function timefmt(sec){const s=Math.floor(sec||0);return `${String(Math.floor(s/60)).padStart(2,'0')}:${String(s%60).padStart(2,'0')}`}
function setText(id,val){$(id).textContent=val}
function paint(s){
  state=s;const p=s.patient, inputs=s.sensors;
  setText('simTime',timefmt(p.sim_s));setText('scenarioChip',p.scenario_label.toUpperCase());
  if(document.activeElement!==$('scenario')) $('scenario').value=p.scenario;
  if(document.activeElement!==$('neckSlider') && !s.links.head) $('neckSlider').value=String(s.manual_angle);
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
  $('tofTarget').value=s.cpr_target;
  $('tofDirection').value=mc.direction;
  if(document.activeElement!==$('tofThreshold'))$('tofThreshold').value=String(mc.threshold_mm);
  setText('tofThresholdValue',mc.threshold_mm+' mm');
  document.querySelector('.cpr-panel').classList.toggle('physical',physical);
  setText('cprLiveLabel',physical?(mc.detected?(s.source==='serial'?'LIVE MOTION':s.source==='replay'?'REPLAY MOTION':'DEMO MOTION'):'ToF '+mc.status):(p.cpr?'SIM CPR ON':'CPR OFF'));
  $('cprLiveLabel').style.color=physical?'#d7c6ff':p.cpr?'#c5b6ff':'#8c84a1';
  setText('cprValue',physical?`${mc.rate_cpm} detected cycles/min`:`${p.cpr_rate} simulated/min`);
  setText('cprModeLabel',physical?(s.cpr_target==='hand'?'HAND MOVEMENT PROXY · NOT CPR':'MANIKIN MOTION PROXY · NOT CLINICAL DEPTH'):'SYNTHETIC CPR WAVEFORM');
  $('cprButton').textContent=p.cpr&&!physical?'■ Stop simulated CPR':'▶ Start simulated CPR';
  $('cprButton').disabled=physical;
  $('cprRate').disabled=physical;
  setText('cprCount',physical?mc.count:(p.cpr?Math.floor(p.sim_s*p.cpr_rate/60):0));
  setText('cprCounterTitle',physical?'DETECTED MOTION CYCLES':'SIMULATED CYCLES');
  setText('cprDepth',physical?(mc.last_peak_mm===null?'Peak movement: —':`Last full cycle: ${mc.last_peak_mm} mm`):'Manual/instructor mode');
  setText('tofMotionStatus',physical?(mc.calibration_error||`${mc.status} · reference ${mc.reference_mm??'unset'} mm · current movement ${mc.displacement_mm??'—'} mm · counting requires downstroke + recoil. ${s.cpr_target==='hand'?'Hand movement is not manikin CPR.':'Unvalidated physical proxy, no force/depth certification.'}`):'Enable ToF physical motion, choose the correct direction, then calibrate with your hand/target STATIONARY.');
  $('cprRateValue').textContent=String($('cprRate').value);
  for(const key of ['pressure','tof','imu']){
    const item=inputs[key], el=$(key+'State');const status=item.state;
    el.textContent=status==='RECORDED'?'RECORDED':status==='LIVE'?'LIVE':status==='DEMO'?'DEMO':status==='FAULT'?'SENSOR FAULT':'DEFAULT';
    el.className='sensor-state '+(status==='FAULT'?'fault':status==='DEFAULT'?'default':'');
    if(key==='pressure'){
      setText('pressureVal',item.value===null?'—':num(item.value));
      setText('pressureDetail',item.state==='FAULT'?'No samples; NOT proof of apnoea':item.state==='DEFAULT'?'DEFAULT simulated rest · not measured':item.baseline===null?'Raw counts · baseline not captured':`Δ ${num(item.delta)} counts · ${item.classification}`);
    }else if(key==='tof'){
      setText('tofVal',item.value===null?'—':num(item.value));
      setText('tofDetail',item.state==='FAULT'?'Invalid / stale · no assumed range':item.state==='DEFAULT'?'DEFAULT distance · not measured':'Valid optical distance · not airflow');
    }else{
      setText('imuVal',item.value===null?'—':item.value.join(' / '));
      setText('imuDetail',item.state==='FAULT'?'IMU unavailable; manual position used':item.state==='DEFAULT'?'DEFAULT head pose · not measured':`Raw acceleration · chest assumed stationary`);
    }
  }
  setText('sourceBadge',s.source==='replay'?'ACTUAL RECORDED BENCH DATA':s.source==='serial'?(s.serial_connected?'LIVE COM3 CONNECTED':'COM3 NOT CONNECTED'):'VIRTUAL DEMO');
  setText('sourceNote',s.source==='replay'?`Replaying real physical samples · ${s.replay_s}s / 37.4s (loops).`:s.source==='serial'?'SensorHub serial input · only this computer can access COM3.':'Synthetic demo inputs, not measured hardware.');
  $('faultApnea').checked=!!s.fault_to_apnea_demo;
  setText('pressureLinkStatus',s.links.pressure? (s.pressure_breath_armed?'ARMED: pressure pulse timing drives simulated breathing.':'NOT ARMED: requires vented zero + 2 valid pressure pulses; missing data never means apnoea.') : 'Pressure data displayed but not used to diagnose breathing. Sensor loss ≠ respiratory arrest.');
  setText('neckValue',`${p.neck_angle_deg}°${s.links.head?' · IMU link':''}`);
  setText('thresholdValue',p.neck_threshold_deg||$('thresholdSlider').value+'°');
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
  setText('liveBannerMessage',s.source==='serial'?(s.serial_connected?`Physical sensor mode: ${s.auto_stage}. A2 / B1 / B2 data appear below as LIVE when received.`:'Select Connect + start sensors after closing PlatformIO Serial Monitor.'): 'NOT LIVE: replay/demo is selected. Choose LIVE COM3 to measure physical sensor motion.');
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
  drawSignal('respCanvas','resp',css.resp,frameNow,p);
  if(physical)drawPhysicalCpr('cprCanvas',mc,css.cpr);else drawSignal('cprCanvas','cpr',css.cpr,frameNow,p);
  drawSpark('pressureChart',s.history.pressure,css.pressure);
  drawSpark('tofChart',s.history.tof,css.tof);
  drawSpark('imuChart',s.history.imu,css.imu);
  lastSample=frameNow;
}
async function poll(){if(busy)return;busy=true;try{const r=await fetch('/api/state',{cache:'no-store'});if(!r.ok)throw Error('HTTP '+r.status);paint(await r.json())}catch(e){$('appStatus').textContent='LOCAL SERVER OFFLINE'}finally{busy=false}}
function wire(){
  document.querySelectorAll('[data-source]').forEach(b=>b.addEventListener('click',()=>change({source:b.dataset.source})));
  ['Pressure','Tof','Imu'].forEach(k=>$( 's'+k).addEventListener('change',e=>change({['sensor_'+k.toLowerCase()]:e.target.checked})));
  $('readToggle').onclick=()=>change({reading:!state.read_enabled});
  $('simToggle').onclick=()=>change({run:!state.patient.running});
  $('scenario').onchange=e=>{if(e.target.value==='positional'&&!$('headLink').checked){$('neckSlider').value=-43;setText('neckValue','-43°')}change({scenario:e.target.value})};
  $('speed').onchange=e=>change({speed:Number(e.target.value)});
  $('resetBtn').onclick=()=>action('reset_patient');
  $('zeroPressure').onclick=()=>action('zero_pressure');
  $('zeroHead').onclick=()=>action('zero_head');
  $('zeroTof').onclick=()=>action('zero_tof');
  $('headLink').onchange=e=>change({head_link:e.target.checked});
  $('pressureLink').onchange=e=>change({pressure_link:e.target.checked});
  $('faultApnea').onchange=e=>change({fault_to_apnea_demo:e.target.checked});
  $('tofLink').onchange=e=>change({tof_link:e.target.checked});
  $('tofTarget').onchange=e=>change({cpr_target:e.target.value});
  $('tofDirection').onchange=e=>change({tof_direction:e.target.value});
  $('tofThreshold').oninput=e=>setText('tofThresholdValue',e.target.value+' mm');
  $('tofThreshold').onchange=e=>change({tof_threshold:Number(e.target.value)});
  $('axisSelect').onchange=e=>change({head_axis:e.target.value});
  $('reverseHead').onchange=e=>change({head_reverse:e.target.checked});
  $('neckSlider').oninput=e=>setText('neckValue',e.target.value+'°');
  $('neckSlider').onchange=e=>change({manual_angle:Number(e.target.value)});
  $('thresholdSlider').oninput=e=>setText('thresholdValue',e.target.value+'°');
  $('thresholdSlider').onchange=e=>change({neck_threshold_deg:Number(e.target.value)});
  $('cprRate').oninput=e=>setText('cprRateValue',e.target.value);
  $('cprRate').onchange=e=>change({cpr_rate:Number(e.target.value)});
  $('cprButton').onclick=()=>change({cpr:!state.patient.cpr});
  $('breathBtn').onclick=()=>action('manual_breath');
  $('shockOutcome').onchange=e=>change({shock_outcome:e.target.value});
  $('chargeBtn').onclick=()=>action('charge_shock');
  $('shockBtn').onclick=()=>{shockFlashUntil=performance.now()+700;action('deliver_shock')};
  $('connectBtn').onclick=()=>action('connect_serial_auto',{port:$('port').value});
  $('bannerConnect').onclick=async()=>{
    if(state?.source!=='serial')await change({source:'serial'});
    await action('connect_serial_auto',{port:$('port').value});
  };
  $('disconnectBtn').onclick=()=>action('disconnect_serial');
  document.querySelectorAll('[data-command]').forEach(b=>b.onclick=()=>action('serial_cmd',{command:b.dataset.command}));
}
function fit(canvas){const dpr=window.devicePixelRatio||1,r=canvas.getBoundingClientRect();const w=Math.max(50,r.width),h=Math.max(30,r.height);const bw=Math.round(w*dpr),bh=Math.round(h*dpr);if(canvas.width!==bw||canvas.height!==bh){canvas.width=bw;canvas.height=bh}const ctx=canvas.getContext('2d');ctx.setTransform(dpr,0,0,dpr,0,0);return {ctx,w,h}}
function drawSignal(id,kind,color,now,p){const {ctx,w,h}=fit($(id));ctx.clearRect(0,0,w,h);ctx.strokeStyle=color;ctx.lineWidth=1.8;ctx.lineJoin='round';ctx.shadowColor=color;ctx.shadowBlur=5;const t=now/1000;let rate=(p.ecg_rate||145)/60;rate=Math.max(.15,rate);const shape=(k,sec)=>{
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
  ctx.strokeStyle='#29334a';ctx.lineWidth=1;
  for(let y=.25;y<1;y+=.25){ctx.beginPath();ctx.moveTo(0,h*y);ctx.lineTo(w,h*y);ctx.stroke()}
  if(motion.reference_mm===null||!motion.trace.length){
    ctx.fillStyle='#8495b1';ctx.font='11px Segoe UI';
    ctx.fillText(motion.calibrating?'Measuring rest position...':'Enable ToF link + calibrate at physical rest',10,h/2);return;
  }
  const trace=motion.trace,now=trace[trace.length-1][0],min=now-9;
  let series=trace.filter(x=>x[0]>=min),upper=Math.max(16,motion.threshold_mm*2,...series.map(v=>v[1]));
  upper=Math.ceil(upper/5)*5;
  ctx.strokeStyle=color;ctx.shadowColor=color;ctx.shadowBlur=6;ctx.lineWidth=2;ctx.beginPath();
  series.forEach(([t,value],i)=>{const x=((t-min)/9)*w,y=h-6-Math.min(upper,value)/upper*(h-12);if(!i)ctx.moveTo(x,y);else ctx.lineTo(x,y)});
  ctx.stroke();ctx.shadowBlur=0;
  ctx.setLineDash([5,4]);ctx.strokeStyle='#ac85ff88';ctx.beginPath();const thresholdY=h-6-motion.threshold_mm/upper*(h-12);ctx.moveTo(0,thresholdY);ctx.lineTo(w,thresholdY);ctx.stroke();ctx.setLineDash([]);
  ctx.font='9px Segoe UI';ctx.fillStyle='#bba4e1';ctx.fillText('real ToF Δmm',5,11);
}
function drawSpark(id, values, color){const {ctx,w,h}=fit($(id));ctx.clearRect(0,0,w,h);ctx.strokeStyle=color;ctx.lineWidth=1.5;if(!values||values.length<2)return;let a=values.map(v=>Array.isArray(v)?v[0]:v).filter(v=>Number.isFinite(v));if(a.length<2)return;let min=Math.min(...a),max=Math.max(...a);if(max-min<3){max+=2;min-=2}let px=0;ctx.beginPath();a.forEach((v,i)=>{const x=i/(a.length-1)*w,y=h-5-(v-min)/(max-min)*(h-10);if(i===0)ctx.moveTo(x,y);else ctx.lineTo(x,y);px=x});ctx.stroke()}
function loop(){if(state){const now=performance.now(),p=state.patient;drawSignal('ecgCanvas','ecg',css.ecg,now,p);drawSignal('plethCanvas','pleth',css.pleth,now,p);drawSignal('respCanvas','resp',css.resp,now,p);if(state.links.tof_cpr)drawPhysicalCpr('cprCanvas',state.cpr_motion,css.cpr);else drawSignal('cprCanvas','cpr',css.cpr,now,p);drawSpark('pressureChart',state.history.pressure,css.pressure);drawSpark('tofChart',state.history.tof,css.tof);drawSpark('imuChart',state.history.imu,css.imu);if(now<shockFlashUntil){$('alertBar').style.boxShadow='0 0 28px #ff8eac99'}else $('alertBar').style.boxShadow='none';}requestAnimationFrame(loop)}
wire();poll();setInterval(poll,260);requestAnimationFrame(loop);
})();
