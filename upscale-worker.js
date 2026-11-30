/* Comic Shelf AI upscale worker.
   Model: realesr-animevideov3 (4x, SRVGGNetCompact) via onnxruntime-web.
   Tiles with overlap, streams each finished tile so the page can improve immediately.
   Main right-sizes the input so 4x output matches on-screen pixels. */
'use strict';
let session=null, backend='wasm', busy=false, cancelUp=null;
let tensorBuf=null;

self.onmessage=async ev=>{
  const m=ev.data||{};
  try{
    if(m.cmd==='init') await init(m);
    else if(m.cmd==='upscale') await runUpscale(m);
    else if(m.cmd==='cancel'){ cancelUp=m.id!=null?m.id:true; }
    else if(m.cmd==='ping') self.postMessage({cmd:'pong'});
  }catch(err){
    self.postMessage({cmd:'error', id:m.id, message:String(err&&err.message||err)});
  }
};

async function hasWebGPU(){
  try{
    if(!self.navigator||!self.navigator.gpu||typeof self.navigator.gpu.requestAdapter!=='function') return false;
    const p=self.navigator.gpu.requestAdapter();
    const ad=await Promise.race([p, new Promise(function(_,rej){ setTimeout(function(){ rej(new Error('adapter-timeout')); }, 2500); })]);
    return !!ad;
  }catch(e){ return false; }
}
function withTimeout(p, ms, label){
  let t; return Promise.race([p, new Promise(function(_,rej){ t=setTimeout(function(){ rej(new Error((label||'op')+' timed out')); }, ms); })]).finally(function(){ clearTimeout(t); });
}
async function probe(ort, sess){
  const n=16, data=new Float32Array(3*n*n);
  const tensor=new ort.Tensor('float32', data, [1,3,n,n]);
  const feeds={}; feeds[sess.inputNames[0]]=tensor;
  await sess.run(feeds);
}
async function init(m){
  if(session){ self.postMessage({cmd:'ready', backend}); return; }
  try{ importScripts(m.ortUrl); }
  catch(e){ throw new Error('download failed: '+(e&&e.message||e)); }
  const ort=self.ort;
  if(!ort) throw new Error('download failed: onnxruntime-web failed to load');
  ort.env.wasm.wasmPaths=m.wasmPaths;
  ort.env.wasm.numThreads=1;           // GitHub Pages has no COOP/COEP; SAB threads would fail
  ort.env.wasm.simd=true;
  ort.env.wasm.proxy=false;
  // Always include wasm (single-thread). WebGPU only if an adapter actually appears, and
  // never wait more than a few seconds on it — Safari can expose navigator.gpu in
  // standalone PWAs and then hang or reject on create.
  const tryEPs=[];
  if(m.preferWebGPU!==false && await hasWebGPU()) tryEPs.push('webgpu');
  tryEPs.push('wasm');
  let last=null;
  for(const ep of tryEPs){
    try{
      const opts={executionProviders:[ep], graphOptimizationLevel:'all'};
      const sess=await withTimeout(ort.InferenceSession.create(m.modelUrl, opts), ep==='webgpu'?8000:90000, ep+' init');
      await withTimeout(probe(ort, sess), 15000, 'probe');
      session=sess; backend=ep;
      self.postMessage({cmd:'ready', backend, inputs:session.inputNames, outputs:session.outputNames});
      return;
    }catch(e){ last=e; session=null; }
  }
  const why=String(last&&last.message||last||'ORT init failed');
  if(/fetch|network|404|not found|failed to load|download|Load failed|wasm/i.test(why)) throw new Error('download failed: '+why);
  throw last||new Error('ORT init failed');
}

function toNCHW(src, sw, sh, x0, y0, tw, th){
  const n=tw*th, need=3*n;
  if(!tensorBuf||tensorBuf.length<need) tensorBuf=new Float32Array(need);
  const r=tensorBuf;
  for(let y=0;y<th;y++){
    for(let x=0;x<tw;x++){
      const i=((y0+y)*sw+(x0+x))*4, o=y*tw+x;
      r[o]=src[i]/255; r[n+o]=src[i+1]/255; r[2*n+o]=src[i+2]/255;
    }
  }
  return new self.ort.Tensor('float32', r.length===need?r:r.subarray(0,need), [1,3,th,tw]);
}

