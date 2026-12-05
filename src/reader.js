/* ================= Reader ================= */
const readerEl=$('#reader'), stage=$('#stage'), zoomer=$('#zoomer');
const R={ comic:null, doc:null, n:0, views:[], vh:[], vi:0, spread:false, fold:false, half:false, lastHalf:null, rtl:false, aspects:[], viewEl:null, thumbs:new Map(), gen:0, uiT:0 };
const Z={s:1,tx:0,ty:0};
let flip=null, animating=false, anim=null, drag=null, pinch=null, scrubbing=false, flipBusy=false, goWait=false;
function isTurning(){ return !!(flip||animating||flipBusy); }

/* ---- bitmap LRU (pixel budget; evicted canvases are zeroed to release memory on iPad) ---- */
const cache=new Map(); let cachePx=0;
const pinned=new Set();   // v76: visible + neighbour spread keys stay in cache so a turn never evicts the next pages
/* v84: one budget for every page bitmap: cache layers (base, sharpen, Inks, AI, Inks anchors), on-screen copies and AI results.
   A canvas is only zeroed (released) once nothing shows or owns it. Before v84 the LRU counted base bitmaps only and zeroed
   evicted ones even while they were on screen (scroll mode adopts cache bitmaps straight into the page), so pages went white. */
const CANVAS_BUDGET=IS_IOS? 44e6 : 90e6;   // pixels (~4 bytes each): ~170 MB on iPad
function entCanvases(e){ const a=[]; if(!e) return a; if(e.canvas) a.push(e.canvas); if(e.inks) a.push(e.inks); if(e.sharp) a.push(e.sharp); if(e.ai) a.push(e.ai); if(e.inksPrev) for(const k in e.inksPrev) if(e.inksPrev[k]) a.push(e.inksPrev[k]); return a; }
function canvasOwned(c){ for(const e of cache.values()) if(e.canvas===c||e.inks===c||(e.inksPrev&&Object.values(e.inksPrev).includes(c))) return true; return false; }
function releaseCanvas(c,force){ if(!c||!(c.width||c.height)) return false; if(c.isConnected) return false; if(!force&&canvasOwned(c)) return false; freeCanvas(c); return true; }
function releaseTree(root){ if(root) root.querySelectorAll('canvas').forEach(c=>{ if(!c.isConnected) releaseCanvas(c); }); }
function liveCanvases(){ const s=new Set(); cache.forEach(e=>entCanvases(e).forEach(c=>s.add(c))); zoomer.querySelectorAll('canvas').forEach(c=>s.add(c)); return s; }
function livePx(){ let n=0; liveCanvases().forEach(c=>{ n+=c.width*c.height; }); return n; }
function dropSpareInks(keepEnt){ cache.forEach(e=>{ if(e!==keepEnt) stripEnhanced(e); }); }
function ensureRoom(needPx){ dropSpareInks(null); reapBitmaps();
  if(livePx()+(needPx||0)<=CANVAS_BUDGET) return;
  memTrim(true);
  if(livePx()+(needPx||0)<=CANVAS_BUDGET) return;
  if(typeof Fit!=='undefined'&&Fit.on&&Fit.shed) Fit.shed(Math.max(0,CANVAS_BUDGET-(needPx||0))); }
function canvasMem(){ const s=liveCanvases(); let px=0; s.forEach(c=>{ px+=c.width*c.height; }); return {bytes:px*4, px, n:s.size, budget:CANVAS_BUDGET*4, cache:cache.size}; }
/* bring all page bitmaps under the budget: unused AI results, then pages that aren't on screen (oldest first), then
   intermediate layers of on-screen pages (the sharpen layer under a baked Inks layer), then (scroll mode) off-screen pages' bitmaps */
let trimming=false, trimAgain=false;
function pageCur(){ return (typeof Fit!=='undefined'&&Fit.on)?Fit.cur:((R.comic&&R.comic.page)||0); }
function entryDist(e){ return Math.abs((e&&e.page!=null?e.page:0)-pageCur()); }
function dropAnchors(e){ if(!e||!e.inksPrev||e.inksPrevBusy) return; const cs=Object.values(e.inksPrev); e.inksPrev=null; e.inksPrevKey=null; cs.forEach(releaseCanvas); }
function memTrim(hard){ if(trimming){ trimAgain=true; return; } trimming=true; try{
  // Always drop detached leftovers first — they are invisible to livePx() if they left the cache, but WebKit still holds them.
  cache.forEach(dropAnchors); reapBitmaps();
  const lim=hard?CANVAS_BUDGET*0.6:CANVAS_BUDGET; let px=livePx(); if(px<=lim) return;
  // Evict the farthest non-visible pages first (not just the oldest cache insert).
  const far=[...cache].filter(([k])=>!pinned.has(k)).sort((a,b)=>entryDist(b[1])-entryDist(a[1]));
  for(const [k,e] of far){ if(px<=lim) break; cache.delete(k); cachePx-=e.px; freeEntry(e); px=livePx(); }
  const nearP=new Set();
  if(typeof Fit!=='undefined'&&Fit.on&&Fit._win&&Fit._win.near) Fit._win.near.forEach(d=>nearP.add((d.dataset.cid||'')+'|'+d.dataset.p));
  for(const e of cache.values()){ if(px<=lim) break;
    if(nearP.size&&e.page!=null&&nearP.has((e.cid||'')+'|'+e.page)) continue;
    stripEnhanced(e); px=livePx(); }
  if(px>lim&&Fit.on) Fit.shed(lim);
} finally{ trimming=false; if(trimAgain){ trimAgain=false; if(!hard) memTrim(true); } } }   // v76: visible + neighbour spread keys stay in cache so a turn never evicts the next pages
function cacheGet(k){ const e=cache.get(k); if(e){ cache.delete(k); cache.set(k,e); } return e; }
// the entry must already be out of the cache: each layer is released unless it's still on screen or held elsewhere
function freeEntry(e){ if(!e) return; const cs=entCanvases(e); e.inks=null; e.inksKey=null; e.inksPrev=null; e.inksPrevKey=null; e.sharp=null; e.sharpKey=null; e.ai=null; e.gone=true; cs.forEach(c=>releaseCanvas(c,!c.isConnected)); }
// drop an entry's enhanced layers (Inks bake, anchors) but keep the plain page
function stripEnhanced(e,evenShown){ if(!e) return; const cs=[];
  if(e.inks&&(evenShown||!e.inks.isConnected)){ cs.push(e.inks); e.inks=null; e.inksKey=null; }
  if(e.inksPrev&&!e.inksPrevBusy){ cs.push(...Object.values(e.inksPrev)); e.inksPrev=null; e.inksPrevKey=null; }
  if(e.sharp&&(evenShown||!e.sharp.isConnected)){ cs.push(e.sharp); e.sharp=null; e.sharpKey=null; }
  if(e.ai&&(evenShown||!e.ai.isConnected)&&e.aiDone){ cs.push(e.ai); e.ai=null; }
  cs.forEach(releaseCanvas); }
function cachePut(k,e){ if(cache.has(k)){ freeEntry(e); return cache.get(k); } cache.set(k,e); cachePx+=e.px;
  while(cachePx>CACHE_BUDGET&&cache.size>1){ let evicted=false;
    for(const [ok,oe] of cache){ if(ok===k||pinned.has(ok)) continue; cache.delete(ok); cachePx-=oe.px; freeEntry(oe); evicted=true; break; }
    if(!evicted) break; }
  const had=pinned.has(k); pinned.add(k); try{ memTrim(); } finally{ if(!had) pinned.delete(k); } return e; }
function cacheAny(i,cid){ const pre=(cid||(R.comic&&R.comic.id)||'x')+'|'+i+'|'; let best=null; for(const [k,e] of cache) if(k.startsWith(pre)&&(!best||e.px>best.px)) best=e; return best; }
function cacheClear(){ const all=[...cache.values()]; cache.clear(); cachePx=0; all.forEach(freeEntry); }

/* ---- priority job queue: one pdf.js render at a time, nearest pages first ---- */
const jobs=new Map(); let running=0;
function enqueue(key,kind,page,prio,run){ let j=jobs.get(key); if(j){ if(prio<j.prio) j.prio=prio; return j.promise; }
  j={key,kind,page,prio,run,started:false}; j.promise=new Promise((res,rej)=>{j.resolve=res;j.reject=rej}); j.promise.catch(()=>{}); jobs.set(key,j); pump(); return j.promise; }
let pumpT=0;
function pump(){ if(running>=1) return; let best=null; for(const j of jobs.values()) if(!j.started&&(!best||j.prio<best.prio)) best=j; if(!best) return;
  // v76: no new pdf.js / thumb / Inks work during a turn — neighbours are pre-rendered. Already-started jobs may finish.
  if(isTurning()){ clearTimeout(pumpT); pumpT=setTimeout(pump,90); return; }
  best.started=true; running++; const gen=R.gen;
  Promise.resolve().then(best.run).then(v=>{ if(gen!==R.gen){ if(v&&v.canvas){ for(const [k,e] of cache) if(e===v){ cache.delete(k); cachePx-=e.px; } freeEntry(v); } throw {stale:true}; } best.resolve(v); },e=>best.reject(e))
    .catch(e=>best.reject(e)).finally(()=>{ jobs.delete(best.key); running--; pump(); }); }
function dropJobs(pred){ for(const [k,j] of jobs) if(!j.started&&pred(j)){ jobs.delete(k); j.reject({stale:true}); } }

const keyFor=(i,w,h,cid)=>`${cid||(R.comic&&R.comic.id)||'x'}|${i}|${Math.round(w*DPR)}x${Math.round(h*DPR)}`;
const currentBook=()=>({comic:R.comic,doc:R.doc,n:R.n,aspects:R.aspects,seq:R.seq,skip:R.skip});
function bookOf(cid){ if(typeof Fit!=='undefined'&&Fit.bookOf){ const b=Fit.bookOf(cid); if(b) return b; } return currentBook(); }
let aspectT=0;
function noteAspect(i,a,book){ const aspects=book&&book.aspects||R.aspects, comic=book&&book.comic||R.comic; const old=aspects[i]; aspects[i]=a; if(book&&comic&&R.comic&&comic.id!==R.comic.id) return;
  /* still update R.aspects (same array when this is the open issue) */ if(i>0&&!R.comic.pageAspect&&a>0.3&&a<1.15){ R.comic.pageAspect=a; /* persisted with the next position save: no extra DB write mid-gesture */ if(R.spread){ clearTimeout(aspectT); aspectT=setTimeout(()=>{ if(!flip&&!drag&&Z.s<=1.01) renderView(); },30); return; } }
  if(Fit.on&&Fit.wantSingle()&&((old||0)>SPREAD_AR)!==(a>SPREAD_AR)){ clearTimeout(aspectT); aspectT=setTimeout(()=>{ if(Fit.on) Fit.relayout(); },30); return; }
  if(R.spread) return;   // spread geometry doesn't depend on individual page shapes
  if(R.half&&old&&(old>WIDE)!==(a>WIDE)&&i>0){ clearTimeout(aspectT); aspectT=setTimeout(()=>{ if(!flip&&!drag&&Z.s<=1.01) relayout(true); },30); return; } if(old&&Math.abs(old-a)/a>0.03&&R.viewEl&&pagesOf(R.views[R.vi]).includes(i)){ clearTimeout(aspectT); aspectT=setTimeout(()=>{ if(!flip&&!drag&&Z.s<=1.01) renderView(); },30); } }
function requestPage(i,w,h,prio,book){ book=book||currentBook(); const cid=book.comic&&book.comic.id, key=keyFor(i,w,h,cid), e=cacheGet(key); if(e) return Promise.resolve(e); const doc=book.doc, n=book.n!=null?book.n:R.n;
  if(i===n) return enqueue(key,'page',i,prio,async()=>{ const c=trackBitmap(await drawEndCard(w,h)); return cachePut(key,{canvas:c,px:c.width*c.height,page:i,cid}); });
  return enqueue(key,'page',i,prio,async()=>{ if(window.__crSlow) await new Promise(r=>setTimeout(r,window.__crSlow)); const page=await doc.getPage(i+1); const vp=page.getViewport({scale:1}); noteAspect(i,vp.width/vp.height,book);
    try{ ensureRoom(Math.round(w*DPR)*Math.round(h*DPR)); }catch(e){}
    const c=trackBitmap(await renderToCanvas(page,w,h,DPR,BASE_MAX_PX)); page.cleanup();
    if(Fit.on&&!fitWants(i,cid,key)){ freeCanvas(c); throw {stale:true}; }
    return cachePut(key,{canvas:c,px:c.width*c.height,page:i,cid,native:{w:vp.width,h:vp.height}}); }); }
function fitWants(i,cid,key){ if(!Fit.on||!Fit._win||!Fit._win.keep) return true;
  for(const d of Fit._win.keep){ if(+d.dataset.p===i&&(!cid||d.dataset.cid===cid||!d.dataset.cid)) return true; if(key&&Fit.keyOf(d)===key) return true; }
  return false; }

/* ---- v32 diagnostics: pixel size of the largest image embedded in a page (scan resolution), vs the page's size on screen ---- */
async function pageSourceRes(i){ const doc=R.doc; if(!doc) return null; const pg=await doc.getPage(i+1), vp=pg.getViewport({scale:1}), ops=await pg.getOperatorList(); let best=null;
  const P=pdfjsLib.OPS; for(let k=0;k<ops.fnArray.length;k++){ const f=ops.fnArray[k]; if(f!==P.paintImageXObject&&f!==P.paintInlineImageXObject&&f!==P.paintImageMaskXObject) continue; const a=ops.argsArray[k];
    let w=a[1],h=a[2]; if(!(w>0)){ const o=typeof a[0]==='string'?await new Promise(r=>{ try{ pg.objs.get(a[0],r); }catch(e){ r(null); } }):a[0]; w=o&&o.width; h=o&&o.height; }
    if(w>0&&(!best||w*h>best.w*best.h)) best={w,h}; }
  pg.cleanup(); return best?{...best,ptW:vp.width,ptH:vp.height}:null; }
/* ---- views: single pages, or spreads with the cover alone ---- */
// half mode (fold comics in portrait): each wide sheet becomes two views, its halves in reading order (RTL: right half first);
// the wide cover sheet shows only its cover half (from the cover-crop detection); narrow sheets stay whole. R.vh[k] = 'L' | 'R' | null
const WIDE=1.15, SPREAD_AR=1.2;
/* ---- two-page spreads (v29): wide pages are known up front (page shapes read once per comic, remembered as c.ars) ---- */
async function scanAspects(doc,c){ const n=doc.numPages; if(Array.isArray(c.ars)&&c.ars.length===n){ c.ars.forEach((a,i)=>{ if(a>0) R.aspects[i]=a; }); return; } if(n>800) return;
  const a=[]; for(let i=0;i<n;i++){ const pg=await doc.getPage(i+1), vp=pg.getViewport({scale:1}); a.push(+(vp.width/vp.height).toFixed(4)); if(R.doc!==doc) return; }
  a.forEach((x,i)=>R.aspects[i]=x); c.ars=a; }
const isSpreadView=k=>{ const v=R.views[k]; return !!v&&v.length===1&&v[0]<R.n&&!R.half&&!R.fold&&(R.aspects[v[0]]||0)>SPREAD_AR; };
const canRot=()=>isSpreadView(R.vi)&&!isLandscape();
const rotOn=()=>R.rot===R.vi&&R.rot!=null&&canRot();   // in-view 90° rotation of the current spread (web apps can't force device orientation)
const frameWH=()=>{ const W=stage.clientWidth,H=stage.clientHeight; return rotOn()?[H,W]:[W,H]; };
function setRot(on){ cancelFlipNow(); if(P.on){ P.on=false; P.key=null; panelUI(false); } R.rot=on?R.vi:null; renderView(); }
// skipped blank pages (black + nearly white): the reader works on R.seq (visible page indices); R.ord maps page -> position in it
// Page-turn still never skips page 0 (the cover slot). Width (lead) also skips a run of blank pages at the start of the issue.
function skipSet(c,n,{lead=false}={}){ const on=c&&(c.skipBlack??store.get('skipBlack',true));
  const blanks=new Set(on?[...(c.blackPages||[]),...(c.whitePages||[])].filter(p=>p>=0&&p<n):[]);
  const sk=new Set(); for(let i=1;i<n;i++) if(blanks.has(i)) sk.add(i);
  if(lead){ for(let i=0;i<n;i++){ if(blanks.has(i)) sk.add(i); else break; } }
  if(n>0&&sk.size>=n) sk.delete(n-1);
  return sk; }
function applySeq(c,n,{lead=false}={}){ const sk=skipSet(c,n,{lead}), seq=[], ord=new Map();
  for(let i=0;i<n;i++) if(!sk.has(i)){ ord.set(i,seq.length); seq.push(i); } return {skip:sk,seq,ord}; }
// Classify blank pages at the start of an issue (page 0 was historically never scanned) so Width can skip them immediately.
async function classifyLeading(doc,c,n){ if(!doc||!c||!(c.skipBlack??store.get('skipBlack',true))) return;
  const knownB=new Set(c.blackPages||[]), knownW=new Set(c.whitePages||[]); const addB=[], addW=[];
  for(let i=0;i<n-1;i++){ if(knownB.has(i)||knownW.has(i)) continue;
    const page=await doc.getPage(i+1);
    try{ const s=await pageBlackStats(page); if(s.black){ addB.push(i); knownB.add(i); } else if(s.white){ addW.push(i); knownW.add(i); } else break; }
    finally{ page.cleanup(); } }
  if(!addB.length&&!addW.length) return;
  c.blackPages=[...new Set([...(c.blackPages||[]),...addB])].sort((a,b)=>a-b);
  c.whitePages=[...new Set([...(c.whitePages||[]),...addW])].sort((a,b)=>a-b);
  dbPut(c).catch(()=>{}); }
function setSeq(){ const {skip,seq,ord}=applySeq(R.comic,R.n,{lead:typeof Fit!=='undefined'&&Fit.on}); R.skip=skip; R.seq=seq; R.ord=ord; }
const ordOf=p=>R.ord.has(p)?R.ord.get(p):R.seq.length-1;
function buildViews(){ const v=[], vh=[]; setSeq(); const S=R.seq;
  // 2-up: a wide two-page spread (w/h > SPREAD_AR) is one view on its own, full screen; it never pairs with a neighbour
  if(R.spread){ const isW=i=>(R.aspects[i]||0)>SPREAD_AR; v.push(isW(S[0])?[S[0]]:[null,S[0]]);
    for(let j=1;j<S.length;){ if(isW(S[j])){ v.push([S[j]]); j++; } else if(j+1<S.length&&!isW(S[j+1])){ v.push([S[j],S[j+1]]); j+=2; } else { v.push([S[j],null]); j++; } } }
  else if(R.half){ const ord=R.rtl?['R','L']:['L','R'], side=(R.comic.coverCrop&&R.comic.coverCrop.side)||'';
    for(const i of S){ const wide=(R.aspects[i]||0)>WIDE;
      if(i===0&&wide&&(side==='right'||side==='left')){ v.push([0]); vh.push(side==='right'?'R':'L'); }
      else if(wide) ord.forEach(h=>{ v.push([i]); vh.push(h); });
      else { v.push([i]); vh.push(null); } } }
  else for(const i of S) v.push([i]);
  // end of comic: one more "page" (index R.n) = next issue card, or an End page. Spreads: on the right of the last page, or after the last spread
  const E=R.n, real=S.map(i=>R.aspects[i]); R.next=nextIssue(R.comic); R.endBtn=null; R.saleHits=null;
  R.aspects[E]=(R.fold&&!R.half)?Math.max(...real,1.3):R.half?Math.min(...real.map(a=>a>WIDE?a/2:a)):(R.comic.pageAspect||Math.min(...real)||0.66);
  v.push([E]); if(R.half) vh.push(null);   // end card is its own page: no blank slot beside or after it
  R.views=v; R.vh=R.half?vh:[]; }
const halfOf=k=>R.half?(R.vh[k]||null):null;
const pagesOf=v=>v?v.filter(x=>x!=null):[];
function viewOfPage(p,h){ let q=p>=R.n?R.n:(R.seq.find(i=>i>=p)??R.seq[R.seq.length-1]);   // skipped page -> next visible page
  let first=-1; for(let k=0;k<R.views.length;k++){ if(R.views[k].includes(q)){ if(first<0) first=k; if(!R.half||!h||R.vh[k]===h) return k; } else if(first>=0) break; }
  return first>=0?first:0; }
const visualPages=v=>v.length===1?v:(R.rtl?[v[1],v[0]]:[v[0],v[1]]);   // [left slot, right slot]
function aspectOf(v,h){ let a=0; pagesOf(v).forEach(p=>{ a=Math.max(a,R.aspects[p]||0); }); a=a||R.comic.aspect||0.66; return h?a/2:a; }
function geom(v,h){ const [W,H]=frameWH(), ar=v.length===2?spreadAR():aspectOf(v,h===undefined?halfOf(R.views.indexOf(v)):h);
  if(v.length===2){ const sw=Math.floor(Math.min(W/2,H*ar)), sh=Math.floor(sw/ar), x0=Math.round((W-2*sw)/2), y0=Math.round((H-sh)/2); return [{x:x0,y:y0,w:sw,h:sh},{x:x0+sw,y:y0,w:sw,h:sh}]; }
  const sw=Math.floor(Math.min(W,H*ar)), sh=Math.floor(sw/ar); return [{x:Math.round((W-sw)/2),y:Math.round((H-sh)/2),w:sw,h:sh}]; }
// one page box for every 2-up spread (the comic's interior page shape, learned once from the first interior page and remembered):
// per-spread boxes made neighbouring spreads differ in size, so the page drawn during a turn was a different render from the settled page -> blank flash
const spreadAR=()=>R.comic.pageAspect||R.comic.aspect||0.66;
const isLandscape=()=>stage.clientWidth>stage.clientHeight*1.05;
const wantSpread=()=>isLandscape()&&stage.clientWidth>=560&&!store.get('singleLandscape',false)&&R.n>1&&!R.fold;
const wantHalf=()=>R.fold&&!isLandscape()&&(R.comic.foldPortrait||'half')==='half';   // fold comics in portrait: one half at a time   // fold-in-middle comics: one wide page at a time

/* ---- page elements ---- */
function placeCanvas(cv,w,h,align){ const ar=cv.width/cv.height; let cw=w,ch=w/ar; if(ch>h){ ch=h; cw=h*ar; }
  cv.style.width=cw+'px'; cv.style.height=ch+'px'; cv.style.top=((h-ch)/2)+'px'; cv.style.left=(align==='r'?w-cw:align==='l'?0:(w-cw)/2)+'px'; }
function bmpOf(ent){ return ent.canvas||ent; }
function halfCopy(ent,half){ const src=bmpOf(ent), sw=src.width, sh=src.height, hw=Math.ceil(sw/2); if(!(sw*sh)) throw new Error('released bitmap'); const c=document.createElement('canvas'); c.width=hw; c.height=sh;
  ctx2d(c,{alpha:false}).drawImage(src,half==='R'?sw-hw:0,0,hw,sh,0,0,hw,sh); return trackBitmap(c); }
const bitmaps=new Set();
function trackBitmap(c){ if(c) bitmaps.add(c); return c; }
function reapBitmaps(){ for(const c of [...bitmaps]){ if(!c||!(c.width||c.height)){ bitmaps.delete(c); continue; } if(c.isConnected) continue; if(canvasOwned(c)) continue; freeCanvas(c); bitmaps.delete(c); } }
function copyOf(ent){ const src=bmpOf(ent); if(!(src.width*src.height)) throw new Error('released bitmap'); const c=document.createElement('canvas'); c.width=src.width; c.height=src.height; ctx2d(c,{alpha:false}).drawImage(src,0,0); return trackBitmap(c); }
// v76: if the cache bitmap is not already in the DOM, use it directly — a full copy of a 2-up retina page is expensive
function adoptCanvas(ent){ const src=bmpOf(ent); if(!src||!(src.width*src.height)) throw new Error('released bitmap'); return src; }  // always reuse the cache bitmap; a second full-res copy blew the Width-scroll budget
// half: show one half of sheet i; the whole sheet is rendered at twice the width (shared by both halves) and that half is copied
function thumbKey(i,cid){ return (cid||(R.comic&&R.comic.id)||'')+'|'+i; }
function pagePlaceholder(d,i,label,cid){
  if(d.querySelector('canvas:not(.tile)')) return;
  d.classList.add('loading'); cid=cid||d.dataset.cid||(R.comic&&R.comic.id);
  const book=bookOf(cid), u=R.thumbs.get(thumbKey(i,cid));
  if(u){ let img=d.querySelector('img.pg-ph');
    if(!img){ img=document.createElement('img'); img.className='pg-ph'; img.alt=''; img.decoding='async'; img.draggable=false; d.prepend(img); }
    if(img.getAttribute('src')!==u) img.src=u;
    d.querySelectorAll('.phn').forEach(x=>x.remove()); d.dataset.ph='thumb'; return; }
  if(!d.querySelector('.phn')){ const ph=document.createElement('span'); ph.className='phn'; const n=book&&book.n!=null?book.n:R.n; ph.textContent=label!=null?label:(i===n?'':(typeof Fit!=='undefined'&&Fit.labelOf?Fit.labelOf(i,d.dataset.half||null,book):(i+1))); d.prepend(ph); }
  d.dataset.ph='num'; if(i<(book&&book.n!=null?book.n:R.n)) scheduleThumb(i,cid); }
function paintPlaceholders(i,cid){ if(!R.viewEl) return;
  const sel='.pg.loading[data-p="'+i+'"]'+(cid?'[data-cid="'+cid+'"]':'');
  R.viewEl.querySelectorAll(sel).forEach(d=>{ if(!cid||d.dataset.cid===cid) pagePlaceholder(d,i,d.querySelector('.phn')&&d.querySelector('.phn').textContent,d.dataset.cid||cid); }); }

