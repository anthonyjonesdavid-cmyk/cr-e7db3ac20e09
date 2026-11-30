/* Comic Shelf AI upscale worker.
   Model: realesr-animevideov3 (4x, SRVGGNetCompact) via onnxruntime-web.
   Tiles with overlap, then downsamples 4x output to a 2x canvas. */
'use strict';
let session=null, backend='wasm', busy=false;

self.onmessage=async ev=>{
  const m=ev.data||{};
  try{
    if(m.cmd==='init') await init(m);
    else if(m.cmd==='upscale') await runUpscale(m);
    else if(m.cmd==='ping') self.postMessage({cmd:'pong'});
  }catch(err){
    self.postMessage({cmd:'error', id:m.id, message:String(err&&err.message||err)});
  }
};

async function init(m){
  if(session){ self.postMessage({cmd:'ready', backend}); return; }
  importScripts(m.ortUrl);
  const ort=self.ort;
  if(!ort) throw new Error('onnxruntime-web failed to load');
  ort.env.wasm.wasmPaths=m.wasmPaths;
  ort.env.wasm.numThreads=1;           // GitHub Pages has no COOP/COEP; SAB threads would fail
  ort.env.wasm.simd=true;
  ort.env.wasm.proxy=false;
  const tryEPs=[];
  if(m.preferWebGPU!==false && self.navigator&&self.navigator.gpu) tryEPs.push('webgpu');
  tryEPs.push('wasm');
  let last=null;
  for(const ep of tryEPs){
    try{
      session=await ort.InferenceSession.create(m.modelUrl,{executionProviders:[ep], graphOptimizationLevel:'all'});
      backend=ep;
      self.postMessage({cmd:'ready', backend, inputs:session.inputNames, outputs:session.outputNames});
      return;
    }catch(e){ last=e; session=null; }
  }
  throw last||new Error('ORT init failed');
}

function toNCHW(src, sw, sh, x0, y0, tw, th){
  const n=tw*th, r=new Float32Array(3*n);
  for(let y=0;y<th;y++){
    for(let x=0;x<tw;x++){
      const i=((y0+y)*sw+(x0+x))*4, o=y*tw+x;
      r[o]=src[i]/255; r[n+o]=src[i+1]/255; r[2*n+o]=src[i+2]/255;
    }
  }
  return new self.ort.Tensor('float32', r, [1,3,th,tw]);
}

function blitDown2(data, sw4, sh4, out, ow, oh, cropL, cropT, destX, destY, destW, destH, layout){
  // data is 4x output. layout 'nchw' or 'nhwc'. 2x dest pixel (x,y) averages a 2x2 in 4x space.
  const n4=sw4*sh4;
  const at=(ix,iy,c)=>{
    ix=ix<0?0:ix>=sw4?sw4-1:ix; iy=iy<0?0:iy>=sh4?sh4-1:iy;
    if(layout==='nhwc') return data[(iy*sw4+ix)*3+c];
    return data[c*n4+iy*sw4+ix];
  };
  for(let y=0;y<destH;y++){
    for(let x=0;x<destW;x++){
      const sx=(cropL+x)*2, sy=(cropT+y)*2;
      let r=0,g=0,b=0;
      for(let dy=0;dy<2;dy++) for(let dx=0;dx<2;dx++){
        r+=at(sx+dx,sy+dy,0); g+=at(sx+dx,sy+dy,1); b+=at(sx+dx,sy+dy,2);
      }
      const d=((destY+y)*ow+(destX+x))*4;
      out[d]=Math.round(r/4*255);
      out[d+1]=Math.round(g/4*255);
      out[d+2]=Math.round(b/4*255);
      out[d+3]=255;
    }
  }
}

async function runUpscale(m){
  if(!session) throw new Error('worker not initialized');
  const t0=performance.now();
  const width=m.width|0, height=m.height|0;
  const src=new Uint8ClampedArray(m.rgba);
  const outScale=m.outScale||2;
  const outW=Math.max(1, Math.round(width*outScale));
  const outH=Math.max(1, Math.round(height*outScale));
  const out=new Uint8ClampedArray(outW*outH*4);
  const TILE=Math.max(32, m.tile||128);
  const OV=Math.max(0, m.overlap||8);
  const xs=[], ys=[];
  for(let x=0;x<width;x+=TILE) xs.push(x);
  for(let y=0;y<height;y+=TILE) ys.push(y);
  const total=xs.length*ys.length;
  let done=0;
  const inName=session.inputNames[0];
  const outName=session.outputNames[0];
  let layout='nchw';
  for(const y of ys){
    for(const x of xs){
      const x0=Math.max(0, x-(x>0?OV:0));
      const y0=Math.max(0, y-(y>0?OV:0));
      const x1=Math.min(width, x+TILE+((x+TILE<width)?OV:0));
      const y1=Math.min(height, y+TILE+((y+TILE<height)?OV:0));
      const tw=x1-x0, th=y1-y0;
      const tensor=toNCHW(src,width,height,x0,y0,tw,th);
      const feeds={}; feeds[inName]=tensor;
      const results=await session.run(feeds);
      const t=results[outName];
      const data=t.data;
      const dims=t.dims||[];
      // 4x: expect [1,3,th*4,tw*4] or [1,th*4,tw*4,3]
      let sw4, sh4;
      if(dims.length===4 && dims[1]===3){ layout='nchw'; sh4=dims[2]; sw4=dims[3]; }
      else if(dims.length===4 && dims[3]===3){ layout='nhwc'; sh4=dims[1]; sw4=dims[2]; }
      else { sh4=th*4; sw4=tw*4; layout='nchw'; }
      // 2x coordinates of this tile's unique (non-overlap) region
      const cropL=(x-x0)*2, cropT=(y-y0)*2;
      const destX=x*2, destY=y*2;
      const destW=Math.min(TILE, width-x)*2;
      const destH=Math.min(TILE, height-y)*2;
      // if outScale is not 2, blit into a temp 2x tile then scale (handled below if needed)
      if(outScale===2){
        blitDown2(data, sw4, sh4, out, outW, outH, cropL, cropT, destX, destY, destW, destH, layout);
      } else {
        const tw2=tw*2, th2=th*2;
        const tmp=new Uint8ClampedArray(tw2*th2*4);
        blitDown2(data, sw4, sh4, tmp, tw2, th2, 0, 0, 0, 0, tw2, th2, layout);
        // nearest-neighbor scale of unique region into dest
        const uW=Math.round(Math.min(TILE, width-x)*outScale);
        const uH=Math.round(Math.min(TILE, height-y)*outScale);
        const sx0=cropL, sy0=cropT;
        const dx0=Math.round(x*outScale), dy0=Math.round(y*outScale);
        for(let yy=0;yy<uH;yy++){
          const sy=Math.min(th2-1, sy0+Math.floor(yy*2/outScale));
          for(let xx=0;xx<uW;xx++){
            const sx=Math.min(tw2-1, sx0+Math.floor(xx*2/outScale));
            const s=((sy*tw2+sx)*4), d=((dy0+yy)*outW+(dx0+xx))*4;
            out[d]=tmp[s]; out[d+1]=tmp[s+1]; out[d+2]=tmp[s+2]; out[d+3]=255;
          }
        }
      }
      done++;
      self.postMessage({cmd:'progress', id:m.id, frac:done/total});
    }
  }
  self.postMessage({cmd:'done', id:m.id, width:outW, height:outH, rgba:out.buffer, ms:performance.now()-t0, backend}, [out.buffer]);
}