function packTile(data, sw4, sh4, cropL, cropT, destW, destH, layout){
  const out=new Uint8ClampedArray(destW*destH*4);
  const n4=sw4*sh4;
  const at=(ix,iy,c)=>{
    ix=ix<0?0:ix>=sw4?sw4-1:ix; iy=iy<0?0:iy>=sh4?sh4-1:iy;
    if(layout==='nhwc') return data[(iy*sw4+ix)*3+c];
    return data[c*n4+iy*sw4+ix];
  };
  for(let y=0;y<destH;y++){
    for(let x=0;x<destW;x++){
      const r=at(cropL+x, cropT+y, 0), g=at(cropL+x, cropT+y, 1), b=at(cropL+x, cropT+y, 2);
      const d=(y*destW+x)*4;
      out[d]=Math.max(0,Math.min(255,Math.round(r*255)));
      out[d+1]=Math.max(0,Math.min(255,Math.round(g*255)));
      out[d+2]=Math.max(0,Math.min(255,Math.round(b*255)));
      out[d+3]=255;
    }
  }
  return out;
}

async function runUpscale(m){
  if(!session) throw new Error('worker not initialized');
  cancelUp=null;
  const t0=performance.now();
  const width=m.width|0, height=m.height|0;
  const src=new Uint8ClampedArray(m.rgba);
  const SCALE=4; // model scale; main already sized the input so 4x ≈ screen
  const outW=Math.max(1, Math.round(width*SCALE));
  const outH=Math.max(1, Math.round(height*SCALE));
  const TILE=Math.max(32, m.tile||160);
  const OV=Math.max(0, m.overlap||8);
  const tiles=[];
  for(let y=0;y<height;y+=TILE) for(let x=0;x<width;x+=TILE) tiles.push({x,y});
  if(m.visY0!=null||m.visY1!=null){
    const v0=m.visY0!=null?m.visY0:0, v1=m.visY1!=null?m.visY1:height;
    tiles.sort((a,b)=>{
      const aIn=a.y<v1 && a.y+TILE>v0, bIn=b.y<v1 && b.y+TILE>v0;
      if(aIn!==bIn) return aIn?-1:1;
      return (a.y-b.y)||(a.x-b.x);
    });
  }
  const total=tiles.length;
  let done=0, firstMs=0;
  const inName=session.inputNames[0];
  const outName=session.outputNames[0];
  let layout='nchw';
  for(const t of tiles){
    if(cancelUp===m.id||cancelUp===true){
      self.postMessage({cmd:'cancelled', id:m.id, frac:done/total, tiles:done, ms:performance.now()-t0, backend});
      return;
    }
    const x=t.x, y=t.y;
    const x0=Math.max(0, x-(x>0?OV:0));
    const y0=Math.max(0, y-(y>0?OV:0));
    const x1=Math.min(width, x+TILE+((x+TILE<width)?OV:0));
    const y1=Math.min(height, y+TILE+((y+TILE<height)?OV:0));
    const tw=x1-x0, th=y1-y0;
    const tensor=toNCHW(src,width,height,x0,y0,tw,th);
    const feeds={}; feeds[inName]=tensor;
    const results=await session.run(feeds);
    const outT=results[outName];
    const data=outT.data;
    const dims=outT.dims||[];
    let sw4, sh4;
    if(dims.length===4 && dims[1]===3){ layout='nchw'; sh4=dims[2]; sw4=dims[3]; }
    else if(dims.length===4 && dims[3]===3){ layout='nhwc'; sh4=dims[1]; sw4=dims[2]; }
    else { sh4=th*SCALE; sw4=tw*SCALE; layout='nchw'; }
    const destX=x*SCALE, destY=y*SCALE;
    const destW=Math.min(TILE, width-x)*SCALE;
    const destH=Math.min(TILE, height-y)*SCALE;
    const cropL=(x-x0)*SCALE, cropT=(y-y0)*SCALE;
    const packed=packTile(data, sw4, sh4, cropL, cropT, destW, destH, layout);
    done++;
    if(done===1) firstMs=performance.now()-t0;
    self.postMessage({cmd:'tile', id:m.id, x:destX, y:destY, width:destW, height:destH, rgba:packed.buffer, frac:done/total, firstMs, outW, outH}, [packed.buffer]);
  }
  self.postMessage({cmd:'done', id:m.id, width:outW, height:outH, tiles:total, firstMs, ms:performance.now()-t0, backend});
}
