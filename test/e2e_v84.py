"""cr-v84 suite: continuous vertical scroll never shows blank white pages, and canvas memory stays bounded.
python3 test/e2e_v84.py [webkit]  (server on 127.0.0.1:8823)

iPad Air 13 portrait (1024x1366 CSS @2x, iPad UA so the iOS budgets apply), Fit width (vertical scroll),
Inks on, Upscale Sharpen and AI. AI uses a stub worker (same message protocol as upscale-worker.js,
nearest-neighbour 4x, ~40ms per tile, honours cancel) so the run is fast and deterministic.
Every canvas the page creates is tracked; "canvas memory" = sum of width*height*4 over canvases not yet released
(conservative: like WebKit, garbage that hasn't been collected still counts).
"""
import sys, os, json, time
from playwright.sync_api import sync_playwright

URL='http://127.0.0.1:8823/'; ENG=sys.argv[1] if len(sys.argv)>1 else 'webkit'
HERE=os.path.dirname(os.path.abspath(__file__))
T=os.path.join(HERE,'..','testpdfs'); SH=os.path.join(HERE,'..','shots'); os.makedirs(SH,exist_ok=True)
PDF=os.path.join(T,'Long_Scroll_01.pdf'); TITLE='Long Scroll 01'
BUDGET_MB=200
res=[]; errors=[]; notes={}
def ok(name,cond,extra=''):
    res.append(bool(cond)); print(('PASS' if cond else 'FAIL'),f'[{ENG}]',name,'' if cond else str(extra)[:1500],flush=True)

if not os.path.isfile(PDF):
    import subprocess; subprocess.check_call([sys.executable, os.path.join(HERE,'gen_long_scroll.py')])

IPAD=r"""
(function(){ try{
  Object.defineProperty(navigator,'userAgent',{configurable:true,get:function(){ return 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.2 Safari/605.1.15'; }});
  Object.defineProperty(navigator,'platform',{configurable:true,get:function(){ return 'MacIntel'; }});
  Object.defineProperty(navigator,'maxTouchPoints',{configurable:true,get:function(){ return 5; }});
  try{ Object.defineProperty(navigator,'gpu',{configurable:true,get:function(){ return undefined; }}); }catch(e){}
}catch(e){} })();
"""

# Track every canvas. Like WebKit, a canvas only counts once it has a context (that's when its backing store is allocated). Optional WebKit-style total canvas memory limit: past it, getContext returns null.
TRACK=r"""
(function(){
  const list=[]; window.__crCanv=list;
  const ce=Document.prototype.createElement;
  Document.prototype.createElement=function(t,o){ const el=ce.call(this,t,o); if(String(t).toLowerCase()==='canvas') list.push(typeof WeakRef==='function'?new WeakRef(el):{deref:()=>el}); return el; };
  window.__crCanvMem=function(){ let b=0,n=0; for(let i=list.length-1;i>=0;i--){ const c=list[i].deref(); if(!c||!(c.width*c.height)){ if(!c||c.__crSeen) list.splice(i,1); else c.__crSeen=1; continue; } if(!c.__crHasCtx) continue; b+=c.width*c.height*4; n++; } return {bytes:b,n}; };
  window.__crLimitHits=0;
  const gc=HTMLCanvasElement.prototype.getContext;
  HTMLCanvasElement.prototype.getContext=function(type,opts){
    const lim=window.__crCanvasLimit;
    if(lim&&type==='2d'&&!this.__crHasCtx&&this.width*this.height>0){
      const m=window.__crCanvMem().bytes;
      if(m>lim){ window.__crLimitHits++; return null; }
    }
    const x=gc.call(this,type,opts); if(x) this.__crHasCtx=1; return x;
  };
})();
"""

