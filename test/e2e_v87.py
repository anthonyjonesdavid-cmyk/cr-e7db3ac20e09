"""cr-v87 suite: shuffle button next to +; opening grid does not reload; Width pages stay full-res at rest.
python3 test/e2e_v87.py [webkit]  (server on 127.0.0.1:8823)
"""
import sys, os, json, time, tempfile, shutil
from playwright.sync_api import sync_playwright

URL='http://127.0.0.1:8823/'; ENG=sys.argv[1] if len(sys.argv)>1 else 'webkit'
HERE=os.path.dirname(os.path.abspath(__file__))
T=os.path.join(HERE,'..','testpdfs'); SH=os.path.join(HERE,'..','shots'); os.makedirs(SH,exist_ok=True)
PDF=os.path.join(T,'Long_Scroll_01.pdf'); TITLE='Long Scroll 01'
BUDGET_MB=200
res=[]; errors=[]; notes={}
def ok(name,cond,extra=''):
    res.append(bool(cond)); print(('PASS' if cond else 'FAIL'),f'[{ENG}]',name,'' if cond else str(extra)[:1800],flush=True)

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

HOOK=r"""
(function(){
  window.__crReloads=0;
  try{
    const loc=window.location;
    const orig=loc.reload.bind(loc);
    loc.reload=function(){ window.__crReloads=(window.__crReloads||0)+1; /* do not actually reload mid-test */ };
  }catch(e){}
  window.__crGridLog={teardowns:0, splashRemoved:0, splashReadded:0, splashOnOff:0, opacityDrops:0, srcChanges:0, childRemoves:0, samples:[]};
  const arm=()=>{
    const log=window.__crGridLog;
    const root=document.documentElement;
    let lastOn=root.classList.contains('splash-on');
    let lastOp=null, lastEl=document.getElementById('splash');
    const mo=new MutationObserver(list=>{
      const el=document.getElementById('splash');
      if(lastEl && !el){ log.splashRemoved++; log.teardowns++; }
      if(!lastEl && el){ log.splashReadded++; log.teardowns++; }
      lastEl=el;
      for(const m of list){
        if(m.type==='attributes'&&m.attributeName==='src') log.srcChanges++;
        if(m.type==='childList'&&m.target&&m.target.id==='splash'){ log.childRemoves+=m.removedNodes.length; if(m.removedNodes.length>4) log.teardowns++; }
      }
    });
    mo.observe(document.documentElement,{subtree:true,childList:true,attributes:true,attributeFilter:['src','class']});
    function tick(){
      const on=root.classList.contains('splash-on');
      if(lastOn && !on){ /* fly-off starting is fine */ }
      if(!lastOn && on) log.splashOnOff++;
      lastOn=on;
      const el=document.getElementById('splash');
      if(el){
        const op=parseFloat(getComputedStyle(el).opacity);
        if(lastOp!=null && lastOp>0.85 && op<0.2 && !el.classList.contains('fly') && !el.classList.contains('out')) log.opacityDrops++;
        lastOp=op;
        log.samples.push({t:performance.now(),op,on,fly:el.classList.contains('fly'),out:el.classList.contains('out')});
        if(log.samples.length>400) log.samples.splice(0, log.samples.length-200);
      }
      if(document.getElementById('splash') || root.classList.contains('splash-on')) requestAnimationFrame(tick);
    }
    requestAnimationFrame(tick);
    window.__crGridLog._mo=mo;
  };
  if(document.readyState==='loading') document.addEventListener('DOMContentLoaded',arm); else arm();
})();
"""

