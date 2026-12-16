/* Samples Core after setters, physics and update. Never changes the motion or fixes up a frame. */
'use strict';
function testRig(stage, {stress=false,seams=[],drive=null,warmup=240}={}) {
  const {core,drawable:d,tags,defaults,expressions,outputs,limits,profile}=stage;
  stage.setPose();
  const base=tags.map((_,i)=>core.getDrawableVertexPositions(i).slice());
  function area(v,a,b,c) {a*=2;b*=2;c*=2;return (v[b]-v[a])*(v[c+1]-v[a+1])-(v[b+1]-v[a+1])*(v[c]-v[a]);}
  const signs=base.map((v,i)=>{
    const t=d.indices[i],a=[];
    for(let j=0;j<t.length;j+=3)a.push(area(v,t[j],t[j+1],t[j+2]));
    return a;
  });
  const counts={},problems={},samples=[],saturated={},touch=new Set(),blink=[],unknown=new Set();
  const masks=new Set(Array.from(d.masks??[]).flatMap(row=>Array.from(row||[])));
  const exposure={},response={};
  const units=core._model.canvasinfo, factor=units.PixelsPerUnit;
  function findLayer(name) {
    let ids=tags.flatMap((n,i)=>n===name||d.ids[i]===name?[i]:[]);
    if(ids.length!==1)throw Error('Missing or ambiguous seam: '+name);
    return ids[0];
  }
  const cuts=seams.map(({left,right,anchor,x,y})=>{
    if(!(x>=0&&y>=0&&x<units.CanvasWidth&&y<units.CanvasHeight))throw Error('Bad seam point');
    const i=findLayer(anchor),p=base[i];
    let j=0,best=Infinity;
    for(let n=0;n<p.length;n+=2){
      const dist=Math.hypot(units.CanvasOriginX+p[n]*factor-x, units.CanvasOriginY-p[n+1]*factor-y);
      if(dist<best){best=dist;j=n;}
    }
    return {a:findLayer(left),b:findLayer(right),i,j:j+1,y:(units.CanvasOriginY-y)/factor,
            label:left+' / '+right,offset:best};
  });
  const trace=[],seamEvents=[],seamStats=cuts.map(c=>({label:c.label,anchorDistance:c.offset,
    fixed:{missing:0,gaps:0,maximum:0},tracked:{missing:0,gaps:0,maximum:0}}));
  function extent(index,height){
    if(d.opacities[index]<.01)return null;
    const z=core.getDrawableVertexPositions(index),tri=d.indices[index];
    let low=Infinity,high=-Infinity;
    for(let k=0;k<tri.length;k+=3)for(let m=0;m<3;m++){
      const a=tri[k+m]*2,b=tri[k+(m+1)%3]*2;
      const u=z[a+1]-height,v=z[b+1]-height;
      if((u<0)===(v<0))continue;
      const x=z[a]+(z[b]-z[a])*u/(u-v);
      low=Math.min(low,x);high=Math.max(high,x);
    }
    return low<=high?[low,high]:null;
  }
  function section(frame){
    for(const [n,c] of cuts.entries()){
      const moving=c.y+core.getDrawableVertexPositions(c.i)[c.j]-base[c.i][c.j];
      for(const [method,height] of [['fixed',c.y],['tracked',moving]]){
        const a=extent(c.a,height),b=extent(c.b,height),stat=seamStats[n][method];
        const gap=a&&b?(b[0]-a[1])*factor:null;
        if(gap===null)stat.missing++;
        else if(gap>0){stat.gaps++;stat.maximum=Math.max(stat.maximum,gap);}
        if(gap===null||gap>0)seamEvents.push({frame,cut:n,method,y:units.CanvasOriginY-height*factor,gap});
      }
    }
  }
  const peaks=Object.fromEntries(outputs.map(id=>[id,[Infinity,-Infinity]]));
  function issue(reason,part,label,seq,extra={}) {
    const key=reason+' / '+part;
    problems[key]=(problems[key]||0)+1;
    if(problems[key]<=4)samples.push({reason,part,label,index:seq,...extra});
  }
  function run(pos,label,moving=false) {
    const seq=counts[label]||0;counts[label]=1+seq;
    stage.setPose(pos,moving?1:0);
    const values=stage.actual();
    for(const [k,num] of Object.entries(values))if(!Number.isFinite(num))issue('parameter',k,label,seq);
    if(moving)for(const id of outputs) {
      const interval=limits[id];
      if(!interval){unknown.add(id);continue;}
      peaks[id][0]=Math.min(peaks[id][0],values[id]);
      peaks[id][1]=Math.max(peaks[id][1],values[id]);
      if(values[id]<=interval[0]+1e-6||values[id]>=interval[1]-1e-6) {
        (saturated[id]??=[]).push(seq);touch.add(seq);
      }
    }
    for(let i=0;i<tags.length;i++) {
      const v=core.getDrawableVertexPositions(i), t=d.indices[i];
      for(let n=0;n<v.length;n++)if(!Number.isFinite(v[n])){issue('vertex',tags[i],label,seq);break;}
      let count=0,largest=0;
      for(let j=0;j<t.length;j+=3){
        const prev=signs[i][j/3],now=area(v,t[j],t[j+1],t[j+2]);
        if(prev*now<0){count++;largest=Math.max(largest,Math.abs(now));}
      }
      if(count){
        const detail=(exposure[d.ids[i]]??={part:tags[i],usedAsMask:masks.has(i),nonzero:0,zero:0,maxAlpha:0,byStage:{}});
        if(d.opacities[i]===0)detail.zero++;else detail.nonzero++;
        detail.maxAlpha=Math.max(detail.maxAlpha,d.opacities[i]);
        detail.byStage[label]=(detail.byStage[label]||0)+1;
        issue('flip',tags[i],label,seq,{count,largest,alpha:d.opacities[i],x:pos.ParamAngleX,y:pos.ParamAngleY});
      }
      if(!Number.isFinite(d.opacities[i]))issue('opacity',tags[i],label,seq);
    }
    return values;
  }
  const view=(x,y)=>StudioMotion.pose({x,y},profile,false);
  const views=[];
  for(const y of [18,9,0,-9,-18])for(const x of [-36,-25,-15,0,15,25,36]) {
    views.push(view(x,y));run(view(x,y),'key35');
  }
  for(let j=-2;j<=2;j++)for(let i=-6;i<=6;i++)run({ParamAngleX:5*i,ParamAngleY:15*j},'native65');
  if(limits.ParamAngleX?.[1]>30)
    for(let j=-2;j<=2;j++)for(let i=-6;i<=6;i++)
      run({ParamAngleX:limits.ParamAngleX[1]*i/6,ParamAngleY:15*j},'extended65');
  for(let j=-4;j<=4;j++)for(let i=-9;i<=9;i++)run(view(4*i,4.5*j),'interpolated171');
  for(const o of [0,.025,.055,.095,.12,.18,.25,.35,.5,.65,.82,1])
    for(const f of [-1,-.45,-.35,-.16,-.06,0,.2,.45,.65,1])
      run({ParamMouthOpenY:o,ParamMouthForm:f},'oral120');
  for(let i=0;i<240;i++)run(view(36*Math.sin(i*2*Math.PI/240),18*Math.sin(i*4*Math.PI/240)),'sweep240');
  for(const p of views)for(const [o,f] of Object.values(StudioMotion.vowels)){
    run({...p,ParamMouthOpenY:o,ParamMouthForm:f},'vowels175');
  }
  for(const p of views)for(const o of [.2,.223,.225,.227,.23,.235,.24]){
    run({...p,ParamEyeLOpen:o,ParamEyeROpen:o},'contact245');
  }
  for(const p of views)for(const o of [0,.035,.095,.15,.18,.22,.25,.35,.55,.85,1]){
    run({...p,ParamEyeLOpen:o,ParamEyeROpen:o},'lids385');
  }
  for(const p of views)for(const s of ['L','R'])for(const smile of [0,1]){
    run({...p,['ParamEye'+s+'Open']:0,['ParamEye'+s+'Smile']:smile},'winks140');
  }
  for(const exp of expressions) {
    for(const r of exp.params)if(!(r.Id in defaults))unknown.add(r.Id);
    for(const amount of [.25,.6,1])for(const open of [0,.5,1]){
      const p=StudioMotion.blend({ParamEyeLOpen:open,ParamEyeROpen:open},exp.params,defaults,amount);
      const actual=run(p,'expressionBlend');
      if(open===0&&Math.max(actual.ParamEyeLOpen,actual.ParamEyeROpen)>.00001)blink.push({name:exp.name,amount});
    }
  }
  for(const id of stage.mapped){
    if(!(id in limits)){unknown.add(id);continue;}
    const [lo,hi]=limits[id];
    function scan(context,stageName) {
      stage.setPose(context);
      const reference=tags.map((_,i)=>core.getDrawableVertexPositions(i).slice());
      const opacity=d.opacities.slice();
      let px=0,alpha=0;
      for(let j=0;j<=20;j++){
        run({...context,[id]:lo+(hi-lo)*j/20},stageName);
        for(let k=0;k<base.length;k++){
          const now=core.getDrawableVertexPositions(k);
          alpha=Math.max(alpha,Math.abs(d.opacities[k]-opacity[k]));
          if(d.opacities[k]===0)continue;
          for(let r=0;r<now.length;r+=2)px=Math.max(px,Math.hypot(now[r]-reference[k][r],now[r+1]-reference[k][r+1])*factor);
        }
      }
      return {px,alpha,context};
    }
    const tests=[scan({},'tracking')];
    const side=id.match(/^ParamEye([LR])Smile$/);
    // Compare the closed arc with itself. Measuring eyelid closure would give a false positive.
    if(side)tests.push(scan({['ParamEye'+side[1]+'Open']:0},'trackingClosed'));
    response[id]=tests;
    if(tests.every(t=>t.px<.001&&t.alpha<.001))issue('no response',id,'tracking',0);
  }
  if(stress) {
    stage.setPose(drive?drive[0]:{},warmup);
    // Independent 28 s stress, at 60 Hz. The last 2 s measure settling.
    for(let i=0;i<1680;i++){
      const t=i/60, a=t<3||t>=26?0:1;
      const quick=t>=7&&t<18;
      const x=quick?36*Math.tanh(4*Math.sin(t*4.8)):36*Math.sin(t*1.58);
      const y=18*Math.cos(t*(quick?3.43:2.18));
      const p=StudioMotion.pose({x:x*a,y:y*a,z:26*a*Math.sin(t*3.8),
                  bx:7*a*Math.sin(t*2.9),by:5*a*Math.sin(t*1.3),bz:7*a*Math.cos(t*3.6)},profile,false);
      if(t<3)p.ParamEyeLOpen=p.ParamEyeROpen=Math.abs(Math.cos(t*Math.PI*2));
      if(t>=18&&t<26){p.ParamMouthOpenY=Math.abs(Math.sin(9*t));p.ParamMouthForm=Math.sin(6*t);}
      if(drive)for(const [id,v] of Object.entries(drive[i])){
        if(!(id in defaults)||outputs.includes(id)||!Number.isFinite(v))throw Error('Invalid stress input '+id);
        if(v<limits[id][0]-1e-6||v>limits[id][1]+1e-6)throw Error('Drive exceeds native range at '+i+' '+id);
      }
      const step=drive?drive[i]:p;
      const observed=run(step,'stress1680',true);
      trace.push({input:step,output:Object.fromEntries(outputs.map(k=>[k,observed[k]]))});
      section(i);
    }
  }
  stage.setPose();stage.draw();
  return {moc_sha256:stage.hash,canvas:stage.dims,drawables:tags.length,parameters:Object.keys(defaults).length,
          counts,problems,samples,exposure,unknown:[...unknown],blinkOverrides:blink,physics:stage.physics,
          ranges:stress?peaks:null,
          touches:stress?{uniqueFrames:touch.size,byOutput:saturated}:null,
          response,seamStats,seamEvents,trace,
          passed:!Object.keys(problems).length&&!unknown.size&&!seamEvents.length,
          scope:'Core geometry and parameter checks. Blink overrides and touches require separate review.'};
}