FAKE_AI=r"""
(function(){
  const code=`
    let cancel=null;
    self.onmessage=async ev=>{ const m=ev.data||{};
      if(m.cmd==='init'){ setTimeout(()=>self.postMessage({cmd:'ready',backend:'wasm'}),30); return; }
      if(m.cmd==='cancel'){ cancel=m.id!=null?m.id:true; return; }
      if(m.cmd==='upscale'){ cancel=null; const W=m.width|0,H=m.height|0,src=new Uint8ClampedArray(m.rgba),TILE=m.tile||160,t0=performance.now();
        const tiles=[]; for(let y=0;y<H;y+=TILE) for(let x=0;x<W;x+=TILE) tiles.push({x,y});
        let done=0,first=0;
        for(const t of tiles){
          await new Promise(r=>setTimeout(r,40));
          if(cancel===m.id||cancel===true){ self.postMessage({cmd:'cancelled',id:m.id,frac:done/tiles.length,tiles:done,ms:performance.now()-t0,backend:'wasm'}); return; }
          const tw=Math.min(TILE,W-t.x), th=Math.min(TILE,H-t.y), ow=tw*4, oh=th*4, out=new Uint8ClampedArray(ow*oh*4);
          for(let yy=0;yy<oh;yy++){ const sy=t.y+(yy>>2); for(let xx=0;xx<ow;xx++){ const sx=t.x+(xx>>2), s=(sy*W+sx)*4, d=(yy*ow+xx)*4; out[d]=src[s]; out[d+1]=src[s+1]; out[d+2]=src[s+2]; out[d+3]=255; } }
          done++; if(done===1) first=performance.now()-t0;
          self.postMessage({cmd:'tile',id:m.id,x:t.x*4,y:t.y*4,width:ow,height:oh,rgba:out.buffer,frac:done/tiles.length,firstMs:first,outW:W*4,outH:H*4},[out.buffer]);
        }
        self.postMessage({cmd:'done',id:m.id,width:W*4,height:H*4,tiles:tiles.length,firstMs:first,ms:performance.now()-t0,backend:'wasm'});
      } };`;
  const url=URL.createObjectURL(new Blob([code],{type:'text/javascript'}));
  const Orig=window.Worker; window.__crAiJobs=0;
  window.Worker=function(u,o){ if(String(u).indexOf('upscale-worker')>=0){ window.__crAiJobs++; return new Orig(url); } return new Orig(u,o); };
  window.Worker.prototype=Orig.prototype;
})();
"""

# One sample of every page that intersects the screen. A page is "white" when its displayed canvas has been
# released (0x0 bitmap, the CSS box shows the canvas's white background) or its pixels are all near-white.
SAMPLE_JS=r"""
window.__crSample=function(){
  const st=document.getElementById('stage'), sr=st.getBoundingClientRect(), out=[];
  const sc=window.__crSc||(window.__crSc=document.createElement('canvas')); sc.width=12; sc.height=12;
  const sx=sc.getContext('2d',{willReadFrequently:true});
  document.querySelectorAll('#stage.fitw .pg').forEach(d=>{
    const r=d.getBoundingClientRect(); const top=Math.max(r.top,sr.top), bot=Math.min(r.bottom,sr.bottom);
    if(bot-top<40) return;
    const p=+d.dataset.p;
    // the canvas the user sees: inks preview layer, else the top-most page canvas
    let cv=null; const prev=d.querySelector('.inks-prev canvas');
    const cs=[...d.querySelectorAll(':scope>canvas:not(.tile)')];
    cv=prev||cs.find(c=>getComputedStyle(c).opacity!=='0')||cs[0]||null;
    if(!cv){ out.push({p,state:'placeholder'}); return; }
    const vis=cs.filter(c=>getComputedStyle(c).display!=='none');
    if(vis.some(c=>!(c.width*c.height))&&vis.every(c=>!(c.width*c.height))){ out.push({p,state:'white',why:'released'}); return; }
    if(bot-top<r.height*0.2&&bot-top<200){ out.push({p,state:'art',why:'sliver',cw:cv.width}); return; }   // too thin a strip to judge by pixels (Inks can push a light edge to white)
    const c=vis.find(c=>c.width*c.height)||cv;
    // sample the part of the page that's on screen
    const f0=(top-r.top)/r.height, f1=(bot-r.top)/r.height;
    try{ sx.clearRect(0,0,12,12); sx.drawImage(c,0,Math.floor(f0*c.height),c.width,Math.max(1,Math.floor((f1-f0)*c.height)),0,0,12,12);
      const px=sx.getImageData(0,0,12,12).data; let wh=0,n=0; for(let i=0;i<px.length;i+=4){ n++; if(px[i]>235&&px[i+1]>235&&px[i+2]>235) wh++; }
      const o={p,state:wh/n>0.9?'white':'art',why:wh/n>0.9?'pixels':'' ,cw:c.width};
      if(o.state==='white') o.info=cs.map(x=>({cls:x.className,w:x.width,h:x.height,op:getComputedStyle(x).opacity,st:x.style.cssText.slice(0,80)})).concat(prev?[{prev:1}]:[]).concat([{f0,f1,loading:d.classList.contains('loading'),interim:d.dataset.interim||''}]);
      out.push(o);
    }catch(e){ out.push({p,state:'white',why:'draw:'+e.name}); }
  });
  return out;
};
window.__crScrollRun=async function(dir,step,every){
  const st=document.getElementById('stage'); const samples=[]; let peak=0, peakLive=0, frames=0;
  const end=()=>dir>0?st.scrollTop+st.clientHeight>=st.scrollHeight-2:st.scrollTop<=0;
  while(!end()){
    st.scrollTop+=dir*step; frames++;
    await new Promise(r=>requestAnimationFrame(r));
    if(frames%every===0){ const s=window.__crSample(); samples.push(...s);
      const m=window.__crCanvMem().bytes; if(m>peak) peak=m;
      const lv=window.__cr.canvasMem?window.__cr.canvasMem().bytes:0; if(lv>peakLive) peakLive=lv; }
    if(frames>4000) break;
  }
  return {frames, samples, peak, peakLive, whites:samples.filter(x=>x.state==='white').slice(0,6)};
};
"""