TRACK=r"""
(function(){
  const list=[]; window.__crCanv=list;
  const ce=Document.prototype.createElement;
  Document.prototype.createElement=function(t,o){ const el=ce.call(this,t,o); if(String(t).toLowerCase()==='canvas') list.push(typeof WeakRef==='function'?new WeakRef(el):{deref:()=>el}); return el; };
  window.__crCanvMem=function(){ let b=0,n=0; for(let i=list.length-1;i>=0;i--){ const c=list[i].deref(); if(!c||!(c.width*c.height)){ if(!c||c.__crSeen) list.splice(i,1); else c.__crSeen=1; continue; } if(!c.__crHasCtx) continue; b+=c.width*c.height*4; n++; } return {bytes:b,n}; };
  const gc=HTMLCanvasElement.prototype.getContext;
  HTMLCanvasElement.prototype.getContext=function(type,opts){ const x=gc.call(this,type,opts); if(x) this.__crHasCtx=1; return x; };
})();
"""

REST=r"""
window.__crRestState=function(){
  const st=document.getElementById('stage'); if(!st) return [];
  const sr=st.getBoundingClientRect(), out=[], dpr=window.devicePixelRatio||2;
  document.querySelectorAll('#stage.fitw .pg').forEach(d=>{
    const r=d.getBoundingClientRect(); if(r.bottom<=sr.top+8||r.top>=sr.bottom-8) return;
    if(+d.dataset.p>=(window.__cr.R&&window.__cr.R.n||9999)) return;
    const ph=d.querySelector('img.pg-ph,.phn');
    const phVis=!!(ph && getComputedStyle(ph).display!=='none' && parseFloat(getComputedStyle(ph).opacity||'1')>0.2 && ph.getBoundingClientRect().height>8);
    const cs=[...d.querySelectorAll(':scope>canvas:not(.tile)')].filter(c=>{
      const s=getComputedStyle(c); return s.display!=='none' && parseFloat(s.opacity||'1')>0.2 && c.width*c.height;
    });
    const top=cs.find(c=>c.classList.contains('inks-baked'))||cs[0]||null;
    const cssW=Math.max(1,d.clientWidth);
    const full=!!(top && top.width>=cssW*dpr*0.85);
    out.push({p:+d.dataset.p, thumb:phVis && !full, full, cw:top&&top.width, cssW, loading:d.classList.contains('loading'), hasPh:!!ph, phVis});
  });
  return out;
};
window.__crFlick=async function(dir, step){
  const st=document.getElementById('stage'); let frames=0, peak=0;
  const end=()=>dir>0?st.scrollTop+st.clientHeight>=st.scrollHeight-2:st.scrollTop<=0;
  while(!end() && frames<80){ st.scrollTop+=dir*step; frames++; const m=window.__crCanvMem?window.__crCanvMem().bytes:0; if(m>peak) peak=m; await new Promise(r=>requestAnimationFrame(r)); }
  return {frames, peak, top:st.scrollTop};
};
"""

