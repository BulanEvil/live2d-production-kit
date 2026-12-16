#!/usr/bin/env node
// Build both source PSDs directly from a registered stack. Inputs stay read-only.
const fs = require('node:fs');
const path = require('node:path');
const sharp = require('sharp');
const {writePsdBuffer} = require('ag-psd');

const read = f => fs.readFileSync(f, 'utf8').replace(/^\uFEFF/, '');
const json = (f, obj) => fs.writeFileSync(f, JSON.stringify(obj, null, 2) + '\n', {flag:'wx'});
const assert = (v, s) => { if (!v) throw Error(s); };
function publicPath(root, name) {
  const file = fs.realpathSync(path.resolve(root, name));
  const rel = path.relative(root, file);
  assert(!rel.startsWith('..') && !path.isAbsolute(rel), 'Layer outside source: '+name);
  return file;
}

// The fixture uses one top-level group per layer. Artist projects use full-canvas RGBA PNGs.
function fixture(svg) {
  const pre = svg.slice(0, svg.indexOf('</defs>')+7);
  return [...svg.matchAll(/<g data-layer="([^"]+)"([^>]*)>([\s\S]*?)<\/g>/g)].map(m => ({
    name:m[1], hidden:m[2].includes('data-rest="off"'), editOnly:m[2].includes('data-edit="only"'),
    pixels:Buffer.from(pre+'<g'+m[2].replace('display="none"', '')+'>'+m[3]+'</g></svg>')
  }));
}

async function build(config, dest) {
  const root=path.dirname(fs.realpathSync(config));
  const spec=JSON.parse(read(config)), [W,H]=spec.canvas;
  assert([W,H].every(v=>Number.isInteger(v)&&v>0&&v<=8192), 'Canvas dimensions');
  assert(/^[a-zA-Z][\w-]{0,47}$/.test(spec.id), 'Invalid id');
  const entries=spec.vectorFixture ? fixture(read(publicPath(root,spec.vectorFixture))) : spec.layers;
  assert(entries.length && new Set(entries.map(e=>e.name)).size===entries.length,'Missing or duplicate layers');
  fs.mkdirSync(dest);
  if(spec.vectorFixture) await sharp(publicPath(root,spec.vectorFixture)).png().toFile(path.join(dest,'VectorNeutral.png'));
  const binding = path.join(dest,'AutoRig');
  fs.mkdirSync(binding);
  if(spec.vectorFixture) fs.mkdirSync(path.join(dest,'layers'));
  const stack=[], comp=[];
  for(const row of entries){
    const {name, hidden=false, editOnly=false} = row;
    assert(typeof name==='string' && name.trim() && name!=='__proto__', 'Empty layer name');
    assert(!editOnly || hidden, 'Editable-only layers must be hidden at rest');
    const src=sharp(row.pixels || publicPath(root,row.file));
    const {data,info}=await src.ensureAlpha().toColourspace('srgb').raw().toBuffer({resolveWithObject:true});
    assert(info.width===W && info.height===H && info.channels===4, name+': expected registered RGBA at full size');
    if(spec.vectorFixture){
      assert(/^[a-zA-Z0-9_ -]+$/.test(name),'Invalid fixture layer name');
      await sharp(data,{raw:{width:W,height:H,channels:4}}).png().toFile(path.join(dest,'layers',name+'.png'));
    }
    let l=W,t=H,r=0,b=0;
    for(let y=0;y<H;y++)for(let x=0;x<W;x++)if(data[(y*W+x)*4+3]){
      l=Math.min(l,x);r=Math.max(r,x+1);t=Math.min(t,y);b=Math.max(b,y+1);
    }
    assert(r>l && b>t, name+' has no visible pixels');
    const cut=await sharp(data,{raw:{width:W,height:H,channels:4}}).extract({left:l,top:t,width:r-l,height:b-t}).raw().toBuffer();
    const imageData={width:r-l,height:b-t,data:new Uint8ClampedArray(cut)};
    const rig=spec.rig?.[name]||{parent:['neck','topwear'].includes(name)?'body':'auto',mesh:'dense',physics:'fixed'};
    stack.push({name,hidden,editOnly,rig,left:l,top:t,imageData});
    if(!hidden)comp.push({input:cut,raw:{width:r-l,height:b-t,channels:4},left:l,top:t});
  }
  if(spec.vectorFixture){
    const {vectorFixture,...project}=spec;
    project.layers=stack.map(({name,hidden,editOnly})=>({name,hidden,editOnly,file:'layers/'+name+'.png'}));
    json(path.join(dest,'character.json'),project);
  }
  const raster=await sharp({create:{width:W,height:H,channels:4,background:'#00000000'}}).composite(comp).raw().toBuffer();
  const merged={width:W,height:H,data:new Uint8ClampedArray(raster)};
  await sharp(raster,{raw:{width:W,height:H,channels:4}}).png().toFile(path.join(dest,'Reassembled.png'));
  for(const [folder,auto] of [[dest,false],[binding,true]]){
    const keep=stack.filter(r=>!auto||!r.editOnly);
    const parts={}, rig_plan={};
    const children=keep.map(({rig,editOnly,...layer}, i)=>{
      const {name,left,top,imageData}=layer;
      parts[name]={tag:name,xyxy:[left,top,left+imageData.width,top+imageData.height],depth_median:1-(i+1)/(keep.length+1)};
      rig_plan[name]=rig;
      return {...layer,hidden:auto?false:layer.hidden};
    });
    const out=path.join(folder,spec.id+'.psd');
    fs.writeFileSync(out,writePsdBuffer({width:W,height:H,children,imageData:merged}),{flag:'wx'});
    json(out+'.json',{frame_size:[W,H],parts,rig_plan,hidden_at_rest:keep.filter(x=>x.hidden).map(x=>x.name)});
    console.log(out,children.length);
  }
}
if(process.argv.length!==4)throw Error('node tools/assemble.cjs <character.json> <new-directory>');
build(process.argv[2],path.resolve(process.argv[3])).catch(err=>{console.error(err.message);process.exitCode=1});
