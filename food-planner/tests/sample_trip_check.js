const FP = require(require('path').join(__dirname,'../src/engine.js'));
const trip = JSON.parse(require('fs').readFileSync(require('path').join(__dirname,'../examples/sample_trip_emigrant_5day.json')));
function mk(repack, buffer) {
  const plan = FP.defaultPlan(); const imp = FP.importRouteTrip(trip); plan.days = imp.days; plan.days[0].dinner = 'm-burritos';
  const a = FP.defaultPerson('Hiker 1'); a.weightLb = 175;
  const b = FP.defaultPerson('Hiker 2'); b.weightLb = 160; b.packLb = 32; b.canister = 'bv450'; b.breakfastRotation = ['m-granola']; b.dinnerRotation = ['m-fd-dinner', 'm-ramen-bomb'];
  const c = FP.defaultPerson('Hiker 3'); c.weightLb = 140; c.packLb = 30; c.appetite = 0.95; c.canister = 'weekender';
  c.extras = [{id:'ground-coffee',qty:2,when:'breakfast'},{id:'sugar',qty:2,when:'breakfast'},{id:'tea',qty:1,when:'dinner'}];
  plan.people = [a,b,c]; plan.settings.repackPouches = repack; plan.settings.buffer = buffer;
  return FP.compute(plan);
}
for (const [rp, bf] of [[false,'snacks'],[true,'snacks'],[false,'half'],[true,'half']]) {
  const r = mk(rp, bf); const sg = r.canister.segments[0];
  console.log(`repack=${rp} buffer=${bf}: need ${Math.round(sg.totalNeed)} / usable ${Math.round(sg.totalUsable)} (${Math.round(sg.fill*100)}%), raw ${sg.rawCapacity}; ` +
    r.people.map((p,i)=>`${p.name} ${Math.round(p.totals.withBuffer.kcal)} kcal ${(r.weights[i].startOz/16).toFixed(1)} lb`).join('; '));
  if (rp===false && bf==='snacks') console.log('  tips:', r.canister.tips.map(t=>t.text.slice(0,60)+' '+Math.round(t.cuin)).join(' | '));
}
const r = mk(true,'half');
r.days.forEach(d => console.log('day', d.dayNum, d.people.map((p,i)=>`${r.people[i].name}: burn ${Math.round(p.burn)} need ${Math.round(p.target)} packed ${Math.round(p.kcal)} (${p.hungerPct}% hunger)`).join(' | ')));
// Burn per lb sanity
r.days.forEach(d => console.log('  kcal/lb body', d.people.map((p,i)=> (p.burn/[175,160,140][i]).toFixed(1)).join(' ')));