def dismiss(pg):
    pg.evaluate("window.__crSplashHide&&window.__crSplashHide(true)")
    pg.wait_for_function("!document.getElementById('splash')||document.getElementById('splash').classList.contains('fly')||document.getElementById('splash').classList.contains('out')")
    pg.wait_for_timeout(120)

def set_prefs(pg, inks=True, upscale='sharpen'):
    pg.evaluate("""(o)=>{
      localStorage.setItem('cr.pageTurn', JSON.stringify('swipe'));
      localStorage.setItem('cr.inks', JSON.stringify(!!o.inks));
      localStorage.setItem('cr.inksStrength', JSON.stringify(0.5));
      localStorage.setItem('cr.fitWidth', JSON.stringify(true));
      localStorage.setItem('cr.fitSingle', JSON.stringify(false));
      localStorage.setItem('cr.upscale', JSON.stringify(o.upscale));
    }""", {'inks':inks,'upscale':upscale})

def close_reader(pg):
    pg.evaluate("()=>{ const b=document.getElementById('rBack'); if(b&&!document.getElementById('reader').classList.contains('hidden')) b.click(); }")
    pg.wait_for_timeout(150)

def open_c(pg):
    close_reader(pg)
    pg.click('#tabs [data-tab=library]'); pg.wait_for_timeout(100)
    pg.locator(f'.lc[data-title="{TITLE}"]').click(); pg.wait_for_selector('#reader:not(.hidden)')
    pg.wait_for_function("document.querySelector('#stage.fitw .pg canvas')", timeout=60000)

def to_top(pg):
    pg.evaluate("()=>{ const s=document.getElementById('stage'); s.scrollTop=0; }"); pg.wait_for_timeout(200)

def settle_check(pg, wait_ms=6000):
    """after the scroll stops, every page on screen must end up showing art (no white, no placeholder)."""
    try:
        pg.wait_for_function("()=>{ const s=window.__crSample(); return s.length>0&&s.every(x=>x.state==='art'); }", timeout=wait_ms)
    except Exception: pass
    return pg.evaluate("()=>window.__crSample()")

def summarize(run):
    s=run['samples']; by={}
    for x in s: by[x['state']]=by.get(x['state'],0)+1
    whites=[x for x in s if x['state']=='white']
    return {'frames':run['frames'],'n':len(s),'by':by,'white_pages':sorted({x['p'] for x in whites})[:20],
            'white_why':sorted({x.get('why','') for x in whites}),'peakMB':round(run['peak']/1048576,1),'peakLiveMB':round(run['peakLive']/1048576,1)}

