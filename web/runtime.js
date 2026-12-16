/* Local files only. The MOC, textures and physics are the only render source. */
'use strict';
const Stage = (() => {
  function bytes(s) {
    const b=atob(s),a=new Uint8Array(b.length);
    for(let i=0;i<b.length;i++)a[i]=b.charCodeAt(i);
    return a;
  }
  const rear=/^(rear_|back |back_|tie_root|pony|hair_back|nape_hair)/i;
  const front=/^(front |front_|side_hair|bang_|ahoge|braid|ribbon|fringe|temple_|tuft|ornament|lace|maid_|clip_|facet_|crown_|band_|headwear)/i;
  const frames={half:[.52,.447,1.02],turn:[.5,.315,.79],face:[.5,.35,.49],mouth:[.5,.41,.28]};
  async function create(canvas,bundle,size=960,shared=null) {
    const {files,name,entry,profile}=bundle;
    const decode=key=>JSON.parse(new TextDecoder().decode(bytes(files[key])));
    const refs=decode(entry).FileReferences;
    const mapped=files[name+'.vtube.json']?decode(name+'.vtube.json').ParameterSettings.map(x=>x.OutputLive2D):[];
    const names=Object.fromEntries((refs.DisplayInfo?decode(refs.DisplayInfo).Drawables||[]:[]).map(o=>[o.Id,o.Name]));
    const expressions=(refs.Expressions||[]).map(x=>({name:x.Name,params:decode(x.File).Parameters}));
    const set=Object.entries(files).map(([key,data])=>{
      const type=key.endsWith('.png')?'image/png':key.endsWith('.json')?'application/json':'application/octet-stream';
      const file=new File([bytes(data)],key.split('/').at(-1),{type});
      return Object.defineProperty(file,'webkitRelativePath',{value:name+'/'+key});
    });
    const app=shared||new PIXI.Application({view:canvas,width:size,height:size,antialias:true,backgroundAlpha:0,
                                    preserveDrawingBuffer:true,autoStart:false,sharedTicker:false});
    const m=await PIXI.live2d.Live2DModel.from(set,{autoUpdate:false,autoInteract:false,
                                                   motionPreload:'NONE',idleMotionGroup:'Paused'});
    const internal=m.internalModel, core=internal.coreModel, raw=core._model, drawable=raw.drawables;
    const pars=raw.parameters, lookup=new Map(Array.from(pars.ids,(k,i)=>[k,i]));
    const tags=Array.from(drawable.ids,id=>names[id]||id);
    const defaults=Object.fromEntries([...lookup].map(([k,i])=>[k,core.getParameterDefaultValue(i)]));
    const limits=Object.fromEntries([...lookup].map(([k,i])=>[k,[pars.minimumValues[i],pars.maximumValues[i]]]));
    if(refs.Physics&&!internal.physics)throw Error('Physics did not load');
    const outputs=refs.Physics?decode(refs.Physics).PhysicsSettings.flatMap(g=>g.Output.map(o=>o.Destination.Id)):[];
    internal.eyeBlink=undefined;
    internal.updateNaturalMovements=()=>{};internal.updateFocus=()=>{};
    const scene=new PIXI.Container();
    scene.addChild(m);
    if(shared)canvas.width=canvas.height=size;
    const copy=shared&&canvas.getContext('2d');
    const bounds=m.getLocalBounds();
    const dims=[raw.canvasinfo.CanvasWidth,raw.canvasinfo.CanvasHeight];
    function camera(shot='half',fixed=null){
      let frame=fixed||frames[shot];
      if(!fixed&&profile==='alan-r19') frame={half:[.569,.432,.977],turn:[.529,.267,.66],face:[.5,.316,.424],mouth:[.5,.374,.261]}[shot];
      if(!fixed&&name==='Sprig')frame={half:[.5,.48,1.04],turn:[.5,.327,.73],face:[.5,.358,.51],mouth:[.5,.439,.296]}[shot];
      if(!fixed&&profile?.cameras?.[shot])frame=profile.cameras[shot];
      const [x,y,h]=frame;
      const s=size/(h*dims[1]);
      m.scale.set(s);
      m.position.set(size/2-s*(bounds.x+x*dims[0]),size/2-s*(bounds.y+y*dims[1]));
      return frame;
    }
    function draw(mode='full'){
      const saved=drawable.opacities.slice();
      for(let i=0;i<tags.length;i++){
        if((mode!=='full'&&front.test(tags[i]))||(mode==='bare'&&rear.test(tags[i])))drawable.opacities[i]=0;
      }
      try {
        app.renderer.render(scene);
        if(copy){copy.globalCompositeOperation='copy';copy.drawImage(app.view,0,0);}
      } finally {drawable.opacities.set(saved);}
    }
    function setPose(values={},steps=0) {
      for(const [id,i] of lookup)core.setParameterValueByIndex(i,values[id]??defaults[id]);
      if(internal.physics&&steps>0)for(let j=0;j<steps;j++)internal.physics.evaluate(core,1/60);
      core.update();
    }
    function actual(){
      return Object.fromEntries([...lookup].map(([k,i])=>[k,core.getParameterValueByIndex(i)]));
    }
    function frame(i,options) {
      const pos=StudioMotion.sample(i/60,{...options,profile},expressions,defaults);
      setPose(pos,options.physics===false?0:1);
      draw(options.mode);
    }
    camera();setPose();draw();
    return {name,canvas,core,drawable,dims,tags,defaults,limits,outputs,mapped,expressions,draw,setPose,actual,frame,
            camera,profile,hash:bundle.hash,physics:!!internal.physics,model:m,app};
  }
  return {create};
})();