function fillPage(d,i,w,h,align,prio,half){ Object.assign(d.dataset,{p:i,w,h,a:align}); if(half) d.dataset.half=half; else delete d.dataset.half;
  if(!d.dataset.cid&&R.comic) d.dataset.cid=R.comic.id; const fw=half?w*2:w;
  const show=ent=>{ if(isTurning()&&d.querySelector('canvas')&&!d.classList.contains('loading')&&!d.dataset.interim) return;
    if(!ent||ent.gone||!ent.canvas||!(ent.canvas.width*ent.canvas.height)) throw new Error('page bitmap was released');   // v84: re-render instead of showing an empty canvas
    d.classList.remove('loading'); delete d.dataset.ph;
    // v85: the plain (or already-baked) page goes on screen immediately; a pending Inks bake never holds a black box
    const ready=Inks.want()&&inksReady(ent,half?w*2:w), src=ready?{canvas:ent.inks}:ent;
    // v98: a bitmap already displayed by another element (the live view, or a sibling face of the
    // flip being built) must be copied, not adopted — adopting MOVES the one shared canvas into
    // this element and leaves the other empty: black page after a cancelled turn, blank peel
    // textures on single-page turns. Same guard swapPage already uses for inks.
    const bmp=bmpOf(src);
    const c=half?halfCopy(src,half):(bmp.parentElement&&bmp.parentElement!==d?copyOf(src):adoptCanvas(src)); const olds=[...d.querySelectorAll('canvas,.phn,img.pg-ph')]; olds.forEach(x=>x.remove()); olds.forEach(x=>{ if(x.tagName==='CANVAS'&&x!==c) releaseCanvas(x); });
    if(Inks.want()){ c.classList.add(ready?'inks-baked':'inks-approx'); placeCanvas(c,w,h,align); d.prepend(c); if(!ready&&(!Fit.on||Fit.inNear(d))) Inks.ensure(ent,half?w*2:w,{el:d,prio:0}); if(!isTurning()) requestAnimationFrame(()=>Inks.prepareAnchors()); }
    else { placeCanvas(c,w,h,align); d.prepend(c); }
    if(typeof PageTop!=='undefined') PageTop.soon(); };
  const cid=d.dataset.cid||(R.comic&&R.comic.id), book=bookOf(cid);
  const e=cacheGet(keyFor(i,fw,h,cid)); if(e){ try{ show(e); return; }catch(err){ /* keep what's on screen; render it again below */ } }
  const any=cacheAny(i,cid); let shown=false; if(any&&any!==e){ try{ show(any); d.dataset.interim='1'; shown=true; }catch(err){} }
  if(!shown&&!d.querySelector('canvas')) pagePlaceholder(d,i,null,cid);
  // v32: an interim (a cached render made for another size/orientation) is only a placeholder: the exact-size render is always requested,
  // and re-requested if its job was dropped, so a visible page can never stay on a lower-resolution bitmap
  const want=(n)=>requestPage(i,fw,h,prio,book).then(ent=>{ if(Fit.on&&d.isConnected&&!Fit.inKeep(d)&&!(Fit._win&&Fit._win.vis&&Fit._win.vis.includes(d))){ return; } if(d.isConnected&&d.dataset.p==String(i)&&d.dataset.cid==(cid||'')&&!d.dataset.hi){ show(ent); delete d.dataset.interim; } })
    .catch(()=>{ if(n<3&&d.isConnected&&d.dataset.p==String(i)&&R.viewEl&&R.viewEl.contains(d)) setTimeout(()=>{ if(d.isConnected) want(n+1); },60); });
  want(0); }
function pageEl(i,r,align,cls,half){ const d=document.createElement('div'); d.className=cls||'pg'; d.style.width=r.w+'px'; d.style.height=r.h+'px';
  if(i==null) d.classList.add('blank'); else fillPage(d,i,r.w,r.h,align,0,half); return d; }

function renderView(){
  if(Fit.on){ Fit.build(); updateChrome(); saveSoon(); return; }
  if(!R.comic||!R.views.length) return; freeHi();
  const v=R.views[R.vi], hv=halfOf(R.vi), g=geom(v,hv), vis=visualPages(v);
  const view=document.createElement('div'); view.className='view';
  if(rotOn()){ const W=stage.clientWidth,H=stage.clientHeight; view.classList.add('rot'); Object.assign(view.style,{width:H+'px',height:W+'px',left:(W-H)/2+'px',top:(H-W)/2+'px'}); }
  vis.forEach((p,k)=>{ const r=g[k]; const d=pageEl(p,r,v.length===2?(k===0?'r':'l'):'c','pg',hv); d.style.left=r.x+'px'; d.style.top=r.y+'px'; view.appendChild(d); });
  zoomer.replaceChildren(view); R.viewEl=view; Z.s=1; Z.tx=0; Z.ty=0; applyZoom(false);
  updateChrome(); prefetch(); saveSoon(); panelsAfterRender();
}
function pinAround(){ if(typeof Fit!=='undefined'&&Fit.on) return; pinned.clear();
  [-2,-1,0,1,2].forEach(d=>{ const v=R.views[R.vi+d]; if(!v) return; const hv=halfOf(R.vi+d), g=geom(v,hv);
    visualPages(v).forEach((p,j)=>{ if(p==null) return; pinned.add(keyFor(p,hv?g[j].w*2:g[j].w,g[j].h)); }); }); }
function warmEnt(ent,cssW){ if(!ent||Inks._drag||isTurning()) return; try{ if(Inks.want()) Inks.ensure(ent,cssW,{prio:2}); }catch(e){} }
function destReady(t){ if(t==null||t<0||t>=R.views.length) return true; const v=R.views[t], hv=halfOf(t), g=geom(v,hv);
  return visualPages(v).every((p,j)=>{ if(p==null) return true; const w=hv?g[j].w*2:g[j].w, h=g[j].h, e=cacheGet(keyFor(p,w,h)); if(!e||!e.canvas||!e.canvas.width) return false; if(Inks.want()&&!inksReady(e,w)) warmEnt(e,w); return true; }); }
function prefetch(){ if(typeof Fit!=='undefined'&&Fit.on){ Fit.prefetch(); return; } pinAround(); const want=new Set(pagesOf(R.views[R.vi]));
  [1,-1,2,-2].forEach((d,k)=>{ const v=R.views[R.vi+d]; if(!v) return; const hv=halfOf(R.vi+d), g=geom(v,hv), vis=visualPages(v);
    vis.forEach((p,j)=>{ if(p==null) return; want.add(p); const w=hv?g[j].w*2:g[j].w, h=g[j].h; requestPage(p,w,h,1+k).then(ent=>warmEnt(ent,w)).catch(()=>{}); }); });   // adjacent halves share their sheet's render
  dropJobs(j=>(j.kind==='page'&&!want.has(j.page))||j.kind==='hi'); }
/* v85: the strip under the iOS status bar takes the colour of the page currently at the top of the screen. */
const PageTop={
  color:'#000', _raf:0, _sc:null,
  soon(){ if(this._raf) return; this._raf=requestAnimationFrame(()=>{ this._raf=0; this.sync(); }); },
  reset(){ if(this._raf){ cancelAnimationFrame(this._raf); this._raf=0; } this.apply('#000'); },
  apply(col){ col=col||'#000'; if(col===this.color&&readerEl&&readerEl.style.getPropertyValue('--page-top')===col) return; this.color=col; if(readerEl) readerEl.style.setProperty('--page-top',col); },
  satPx(){ const v=getComputedStyle(document.documentElement).getPropertyValue('--sat').trim(); const n=parseFloat(v); return n>0?n:0; },
  canvasOf(d){ if(!d) return null;
    const baked=d.querySelector('canvas.inks-baked'); if(baked&&baked.width&&getComputedStyle(baked).display!=='none') return baked;
    const live=[...d.querySelectorAll(':scope>canvas:not(.tile):not(.inks-a):not(.inks-b)')].filter(c=>c.width&&c.height&&getComputedStyle(c).display!=='none');
    if(live.length) return live[0];
    const img=d.querySelector('img.pg-ph'); return (img&&img.naturalWidth>4)?img:null; },
  sample(){ if(!R.comic||!zoomer||readerEl.classList.contains('hidden')) return null;
    const rr=readerEl.getBoundingClientRect(), sat=this.satPx(), y=rr.top+Math.max(0,sat>0?sat-1:0);
    const pgs=[...zoomer.querySelectorAll('.pg')].filter(d=>{ const r=d.getBoundingClientRect(); return r.bottom>y&&r.top<y+4&&r.width>8; });
    if(!pgs.length) return null;
    let r=0,g=0,b=0,n=0; pgs.forEach(d=>{ const rgb=this.sampleEl(d,y); if(rgb){ r+=rgb[0]; g+=rgb[1]; b+=rgb[2]; n++; } });
    return n?[Math.round(r/n),Math.round(g/n),Math.round(b/n)]:null; },
  sampleEl(d,y){ const src=this.canvasOf(d); if(!src) return null;
    const box=d.getBoundingClientRect(), srcW=src.naturalWidth||src.width, srcH=src.naturalHeight||src.height; if(!(srcW&&srcH)) return null;
    const rel=Math.max(0,Math.min(0.99,(y-box.top)/Math.max(1,box.height)));
    const sy=Math.min(srcH-1,Math.floor(rel*srcH)), sh=Math.max(1,Math.min(srcH-sy,Math.max(2,Math.round(srcH*(6/Math.max(1,box.height))))));
    if(!this._sc){ this._sc=document.createElement('canvas'); this._sc.width=32; this._sc.height=4; }
    const c=this._sc, x=c.getContext('2d',{willReadFrequently:true}); if(!x) return null;
    x.clearRect(0,0,32,4);
    try{ const baked=src.classList&&src.classList.contains('inks-baked');
      if(Inks.want()&&!baked){ // 2d canvas can't apply filter:url(#crInks); match the cheap Inks preview
        const st=getComputedStyle(readerEl), c=st.getPropertyValue('--inks-contrast').trim()||'1.5', b=st.getPropertyValue('--inks-brightness').trim()||'1.2';
        x.filter='grayscale(1) contrast('+c+') brightness('+b+')'; }
      x.drawImage(src,0,sy,srcW,sh,0,0,32,4); x.filter='none'; }catch(e){ try{ x.filter='none'; }catch(err){} return null; }
    let px; try{ px=x.getImageData(0,0,32,4).data; }catch(e){ return null; }
    const baked=src.classList&&src.classList.contains('inks-baked');
    const asInks=Inks.want()&&!baked;
    let R0=0,G0=0,B0=0,n=0; for(let i=0;i<px.length;i+=4){ if(px[i+3]<16) continue;
      let r=px[i],g=px[i+1],b=px[i+2];
      if(asInks){ // match the displayed Inks preview even if ctx.filter was ignored
        const st=getComputedStyle(readerEl); const ct=parseFloat(st.getPropertyValue('--inks-contrast'))||1.5, br=parseFloat(st.getPropertyValue('--inks-brightness'))||1.2;
        let y=((0.2126*r+0.7152*g+0.0722*b)/255-0.5)*ct+0.5; y=Math.max(0,Math.min(1,y*br)); r=g=b=Math.round(y*255); }
      R0+=r; G0+=g; B0+=b; n++; }
    return n?[Math.round(R0/n),Math.round(G0/n),Math.round(B0/n)]:null; },
  readable(rgb){ let [r,g,b]=rgb; const Y=(0.2126*r+0.7152*g+0.0722*b)/255;
    // iOS status-bar style is fixed at launch (white clock). Slightly darken very light page tops so the clock stays readable.
    if(Y>0.45){ const k=0.45/Y; r=Math.round(r*k); g=Math.round(g*k); b=Math.round(b*k); }
    return 'rgb('+r+','+g+','+b+')'; },
  sync(){ if(!R.comic||readerEl.classList.contains('hidden')){ this.reset(); return; }
    const rgb=this.sample(); if(rgb) this.apply(this.readable(rgb)); }
};

function updateChrome(){ let ps=pagesOf(R.views[R.vi]).filter(p=>p<R.n); if(!ps.length) ps=[R.n-1]; let a=ordOf(ps[0])+1, b=ordOf(ps[ps.length-1])+1, N=R.seq.length;
  if(R.half){ N=R.views.length-1; a=b=Math.min(R.vi+1,N); }   // the end card isn't counted   // portrait half pages: counter + scrubber count halves
  if(Fit.on){ const units=Fit.units(); N=units.length||1; if(Fit.cur>=R.n) a=b=N; else { const k=Fit.unitIndex(); a=b=clamp(k+1,1,N); } }
  $('#pgText').textContent=(a===b?a:`${a}–${b}`)+' / '+N;
  const s=$('#scrub'); s.max=N; s.value=b; s.dir='ltr'; s.style.setProperty('--pct',(N>1?(b-1)/(N-1)*100:100)+'%');
  const ro=$('#rRotate'); ro.classList.toggle('hidden',Fit.on||!canRot()); ro.classList.toggle('on',rotOn()); ro.setAttribute('aria-pressed',rotOn()); ro.setAttribute('aria-label',rotOn()?'Undo rotate':'Rotate spread to fill the screen');
  const sp=$('#rSpread');
  const showFit=Fit.on&&(Fit.wantSingle()||Fit.hasWide());
  const showSpread=!Fit.on&&isLandscape()&&R.n>=2&&!R.fold;
  sp.classList.toggle('hidden',!(showFit||showSpread));
  const one=Fit.on?Fit.wantSingle():!R.spread;
  sp.classList.toggle('on',one); sp.setAttribute('aria-pressed',one?'true':'false');
  $('#rSpreadTxt').textContent='1 page';
  sp.title=one?'Showing one page at a time. Tap to show two-page spreads.':'Show one page at a time';
  sp.setAttribute('aria-label','One page at a time');
  Fit.sync(); if(typeof PageTop!=='undefined') PageTop.soon(); }

/* ---- progress ---- */
let saveT=0;
function saveSoon(){ clearTimeout(saveT); saveT=setTimeout(saveNow,250); }
function saveNow(){ clearTimeout(saveT); const c=R.comic; if(!c||!R.views.length) return;
  if(Fit.on){ const p=Fit.cur<R.n?Fit.cur:(R.n-1), units=Fit.units(), k=Fit.unitIndex(); c.page=p; c.half=(Fit.wantSingle()&&Fit.curH)||null; c.progress=units.length?(Math.min(Math.max(k,0),units.length-1)+1)/units.length:(ordOf(p)+1)/Math.max(1,R.seq.length); c.lastRead=Date.now(); dbPut(c).catch(()=>{}); return; }
  let ps=pagesOf(R.views[R.vi]).filter(p=>p<R.n); if(!ps.length) ps=[R.n-1]; c.page=ps[0]; c.half=halfOf(R.vi)||null; c.progress=R.half?(R.vi+1)/R.views.length:(ordOf(ps[ps.length-1])+1)/R.seq.length; c.lastRead=Date.now(); dbPut(c).catch(()=>{}); }
addEventListener('pagehide',saveNow); document.addEventListener('visibilitychange',()=>{ if(document.hidden) saveNow(); });

/* ---- open / close ---- */
/* v39: keep the screen awake while the reader is open (Settings toggle, off by default). Screen Wake Lock API; re-acquired when the app becomes visible again. */
const Wake={lock:null,busy:null,
  supported:()=>!!(navigator.wakeLock&&navigator.wakeLock.request),
  want(){ return !!store.get('keepAwake',false)&&!!R.comic&&document.visibilityState==='visible'; },
  async sync(){ if(this.busy) await this.busy;
    if(this.want()){ if(this.lock||!this.supported()) return;
      this.busy=(async()=>{ try{ const l=await navigator.wakeLock.request('screen'); if(!this.want()){ await l.release().catch(()=>{}); return; } this.lock=l; l.addEventListener&&l.addEventListener('release',()=>{ if(this.lock===l) this.lock=null; }); }catch(e){ console.warn('wake lock',e&&e.message); } })();
      await this.busy; this.busy=null; }
    else if(this.lock){ const l=this.lock; this.lock=null; try{ await l.release(); }catch(e){} } } };
document.addEventListener('visibilitychange',()=>Wake.sync());
async function openReader(id,opts={}){ const {push=true}=opts;
  const c=comics.find(x=>x.id===id); if(!c){ toast('Comic not found'); return; }
  if(push) try{ history.pushState({r:id},'','#/read/'+id); }catch(e){}
  // reading list context: opened from a list row -> that list's order decides the next issue (remembered for Continue reading / reload)
  if('queue' in opts){ c.lastQueue=opts.queue||null; } const lq=queues.find(q=>q.id===c.lastQueue&&q.items.includes(c.id)); R.queue=lq?lq.id:null;
  R.gen++; R.comic=c; Wake.sync(); if(typeof Rain!=='undefined') Rain.sync(false); R.n=c.pages; R.rtl=false; R.aspects=new Array(c.pages).fill(c.aspect||0.66); R.vi=0; R.views=[];
  const fromShelf=readerEl.classList.contains('hidden');
  Fit.teardown(); Fit.on=false; Fit.sync(); Inks.sync();
  hideToast(); readerEl.classList.remove('hidden'); readerEl.classList.add('ui'); $('#shelf').classList.add('hidden'); $('#rTitle').textContent=c.title; zoomer.replaceChildren(); R.viewEl=null;
  if(fromShelf) Bag.play(c);
  let doc; try{ doc=await openPdf(new IDBSource(c.id,c.size)); }catch(err){ console.warn(err); toast('Could not open this comic: '+(err.message||err)); closeReader(); return; }
  if(R.comic!==c){ doc.destroy().catch(()=>{}); return; }
  R.doc=doc; if(c.creditsV!==1){ c.creditsV=1; pdfCredits(doc).then(m=>{ c.metaCredits=m; dbPut(c); }).catch(()=>{}); } if(doc.numPages!==R.n){ R.n=c.pages=doc.numPages; R.aspects=new Array(R.n).fill(c.aspect||0.66); }
  R.fold=false; try{ R.fold=await turnIsFold(doc,c); }catch(e){ console.warn('page-turn detection failed',e); } if(R.comic!==c) return;
  R.rot=null; try{ await scanAspects(doc,c); }catch(e){ console.warn('page shapes',e); } if(R.comic!==c) return;
  R.spread=wantSpread(); R.half=wantHalf(); const at=opts.atCover?0:(c.page||0), half=opts.atCover?null:c.half; R.lastHalf=half?{s:at,h:half}:null; buildViews(); R.vi=clamp(viewOfPage(at,half),0,R.views.length-1);
  if(Fit.want()) await Fit.enter(); else renderView();
  if(needsBlack(c)) kickBlack(300);   /* not checked yet: checked now in the background, from the current page on; blank pages drop out in place */
  clearTimeout(R.uiT); R.uiT=setTimeout(()=>{ if(R.comic===c&&!scrubbing) readerEl.classList.remove('ui'); },1800);   // chrome slides away so the art fills the screen
}

function closeReader(){ if(typeof EdgeSwipe!=='undefined') EdgeSwipe.reset(); Bag.finish(true); if(typeof PAGE_RET==='function'){ const f=PAGE_RET; PAGE_RET=null; setTimeout(f,0); } saveNow(); cancelFlipNow(); if(P.on){ P.on=false; P.key=null; panelUI(false); } Fit.teardown(); Fit.on=false; Fit.sync(); R.gen++; dropJobs(()=>true); const d=R.doc; R.doc=null; R.comic=null; Wake.sync(); if(typeof Rain!=='undefined') Rain.sync(false); R.views=[]; if(d) d.destroy().catch(()=>{});
  freeHi(); const oldView=document.createElement('div'); oldView.append(...zoomer.childNodes); cacheClear(); releaseTree(oldView); R.thumbs.forEach(u=>URL.revokeObjectURL(u)); R.thumbs.clear(); zoomer.replaceChildren(); R.viewEl=null; $('#pages').classList.add('hidden');
  readerEl.classList.add('hidden'); if(typeof PageTop!=='undefined') PageTop.reset(); $('#shelf').classList.remove('hidden'); renderShelf(); kickBlack(3000); }
