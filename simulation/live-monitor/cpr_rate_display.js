/* CPR rhythm readout: separate detected ToF cycles from virtual CPR settings.
 * Display BPM as user-facing shorthand; here it means compressions per minute,
 * NEVER heart rate or measured blood-flow pulsations.
 */
(function(root, factory) {
  const api = factory();
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  if (root) root.KevinCprRate = api;
})(typeof window !== 'undefined' ? window : globalThis, function() {
  'use strict';

  function readout(state) {
    const p = state?.patient || {};
    const motion = state?.cpr_motion || {};
    const physical = !!state?.links?.tof_cpr;
    if (!physical) {
      if (!p.cpr) return {value:'—', source:'VIRTUAL CPR OFF', physical:false, valid:false};
      const selected = Number(p.cpr_rate);
      if (!Number.isFinite(selected) || selected <= 0)
        return {value:'—', source:'VIRTUAL RATE UNAVAILABLE', physical:false, valid:false};
      return {value:String(Math.round(selected)), source:'SIMULATED SET RATE', physical:false, valid:true};
    }

    if (!motion.enabled || motion.reference_mm == null)
      return {value:'—', source:'CALIBRATE ToF FIRST', physical:true, valid:false};
    if (!state?.read_enabled || !motion.fresh || !['LIVE','RECORDED','DEMO'].includes(state?.sensors?.tof?.state))
      return {value:'—', source:'ToF DATA UNAVAILABLE', physical:true, valid:false};
    if ((Number(motion.count)||0) < 2)
      return {value:'—', source:'NEED 2 PHYSICAL CYCLES', physical:true, valid:false};
    const rate = Number(motion.rate_cpm);
    if (!Number.isFinite(rate) || rate < 0)
      return {value:'—', source:'RATE UNAVAILABLE', physical:true, valid:false};
    const label = state.source === 'serial' ? 'MEASURED · LIVE ToF' :
      state.source === 'replay' ? 'REPLAYED ToF' : 'DEMO ToF';
    return {value:String(Math.round(rate)), source:rate > 0 ? label : 'NO RECENT MOVEMENTS',
      physical:true, valid:true};
  }
  return {readout};
});
