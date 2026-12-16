/* All angles below are display degrees. Calibration happens only at the boundary. */
'use strict';
const StudioMotion = (() => {
  const cap = (x,lo,hi) => Math.max(lo, Math.min(x,hi));
  const ease = t => { t = cap(t,0,1); return t*t*t*(10-15*t+6*t*t); };
  const maxUp = x => 18-8*ease((Math.abs(x)-9)/11);
  const vowels = {A:[.95,.45], E:[.62,.65], I:[.34,1], O:[.82,-.35], U:[.42,-.45]};
  const keys = {
    half:[[0,0,0,0],[1.1,2,1,-2],[2.8,24,11,3],[3.6,20,10,2],[5.2,-25,6,-4],
      [6.5,-15,-12,-2],[7.8,0,0,0],[9.1,2,15,0],[10.5,0,-13,1],[11.9,0,0,0],
      [13.4,18,-9,-2],[14.6,-22,12,4],[15.9,-16,4,5],[17.1,3,0,-5],[18.4,11,5,2],[19.45,0,0,0],[20,0,0,0]],
    turn:[[0,0,0,0],[1,25,0,0],[1.46,25,0,0],[2.7,-25,0,0],[3.18,-25,0,0],[4,0,0,0],
      [5.26,25,13,-2],[5.62,25,13,-2],[6.81,-25,-16,3],[7.04,-25,-16,3],[7.73,0,0,0],[8,0,0,0]]
  };
  function curve(rows,t) {
    let i=1;
    while(i<rows.length-1&&t>rows[i][0]) i++;
    const a=rows[i-1],b=rows[i],u=ease((t-a[0])/(b[0]-a[0]));
    return a.slice(1).map((v,k)=>v+(b[k+1]-v)*u);
  }
  function calibrated(v,degrees,knots) {
    let i=1;
    const n=Math.abs(v);
    while(i<knots.length-1&&n>degrees[i])i++;
    const t=cap((n-degrees[i-1])/(degrees[i]-degrees[i-1]),0,1);
    return Math.sign(v)*(knots[i-1]+(knots[i]-knots[i-1])*t);
  }
  function nativeY(v,profile) {
    return profile?.pitchKeys?calibrated(v,[0,9,18],profile.pitchKeys):v/.6;
  }
  function nativeX(v,profile) {
    if(profile?.yawKeys)return calibrated(v,[0,15,25,36],profile.yawKeys);
    if(profile==='bocchi-rc4e')return Math.sign(v)*(Math.abs(v)<=25?Math.abs(v)*21/25:21+(Math.abs(v)-25)*9/11);
    return v/1.2;
  }
  function pose({x=0,y=0,z=0,bx=0,by=0,bz=0,breath=0,reserveBody=false}, profile='linear', live=true, scale=1) {
    const amp=cap(scale,0,1);
    if(live) {
      // Delay in body response must not silently add another five degrees at the sides.
      const follow=profile==='alan-r19'?.227:.192;
      const reserve = v => 1/(1+follow*ease((Math.abs(v)-9)/16));
      x=cap(x,-25,25);
      bx=cap(bx,-9,9)*reserve(bx/follow);
      x=cap(x*(reserveBody?reserve(x):1),Math.max(-25,-25-bx),Math.min(25,25-bx));
      const side=Math.max(Math.abs(x),Math.abs(x+bx));
      const top=maxUp(side)-Math.max(0,by)*ease((side-9)/11);
      const knee=Math.min(1.1,18-top);
      if(knee>0&&y>top-knee)y=y>=top+knee?top:top-(top+knee-y)**2/(4*knee);
      y=cap(y,-18,top);
    } else { x=cap(x,-36,36); y=cap(y,-18,18); }
    return {ParamAngleX:nativeX(x*amp,profile),ParamAngleY:nativeY(y*amp,profile),ParamAngleZ:z*amp,
            ParamBodyAngleX:nativeX(bx*amp,profile),ParamBodyAngleY:nativeY(by*amp,profile),
            ParamBodyAngleZ:bz*amp,ParamBreath:breath*amp};
  }
  function close(p) {
    for(const id of Object.keys(p))if(/^Param(Mouth|Cheek|Lip|Jaw|Tongue)/.test(id))delete p[id];
    p.ParamMouthOpenY=0;
    return p;
  }
  function blend(p, rows, defaults, strength=1) {
    const q={...p};
    for(const {Id,Value,Blend} of rows) {
      if(!(Id in defaults))continue;
      const start=q[Id]??defaults[Id];
      const dest=Blend==='Multiply'?start*Value:Blend==='Overwrite'?Value:start+Value;
      const t=typeof strength==='function'?strength(Id):strength;
      q[Id]=start+(dest-start)*cap(t,0,1);
    }
    return q;
  }
  function sample(t,opt,expressions=[],defaults={}) {
    const kind=opt.shot||'half', rows=keys[kind];
    const [x,y,z]=rows?curve(rows,t):[0,0,0];
    const delay=(axis,d)=>rows&&opt.body!==false?curve(rows,t-d)[axis]:0;
    const follow=opt.profile==='alan-r19'?.227:.192;
    let q=pose({x,y,z,reserveBody:opt.body!==false,bx:follow*delay(0,.19),by:.16*delay(1,.17),bz:.25*delay(2,.23)-.027*delay(0,.24),
                breath:kind==='half'&&opt.body!==false?.5-.5*Math.cos(2*Math.PI*t/5):0},
                opt.profile,opt.live!==false,opt.scale??1);
    const blinks=kind==='half'?[1.21,3.74,6.81,8.52,10.95,12.61,15.67,18.41]:kind==='turn'?[3.91,6.27]:[3.55,7.61,11.62,15.58];
    const open=1-Math.max(...blinks.map(s=>ease((t-s+.11)/.093)*(1-ease((t-s-.011)/.143))));
    Object.assign(q,{ParamEyeLOpen:open,ParamEyeROpen:open});
    if(kind==='half') {
      q.ParamEyeBallX=.21*curve(rows,t+.12)[0]/25;
      q.ParamEyeBallY=.06*Math.sin(2*Math.PI*t/4);
      for(const [i,[o,f]] of Object.values(vowels).entries()){
        const dt=t-8.05-i*.72;
        if(dt>=0&&dt<=.7) {
          const strength=ease(dt/.21)*(1-ease((dt-.42)/.28));
          q.ParamMouthForm=f*strength; q.ParamMouthOpenY=o*strength;
        }
      }
    } else if(kind==='quiet'&&expressions.length) {
      const start=Math.floor(t/4)%4;
      const selected=expressions[(expressions.length>=21?17:0)+start]||expressions[0];
      q=blend(q,selected.params,defaults,id=>{
        const lag=/Press/.test(id)?.126:/Mouth|Cheek/.test(id)?.098:/Brow/.test(id)?.068:/Eye[LR]/.test(id)?.032:0;
        const u=t%4-lag;
        return ease((u-.28)/.57)*(1-ease((u-2.68)/.61));
      });
    }
    return opt.closed?close(q):q;
  }
  return {ease,cap,maxUp,nativeX,pose,vowels,blend,curve,sample,close};
})();
if(typeof module!=='undefined')module.exports=StudioMotion;
