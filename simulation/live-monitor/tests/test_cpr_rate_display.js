'use strict';
const assert = require('node:assert/strict');
const {readout} = require('../cpr_rate_display.js');
function state({source='serial',physical=true,enabled=true,zero=70,fresh=true,count=3,rate=112,
                tof='LIVE',reading=true,cpr=false,virtualRate=110}={}) {
  return {source, links:{tof_cpr:physical}, read_enabled:reading, sensors:{tof:{state:tof}},
    cpr_motion:{enabled,reference_mm:zero,fresh,count,rate_cpm:rate},
    patient:{cpr,cpr_rate:virtualRate}};
}
assert.deepEqual(readout(state({physical:false})),{value:'—',source:'VIRTUAL CPR OFF',physical:false,valid:false});
assert.deepEqual(readout(state({physical:false,cpr:true,virtualRate:105})),{value:'105',source:'SIMULATED SET RATE',physical:false,valid:true});
assert.equal(readout(state()).value,'112');
assert.equal(readout(state({source:'replay'})).source,'REPLAYED ToF');
assert.equal(readout(state({source:'demo'})).source,'DEMO ToF');
assert.equal(readout(state({zero:null})).value,'—');
assert.equal(readout(state({fresh:false})).value,'—');
assert.equal(readout(state({tof:'FAULT'})).value,'—');
assert.equal(readout(state({reading:false})).value,'—');
assert.equal(readout(state({count:1})).value,'—');
assert.equal(readout(state({rate:0})).value,'0');
assert.equal(readout(state({rate:0})).source,'NO RECENT MOVEMENTS');
assert.equal(readout(state({rate:NaN})).value,'—');
assert.equal(readout(state({rate:124.6})).value,'125');
console.log('PASS: 14 CPR rhythm readout scenarios');