$('#rBack').onclick=()=>{ if(history.state&&history.state.r) history.back(); else { try{history.replaceState(null,'',location.pathname+location.search)}catch(e){} closeReader(); } };
addEventListener('popstate',()=>{ const m=location.hash.match(/^#\/read\/(.+)$/); if(m){ if(!R.comic||R.comic.id!==m[1]) openReader(m[1],{push:false}); } else if(R.comic) closeReader(); });
$('#rRotate').onclick=()=>setRot(!rotOn());
$('#rSpread').onclick=()=>{ if(Fit.on){ Fit.toggleSingle(); return; } store.set('singleLandscape',!store.get('singleLandscape',false)); relayout(true); };
$('#rFit').onclick=()=>Fit.toggle();
$('#rInks').onclick=()=>Inks.toggle();
// rotation keeps the place: half (sheet s, half h) <-> sheet s; coming back to portrait on the same sheet restores the same half
function relayout(force){ if(!R.comic||!R.doc) return; if(Fit.on){ Fit.relayout(); return; } cancelFlipNow(); const ps=pagesOf(R.views[R.vi]); const keep=ps.length?ps[0]:(R.comic.page||0); const sp=wantSpread(), hf=wantHalf();
  if(R.half&&R.views.length&&halfOf(R.vi)) R.lastHalf={s:keep,h:halfOf(R.vi)};
  if(sp!==R.spread||hf!==R.half||force||!R.views.length){ R.spread=sp; R.half=hf; buildViews(); }
  R.vi=clamp(viewOfPage(keep,R.half&&R.lastHalf&&R.lastHalf.s===keep?R.lastHalf.h:null),0,R.views.length-1); renderView(); }
let rsT=0; new ResizeObserver(()=>{ clearTimeout(rsT); rsT=setTimeout(()=>relayout(),120); }).observe(stage);

/* ================= v66: Line art view (crisp black-and-white inks) ================= */
/* v71: bake the SVG line-boost into the page canvas once. A live feGaussianBlur over
   large Fit-width bitmaps is too slow to composite every scroll frame on WebKit. */
/* v72: a strength slider (cr.inksStrength, 0–1, default 0.5) morphs the tone curve and
   the boost amount. Mid (50) is exactly the v71 look. */
/* v73: the slider thumb stays on a cheap rAF path while dragging; visible pages get a
   GPU preview (crossfade of light/mid/dark anchors, or a contrast/brightness fallback).
   The full-quality bake runs after release (or 250ms idle), off the main thread when a
   Worker is available, and swaps in without a refresh of the whole view. */
const INKS_TONE=[0,0.02,0.04,0.08,0.18,0.36,0.60,0.64,0.68,0.715,0.75,0.785,0.82,0.86,0.90,0.925,0.95,0.965,0.98,0.99,1];
const INKS_TONE_STR='0 0.02 0.04 0.08 0.18 0.36 0.60 0.64 0.68 0.715 0.75 0.785 0.82 0.86 0.90 0.925 0.95 0.965 0.98 0.99 1';
const INKS_TONE_LIGHT=[0,0.155,0.31,0.4,0.49,0.545,0.60,0.64,0.68,0.715,0.75,0.785,0.82,0.86,0.90,0.925,0.95,0.965,0.98,0.99,1];
const INKS_TONE_DARK=[0,0,0.005,0.02,0.05,0.14,0.36,0.48,0.56,0.62,0.68,0.74,0.79,0.84,0.89,0.92,0.95,0.965,0.98,0.99,1];
const INKS_MASK=[1,1,1,1,0.67,0,0,0,0,0,0];
function inksLerp(tbl,x,step,last){ x=x<0?0:x>1?1:x; const i=x/step, lo=Math.min(last,Math.floor(i)), t=i-lo; return tbl[lo]*(1-t)+tbl[lo+1]*t; }
function inksFmt(n){ return String(Math.round(n*1000)/1000); }
function inksMix(a,b,t){ return a.map((v,i)=>v+(b[i]-v)*t); }
function inksClampStrength(s){ s=typeof s==='number'&&Number.isFinite(s)?s:0.5; return s<0?0:s>1?1:s; }
function inksStrengthParams(s){
  const pct=Math.round(inksClampStrength(s)*100);
  if(pct===50) return {tone:INKS_TONE, toneStr:INKS_TONE_STR, amount:4, sigmaCss:1.2, contrast:1.5, brightness:1.2};
  if(pct<50){ const t=pct/50, tone=inksMix(INKS_TONE_LIGHT,INKS_TONE,t);
    return {tone, toneStr:tone.map(inksFmt).join(' '), amount:4*t, sigmaCss:1.2, contrast:1.25+0.25*t, brightness:1.28-0.08*t}; }
  const t=(pct-50)/50, tone=inksMix(INKS_TONE,INKS_TONE_DARK,t);
  return {tone, toneStr:tone.map(inksFmt).join(' '), amount:4+4*t, sigmaCss:1.2+0.3*t, contrast:1.5+0.4*t, brightness:1.2-0.12*t}; }
function applyInksFilter(p,pct){
  const f=document.getElementById('crInks');
  if(f){
    const b=f.querySelector('feGaussianBlur'); if(b) b.setAttribute('stdDeviation', inksFmt(p.sigmaCss));
    const u=f.querySelector('feComposite[result="unsharp"]');
    if(u){ u.setAttribute('k2', inksFmt(1+p.amount)); u.setAttribute('k3', inksFmt(-p.amount)); }
    f.querySelectorAll('feComponentTransfer[result="ink"] feFuncR, feComponentTransfer[result="ink"] feFuncG, feComponentTransfer[result="ink"] feFuncB')
      .forEach(el=>el.setAttribute('tableValues', p.toneStr));
  }
  if(readerEl){ readerEl.style.setProperty('--inks-contrast', inksFmt(p.contrast)); readerEl.style.setProperty('--inks-brightness', inksFmt(p.brightness)); readerEl.style.setProperty('--inks-pct', (pct==null?Math.round(inksClampStrength(Inks.strength())*100):pct)+'%'); }
}
function dropInksCache(){ cache.forEach(e=>{ if(e.inks){ const c=e.inks; e.inks=null; e.inksKey=null; releaseCanvas(c); } }); }
function inksParams(){ const f=document.getElementById('crInks'), u=f&&f.querySelector('feComposite[result="unsharp"]'), b=f&&f.querySelector('feGaussianBlur');
  const k3=u?parseFloat(u.getAttribute('k3')):-4, sig=b?parseFloat(String(b.getAttribute('stdDeviation')||'1.2').split(/\s+/)[0]):1.2;
  const r=f&&f.querySelector('feComponentTransfer[result="ink"] feFuncR');
  const typ=r&&r.getAttribute('type')||'table';
  const toneKey=typ==='linear'?('lin:'+(r.getAttribute('slope')||'1')+':'+(r.getAttribute('intercept')||'0')):('tbl:'+(r&&r.getAttribute('tableValues')||''));
  return {amount:Number.isFinite(k3)?-k3:4, sigmaCss:Number.isFinite(sig)&&sig>0?sig:1.2, typ, toneKey, r}; }
function inksToneFn(p){ const r=p.r;
  if(p.typ==='linear'&&r){ const s=parseFloat(r.getAttribute('slope')||'1'), ic=parseFloat(r.getAttribute('intercept')||'0');
    return x=>{ let v=s*x+ic; return v<0?0:v>1?1:v; }; }
  if(r){ const vals=String(r.getAttribute('tableValues')||'').trim().split(/\s+/).map(Number).filter(n=>Number.isFinite(n));
    if(vals.length>=2){ const last=vals.length-1; return x=>{ x=x<0?0:x>1?1:x; const i=x*last, lo=Math.min(last-1,Math.floor(i)), t=i-lo; return vals[lo]*(1-t)+vals[lo+1]*t; }; } }
  return x=>inksLerp(INKS_TONE,x,0.05,19); }
function inksKernel(sigma){ const r=Math.max(1,Math.ceil(sigma*3)), k=new Float32Array(2*r+1), s2=2*sigma*sigma; let sum=0;
  for(let i=-r,j=0;i<=r;i++,j++){ const v=Math.exp(-(i*i)/s2); k[j]=v; sum+=v; } for(let j=0;j<k.length;j++) k[j]/=sum; return {k,r}; }
function inksBlur(src,dst,w,h,kern,horiz){ const {k,r}=kern;
  if(horiz){ for(let y=0;y<h;y++){ const row=y*w; for(let x=0;x<w;x++){ let acc=0; for(let i=-r,j=0;i<=r;i++,j++){ let xx=x+i; if(xx<0)xx=0; else if(xx>=w)xx=w-1; acc+=src[row+xx]*k[j]; } dst[row+x]=acc; } } }
  else { for(let x=0;x<w;x++){ for(let y=0;y<h;y++){ let acc=0; for(let i=-r,j=0;i<=r;i++,j++){ let yy=y+i; if(yy<0)yy=0; else if(yy>=h)yy=h-1; acc+=src[yy*w+x]*k[j]; } dst[y*w+x]=acc; } } } }
function bakeInksCanvas(src,cssW,amount,sigmaCss,tone){ const w=src.width, h=src.height; try{ ensureRoom(w*h); }catch(e){} const out=trackBitmap(document.createElement('canvas')); out.width=w; out.height=h;
  if(!(w*h)) throw new Error('released bitmap'); const ctx=ctx2d(out,{alpha:false,willReadFrequently:true}); ctx.drawImage(src,0,0);
  const img=ctx.getImageData(0,0,w,h), d=img.data, n=w*h, g=new Float32Array(n), tmp=new Float32Array(n), blur=new Float32Array(n);
  for(let i=0,p=0;p<n;i+=4,p++) g[p]=(0.2126*d[i]+0.7152*d[i+1]+0.0722*d[i+2])*(1/255);
  const kern=inksKernel(sigmaCss*(cssW>0?w/cssW:1)); inksBlur(g,tmp,w,h,kern,true); inksBlur(tmp,blur,w,h,kern,false);
  const a=amount;
  for(let p=0,i=0;p<n;p++,i+=4){ const gv=g[p], un=(1+a)*gv-a*blur[p], sharp=un<gv?un:gv, m=inksLerp(INKS_MASK,gv,0.1,9);
    let v=m*sharp+(1-m)*gv; if(v<0)v=0; else if(v>1)v=1; const t=tone(v)*255; d[i]=d[i+1]=d[i+2]=t; d[i+3]=255; }
  ctx.putImageData(img,0,0); return out; }
function inksBase(ent){ return ent&&ent.canvas; }
// v84: the sharpen layer under a baked Inks layer may have been shed for memory; bring it back before a rebake
function inksSrcForBake(ent){ return ent&&ent.canvas; }
function inksKeyOf(ent,cssW,src){ const p=inksParams(), c=src||inksBase(ent); return p.amount+'|'+p.sigmaCss+'|'+p.toneKey+'|'+cssW+'|'+(c?c.width:0)+'x'+(c?c.height:0); }
// v85: never bake on the main thread during a paint — that left the page black until the bake finished.
// Return a cached bake if we have one, otherwise the plain page; Inks.ensure() finishes the bake in the worker.
function inksOf(ent,cssW){ const src=inksBase(ent), key=inksKeyOf(ent,cssW,src);
  if(ent.inks&&ent.inksKey===key) return {canvas:ent.inks};
  if(typeof Inks!=='undefined'&&Inks.ensure) Inks.ensure(ent,cssW);
  return {canvas:src}; }
function inksReady(ent,cssW){ if(!ent) return false; const src=inksBase(ent); return !!(ent.inks&&ent.inks.width&&ent.inksKey===inksKeyOf(ent,cssW,src)); }

/* v73: process RGBA in a worker so a full-quality bake does not stall the slider */
const INKS_PROCESS_SRC=String.raw`const INKS_MASK=[1,1,1,1,0.67,0,0,0,0,0,0];
function inksLerp(tbl,x,step,last){ x=x<0?0:x>1?1:x; const i=x/step, lo=Math.min(last,Math.floor(i)), t=i-lo; return tbl[lo]*(1-t)+tbl[lo+1]*t; }
function toneAt(tbl,x){ x=x<0?0:x>1?1:x; const last=tbl.length-1, i=x*last, lo=Math.min(last-1,Math.floor(i)), t=i-lo; return tbl[lo]*(1-t)+tbl[lo+1]*t; }
function inksKernel(sigma){ const r=Math.max(1,Math.ceil(sigma*3)), k=new Float32Array(2*r+1), s2=2*sigma*sigma; let sum=0;
  for(let i=-r,j=0;i<=r;i++,j++){ const v=Math.exp(-(i*i)/s2); k[j]=v; sum+=v; } for(let j=0;j<k.length;j++) k[j]/=sum; return {k,r}; }
function inksBlur(src,dst,w,h,kern,horiz){ const {k,r}=kern;
  if(horiz){ for(let y=0;y<h;y++){ const row=y*w; for(let x=0;x<w;x++){ let acc=0; for(let i=-r,j=0;i<=r;i++,j++){ let xx=x+i; if(xx<0)xx=0; else if(xx>=w)xx=w-1; acc+=src[row+xx]*k[j]; } dst[row+x]=acc; } } }
  else { for(let x=0;x<w;x++){ for(let y=0;y<h;y++){ let acc=0; for(let i=-r,j=0;i<=r;i++,j++){ let yy=y+i; if(yy<0)yy=0; else if(yy>=h)yy=h-1; acc+=src[yy*w+x]*k[j]; } dst[y*w+x]=acc; } } } }
function inksProcessRGBA(d,w,h,cssW,amount,sigmaCss,tone){
  const n=w*h, g=new Float32Array(n), tmp=new Float32Array(n), blur=new Float32Array(n);
  for(let i=0,p=0;p<n;i+=4,p++) g[p]=(0.2126*d[i]+0.7152*d[i+1]+0.0722*d[i+2])*(1/255);
  const kern=inksKernel(sigmaCss*(cssW>0?w/cssW:1)); inksBlur(g,tmp,w,h,kern,true); inksBlur(tmp,blur,w,h,kern,false);
  const a=amount, last=tone.length-1;
  for(let p=0,i=0;p<n;p++,i+=4){ const gv=g[p], un=(1+a)*gv-a*blur[p], sharp=un<gv?un:gv, m=inksLerp(INKS_MASK,gv,0.1,9);
    let v=m*sharp+(1-m)*gv; if(v<0)v=0; else if(v>1)v=1; const t=toneAt(tone,v)*255; d[i]=d[i+1]=d[i+2]=t; d[i+3]=255; }
}
function inksProcessJobs(src,w,h,cssW,jobs){
  const n=w*h, g=new Float32Array(n), tmp=new Float32Array(n);
  for(let i=0,p=0;p<n;i+=4,p++) g[p]=(0.2126*src[i]+0.7152*src[i+1]+0.0722*src[i+2])*(1/255);
  const blurs={};
  function blurFor(sig){ const k=String(sig); if(blurs[k]) return blurs[k]; const blur=new Float32Array(n), kern=inksKernel(sig*(cssW>0?w/cssW:1)); inksBlur(g,tmp,w,h,kern,true); inksBlur(tmp,blur,w,h,kern,false); blurs[k]=blur; return blur; }
  const out=[];
  for(let j=0;j<jobs.length;j++){
    const job=jobs[j], blur=blurFor(job.sigmaCss), a=job.amount, tone=job.tone, d=new Uint8ClampedArray(src.length);
    for(let p=0,i=0;p<n;p++,i+=4){ const gv=g[p], un=(1+a)*gv-a*blur[p], sharp=un<gv?un:gv, m=inksLerp(INKS_MASK,gv,0.1,9);
      let v=m*sharp+(1-m)*gv; if(v<0)v=0; else if(v>1)v=1; const t=toneAt(tone,v)*255; d[i]=d[i+1]=d[i+2]=t; d[i+3]=255; }
    out.push({k:job.k, buffer:d.buffer});
  }
  return out;
}
`;
let inksWk=null, inksWkId=0, inksWkWait=new Map();
function getInksWorker(){
  if(inksWk) return inksWk;
  if(typeof Worker!=='function') return null;
  try{
    const src=INKS_PROCESS_SRC+'\nself.onmessage=function(e){var m=e.data;try{var data=new Uint8ClampedArray(m.buffer);if(m.jobs){var parts=inksProcessJobs(data,m.width,m.height,m.cssW,m.jobs);self.postMessage({id:m.id,ok:true,parts:parts,width:m.width,height:m.height},parts.map(function(p){return p.buffer}));}else{inksProcessRGBA(data,m.width,m.height,m.cssW,m.amount,m.sigmaCss,m.tone);self.postMessage({id:m.id,ok:true,buffer:data.buffer,width:m.width,height:m.height},[data.buffer]);}}catch(err){self.postMessage({id:m.id,ok:false,error:String(err&&err.message||err)});}};';
    const w=new Worker(URL.createObjectURL(new Blob([src],{type:'text/javascript'})));
    w.onmessage=e=>{ const j=inksWkWait.get(e.data.id); if(!j) return; inksWkWait.delete(e.data.id); e.data.ok?j.resolve(e.data):j.reject(new Error(e.data.error||'inks bake')); };
    w.onerror=()=>{ inksWkWait.forEach(j=>j.reject(new Error('inks worker'))); inksWkWait.clear(); inksWk=null; };
    inksWk=w; return w;
  }catch(e){ return null; }
}
function readCanvasData(src){
  let ctx=null; try{ ctx=src.getContext('2d',{willReadFrequently:true}); }catch(e){}
  if(ctx) return ctx.getImageData(0,0,src.width,src.height);
  const c=document.createElement('canvas'); c.width=src.width; c.height=src.height;
  const x=c.getContext('2d',{alpha:false,willReadFrequently:true}); x.drawImage(src,0,0);
  const img=x.getImageData(0,0,c.width,c.height); freeCanvas(c); return img;
}
function afterFrame(){ return new Promise(r=>requestAnimationFrame(()=>r())); }
function canvasFromBuf(buffer,width,height){
  try{ ensureRoom(width*height); }catch(e){}
  const out=trackBitmap(document.createElement('canvas')); out.width=width; out.height=height;
  ctx2d(out,{alpha:false}).putImageData(new ImageData(new Uint8ClampedArray(buffer),width,height),0,0); return out;
}
function toneFn(tbl){ return x=>{ x=x<0?0:x>1?1:x; const last=tbl.length-1, i=x*last, lo=Math.min(last-1,Math.floor(i)), t=i-lo; return tbl[lo]*(1-t)+tbl[lo+1]*t; }; }
function bakeInksAsync(src,cssW,amount,sigmaCss,toneArr){
  return afterFrame().then(()=>{
    const w=src.width, h=src.height, wk=getInksWorker();
    if(wk){ const img=readCanvasData(src), id=++inksWkId;
      return new Promise((resolve,reject)=>{ inksWkWait.set(id,{resolve,reject});
        try{ wk.postMessage({id,width:w,height:h,buffer:img.data.buffer,cssW,amount,sigmaCss,tone:toneArr},[img.data.buffer]); }
        catch(e){ inksWkWait.delete(id); reject(e); } })
        .then(async({buffer,width,height})=>{ if(window.__crInksDelay) await new Promise(r=>setTimeout(r,+window.__crInksDelay||0)); return canvasFromBuf(buffer,width,height); }); }
    return afterFrame().then(async()=>{ if(window.__crInksDelay) await new Promise(r=>setTimeout(r,+window.__crInksDelay||0)); return bakeInksCanvas(src,cssW,amount,sigmaCss,toneFn(toneArr)); });
  });
}
function bakeInksManyAsync(src,cssW,jobs){
  return afterFrame().then(()=>{
    const w=src.width, h=src.height, wk=getInksWorker();
    if(wk){ const img=readCanvasData(src), id=++inksWkId;
      return new Promise((resolve,reject)=>{ inksWkWait.set(id,{resolve,reject});
        try{ wk.postMessage({id,width:w,height:h,buffer:img.data.buffer,cssW,jobs},[img.data.buffer]); }
        catch(e){ inksWkWait.delete(id); reject(e); } })
        .then(msg=>(msg.parts||[]).map(p=>({k:p.k, c:canvasFromBuf(p.buffer,msg.width,msg.height)}))); }
    return (async()=>{ const out=[]; for(const j of jobs){ await afterFrame(); out.push({k:j.k, c:bakeInksCanvas(src,cssW,j.amount,j.sigmaCss,toneFn(j.tone))}); } return out; })();
  });
}

const Inks={
  _stT:0, _raf:0, _idleT:0, _live:null, _drag:false, _deferBake:false, _gen:0, _bakeP:null, _shownAt:0.5, _anchorQ:Promise.resolve(),
  _ensQ:[], _ensBusy:false,
  want(){ return store.get('inks',false)===true; },
  strength(){ return this._live!=null?inksClampStrength(this._live):inksClampStrength(store.get('inksStrength',0.5)); },
  dragging(){ return this._drag; },
  whenSettled(){ return this._bakeP||Promise.resolve(); },
  sync(){ const on=this.want(), s=this.strength(), pct=Math.round(s*100);
    readerEl.classList.toggle('inks',on);
    const b=$('#rInks'); if(b){ b.classList.toggle('on',on); b.setAttribute('aria-pressed',on?'true':'false'); }
    const row=$('#inksRow'); if(row){ row.classList.toggle('hidden',!on); row.setAttribute('aria-hidden',on?'false':'true'); }
    const sl=$('#rInksStrength'); if(sl && !this._drag && Number(sl.value)!==pct) sl.value=String(pct);
    if(this._drag) readerEl.style.setProperty('--inks-pct', pct+'%');
    else applyInksFilter(inksStrengthParams(s), pct);
    if(!on) this.hidePreview(); if(typeof PageTop!=='undefined') PageTop.soon(); },
  toggle(){ this.set(!this.want()); },
  set(on){ store.set('inks',!!on); this._deferBake=false; this.sync(); this.refresh(); if(on) requestAnimationFrame(()=>this.prepareAnchors()); },
  live(s){ this._live=inksClampStrength(s); this._drag=true; this._deferBake=true; clearTimeout(R.uiT); clearTimeout(this._idleT);
    if(!this._raf) this._raf=requestAnimationFrame(()=>this._tick()); },
  _tick(){ this._raf=0; const s=this.strength(), pct=Math.round(s*100);
    readerEl.style.setProperty('--inks-pct', pct+'%');
    this.showPreview(s);
    clearTimeout(this._idleT); this._idleT=setTimeout(()=>this.commitBake(),250); },
  endDrag(){ if(!this._drag&&this._live==null) return; this._drag=false; clearTimeout(this._idleT); if(this._raf){ cancelAnimationFrame(this._raf); this._raf=0; }
    const s=this.strength(); store.set('inksStrength',s); this._live=null; this.sync(); this.commitBake(); },
  setStrength(s,immediate){ s=inksClampStrength(s); this._live=s;
    const sl=$('#rInksStrength'); if(sl) sl.value=String(Math.round(s*100));
    if(immediate===false){ this._drag=true; this._deferBake=true; clearTimeout(this._idleT);
      if(!this._raf) this._raf=requestAnimationFrame(()=>this._tick());
      this._idleT=setTimeout(()=>{ this._drag=false; this.endDrag(); },250); return this; }
    this._drag=false; clearTimeout(this._idleT); store.set('inksStrength',s); this._live=null; this.sync(); this.commitBake(); return this; },
  refresh(){ if(!R.comic||!R.doc) return; if(Fit.on){ if(R.viewEl) R.viewEl.querySelectorAll('.pg').forEach(d=>{ delete d.dataset.w; delete d.dataset.h; }); Fit.fillVisible(); } else renderView(); },
  /* v85: bake Inks in the worker, ahead of the scroll, and swap over the plain page when ready. Never holds a black box. */
  inksKey(ent,cssW){ return inksKeyOf(ent,cssW); },
  ensure(ent,cssW,opts){
    if(!this.want()||!ent||!ent.canvas||ent.gone||!(ent.canvas.width*ent.canvas.height)) return;
    if(ent.ai&&ent.ai.width) return;  // AI already replaced Inks on this page
    const o=opts||{}, prio=o.prio==null?1:o.prio;
    if(inksReady(ent,cssW)){ if(o.onReady) try{ o.onReady(ent); }catch(e){} return; }
    const hit=this._ensQ.find(j=>j.ent===ent);
    if(hit){ if(o.onReady){ const prev=hit.onReady; hit.onReady=e=>{ try{prev&&prev(e);}catch(er){} try{o.onReady(e);}catch(er){} }; } if(cssW&&!hit.cssW) hit.cssW=cssW; if(o.el) hit.el=o.el; if(prio<hit.prio){ hit.prio=prio; this._ensQ.sort((a,b)=>a.prio-b.prio); } return; }
    this._ensQ.push({ent,cssW,prio,el:o.el,onReady:o.onReady}); this._ensQ.sort((a,b)=>a.prio-b.prio); this._pumpEnsure(); },
  retarget(keep,vis){
    if(!keep) return;
    this._ensQ=this._ensQ.filter(j=>{ const p=j.ent&&j.ent.page; return p==null||keep.has(+p); });
    this._ensQ.forEach(j=>{ const p=j.ent&&j.ent.page; if(p==null) return; j.prio=(vis&&vis.has(+p))?0:Math.max(1,j.prio); });
    this._ensQ.sort((a,b)=>a.prio-b.prio); },
  _pumpEnsure(){
    if(this._ensBusy||!this._ensQ.length) return;
    const job=this._ensQ.shift(); this._ensBusy=true;
    const finish=()=>{ this._ensBusy=false; this._pumpEnsure(); };
    this._bakeOne(job.ent,job.cssW).then(ok=>{
      if(ok&&job.onReady) try{ job.onReady(job.ent); }catch(e){}
      else if(ok&&job.el&&job.el.isConnected&&(!Fit.on||Fit.inNear(job.el))) this.swapPage(job.el, job.ent, job.cssW||this.cssWOf(job.el));
      try{ memTrim(); }catch(e){}
    }).catch(()=>{}).finally(finish); },
  _pageIsNear(ent){ if(!ent) return false; if(typeof Fit==='undefined'||!Fit.on) return true;
    const w=Fit.window&&Fit.window(); if(!w||!w.near) return false;
    return [...w.near].some(d=>+d.dataset.p===ent.page&&(!ent.cid||d.dataset.cid===ent.cid)); },
  async _bakeOne(ent,cssW){
    if(!ent||ent.gone||!this.want()) return false;
    dropSpareInks(ent);
    const src0=inksSrcForBake(ent); if(!src0||!(src0.width*src0.height)) return false;
    const w=cssW||src0.width, p=inksStrengthParams(this.strength());
    const key=p.amount+'|'+p.sigmaCss+'|tbl:'+p.toneStr+'|'+w+'|'+src0.width+'x'+src0.height;
    if(ent.inks&&ent.inksKey===key){ if(this._pageIsNear(ent)) return true; stripEnhanced(ent); return false; }
    let baked=null;
    try{ baked=await bakeInksAsync(src0,w,p.amount,p.sigmaCss,p.tone); }catch(e){ try{ baked=bakeInksCanvas(src0,w,p.amount,p.sigmaCss,toneFn(p.tone)); }catch(e2){ return false; } }
    if(!baked||ent.gone){ releaseCanvas(baked); return false; }
    // Keep the baked copy only on the most-visible page. A finished bake for a page you've scrolled past
    // must not sit in the cache beside the plain — that doubled Width-scroll memory past the budget.
    if(!this._pageIsNear(ent)){ releaseCanvas(baked); if(ent.inks&&!ent.inks.isConnected) stripEnhanced(ent); return false; }
    const was=ent.inks; ent.inks=baked; ent.inksKey=key; releaseCanvas(was); return true; },
  pageEls(){ return [...(R.viewEl||zoomer).querySelectorAll('.pg[data-p]')]; },
  entryOf(d){ const i=+d.dataset.p; if(!Number.isFinite(i)) return null; const half=d.dataset.half, w=+d.dataset.w, h=+d.dataset.h, fw=half?w*2:w;
    return (w&&h&&cacheGet(keyFor(i,fw,h,d.dataset.cid)))||cacheAny(i,d.dataset.cid); },
  cssWOf(d){ const half=d.dataset.half, w=+d.dataset.w; return half?w*2:(w||d.clientWidth||0); },
  showPreview(s){
    if(!this.want()||!readerEl) return;
    readerEl.classList.add('inks-dragging');
    const p=inksStrengthParams(s), p0=inksStrengthParams(this._shownAt==null?0.5:this._shownAt);
    const relC=(p0.contrast>0?p.contrast/p0.contrast:1), relB=(p0.brightness>0?p.brightness/p0.brightness:1);
    readerEl.style.setProperty('--inks-live-c', inksFmt(relC));
    readerEl.style.setProperty('--inks-live-b', inksFmt(relB));
    const lo=s<=0.5?0:50, hi=s<=0.5?50:100, t=s<=0.5?s/0.5:(s-0.5)/0.5;
    this.pageEls().forEach(d=>{
      const layer=d.querySelector('.inks-prev');
      if(layer&&layer.dataset.lo===String(lo)&&layer.dataset.hi===String(hi)){
        const b=layer.querySelector('canvas.inks-b'); if(b) b.style.opacity=String(t); return;
      }
      const ent=this.entryOf(d), prev=ent&&ent.inksPrev, ready=prev&&prev[lo]&&prev[hi];
      if(ready){ this.mountPreview(d, prev, lo, hi, t); d.classList.add('inks-live'); }
      else d.classList.remove('inks-live');
    }); },
  mountPreview(d, prev, lo, hi, t){
    const base=d.querySelector('canvas.inks-baked'); let layer=d.querySelector('.inks-prev');
    if(!layer){ layer=document.createElement('div'); layer.className='inks-prev'; d.appendChild(layer); }
    const paint=(c,src,half)=>{
      const sw=src.width, sh=src.height;
      if(half){ const hw=Math.ceil(sw/2); if(c.width!==hw||c.height!==sh){ c.width=hw; c.height=sh; } c.getContext('2d',{alpha:false}).drawImage(src,half==='R'?sw-hw:0,0,hw,sh,0,0,hw,sh); }
      else { if(c.width!==sw||c.height!==sh){ c.width=sw; c.height=sh; } c.getContext('2d',{alpha:false}).drawImage(src,0,0); }
      if(base){ c.style.left=base.style.left; c.style.top=base.style.top; c.style.width=base.style.width; c.style.height=base.style.height; }
    };
    let a=layer.querySelector('canvas.inks-a'), b=layer.querySelector('canvas.inks-b');
    if(!a){ a=document.createElement('canvas'); a.className='inks-a'; layer.appendChild(a); }
    if(!b){ b=document.createElement('canvas'); b.className='inks-b'; layer.appendChild(b); }
    const half=d.dataset.half||null;
    if(layer.dataset.lo!==String(lo)){ paint(a, prev[lo], half); layer.dataset.lo=String(lo); }
    if(layer.dataset.hi!==String(hi)){ paint(b, prev[hi], half); layer.dataset.hi=String(hi); }
    if(base){ a.style.left=b.style.left=base.style.left; a.style.top=b.style.top=base.style.top; a.style.width=b.style.width=base.style.width; a.style.height=b.style.height=base.style.height; }
    a.style.opacity='1'; b.style.opacity=String(t);
  },
  hidePreview(){ if(!readerEl) return; readerEl.classList.remove('inks-dragging');
    readerEl.style.removeProperty('--inks-live-c'); readerEl.style.removeProperty('--inks-live-b');
    this.pageEls().forEach(d=>{ d.classList.remove('inks-live'); const layer=d.querySelector('.inks-prev'); if(layer) layer.remove();
      d.querySelectorAll('canvas.inks-baked').forEach(c=>{ c.style.filter=''; c.style.opacity=''; }); }); },
  prepareAnchors(){ if(!this.want()||!R.comic) return;
    if(typeof Fit!=='undefined'&&Fit.on&&Math.abs(Fit.vy)>0.2) return;  // mid-scroll: don't pile slider-preview bitmaps
    const els=(typeof Fit!=='undefined'&&Fit.on&&Fit._win&&Fit._win.near)?[...Fit._win.near]:this.pageEls();
    els.forEach(d=>this.prepareOne(d)); },
  prepareOne(d){ const ent=this.entryOf(d); if(!ent||!ent.canvas||ent.inksPrevBusy) return; const src=inksBase(ent), cssW=this.cssWOf(d)||src.width;
    if(ent.inksPrev&&ent.inksPrevKey===cssW+'|'+src.width+'x'+src.height) return;
    ent.inksPrevBusy=true;
    this._anchorQ=this._anchorQ.catch(()=>{}).then(()=>this._bakeAnchors(ent,cssW)).finally(()=>{ ent.inksPrevBusy=false; }); },
  async _bakeAnchors(ent,cssW){
    const src0=inksBase(ent), key=cssW+'|'+src0.width+'x'+src0.height;
    if(ent.inksPrev&&ent.inksPrevKey===key) return;
    await afterFrame();
    if(ent.inksPrev&&ent.inksPrevKey===key) return;
    const src=src0, max=720, scale=Math.min(1, max/Math.max(src.width,src.height));
    let small=src, own=false;
    if(!(src.width*src.height)) return;
    if(scale<1){ small=document.createElement('canvas'); small.width=Math.max(1,Math.round(src.width*scale)); small.height=Math.max(1,Math.round(src.height*scale));
      own=true; try{ ctx2d(small,{alpha:false}).drawImage(src,0,0,small.width,small.height); }catch(e){ freeCanvas(small); return; } }
    const prevCss=cssW*(small.width/src.width);
    const jobs=[{k:0,s:0},{k:50,s:0.5},{k:100,s:1}].map(({k,s})=>{ const p=inksStrengthParams(s); return {k, amount:p.amount, sigmaCss:p.sigmaCss, tone:p.tone}; });
    try{
      const parts=await bakeInksManyAsync(small,prevCss,jobs);
      if(own) freeCanvas(small);
      const oldPrev=ent.inksPrev?Object.values(ent.inksPrev):[];
      ent.inksPrev={}; parts.forEach(({k,c})=>{ ent.inksPrev[k]=c; }); ent.inksPrevKey=key; oldPrev.forEach(releaseCanvas);
      if(ent.gone){ const cs=Object.values(ent.inksPrev); ent.inksPrev=null; cs.forEach(releaseCanvas); return; }
      if(this._drag||this._deferBake) requestAnimationFrame(()=>this.showPreview(this.strength()));
    }catch(e){ if(own) freeCanvas(small); }
  },
  commitBake(){ const gen=++this._gen, s=this.strength(); this._deferBake=true;
    const run=this._runBake(gen,s);
    this._bakeP=run.then(()=>{ if(this._gen===gen){ this._deferBake=this._drag; if(!this._drag){ this._shownAt=s; this.hidePreview(); } } }).catch(()=>{});
    return this._bakeP; },
  async _runBake(gen,s){
    await new Promise(r=>requestAnimationFrame(()=>r()));
    if(this._gen!==gen) return;
    const p=inksStrengthParams(s);
    const els=this.pageEls().filter(d=>d.querySelector('canvas.inks-baked')&&d.dataset.p!=null&&+d.dataset.p<R.n);
    for(const d of els){
      if(this._gen!==gen) return;
      const ent=this.entryOf(d); if(!ent||!ent.canvas) continue;
      const src=inksBase(ent);
      const cssW=this.cssWOf(d)||src.width;
      const key=p.amount+'|'+p.sigmaCss+'|tbl:'+p.toneStr+'|'+cssW+'|'+src.width+'x'+src.height;
      if(!(ent.inks&&ent.inksKey===key)){
        let baked=null;
        const bsrc=inksSrcForBake(ent);
        try{ baked=await bakeInksAsync(bsrc,cssW,p.amount,p.sigmaCss,p.tone); }catch(e){ const tbl=p.tone; baked=bakeInksCanvas(bsrc,cssW,p.amount,p.sigmaCss,x=>{ x=x<0?0:x>1?1:x; const last=tbl.length-1, i=x*last, lo=Math.min(last-1,Math.floor(i)), t=i-lo; return tbl[lo]*(1-t)+tbl[lo+1]*t; }); }
        if(this._gen!==gen){ if(baked) freeCanvas(baked); return; }
        if(ent.gone){ releaseCanvas(baked); continue; }
        const was=ent.inks; ent.inks=baked; ent.inksKey=key; releaseCanvas(was);
      }
      if(!this._drag) this.swapPage(d, ent, cssW);
    }
  },
  swapPage(d,ent,cssW){
    if(!d||!d.isConnected||!ent||!(ent.inks&&ent.inks.width)) return;
    const half=d.dataset.half||null, w=+d.dataset.w, h=+d.dataset.h, align=d.dataset.a||'c';
    const src={canvas:ent.inks};
    let c; try{ c=half?halfCopy(src,half):((ent.inks.isConnected)?copyOf(src):adoptCanvas(src)); }catch(e){ return; }
    c.classList.add('inks-baked');
    placeCanvas(c,w||d.clientWidth,h||d.clientHeight,align);
    const olds=[...d.querySelectorAll('canvas:not(.tile):not(.inks-a):not(.inks-b),img.pg-ph,.phn')].filter(x=>x!==c);
    const heavy=typeof Fit!=='undefined'&&Fit.on&&(Math.abs(Fit.vy)>0.15||livePx()>CANVAS_BUDGET*0.7);
    const fade=!heavy&&olds.some(x=>x.tagName==='CANVAS');
    d.classList.remove('loading'); delete d.dataset.ph;
    if(fade){ c.classList.add('up-in'); d.prepend(c); requestAnimationFrame(()=>requestAnimationFrame(()=>c.classList.add('on')));
      const done=()=>{ if(done._o) return; done._o=1; olds.forEach(o=>{ if(o.parentNode===d) o.remove(); if(o.tagName==='CANVAS') releaseCanvas(o); }); c.classList.remove('up-in','on'); reapBitmaps(); };
      c.addEventListener('transitionend',done,{once:true}); setTimeout(done,420); }
    else { d.prepend(c); olds.forEach(o=>{ o.remove(); if(o.tagName==='CANVAS') releaseCanvas(o); }); reapBitmaps(); }
    if(typeof PageTop!=='undefined') PageTop.soon();
  }
};
Inks.sync();
{
  const sl=$('#rInksStrength'), row=$('#inksRow');
  const peek=e=>{ e.stopPropagation(); clearTimeout(R.uiT); };
  if(row){ row.addEventListener('pointerdown',peek); row.addEventListener('touchstart',peek,{passive:true}); }
  if(sl){
    sl.addEventListener('pointerdown',e=>{ peek(e); Inks._drag=true; Inks._deferBake=true; });
    sl.addEventListener('touchstart',peek,{passive:true});
    sl.addEventListener('input',()=>{ Inks.live(Number(sl.value)/100); });
    sl.addEventListener('change',()=>Inks.endDrag());
    sl.addEventListener('pointerup',()=>Inks.endDrag());
    sl.addEventListener('pointercancel',()=>Inks.endDrag());
  }
}

/* ================= v63: Fit width (continuous vertical scroll) ================= */
/* v67: 1-up splits a wide scanned two-page image into halves, each at full width */
const Fit={
  on:false, cur:0, curH:null, io:null, lock:false, pins:new Set(), _trimRaf:0, _idleT:0, _y0:0, _t0:0, vy:0, dir:1, KEEP:2, AHEAD:4, BEHIND:2,
  chain:[], _extending:false,
  want(){ return store.get('fitWidth',false)===true; },
  wantSingle(){ return store.get('fitSingle',false)===true; },
  bookOf(cid){ if(!cid) return this.chain&&this.chain.find(b=>R.comic&&b.comic.id===R.comic.id)||this.chain&&this.chain[0]||currentBook();
    return (this.chain||[]).find(b=>b.comic.id===cid)||null; },
  currentBook(){ return this.bookOf(R.comic&&R.comic.id)||currentBook(); },
  isWideOf(b,i){ const n=b&&b.n!=null?b.n:R.n, asp=b&&b.aspects||R.aspects; return i<n&&(asp[i]||0)>SPREAD_AR; },
  isWide(i){ return this.isWideOf(this.currentBook(),i); },
  hasWide(){ const b=this.currentBook(); return (b.seq||R.seq||[]).some(i=>this.isWideOf(b,i)); },
  items(){ const books=(this.on&&this.chain&&this.chain.length)?this.chain:[currentBook()];
    const out=[], split=this.wantSingle();
    books.forEach((b,bi)=>{ const cid=b.comic&&b.comic.id, seq=b.seq||[], n=b.n!=null?b.n:R.n;
      if(bi) out.push({kind:'div',p:-1,h:null,book:b,cid,title:b.comic.title});
      for(const i of seq){ if(split&&this.isWideOf(b,i)) (R.rtl?['R','L']:['L','R']).forEach(h=>out.push({kind:'pg',p:i,h,book:b,cid}));
        else out.push({kind:'pg',p:i,h:null,book:b,cid}); }
    });
    const last=books[books.length-1], nx=last&&nextIssue(last.comic);
    if(last) out.push({kind:'end',p:last.n,h:null,book:last,cid:last.comic&&last.comic.id,end:true,next:nx||null});
    return out; },
  units(){ const cid=R.comic&&R.comic.id, b=this.currentBook(), n=b&&b.n!=null?b.n:R.n;
    return this.items().filter(x=>x.kind!=='div'&&x.cid===cid&&x.p<n); },
  unitIndex(){ const u=this.units(); const i=u.findIndex(x=>x.p===this.cur&&(x.h||null)===(this.curH||null)); return i>=0?i:Math.max(0,u.findIndex(x=>x.p===this.cur)); },
  labelOf(p,h,book){ const b=book||this.currentBook(), n=b&&b.n!=null?b.n:R.n; if(p>=n) return '';
    if(this.wantSingle()){ const cid=b.comic&&b.comic.id, k=this.items().filter(x=>x.kind!=='div'&&x.cid===cid&&x.p<n).findIndex(x=>x.p===p&&(x.h||null)===(h||null)); return k>=0?k+1:((b.seq||R.seq).indexOf(p)+1||p+1); }
    const seq=b.seq||R.seq||[]; const k=seq.indexOf(p); return (k>=0?k:p)+1; },
  sync(){ const b=$('#rFit'); if(!b) return; b.classList.toggle('on',this.on); b.setAttribute('aria-pressed',this.on?'true':'false'); },
  toggle(){ this.set(!this.on); },
  toggleSingle(){ store.set('fitSingle',!this.wantSingle());
    if(!this.on){ updateChrome(); return; }
    if(this.wantSingle()&&this.isWide(this.cur)&&!this.curH) this.curH=R.rtl?'R':'L';
    if(!this.wantSingle()) this.curH=null;
    this.build(); updateChrome(); saveSoon(); },
  set(on){ store.set('fitWidth',!!on); if(!R.comic||!R.doc){ this.sync(); return; } if(!!on===this.on){ this.sync(); return; } if(on) this.enter(); else this.leave(); },
  pageNow(){ if(this.on) return this.cur; const ps=pagesOf(R.views[R.vi]||[]).filter(p=>p!=null); return ps.length?ps[0]:(R.comic&&R.comic.page||0); },
  el(p,h,cid){ cid=cid||(R.comic&&R.comic.id); const root=zoomer;
    if(h){ const n=cid?root.querySelector('.pg[data-p="'+p+'"][data-half="'+h+'"][data-cid="'+cid+'"]'):null; if(n) return n;
      const m=root.querySelector('.pg[data-p="'+p+'"][data-half="'+h+'"]'); if(m) return m; }
    if(cid){ const n=root.querySelector('.pg[data-p="'+p+'"][data-cid="'+cid+'"]'); if(n) return n; }
    return root.querySelector('.pg[data-p="'+p+'"]'); },
  list(){ return this.items().filter(x=>x.kind!=='div').map(x=>x.p); },
  sizeOf(i,h,book){ const b=book||this.currentBook()||currentBook(), W=stage.clientWidth, asp=b.aspects||R.aspects, comic=b.comic||R.comic;
    const ar0=(asp[i]||(comic&&comic.aspect)||0.66)||0.66, ar=h?ar0/2:ar0; return {w:W,h:Math.max(1,Math.round(W/ar))}; },
  async enter(){ cancelFlipNow(); if(P.on){ P.on=false; P.key=null; panelUI(false); } resetZoom(false); freeHi();
    const keep=this.pageNow(), keepH=this.wantSingle()?((R.comic&&R.comic.half)||null):null; this.on=true; this.curH=keepH;
    if(R.doc&&R.comic) await classifyLeading(R.doc,R.comic,R.n);
    R.spread=false; R.half=false; buildViews();
    this.cur=R.seq.includes(keep)?keep:(R.seq.find(i=>i>=keep)??R.seq[0]??keep);
    this.resetChain(); R.vi=clamp(viewOfPage(this.cur),0,R.views.length-1);
    this.build(); this.sync(); updateChrome(); saveSoon(); },
  leave(){ const keep=this.cur; this.teardown(); this.on=false;
    R.spread=wantSpread(); R.half=wantHalf(); buildViews(); R.vi=clamp(viewOfPage(keep,this.curH),0,R.views.length-1);
    renderView(); this.sync(); },
  resetChain(){ this.dropExtraDocs(); this.chain=[currentBook()]; this._extending=false; },
  dropExtraDocs(){ const cur=R.doc; (this.chain||[]).forEach(b=>{ if(b.doc&&b.doc!==cur){ try{ b.doc.destroy(); }catch(e){} b.doc=null; } }); },
  teardown(){ if(this.io){ this.io.disconnect(); this.io=null; } if(this._trimRaf){ cancelAnimationFrame(this._trimRaf); this._trimRaf=0; } clearTimeout(this._idleT); this._idleT=0; this.vy=0; this.pins.forEach(k=>pinned.delete(k)); this.pins.clear(); stage.classList.remove('fitw'); if(this._onScroll) stage.removeEventListener('scroll',this._onScroll); this.lock=false; this.dropExtraDocs(); this.chain=[]; this._extending=false; },
  mkDiv(book){ const d=document.createElement('div'); d.className='fit-div'; d.dataset.cid=book.comic.id; d.dataset.div='1';
    d.innerHTML='<span>'+esc(book.comic.title||'Next issue')+'</span>'; return d; },
  mkPage(it){ const i=it.p, h=it.h, book=it.book||this.bookOf(it.cid)||currentBook(), r=this.sizeOf(i,h,book), d=document.createElement('div');
    d.className='pg loading'; d.dataset.p=i; d.dataset.cid=book.comic&&book.comic.id||''; if(h) d.dataset.half=h; if(it.end) d.dataset.end='1';
    d.style.width=r.w+'px'; d.style.height=r.h+'px'; pagePlaceholder(d,i,this.labelOf(i,h,book),d.dataset.cid); return d; },
  mkEnd(book,next){ const n=next||null, c=book.comic||{}, d=document.createElement('div');
    d.className='pg fit-end'; d.dataset.p=book.n; d.dataset.cid=c.id||''; d.dataset.end='1';
    d.style.width=stage.clientWidth+'px'; d.style.height=Math.round(Math.max(420,stage.clientHeight*.92))+'px';
    const no=n?issueNo(n.title):Infinity, go=n?((no!==Infinity)?'Continue to #'+no:'Continue to '+(n.title||'next issue')):'';
    d.innerHTML='<div class="fit-end-inner">'+
      '<div class="fit-end-kicker">End of issue</div>'+
      '<div class="fit-end-title">'+esc('End of '+(c.title||'this issue'))+'</div>'+
      (n?('<button type="button" class="pillbtn fit-end-go" id="fitEndNext" data-act="next">'+
        '<img class="fit-end-cover" alt="" aria-hidden="true">'+
        '<span class="fit-end-go-label">'+esc(go)+'</span></button>'):'')+
      '<button type="button" class="pillbtn ghost fit-end-lib" id="fitEndLib" data-act="library">Back to Library</button></div>';
    if(n){ const img=d.querySelector('.fit-end-cover'); const u=typeof cover==='function'?cover(n):''; if(u) img.src=u;
      else nextCover(n,240,360).then(cv=>{ if(!d.isConnected||!cv) return; img.src=cv.toDataURL('image/jpeg',.82); }).catch(()=>{}); }
    d.addEventListener('pointerdown',e=>{ if(e.target.closest&&e.target.closest('[data-act]')) e.stopPropagation(); },true);
    d.addEventListener('click',e=>{ const act=e.target.closest&&e.target.closest('[data-act]'); if(!act) return;
      e.preventDefault(); e.stopPropagation();
      if(act.dataset.act==='library'){ const b=$('#rBack'); if(b) b.click(); }
      else if(act.dataset.act==='next') this.continueNext(); });
    return d; },
  async continueNext(){ if(!this.on||this._extending) return; const last=(this.chain||[])[this.chain.length-1], nxt=last&&nextIssue(last.comic); if(!nxt) return;
    const btn=$('#fitEndNext'); if(btn) btn.disabled=true;
    await this.extend(1);
    const div=R.viewEl&&R.viewEl.querySelector('.fit-div[data-cid="'+(nxt.id||'')+'"]');
    if(div){ this.lock=true; stage.scrollTop=div.offsetTop; this.lock=false; }
    this.fillVisible(); if(typeof this.onScroll==='function') this.onScroll(); },
  build(){ if(this.io){ this.io.disconnect(); this.io=null; } if(this._onScroll) stage.removeEventListener('scroll',this._onScroll);
    if(!this.chain||!this.chain.length) this.resetChain();
    stage.classList.add('fitw'); zoomer.style.transform=''; zoomer.classList.remove('anim');
    const view=document.createElement('div'); view.className='view strip';
    this.items().forEach(it=>{ view.appendChild(it.kind==='div'?this.mkDiv(it.book):it.kind==='end'?this.mkEnd(it.book,it.next):this.mkPage(it)); });
    const oldView=R.viewEl; zoomer.replaceChildren(view); R.viewEl=view; releaseTree(oldView);
    this.io=new IntersectionObserver(es=>es.forEach(en=>{ if(en.isIntersecting){ if(this.inKeep(en.target)) this.fill(en.target); } else if(!this.inKeep(en.target)) this.vacate(en.target); }),{root:stage,rootMargin:'20% 0px',threshold:0});
    view.querySelectorAll('.pg').forEach(d=>this.io.observe(d));
    this._onScroll=()=>this.onScroll(); stage.addEventListener('scroll',this._onScroll,{passive:true});
    this.lock=true; const el=this.el(this.cur,this.curH,R.comic&&R.comic.id); if(el) stage.scrollTop=el.offsetTop; this.lock=false; this.fillVisible(); this.trimSoon(); this.extendSoon(); },
  relayout(){ if(!this.on||!R.viewEl) return;
    const want=this.items(), have=[...R.viewEl.children].map(d=>d.classList.contains('fit-div')?{kind:'div',cid:d.dataset.cid}:(d.classList.contains('fit-end')||d.dataset.end)?{kind:'end',cid:d.dataset.cid,p:+d.dataset.p}:{kind:'pg',p:+d.dataset.p,h:d.dataset.half||null,cid:d.dataset.cid});
    const same=want.length===have.length&&want.every((x,i)=>x.kind===(have[i].kind||'pg')&&(x.cid||'')===(have[i].cid||'')&&(x.kind==='div'||x.kind==='end'||(x.p===have[i].p&&(x.h||null)===(have[i].h||null))));
    if(!same){ this.build(); updateChrome(); return; }
    const el=this.el(this.cur,this.curH), frac=el?(stage.scrollTop-el.offsetTop)/Math.max(1,el.offsetHeight):0;
    want.forEach(it=>{ if(it.kind==='div') return; if(it.kind==='end'){ const d=this.el(it.p,null,it.cid); if(d){ d.style.width=stage.clientWidth+'px'; d.style.height=Math.round(Math.max(420,stage.clientHeight*.92))+'px'; } return; } const d=this.el(it.p,it.h,it.cid), r=this.sizeOf(it.p,it.h,it.book); if(!d) return; d.style.width=r.w+'px'; d.style.height=r.h+'px'; const cv=d.querySelector('canvas:not(.tile)'); if(cv) placeCanvas(cv,r.w,r.h,'c'); });
    this.lock=true; const n=this.el(this.cur,this.curH); if(n) stage.scrollTop=n.offsetTop+frac*n.offsetHeight; this.lock=false; this.fillVisible(); updateChrome(); },
  fill(d,prio){ if(!d||!d.isConnected||d.classList.contains('fit-div')||d.classList.contains('fit-end')||d.dataset.end) return; const i=+d.dataset.p, h=d.dataset.half||null, r=this.sizeOf(i,h,this.bookOf(d.dataset.cid));
    if(!this.inKeep(d)) return;   // v84/v85: only the lookahead window holds bitmaps
    const cv=d.querySelector('canvas:not(.tile)');
    if(d.dataset.w==String(r.w)&&d.dataset.h==String(r.h)&&cv&&cv.width>0&&!d.dataset.interim&&!d.classList.contains('loading')){
      if(Inks.want()&&this.inNear(d)){ const ent=Inks.entryOf(d); if(ent&&!inksReady(ent,h?r.w*2:r.w)) Inks.ensure(ent,h?r.w*2:r.w,{el:d,prio:prio||1}); }
      return; }
    fillPage(d,i,r.w,r.h,'c',prio||0,h); },
  vacate(d){ if(!d||d.classList.contains('fit-end')||d.dataset.end) return; if(+d.dataset.p===this.cur&&(d.dataset.half||null)===(this.curH||null)) return;
    if(this.inKeep(d)) return;   // v85: never drop a page that's still in the lookahead window (IO used to)
    if(!d.querySelector('canvas')&&d.classList.contains('loading')&&d.querySelector('img.pg-ph,.phn')) return;
    const gone=[...d.querySelectorAll('canvas,.phn,img.pg-ph,.inks-prev')]; gone.forEach(x=>x.remove()); gone.forEach(x=>{ if(x.tagName==='CANVAS') releaseCanvas(x); else releaseTree(x); }); d.classList.remove('inks-live');
    delete d.dataset.interim; delete d.dataset.hi; delete d.dataset.w; delete d.dataset.h;
    pagePlaceholder(d,+d.dataset.p,this.labelOf(+d.dataset.p,d.dataset.half||null,this.bookOf(d.dataset.cid)),d.dataset.cid);
    const p=+d.dataset.p, cid=d.dataset.cid;
    for(const [k,e] of [...cache]){ if(e.page===p&&(!cid||e.cid===cid||k.startsWith(cid+'|'))&&!pinned.has(k)){ cache.delete(k); cachePx-=e.px; freeEntry(e); } }
  },
  fillVisible(){ if(!R.viewEl) return; this.prefetch(); },
  /* ---- v84/v87: bounded memory in continuous scroll ----
     Always keep full-res plains for visible ±2 (and at least 2 behind). Ahead can grow with flick speed.
     Enhanced copies (Inks) stay on the most-visible page only. Thumbs are a brief fallback, never left on a visible page at rest. */
  span(){ const fast=Math.abs(this.vy)>1.15; const ahead=fast?6:(Math.abs(this.vy)>.55?5:this.AHEAD), behind=Math.max(2,this.BEHIND);
    return this.dir>=0?{ahead,behind}:{ahead:behind,behind:ahead}; },
  window(){ const out={vis:[],keep:new Set(),near:new Set(),lo:0,hi:-1,els:[],ahead:this.AHEAD,behind:this.BEHIND}; if(!R.viewEl) return out;
    const els=[...R.viewEl.querySelectorAll('.pg')], y0=stage.scrollTop, y1=y0+stage.clientHeight; out.els=els;
    let a=-1,b=-1; els.forEach((d,i)=>{ const t=d.offsetTop, bt=t+d.offsetHeight; if(bt>y0&&t<y1){ out.vis.push(d); if(a<0) a=i; b=i; } });
    if(a<0){ const k=Math.max(0,els.indexOf(this.el(this.cur,this.curH))); a=b=Math.max(0,k); }
    const sp=this.span(); out.ahead=sp.ahead; out.behind=sp.behind;
    const back=Math.max(2, this.dir>=0?sp.behind:sp.ahead), fwd=Math.max(2, this.dir>=0?sp.ahead:sp.behind);
    out.lo=Math.max(0,a-back); out.hi=Math.min(els.length-1,b+fwd);
    const maxKeep=6;
    while(out.hi-out.lo+1>maxKeep){ if(this.dir>=0){ if(out.hi>b+2) out.hi--; else if(out.lo<a-2) out.lo++; else break; }
      else { if(out.lo<a-2) out.lo++; else if(out.hi>b+2) out.hi--; else break; } }
    for(let i=out.lo;i<=out.hi;i++) out.keep.add(els[i]);
    // Enhanced copies (Inks bake) only on the most-visible page; the rest of the keep window stays a cheap plain.
    let best=null,bestH=-1;
    (out.vis.length?out.vis:[els[a]].filter(Boolean)).forEach(d=>{ const t=d.offsetTop, ov=Math.min(t+d.offsetHeight,y1)-Math.max(t,y0); if(ov>bestH){ bestH=ov; best=d; } });
    if(best) out.near.add(best);
    this._win=out; return out; },
  inKeep(d){ const w=this.window(); return !!(w&&w.keep&&w.keep.has(d)); },
  inNear(d){ const w=this.window(); return !!(w&&w.near&&w.near.has(d)); },
  keyOf(d){ const i=+d.dataset.p, h=d.dataset.half||null, r=this.sizeOf(i,h,this.bookOf(d.dataset.cid)); return keyFor(i,h?r.w*2:r.w,r.h,d.dataset.cid); },
  // fire as soon as the finger moves — don't wait for scroll-end
  prefetch(){ if(!this.on||!R.viewEl) return; const w=this.window();
    w.vis.forEach(d=>{ if(!d.querySelector('canvas:not(.tile)')) this.fill(d,0); });
    w.keep.forEach(d=>{ const dist=w.els.indexOf(d)-(w.vis.length?w.els.indexOf(w.vis[0]):0); this.fill(d, Math.max(0,Math.abs(dist)));
      const i=+d.dataset.p, cid=d.dataset.cid, b=this.bookOf(cid); if(i<(b&&b.n!=null?b.n:R.n)) scheduleThumb(i,cid); });
    // thumbs a little further still, so a fast flick has something other than black
    for(let i=w.hi+1;i<=Math.min(w.els.length-1,w.hi+3);i++){ const el=w.els[i], p=+el.dataset.p, cid=el.dataset.cid, b=this.bookOf(cid); if(p<(b&&b.n!=null?b.n:R.n)) scheduleThumb(p,cid); }
    if(typeof Inks!=='undefined'&&Inks.want()&&Inks.retarget){ const keepP=new Set(), visP=new Set(); w.keep.forEach(d=>keepP.add(+d.dataset.p)); w.vis.forEach(d=>visP.add(+d.dataset.p)); Inks.retarget(keepP,visP);
      // Worker bake-ahead for the next page in the scroll direction; the result is kept only if that page is on screen when it finishes.
      const mid=w.vis.length?w.els.indexOf(w.vis[this.dir>=0?w.vis.length-1:0]):w.lo;
      const nxt=w.els[mid+(this.dir>=0?1:-1)];
      if(nxt&&w.keep.has(nxt)){ const ent=Inks.entryOf(nxt), r=this.sizeOf(+nxt.dataset.p,nxt.dataset.half||null,this.bookOf(nxt.dataset.cid)); if(ent&&!inksReady(ent,nxt.dataset.half?r.w*2:r.w)) Inks.ensure(ent,nxt.dataset.half?r.w*2:r.w,{el:nxt,prio:2}); }
    }
  },
  // Neighbours in the keep window stay as one cheap bitmap (plain, or a CSS Inks approx). Full Inks/Sharpen/AI stay on the most-visible page only.
  plainLookahead(w){ w=w||this._win; if(!w) return;
    w.keep.forEach(d=>{
      if((w.near&&w.near.has(d))||(w.vis&&w.vis.includes(d))) return;
      const ent=(typeof Inks!=='undefined'&&Inks.entryOf)?Inks.entryOf(d):null;
      if(!ent||!ent.canvas||!ent.canvas.width) return;
      const cv=d.querySelector('canvas:not(.tile):not(.inks-a):not(.inks-b)');
      const enhanced=cv&&(cv===ent.inks||(cv.classList&&cv.classList.contains('inks-baked')));
      if(enhanced){
        const width=+d.dataset.w, height=+d.dataset.h, align=d.dataset.a||'c', half=d.dataset.half||null;
        const src={canvas:ent.canvas};
        let c; try{ c=half?halfCopy(src,half):adoptCanvas(src); }catch(e){ c=null; }
        if(c){
          if(typeof Inks!=='undefined'&&Inks.want()) c.classList.add('inks-approx');
          placeCanvas(c,width||d.clientWidth,height||d.clientHeight,align);
          const olds=[...d.querySelectorAll('canvas:not(.tile):not(.inks-a):not(.inks-b),.phn,img.pg-ph')].filter(x=>x!==c);
          d.prepend(c); olds.forEach(o=>{ o.remove(); if(o.tagName==='CANVAS') releaseCanvas(o); });
        }
      }
      stripEnhanced(ent);
    });
    reapBitmaps(); },
  // A low-res thumb is only a brief fallback. At rest (and whenever a visible page is still a thumb), re-render full-res right away.
  refillVisible(){ if(!this.on||!R.viewEl) return; const w=this.window();
    const need=d=>!d||d.classList.contains('loading')||d.querySelector('img.pg-ph,.phn')||!d.querySelector('canvas:not(.tile)');
    w.vis.forEach(d=>{ if(need(d)) this.fill(d,0); });
    w.keep.forEach(d=>{ if(need(d)) this.fill(d, w.vis.includes(d)?0:1); }); },
  trimSoon(){ if(!this._trimRaf) this._trimRaf=requestAnimationFrame(()=>{ this._trimRaf=0; this.trim(false); }); },
  trimIdle(){ clearTimeout(this._idleT); this._idleT=setTimeout(()=>{ this._idleT=0; this.vy=0; this.trim(true); },180); },
  trim(release){ if(!this.on||!R.viewEl) return; const w=this.window();
    // The pin set is the current keep window only — leftover page-turn pins must not protect far pages.
    pinned.clear(); this.pins.clear();
    w.keep.forEach(d=>{ const k=this.keyOf(d); this.pins.add(k); pinned.add(k); });
    const keepP=new Set(), visP=new Set(), nearP=new Set();
    const pk=d=>(d.dataset.cid||'')+'|'+d.dataset.p;
    w.keep.forEach(d=>keepP.add(+d.dataset.p)); w.vis.forEach(d=>visP.add(+d.dataset.p)); w.near.forEach(d=>nearP.add(pk(d)));
    // v85: always vacate outside the lookahead window, even mid-scroll, so a long flick cannot pile up every page's bitmap.
    // Enhanced copies (Inks / Sharpen / AI) stay only on nearby pages (visible ±2). Never pin-only-visible (that evicted lookahead and left black pages).
    w.els.forEach(d=>{ if(!w.keep.has(d)&&(d.querySelector('canvas')||d.dataset.interim)) this.vacate(d); });
    const keepK=new Set(); w.keep.forEach(d=>keepK.add(this.keyOf(d)));
    dropJobs(j=>j.kind==='page'&&!keepK.has(j.key));
    cache.forEach(dropAnchors);
    cache.forEach(e=>{
      if(e.page!=null&&!nearP.has((e.cid||'')+'|'+e.page)&&!nearP.has('|' + e.page)) stripEnhanced(e);
    });
    reapBitmaps();
    this.plainLookahead(w);
    if(typeof Inks!=='undefined'&&Inks.retarget) Inks.retarget(keepP,visP);
    this.prefetch();
    if(release) this.refillVisible();
    memTrim(); },
  // memory is still over budget: release off-screen pages' bitmaps, farthest from the screen first
  shed(lim){ if(!R.viewEl) return; const w=this.window(); const vis=new Set(w.vis);
    const mid=w.vis.length?w.els.indexOf(w.vis[0]):0;
    const a=w.vis.length?w.els.indexOf(w.vis[0]):w.lo, b=w.vis.length?w.els.indexOf(w.vis[w.vis.length-1]):w.hi;
    const pad=new Set(); for(let i=Math.max(0,a-2);i<=Math.min(w.els.length-1,b+2);i++) pad.add(w.els[i]);
    cache.forEach(dropAnchors);
    // Evict enhanced copies first, farthest pages first, so plains for vis±2 stay.
    const far=w.els.map((d,i)=>({d,dist:Math.abs(i-mid)})).sort((a,b)=>b.dist-a.dist);
    for(const {d} of far){ if(livePx()<=lim) return; const ent=(typeof Inks!=='undefined'&&Inks.entryOf)&&Inks.entryOf(d); if(ent) stripEnhanced(ent); }
    if(livePx()>lim) cache.forEach(e=>{ if(livePx()<=lim) return; stripEnhanced(e); });
    const evict=list=>{
      for(const {d} of list){ if(livePx()<=lim) return true; const p=+d.dataset.p, cid=d.dataset.cid;
        for(const [k,e] of [...cache]){ if(e.page===p&&(!cid||e.cid===cid||k.startsWith(cid+'|'))){ pinned.delete(k); this.pins.delete(k); cache.delete(k); cachePx-=e.px; freeEntry(e); } }
        const keep=this.inKeep; this.inKeep=()=>false; try{ this.vacate(d); } finally{ this.inKeep=keep; } }
      return livePx()<=lim;
    };
    reapBitmaps(); if(livePx()<=lim) return;
    // Plains outside vis±2, farthest first. Never vacate a page that's on screen.
    const farPlain=w.els.map((d,i)=>({d,i,dist:Math.abs(i-mid)})).filter(x=>!vis.has(x.d)&&!pad.has(x.d)&&x.d.querySelector('canvas')).sort((a,b)=>b.dist-a.dist);
    if(evict(farPlain)) return;
    // Still over budget (Inks bake, WebKit cap): drop the ±2 edges, ahead first, so visible pages (and at least one behind) stay full-res.
    const edge=w.els.map((d,i)=>({d,i,dist:Math.abs(i-mid)})).filter(x=>!vis.has(x.d)&&x.d.querySelector('canvas'))
      .sort((a,b)=>{ const aAhead=this.dir>=0?a.i>mid:a.i<mid, bAhead=this.dir>=0?b.i>mid:b.i<mid; if(aAhead!==bAhead) return aAhead?-1:1; return b.dist-a.dist; });
    evict(edge); },
  onScroll(){ if(this.lock||!this.on||!R.viewEl) return;
    hideUI();
    const now=performance.now(), yTop=stage.scrollTop;
    if(this._t0){ const dt=Math.max(8,now-this._t0), dy=yTop-this._y0; this.vy=this.vy*0.4+(dy/dt)*0.6; if(Math.abs(dy)>2) this.dir=dy>=0?1:-1; }
    this._t0=now; this._y0=yTop;
    this.prefetch(); this.trimSoon(); this.trimIdle(); this.extendSoon(); reapBitmaps(); if(typeof PageTop!=='undefined') PageTop.soon();   // v85: start loading the next pages on the first scroll tick
    const y=yTop+Math.min(56,stage.clientHeight*.1);
    let cur=null; R.viewEl.querySelectorAll('.pg').forEach(d=>{ if(d.offsetTop<=y) cur=d; });
    if(!cur) return; const p=+cur.dataset.p, h=cur.dataset.half||null, cid=cur.dataset.cid;
    if(cid&&R.comic&&cid!==R.comic.id){ this.adopt(cid,p,h); return; }
    if(p===this.cur&&(h||null)===(this.curH||null)) return;
    this.cur=p; this.curH=h; R.vi=clamp(viewOfPage(p<R.n?p:R.n),0,R.views.length-1); updateChrome(); saveSoon(); },
  goTo(p,h,cid){ if(!this.on) return; cid=cid||(R.comic&&R.comic.id);
    if(cid&&R.comic&&cid!==R.comic.id){ const b=this.bookOf(cid); if(b){ this.adopt(cid,p,h); const el=this.el(this.cur,this.curH,cid); if(el){ this.lock=true; stage.scrollTop=el.offsetTop; this.lock=false; } this.fillVisible(); return; } }
    const q=p>=R.n?R.n:(R.seq.includes(p)?p:(R.seq.find(i=>i>=p)??R.seq[R.seq.length-1]??0));
    let hh=null;
    if(this.wantSingle()&&this.isWide(q)&&q<R.n){ const ord=R.rtl?['R','L']:['L','R']; hh=(h&&ord.includes(h))?h:(this.cur===q&&this.curH&&ord.includes(this.curH)?this.curH:ord[0]); }
    this.cur=q; this.curH=hh; R.vi=clamp(viewOfPage(q),0,R.views.length-1);
    this.lock=true; const el=this.el(q,hh,cid); if(el) stage.scrollTop=el.offsetTop; this.lock=false; this.fillVisible(); updateChrome(); saveSoon(); },
  step(dir){ if(!this.on) return; const L=this.items().filter(x=>x.kind!=='div'), cid=R.comic&&R.comic.id;
    const k=Math.max(0,L.findIndex(x=>x.p===this.cur&&(x.h||null)===(this.curH||null)&&(!cid||x.cid===cid))); const t=L[clamp(k+dir,0,L.length-1)]; if(!t) return; this.goTo(t.p,t.h,t.cid); },
  // v94: never auto-prepend earlier issues (that scroll-anchor restore jumped readers back several issues)
  // and never auto-append the next issue — the end card asks first, then continueNext() calls extend(1).
  extendSoon(){},
  async extend(dir){ if(this._extending||!this.on||dir<0) return; dir=1;
    const edge=dir>0?(this.chain||[])[this.chain.length-1]:(this.chain||[])[0]; if(!edge) return;
    const nxt=dir>0?nextIssue(edge.comic):prevIssue(edge.comic); if(!nxt) return;
    if((this.chain||[]).some(b=>b.comic.id===nxt.id)) return;
    this._extending=true;
    try{ const book=await this.loadBook(nxt); if(!this.on||!R.viewEl) { try{ book.doc.destroy(); }catch(e){} return; }
      if((this.chain||[]).some(b=>b.comic.id===book.comic.id)){ try{ book.doc.destroy(); }catch(e){} return; }
      if(dir>0) this.appendBook(book); else this.prependBook(book);
    }catch(e){ console.warn('fit extend',e); }
    finally{ this._extending=false; } },
  async loadBook(c){ const doc=await openPdf(new IDBSource(c.id,c.size)); const n=doc.numPages;
    let aspects; if(Array.isArray(c.ars)&&c.ars.length===n) aspects=c.ars.slice();
    else { aspects=[]; for(let i=0;i<n;i++){ const pg=await doc.getPage(i+1), vp=pg.getViewport({scale:1}); aspects.push(+(vp.width/vp.height).toFixed(4)); } c.ars=aspects; }
    if(c.pages!==n) c.pages=n;
    await classifyLeading(doc,c,n);
    const {skip,seq}=applySeq(c,n,{lead:true});
    return {comic:c,doc,n,aspects,seq,skip}; },
  appendBook(book){ const prev=this.chain[this.chain.length-1];
    if(prev&&R.viewEl) [...R.viewEl.querySelectorAll('.pg[data-end="1"][data-cid="'+prev.comic.id+'"]')].forEach(d=>{ if(this.io) try{ this.io.unobserve(d); }catch(e){} d.remove(); });
    this.chain.push(book);
    const frag=document.createDocumentFragment(); frag.appendChild(this.mkDiv(book));
    this.items().filter(it=>it.cid===book.comic.id&&it.kind!=='div').forEach(it=>frag.appendChild(it.kind==='end'?this.mkEnd(it.book,it.next):this.mkPage(it)));
    R.viewEl.appendChild(frag);
    R.viewEl.querySelectorAll('.pg[data-cid="'+book.comic.id+'"]').forEach(d=>{ if(this.io) this.io.observe(d); });
    this._win=null; this.prefetch(); },
  prependBook(book){ const oldFirst=R.viewEl.firstChild, prevTop=oldFirst?oldFirst.offsetTop:0;
    this.chain.unshift(book);
    const frag=document.createDocumentFragment();
    this.items().filter(it=>it.kind!=='div'&&it.cid===book.comic.id).forEach(it=>frag.appendChild(this.mkPage(it)));
    const next=this.chain[1]; if(next) frag.appendChild(this.mkDiv(next));
    R.viewEl.insertBefore(frag, oldFirst);
    R.viewEl.querySelectorAll('.pg[data-cid="'+book.comic.id+'"]').forEach(d=>{ if(this.io) this.io.observe(d); });
    this.lock=true; const add=(oldFirst?oldFirst.offsetTop:0)-prevTop; stage.scrollTop=stage.scrollTop+add; this.lock=false;
    this._win=null; this.prefetch(); },
  adopt(cid,p,h){ const book=this.bookOf(cid); if(!book||!book.comic||!book.doc) return;
    const prev=R.comic;
    if(prev&&prev.id!==book.comic.id){
      const pi=(this.chain||[]).findIndex(b=>b.comic.id===prev.id), ni=(this.chain||[]).findIndex(b=>b.comic.id===book.comic.id);
      if(ni>pi){ const n=this.bookOf(prev.id); prev.page=Math.max(0,(n&&n.n||R.n)-1); prev.half=null; prev.progress=1; prev.lastRead=Date.now(); dbPut(prev).catch(()=>{}); }
      else saveNow();
    }
    R.comic=book.comic; R.doc=book.doc; R.n=book.n; R.aspects=book.aspects; R.seq=book.seq; R.skip=book.skip; R.next=nextIssue(book.comic);
    this.cur=p; this.curH=h||null;
    const t=$('#rTitle'); if(t) t.textContent=book.comic.title;
    try{ history.replaceState({r:book.comic.id},'','#/read/'+book.comic.id); }catch(e){}
    buildViews(); R.vi=clamp(viewOfPage(p<R.n?p:R.n),0,R.views.length-1);
    updateChrome(); saveSoon(); }
};

/* ================= v59: bag-and-board opening + paper curl ================= */
const useCurl=()=>store.get('pageTurn','swipe')==='curl'&&!reduced();
const Bag={on:false,to:0,skipAt:0,held:false,
  want(){ return store.get('bagOpen',true)!==false&&!reduced()&&!window.__crNoBag; },
  ateTap(){ return this.skipAt&&performance.now()-this.skipAt<500; },
  el(){ return $('#bagOpen'); },
  play(c,opts){
    opts=opts||{}; this.finish(true);
    if(!(opts.force||opts.hold!=null||this.want())) return false;
    const u=typeof cover==='function'?cover(c):''; if(!u&&opts.hold==null) return false;
    const el=this.el(); if(!el) return false;
    const img=el.querySelector('.bag-issue img'); if(img){ img.alt=c&&c.title||''; img.src=u||''; }
    el.classList.remove('hidden','out','fade','hold'); el.setAttribute('aria-hidden','false'); el.style.removeProperty('--bag-p');
    this.on=true; this.held=opts.hold!=null; this.skipAt=0;
    if(this.held){ el.classList.add('hold'); el.style.setProperty('--bag-p',String(opts.hold)); return true; }
    el.offsetWidth; el.classList.add('out');
    this.to=setTimeout(()=>this.land(),720);
    return true;
  },
  hold(c,p){ return this.play(c,{force:true,hold:p}); },
  land(){ if(!this.on||this.held) return; const el=this.el(); if(!el) return; el.classList.add('fade'); this.to=setTimeout(()=>this.finish(true),280); },
  skip(){ if(!this.on||this.held) return; this.skipAt=performance.now(); this.finish(true); },
  finish(){ clearTimeout(this.to); this.to=0; const el=this.el(); if(el){ el.classList.add('hidden'); el.classList.remove('out','fade','hold'); el.style.removeProperty('--bag-p'); el.setAttribute('aria-hidden','true'); const img=el.querySelector('.bag-issue img'); if(img) img.removeAttribute('src'); } this.on=false; this.held=false; } };
readerEl.addEventListener('pointerdown',()=>{ if(Bag.on&&!Bag.held) Bag.skip(); },true);

function rasterFace(el,w,h){
  const dpr=window.devicePixelRatio||1, c=document.createElement('canvas');
  c.width=Math.max(1,Math.round(w*dpr)); c.height=Math.max(1,Math.round(h*dpr));
  const ctx=c.getContext('2d',{alpha:false}); ctx.fillStyle='#f7f4ee'; ctx.fillRect(0,0,c.width,c.height);
  if(!el) return c;
  const off=(src)=>{ let l=0,t=0,n=src; while(n&&n!==el){ const sl=parseFloat(n.style.left), st=parseFloat(n.style.top); l+=Number.isFinite(sl)?sl:(n.offsetLeft||0); t+=Number.isFinite(st)?st:(n.offsetTop||0); n=n.parentElement; } return {l,t}; };
  const blit=(src,l,t,sw,sh)=>{ if(!src||!src.width||!src.height) return; const dw=(sw>0?sw:(src.width/dpr))*dpr, dh=(sh>0?sh:(src.height/dpr))*dpr; try{ ctx.drawImage(src,0,0,src.width,src.height,l*dpr,t*dpr,dw,dh); }catch(e){} };
  el.querySelectorAll('canvas').forEach(src=>{ const o=off(src); blit(src,o.l,o.t,parseFloat(src.style.width),parseFloat(src.style.height)); });
  return c;
}
// v76: pre-blur the curl shadow once so the animation can change only transform and opacity
function makeCastTex(cssW,cssH){
  const dpr=window.devicePixelRatio||1, pad=8;
  const w=Math.max(1,Math.round((cssW+pad*2)*dpr)), h=Math.max(1,Math.round((cssH+pad*2)*dpr));
  const src=document.createElement('canvas'); src.width=w; src.height=h;
  const x=src.getContext('2d'); const g=x.createLinearGradient(pad*dpr,0,(cssW+pad)*dpr,0);
  g.addColorStop(0,'rgba(0,0,0,.36)'); g.addColorStop(1,'rgba(0,0,0,0)');
  x.fillStyle=g; x.fillRect(pad*dpr,pad*dpr,Math.max(1,cssW*dpr),Math.max(1,cssH*dpr));
  const out=document.createElement('canvas'); out.width=w; out.height=h;
  const o=out.getContext('2d'); o.filter='blur(7px)'; o.drawImage(src,0,0); o.filter='none';
  Object.assign(out.style,{position:'absolute',left:(-pad)+'px',top:(-pad)+'px',width:(cssW+pad*2)+'px',height:(cssH+pad*2)+'px',pointerEvents:'none'});
  out.classList.add('inks-baked'); return out;
}
// v77: a dim, mirrored verso for single-page turns (cream paper + a hint of the front, no PNG encode)
function paintVerso(el,w,h){
  const dpr=window.devicePixelRatio||1, c=document.createElement('canvas');
  c.width=Math.max(1,Math.round(w*dpr)); c.height=Math.max(1,Math.round(h*dpr));
  const x=c.getContext('2d',{alpha:false}); x.fillStyle='#f3eee4'; x.fillRect(0,0,c.width,c.height);
  if(el){ const src=rasterFace(el,w,h); x.save(); x.globalAlpha=.16; x.translate(c.width,0); x.scale(-1,1); x.drawImage(src,0,0,c.width,c.height); x.restore(); }
  Object.assign(c.style,{position:'absolute',left:'0',top:'0',width:w+'px',height:h+'px'}); c.classList.add('inks-baked'); return c;
}
function versoFace(fromEl,r){
  const d=document.createElement('div'); d.className='face back verso'; d.style.width=r.w+'px'; d.style.height=r.h+'px'; d._r=r;
  d.append(paintVerso(fromEl,r.w,r.h));
  const s=document.createElement('div'); s.className='shade'; d.appendChild(s); d._s=s; return d;
}


/* ---- v61 peel geometry (pure; shared by startCurl and the test harness) ----
   The fold line is the perpendicular bisector of the grab segment G0 -> G: every point of the
   sheet nearer G0 than G has been carried over the fold. The turned part of the sheet is the
   mirror image of the turned region across that line, so the flap on screen is the reflection
   of the region, and its texture must be pre-mirrored the same way (see paint()). */
function peelGeom(fw,fh,g0,g){
  const dx=g.x-g0.x, dy=g.y-g0.y, len=Math.hypot(dx,dy);
  if(len<0.75) return null;
  const nx=dx/len, ny=dy/len, mx=(g0.x+g.x)/2, my=(g0.y+g.y)/2;
  const d=p=>(p[0]-mx)*nx+(p[1]-my)*ny;
  const clip=keepNeg=>{ const poly=[[0,0],[fw,0],[fw,fh],[0,fh]], out=[];
    for(let i=0;i<4;i++){ const a=poly[i], b=poly[(i+1)%4], da=d(a), db=d(b), ina=keepNeg?da<=0:da>=0, inb=keepNeg?db<=0:db>=0;
      if(ina) out.push(a);
      if(ina!==inb){ const t=da/(da-db); out.push([a[0]+(b[0]-a[0])*t, a[1]+(b[1]-a[1])*t]); } }
    return out; };
  // reflection across the fold line as a CSS matrix (transform-origin 0 0): q = (I - 2 n n^T) p + 2 (M.n) n
  const mn=mx*nx+my*ny;
  const matrix=[1-2*nx*nx, -2*nx*ny, -2*nx*ny, 1-2*ny*ny, 2*mn*nx, 2*mn*ny];
  return {nx,ny,mx,my,turned:clip(true),rest:clip(false),matrix};
}
const polyCss=poly=>poly.length<3?'polygon(0px 0px,0px 0px,0px 0px)':'polygon('+poly.map(p=>p[0].toFixed(1)+'px '+p[1].toFixed(1)+'px').join(',')+')';

function startCurl(vdir){
  if(rotOn()){ R.rot=null; renderView(); }
  const fwd=R.rtl?vdir>0:vdir<0, t=R.vi+(fwd?1:-1); if(fwd&&t>=R.views.length&&R.next){ openNext(); return false; } if(t<0||t>=R.views.length) return false;
  flipBusy=true;
  dropLanding(); const cv=R.views[R.vi], tv=R.views[t], W=stage.clientWidth;
  { const th=halfOf(t), gt=geom(tv,th); visualPages(tv).forEach((p,j)=>{ if(p!=null) requestPage(p,th?gt[j].w*2:gt[j].w,gt[j].h,0).catch(()=>{}); }); }
  const wrap=document.createElement('div'); wrap.className='flip curl';
  let front,back,under=[],frontR,spine,hasBack=true,keepView=false;
  const fold=R.fold&&!R.half, single=(cv.length===1||tv.length===1)&&!fold, ch=halfOf(R.vi), th=halfOf(t);
  if(fold){
    const gc=geom(cv)[0], gt=geom(tv)[0], ci=cv[0], ti=tv[0];
    if(vdir<0){ const uL=halfFace(ci,gc,'L'), uR=halfFace(ti,gt,'R'); place(uL,uL._r); place(uR,uR._r); under=[uR]; wrap.append(uL,uR);
      front=halfFace(ci,gc,'R','front'); back=halfFace(ti,gt,'L','back'); frontR=front._r; spine=frontR.x;
      uR._s.style.background=grad(90,.6,.04); uL._s.style.background=grad(270,.5,.05); }
    else { const uL=halfFace(ti,gt,'L'), uR=halfFace(ci,gc,'R'); place(uL,uL._r); place(uR,uR._r); under=[uL]; wrap.append(uL,uR);
      front=halfFace(ci,gc,'L','front'); back=halfFace(ti,gt,'R','back'); frontR=front._r; spine=frontR.x+frontR.w;
      uL._s.style.background=grad(270,.6,.04); uR._s.style.background=grad(90,.5,.05); }
  } else if(!single){
    const g=geom(cv), [cL,cR]=visualPages(cv), [tL,tR]=visualPages(tv);
    // leave the staying neighbour in the current view (sharp, never a black hole); only the incoming page sits under the curl
    keepView=true;
    if(vdir<0){ const uR=face(tR,g[1],'l'); place(uR,g[1]); under=[uR]; wrap.append(uR);
      front=face(cR,g[1],'l','front'); back=face(tL,g[0],'r','back'); frontR=g[1]; spine=g[1].x;
      uR._s.style.background=grad(90,.6,.04); }
    else { const uL=face(tL,g[0],'r'); place(uL,g[0]); under=[uL]; wrap.append(uL);
      front=face(cL,g[0],'r','front'); back=face(tR,g[1],'l','back'); frontR=g[0]; spine=g[0].x+g[0].w;
      uL._s.style.background=grad(270,.6,.04); }
  } else {
    const tV=fwd?cv:tv, sV=fwd?tv:cv, hT=fwd?ch:th, hS=fwd?th:ch;
    const u=vface(sV,hS,''); place(u,u._r); under=[u]; wrap.append(u);
    front=vface(tV,hT,'front'); back=vface(tV,hT,'back'); frontR=front._r; spine=R.rtl?frontR.x+frontR.w:frontR.x;
    hasBack=false; u._s.style.background=grad(R.rtl?270:90,.7,.06);
  }
  const fw=frontR.w, fh=frontR.h, fromRight=vdir<0;
  [front,back].forEach(el=>{ if(!el) return; el.classList.add('curl-src'); Object.assign(el.style,{position:'absolute',left:frontR.x+'px',top:frontR.y+'px',width:fw+'px',height:fh+'px',pointerEvents:'none',zIndex:'-1',opacity:'0'}); wrap.append(el); });
  // v61: Apple Books-style peel. The sheet folds along a straight fold line and the turned part lands as
  // its mirror image (peelGeom). spineX = the sheet's bound edge in root coords; the grab point starts on
  // the free edge and the fold line is the perpendicular bisector of grab -> current point, so the fold
  // tilts with the drag height exactly like a real corner/edge peel.
  const spineX=(fold||!single)?(fromRight?0:fw):(R.rtl?fw:0), freeX=fw-spineX;
  const root=document.createElement('div'); root.className='curl-root';
  Object.assign(root.style,{left:frontR.x+'px',top:frontR.y+'px',width:fw+'px',height:fh+'px'});
  const rem=document.createElement('div'); rem.className='curl-rem';
  const remImg=document.createElement('canvas'); remImg.className='inks-baked'; rem.append(remImg);
  const cast=document.createElement('div'); cast.className='curl-cast2';
  const flap=document.createElement('div'); flap.className='curl-flap';
  const flapImg=document.createElement('canvas'); flapImg.className='inks-baked';
  const fshade=document.createElement('div'); fshade.className='curl-fshade';
  flap.append(flapImg,fshade); root.append(rem,cast,flap); wrap.append(root);
  stage.appendChild(wrap);
  if(keepView){ const pgs=[...R.viewEl.querySelectorAll('.pg')]; const hide=fromRight?pgs[1]:pgs[0]; if(hide) hide.style.visibility='hidden'; }
  else R.viewEl.style.visibility='hidden';
  const versoOf=fr=>{ const c=document.createElement('canvas'); c.width=fr.width; c.height=fr.height;
    const x=c.getContext('2d',{alpha:false}); x.fillStyle='#f3eee4'; x.fillRect(0,0,c.width,c.height);
    x.save(); x.globalAlpha=.1; x.translate(c.width,0); x.scale(-1,1); x.drawImage(fr,0,0); x.restore(); return c; };
  const blitTex=(cv,src)=>{ if(!src) return; if(cv.width!==src.width||cv.height!==src.height){ cv.width=src.width; cv.height=src.height; } cv.getContext('2d',{alpha:false}).drawImage(src,0,0); };
  const paint=()=>{ const fr=rasterFace(front,fw,fh), br=hasBack?rasterFace(back,fw,fh):versoOf(fr);
    blitTex(remImg,fr);
    // The flap reaches the screen through a reflection (det -1), so its texture is pre-mirrored: at a full
    // turn the incoming page then reads correctly in the far slot, and a single page's verso shows its own
    // content's ghost at the same paper point. (The old strip build reached this same mapping by offsetting
    // each strip's back texture from its right edge, fw - s._right.)
    if(flapImg.width!==br.width||flapImg.height!==br.height){ flapImg.width=br.width; flapImg.height=br.height; }
    const fx=flapImg.getContext('2d',{alpha:false}); fx.setTransform(-1,0,0,1,br.width,0); fx.drawImage(br,0,0); fx.setTransform(1,0,0,1,0,0); };
  const texReady=()=>!!(front&&front.querySelector('canvas')&&(!hasBack||(back&&back.querySelector('canvas'))));
  let texWasReady=texReady();
  paint();
  // v76: do not re-raster mid-turn (that used to PNG-encode two full pages). One late paint is allowed if the faces were still empty.
  const mo=new MutationObserver(()=>{ if(!(flip&&flip.curl)) return; if(texWasReady&&isTurning()&&remImg.width>1) return; if(texReady()){ texWasReady=true; paint(); } });
  if(!texWasReady) setTimeout(()=>{ if(flip&&flip.curl&&!texWasReady){ paint(); if(texReady()) texWasReady=true; } },40);
  mo.observe(front,{childList:true,subtree:true}); if(back) mo.observe(back,{childList:true,subtree:true});
  // live drag point: the grab height locks at the first move; the finger's current height tilts the fold
  let grabY=null, heldY=null;
  const onPtr=e=>{ const y=stagePt(e).y-frontR.y; if(grabY===null) grabY=clamp(y,0,fh); heldY=y; };
  stage.addEventListener('pointermove',onPtr,true);
  const stripLen=Math.ceil(2*Math.hypot(fw,fh));
  fshade.style.width=Math.round(fw*.6)+'px'; fshade.style.height=stripLen+'px';
  cast.style.width=Math.round(fw*.34)+'px'; cast.style.height=stripLen+'px';
  const castTex=makeCastTex(Math.round(fw*.34),stripLen); cast.append(castTex);
  const track=travel=>{ const prog=clamp(travel/(2*fw),0,1); return (single&&!fwd)?1-prog:prog; };
  flip={vdir,fwd,t,wrap,p:-1,track,curl:true,paint,mode:'curl-'+(fold?'fold':single?(R.half?'half':'single'):'spread'),setP(p){ p=clamp(p,0,1); this.p=p;
    if(R.viewEl){ if(keepView){ const pgs=[...R.viewEl.querySelectorAll('.pg')]; const hide=fromRight?pgs[1]:pgs[0]; if(hide) hide.style.visibility='hidden'; }
      else R.viewEl.style.visibility='hidden'; }
    const prog=(single&&!fwd)?1-p:p;
    const gy0=grabY!==null?grabY:fh/2, G0={x:freeX,y:gy0}, arcDir=gy0<fh/2?1:-1;
    const G={x:G0.x+(2*spineX-2*freeX)*prog, y:heldY!==null?clamp(heldY,-fh*.25,fh*1.25):clamp(gy0+Math.sin(prog*Math.PI)*arcDir*fh*.22,-fh*.25,fh*1.25)};
    const geo=peelGeom(fw,fh,G0,G);
    if(single) root.style.opacity=prog>.9?String(clamp(1-(prog-.9)/.1,0,1)):'';
    if(!geo){ rem.style.clipPath=polyCss([[0,0],[fw,0],[fw,fh],[0,fh]]); flap.style.visibility='hidden'; cast.style.opacity='0'; }
    else {
      rem.style.clipPath=polyCss(geo.rest);
      flap.style.visibility='visible';
      flap.style.clipPath=polyCss(geo.turned);
      flap.style.transform=`matrix(${geo.matrix.map(v=>+v.toFixed(4)).join(',')})`;
      fshade.style.opacity=String(clamp(Math.min(prog,1-prog)/.12,0,1));   // bend shading lives mid-turn only: at rest the landed page must match the settled view exactly
      fshade.style.transform=`translate(${geo.mx.toFixed(1)}px,${geo.my.toFixed(1)}px) rotate(${Math.atan2(-geo.ny,-geo.nx).toFixed(4)}rad) translate(0,${-stripLen/2}px)`;
      cast.style.opacity=String(Math.min(.85,Math.sin(Math.min(1,prog)*Math.PI)*1.1));
      cast.style.transform=`translate(${geo.mx.toFixed(1)}px,${geo.my.toFixed(1)}px) rotate(${Math.atan2(geo.ny,geo.nx).toFixed(4)}rad) translate(0,${-stripLen/2}px)`;
    }
    under.forEach(u=>u._s.style.opacity=(1-prog)*.85); }};
  const _end=()=>{ try{ mo.disconnect(); }catch(e){} stage.removeEventListener('pointermove',onPtr,true); };
  const obs=new MutationObserver(()=>{ if(!wrap.isConnected){ _end(); obs.disconnect(); } });
  obs.observe(stage,{childList:true});
  flip.setP(0); return true;
}

/* ================= Flip engine: real 3D page turn, finger-tracked, with shading ================= */
// a whole view as one turning sheet: a single page, or a 2-up pair (when a spread page turns to/from a pair)
function vface(v,h,extra){ if(v.length===1){ const r=geom(v,h)[0], d=face(v[0],r,'c',extra,h); d._r=r; return d; }
  const g=geom(v), r={x:g[0].x,y:g[0].y,w:g[0].w+g[1].w,h:g[0].h}, d=document.createElement('div'); d.className='face'+(extra?' '+extra:'');
  visualPages(v).forEach((p,k)=>{ const e=pageEl(p,g[k],k===0?'r':'l','pg'); e.style.left=(g[k].x-r.x)+'px'; e.style.top='0px'; d.appendChild(e); });
  const s=document.createElement('div'); s.className='shade'; d.appendChild(s); d._s=s; d._r=r; return d; }
function face(i,r,align,extra,half){ const d=pageEl(i,r,align,'face'+(extra?' '+extra:''),half); const s=document.createElement('div'); s.className='shade'; d.appendChild(s); d._s=s; return d; }
// fold-in-middle: one half of a wide page (the bitmap is the full page's cached render; only that half is copied)
function halfFace(i,full,half,extra){
  // the halves meet on a whole device pixel at the sheet's spine with each canvas placed exactly in face coords: no sub-pixel offset can leave a background column at the spine
  const dpr=window.devicePixelRatio||1, snap=v=>Math.round(v*dpr)/dpr, sp=snap(full.x+full.w/2), O=0;   // all faces meet exactly at the snapped spine (an overlap strip would show the other half's spine shading)
  const r=half==='R'?{x:sp-O,y:full.y,w:full.x+full.w-(sp-O),h:full.h}:{x:full.x,y:full.y,w:sp+O-full.x,h:full.h};
  const d=document.createElement('div'); d.className='face half'+(extra?' '+extra:''); d.style.width=r.w+'px'; d.style.height=r.h+'px'; d._r=r; d.dataset.p=i; d.dataset.half=half;
  const show=ent=>{ if(isTurning()&&d.querySelector('canvas')&&!d.classList.contains('loading')) return;
    d.classList.remove('loading'); d.querySelectorAll('canvas').forEach(x=>x.remove());
    const src=Inks.want()?inksOf(ent,full.w):ent, bmp=bmpOf(src), sw=bmp.width, sh=bmp.height, ar=sw/sh; let cw=full.w,ch=full.w/ar; if(ch>full.h){ ch=full.h; cw=full.h*ar; }
    const ix=full.x+(full.w-cw)/2, k=sw/cw;                               // sheet image's left edge (page coords) and source px per CSS px
    const x0=Math.max(0,Math.floor((r.x-ix)*k)), x1=Math.min(sw,Math.ceil((r.x+r.w-ix)*k)); if(x1<=x0) return;
    const c=document.createElement('canvas'); c.width=x1-x0; c.height=sh; c.getContext('2d',{alpha:false}).drawImage(bmp,x0,0,x1-x0,sh,0,0,x1-x0,sh);
    if(Inks.want()) c.classList.add('inks-baked');
    c.style.width=((x1-x0)/k)+'px'; c.style.height=ch+'px'; c.style.top=((full.h-ch)/2)+'px'; c.style.left=(ix+x0/k-r.x)+'px'; d.prepend(c); };
  if(i==null) d.classList.add('blank');
  else { const e=cacheGet(keyFor(i,full.w,full.h)); if(e) show(e); else { const any=cacheAny(i); if(any) show(any); else d.classList.add('loading'); requestPage(i,full.w,full.h,0).then(ent=>{ if(d.isConnected) show(ent); }).catch(()=>{}); } }
  const s=document.createElement('div'); s.className='shade'; d.appendChild(s); d._s=s; return d; }
function place(d,r){ d.style.left=r.x+'px'; d.style.top=r.y+'px'; d.style.width=r.w+'px'; d.style.height=r.h+'px'; }
const grad=(deg,a,b)=>`linear-gradient(${deg}deg,rgba(0,0,0,${a}),rgba(0,0,0,${b}))`;
// vdir: -1 = the page sweeps leftwards (swipe left / tap right), +1 = sweeps rightwards
function startFlip(vdir){
  if(Fit.on||flip||animating||!R.viewEl||Z.s>1.01) return false;
  if(useCurl()) return startCurl(vdir);
  if(rotOn()){ R.rot=null; renderView(); }   // a turn starts from the upright spread
  const fwd=R.rtl?vdir>0:vdir<0, t=R.vi+(fwd?1:-1); if(fwd&&t>=R.views.length&&R.next){ openNext(); return false; } if(t<0||t>=R.views.length) return false;
  flipBusy=true;
  dropLanding(); const cv=R.views[R.vi], tv=R.views[t], W=stage.clientWidth;
  { const th=halfOf(t), gt=geom(tv,th); visualPages(tv).forEach((p,j)=>{ if(p!=null) requestPage(p,th?gt[j].w*2:gt[j].w,gt[j].h,0).catch(()=>{}); }); }   // destination at top priority
  const wrap=document.createElement('div'); wrap.className='flip';
  const flipper=document.createElement('div'); flipper.className='flipper';
  let front,back,under=[],covered=null,angle,frontR,spine;
  const fold=R.fold&&!R.half, single=(cv.length===1||tv.length===1)&&!fold, ch=halfOf(R.vi), th=halfOf(t);   // half pages turn like ordinary single pages
  if(fold){
    // wide two-page scans fold at the centre of the sheet, like a book (mirrored automatically for RTL via vdir)
    const gc=geom(cv)[0], gt=geom(tv)[0], ci=cv[0], ti=tv[0];
    if(vdir<0){ // right half lifts and folds over onto the left half; next sheet's right half is revealed underneath
      const uL=halfFace(ci,gc,'L'), uR=halfFace(ti,gt,'R'); place(uL,uL._r); place(uR,uR._r); under=[uR]; covered=uL; wrap.append(uL,uR);
      front=halfFace(ci,gc,'R','front'); back=halfFace(ti,gt,'L','back'); frontR=front._r; flipper.style.transformOrigin='0 50%'; angle=p=>-180*p; spine=frontR.x;
      uR._s.style.background=grad(90,.6,.04); uL._s.style.background=grad(270,.5,.05); front._s.style.background=grad(90,.04,.45); back._s.style.background=grad(270,.04,.45);
    } else {    // left half lifts and folds over onto the right half
      const uL=halfFace(ti,gt,'L'), uR=halfFace(ci,gc,'R'); place(uL,uL._r); place(uR,uR._r); under=[uL]; covered=uR; wrap.append(uL,uR);
      front=halfFace(ci,gc,'L','front'); back=halfFace(ti,gt,'R','back'); frontR=front._r; flipper.style.transformOrigin='100% 50%'; angle=p=>180*p; spine=frontR.x+frontR.w;
      uL._s.style.background=grad(270,.6,.04); uR._s.style.background=grad(90,.5,.05); front._s.style.background=grad(270,.04,.45); back._s.style.background=grad(90,.04,.45);
    }
  } else if(!single){
    const g=geom(cv), [cL,cR]=visualPages(cv), [tL,tR]=visualPages(tv);
    if(vdir<0){ // right page turns over the spine to the left
      const uL=face(cL,g[0],'r'), uR=face(tR,g[1],'l'); place(uL,g[0]); place(uR,g[1]); under=[uR]; covered=uL; wrap.append(uL,uR);
      front=face(cR,g[1],'l','front'); back=face(tL,g[0],'r','back'); frontR=g[1]; flipper.style.transformOrigin='0 50%'; angle=p=>-180*p; spine=g[1].x;
      uR._s.style.background=grad(90,.6,.04); uL._s.style.background=grad(270,.5,.05); front._s.style.background=grad(90,.04,.45); back._s.style.background=grad(270,.04,.45);
    } else {    // left page turns over the spine to the right
      const uL=face(tL,g[0],'r'), uR=face(cR,g[1],'l'); place(uL,g[0]); place(uR,g[1]); under=[uL]; covered=uR; wrap.append(uL,uR);
      front=face(cL,g[0],'r','front'); back=face(tR,g[1],'l','back'); frontR=g[0]; flipper.style.transformOrigin='100% 50%'; angle=p=>180*p; spine=g[0].x+g[0].w;
      uL._s.style.background=grad(270,.6,.04); uR._s.style.background=grad(90,.5,.05); front._s.style.background=grad(270,.04,.45); back._s.style.background=grad(90,.04,.45);
    }
  } else {
    // single page: the sheet hinges on its spine edge (left for LTR, right for RTL) and lifts away / swings back in
    const sgn=R.rtl?1:-1;
    const tV=fwd?cv:tv, sV=fwd?tv:cv, hT=fwd?ch:th, hS=fwd?th:ch;
    const u=vface(sV,hS,''); place(u,u._r); under=[u]; wrap.append(u);
    front=vface(tV,hT,'front'); const rT=front._r; frontR=rT;
    back=versoFace(front,rT);   // dim mirrored paper verso; the next page sits underneath and is revealed as the sheet swings past
    flipper.style.transformOrigin=R.rtl?'100% 50%':'0 50%'; spine=R.rtl?rT.x+rT.w:rT.x;
    angle=fwd?(p=>sgn*180*p):(p=>sgn*180*(1-p));
    u._s.style.background=grad(R.rtl?270:90,.7,.06); front._s.style.background=grad(R.rtl?270:90,.04,.5); back._s.style.background=grad(R.rtl?90:270,.04,.35);
  }
  place(flipper,frontR); flipper.append(front,back); wrap.append(flipper);
  wrap.style.perspective=Math.round(Math.max(1600,W*2.4))+'px'; wrap.style.perspectiveOrigin=`${spine}px 50%`;
  wrap.style.webkitTransformStyle='preserve-3d'; wrap.style.transformStyle='preserve-3d';
  flipper.style.webkitTransformStyle='preserve-3d'; flipper.style.transformStyle='preserve-3d';
  flipper.style.webkitBackfaceVisibility='visible'; flipper.style.backfaceVisibility='visible';
  const gl=document.createElement('div'); gl.className='shade'; gl.style.background='linear-gradient(90deg,rgba(255,255,255,0),rgba(255,255,255,.28) 50%,rgba(255,255,255,0))'; front.appendChild(gl);
  // v77: soft cast on the pages below — precomputed gradient, opacity only (no box-shadow, no live blur)
  const fromRight=vdir<0;
  const cast=document.createElement('div'); cast.className='flip-cast';
  const fw=frontR.w, fh=frontR.h;
  Object.assign(cast.style,{left:(fromRight?spine-fw:spine)+'px',top:frontR.y+'px',width:fw+'px',height:fh+'px',
    background:fromRight?'linear-gradient(90deg,rgba(0,0,0,0),rgba(0,0,0,.38))':'linear-gradient(270deg,rgba(0,0,0,0),rgba(0,0,0,.38))'});
  wrap.insertBefore(cast, flipper);
  stage.appendChild(wrap); R.viewEl.style.visibility='hidden';
  // finger tracking: keep the sheet's free edge under the finger (edge x = w*cos(angle))
  const k=single?1.15:1;
  const track=travel=>{ const e=clamp(travel*k/fw,0,2); return (single&&!fwd)? 1-Math.acos(clamp(e,-1,1))/Math.PI : Math.acos(clamp(1-e,-1,1))/Math.PI; };
  flip={vdir,fwd,t,wrap,p:-1,track,mode:fold?'fold':single?(R.half?'half':'single'):'spread',setP(p){ p=clamp(p,0,1); this.p=p; const a=angle(p), aa=Math.abs(a);
    // only transform + opacity. Visibility swaps at 90° so the incoming back is shown even if a parent
    // overflow flattens preserve-3d (otherwise the mirrored back would paint on top of the front).
    // The flipper itself stays visible — hiding it was what made the sheet vanish past the middle.
    flipper.style.transform=`rotateY(${a.toFixed(2)}deg)`;
    const showFront=aa<90;
    front.style.visibility=showFront?'visible':'hidden';
    back.style.visibility=showFront?'hidden':'visible';
    front._s.style.opacity=showFront?(aa/90)*.85:0; gl.style.opacity=showFront?Math.sin(aa/90*Math.PI)*.55:0;
    back._s.style.opacity=showFront?0:((180-aa)/90)*.8;
    under.forEach(u=>u._s.style.opacity=single?(1-aa/180)*.9:(1-p)*.9);
    if(covered) covered._s.style.opacity=p>.5?Math.sin((p-.5)*2*Math.PI)*.5:0;
    cast.style.opacity=String(Math.sin(Math.min(1,p)*Math.PI)*.7); }};
  flip.setP(0); return true;
}
let landing=null;   // overlay kept on screen until the settled view below it has painted
function dropLanding(){ if(!landing) return; cancelAnimationFrame(landing.raf); clearTimeout(landing.to); landing.wrap.remove(); landing=null; }
function finishFlip(complete){ if(!flip) return; const f=flip; flip=null;
  if(R.viewEl){ R.viewEl.style.visibility=''; R.viewEl.querySelectorAll('.pg').forEach(el=>{ el.style.visibility=''; }); }
  if(!complete){ f.wrap.remove(); flipBusy=false; pump(); return; }
  hideUI();   // v64: a completed turn (swipe, curl, or edge tap) slides the bars away
  dropLanding(); R.vi=f.t; renderView(); flipBusy=false; pump(); const view=R.viewEl, L=landing={wrap:f.wrap,raf:0,to:0};
  const painted=()=>!view.querySelector('.pg.loading');
  const swap=()=>{ if(landing!==L) return; let n=0; const tick=()=>{ if(landing!==L) return; if(++n<2){ L.raf=requestAnimationFrame(tick); return; } dropLanding(); };   // 2 frames: let WebKit composite the new canvases first
    L.raf=requestAnimationFrame(tick); };
  if(painted()) swap(); else { const t0=performance.now(); const poll=()=>{ if(landing!==L) return; if(painted()||performance.now()-t0>2500) swap(); else L.raf=requestAnimationFrame(poll); }; L.raf=requestAnimationFrame(poll); } }
const easeInOut=t=>t<.5?4*t*t*t:1-Math.pow(-2*t+2,3)/2, easeOut=t=>1-Math.pow(1-t,3);
function animateP(from,to,dur,ease,done){ animating=true; const t0=performance.now(); let raf=0, over=false;
  const end=()=>{ if(over) return; over=true; cancelAnimationFrame(raf); anim=null; if(flip) flip.setP(to); animating=false; done&&done(); };
  const step=now=>{ if(over) return; if(!flip){ over=true; anim=null; animating=false; return; } const k=Math.min(1,Math.max(0,(now-t0)/dur)); flip.setP(from+(to-from)*ease(k)); if(k<1) raf=requestAnimationFrame(step); else end(); };
  anim={end}; raf=requestAnimationFrame(step); }
const fastForward=()=>{ if(anim) anim.end(); };
function cancelFlipNow(){ goWait=false; if(anim) anim.end(); if(flip) finishFlip(false); dropLanding(); animating=false; flipBusy=false; drag=null; }
function go(vdir,dur=620){ if(!R.doc||Z.s>1.01||Fit.on) return; if(animating) fastForward(); if(flip||goWait) return;
  const kick=()=>{ goWait=false; if(flip||animating) return; if(startFlip(vdir)) animateP(0,1,dur,easeInOut,()=>finishFlip(true)); else bounce(vdir); };
  const t=R.vi+((R.rtl?vdir>0:vdir<0)?1:-1);
  if(destReady(t)) kick();
  else { goWait=true; prefetch(); const t0=performance.now(); const wait=()=>{ if(!goWait) return; if(destReady(t)||performance.now()-t0>220) kick(); else requestAnimationFrame(wait); }; requestAnimationFrame(wait); } }
function bounce(vdir){ if(!R.viewEl||!R.viewEl.animate) return; R.viewEl.animate([{transform:'none'},{transform:`translateX(${vdir*14}px)`},{transform:'none'}],{duration:300,easing:'ease-out'}); }
function jumpTo(p){ if(Fit.on){ Fit.goTo(p); return; } cancelFlipNow(); R.vi=clamp(viewOfPage(p),0,R.views.length-1); renderView(); }
function jumpToView(k){ if(Fit.on){ const v=R.views[k], ps=pagesOf(v||[]); Fit.goTo(ps.length?ps[0]:0); return; } cancelFlipNow(); R.vi=clamp(k,0,R.views.length-1); renderView(); }

/* ================= Gestures ================= */
// A tiny quick flick (~20px) turns; slow drags commit past 13% of the page width; axis lock keeps vertical pans from turning.
/* v96: left-edge swipe back in Width mode (same idea as v54 edgeBack on creator pages).
   Start within 24px of the left edge, mostly horizontal rightward drag. Follows the finger
   like iOS back; commit past a threshold or a rightward flick, otherwise snap back.
   Vertical scroll, mid-screen drags, and pinch are left alone; we don't preventDefault until
   the gesture has committed to a back swipe, so iPad system edge gestures can still win. */
const EDGE_BACK=24;
const EdgeSwipe={
  on:false, to:0, prevTab:null,
  reset(){ clearTimeout(this.to); this.to=0; this.on=false; this.prevTab=null;
    if(!readerEl) return;
    readerEl.classList.remove('edge-back');
    readerEl.style.transition=''; readerEl.style.transform=''; readerEl.style.boxShadow=''; readerEl.style.willChange='';
    if(R.comic) $('#shelf').classList.add('hidden'); },
  begin(){ if(this.on) return; this.on=true;
    this.prevTab=(typeof ui!=='undefined'&&ui.tab)||null;
    const sh=$('#shelf'); if(sh) sh.classList.remove('hidden');
    if(typeof setTab==='function') setTab('home');
    readerEl.classList.add('edge-back');
    readerEl.style.transition='none'; readerEl.style.willChange='transform';
    this.follow(0); },
  follow(dx){ const w=readerEl.clientWidth||innerWidth, x=Math.max(0,Math.min(w,dx));
    readerEl.style.transform=`translate3d(${x}px,0,0)`; },
  finish(go){ if(!this.on) return;
    const w=readerEl.clientWidth||innerWidth;
    readerEl.style.transition='transform .22s cubic-bezier(.2,.8,.2,1)';
    readerEl.style.transform=go?`translate3d(${w}px,0,0)`:'translate3d(0,0,0)';
    clearTimeout(this.to);
    this.to=setTimeout(()=>{ const commit=go, prev=this.prevTab;
      if(!commit&&prev&&typeof setTab==='function') setTab(prev);
      this.reset();
      if(commit){ const b=$('#rBack'); if(b) b.click(); else closeReader();
        if(typeof setTab==='function') setTab('home'); } }, go?220:200); },
  cancel(){ this.finish(false); }
};

const G={ SLOP:6, AXIS:1.2, VEL_WIN:100, FLICK_VEL:.2, FLICK_MIN:10, BACK_VEL:-.2, COMMIT:.13, QUICK_MS:220, QUICK_MIN:12, TAP_MS:350, TAP_SLOP:10, DTAP_MS:270 };
let suppressUntilAllUp=false; const ptrs=new Map();
const tstamp=e=>(e&&e.timeStamp)||performance.now();
function pushS(d,e){ const t=tstamp(e); d.s.push([t,e.clientX]); while(d.s.length>2&&t-d.s[0][0]>G.VEL_WIN*2) d.s.shift(); }
function vel(d,tEnd){ const s=d.s; if(s.length<2) return 0; const last=s[s.length-1], tr=Math.max(tEnd||last[0],last[0]); let first=s[s.length-2];
  for(let i=s.length-2;i>=0;i--){ if(tr-s[i][0]<=G.VEL_WIN) first=s[i]; else break; } if(tr-last[0]>G.VEL_WIN) return 0; return (last[1]-first[1])/Math.max(8,last[0]-first[0]); }
function pageSpan(){ const v=R.views[R.vi], g=geom(v,halfOf(R.vi)); return v.length===2?g[0].w*2:g[0].w; }
function stagePt(e){ const b=stage.getBoundingClientRect(); return {x:e.clientX-b.left,y:e.clientY-b.top}; }
stage.addEventListener('pointerdown',e=>{
  if(!R.doc||(e.pointerType==='mouse'&&e.button!==0)) return;
  if(Fit.on){ if(drag&&drag.fit&&e.pointerId!==drag.id){ if(drag.mode==='back') EdgeSwipe.cancel(); drag=null; return; }
    if(e.target&&e.target.closest&&e.target.closest('.fit-end [data-act],.fit-end button')) return;
    drag={id:e.pointerId,x0:e.clientX,y0:e.clientY,t0:tstamp(e),mode:null,s:[[tstamp(e),e.clientX]],fit:true,edge:e.clientX<=EDGE_BACK}; return; }
  ptrs.set(e.pointerId,stagePt(e)); try{ stage.setPointerCapture(e.pointerId); }catch(_){}
  if(ptrs.size===2){ if(drag&&drag.mode==='flip'&&flip&&!animating) animateP(flip.p,0,160,easeOut,()=>finishFlip(false)); drag=null; if(P.on){ if(P.busy) return; dropPanels(); } startPinch(); return; }
  if(ptrs.size>2||suppressUntilAllUp) return;
  if(animating) fastForward();
  drag={id:e.pointerId,x0:e.clientX,y0:e.clientY,t0:tstamp(e),mode:null,s:[[tstamp(e),e.clientX]],zoomed:Z.s>1.01,panel:P.on,tx0:Z.tx,ty0:Z.ty};
});
stage.addEventListener('pointermove',e=>{
  if(Fit.on){ const d=drag; if(!d||!d.fit||e.pointerId!==d.id) return;
    const dx=e.clientX-d.x0, dy=e.clientY-d.y0; pushS(d,e);
    if(!d.mode&&Math.hypot(dx,dy)>=G.SLOP){
      if(d.edge&&dx>0&&dx>Math.abs(dy)*G.AXIS){ d.mode='back'; EdgeSwipe.begin(); }
      else { d.mode='fscroll'; d.edge=false; } }
    if(d.mode==='back'){ if(e.cancelable) e.preventDefault(); EdgeSwipe.follow(dx); }
    return; }
  if(!ptrs.has(e.pointerId)) return; ptrs.set(e.pointerId,stagePt(e));
  if(pinch){ movePinch(); return; }
  const d=drag; if(!d||e.pointerId!==d.id) return;
  const dx=e.clientX-d.x0, dy=e.clientY-d.y0; pushS(d,e);
  if(d.zoomed){ if(!d.mode&&Math.hypot(dx,dy)<G.SLOP) return;
    if(d.panel&&P.on){ if(!d.mode) d.mode=Math.abs(dx)>Math.abs(dy)*G.AXIS?'pswipe':'pan';
      if(d.mode==='pswipe'){ Z.tx=d.tx0+dx*.35; applyZoom(false); placeMask(false); return; }
      Z.tx=d.tx0+dx; Z.ty=d.ty0+dy; applyZoom(false); placeMask(false); return; }   // panel mode: free pan (no clamp to the page edges)
    d.mode='pan'; Z.tx=d.tx0+dx; Z.ty=d.ty0+dy; clampZoom(); applyZoom(false); return; }
  if(!d.mode){ if(Math.abs(dx)<G.SLOP&&Math.abs(dy)<G.SLOP) return;
    if(Math.abs(dx)>Math.abs(dy)*G.AXIS){ d.dir=dx<0?-1:1; d.mode=startFlip(d.dir)?'flip':'rubber'; } else { d.mode='vert'; return; } }
  if(d.mode==='flip'&&flip) flip.setP(flip.track(d.dir<0?-dx:dx));
  else if(d.mode==='rubber'&&R.viewEl) R.viewEl.style.transform=`translateX(${dx*.12}px)`;
},{passive:false});
function pointerEnd(e,cancelled){
  if(drag&&drag.fit){ const d=drag; if(e.pointerId!==d.id) return; drag=null;   // v64: fit-width pointers never enter ptrs (pointerdown returns early), so fit taps are handled here — before v64 they never reached onTap at all
    if(d.mode==='back'){ if(!cancelled) pushS(d,e); const dx=e.clientX-d.x0, w=readerEl.clientWidth||innerWidth, v=vel(d,tstamp(e));
      const thresh=Math.min(96,Math.max(80,w*.22));
      EdgeSwipe.finish(!cancelled&&dx>0&&(dx>=thresh||(dx>=40&&v>=0.35))); return; }
    if(e.target&&e.target.closest&&e.target.closest('.fit-end [data-act],.fit-end button')) return;
    const dx=e.clientX-d.x0, dy=e.clientY-d.y0, dt=tstamp(e)-d.t0; if(!cancelled&&!d.mode&&Math.hypot(dx,dy)<G.TAP_SLOP&&dt<G.TAP_MS) onTap(stagePt(e)); return; }
  if(!ptrs.has(e.pointerId)) return; ptrs.delete(e.pointerId);
  if(pinch){ if(ptrs.size<2){ endPinch(); suppressUntilAllUp=ptrs.size>0; } return; }
  if(ptrs.size===0) suppressUntilAllUp=false;
  const d=drag; if(!d||e.pointerId!==d.id) return; drag=null;
  if(!cancelled) pushS(d,e);
  const dx=e.clientX-d.x0, dy=e.clientY-d.y0, dt=tstamp(e)-d.t0;
  if(!d.mode&&!cancelled&&Math.hypot(dx,dy)<G.TAP_SLOP&&dt<G.TAP_MS){ onTap(stagePt(e)); return; }
  if(d.panel&&P.on&&(d.mode==='pswipe'||(!d.mode&&!cancelled&&Math.abs(dx)>=G.SLOP&&Math.abs(dx)>Math.abs(dy)*G.AXIS))){
    const v=Math.abs(vel(d,tstamp(e))), quick=dt<=G.QUICK_MS&&Math.abs(dx)>=G.QUICK_MIN;
    if(!cancelled&&(quick||v>=G.FLICK_VEL||Math.abs(dx)>=Math.min(60,stage.clientWidth*.12))){ const vdir=dx<0?-1:1; stepPanel(R.rtl?vdir>0:vdir<0); } else showPanel(true); return; }
  if(d.mode==='pan'){ scheduleHi(); return; }
  if(d.zoomed) return;
  if(d.mode==='vert'){ hideUI(); return; }   // v64: a vertical scroll gesture on the page hides the bars
  if(!d.mode&&!cancelled&&Math.abs(dx)>=G.SLOP&&Math.abs(dx)>Math.abs(dy)*G.AXIS){   // whole flick landed between move events
    const v=Math.abs(vel(d,tstamp(e))), quick=dt<=G.QUICK_MS&&Math.abs(dx)>=G.QUICK_MIN;
    if(quick||v>=G.FLICK_VEL||Math.abs(dx)>=pageSpan()*G.COMMIT) go(dx<0?-1:1,440); return; }
  if(d.mode==='flip'&&flip){
    const travel=d.dir<0?-dx:dx, v=vel(d,tstamp(e))*(d.dir<0?-1:1);
    const quick=dt<=G.QUICK_MS&&travel>=G.QUICK_MIN&&v>G.BACK_VEL;
    const flick=(v>=G.FLICK_VEL&&travel>=G.FLICK_MIN)||quick;
    const far=travel>=pageSpan()*G.COMMIT&&v>G.BACK_VEL;
    const complete=cancelled?travel>=pageSpan()*G.COMMIT:(flick||far);
    const p=flip.p, to=complete?1:0;
    const dur=complete?clamp(Math.round((1-p)*(flick?440:540)),240,540):clamp(Math.round(p*480),140,360);
    animateP(p,to,dur,easeOut,()=>finishFlip(complete));
  } else if(d.mode==='rubber'&&R.viewEl){ const el=R.viewEl; el.style.transition='transform .3s cubic-bezier(.2,1.4,.4,1)'; el.style.transform=''; setTimeout(()=>{ el.style.transition=''; },320); }
}
stage.addEventListener('pointerup',e=>pointerEnd(e,false));
stage.addEventListener('pointercancel',e=>pointerEnd(e,true));
document.addEventListener('gesturestart',e=>e.preventDefault()); document.addEventListener('gesturechange',e=>e.preventDefault());
stage.addEventListener('contextmenu',e=>e.preventDefault());
stage.addEventListener('wheel',e=>{ if(!R.doc) return; if(Fit.on){ if(e.ctrlKey) e.preventDefault(); return; } e.preventDefault(); if(e.ctrlKey){ dropPanels(); zoomAt(stagePt(e),Z.s*Math.exp(-e.deltaY*.01),false); if(Z.s<1.02) resetZoom(false); else scheduleHi(); } else if(Z.s>1.01){ Z.tx-=e.deltaX; Z.ty-=e.deltaY; if(!P.on) clampZoom(); applyZoom(false); placeMask(false); scheduleHi(); } },{passive:false});

let lastTap=null;
function onTap(pt){ if(endTap(pt)) return; const now=performance.now();
  if(lastTap&&now-lastTap.t<G.DTAP_MS+40&&Math.hypot(pt.x-lastTap.x,pt.y-lastTap.y)<40){ clearTimeout(lastTap.timer); lastTap=null; doubleTap(pt); return; }
  const tp={t:now,x:pt.x,y:pt.y}; tp.timer=setTimeout(()=>{ if(lastTap===tp) lastTap=null; singleTap(pt); },G.DTAP_MS); lastTap=tp; }
function singleTap(pt){ if(Bag.ateTap()) return; if(Fit.on){ toggleUI(); return; } const W=stage.clientWidth, edge=Math.min(W*.28,240);
  if(P.on){ if(pt.x<edge) stepPanel(R.rtl); else if(pt.x>W-edge) stepPanel(!R.rtl); else toggleUI(); return; }
  if(Z.s<=1.01&&pt.x<edge) go(1); else if(Z.s<=1.01&&pt.x>W-edge) go(-1); else toggleUI(); }
function toggleUI(force){ const on=force??!readerEl.classList.contains('ui'); readerEl.classList.toggle('ui',on); clearTimeout(R.uiT); }
function hideUI(){ if(!scrubbing&&readerEl.classList.contains('ui')) toggleUI(false); }   // v64: scrolling or turning a page slides the bars away; a tap on the page brings them back
function doubleTap(pt){ if(Fit.on||flip||P.busy) return; if(P.on){ exitPanels(true); return; } if(Z.s>1.01){ resetZoom(true); return; }
  if(panelsOn()&&unitsOfView(R.vi).length){ enterPanels(pt).then(ok=>{ if(!ok&&Z.s<=1.01&&!P.on){ zoomAt(pt,2.5,true); scheduleHi(); } }); return; }
  zoomAt(pt,2.5,true); scheduleHi(); }

/* ---- zoom & pan (no page turns while zoomed) ---- */
function contentBox(){ const g=geom(R.views[R.vi],halfOf(R.vi));
  if(rotOn()){ const W=stage.clientWidth,H=stage.clientHeight,bw=g[0].h,bh=g[0].w; return {x0:(W-bw)/2,y0:(H-bh)/2,x1:(W+bw)/2,y1:(H+bh)/2}; } return {x0:g[0].x,y0:g[0].y,x1:g[g.length-1].x+g[g.length-1].w,y1:g[0].y+g[0].h}; }
function clampZoom(){ const W=stage.clientWidth,H=stage.clientHeight,b=contentBox(),s=Z.s;
  const ax=(lo,hi,size,t)=>{ const ext=(hi-lo)*s; if(ext<=size) return (size-ext)/2-lo*s; return clamp(t,size-hi*s,-lo*s); };
  Z.tx=ax(b.x0,b.x1,W,Z.tx); Z.ty=ax(b.y0,b.y1,H,Z.ty); }
function applyZoom(animate){ zoomer.classList.toggle('anim',!!animate); zoomer.style.transform=(Z.s===1&&Z.tx===0&&Z.ty===0)?'':`translate3d(${Z.tx}px,${Z.ty}px,0) scale(${Z.s})`;
  if(animate) setTimeout(()=>zoomer.classList.remove('anim'),280); }
function zoomAt(pt,s,animate){ const cx=(pt.x-Z.tx)/Z.s, cy=(pt.y-Z.ty)/Z.s; Z.s=clamp(s,1,6); Z.tx=pt.x-cx*Z.s; Z.ty=pt.y-cy*Z.s; clampZoom(); applyZoom(animate); }
function resetZoom(animate){ if(P.on){ P.on=false; P.key=null; panelUI(false); } const was=Z.s>1.01; Z.s=1; Z.tx=0; Z.ty=0; applyZoom(animate&&was); restoreBase(); }
function startPinch(){ const [a,b]=[...ptrs.values()]; pinch={d0:Math.hypot(a.x-b.x,a.y-b.y)||1,s0:Z.s,cx:((a.x+b.x)/2-Z.tx)/Z.s,cy:((a.y+b.y)/2-Z.ty)/Z.s}; zoomer.classList.remove('anim'); }
function movePinch(){ const [a,b]=[...ptrs.values()]; if(!b) return; const d=Math.hypot(a.x-b.x,a.y-b.y), mx=(a.x+b.x)/2, my=(a.y+b.y)/2;
  Z.s=clamp(pinch.s0*d/pinch.d0,.85,6); Z.tx=mx-pinch.cx*Z.s; Z.ty=my-pinch.cy*Z.s; if(Z.s>=1) clampZoom(); applyZoom(false); }
function endPinch(){ pinch=null; if(Z.s<1.06) resetZoom(true); else { clampZoom(); applyZoom(true); scheduleHi(); } }
/* ---- sharp zoom: once a zoom/pan settles (150 ms), only the visible region of each visible page is re-rendered from the PDF at
   devicePixelRatio x zoom into an overlay tile canvas (plus a small margin so short pans stay sharp). Newer requests cancel older
   renders (pdf.js RenderTask.cancel); tiles are capped (~12 MP iOS / 16 MP) and dropped when the zoom resets or the page changes. ---- */
let hiT=0, hiGen=0, tileTasks=new Set();
const TILE_MAX_PX=IS_IOS?12e6:16e6;
function scheduleHi(){ clearTimeout(hiT); hiGen++; cancelTiles(); hiT=setTimeout(doHi,150); }
function cancelTiles(){ tileTasks.forEach(t=>{ try{ t.cancel(); }catch(_){} }); tileTasks.clear(); dropJobs(j=>j.kind==='hi'); }
function doHi(){ if(!R.viewEl||Z.s<=1.01||!R.doc) return; const gen=hiGen, doc=R.doc, viewEl=R.viewEl, zs=Z.s, W=stage.clientWidth, H=stage.clientHeight;
  const dpr=Math.min(window.devicePixelRatio||1,3);
  // visible stage area in view coordinates, with a 15% margin
  const vx0=(0-Z.tx)/zs, vy0=(0-Z.ty)/zs, vw=W/zs, vh=H/zs, mx=vw*.15, my=vh*.15;
  viewEl.querySelectorAll('.pg[data-p]').forEach(d=>{ const i=+d.dataset.p; if(i>=R.n) return; const cv=d.querySelector('canvas:not(.tile)'); if(!cv) return;
    const ex=parseFloat(d.style.left)||0, ey=parseFloat(d.style.top)||0, cx=ex+(parseFloat(cv.style.left)||0), cy=ey+(parseFloat(cv.style.top)||0), cw=parseFloat(cv.style.width), ch=parseFloat(cv.style.height);
    if(!(cw>0&&ch>0)) return; const half=d.dataset.half||'';
    const sx=half==='R'?cx-cw:cx, sw=half?cw*2:cw;                        // whole sheet in view coords (a half page shows one half of it)
    const ro=viewEl.classList.contains('rot'), x0=ro?cx:Math.max(cx,vx0-mx), y0=ro?cy:Math.max(cy,vy0-my), x1=ro?cx+cw:Math.min(cx+cw,vx0+vw+mx), y1=ro?cy+ch:Math.min(cy+ch,vy0+vh+my); if(x1-x0<2||y1-y0<2) return;
    let k=dpr*zs; const px=(x1-x0)*(y1-y0)*k*k; if(px>TILE_MAX_PX) k*=Math.sqrt(TILE_MAX_PX/px);
    if(k<=cv.width/cw*1.05) return;                                         // the base render is already this sharp
    enqueue(`hi|${gen}|${i}|${half}`,'hi',i,-1,async()=>{ if(gen!==hiGen) throw {stale:true};
      const page=await doc.getPage(i+1), vp1=page.getViewport({scale:1}), S=sw*k/vp1.width, vp=page.getViewport({scale:S});
      const rx=Math.floor((x0-sx)*k), ry=Math.floor((y0-cy)*k), rw=Math.ceil((x1-x0)*k), rh=Math.ceil((y1-y0)*k);
      const c=document.createElement('canvas'); c.width=rw; c.height=rh; const ctx=c.getContext('2d',{alpha:false}); ctx.fillStyle='#fff'; ctx.fillRect(0,0,rw,rh);
      const task=page.render({canvasContext:ctx,viewport:vp,transform:[1,0,0,1,-rx,-ry],intent:'display'}); tileTasks.add(task);
      try{ await task.promise; } catch(e){ freeCanvas(c); throw {stale:true}; } finally{ tileTasks.delete(task); }
      return {canvas:c,px:rw*rh,box:{x:sx+rx/k-ex,y:cy+ry/k-ey,w:rw/k,h:rh/k},k}; })
    .then(ent=>{ if(gen!==hiGen||R.viewEl!==viewEl||Z.s<=1.01||!d.isConnected){ freeCanvas(ent.canvas); return; }
      const t=ent.canvas; t.className='tile'; Object.assign(t.style,{left:ent.box.x+'px',top:ent.box.y+'px',width:ent.box.w+'px',height:ent.box.h+'px'}); t.dataset.k=ent.k.toFixed(3);
      d.querySelectorAll('canvas.tile').forEach(o=>{ o.remove(); freeCanvas(o); }); d.appendChild(t); d.dataset.hi=ent.k.toFixed(2); }).catch(()=>{}); }); }
function freeHi(){ clearTimeout(hiT); hiGen++; cancelTiles(); document.querySelectorAll('#zoomer canvas.tile').forEach(t=>{ t.remove(); freeCanvas(t); }); if(R.viewEl) R.viewEl.querySelectorAll('.pg[data-hi]').forEach(d=>delete d.dataset.hi); }
function restoreBase(){ freeHi(); }

/* ---- keyboard (desktop / iPad keyboard) ---- */
document.addEventListener('keydown',e=>{ if(!R.comic||document.querySelector('.mwrap')||e.target.matches('input[type=text],input[type=search]')) return;
  if(Fit.on){ if(e.key==='ArrowDown'||e.key==='PageDown'||e.key===' '||e.key==='ArrowRight'){ Fit.step(1); e.preventDefault(); return; }
    if(e.key==='ArrowUp'||e.key==='PageUp'||e.key==='ArrowLeft'){ Fit.step(-1); e.preventDefault(); return; }
    if(e.key==='Escape'){ if(!$('#pages').classList.contains('hidden')) $('#pages').classList.add('hidden'); else $('#rBack').click(); } return; }
  if(P.on&&(e.key==='ArrowLeft'||e.key==='ArrowRight'||e.key===' ')){ stepPanel((e.key==='ArrowLeft')===R.rtl); e.preventDefault(); return; }
  if(P.on&&e.key==='Escape'){ exitPanels(true); return; }
  if(e.key==='ArrowLeft'){ go(1); e.preventDefault(); } else if(e.key==='ArrowRight'||e.key===' '){ go(-1); e.preventDefault(); }
  else if(e.key==='Escape'){ if(!$('#pages').classList.contains('hidden')) $('#pages').classList.add('hidden'); else if(Z.s>1.01) resetZoom(true); else $('#rBack').click(); } });

/* ================= Thumbnails, scrubber, page grid ================= */
function putThumb(i,url,cid){ const k=thumbKey(i,cid); const old=R.thumbs.get(k); if(old&&old!==url&&typeof old==='string'&&old.startsWith('blob:')) URL.revokeObjectURL(old);
  R.thumbs.delete(k); R.thumbs.set(k,url); while(R.thumbs.size>400){ const [ok,v]=R.thumbs.entries().next().value; if(typeof v==='string'&&v.startsWith('blob:')) URL.revokeObjectURL(v); R.thumbs.delete(ok); } }
function thumbSize(src){ const s=Math.min(110/src.width,165/src.height,1); return [Math.max(1,Math.round(src.width*s)),Math.max(1,Math.round(src.height*s))]; }
function downsampleThumb(src){ const [w,h]=thumbSize(src);
  const go=async()=>{ try{ if(typeof createImageBitmap==='function'){ const bmp=await createImageBitmap(src,{resizeWidth:w,resizeHeight:h,resizeQuality:'low'}); const c=document.createElement('canvas'); c.width=bmp.width; c.height=bmp.height; c.getContext('2d').drawImage(bmp,0,0); bmp.close&&bmp.close(); const b=await toBlob(c,.7); freeCanvas(c); return URL.createObjectURL(b); } }catch(e){}
    const c=document.createElement('canvas'); c.width=w; c.height=h; c.getContext('2d').drawImage(src,0,0,w,h); const b=await toBlob(c,.7); freeCanvas(c); return URL.createObjectURL(b); };
  return go(); }
function thumb(i,prio,cid){ const k=thumbKey(i,cid), u=R.thumbs.get(k); if(u){ putThumb(i,u,cid); return Promise.resolve(u); } const book=bookOf(cid), e=cacheAny(i,cid);
  if(e&&e.canvas) return downsampleThumb(e.canvas).then(url=>{ putThumb(i,url,cid); return url; }); const doc=book&&book.doc||R.doc; if(!doc) return Promise.reject(new Error('no doc'));
  return enqueue('t|'+k,'thumb',i,prio==null?8:prio,async()=>{ const page=await doc.getPage(i+1); const c=await renderToCanvas(page,110,165,2,80000); page.cleanup(); const b=await toBlob(c,.7); freeCanvas(c);
    const url=URL.createObjectURL(b); putThumb(i,url,cid); return url; }); }
const thumbWait=new Set();
function scheduleThumb(i,cid){ cid=cid||(R.comic&&R.comic.id); const k=thumbKey(i,cid); if(i==null||i<0||R.thumbs.has(k)||thumbWait.has(k)||!(bookOf(cid).doc||R.doc)) return; thumbWait.add(k);
  const later=typeof requestIdleCallback==='function'?(fn=>requestIdleCallback(fn,{timeout:120})):(fn=>setTimeout(fn,0));
  later(()=>{ thumbWait.delete(k); if(R.thumbs.has(k)){ paintPlaceholders(i,cid); if(scrubPeek) paintBubble(); return; }
    thumb(i,8,cid).then(()=>{ paintPlaceholders(i,cid); if(scrubPeek) paintBubble(); }).catch(()=>{}); }); }
const scrub=$('#scrub'), bubble=$('#bubble');
let scrubLive=null, scrubRaf=0, scrubPeek=false, bubbleHideT=0;
function scrubCount(){ if(Fit.on) return Fit.units().length||1; if(R.half) return Math.max(1,R.views.length-1); return R.seq.length||1; }
function scrubTarget(v){ const n=scrubCount(); v=clamp(+v||1,1,Math.max(1,n));
  if(Fit.on){ const t=Fit.units()[v-1]||Fit.units()[0]; if(!t) return {v,label:String(v),kind:'page',slots:[]}; const h=t.h||null; return {v,label:String(v),kind:h?'half':'page',slots:[{p:t.p,h}], wide:!h&&Fit.isWide(t.p)}; }
  if(R.half){ const k=clamp(v-1,0,Math.max(0,R.views.length-2)), view=R.views[k], h=halfOf(k), p=(pagesOf(view)[0]); return {v,label:String(v),kind:h?'half':'page',slots:[{p,h}]}; }
  const p=R.seq[clamp(v-1,0,R.seq.length-1)]??0;
  if(R.spread){ const k=viewOfPage(p), view=R.views[k], ps=pagesOf(view).filter(x=>x<R.n);
    if(ps.length===2){ const vis=visualPages(view).filter(x=>x!=null&&x<R.n), a=ordOf(ps[0])+1, b=ordOf(ps[ps.length-1])+1; return {v,label:`${a}–${b}`,kind:'spread',slots:vis.map(x=>({p:x,h:null}))}; }
    if(ps.length===1&&(R.aspects[ps[0]]||0)>SPREAD_AR) return {v,label:String(ordOf(ps[0])+1),kind:'wide',slots:[{p:ps[0],h:null}]}; }
  if((R.aspects[p]||0)>SPREAD_AR) return {v,label:String(v),kind:'wide',slots:[{p,h:null}]};
  return {v,label:String(v),kind:'page',slots:[{p,h:null}]}; }
function placeBubble(frac){ const bar=bubble.offsetParent||scrub.parentElement||scrub, barR=bar.getBoundingClientRect(), track=scrub.getBoundingClientRect();
  const xOnBar=(R.rtl?1-frac:frac)*(track.width-16)+8, pad=8, bw=bubble.offsetWidth||90, half=bw/2;
  const cx=clamp(track.left+xOnBar, pad+half, window.innerWidth-pad-half);
  bubble.style.setProperty('--bx',(cx-barR.left)+'px'); }
function fillSlot(slotEl, info){ const img=slotEl.querySelector('img'); if(!info){ slotEl.classList.add('off'); slotEl.classList.remove('half','L','R','ready'); img.removeAttribute('src'); img.classList.remove('on'); delete img.dataset.p; return; }
  slotEl.classList.remove('off'); slotEl.classList.toggle('half',!!info.h); slotEl.classList.toggle('L',info.h==='L'); slotEl.classList.toggle('R',info.h==='R');
  img.dataset.p=info.p; const u=R.thumbs.get(thumbKey(info.p,info.cid))||R.thumbs.get(info.p); if(u){ if(img.getAttribute('src')!==u) img.src=u; img.classList.add('on'); slotEl.classList.add('ready'); }
  else { if(img.getAttribute('src')) img.removeAttribute('src'); img.classList.remove('on'); slotEl.classList.remove('ready'); scheduleThumb(info.p); } }
function paintBubble(){ if(!scrubPeek) return; const n=scrubCount(), v=clamp(scrubLive!=null?scrubLive:+scrub.value,1,Math.max(1,n)), frac=n>1?(v-1)/(n-1):0, t=scrubTarget(v);
  let kind=t.kind; if(kind==='page'&&t.wide) kind='wide';
  const bt=bubble.querySelector('.bt'); bt.dataset.kind=kind;
  const slots=bubble.querySelectorAll('.bs'); fillSlot(slots[0], t.slots[0]); fillSlot(slots[1], t.slots[1]||null);
  bubble.querySelector('span').textContent=t.label; bubble.setAttribute('aria-hidden','false');
  bubble.classList.remove('hidden','out'); bubble.classList.add('on');
  scrub.style.setProperty('--pct',frac*100+'%'); placeBubble(frac); }
function queueScrub(){ if(!scrubRaf) scrubRaf=requestAnimationFrame(()=>{ scrubRaf=0; paintBubble(); }); }
function fadeBubble(){ clearTimeout(bubbleHideT); scrubPeek=false; bubble.classList.remove('on'); bubble.classList.add('out'); bubble.setAttribute('aria-hidden','true');
  bubbleHideT=setTimeout(()=>{ bubble.classList.add('hidden'); bubble.classList.remove('out'); scrubbing=false; },200); }
function applyScrub(v){ if(Fit.on){ const units=Fit.units(), t=units[clamp(v-1,0,Math.max(0,units.length-1))]; if(t) Fit.goTo(t.p,t.h); return; } if(R.half) jumpToView(v-1); else jumpTo(R.seq[v-1]??0); }
function peekScrub(){ scrubbing=true; scrubPeek=true; clearTimeout(R.uiT); clearTimeout(bubbleHideT); scrubLive=+scrub.value; queueScrub(); }
scrub.addEventListener('pointerdown',e=>{ e.stopPropagation(); peekScrub(); });
scrub.addEventListener('input',()=>{ peekScrub(); });
scrub.addEventListener('change',()=>{ applyScrub(+scrub.value); fadeBubble(); });
$('#rGrid').onclick=openPages; $('#rMore').onclick=e=>{ e.stopPropagation(); const c=R.comic; if(!c) return; openMenu($('#rMore'),[{label:'Issue Info',icon:IC.book,id:'rmInfo',run:readerInfo},{label:'Add to Reading List…',icon:IC.list,id:'rmQueue',run:()=>addToQueue(c.id)}],'rmenu'); }; $('#pagesClose').onclick=()=>$('#pages').classList.add('hidden');
let pagesIO=null;
function openPages(){ const grid=$('#pgrid'), cur=new Set(pagesOf(R.views[R.vi]));
  grid.innerHTML=R.seq.map((i,k)=>`<button data-p="${i}" class="${cur.has(i)?'cur':''}"><div class="th"></div><span>${k+1}</span></button>`).join('');
  $('#pages').classList.remove('hidden'); if(pagesIO) pagesIO.disconnect();
  pagesIO=new IntersectionObserver(es=>es.forEach(en=>{ if(!en.isIntersecting) return; const b=en.target; pagesIO.unobserve(b); const i=+b.dataset.p;
    thumb(i,20+i*.001).then(u=>{ b.querySelector('.th').innerHTML=`<img src="${u}" alt="">`; }).catch(()=>{}); }),{root:grid,rootMargin:'300px'});
  grid.querySelectorAll('button').forEach(b=>pagesIO.observe(b));
  const c=grid.querySelector('.cur'); if(c) c.scrollIntoView({block:'center'}); }
$('#pgrid').addEventListener('click',e=>{ const b=e.target.closest('button[data-p]'); if(!b) return; $('#pages').classList.add('hidden'); jumpTo(+b.dataset.p); });


/* ---- end of comic: next issue card / End page (drawn like a page, so turns, cache and layout just work) ---- */
const activeQueue=()=>R.queue?queues.find(q=>q.id===R.queue)||null:null;
function nextIssue(c){ const q=activeQueue();
  if(q&&c&&q.items.includes(c.id)){ const k=q.items.indexOf(c.id); for(const id of q.items.slice(k+1)){ const n=comics.find(x=>x.id===id); if(n) return n; } return null; }   // reading list order wins
  const s=(c&&c.series||'').trim(); if(!s) return null; const L=seriesIssues(s); const k=L.findIndex(x=>x.id===c.id); return k>=0&&k<L.length-1?L[k+1]:null; }
function prevIssue(c){ const q=activeQueue();
  if(q&&c&&q.items.includes(c.id)){ const k=q.items.indexOf(c.id); for(let i=k-1;i>=0;i--){ const n=comics.find(x=>x.id===q.items[i]); if(n) return n; } return null; }
  const s=(c&&c.series||'').trim(); if(!s) return null; const L=seriesIssues(s); const k=L.findIndex(x=>x.id===c.id); return k>0?L[k-1]:null; }
const nextImgs=new Map();
async function nextCover(n,mw,mh){ const key=`${n.id}|${mw}|${mh}`; if(nextImgs.has(key)) return nextImgs.get(key);
  const doc=await openPdf(new IDBSource(n.id,n.size)); try{ const page=await doc.getPage(1), vp=page.getViewport({scale:1}), cr=n.coverCrop||{x:0,y:0,w:1,h:1};
    const s=Math.min(mw/(vp.width*cr.w),mh/(vp.height*cr.h)); const big=await renderToCanvas(page,vp.width*s,vp.height*s,1,60e6); page.cleanup();
    const px=cr.x*big.width, py=cr.y*big.height, pw=cr.w*big.width, ph=cr.h*big.height, out=document.createElement('canvas'); out.width=Math.round(pw); out.height=Math.round(ph);
    out.getContext('2d',{alpha:false}).drawImage(big,px,py,pw,ph,0,0,out.width,out.height); freeCanvas(big); nextImgs.set(key,out); return out; } finally { doc.destroy().catch(()=>{}); } }
const UIF=()=>getComputedStyle(document.body).fontFamily||'-apple-system,system-ui,sans-serif';
// v45: "Also on sale this month" strip at the bottom of the card: up to as many covers as fit, "+N more" opens the full grid page. Hit areas in R.saleHits.
const loadImg=u=>new Promise(r=>{ if(!u) return r(null); const i=new Image(); i.onload=()=>r(i); i.onerror=()=>r(null); i.src=u; });
async function drawSale(x,W,H,k,F){ R.saleHits=[]; const c=R.comic, s=c&&onSale(c); if(!s||s.near||!s.L.length) return 0;
  const pad=Math.round(16*k), th=Math.round(Math.min(Math.max(H*.15,84*k),150*k)), tw=Math.round(th/1.5), gap=Math.round(10*k), headH=Math.round(30*k), sH=headH+th+pad+Math.round(8*k)+Math.round((parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--sab'))||0)*k);
  const fit=Math.max(1,Math.floor((W-pad*2+gap)/(tw+gap))), more=s.L.length>fit, show=s.L.slice(0,more?fit-1:fit), n=show.length+(more?1:0), rowW=n*tw+(n-1)*gap, x0=pad, y0=H-pad-Math.round((parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--sab'))||0)*k)-th, hy=y0-Math.round(12*k);
  x.strokeStyle='rgba(255,255,255,.10)'; x.lineWidth=k; x.beginPath(); x.moveTo(pad,y0-headH-Math.round(6*k)); x.lineTo(W-pad,y0-headH-Math.round(6*k)); x.stroke();
  x.textAlign='left'; x.textBaseline='alphabetic'; x.font=`600 ${Math.round(15*k)}px ${F}`; x.fillStyle='#ececec';
  const head=s.k.mode==='year'?`Also on sale around ${s.k.y}`:'Also on sale this month', sub=`${s.k.mode==='year'?'':s.k.label+' · '}${s.L.length}`;
  x.font=`500 ${Math.round(13*k)}px ${F}`; const sw=x.measureText(sub).width; x.textAlign='right'; x.fillStyle='#8e8e93'; x.fillText(sub,W-pad,hy); x.textAlign='left'; x.font=`600 ${Math.round(15*k)}px ${F}`; x.fillStyle='#ececec'; x.fillText(fitText(x,head,W-pad*2-sw-Math.round(12*k)),pad,hy); x.textAlign='center';
  const imgs=await Promise.all(show.map(o=>loadImg(cover(o.c))));
  show.forEach((o,i)=>{ const cx=x0+i*(tw+gap), im=imgs[i]; x.fillStyle='#1a1a1a'; x.fillRect(cx,y0,tw,th);
    if(im){ const a=im.width/im.height, A=tw/th; let sw=im.width, sh=im.height, sx=0, sy=0; if(a>A){ sw=im.height*A; sx=(im.width-sw)/2; } else { sh=im.width/A; sy=(im.height-sh)/2; } x.drawImage(im,sx,sy,sw,sh,cx,y0,tw,th); }
    R.saleHits.push({id:o.c.id,x:cx/W,y:y0/H,w:tw/W,h:th/H}); });
  if(more){ const cx=x0+show.length*(tw+gap); x.fillStyle='#1c1c1e'; x.fillRect(cx,y0,tw,th); x.font=`600 ${Math.round(17*k)}px ${F}`; x.fillStyle='#e5e5ea'; x.textBaseline='middle'; x.fillText(`+${s.L.length-show.length}`,cx+tw/2,y0+th/2-Math.round(8*k)); x.font=`500 ${Math.round(12*k)}px ${F}`; x.fillStyle='#8e8e93'; x.fillText('more',cx+tw/2,y0+th/2+Math.round(12*k)); x.textBaseline='alphabetic';
    R.saleHits.push({more:true,x:cx/W,y:y0/H,w:tw/W,h:th/H}); }
  return sH; }
async function drawEndCard(w,h){ const W=Math.round(w*DPR), H0=Math.round(h*DPR), k=DPR, c=document.createElement('canvas'); c.width=W; c.height=H0;
  const x=c.getContext('2d',{alpha:false}); x.fillStyle=R.spread?'#0b0b0b':'#000'; x.fillRect(0,0,W,H0); /* facing page in 2-up; seamless black when the card fills the screen */ const F=UIF(), n=R.next;
  const H=H0-await drawSale(x,W,H0,k,F); x.textAlign='center'; x.textBaseline='alphabetic';
  if(n){ const pad=Math.round(Math.max(16,h*.03)*k), gap=Math.round(18*k);
    const no=issueNo(n.title), qn=activeQueue(), label=qn?n.title:`${n.series}${no!==Infinity?' #'+no:''}`;
    const capH=Math.round(108*k), mw=Math.round(W*.62), mh=Math.min(Math.round(H*.62), H-capH-gap-pad*2);
    let img=null; try{ img=await nextCover(n,mw,mh); }catch(e){ console.warn(e); }
    let cw=mw, ch=mh; if(img){ const a=img.width/img.height; ch=mh; cw=ch*a; if(cw>mw){ cw=mw; ch=cw/a; } }
    const block=capH+gap+ch, y0=Math.max(pad,Math.round((H-block)/2));
    const ty=y0+Math.round(62*k);
    x.font=`600 ${Math.round(22*k)}px ${F}`; x.fillStyle='#bdbdbd'; x.letterSpacing=`${2.4*k}px`; x.fillText(qn?fitText(x,`NEXT IN ${qn.name.toUpperCase()}`,W*.9):'NEXT',W/2,ty-Math.round(36*k)); x.letterSpacing='0px';
    x.font=`650 ${Math.round(32*k)}px ${F}`; x.fillStyle='#f4f4f4'; x.fillText(fitText(x,label,W*.92),W/2,ty);
    x.font=`500 ${Math.round(20*k)}px ${F}`; x.fillStyle='#a3a3a3'; x.fillText(R.rtl?'\u2190  Turn the page to start':'Turn the page to start  \u2192',W/2,ty+Math.round(34*k));
    const cy=y0+capH+gap, cx=(W-cw)/2;
    if(img) x.drawImage(img,Math.round(cx),Math.round(cy),Math.round(cw),Math.round(ch)); else { x.fillStyle='#1a1a1a'; x.fillRect(cx,cy,cw,ch); }
    x.strokeStyle='rgba(255,255,255,.07)'; x.lineWidth=k; x.strokeRect(Math.round(cx)+.5*k,Math.round(cy)+.5*k,Math.round(cw)-k,Math.round(ch)-k);
  } else { const t=R.comic.title, cy=H*.44;
    x.font=`400 ${Math.round(12*k)}px ${F}`; x.fillStyle='#7a7a7a'; x.letterSpacing=`${1.6*k}px`; x.fillText('THE END',W/2,cy-Math.round(34*k)); x.letterSpacing='0px';
    x.font=`600 ${Math.round(22*k)}px ${F}`; x.fillStyle='#ececec'; x.fillText(fitText(x,`End of ${t}`,W*.86),W/2,cy);
    x.font=`400 ${Math.round(13*k)}px ${F}`; x.fillStyle='#6f6f6f'; { const qe=activeQueue(); x.fillText(fitText(x,qe?`Last comic in “${qe.name}”`:R.comic.series?`No later issue of ${R.comic.series} in your library`:`${R.n} pages`,W*.9),W/2,cy+Math.round(26*k)); }
    const bw=Math.round(168*k), bh=Math.round(40*k), bx=(W-bw)/2, by=cy+Math.round(56*k); x.strokeStyle='rgba(255,255,255,.28)'; x.lineWidth=k; x.beginPath(); x.roundRect(bx+.5*k,by+.5*k,bw-k,bh-k,bh/2); x.stroke();
    x.font=`500 ${Math.round(15*k)}px ${F}`; x.fillStyle='#e6e6e6'; x.textBaseline='middle'; x.fillText('Back to Library',W/2,by+bh/2);
    R.endBtn={x:bx/W,y:by/H0,w:bw/W,h:bh/H0}; }
  return c; }
function fitText(x,t,max){ if(x.measureText(t).width<=max) return t; while(t.length>1&&x.measureText(t+'\u2026').width>max) t=t.slice(0,-1); return t+'\u2026'; }
function saleTap(pt){ if(!R.saleHits||!R.saleHits.length||!R.viewEl) return false; const d=R.viewEl.querySelector(`.pg[data-p="${R.n}"]`), cv=d&&d.querySelector('canvas'); if(!cv) return false;
  const r=cv.getBoundingClientRect(), sr=stage.getBoundingClientRect(), px=pt.x+sr.left-r.left, py=pt.y+sr.top-r.top;
  const hit=R.saleHits.find(b=>px>=b.x*r.width-4&&px<=(b.x+b.w)*r.width+4&&py>=b.y*r.height-4&&py<=(b.y+b.h)*r.height+4); if(!hit) return false;
  if(hit.more){ openSale(R.comic.id); return true; } openOther(hit.id); return true; }
// open another issue from the end card (at its saved page)
function openOther(id){ const n=comics.find(c=>c.id===id); if(!n) return; saveNow(); cancelFlipNow(); dropJobs(()=>true); const d=R.doc; R.doc=null; if(d) d.destroy().catch(()=>{}); freeHi(); cacheClear();
  try{ history.replaceState({r:n.id},'','#/read/'+n.id); }catch(e){} openReader(n.id,{push:false,queue:null}); }
function endTap(pt){ if(saleTap(pt)) return true; if(R.next||!R.endBtn||!R.viewEl) return false; const d=R.viewEl.querySelector(`.pg[data-p="${R.n}"]`); if(!d) return false; const cv=d.querySelector('canvas'); if(!cv) return false;
  const r=cv.getBoundingClientRect(), sr=stage.getBoundingClientRect(), b=R.endBtn, px=pt.x+sr.left-r.left, py=pt.y+sr.top-r.top;
  if(px>=b.x*r.width-8&&px<=(b.x+b.w)*r.width+8&&py>=b.y*r.height-8&&py<=(b.y+b.h)*r.height+8){ $('#rBack').click(); return true; } return false; }
function openNext(){ const n=R.next; if(!n) return; saveNow(); cancelFlipNow(); dropJobs(()=>true); const d=R.doc; R.doc=null; if(d) d.destroy().catch(()=>{}); freeHi(); cacheClear();
  n.page=0; n.half=null;   // the next-issue card always starts that issue on its cover, not the saved page
  try{ history.replaceState({r:n.id},'','#/read/'+n.id); }catch(e){} openReader(n.id,{push:false,atCover:true,queue:R.queue}); }

// blank-black detection finished (or the setting changed) for the open comic: rebuild the page sequence in place, keeping the reader on the same page
function reseq(){ if(!R.comic||!R.doc||!R.views.length) return; if(flip||animating||landing){ clearTimeout(R.reseqT); R.reseqT=setTimeout(reseq,250); return; }
  const was=R.skip?[...R.skip].join():''; const cur=pagesOf(R.views[R.vi]).filter(p=>p!=null&&p<=R.n), p=Fit.on?Fit.cur:(cur.length?cur[0]:0), h=halfOf(R.vi);
  buildViews(); if([...R.skip].join()===was){ return; }
  if(Fit.on){ const b=Fit.currentBook&&Fit.currentBook(); if(b){ b.seq=R.seq.slice(); b.skip=R.skip; }
    Fit.cur=R.seq.includes(p)?p:(R.seq.find(i=>i>=p)??R.seq[0]??p); }
  R.vi=clamp(viewOfPage(Fit.on?Fit.cur:p,h),0,R.views.length-1); renderView(); }
addEventListener('cr-black',e=>{ if(R.comic&&e.detail===R.comic.id) reseq(); });

/* ================= Guided panel view ================= */
// double-tap a panel: the page glides in until that panel fills the screen (everything else dimmed); swipe or tap the edges for the next /
// previous panel in reading order, across page turns; double-tap again (or Full Page) for the whole page. Pinch leaves it for free zoom.
const P={on:false,busy:false,internal:false,list:[],i:0,vi:-1,key:null};
const pmask=document.createElement('div'); pmask.id='pmask'; pmask.className='hidden'; stage.appendChild(pmask);
const pexit=$('#pExit');
const panelsOn=()=>store.get('panelView',true);
const PANEL_PAD=6;
function panelCache(){ const c=R.comic; if(c.panelV!==PANEL_V||!c.panels){ c.panels={}; c.panelV=PANEL_V; } return c.panels; }
let panelSaveT=0; function panelSave(){ clearTimeout(panelSaveT); const c=R.comic; panelSaveT=setTimeout(()=>{ if(c) dbPut(c).catch(()=>{}); },1500); }
// units of a view in reading order: {p, h ('' | 'L' | 'R'), slot (index of the .pg element), crop (the half sits inside a whole-sheet canvas)}
function unitsOfView(k){ const v=R.views[k]; if(!v) return []; const out=[];
  if(v.length===2){ const vis=visualPages(v), order=R.rtl?[1,0]:[0,1]; order.forEach(j=>{ if(vis[j]!=null&&vis[j]<R.n) out.push({p:vis[j],h:'',slot:j,crop:false}); }); return out; }
  const p=v[0]; if(p==null||p>=R.n) return out;
  if(R.half){ out.push({p,h:R.vh[k]||'',slot:0,crop:false}); return out; }
  if(R.fold&&p>0&&(R.aspects[p]||0)>WIDE){ (R.rtl?['R','L']:['L','R']).forEach(h=>out.push({p,h,slot:0,crop:true})); return out; }
  out.push({p,h:'',slot:0,crop:false}); return out; }
const unitKey=u=>u.p+u.h;
function unitPanels(u,prio=0){ const pc=panelCache(), rtl=R.rtl, key=unitKey(u)+(rtl?'~r':''); if(key in pc) return Promise.resolve(pc[key]); const doc=R.doc, c=R.comic;   // RTL reading order is cached separately
  return enqueue('pn|'+key,'panel',u.p,prio,async()=>{ const page=await doc.getPage(u.p+1), vp=page.getViewport({scale:1}), wide=!!u.h&&vp.width>vp.height;
    const cv=await renderToCanvas(page,wide?760:380,560,1,wide?420000:220000); page.cleanup(); let b=null; try{ b=panelsOfCanvas(cv,u.h,rtl); }finally{ freeCanvas(cv); }
    if(R.comic===c){ panelCache()[key]=b||0; panelSave(); } return b||0; }); }
// where a unit's image sits in view coordinates (unzoomed)
function unitRect(u){ const el=R.viewEl&&R.viewEl.querySelectorAll('.pg')[u.slot]; if(!el) return null; const cv=el.querySelector('canvas');
  let x=parseFloat(el.style.left)||0, y=parseFloat(el.style.top)||0, w=el.offsetWidth, h=el.offsetHeight;
  if(cv){ x+=parseFloat(cv.style.left)||0; y+=parseFloat(cv.style.top)||0; w=parseFloat(cv.style.width)||w; h=parseFloat(cv.style.height)||h; }
  if(u.crop){ w/=2; if(u.h==='R') x+=w; } return {x,y,w,h}; }
const painted=()=>R.viewEl&&!R.viewEl.querySelector('.pg.loading');
function whenPainted(ms=2500){ return new Promise(res=>{ const t0=performance.now(); const f=()=>{ if(painted()||performance.now()-t0>ms) res(); else requestAnimationFrame(f); }; f(); }); }
async function panelList(k){ const us=unitsOfView(k), out=[];
  const boxes=await Promise.all(us.map(u=>unitPanels(u,0).catch(()=>0)));
  if(R.vi!==k) return null; await whenPainted();
  us.forEach((u,j)=>{ const r=unitRect(u); if(!r) return; const B=boxes[j]||panelThirds(r.w/r.h,R.rtl);
    B.forEach((b,bi)=>out.push({key:unitKey(u),bi,fb:!boxes[j],r:{x:r.x+b.x*r.w,y:r.y+b.y*r.h,w:b.w*r.w,h:b.h*r.h}})); });
  return out; }
function panelFit(r){ const W=stage.clientWidth, H=stage.clientHeight, m=Math.min(20,W*.03), pad=PANEL_PAD;
  const x=r.x-pad, y=r.y-pad, w=r.w+pad*2, h=r.h+pad*2, s=clamp(Math.min((W-2*m)/w,(H-2*m)/h),1,6);
  return {s,tx:W/2-(x+w/2)*s,ty:H/2-(y+h/2)*s,x,y,w,h}; }
function placeMask(animate){ if(!P.on||!P.list[P.i]){ pmask.classList.add('hidden'); return; } const f=panelFit(P.list[P.i].r);
  pmask.classList.toggle('anim',!!animate); pmask.classList.remove('hidden');
  Object.assign(pmask.style,{left:(f.x*Z.s+Z.tx)+'px',top:(f.y*Z.s+Z.ty)+'px',width:(f.w*Z.s)+'px',height:(f.h*Z.s)+'px'}); }
function showPanel(animate){ const pn=P.list[P.i]; if(!pn) return; const f=panelFit(pn.r); Z.s=f.s; Z.tx=f.tx; Z.ty=f.ty; applyZoom(animate); placeMask(animate);
  P.key={k:pn.key,bi:pn.bi}; pexit.querySelector('span').textContent=`${P.i+1} / ${P.list.length}`; scheduleHi(); }
function panelUI(on){ pexit.classList.toggle('hidden',!on); if(!on) pmask.classList.add('hidden'); readerEl.classList.toggle('panels',on); }
async function enterPanels(pt,want){ if(!R.doc||Fit.on||flip||animating||P.busy) return false; if(rotOn()){ R.rot=null; renderView(); } const k=R.vi; P.busy=true;
  try{ const L=await panelList(k); if(!L||!L.length||R.vi!==k||flip||Z.s>1.01) return false;
    let i=0;
    if(want){ const j=L.findIndex(p=>p.key===want.k&&p.bi===want.bi); i=j>=0?j:want.last?L.length-1:0; }
    else if(pt){ const hit=L.map((p,j)=>({j,in:pt.x>=p.r.x&&pt.x<=p.r.x+p.r.w&&pt.y>=p.r.y&&pt.y<=p.r.y+p.r.h,d:Math.hypot(pt.x-(p.r.x+p.r.w/2),pt.y-(p.r.y+p.r.h/2)),a:p.r.w*p.r.h}));
      const ins=hit.filter(h=>h.in).sort((a,b)=>a.a-b.a); i=ins.length?ins[0].j:hit.sort((a,b)=>a.d-b.d)[0].j; }
    P.on=true; P.list=L; P.i=i; P.vi=k; panelUI(true); showPanel(!want); toggleUI(false); return true; }
  finally{ P.busy=false; } }
function exitPanels(animate=true){ if(!P.on) return; P.on=false; P.key=null; panelUI(false); resetZoom(animate); }
function dropPanels(){ if(!P.on) return; P.on=false; P.key=null; panelUI(false); }   // leave panel mode but keep the current zoom (pinch, ctrl-wheel)
async function stepPanel(fwd){ if(!P.on||P.busy) return; const ni=P.i+(fwd?1:-1);
  if(ni>=0&&ni<P.list.length){ P.i=ni; showPanel(true); return; }
  const t=R.vi+(fwd?1:-1);
  if(t>=R.views.length){ if(R.next){ exitPanels(false); openNext(); } else bouncePanel(-1); return; }
  if(t<0){ bouncePanel(1); return; }
  if(!unitsOfView(t).length){ exitPanels(false); jumpToView(t); return; }   // the end card is shown as a whole page
  P.busy=true; const fade=a=>new Promise(r=>{ if(!stage.animate){ r(); return; } const an=stage.animate([{opacity:a?1:0},{opacity:a?0:1}],{duration:a?110:170,easing:'ease-out',fill:'forwards'}); an.onfinish=()=>{ r(); if(!a) an.cancel(); }; });
  try{ await fade(true); P.internal=true; R.vi=t; renderView(); P.internal=false; const L=await panelList(t);
    if(!L||!L.length||R.vi!==t){ P.on=false; panelUI(false); }
    else { P.list=L; P.i=fwd?0:L.length-1; P.vi=t; showPanel(false); } await fade(false); }
  finally{ P.internal=false; P.busy=false; stage.getAnimations&&stage.getAnimations().forEach(a=>a.cancel()); } }
function bouncePanel(vdir){ if(zoomer.animate) zoomer.animate([{translate:'0 0'},{translate:`${vdir*14}px 0`},{translate:'0 0'}],{duration:280,easing:'ease-out'}); }
// a re-render (rotation, resize, settings) while in panel mode comes back to the same panel when it is still on screen
function panelsAfterRender(){ if(P.internal||!P.on) return; const want=P.key; P.on=false; panelUI(false);
  if(!want) return; const k=R.vi; if(!unitsOfView(k).some(u=>unitKey(u)===want.k)) return;
  setTimeout(()=>{ if(R.vi===k&&!P.on&&Z.s<=1.01) enterPanels(null,want); },60); }
pexit.addEventListener('click',()=>exitPanels(true));
addEventListener('resize',()=>{ if(P.on) placeMask(false); if(typeof PageTop!=='undefined'&&R.comic) PageTop.soon(); });
if(window.visualViewport) visualViewport.addEventListener('resize',()=>{ if(typeof PageTop!=='undefined'&&R.comic) PageTop.soon(); });
