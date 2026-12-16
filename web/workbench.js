'use strict';
(async function workbench(){
  const el = k=>document.getElementById(k);
  const {pose,blend,ease,cap,maxUp,vowels,sample}=StudioMotion;
  const stages=[];
  // The adapter caches shaders per renderer. Share the WebGL context, keep Core and physics independent.
  const renderer=Models.length>1?new PIXI.Application({width:960,height:960,antialias:true,
     backgroundAlpha:0,preserveDrawingBuffer:true,autoStart:false,sharedTicker:false}):null;
  for(const [i,bundle] of Models.entries()){
    const figure=document.createElement('figure'),canvas=document.createElement('canvas');
    figure.append(canvas);
    if(Models.length>1) {
      const label=document.createElement('figcaption');
      label.textContent=i?'先前版本':'当前候选';figure.append(label);
    }
    el('screens').append(figure);
    stages.push(await Stage.create(canvas,bundle,960,renderer));
  }
  const base=stages[0];
  el('title').textContent=base.name+(stages.length>1?' · 同步对照':'');
  el('loading').textContent='离线 · '+Object.keys(base.defaults).length+' 参数 · '+base.expressions.length+' 表情';
  let state='manual',mode='full',index=0,blinkAt=-1,eye='',stamp=0,clock=0,dirty=true;
  function slider(box,id,title,min,max,step,init,unit=''){
    const label=document.createElement('label');
    label.className='slider';label.innerHTML='<span></span><input type="range"><output></output>';
    label.firstChild.textContent=title;
    const input=label.children[1];
    Object.assign(input,{id,min,max,step,value:init});
    const changed=()=>label.lastChild.textContent=Number(input.value).toFixed(step<.1?2:0)+unit;
    input.changed=changed;
    input.oninput=()=>{changed();if(!['scale'].includes(id))manual();dirty=true;};
    changed();el(box).append(label);
  }
  const val=k=>Number(el(k).value),set=(k,v)=>{el(k).value=v;el(k).changed?.();};
  slider('angles','x','水平',-36,36,.5,0,'°');
  slider('angles','y','俯仰',-18,18,.5,0,'°');
  slider('angles','z','侧倾',-30,30,.5,0,'°');
  slider('facial','intensity','强度',0,100,1,100,'%');
  slider('facial','eyes','眼开度',0,1,.01,1);
  slider('facial','open','开口',0,1,.01,0);
  slider('facial','form','嘴形',-1,1,.01,0);
  slider('amplitude','scale','动作幅度',1,100,1,100,'%');
  function manual(){state='manual';el('play').textContent='播放';dirty=true;}
  function setView(x,y) {
    manual();set('x',x);set('y',y);
  }
  function reset(){
    manual();setView(0,0);set('z',0);set('eyes',1);set('open',0);set('form',0);
    set('mood',-1);set('intensity',100);blinkAt=-1;
    index=0;set('time',0);setMode('full');
    for(const s of stages)s.setPose({},240);
  }
  function setMode(value){
    mode=value;dirty=true;
    for(const b of el('mode').children)b.classList.toggle('on',b.dataset.mode===value);
  }
  function camera(){
    const frame=base.camera(el('camera').value);
    for(const s of stages.slice(1))s.camera(el('camera').value,frame);
    dirty=true;
  }
  for(const [i,e] of base.expressions.entries())el('mood').add(new Option(e.name,i));
  for(const y of [18,9,0,-9,-18])for(const x of [-36,-25,-15,0,15,25,36]){
    const btn=document.createElement('button');btn.title=x+'° / '+y+'°';btn.textContent=!x&&!y?'◎':'·';
    btn.setAttribute('aria-label',btn.title);btn.dataset.x=x;btn.dataset.y=y;
    btn.onclick=()=>setView(x,y);el('grid').append(btn);
  }
  for(const key of Object.keys(vowels)){
    const b=document.createElement('button');b.textContent=key;b.dataset.vowel=key;el('vowels').append(b);
  }
  for(const b of el('vowels').children)b.onclick=()=>{
    const [o,f]=vowels[b.dataset.vowel]||[0,0];set('open',o);set('form',f);
    el('closed').checked=false;set('mood',-1);manual();
  };
  for(const b of el('mode').children)b.onclick=()=>setMode(b.dataset.mode);
  for(const id of ['winkL','blink','winkR'])el(id).onclick=()=>{eye=id;blinkAt=performance.now();dirty=true;};
  el('mood').onchange=manual;
  el('reset').onclick=reset;el('camera').onchange=camera;
  for(const k of ['closed','limit','physics','body'])el(k).onchange=()=>{dirty=true;};
  el('shot').onchange=()=>{
    reset();const mode=el('shot').value;
    el('time').max=({turn:480,half:1200,quiet:960})[mode]-1;
    el('camera').value=mode==='quiet'?'face':mode;camera();
  };
  function play(){
    state=state==='play'?'pause':'play';dirty=true;stamp=performance.now();clock=0;
    el('play').textContent=state==='play'?'暂停':'播放';
  }
  el('play').onclick=play;
  el('time').oninput=()=>{state='pause';el('play').textContent='播放';index=val('time');dirty=true;};
  el('gentle').onclick=()=>{
    el('limit').checked=true;el('closed').checked=true;set('scale',80);
    el('shot').value='half';el('shot').onchange();play();
  };
  for(const s of stages) {
    const drag=e=>{
      const r=s.canvas.getBoundingClientRect();
      setView(72*((e.clientX-r.left)/r.width-.5),36*(.5-(e.clientY-r.top)/r.height));
    };
    s.canvas.onpointerdown=e=>{s.canvas.setPointerCapture(e.pointerId);drag(e);};
    s.canvas.onpointermove=e=>{if(s.canvas.hasPointerCapture(e.pointerId))drag(e);};
  }
  window.addEventListener('keydown',e=>{
    if(/INPUT|SELECT|BUTTON|SUMMARY/.test(e.target.tagName))return;
    if(e.code==='Space'){e.preventDefault();play();}
    if(e.code==='KeyH')setMode(mode==='bare'?'full':'bare');
    if(e.code==='KeyB')setMode(mode==='rear'?'full':'rear');
    if(e.code==='Digit0')reset();
  });
  function inputs(now){
    const live=el('limit').checked,scale=val('scale')/100,profile=base.profile,shot=el('shot').value;
    const opt={shot,live,profile,scale,body:el('body').checked,closed:el('closed').checked};
    let p;
    if(state==='manual'){
      p=pose({x:val('x'),y:val('y'),z:val('z')},profile,live,scale);
      Object.assign(p,{ParamEyeLOpen:val('eyes'),ParamEyeROpen:val('eyes'),ParamMouthOpenY:val('open'),ParamMouthForm:val('form')});
      if(val('mood')>=0)p=blend(p,base.expressions[val('mood')].params,base.defaults,val('intensity')/100);
      if(opt.closed)StudioMotion.close(p);
    } else p=sample(index/60,opt,base.expressions,base.defaults);
    if(blinkAt>=0){
      const u=now-blinkAt;
      const factor=1-ease(u/120)*(1-ease((u-173)/178));
      if(eye!=='winkR')p.ParamEyeLOpen*=factor;
      if(eye!=='winkL')p.ParamEyeROpen*=factor;
      if(u>=351)blinkAt=-1;
    }
    return p;
  }
  function tick(now){
    const advance=state==='play';
    clock+=Math.min(100,now-(stamp||now))*(advance?val('speed'):1);stamp=now;
    let steps=Math.min(6,Math.floor(clock*.06));clock-=steps*1000/60;
    const live=el('limit').checked;
    const phys=el('physics').checked&&!(state!=='manual'&&el('shot').value==='quiet');
    if(dirty||steps&&((state!=='pause'&&phys)||advance||blinkAt>=0)){
      for(let j=0;j<Math.max(steps,1);j++){
        if(advance&&steps)index=(index+1)%(+el('time').max+1);
        const p=inputs(now);
        for(const s of stages)s.setPose(p,phys?1:0);
      }
      for(const s of stages)s.draw(mode);
      set('time',index);
      el('counter').textContent=(index+1)+' / '+(+el('time').max+1);
      for(const b of el('grid').children){
        const x=Number(b.dataset.x),y=Number(b.dataset.y);
        b.dataset.off=live&&(Math.abs(x)>25||y>maxUp(x));
        b.classList.toggle('on',state==='manual'&&val('x')===x&&val('y')===y);
      }
      if(el('params').parentElement.open||dirty)el('params').textContent=stages.map(s=>
        s.name+' · '+s.hash+'\n'+JSON.stringify(s.actual(),(_,v)=>typeof v==='number'?+v.toFixed(4):v,2)).join('\n');
      dirty=false;
    }
    requestAnimationFrame(tick);
  }
  el('params').parentElement.ontoggle=()=>{dirty=true;};
  camera();window.workbench={stages,reset,inputs,mode:()=>mode,state:()=>state};
  requestAnimationFrame(tick);
})().catch(err=>{document.getElementById('loading').textContent=String(err);window.failure=String(err);});