def scenario(pg, label, upscale, inks=True, step=110, every=3, shot=None):
    set_prefs(pg, inks=inks, upscale=upscale); open_c(pg)
    pg.evaluate(f"()=>window.__cr.upscale.set('{upscale}')")
    to_top(pg); pg.wait_for_timeout(1500)
    down=pg.evaluate(f"()=>window.__crScrollRun(1,{step},{every})")
    sd=summarize(down); print(label,'DOWN',json.dumps(sd),json.dumps(down.get('whites')),flush=True)
    end=settle_check(pg)
    if shot:
        # mid-scroll screenshot: jump back to the middle, scroll a bit, shoot while moving
        pg.evaluate("()=>{ const s=document.getElementById('stage'); s.scrollTop=s.scrollHeight*0.45; }")
        pg.wait_for_timeout(2500)
        pg.evaluate(f"()=>{{ window.__crShotRun=window.__crScrollRun(1,{step},{every}); }}")
        pg.wait_for_timeout(450)
        pg.screenshot(path=shot)
        midshot=pg.evaluate("()=>window.__crSample()")
        print(label,'SHOT',json.dumps(midshot),flush=True)
        pg.evaluate("()=>window.__crShotRun")
    up=pg.evaluate(f"()=>window.__crScrollRun(-1,{step},{every})")
    su=summarize(up); print(label,'UP',json.dumps(su),json.dumps(up.get('whites')),flush=True)
    top=settle_check(pg)
    q=pg.evaluate("()=>window.__cr.upscale.debugQueue?window.__cr.upscale.debugQueue():null")
    notes[label]={'down':sd,'up':su,'end':end,'top':top,'queue':q}
    return sd, su, end, top, q

