'use strict';
const a=require('node:assert/strict');
const m=require('../web/motion.js');
const spec=require('../examples/Sprig.json');
const near=(x,y)=>a.ok(Math.abs(x-y)<1e-6,x+' differs from '+y);
const inv=(v,p)=>p==='bocchi-rc4e'?Math.sign(v)*(Math.abs(v)<=21?Math.abs(v)*25/21:25+(Math.abs(v)-21)*11/9):v*1.2;
let samples=0;
for(const profile of ['linear','bocchi-rc4e','alan-r19',spec]){
  for(const [x,top] of [[0,18],[9,18],[14.5,14],[20,10],[25,10],[36,10]]){
    for(const s of [-1,1]){
      near(m.maxUp(x*s),top);
      const full=m.pose({x:x*s,y:18},profile,true);
      near(full.ParamAngleY*.6,top);
      near(inv(full.ParamAngleX,profile),s*Math.min(25,x));
      near(m.pose({x:x*s,y:-18},profile,true).ParamAngleY,-30);
    }
  }
  near(m.pose({x:36,y:18},profile,false).ParamAngleX,30);
  near(m.pose({x:36,y:18},profile,false).ParamAngleY,30);
  for(const [shot,n] of [['half',1200],['turn',480]]){
    let closed=0;
    for(let i=0;i<=n;i++){
      const opts={shot,live:true,profile,closed:true,body:true};
      const p=m.sample(i/60,opts),q=m.sample(i/60,{...opts,scale:.8});
      const x=inv(p.ParamAngleX,profile),b=inv(p.ParamBodyAngleX,profile);
      const envelope=Math.max(Math.abs(x),Math.abs(x+b));
      a.ok(envelope<=25.000001);
      a.ok(p.ParamAngleY*.6<=m.maxUp(envelope)+1e-6);
      a.ok(p.ParamAngleY>=-30);
      near(inv(q.ParamAngleX,profile),x*.8);
      near(q.ParamAngleZ,p.ParamAngleZ*.8);
      near(q.ParamBodyAngleZ,p.ParamBodyAngleZ*.8);
      near(q.ParamAngleY,p.ParamAngleY*.8);
      near(q.ParamEyeLOpen,p.ParamEyeLOpen);
      if(q.ParamEyeLOpen<1e-5)closed++;
      a.deepEqual(Object.keys(q).filter(k=>/^Param(Mouth|Lip|Jaw|Cheek|Tongue)/.test(k)),['ParamMouthOpenY']);
      a.equal(q.ParamMouthOpenY,0);
      a.ok(Object.values(q).every(Number.isFinite));
      samples++;
    }
    a.ok(closed>0,'closed-mouth policy must keep full blinks');
  }
}
const q=m.close({ParamEyeLOpen:.5,ParamMouthOpenY:1,ParamMouthPress:.6,ParamCheekPuff:.3,
                 ParamTongueOut:.8,ParamJaw:.12,ParamLipRound:1});
a.deepEqual(q,{ParamEyeLOpen:.5,ParamMouthOpenY:0});
for(const [label,params] of Object.entries(require('../templates/expressions.json'))){
  const rows=Object.entries(params).map(([id,v])=>({Id:'Param'+id,Value:v,
    Blend:/^Eye[LR]Open$/.test(id)?'Multiply':'Add'}));
  const defaults=Object.fromEntries(rows.map(r=>[r.Id,1]));
  for(const amount of [.25,.6,1]){
    const p=m.blend({ParamEyeLOpen:0,ParamEyeROpen:0},rows,defaults,amount);
    a.equal(p.ParamEyeLOpen+p.ParamEyeROpen,0,label+' overrides blink');
  }
}
console.log('Motion samples:',samples,'including closing samples. Limit, eye blending and closed-mouth tests passed.');