def seed_js(n=16, prog=2):
    return f'''async ()=>{{
      const make=(label,r,g,b)=>{{
        const c=document.createElement('canvas'); c.width=120; c.height=182;
        const x=c.getContext('2d'); x.fillStyle=`rgb(${{r}},${{g}},${{b}})`; x.fillRect(0,0,120,182);
        x.fillStyle='#fff'; x.font='bold 28px sans-serif'; x.textAlign='center';
        x.fillText(String(label),60,100);
        return new Promise(res=>c.toBlob(b=>b.arrayBuffer().then(res),'image/jpeg',.7));
      }};
      const thumbs=[], comics=[];
      const N={n}, PROG={prog};
      for(let i=0;i<N;i++){{
        const buf=await make(i+1, (i*37)%200+20, (i*53)%200+20, (i*19)%200+20);
        const rec={{id:'seed-'+i, title:'Seed Series '+(i+1), series:'Seed Series', cover:buf, pages:20, added:Date.now()-i*1000, aspect:0.66, coverV:99, page:0, progress:0, lastRead:0}};
        if(i<PROG){{ rec.lastRead=Date.now()-i*500; rec.progress=0.25+i*0.08; rec.page=4+i; }}
        comics.push(rec); thumbs.push({{id:rec.id, series:rec.series, title:rec.title, buf}});
      }}
      await new Promise((res,rej)=>{{ const r=indexedDB.open('cr-splash',1);
        r.onupgradeneeded=()=>r.result.createObjectStore('k');
        r.onsuccess=()=>{{ const d=r.result, t=d.transaction('k','readwrite'); t.objectStore('k').put(thumbs,'thumbs'); t.oncomplete=()=>{{d.close();res();}}; t.onerror=()=>rej(t.error); }};
        r.onerror=()=>rej(r.error);
      }});
      await new Promise((res,rej)=>{{ const r=indexedDB.open('comic-reader',3);
        r.onupgradeneeded=()=>{{ const d=r.result; if(!d.objectStoreNames.contains('comics')) d.createObjectStore('comics',{{keyPath:'id'}});
          if(!d.objectStoreNames.contains('chunks')) d.createObjectStore('chunks',{{keyPath:['id','i']}});
          if(!d.objectStoreNames.contains('queues')) d.createObjectStore('queues',{{keyPath:'id'}});
          if(!d.objectStoreNames.contains('overrides')) d.createObjectStore('overrides',{{keyPath:'k'}}); }};
        r.onsuccess=()=>{{ const d=r.result, t=d.transaction('comics','readwrite'); const s=t.objectStore('comics');
          s.clear(); comics.forEach(c=>s.put(c)); t.oncomplete=()=>{{d.close();res();}}; t.onerror=()=>rej(t.error); }};
        r.onerror=()=>rej(r.error);
      }});
      return {{n:comics.length}};
    }}'''

OLD_SW = """
const VERSION = 'cr-v85-test';
self.addEventListener('install', e => { e.waitUntil(caches.open(VERSION).then(c => c.addAll(['./','./index.html'])).then(()=>self.skipWaiting())); });
self.addEventListener('activate', e => { e.waitUntil(self.clients.claim()); });
self.addEventListener('fetch', e => {
  const req = e.request; if (req.method !== 'GET') return;
  const url = new URL(req.url); if (url.origin !== location.origin) return;
  e.respondWith(caches.match(req, { ignoreSearch: true }).then(hit => hit || fetch(req).then(r => {
    if (r.ok && r.type === 'basic') { const cp = r.clone(); caches.open(VERSION).then(c => c.put(req, cp)); } return r; })));
});
"""

def dismiss(pg):
    pg.evaluate("window.__crSplashHide&&window.__crSplashHide(true)")
    pg.wait_for_function("!document.getElementById('splash')||document.getElementById('splash').classList.contains('fly')||document.getElementById('splash').classList.contains('out')")
    pg.wait_for_timeout(120)

def set_reader_prefs(pg, inks=True):
    pg.evaluate("""(o)=>{
      localStorage.setItem('cr.pageTurn', JSON.stringify('swipe'));
      localStorage.setItem('cr.inks', JSON.stringify(!!o.inks));
      localStorage.setItem('cr.inksStrength', JSON.stringify(0.5));
      localStorage.setItem('cr.fitWidth', JSON.stringify(true));
      localStorage.setItem('cr.fitSingle', JSON.stringify(false));
    }""", {'inks':inks})