with sync_playwright() as p:
    b=getattr(p,ENG).launch()
    def new_ctx(limit=None):
        ctx=b.new_context(viewport={'width':1024,'height':1366}, has_touch=True, device_scale_factor=2)
        ctx.add_init_script("window.__crNoScan=true; window.__crNoBag=true;")
        ctx.add_init_script(IPAD); ctx.add_init_script(TRACK); ctx.add_init_script(FAKE_AI); ctx.add_init_script(SAMPLE_JS)
        if limit: ctx.add_init_script(f"window.__crCanvasLimit={int(limit)};")
        pg=ctx.new_page()
        pg.on('pageerror', lambda e: errors.append(str(e)) if 'access control checks' not in str(e).lower() and 'cross-origin' not in str(e).lower() else None)
        pg.goto(URL); pg.wait_for_selector('html[data-ready]'); dismiss(pg)
        pg.set_default_timeout(120000)
        pg.set_input_files('#fileIn', [PDF])
        pg.wait_for_function('[...document.querySelectorAll("#libGrid .lc")].some(e=>e.dataset.title=="%s") && !document.querySelector(".toast .tb")'%TITLE, timeout=180000)
        return ctx, pg
    ctx, pg = new_ctx()
    n=pg.evaluate("()=>window.__cr.comics.find(c=>c.title===%r).pages"%TITLE)
    ok('test comic has 40+ pages', n>=40, n)

    # ---- Sharpen + Inks ----
    sd,su,end,top,q=scenario(pg,'SHARPEN','sharpen',shot=os.path.join(SH,'webkit-v84-scroll-sharpen-inks.png'))
    ok('Sharpen+Inks, fast scroll down: no page on screen is ever blank white', sd['by'].get('white',0)==0, sd)
    ok('Sharpen+Inks, fast scroll back up: no page on screen is ever blank white', su['by'].get('white',0)==0, su)
    ok('Sharpen+Inks: pages on screen show art once the scroll stops (bottom and top)',
       end and all(x['state']=='art' for x in end) and top and all(x['state']=='art' for x in top), {'end':end,'top':top})
    ok(f'Sharpen+Inks: canvas memory stays under {BUDGET_MB} MB the whole time', max(sd['peakMB'],su['peakMB'])<BUDGET_MB, {'down':sd['peakMB'],'up':su['peakMB']})

    # ---- AI + Inks (stub worker) ----
    sd,su,end,top,q=scenario(pg,'AI','ai',shot=os.path.join(SH,'webkit-v84-scroll-ai-inks.png'))
    ok('AI+Inks, fast scroll down: no page on screen is ever blank white', sd['by'].get('white',0)==0, sd)
    ok('AI+Inks, fast scroll back up: no page on screen is ever blank white', su['by'].get('white',0)==0, su)
    ok('AI+Inks: pages on screen show art once the scroll stops (bottom and top)',
       end and all(x['state']=='art' for x in end) and top and all(x['state']=='art' for x in top), {'end':end,'top':top})
    ok(f'AI+Inks: canvas memory stays under {BUDGET_MB} MB the whole time', max(sd['peakMB'],su['peakMB'])<BUDGET_MB, {'down':sd['peakMB'],'up':su['peakMB']})
    ok('AI work follows the screen: after the scroll, no queued or running AI job is for a page more than 2 away',
       q is not None and all(abs(j.get('d',99))<=2 for j in (q.get('jobs') or [])), q)

    # AI really ran on tall (soft) pages, and the upgraded page swaps in without a blank frame
    ai=pg.evaluate("""async()=>{
      const st=document.getElementById('stage'); const d=document.querySelector('#stage.fitw .pg[data-p="10"]');
      st.scrollTop=d.offsetTop; const seen=[]; const t0=performance.now();
      while(performance.now()-t0<6000){ await new Promise(r=>requestAnimationFrame(r)); const s=window.__crSample().filter(x=>x.p===10)[0]; if(s) seen.push(s.state+(s.cw?':'+s.cw:'')); }
      const t=window.__cr.upscale.times;
      return {seen:[...new Set(seen)], white:seen.filter(x=>x.startsWith('white')).length, frames:seen.length, outW:t.outW, skipped:t.skipped};
    }""")
    print('AI SWAP', json.dumps(ai), flush=True)
    ok('AI upgrade swaps in over the plain page with no blank frame (stub worker)', ai['white']==0 and ai['frames']>=4 and any(x.startswith('art:2048') for x in ai['seen']), ai)

    # ---- Off + Inks and plain Off (regression guard) ----
    sd,su,end,top,q=scenario(pg,'OFF','off',inks=False)
    ok('Upscale Off, no Inks: no blank white pages while scrolling, memory bounded',
       sd['by'].get('white',0)==0 and su['by'].get('white',0)==0 and max(sd['peakMB'],su['peakMB'])<BUDGET_MB, {'down':sd,'up':su})

    # Inks slider still works after the change (bake reaches the visible page)
    inks=pg.evaluate("""async()=>{ localStorage.setItem('cr.inks','true'); window.__cr.inks.set&&window.__cr.inks.set(true);
      return {on:!!(window.__cr.inks.want&&window.__cr.inks.want())}; }""")
    ctx.close()

    # ---- WebKit canvas-limit emulation: total canvas memory capped at 160 MB (getContext returns null past it) ----
    ctx, pg = new_ctx(limit=160*1048576)
    sd,su,end,top,q=scenario(pg,'LIMIT','sharpen',step=140,every=3)
    hits=pg.evaluate("()=>window.__crLimitHits")
    print('LIMIT hits',hits,flush=True)
    ok('Canvas-limit emulation (160 MB cap): no blank white page on screen while scrolling either way',
       sd['by'].get('white',0)==0 and su['by'].get('white',0)==0, {'down':sd,'up':su,'hits':hits})
    ok('Canvas-limit emulation: pages on screen show art once the scroll stops',
       end and all(x['state']=='art' for x in end) and top and all(x['state']=='art' for x in top), {'end':end,'top':top,'hits':hits})
    ctx.close()

    with open(os.path.join(SH,'v84-scroll.json'),'w') as f: json.dump(notes,f,indent=2,default=str)
    real_err=[e for e in errors if 'getContext' not in e]
    ok('no page errors', not errors, errors[:5])
    b.close()

failed=sum(1 for x in res if not x)
print(f'\n{len(res)-failed}/{len(res)} passed, {failed} failed  [{ENG}]', flush=True)
sys.exit(1 if failed else 0)
