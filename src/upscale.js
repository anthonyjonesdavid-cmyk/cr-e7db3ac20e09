/* ================= page sharpness: Off / Sharpen / AI upscale (cr-v78) ================= */
const Upscale=(()=>{
  const KEY='upscale';
  const FAIL_KEYS=['upscaleUnavailable','upscaleFail','upscaleError'];
  const MODES=['off','sharpen','ai'];
  const IDB_NAME='cr-upscale', IDB_VER=1, IDB_CAP=80*1024*1024;
  const MEM_MAX=8, MEM_PX=IS_IOS?8e6:24e6;  // one display-sized AI result on iPad; Inks/plain live in the shared budget
  const OUT_MAX=IS_IOS?8e6:12e6;
  const AI_BUDGET_MS=12000;
  const OVERLAP=8;
  const CACHE_VER='v2';

  let mode=store.get(KEY,'off');
  if(!MODES.includes(mode)) mode='off';
  try{ FAIL_KEYS.forEach(k=>{ if(store.get(k,null)!=null) store.set(k,null); }); }catch(e){}
  let fallback=false, worker=null, readyP=null, seq=0, running=false, initFailed=false;
  let userMsg='';
  const q=[];                       // pending {ent,opts,prio}
  const inflight=new Map();         // id -> job
  const mem=new Map();              // key -> {canvas,px,t}
  let memPx=0, workCount=0;
  const times={sharpenMs:0, aiMs:0, backend:null, lastWhy:null, peakJsHeap:0, firstMs:0, tiles:0, skipped:false, inW:0, inH:0, outW:0, outH:0};
  const holds=new WeakSet();
  let progHideT=0, runningPrio=0, visLeft=0, busyJob=null;

  function active(){ return mode==='sharpen'||(mode==='ai'); }
  function wantAI(){ return mode==='ai'&&!fallback; }
  function getMode(){ return mode; }
  function paused(){ return isTurning()||(typeof scrubPeek!=='undefined'&&scrubPeek)||(Inks&&Inks._drag); }

  function baseCanvas(ent){
    if(!ent) return null;
    if(mode==='ai'&&ent.ai&&ent.ai.width>0) return ent.ai;
    if(active()&&ent.sharp&&ent.sharp.width>0) return ent.sharp;
    return ent.canvas;
  }

  function cacheKey(ent, tgt){
    const c=ent&&ent.canvas; if(!c) return '';
    const id=(R.comic&&R.comic.id)||'x';
    const p=ent.page!=null?ent.page:'p';
    const tw=tgt&&tgt.w||0, th=tgt&&tgt.h||0;
    return id+'|'+p+'|'+c.width+'x'+c.height+'|t'+tw+'x'+th+'|'+CACHE_VER;
  }
  function tileSize(){
    if(times.backend==='webgpu') return IS_IOS?192:256;
    return IS_IOS?160:192;
  }
  function displayTarget(src, opts){
    const o=opts||{};
    const dpr=typeof DPR==='number'?DPR:Math.min(window.devicePixelRatio||1, 2);
    if(o.targetW>0){
      const w=Math.max(1,Math.round(o.targetW));
      const h=Math.max(1,Math.round(o.targetH||w*((src.height||1)/(src.width||1))));
      return {w,h,dpr};
    }
    if(o.cssW>0){
      const cssW=o.cssW, cssH=cssW*((src.height||1)/(src.width||1));
      return {w:Math.max(1,Math.round(cssW*dpr)), h:Math.max(1,Math.round(cssH*dpr)), dpr, cssW, cssH};
    }
    // Hook / no layout: keep the historical 2x output so existing tests still hold.
    return {w:Math.max(1,src.width*2), h:Math.max(1,src.height*2), dpr, implicit:true};
  }
  function capTarget(tgt){
    const px=tgt.w*tgt.h;
    if(px<=OUT_MAX) return tgt;
    const s=Math.sqrt(OUT_MAX/px);
    return Object.assign({}, tgt, {w:Math.max(1,Math.round(tgt.w*s)), h:Math.max(1,Math.round(tgt.h*s))});
  }
  function isAlreadySharp(src, tgt){
    if(!src||!tgt||tgt.implicit) return false;
    return src.width>=tgt.w*0.98 && src.height>=tgt.h*0.98;
  }
  function visSrcRange(ent, opts){
    const o=opts||{};
    if(o.visY0!=null||o.visY1!=null) return {y0:o.visY0||0, y1:o.visY1!=null?o.visY1:(ent.canvas&&ent.canvas.height||0)};
    const d=o.el; if(!d||!ent||!ent.canvas) return null;
    try{
      const r=d.getBoundingClientRect(), st=(document.getElementById('stage')||document.documentElement).getBoundingClientRect();
      const top=Math.max(r.top, st.top), bot=Math.min(r.bottom, st.bottom);
      if(bot<=top+2) return null;
      const y0=(top-r.top)/Math.max(1,r.height)*ent.canvas.height;
      const y1=(bot-r.top)/Math.max(1,r.height)*ent.canvas.height;
      return {y0,y1};
    }catch(e){ return null; }
  }

  function progEl(){ return document.getElementById('upProg'); }
  function setProg(frac, label){
    const el=progEl(); if(!el) return;
    clearTimeout(progHideT);
    const pct=Math.max(0,Math.min(100, Math.round((frac||0)*100)));
    const ring=el.querySelector('.upprog-fg');
    const txt=el.querySelector('.upprog-txt');
    el.hidden=false; el.classList.remove('sharp'); el.classList.add('on');
    el.setAttribute('aria-hidden','false');
    if(ring){
      const c=2*Math.PI*9;
      ring.style.strokeDasharray=c;
      ring.style.strokeDashoffset=String(c*(1-pct/100));
    }
    if(txt) txt.textContent=label||((pct||0)+'%');
    bumpWork(0);
  }
  function setProgSharp(){
    const el=progEl(); if(!el){ return; }
    clearTimeout(progHideT);
    el.hidden=false; el.classList.add('on','sharp');
    el.setAttribute('aria-hidden','false');
    const txt=el.querySelector('.upprog-txt'); if(txt) txt.textContent='Already sharp';
    const ring=el.querySelector('.upprog-fg');
    if(ring){ const c=2*Math.PI*9; ring.style.strokeDasharray=c; ring.style.strokeDashoffset='0'; }
    progHideT=setTimeout(hideProg, 1600);
  }
  function hideProg(){
    clearTimeout(progHideT);
    const el=progEl(); if(!el) return;
    el.classList.remove('on','sharp'); el.hidden=true; el.setAttribute('aria-hidden','true');
    const txt=el.querySelector('.upprog-txt'); if(txt) txt.textContent='';
  }

  function noteHeap(){
    try{ const m=performance.memory; if(m&&m.usedJSHeapSize>times.peakJsHeap) times.peakJsHeap=m.usedJSHeapSize; }catch(e){}
  }

  function setDot(on){
    const el=document.getElementById('upDot'); if(!el) return;
    if(on){ el.hidden=false; el.classList.add('on'); el.setAttribute('aria-hidden','false'); }
    else { el.hidden=true; el.classList.remove('on'); el.setAttribute('aria-hidden','true'); }
  }
  function bumpWork(d){ workCount=Math.max(0, workCount+d); setDot(workCount>0&&wantAI()); }

  /* ---- Sharpen: contrast-adaptive (CAS) via WebGL, CPU fallback ---- */
  let glC=null, gl=null, prog=null, buf=null, uTex=null, uPx=null, uAmt=null, aPos=null;

  const VS='attribute vec2 aPos; varying vec2 vUv; void main(){ vUv=vec2((aPos.x+1.0)*0.5, (aPos.y+1.0)*0.5); gl_Position=vec4(aPos,0.0,1.0); }';
  const FS=[
    'precision mediump float; varying vec2 vUv; uniform sampler2D uTex; uniform vec2 uPx; uniform float uAmt;',
    'void main(){',
    '  vec3 c=texture2D(uTex,vUv).rgb;',
    '  vec3 n=texture2D(uTex,vUv+vec2(0.0,-uPx.y)).rgb;',
    '  vec3 s=texture2D(uTex,vUv+vec2(0.0, uPx.y)).rgb;',
    '  vec3 e=texture2D(uTex,vUv+vec2( uPx.x,0.0)).rgb;',
    '  vec3 w=texture2D(uTex,vUv+vec2(-uPx.x,0.0)).rgb;',
    '  vec3 nw=texture2D(uTex,vUv+vec2(-uPx.x,-uPx.y)).rgb;',
    '  vec3 ne=texture2D(uTex,vUv+vec2( uPx.x,-uPx.y)).rgb;',
    '  vec3 sw=texture2D(uTex,vUv+vec2(-uPx.x, uPx.y)).rgb;',
    '  vec3 se=texture2D(uTex,vUv+vec2( uPx.x, uPx.y)).rgb;',
    '  vec3 mn=min(c,min(min(min(n,s),min(e,w)),min(min(nw,ne),min(sw,se))));',
    '  vec3 mx=max(c,max(max(max(n,s),max(e,w)),max(max(nw,ne),max(sw,se))));',
    '  vec3 amp=clamp(min(mn,1.0-mx)/(mx-mn+1e-4),0.0,1.0);',
    '  amp=sqrt(amp);',
    '  float k=uAmt; vec3 wt=vec3(1.0)+4.0*(amp*k);',
    '  vec3 sh=((n+s+e+w)*(amp*k)+c)/wt;',
    '  gl_FragColor=vec4(clamp(sh,0.0,1.0),1.0);',
    '}'
  ].join('\n');

  function compile(g,type,src){ const s=g.createShader(type); g.shaderSource(s,src); g.compileShader(s); if(!g.getShaderParameter(s,g.COMPILE_STATUS)){ g.deleteShader(s); return null; } return s; }
  function ensureGL(){
    if(gl&&!gl.isContextLost()&&prog) return gl;
    glC=document.createElement('canvas');
    const opts={premultipliedAlpha:false, preserveDrawingBuffer:true, alpha:false, antialias:false};
    gl=glC.getContext('webgl',opts)||glC.getContext('experimental-webgl',opts);
    if(!gl) return null;
    const vs=compile(gl,gl.VERTEX_SHADER,VS), fs=compile(gl,gl.FRAGMENT_SHADER,FS);
    if(!vs||!fs){ gl=null; return null; }
    prog=gl.createProgram(); gl.attachShader(prog,vs); gl.attachShader(prog,fs); gl.linkProgram(prog);
    if(!gl.getProgramParameter(prog,gl.LINK_STATUS)){ gl=null; prog=null; return null; }
    aPos=gl.getAttribLocation(prog,'aPos');
    uTex=gl.getUniformLocation(prog,'uTex'); uPx=gl.getUniformLocation(prog,'uPx'); uAmt=gl.getUniformLocation(prog,'uAmt');
    buf=gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER,buf);
    gl.bufferData(gl.ARRAY_BUFFER,new Float32Array([-1,-1, 1,-1, -1,1, 1,1]), gl.STATIC_DRAW);
    return gl;
  }

  function sharpenCPU(src){
    const w=src.width, h=src.height;
    const out=trackBitmap(document.createElement('canvas')); out.width=w; out.height=h;
    const sctx=src.getContext('2d',{willReadFrequently:true});
    const img=sctx.getImageData(0,0,w,h), d=img.data;
    const dst=ctx2d(out,{alpha:false}).createImageData(w,h), o=dst.data;
    const amt=1.15;
    const at=(x,y,c)=>{ x=x<0?0:x>=w?w-1:x; y=y<0?0:y>=h?h-1:y; return d[(y*w+x)*4+c]/255; };
    for(let y=0;y<h;y++) for(let x=0;x<w;x++){
      for(let c=0;c<3;c++){
        const C=at(x,y,c), n=at(x,y-1,c), s=at(x,y+1,c), e=at(x+1,y,c), ww=at(x-1,y,c);
        let mn=Math.min(C,n,s,e,ww), mx=Math.max(C,n,s,e,ww);
        const amp=Math.sqrt(Math.max(0, Math.min(mn,1-mx)/(mx-mn+1e-4)));
        const k=amt*amp, wt=1+4*k, sh=( (n+s+e+ww)*k + C )/wt;
        o[(y*w+x)*4+c]=Math.max(0,Math.min(255, Math.round(sh*255)));
      }
      o[(y*w+x)*4+3]=255;
    }
    out.getContext('2d',{alpha:false}).putImageData(dst,0,0);
    return out;
  }

  function sharpenGL(src){
    const g=ensureGL(); if(!g) return null;
    const w=src.width, h=src.height;
    if(w<2||h<2) return null;
    if(glC.width!==w||glC.height!==h){ glC.width=w; glC.height=h; }
    g.viewport(0,0,w,h);
    g.useProgram(prog);
    g.pixelStorei(g.UNPACK_FLIP_Y_WEBGL, true);
    const tex=g.createTexture();
    g.bindTexture(g.TEXTURE_2D, tex);
    g.texParameteri(g.TEXTURE_2D, g.TEXTURE_WRAP_S, g.CLAMP_TO_EDGE);
    g.texParameteri(g.TEXTURE_2D, g.TEXTURE_WRAP_T, g.CLAMP_TO_EDGE);
    g.texParameteri(g.TEXTURE_2D, g.TEXTURE_MIN_FILTER, g.LINEAR);
    g.texParameteri(g.TEXTURE_2D, g.TEXTURE_MAG_FILTER, g.LINEAR);
    try{ g.texImage2D(g.TEXTURE_2D,0,g.RGBA,g.RGBA,g.UNSIGNED_BYTE,src); }
    catch(e){ g.deleteTexture(tex); return null; }
    g.uniform1i(uTex,0); g.uniform2f(uPx,1/w,1/h); g.uniform1f(uAmt,1.15);
    g.bindBuffer(g.ARRAY_BUFFER, buf);
    g.enableVertexAttribArray(aPos); g.vertexAttribPointer(aPos,2,g.FLOAT,false,0,0);
    g.drawArrays(g.TRIANGLE_STRIP,0,4);
    g.deleteTexture(tex);
    const out=trackBitmap(document.createElement('canvas')); out.width=w; out.height=h;
    ctx2d(out,{alpha:false}).drawImage(glC,0,0);
    glC.width=1; glC.height=1;   // v84: don't keep a page-sized GL buffer alive between pages
    return out;
  }

  function aboveNative(ent){
    const c=ent&&ent.canvas; if(!c) return false;
    if(ent.native&&ent.native.w>0) return (c.width*c.height)>(ent.native.w*ent.native.h)*1.15;
    return true; // pdf.js already renders above 72dpi on retina; sharpen anyway when asked
  }

  function ensureSharp(ent){
    if(!ent||!ent.canvas||ent.canvas.width<2) return ent.canvas;
    if(!active()) return ent.canvas;
    if(!aboveNative(ent)) return ent.canvas;
    const key=ent.canvas.width+'x'+ent.canvas.height;
    if(ent.sharp&&ent.sharpKey===key&&ent.sharp.width>0) return ent.sharp;
    const t0=performance.now();
    let out=null;
    try{ out=sharpenGL(ent.canvas); }catch(e){ out=null; }
    if(!out) try{ out=sharpenCPU(ent.canvas); }catch(e){ out=null; }
    times.sharpenMs=Math.round((performance.now()-t0)*10)/10;
    if(!out) return ent.canvas;
    const old=ent.sharp; ent.sharp=out; ent.sharpKey=key; releaseCanvas(old);
    return out;
  }

  /* ---- IndexedDB result cache (separate from comic-reader v3) ---- */
  function idbOpen(){
    return new Promise((res,rej)=>{
      try{
        const r=indexedDB.open(IDB_NAME, IDB_VER);
        r.onupgradeneeded=()=>{ const db=r.result; if(!db.objectStoreNames.contains('pages')) db.createObjectStore('pages',{keyPath:'k'}); };
        r.onsuccess=()=>res(r.result); r.onerror=()=>rej(r.error);
      }catch(e){ rej(e); }
    });
  }
  async function idbGet(k){
    try{
      const db=await idbOpen();
      return await new Promise((res,rej)=>{
        const tx=db.transaction('pages','readonly');
        const rq=tx.objectStore('pages').get(k);
        rq.onsuccess=()=>res(rq.result||null); rq.onerror=()=>rej(rq.error);
      });
    }catch(e){ return null; }
  }
  async function idbTrim(db, extra){
    try{
      const recs=await new Promise((res,rej)=>{
        const tx=db.transaction('pages','readonly');
        const rq=tx.objectStore('pages').getAll();
        rq.onsuccess=()=>res(rq.result||[]); rq.onerror=()=>rej(rq.error);
      });
      let total=recs.reduce((s,r)=>s+(r.bytes||0),0)+extra;
      if(total<=IDB_CAP) return;
      recs.sort((a,b)=>(a.t||0)-(b.t||0));
      const drop=[];
      for(const r of recs){ if(total<=IDB_CAP) break; drop.push(r.k); total-=(r.bytes||0); }
      if(!drop.length) return;
      await new Promise((res,rej)=>{
        const tx=db.transaction('pages','readwrite');
        const st=tx.objectStore('pages');
        drop.forEach(k=>st.delete(k));
        tx.oncomplete=()=>res(); tx.onerror=()=>rej(tx.error);
      });
    }catch(e){}
  }
  async function idbPut(k, canvas){
    try{
      const blob=await new Promise(res=>{ try{ canvas.toBlob(b=>res(b),'image/png'); }catch(e){ res(null); } });
      if(!blob) return;
      const db=await idbOpen();
      await idbTrim(db, blob.size);
      await new Promise((res,rej)=>{
        const tx=db.transaction('pages','readwrite');
        tx.objectStore('pages').put({k, blob, w:canvas.width, h:canvas.height, bytes:blob.size, t:Date.now()});
        tx.oncomplete=()=>res(); tx.onerror=()=>rej(tx.error);
      });
    }catch(e){}
  }
  async function canvasFromRec(rec){
    if(!rec||!rec.blob) return null;
    try{
      const bmp=await createImageBitmap(rec.blob);
      const c=document.createElement('canvas'); c.width=bmp.width; c.height=bmp.height;
      c.getContext('2d',{alpha:false}).drawImage(bmp,0,0);
      if(bmp.close) bmp.close();
      return c;
    }catch(e){
      try{
        const url=URL.createObjectURL(rec.blob), img=new Image();
        await new Promise((res,rej)=>{ img.onload=res; img.onerror=rej; img.src=url; });
        const c=document.createElement('canvas'); c.width=img.naturalWidth; c.height=img.naturalHeight;
        c.getContext('2d',{alpha:false}).drawImage(img,0,0);
        URL.revokeObjectURL(url);
        return c;
      }catch(e2){ return null; }
    }
  }

  function memPut(k, canvas){
    if(!k||!canvas) return;
    const px=canvas.width*canvas.height;
    if(mem.has(k)){ const old=mem.get(k); memPx-=old.px; mem.delete(k); if(old.canvas!==canvas) releaseCanvas(old.canvas); }
    mem.set(k,{canvas, px, t:Date.now()}); memPx+=px;
    while((mem.size>MEM_MAX||memPx>MEM_PX)&&mem.size>1) trimMem();
  }
  // v84: drop the oldest AI result (released only if no page shows it and no cache entry holds it)
  function trimMem(){ if(!mem.size) return false;
    let key=null; for(const [k,v] of mem){ if(!v.canvas||!v.canvas.isConnected){ key=k; break; } }
    if(key==null){ if(mem.size<=1) return false; key=mem.keys().next().value; }
    const old=mem.get(key); mem.delete(key); memPx-=old.px; releaseCanvas(old.canvas); return true; }
  function memCanvases(){ return [...mem.values()].map(m=>m.canvas).filter(Boolean); }
  function memGet(k){ const e=mem.get(k); if(!e||!e.canvas||e.canvas.width<2) return null; mem.delete(k); mem.set(k,e); return e.canvas; }
  function holdsCanvas(c){ if(!c) return false; for(const m of mem.values()) if(m.canvas===c) return true; return false; }

  /* ---- Worker / ORT ---- */
  const ASSET_URLS=['vendor/ort/ort.webgpu.min.js','vendor/ort/ort-wasm-simd-threaded.jsep.mjs','vendor/ort/ort-wasm-simd-threaded.jsep.wasm','vendor/upscale/realesr-animevideov3.onnx','upscale-worker.js'];

  function ensureAssets(){
    ASSET_URLS.forEach(u=>fetch(u).catch(()=>{}));
  }

  function friendlyWhy(why){
    const s=String(why||'');
    if(/download failed|failed to fetch|network|404|not found|Load failed|timed out|ORT init timed out/i.test(s)) return 'Download failed, tap to retry';
    if(/memory|oom|out of memory/i.test(s)) return 'The upscaler ran out of memory, tap to retry';
    return 'Couldn’t start the upscaler, tap to retry';
  }
  function setNote(msg){
    userMsg=msg||'';
    document.querySelectorAll('.up-note').forEach(el=>{
      if(userMsg){ el.hidden=false; el.textContent=userMsg; el.setAttribute('aria-live','polite'); }
      else { el.hidden=true; el.textContent=''; }
    });
  }
  function resetWorker(){
    try{ if(worker) worker.terminate(); }catch(e){}
    worker=null; readyP=null; initFailed=false;
  }
  function giveUp(why){
    // Temporary — a mode toggle or a fresh launch always retries. Never write a permanent flag.
    fallback=true; initFailed=true; times.lastWhy=String(why||'fallback');
    const msg=friendlyWhy(why);
    if(mode==='ai'){ mode='sharpen'; store.set(KEY,'sharpen'); }
    setNote(msg);
    syncUI();
    try{ toast(msg); }catch(e){}
    bumpWork(-workCount); hideProg();
    try{ if(R.comic&&R.doc){ if(Fit.on) Fit.fillVisible(); else renderView(); } }catch(e){}
  }

  function startWorker(){
    if(readyP) return readyP;
    ensureAssets();
    setNote(userMsg); // keep any previous note until ready
    readyP=new Promise((res,rej)=>{
      try{
        const wurl=new URL('upscale-worker.js', location.href).href;
        worker=new Worker(wurl);
      }catch(e){ rej(e); return; }
      // First-time 21 MB wasm + model download can be slow; don't abort a good iPad mid-download.
      const t=setTimeout(()=>{ rej(new Error('download failed: ORT init timed out')); }, 120000);
      worker.onmessage=ev=>{
        const m=ev.data||{};
        if(m.cmd==='ready'){ clearTimeout(t); times.backend=m.backend||'wasm'; initFailed=false; setNote(''); res(worker); pumpQ(); return; }
        if(m.cmd==='progress'||m.cmd==='tile'){
          const job=inflight.get(m.id);
          if(m.cmd==='tile'&&job&&job.onTile) try{ job.onTile(m); }catch(e){}
          if(job&&job.prio===0) setProg(m.frac||0);
          return;
        }
        if(m.cmd==='done'||m.cmd==='error'||m.cmd==='cancelled'){
          const job=inflight.get(m.id); if(!job) return; inflight.delete(m.id);
          if(m.cmd==='error') job.reject(new Error(m.message||'upscale failed'));
          else job.resolve(m);
          running=false; runningPrio=0; bumpWork(-1);
          if(job.queued&&job.prio===0){ visLeft=Math.max(0,visLeft-1); if(!visLeft) hideProg(); }
          pumpQ();
        }
      };
      worker.onerror=e=>{ clearTimeout(t); rej(e.error||e.message||e); };
      const base=new URL('./', location.href).href;
      worker.postMessage({
        cmd:'init',
        ortUrl:new URL('vendor/ort/ort.webgpu.min.js', base).href,
        wasmPaths:new URL('vendor/ort/', base).href,
        modelUrl:new URL('vendor/upscale/realesr-animevideov3.onnx', base).href,
        preferWebGPU:true
      });
    }).catch(e=>{ readyP=null; try{ if(worker) worker.terminate(); }catch(x){} worker=null; throw e; });
    return readyP;
  }

  function prepAiSource(src, tgt){
    // Model is 4x. Feed a downscaled input so 4x output matches the on-screen
    // target, instead of running 4x on the full page and downsampling.
    const inW=Math.max(1, Math.round(tgt.w/4)), inH=Math.max(1, Math.round(tgt.h/4));
    const s=Math.min(1, inW/src.width, inH/src.height);
    const w=Math.max(1,Math.round(src.width*s)), h=Math.max(1,Math.round(src.height*s));
    if(w>=src.width && h>=src.height) return src;
    const c=document.createElement('canvas'); c.width=w; c.height=h;
    const x=ctx2d(c,{alpha:false});
    x.imageSmoothingEnabled=true; if('imageSmoothingQuality' in x) x.imageSmoothingQuality='high';
    x.drawImage(src,0,0,w,h);
    return c;
  }

  function seedWorkCanvas(src, tgt){
    const c=trackBitmap(document.createElement('canvas')); c.width=tgt.w; c.height=tgt.h;
    const x=ctx2d(c,{alpha:false});
    x.imageSmoothingEnabled=true; if('imageSmoothingQuality' in x) x.imageSmoothingQuality='high';
    x.drawImage(src,0,0,c.width,c.height);
    return c;
  }

  function blitTile(c, msg){
    if(!c||!msg||!msg.rgba) return;
    const w=msg.width|0, h=msg.height|0; if(w<1||h<1) return;
    try{
      const img=new ImageData(new Uint8ClampedArray(msg.rgba), w, h);
      c.getContext('2d',{alpha:false}).putImageData(img, msg.x|0, msg.y|0);
    }catch(e){}
  }

  function dropInksForAI(ent){
    const cs=[]; if(ent.inks){ cs.push(ent.inks); ent.inks=null; ent.inksKey=null; }
    if(ent.inksPrev&&!ent.inksPrevBusy){ cs.push(...Object.values(ent.inksPrev)); ent.inksPrev=null; ent.inksPrevKey=null; }
    if(ent.sharp&&!ent.sharp.isConnected){ cs.push(ent.sharp); ent.sharp=null; ent.sharpKey=null; }
    cs.forEach(releaseCanvas);
  }

  function sendUpscale(src, opts){
    const o=opts||{};
    const tgt=capTarget(displayTarget(src, o));
    const feed=prepAiSource(src, tgt);
    const vis=o.visY0!=null||o.visY1!=null?{visY0:Math.round((o.visY0||0)*(feed.height/src.height)), visY1:Math.round((o.visY1!=null?o.visY1:src.height)*(feed.height/src.height))}:null;
    return startWorker().then(()=>new Promise((res,rej)=>{
      const w=feed.width, h=feed.height;
      let img;
      try{ img=feed.getContext('2d',{willReadFrequently:true}).getImageData(0,0,w,h); }
      catch(e){ if(feed!==src) freeCanvas(feed); rej(e); return; }
      if(feed!==src) freeCanvas(feed);
      const id=++seq;
      const job={id, resolve:res, reject:rej, onTile:o.onTile, prio:o.prio||0, queued:!!o.queued, firstMs:0, tiles:0, page:o.page, ent:o.ent};
      inflight.set(id, job);
      running=true; runningPrio=job.prio; bumpWork(1);
      if(job.prio===0) setProg(0,'1%');
      const msg={cmd:'upscale', id, width:w, height:h, rgba:img.data.buffer, tile:tileSize(), overlap:OVERLAP, outScale:4};
      if(vis){ msg.visY0=vis.visY0; msg.visY1=vis.visY1; }
      worker.postMessage(msg, [img.data.buffer]);
    }));
  }

  function markSkip(ent, k){
    ent.aiSkip=true; ent.aiDone=true; times.skipped=true; times.aiMs=0; times.tiles=0; times.firstMs=0;
    if(k) try{ /* no bitmap to cache */ }catch(e){}
    return null;
  }

  async function runEnt(ent, opts){
    if(!wantAI()||!ent||!ent.canvas) return null;
    const o=opts||{};
    const tgt=capTarget(displayTarget(ent.canvas, o));
    const k=cacheKey(ent, tgt);
    if(isAlreadySharp(ent.canvas, tgt)){
      markSkip(ent, k);
      if(o.prio===0) setProgSharp();
      return null;
    }
    const hit=memGet(k);
    if(hit){ ent.ai=hit; ent.aiSkip=false; ent.aiDone=true; return hit; }
    const rec=await idbGet(k);
    if(rec){ const c=await canvasFromRec(rec); if(c){ memPut(k,c); ent.ai=c; ent.aiSkip=false; ent.aiDone=true; return c; } }
    if(paused()) return null;
    const work=seedWorkCanvas((ent.sharp&&ent.sharp.width)?ent.sharp:ent.canvas, tgt);
    ent.ai=work; ent.aiSkip=false; ent.aiDone=false;
    const t0=performance.now();
    let first=0, nTiles=0;
    const vis=visSrcRange(ent, o);
    try{
      const msg=await sendUpscale(ent.canvas, {
        cssW:o.cssW, targetW:tgt.w, targetH:tgt.h, prio:o.prio||0, queued:o.queued!==false, page:o.page, ent,
        visY0:vis&&vis.y0, visY1:vis&&vis.y1,
        onTile:m=>{
          nTiles++;
          if(m.firstMs&&!first) first=m.firstMs;
          blitTile(work, m);
          if(o.onTile && !paused()) try{ o.onTile(ent, m); }catch(e){}
        }
      });
      if(msg&&msg.cmd==='cancelled'){
        if(ent.ai===work){ ent.ai=null; } ent.aiDone=false; releaseCanvas(work);
        return null;
      }
      const ms=performance.now()-t0;
      times.aiMs=Math.round((msg&&msg.ms||ms)*10)/10;
      times.firstMs=Math.round((msg&&msg.firstMs||first||0)*10)/10;
      times.tiles=msg&&msg.tiles||nTiles;
      times.backend=msg&&msg.backend||times.backend;
      times.inW=Math.round(tgt.w/4); times.inH=Math.round(tgt.h/4);
      times.outW=work.width; times.outH=work.height;
      times.skipped=false;
      noteHeap();
      dropInksForAI(ent);
      ent.aiDone=true;
      memPut(k, work);
      idbPut(k, work);
      return work;
    }catch(e){
      const why=String(e&&e.message||e);
      times.lastWhy=why;
      // A single page failing (OOM, a dropped tile) is not "this device can't run AI".
      if(!times.backend) giveUp(why);
      return ent.ai&&ent.ai.width?ent.ai:null;
    }
  }

  function enqueue(ent, opts){
    if(!wantAI()||!ent||!ent.canvas) return;
    const o=opts||{};
    const tgt=capTarget(displayTarget(ent.canvas, o));
    if(isAlreadySharp(ent.canvas, tgt)){
      markSkip(ent);
      if((o.prio||0)===0) setProgSharp();
      if(o.onReady) try{ o.onReady(ent); }catch(e){}
      return;
    }
    if(ent.aiDone&&ent.ai&&ent.ai.width>=tgt.w*0.98) { if(o.onReady) try{ o.onReady(ent); }catch(e){} return; }
    const k=cacheKey(ent, tgt);
    const cached=memGet(k);
    if(cached){ ent.ai=cached; ent.aiDone=true; ent.aiSkip=false; if(o.onReady) try{ o.onReady(ent); }catch(e){} return; }
    if(q.some(j=>j.ent===ent)) { if(o.onReady){ const j=q.find(x=>x.ent===ent); if(j){ const prev=j.opts.onReady; j.opts.onReady=(e)=>{ try{prev&&prev(e);}catch(er){} try{o.onReady(e);}catch(er){} }; j.opts=Object.assign({}, j.opts, o, {onReady:j.opts.onReady}); if(o.prio!=null&&o.prio<j.prio){ if(o.prio===0&&j.prio>0) visLeft++; j.prio=o.prio; j.opts.prio=o.prio; q.sort((a,b)=>a.prio-b.prio); } } } return; }
    if(busyJob&&busyJob.ent===ent){ if(o.onReady){ const prev=busyJob.opts.onReady; busyJob.opts.onReady=(e)=>{ try{prev&&prev(e);}catch(er){} try{o.onReady(e);}catch(er){} }; } return; }
    const prio=o.prio!=null?o.prio:0;
    if(prio===0) visLeft++;
    q.push({ent, opts:o, prio});
    q.sort((a,b)=>a.prio-b.prio);
    // opportunistic IDB hit without blocking paint
    idbGet(k).then(rec=>canvasFromRec(rec)).then(c=>{
      if(!c||(ent.aiDone&&ent.ai&&ent.ai.width>=tgt.w*0.98)) return;
      memPut(k,c); ent.ai=c; ent.aiDone=true; ent.aiSkip=false; dropInksForAI(ent);
      const i=q.findIndex(j=>j.ent===ent); if(i>=0){ const job=q.splice(i,1)[0]; if(job.prio===0) visLeft=Math.max(0,visLeft-1); if(job.opts.onReady) try{ job.opts.onReady(ent); }catch(e){} }
    }).catch(()=>{});
    pumpQ();
  }

  function pumpQ(){
    if(running||!wantAI()) return;
    if(paused()){ setTimeout(pumpQ, 90); return; }
    while(q.length){
      const top=q[0], tgt=capTarget(displayTarget(top.ent.canvas||{width:1,height:1}, top.opts));
      if(!top.ent.canvas||top.ent.canvas.width<2||top.ent.aiSkip||(top.ent.aiDone&&top.ent.ai&&top.ent.ai.width>=tgt.w*0.98)) q.shift();
      else break;
    }
    // Prefetch only after the visible page has been processed.
    if(q.length&&q[0].prio>0&&(visLeft>0||runningPrio===0&&q.some(j=>j.prio===0))){
      if(q.some(j=>j.prio===0)) { /* wait for visible jobs to be pulled first — already sorted */ }
    }
    const visible=q.find(j=>j.prio===0);
    const job=visible||((visLeft<=0)?q[0]:null);
    if(!job) return;
    const ix=q.indexOf(job); if(ix>=0) q.splice(ix,1);
    busyJob=job;
    startWorker().then(()=>runEnt(job.ent, job.opts)).then(c=>{
      busyJob=null;
      if(job.opts.onReady) try{ job.opts.onReady(job.ent); }catch(e){}
      pumpQ();
    }).catch(e=>{
      busyJob=null;
      if(!times.backend) giveUp(e&&e.message||e);
      else { times.lastWhy=String(e&&e.message||e); pumpQ(); }
    });
  }
  /* v84: upscale work follows the screen. Queued jobs for pages outside `keep` are dropped and a running one is cancelled
     (it leaves no half result); jobs for pages on screen move to the front. The progress ring only tracks on-screen pages. */
  function retarget(keep, vis){
    if(!keep) return;
    for(let i=q.length-1;i>=0;i--){ const j=q[i], pg=j.opts&&j.opts.page;
      if(pg!=null&&!keep.has(+pg)){ q.splice(i,1); if(j.prio===0) visLeft=Math.max(0,visLeft-1); continue; }
      const want=(vis&&pg!=null&&vis.has(+pg))?0:1;
      if(want!==j.prio){ if(want===0) visLeft++; else visLeft=Math.max(0,visLeft-1); j.prio=want; j.opts.prio=want; } }
    q.sort((a,b)=>a.prio-b.prio);
    inflight.forEach((job,id)=>{ if(job.page!=null&&!keep.has(+job.page)&&!job.cancelSent){ job.cancelSent=true; try{ worker&&worker.postMessage({cmd:'cancel', id}); }catch(e){} } });
    if(!visLeft&&!q.some(j=>j.prio===0)&&!(running&&runningPrio===0)) hideProg();
  }
  function isPending(ent){ return !!(ent&&((busyJob&&busyJob.ent===ent)||q.some(j=>j.ent===ent))); }
  function debugQueue(){ const cur=(typeof Fit!=='undefined'&&Fit.on)?Fit.window():null; const order=cur?cur.els.map(d=>+d.dataset.p):[];
    const visIdx=cur&&cur.vis.length?order.indexOf(+cur.vis[0].dataset.p):0, visEnd=cur&&cur.vis.length?order.indexOf(+cur.vis[cur.vis.length-1].dataset.p):0;
    const dist=p=>{ const i=order.indexOf(+p); return i<0?99:(i<visIdx?visIdx-i:i>visEnd?i-visEnd:0); };
    const jobs=q.map(j=>({page:j.opts.page, prio:j.prio, d:dist(j.opts.page), state:'queued'}));
    if(busyJob&&!(busyJob.ent&&busyJob.ent.aiDone)){ let cancelling=false; inflight.forEach(x=>{ if(x.ent===busyJob.ent&&x.cancelSent) cancelling=true; }); if(!cancelling) jobs.push({page:busyJob.opts.page, prio:busyJob.prio, d:dist(busyJob.opts.page), state:'running'}); }
    const el=progEl(); return {jobs, visLeft, ring:!!(el&&!el.hidden)}; }

  function set(next, meta){
    next=String(next||'off');
    if(!MODES.includes(next)) next='off';
    if(next==='ai'&&fallback){
      // A toggle (or a fresh launch) always retries — never permanently latch "unavailable".
      fallback=false; initFailed=false; setNote('');
      if(!times.backend) resetWorker();
    }
    const prev=mode; mode=next; store.set(KEY, next);
    syncUI();
    if(next==='ai'){ ensureAssets(); startWorker().catch(e=>giveUp(e&&e.message||e)); }
    else hideProg();
    if(prev!==next){
      try{
        if(typeof dropInksCache==='function') dropInksCache();
        if(R.comic&&R.doc){ if(Fit.on){ if(R.viewEl) R.viewEl.querySelectorAll('.pg').forEach(d=>{ delete d.dataset.w; delete d.dataset.h; }); Fit.fillVisible(); } else renderView(); }
        // Prefetch of neighbors waits until the visible page has been handled (pumpQ).
      }catch(e){}
    }
  }

  function prefetchAI(){
    if(!wantAI()||!R.comic||!R.doc||paused()) return;
    const vis=new Set();
    try{
      if(Fit.on){ (Fit.list?Fit.list():[]).slice(0,4).forEach(p=>vis.add(p)); }
      else {
        const add=vi=>{ const v=R.views[vi]; if(!v) return; (typeof visualPages==='function'?visualPages(v):v).forEach(p=>{ if(p!=null) vis.add(p); }); };
        add(R.vi); add(R.vi+1); add(R.vi+2); add(R.vi+3);
      }
    }catch(e){}
    // enqueue happens via warmEnt/fillPage once pages are rendered
  }

  function forceFallback(why){ giveUp(why||'forced'); }

  function processCanvas(src, opts){
    // test hook: sharpen + AI on an arbitrary canvas. opts.cssW / opts.targetW set the screen target.
    const o=opts||{};
    const ent={canvas:src, page:'test'};
    const t0=performance.now();
    const sharp=sharpenGL(src)||sharpenCPU(src);
    const sharpMs=Math.round((performance.now()-t0)*10)/10;
    times.sharpenMs=sharpMs;
    const tgt=capTarget(displayTarget(src, o));
    if(isAlreadySharp(src, tgt)){
      times.skipped=true; times.aiMs=0; times.tiles=0; times.firstMs=0;
      times.outW=src.width; times.outH=src.height;
      setProgSharp();
      return Promise.resolve({sharp, sharpMs, ai:src, aiMs:0, backend:times.backend, srcW:src.width, srcH:src.height, aiW:src.width, aiH:src.height, skipped:true, alreadySharp:true, tiles:0, firstMs:0, inW:src.width, inH:src.height});
    }
    const work=seedWorkCanvas(sharp||src, tgt);
    let first=0, nTiles=0, tFirst=0;
    const tAi=performance.now();
    return startWorker().then(()=>sendUpscale(src, {
      cssW:o.cssW, targetW:tgt.w, targetH:tgt.h, prio:0,
      onTile:m=>{ nTiles++; if(!first){ first=m.firstMs|| (performance.now()-tAi); tFirst=performance.now()-tAi; } blitTile(work, m); }
    })).then(msg=>{
      times.aiMs=Math.round((msg.ms|| (performance.now()-tAi))*10)/10;
      times.firstMs=Math.round((msg.firstMs||first||tFirst||0)*10)/10;
      times.tiles=msg.tiles||nTiles;
      times.backend=msg.backend||times.backend;
      times.skipped=false;
      times.inW=Math.round(tgt.w/4); times.inH=Math.round(tgt.h/4);
      times.outW=work.width; times.outH=work.height;
      noteHeap();
      hideProg();
      return {sharp, sharpMs, ai:work, aiMs:times.aiMs, backend:times.backend, srcW:src.width, srcH:src.height, aiW:work.width, aiH:work.height, skipped:false, tiles:times.tiles, firstMs:times.firstMs, inW:times.inW, inH:times.inH};
    });
  }

  // paint helper used by fillPage
  function paint(d,ent,w,h,align,half,fade){
    const cssW=half?w*2:w;
    // v85: never stall the first paint on a Sharpen or Inks bake — show the plain page (with a cheap Inks preview) and upgrade when ready.
    const hasAI=mode==='ai'&&ent.ai&&ent.ai.width;
    const ready=!hasAI&&typeof Inks!=='undefined'&&Inks.want()&&typeof inksReady==='function'&&inksReady(ent,cssW);
    const near=!Fit.on||(Fit.inNear&&Fit.inNear(d));
    if(near&&active() && !hasAI && (ready||(ent.sharp&&ent.sharp.width))) ensureSharp(ent);
    const src=hasAI?{canvas:ent.ai}:ready?{canvas:ent.inks}:{canvas:baseCanvas(ent)};
    // v84: the new bitmap is complete before it goes on screen; the old one stays until then and is released once it's off.
    // A bitmap that isn't on screen yet is shown as is (no copy), so AI tiles that land later show up live.
    const c=half?halfCopy(src,half):(src.canvas&&d.contains(src.canvas)?src.canvas:((src.canvas&&src.canvas.isConnected)?copyOf(src):adoptCanvas(src)));
    if(hasAI||ready) c.classList.add('inks-baked'); else if(Inks.want()) c.classList.add('inks-approx');
    placeCanvas(c,w,h,align);
    const heavy=Fit.on&&(Math.abs(Fit.vy)>0.15||(typeof livePx==='function'&&livePx()>CANVAS_BUDGET*0.7));
    if(fade&&!heavy){
      const olds=[...d.querySelectorAll('canvas:not(.tile):not(.inks-a):not(.inks-b)')].filter(x=>x!==c);
      c.classList.add('up-in'); d.prepend(c);
      requestAnimationFrame(()=>requestAnimationFrame(()=>c.classList.add('on')));
      const done=()=>{ if(done._o) return; done._o=1; olds.forEach(o=>{ if(o.parentNode===d) o.remove(); releaseCanvas(o); }); c.classList.remove('up-in','on'); if(typeof reapBitmaps==='function') reapBitmaps(); };
      c.addEventListener('transitionend',done,{once:true});
      setTimeout(done,420);
    }else{
      const olds=[...d.querySelectorAll('canvas:not(.tile):not(.inks-a):not(.inks-b),.phn')].filter(x=>x!==c);
      d.prepend(c); olds.forEach(x=>x.remove()); olds.forEach(x=>{ if(x.tagName==='CANVAS') releaseCanvas(x); });
      if(typeof reapBitmaps==='function') reapBitmaps();
    }
    if(!hasAI&&Inks.want()&&!isTurning()){
      requestAnimationFrame(()=>Inks.prepareAnchors());
      if(!ready && (!Fit.on || Fit.inNear(d))) Inks.ensure(ent,cssW,{el:d,prio:0,onReady:()=>{ if(d.isConnected&&String(d.dataset.p)===String(ent.page!=null?ent.page:d.dataset.p)) Inks.swapPage(d,ent,cssW); }});
    }
    if(near&&wantAI()&&!d.dataset.interim&&ent&&ent.canvas) upgrade(d,ent,w,h,align,half);
    if(near&&active()&&!ready&&!(ent.sharp&&ent.sharp.width)) requestAnimationFrame(()=>{ try{ if(active()&&(!Fit.on||Fit.inNear(d))) ensureSharp(ent); }catch(e){} });
    return c;
  }
  function onScreen(d){ try{ const st=document.getElementById('stage'); if(!st||!st.classList.contains('fitw')) return true; const r=d.getBoundingClientRect(), s=st.getBoundingClientRect(); return r.bottom>s.top&&r.top<s.bottom; }catch(e){ return true; } }
  // queue the AI upgrade of a page that's showing its plain (or sharpened) bitmap; it swaps in when ready
  function upgrade(d,ent,w,h,align,half){
    if(!wantAI()||!ent||!ent.canvas||ent.aiSkip) return;
    if(ent.aiDone&&ent.ai&&ent.ai.width) return;   // already showing the upscaled page
    const cssW=half?w*2:w, page=String(d.dataset.p);
    let painted=false;
    enqueue(ent,{page:+page, cssW, prio:onScreen(d)?0:1, el:d, onTile:()=>{
      if(!d.isConnected||String(d.dataset.p)!==page||isTurning()||!ent.ai) return;
      if(!painted){ painted=true; paint(d,ent,w,h,align,half,true); }
      // later tiles blit into the same bitmap, which is on screen as is (Inks: rebaked when the run is done)
    }, onReady:()=>{
      if(!d.isConnected||String(d.dataset.p)!==page||isTurning()) return;
      if(ent.aiSkip||!ent.ai||!ent.ai.width) return;
      if(!painted||Inks.want()||!ent.ai.isConnected) paint(d,ent,w,h,align,half,true);
    }});
  }

  /* ---- iOS-style sliding segmented control (••• menu + Settings) ---- */
  const SEG_MODES=[['off','Off'],['sharpen','Sharpen'],['ai','AI']];
  const SEG_N=3, SEG_SNAP_MS=300;
  const segs=new Set();
  const segStat={dragging:false, handlerMax:0, lastHandler:0, longTasks:0, live:null, pillX:0, pending:null, commits:0};
  let segDragCount=0, commitGen=0;

  function segBusy(){ return segDragCount>0; }

  function menuHTML(opts){
    const o=opts||{};
    const m=mode;
    const lab=o.label===false?'':`<div class="up-lab">Page sharpness</div>`;
    const id=o.id?` id="${o.id}"`:'';
    const btns=SEG_MODES.map(([v,l])=>`<button type="button" role="radio" data-up="${v}" aria-checked="${m===v?'true':'false'}" class="${m===v?'on':''}" aria-label="${v==='ai'?'AI upscale':l}">${l}</button>`).join('');
    const note=userMsg?`<button type="button" class="up-note" data-up-retry="1">${userMsg.replace(/</g,'&lt;')}</button>`:`<button type="button" class="up-note" data-up-retry="1" hidden></button>`;
    return `${lab}<div class="upseg"${id} role="radiogroup" aria-label="Page sharpness" data-mode="${m}"><span class="upseg-pill" aria-hidden="true"></span>${btns}</div>${note}`;
  }

  function slotW(root){
    const st=getComputedStyle(root);
    const pad=parseFloat(st.paddingLeft)||0;
    const inner=Math.max(0, root.clientWidth-pad- (parseFloat(st.paddingRight)||pad));
    return {w:inner/SEG_N, pad, inner};
  }
  function xForIndex(root,i){ return slotW(root).w*(i<0?0:i>SEG_N-1?SEG_N-1:i); }
  function xForFinger(root,clientX){
    const r=root.getBoundingClientRect(), {w,pad}=slotW(root);
    return Math.max(0, Math.min((SEG_N-1)*w, clientX-r.left-pad-w/2));
  }
  function nearestIdxFromX(root,clientX){
    const r=root.getBoundingClientRect(), {w,pad}=slotW(root);
    if(w<=0) return 0;
    const x=clientX-r.left-pad;
    return Math.max(0, Math.min(SEG_N-1, Math.round((x-w/2)/w)));
  }
  function modeIndex(v){ const i=SEG_MODES.findIndex(([k])=>k===v); return i<0?0:i; }

  function paintLabels(root, idx){
    root.querySelectorAll('[data-up]').forEach((b,i)=>{
      const on=i===idx;
      b.classList.toggle('on',on);
      b.setAttribute('aria-checked',on?'true':'false');
    });
    const v=SEG_MODES[idx][0];
    root.dataset.mode=v;
    return v;
  }

  function applyPill(root, x, animate){
    const pill=root.querySelector('.upseg-pill'); if(!pill) return;
    const {w}=slotW(root);
    if(w>0 && Math.abs((+pill.dataset.w||0)-w)>0.5){ pill.style.width=w+'px'; pill.dataset.w=String(w); }
    root.classList.toggle('snapping', !!animate);
    pill.style.transform='translate3d('+x+'px,0,0)';
    pill.dataset.x=String(x);
    segStat.pillX=x;
  }

  function placeSeg(root, idx, animate){
    idx=Math.max(0, Math.min(SEG_N-1, idx|0));
    paintLabels(root, idx);
    applyPill(root, xForIndex(root, idx), animate);
  }

  function layoutSeg(root){
    if(!root||!root.isConnected) return;
    const idx=modeIndex(root.dataset.mode||mode);
    placeSeg(root, idx, false);
  }

  function commitAfterSnap(v){
    const gen=++commitGen;
    const go=()=>{ if(gen!==commitGen) return; segStat.pending=null; segStat.commits++; set(v); };
    const wait=()=>{
      if(gen!==commitGen) return;
      // run after the snap so model load / re-bake can't hitch the animation
      if(typeof requestAnimationFrame==='function'){
        requestAnimationFrame(()=>requestAnimationFrame(go));
      } else setTimeout(go, 0);
    };
    segStat.pending=v;
    setTimeout(wait, SEG_SNAP_MS);
  }

  function bindSeg(root){
    if(!root) return null;
    if(root._upBound){ layoutSeg(root); return root; }
    root._upBound=true;
    segs.add(root);
    layoutSeg(root);
    if(typeof ResizeObserver==='function'){
      const ro=new ResizeObserver(()=>{ if(!root.classList.contains('dragging')) layoutSeg(root); });
      ro.observe(root);
      root._upRO=ro;
    }

    let dragging=false, ptr=null, startX=0, startT=0, liveX=0, raf=0, fromIdx=0;

    const tick=()=>{
      raf=0;
      if(!dragging) return;
      applyPill(root, xForFinger(root, liveX), false);
      const i=nearestIdxFromX(root, liveX);
      root.querySelectorAll('[data-up]').forEach((b,k)=>b.classList.toggle('on',k===i));
      segStat.live=SEG_MODES[i][0];
    };

    const onDown=e=>{
      if(e.pointerType==='mouse' && e.button!==0) return;
      e.preventDefault(); e.stopPropagation();
      dragging=true; segDragCount++; segStat.dragging=true; segStat.live=root.dataset.mode||mode;
      ptr=e.pointerId; startX=liveX=e.clientX; startT=performance.now();
      fromIdx=modeIndex(root.dataset.mode||mode);
      commitGen++;                   // cancel a pending commit if they grabbed it again
      root.classList.add('dragging'); root.classList.remove('snapping');
      try{ root.setPointerCapture(e.pointerId); }catch(_){}
    };
    const onMove=e=>{
      const t0=performance.now();
      if(!dragging||e.pointerId!==ptr) return;
      e.preventDefault(); e.stopPropagation();
      liveX=e.clientX;
      if(!raf) raf=requestAnimationFrame(tick);
      const dt=performance.now()-t0;
      segStat.lastHandler=dt;
      if(dt>segStat.handlerMax) segStat.handlerMax=dt;
    };
    const onEnd=e=>{
      if(!dragging||(e&&e.pointerId!==ptr)) return;
      if(e){ e.preventDefault(); e.stopPropagation(); }
      dragging=false; segDragCount=Math.max(0,segDragCount-1); segStat.dragging=segDragCount>0;
      if(raf){ cancelAnimationFrame(raf); raf=0; }
      root.classList.remove('dragging');
      const x=e&&e.clientX!=null?e.clientX:liveX;
      const moved=Math.abs(x-startX);
      const dt=performance.now()-startT;
      let idx;
      if(moved<10 && dt<400){
        const t=e&&e.target&&e.target.closest&&e.target.closest('[data-up]');
        const btns=[...root.querySelectorAll('[data-up]')];
        idx=t?btns.indexOf(t):nearestIdxFromX(root,x);
        if(idx<0) idx=fromIdx;
      } else {
        idx=nearestIdxFromX(root,x);
      }
      const v=SEG_MODES[idx][0];
      placeSeg(root, idx, true);
      segStat.live=v;
      commitAfterSnap(v);
      try{ if(ptr!=null) root.releasePointerCapture(ptr); }catch(_){}
      ptr=null;
    };

    root.addEventListener('pointerdown', onDown);
    root.addEventListener('pointermove', onMove);
    root.addEventListener('pointerup', onEnd);
    root.addEventListener('pointercancel', onEnd);
    root.addEventListener('lostpointercapture', ev=>{ if(dragging&&ev.pointerId===ptr) onEnd(ev); });
    // don't let a click after a drag fall through to menu / Settings handlers
    root.addEventListener('click', e=>{ e.preventDefault(); e.stopPropagation(); });
    requestAnimationFrame(()=>layoutSeg(root));
    const host=root.parentNode;
    if(host&&!host._upNoteBound){
      host._upNoteBound=true;
      host.addEventListener('click',e=>{
        const n=e.target.closest('[data-up-retry]');
        if(!n||n.hidden) return;
        e.preventDefault(); e.stopPropagation();
        set('ai');
      });
    }
    setNote(userMsg);
    return root;
  }

  function syncSegs(animate){
    const idx=modeIndex(mode);
    segs.forEach(root=>{
      if(!root.isConnected){ segs.delete(root); return; }
      placeSeg(root, idx, !!animate);
    });
  }

  function syncUI(){
    const m=fallback&&mode==='ai'?'sharpen':mode;
    document.querySelectorAll('[data-up]').forEach(b=>{
      const on=b.getAttribute('data-up')===m;
      b.classList.toggle('on',on); b.setAttribute('aria-checked',on?'true':'false');
    });
    document.querySelectorAll('.upseg').forEach(root=>{
      root.dataset.mode=m;
      if(!root.classList.contains('dragging')) placeSeg(root, modeIndex(m), false);
    });
  }

  return {mode:getMode, getMode, active, wantAI, set, ensureSharp, baseCanvas, enqueue, paint, paused, prefetchAI, ensureAssets, forceFallback, retry:()=>set('ai'), processCanvas, times, userMsg:()=>userMsg, cacheKey, holds:holdsCanvas, memCanvases, trimMem, retarget, isPending, upgrade, debugQueue, menuHTML, bindSeg, layoutSeg, placeSeg, segBusy, segStat, syncUI, fallback:()=>fallback, KEY, MODEL:'realesr-animevideov3', displayTarget, isAlreadySharp, hideProg};
})();