def shuf_info(pg):
    return pg.evaluate("""()=>{
      const sh=document.getElementById('cfShuffle'), plus=document.getElementById('importBtn');
      const hero=document.querySelector('.hero'), cf=document.getElementById('cf'), bar=document.querySelector('.tb-r')||document.querySelector('.topbar .tb-row');
      if(!sh||!plus) return {ok:false};
      const sr=sh.getBoundingClientRect(), pr=plus.getBoundingClientRect();
      const cfr=cf?cf.getBoundingClientRect():null;
      const overCf=!!(cfr && sr.bottom>cfr.top+4 && sr.top<cfr.bottom-4 && sr.right>cfr.left+4 && sr.left<cfr.right-4);
      const inBar=!!(bar && bar.contains(sh));
      const beforePlus=plus.previousElementSibling===sh;
      const sameSize=Math.abs(sr.width-pr.width)<=4 && Math.abs(sr.height-pr.height)<=4;
      const text=(sh.textContent||'').replace(/\\s+/g,'').trim();
      const vis=getComputedStyle(sh).visibility!=='hidden' && getComputedStyle(sh).display!=='none' && sr.width>10;
      return {ok:true, inBar, beforePlus, sameSize, overCf, text, vis, w:sr.width, h:sr.height, pw:pr.width, ph:pr.height,
        shX:sr.x, plusX:pr.x, y:sr.y, plusY:pr.y, aria:sh.getAttribute('aria-label')||'', title:sh.title||'',
        hasSvg:!!sh.querySelector('svg'), on:sh.classList.contains('on')};
    }""")

def wait_grid(pg, timeout=8000):
    pg.wait_for_function("document.getElementById('splash') && document.querySelector('#splash img, #splash .cell img, .spin img')", timeout=timeout)

def grid_report(pg):
    return pg.evaluate("""()=>({
      reloads:window.__crReloads||0,
      log:((l=>{ const { _mo, samples, ...rest}=l||{}; return {...rest, nSamples:(samples||[]).length}; })(window.__crGridLog||{})),
      ready:document.documentElement.dataset.ready,
      splashOn:document.documentElement.classList.contains('splash-on'),
      splash:!!document.getElementById('splash')
    })""")

def watch_navs(pg):
    rec={'loads':0,'navigations':0}
    def on_nav(frame):
        if frame==pg.main_frame: rec['navigations']+=1
    def on_load(): rec['loads']+=1
    pg.on('framenavigated', on_nav)
    pg.on('load', on_load)
    return rec

with sync_playwright() as p:
    b=getattr(p,ENG).launch()

    # ---------- Shuffle placement (iPad + iPhone) ----------
    def home_page(w,h):
        ctx=b.new_context(viewport={'width':w,'height':h}, has_touch=True, device_scale_factor=2)
        ctx.add_init_script("window.__crNoScan=true; window.__crNoBag=true;")
        ctx.add_init_script(IPAD)
        pg=ctx.new_page()
        pg.on('pageerror', lambda e: errors.append(str(e)) if 'access control checks' not in str(e).lower() and 'cross-origin' not in str(e).lower() else None)
        pg.goto(URL); pg.wait_for_selector('html[data-ready]'); dismiss(pg)
        pg.evaluate(seed_js(12,2))
        pg.reload(); pg.wait_for_selector('html[data-ready]'); dismiss(pg)
        pg.wait_for_function("document.querySelector('#cf')&&window.__cr&&window.__cr.comics.length>=12", timeout=30000)
        return ctx,pg

    ctx,pg=home_page(1024,1366)
    info=shuf_info(pg)
    print('SHUFFLE IPAD', json.dumps(info), flush=True)
    ok('Shuffle button is in the top bar immediately left of +, same size, icon only, not over the carousel (iPad)',
       info.get('ok') and info.get('inBar') and info.get('beforePlus') and info.get('sameSize')
       and info.get('vis') and not info.get('overCf') and info.get('hasSvg') and info.get('text')=='',
       info)
    ok('Shuffle and + are the same icbtn size on iPad (about 40px)',
       info.get('ok') and info.get('w',0)>=36 and info.get('h',0)>=36 and abs(info.get('w',0)-info.get('pw',0))<=4, info)
    pg.screenshot(path=os.path.join(SH,'webkit-v87-home-shuffle-bar.png'))
    pg.click('#cfShuffle'); pg.wait_for_timeout(300)
    after=pg.evaluate("()=>({order:window.__cr.carousel.order(), on:document.getElementById('cfShuffle').classList.contains('on')})")
    ok('Tapping the top-bar shuffle button still toggles shuffle on', after['order']=='shuffle' and after['on'] is True, after)
    # hidden on Library
    pg.click('#tabs [data-tab=library]'); pg.wait_for_timeout(120)
    hid=pg.evaluate("()=>{ const b=document.getElementById('cfShuffle'), s=getComputedStyle(b); return {vis:s.visibility, pe:s.pointerEvents, w:b.getBoundingClientRect().width}; }")
    ok('Shuffle button is hidden off Home (Library tab)', hid['vis']=='hidden' or hid['pe']=='none', hid)
    pg.click('#tabs [data-tab=home]'); pg.wait_for_timeout(200)
    ctx.close()

    ctx,pg=home_page(390,844)
    iph=shuf_info(pg)
    print('SHUFFLE IPHONE', json.dumps(iph), flush=True)
    ok('Shuffle button is in the top bar immediately left of +, same size, not over the carousel (iPhone)',
       iph.get('ok') and iph.get('inBar') and iph.get('beforePlus') and iph.get('sameSize')
       and iph.get('vis') and not iph.get('overCf') and iph.get('hasSvg'), iph)
    pg.screenshot(path=os.path.join(SH,'webkit-v87-home-shuffle-iphone.png'))
    ctx.close()

    # ---------- Opening grid: no mid-intro reload (warm SW and update) ----------
    profile=tempfile.mkdtemp(prefix='cr-v87-sw-')
    try:
        # First visit: install an "old" SW (skipWaiting + claim) and seed covers
        ctx=b.new_context(viewport={'width':1024,'height':1366}, has_touch=True, device_scale_factor=2,
                          service_workers='allow', ignore_https_errors=True)
        # Playwright persistent context would retain SW better; use storage + same origin by not closing... 
        # We'll use one context for install, then a second context can't share SW. Use the same context: first load old SW, then second goto with real SW.
        ctx.add_init_script("window.__crNoScan=true; window.__crNoBag=true;")
        ctx.add_init_script(IPAD)
        ctx.add_init_script(HOOK)
        def route_old(route):
            route.fulfill(status=200, content_type='text/javascript', body=OLD_SW)
        ctx.route(lambda u: '/sw.js' in u, route_old)
        pg=ctx.new_page()
        pg.on('pageerror', lambda e: errors.append(str(e)) if 'access control checks' not in str(e).lower() and 'cross-origin' not in str(e).lower() else None)
        pg.goto(URL); pg.wait_for_selector('html[data-ready]', timeout=30000)
        dismiss(pg)
        pg.evaluate(seed_js(20,3))
        # wait until the old SW is controlling
        try:
            pg.wait_for_function("navigator.serviceWorker && navigator.serviceWorker.controller", timeout=15000)
        except Exception as e:
            print('WARN no SW controller yet', e, flush=True)
        sw1=pg.evaluate("""async()=>{
          const regs=await navigator.serviceWorker.getRegistrations();
          return {ctrl:!!(navigator.serviceWorker.controller),
            script:navigator.serviceWorker.controller&&navigator.serviceWorker.controller.scriptURL,
            n:regs.length};
        }""")
        print('SW OLD', json.dumps(sw1), flush=True)
        ctx.unroute(lambda u: '/sw.js' in u)

        # UPDATE launch: reload with the real sw.js available. Hook is already in the page via init script on next load.
        nav=watch_navs(pg)
        # reset counters after this navigation starts
        pg.reload(wait_until='domcontentloaded')
        base_navs=nav['navigations']; base_loads=nav['loads']
        # wait out the grid window (~5s min before auto fly, plus a little)
        try:
            pg.wait_for_function("document.getElementById('splash')", timeout=8000)
        except Exception:
            pass
        pg.wait_for_timeout(3500)
        mid=grid_report(pg)
        mid['navs_during']=nav['navigations']-base_navs
        mid['loads_during']=nav['loads']-base_loads
        print('GRID UPDATE', json.dumps(mid), flush=True)
        ok('Update launch (old SW → new SW): no location.reload during the opening grid',
           mid['reloads']==0, mid)
        ok('Update launch: no extra main-frame navigation or load during the grid',
           mid['navs_during']==0 and mid['loads_during']==0, mid)
        ok('Update launch: splash was not torn down and restarted, and did not opacity-flash mid-grid',
           mid['log'].get('splashReadded',0)==0 and mid['log'].get('splashOnOff',0)==0 and mid['log'].get('opacityDrops',0)==0
           and mid['log'].get('teardowns',0)==0, mid)
        # let it finish (or skip) then do a warm second launch
        dismiss(pg)
        pg.wait_for_function("!document.getElementById('splash') || document.getElementById('splash').classList.contains('out') || document.getElementById('splash').classList.contains('fly')", timeout=8000)
        pg.wait_for_timeout(800)
        # ask any waiting worker to take over now that the grid is done (the app does this itself)
        pg.evaluate("""async()=>{ const r=await navigator.serviceWorker.getRegistration(); if(r&&r.waiting) r.waiting.postMessage('skipWaiting'); }""")
        pg.wait_for_timeout(400)

        # WARM launch (same session, SW already present)
        nav2=watch_navs(pg)
        pg.reload(wait_until='domcontentloaded')
        base2n, base2l=nav2['navigations'], nav2['loads']
        try:
            pg.wait_for_function("document.getElementById('splash')", timeout=8000)
        except Exception:
            pass
        pg.wait_for_timeout(3500)
        warm=grid_report(pg)
        warm['navs_during']=nav2['navigations']-base2n
        warm['loads_during']=nav2['loads']-base2l
        print('GRID WARM', json.dumps(warm), flush=True)
        ok('Warm second launch: no location.reload during the opening grid',
           warm['reloads']==0, warm)
        ok('Warm second launch: no extra main-frame navigation or load during the grid',
           warm['navs_during']==0 and warm['loads_during']==0, warm)
        ok('Warm second launch: splash was not torn down and restarted, and did not opacity-flash mid-grid',
           warm['log'].get('splashReadded',0)==0 and warm['log'].get('splashOnOff',0)==0 and warm['log'].get('opacityDrops',0)==0
           and warm['log'].get('teardowns',0)==0, warm)
        pg.screenshot(path=os.path.join(SH,'webkit-v87-grid-warm.png'))
        dismiss(pg)
        ctx.close()
    finally:
        shutil.rmtree(profile, ignore_errors=True)

    # ---------- Width full-res at rest, no lingering thumbs, memory budget ----------
    ctx=b.new_context(viewport={'width':1024,'height':1366}, has_touch=True, device_scale_factor=2)
    ctx.add_init_script("window.__crNoScan=true; window.__crNoBag=true;")
    ctx.add_init_script(IPAD); ctx.add_init_script(TRACK); ctx.add_init_script(REST)
    pg=ctx.new_page()
    pg.on('pageerror', lambda e: errors.append(str(e)) if 'access control checks' not in str(e).lower() and 'cross-origin' not in str(e).lower() else None)
    pg.goto(URL); pg.wait_for_selector('html[data-ready]'); dismiss(pg)
    pg.set_default_timeout(180000)
    set_reader_prefs(pg, inks=True)
    pg.set_input_files('#fileIn', [PDF])
    pg.wait_for_function('[...document.querySelectorAll("#libGrid .lc")].some(e=>e.dataset.title=="%s") && !document.querySelector(".toast .tb")'%TITLE, timeout=180000)
    pg.click('#tabs [data-tab=library]'); pg.wait_for_timeout(80)
    pg.locator(f'.lc[data-title="{TITLE}"]').click(); pg.wait_for_selector('#reader:not(.hidden)')
    pg.wait_for_function("document.querySelector('#stage.fitw .pg canvas')", timeout=60000)
    pg.wait_for_timeout(800)

    def rest_ok(label, wait=350):
        pg.wait_for_timeout(wait)
        # give refillVisible one more beat if a thumb is mid-swap
        try:
            pg.wait_for_function("()=>{ const s=window.__crRestState(); return s.length>0 && s.every(x=>x.full && !x.thumb); }", timeout=2500)
        except Exception:
            pass
        st=pg.evaluate("()=>{ const s=window.__crRestState(); const m=window.__crCanvMem(); return {s, peakMB:Math.round((window.__crPeak||m.bytes)/1048576*10)/10, memMB:Math.round(m.bytes/1048576*10)/10, n:m.n}; }")
        print(label, json.dumps(st), flush=True)
        notes[label]=st
        return st

    # scroll forward a good way
    fwd=pg.evaluate("()=>window.__crFlick(1, 420)")
    print('FLICK DOWN', json.dumps(fwd), flush=True)
    down=rest_ok('REST AFTER DOWN')
    ok('After scrolling forward, every visible page at rest is full-res (no lingering thumb past ~300 ms)',
       down['s'] and all(x['full'] and not x['thumb'] for x in down['s']), down)

    # scroll back
    back=pg.evaluate("()=>window.__crFlick(-1, 420)")
    print('FLICK UP', json.dumps(back), flush=True)
    up=rest_ok('REST AFTER UP')
    ok('After scrolling back, every visible page at rest is full-res (no lingering thumb past ~300 ms)',
       up['s'] and all(x['full'] and not x['thumb'] for x in up['s']), up)

    # another faster flick both ways from mid-book
    pg.evaluate("()=>{ const s=document.getElementById('stage'); s.scrollTop=s.scrollHeight*0.4; }")
    pg.wait_for_timeout(200)
    pg.evaluate("()=>window.__crFlick(1, 700)")
    pg.evaluate("()=>window.__crFlick(-1, 700)")
    both=rest_ok('REST AFTER FAST FLICKS')
    ok('After fast flicks forward then back, every visible page at rest is full-res, no visible thumb',
       both['s'] and all(x['full'] and not x['thumb'] for x in both['s']), both)
    peak=pg.evaluate("()=>window.__crCanvMem().bytes")
    peakMB=round(peak/1048576,1)
    peaks=[down.get('memMB',0), up.get('memMB',0), both.get('memMB',0), peakMB]
    print('MEM', peaks, flush=True)
    ok(f'Width-scroll canvas memory stays under {BUDGET_MB} MB', max(peaks)<BUDGET_MB, {'peaks':peaks})
    pg.screenshot(path=os.path.join(SH,'webkit-v87-width-rest.png'))
    ctx.close()

    # sharpness UI is gone
    ctx=b.new_context(viewport={'width':1024,'height':1366}, has_touch=True, device_scale_factor=2)
    ctx.add_init_script("window.__crNoScan=true; window.__crNoBag=true;"); ctx.add_init_script(IPAD)
    pg=ctx.new_page()
    pg.goto(URL); pg.wait_for_selector('html[data-ready]'); dismiss(pg)
    gone=pg.evaluate("""()=>({
      upProg:!!document.getElementById('upProg'),
      upscale:!!(window.__cr&&window.__cr.upscale),
      setting:document.body.innerText.includes('Page sharpness'),
      stored:localStorage.getItem('cr.upscale')
    })""")
    print('REMOVED', json.dumps(gone), flush=True)
    ok('Page sharpness UI and runtime are gone (#upProg, __cr.upscale, Settings label, cr.upscale)',
       not gone['upProg'] and not gone['upscale'] and not gone['setting'] and gone['stored'] is None, gone)
    ctx.close()

    if errors:
        for e in errors: print('PAGEERROR', e, flush=True)
        ok('no page errors', False, errors[:4])
    else:
        ok('no page errors', True)

    b.close()

failed=sum(1 for x in res if not x)
print(f'\n{len(res)-failed}/{len(res)} passed, {failed} failed  [{ENG}]', flush=True)
sys.exit(1 if failed else 0)
