"""cr-v81 suite (updated for v83): opening-grid flicker fix is kept; the v81 shelf-landing exit is reverted.
python3 test/e2e_v81.py [webkit]  (server on 127.0.0.1:8823)
"""
import sys, os, json, time
from playwright.sync_api import sync_playwright

URL='http://127.0.0.1:8823/'; ENG=sys.argv[1] if len(sys.argv)>1 else 'webkit'
HERE=os.path.dirname(os.path.abspath(__file__))
SH=os.path.join(HERE,'..','shots'); os.makedirs(SH,exist_ok=True)
res=[]; errors=[]
def ok(name,cond,extra=''):
    res.append(bool(cond)); print(('PASS' if cond else 'FAIL'),f'[{ENG}]',name,'' if cond else str(extra)[:1200],flush=True)

def seed_js(n, prog=0, snap_exclude_prog=False, extra_dup=False):
    """n unique issues. The first `prog` are in-progress Continue Reading.
    If snap_exclude_prog, the splash snapshot omits those (v83 no longer pins them into a full snapshot)."""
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
        comics.push(rec);
        if(!({str(bool(snap_exclude_prog)).lower()} && i<PROG)) thumbs.push({{id:rec.id, series:rec.series, title:rec.title, buf}});
      }}
      if({str(bool(extra_dup)).lower()}){{
        const buf=await make('DUP', 20,20,20);
        comics.push({{id:'seed-dup', title:'Seed Series 1', series:'Seed Series', cover:buf, pages:1, added:Date.now(), aspect:0.66, coverV:99}});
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
      return {{n:comics.length, unique:{n}, prog:PROG, snap:thumbs.length}};
    }}'''

OBS='''()=>new Promise(done=>{
  const frames=[], steady=[], longTasks=[];
  let hasAt=0, last=performance.now(), start=last, inSteady=false;
  const mut={srcChanges:0, childAdds:0, childRemoves:0, frames:0, srcStable:false, nImgs:0};
  let armed=false, startSrc=[];
  const mo=new MutationObserver(list=>{
    if(!armed) return;
    for(const m of list){
      if(m.type==='attributes'&&m.attributeName==='src') mut.srcChanges++;
      if(m.type==='childList'){ mut.childAdds+=m.addedNodes.length; mut.childRemoves+=m.removedNodes.length; }
    }
  });
  try{
    const po=new PerformanceObserver(list=>{
      for(const e of list.getEntries()) longTasks.push({n:e.name,d:Math.round(e.duration),t:Math.round(e.startTime)});
    });
    po.observe({type:'longtask',buffered:true});
  }catch(e){}
  function arm(el){
    armed=true;
    const spin=el.querySelector('.spin')||el;
    mo.observe(spin,{subtree:true,childList:true,attributes:true,attributeFilter:['src']});
    startSrc=[...el.querySelectorAll('.sprow img')].map(i=>i.src);
    mut.nImgs=startSrc.length;
  }
  function tick(now){
    const dt=now-last; last=now; frames.push(dt);
    const el=document.getElementById('splash');
    if(el && el.classList.contains('has') && !inSteady){ inSteady=true; hasAt=now-start; if(!armed) arm(el); }
    if(inSteady && el && !el.classList.contains('fly') && !el.classList.contains('out')){ steady.push(dt); mut.frames++; }
    if(!el || el.classList.contains('fly') || el.classList.contains('out') || now-start>6800){
      mo.disconnect();
      const imgs=el?[...el.querySelectorAll('.sprow img')]:[];
      const endSrc=imgs.map(i=>i.src);
      mut.srcStable=armed && startSrc.length===endSrc.length && startSrc.every((s,i)=>s===endSrc[i]);
      const sum=a=>a.reduce((x,y)=>x+y,0);
      const stats=a=>({n:a.length, mean:a.length?Math.round(sum(a)*10/a.length)/10:0, max:Math.round(Math.max(0,...a)*10)/10,
        long50:a.filter(d=>d>50).length, over32:a.filter(d=>d>32).length});
      const g=window.__crSplashGrid;
      let repeats=0, neighbors=0, unique=0;
      if(g&&g.keys){
        const flat=g.keys.flat().filter(Boolean); unique=new Set(flat).size; repeats=flat.length-unique;
        const rows=g.rows, cols=g.cols, k=g.keys, wrap=c=>(c%cols+cols)%cols;
        for(let r=0;r<rows;r++) for(let c=0;c<cols;c++){
          const key=k[r]&&k[r][c]; if(!key) continue;
          for(const [dr,dc] of [[0,1],[1,-1],[1,0],[1,1]]){
            const rr=r+dr, cc=wrap(c+dc); if(rr<0||rr>=rows) continue;
            if(k[rr]&&k[rr][cc]===key) neighbors++;
          }
        }
      }
      done({all:stats(frames), steady:stats(steady), hasAt:Math.round(hasAt), duration:Math.round(now-start),
        longTasks:longTasks.length, maxLong:longTasks.reduce((m,e)=>Math.max(m,e.d),0),
        splashClass:el?el.className:'gone', hasImgs:el?el.querySelectorAll('img').length:0,
        grid:g?{rows:g.rows,cols:g.cols,cells:g.rows*g.cols,unique,repeats,neighbors}:null,
        mut});
      return;
    }
    requestAnimationFrame(tick);
  }
  requestAnimationFrame(tick);
})'''

def new_page(p, w=1024, h=1366, dpr=2, reduced=False):
    kwargs=dict(viewport={'width':w,'height':h},has_touch=True,device_scale_factor=dpr)
    if reduced: kwargs['reduced_motion']='reduce'
    ctx=p.new_context(**kwargs)
    ctx.add_init_script("window.__crNoScan=true; window.__crNoBag=true;")
    pg=ctx.new_page()
    pg.on('pageerror',lambda e:errors.append(str(e)) if 'access control checks' not in str(e).lower() and 'cross-origin' not in str(e).lower() else None)
    return ctx, pg

def boot(pg):
    pg.goto(URL, wait_until='domcontentloaded'); pg.wait_for_selector('html[data-ready]',timeout=30000)

def skip_splash(pg):
    pg.evaluate("window.__crSplashHide&&window.__crSplashHide(true)")
    pg.wait_for_function("!document.getElementById('splash')||document.getElementById('splash').classList.contains('fly')||document.getElementById('splash').classList.contains('out')")
    pg.wait_for_timeout(200)

def luma_of(path):
    from PIL import Image
    im=Image.open(path).convert('RGB')
    if im.size[0]*im.size[1]==0: return 0
    r,g,b=im.resize((1,1), Image.BOX).getpixel((0,0))
    return 0.2126*r+0.7152*g+0.0722*b

def midflight_info(pg):
    return pg.evaluate("""()=>{
      const fly=window.__crSplashFly||{};
      const el=document.getElementById('splash');
      const tiles=el?[...el.querySelectorAll('.sprow img,.sprow i')].filter(t=>t.style.visibility!=='hidden' && t.style.transform):[];
      const flying=tiles.map(t=>{
        const m=(t.style.transform||'').match(/translate3d\\(([\\-\\d.]+)px,\\s*([\\-\\d.]+)px/);
        const dx=m?+m[1]:0, dy=m?+m[2]:0;
        return {id:(t.dataset&&t.dataset.id)||'', dist:Math.hypot(dx,dy), rot:(t.style.transform||'').includes('rotate')};
      }).filter(t=>t.dist>80);
      return {started:!!fly.started, done:!!fly.done, nTiles:fly.tiles||0, nFlying:flying.length,
        clones:document.querySelectorAll('#splash .splands img, .splands img').length,
        splashClass:el?el.className:'gone',
        fly:!!(el&&el.classList.contains('fly')),
        reveal:!!(el&&el.classList.contains('reveal')),
        splashOn:document.documentElement.classList.contains('splash-on'),
        landOn:document.documentElement.classList.contains('splash-land')};
    }""")

def pump_fly(pg, ms=280):
    pg.evaluate("""ms=>new Promise(res=>{
      window.__crSplashHide&&window.__crSplashHide(true);
      const t0=performance.now();
      (function tick(now){ if(window.__crSplashFly&&window.__crSplashFly.started&&now-t0>=ms) res(true); else requestAnimationFrame(tick); })();
    })""", ms)

def home_state(pg):
    return pg.evaluate("""()=>{
      const row=document.getElementById('contRow');
      const rcs=row?[...row.querySelectorAll('.rc[data-id]')]:[];
      return {
        splash:!!document.getElementById('splash'),
        splashOn:document.documentElement.classList.contains('splash-on'),
        homeHidden:document.getElementById('home').classList.contains('hidden'),
        shelfHidden:document.getElementById('shelf').classList.contains('hidden'),
        ids:rcs.map(el=>el.dataset.id),
        bars:rcs.map(el=>({id:el.dataset.id, pl:!!el.querySelector('.pl:not(.none)'), wait:el.classList.contains('spwait'), fade:el.classList.contains('spfade'), opacity:getComputedStyle(el).opacity})),
        afterVol:!!(row && row.previousElementSibling && row.previousElementSibling.classList.contains('volshelf')),
        inRows:!!(row && row.parentElement && row.parentElement.classList.contains('rows')),
        text:(document.getElementById('homeScroll')||{}).innerText||'',
        covers:document.querySelectorAll('#home img').length,
        cont:!!row
      };
    }""")

with sync_playwright() as p:
    b=getattr(p,ENG).launch()

    lab='ipad-portrait'
    ctx,pg=new_page(b, 1024, 1366, 2)
    boot(pg); skip_splash(pg)
    seeded=pg.evaluate(seed_js(100, prog=3, snap_exclude_prog=True))
    ok(f'{lab}: seeded 100 unique issues, 3 in-progress left out of the snapshot',
       seeded['unique']==100 and seeded['prog']==3 and seeded['snap']==97, json.dumps(seeded))
    pg.reload(wait_until='domcontentloaded')
    after=pg.evaluate(OBS)
    g=after.get('grid') or {}
    print('GRID', json.dumps(g), 'MUT', json.dumps(after.get('mut')), flush=True)
    pins=['seed-0','seed-1','seed-2']
    ok(f'{lab}: large library fills the grid with no repeats and no identical neighbors',
       g.get('cells',0)>=40 and g.get('unique')==g.get('cells') and g.get('repeats')==0 and g.get('neighbors')==0 and after.get('hasImgs',0)>0,
       json.dumps(g))
    mut=after.get('mut') or {}
    ok(f'{lab}: after covers appear, no tile changes image (no src swap or img rebuild) until fly-out',
       mut.get('srcStable') is True and mut.get('srcChanges',1)==0 and mut.get('childAdds',1)==0 and mut.get('childRemoves',1)==0 and mut.get('nImgs',0)>0,
       json.dumps(mut))

    ctx.close()
    ctx,pg=new_page(b, 1024, 1366, 2)
    boot(pg)
    skip_splash(pg)
    pg.evaluate(seed_js(100, prog=3, snap_exclude_prog=True))
    pg.reload(wait_until='domcontentloaded')
    pg.wait_for_function("document.getElementById('splash') && document.getElementById('splash').classList.contains('has')", timeout=15000)
    luma_samples=[]
    clip={'x':200,'y':300,'width':600,'height':600}
    for i in range(8):
        path=os.path.join(SH, f'webkit-v81-intro-luma-{i}.jpg')
        if pg.evaluate("()=>{ const el=document.getElementById('splash'); return !el || el.classList.contains('fly') || el.classList.contains('out'); }"):
            break
        pg.screenshot(path=path, full_page=False, clip=clip, type='jpeg', quality=40)
        luma_samples.append(luma_of(path))
        pg.wait_for_timeout(50)
    print('LUMA', luma_samples, flush=True)
    jumps=[abs(luma_samples[i]-luma_samples[i-1]) for i in range(1,len(luma_samples))]
    blank=[L for L in luma_samples if L<2 or L>200]
    ok(f'{lab}: intro frame samples have no blank/white flashes or large luminance flips',
       len(luma_samples)>=4 and not blank and (not jumps or max(jumps)<25),
       json.dumps({'luma':luma_samples,'jumps':jumps}))

    # Mid-flight fly-off (no landing clones). Keep rAF pumping so CSS transitions run.
    pump_fly(pg, 300)
    mid=midflight_info(pg)
    shot=os.path.join(SH, 'webkit-v81-fly-ipad-portrait.png')
    pg.screenshot(path=shot, full_page=False)
    print('MID', json.dumps(mid), 'shot', shot, os.path.getsize(shot) if os.path.isfile(shot) else 0, flush=True)
    ok(f'{lab}: mid-flight, covers fly outward (no shelf-landing clones)',
       mid.get('started') and mid.get('fly') and mid.get('nFlying',0)>=8 and mid.get('clones',-1)==0 and mid.get('reveal'),
       json.dumps(mid))
    ok(f'{lab}: mid-flight screenshot was saved', os.path.isfile(shot) and os.path.getsize(shot)>20000, shot)

    pg.wait_for_function("window.__crSplashFly && window.__crSplashFly.done && !document.getElementById('splash')", timeout=4000)
    home=home_state(pg)
    landed=os.path.join(SH, 'webkit-v81-home-ipad-portrait.png')
    pg.screenshot(path=landed, full_page=False)
    ok(f'{lab}: after the fly-off, Home is up, Continue Reading shows the in-progress covers with progress bars, and no tile is stuck hidden',
       (not home['splash'] and not home['splashOn'] and not home['homeHidden'] and not home['shelfHidden']
        and set(pins).issubset(set(home['ids']))
        and all(b['pl'] and not b['wait'] and not b['fade'] and float(b['opacity'])>0.9 for b in home['bars'] if b['id'] in pins)
        and home['inRows'] and home['afterVol']),
       json.dumps(home))
    ctx.close()

    # ---- Long Continue Reading row: after the fly-off, every slot is visible ----
    ctx,pg=new_page(b, 1024, 1366, 2)
    boot(pg); skip_splash(pg)
    pg.evaluate(seed_js(40, prog=16, snap_exclude_prog=False))
    pg.reload(wait_until='domcontentloaded')
    pg.wait_for_function("document.getElementById('splash') && document.getElementById('splash').classList.contains('has')", timeout=15000)
    pump_fly(pg, 200)
    mid=midflight_info(pg)
    ok(f'{lab}: with a long Continue Reading row, mid-flight is still the outward fly-off (no landing clones)',
       mid.get('started') and mid.get('fly') and mid.get('clones',-1)==0 and mid.get('nFlying',0)>=8,
       json.dumps(mid))
    pg.wait_for_function("window.__crSplashFly && window.__crSplashFly.done && !document.getElementById('splash')", timeout=4000)
    vis=pg.evaluate("""()=>{
      const rcs=[...document.querySelectorAll('#contRow .rc[data-id]')];
      return rcs.map(el=>({id:el.dataset.id, op:parseFloat(getComputedStyle(el).opacity), wait:el.classList.contains('spwait'), fade:el.classList.contains('spfade')}));
    }""")
    ok(f'{lab}: after the intro, every Continue Reading tile is visible',
       len(vis)>=8 and all(v['op']>0.9 and not v['wait'] and not v['fade'] for v in vis),
       json.dumps(vis))
    ctx.close()

    # ---- No in-progress: fly-out, Home appears, no landing clones ----
    ctx,pg=new_page(b, 1024, 1366, 2)
    boot(pg); skip_splash(pg)
    pg.evaluate(seed_js(40, prog=0))
    pg.reload(wait_until='domcontentloaded')
    pg.wait_for_function("document.getElementById('splash') && document.getElementById('splash').classList.contains('has')", timeout=15000)
    pump_fly(pg, 200)
    none=midflight_info(pg)
    ok(f'{lab}: with nothing in progress, covers fly out as before (no landing clones)',
       none.get('started') and none.get('fly') is True and none.get('clones',-1)==0 and none.get('nFlying',0)>=8,
       json.dumps(none))
    pg.wait_for_function("!document.getElementById('splash')", timeout=4000)
    home=home_state(pg)
    ok(f'{lab}: with nothing in progress, Home appears normally and has no Continue Reading row',
       not home['splash'] and not home['homeHidden'] and not home['cont'] and home['covers']>0, json.dumps(home))
    ctx.close()

    # ---- Reduced motion skips the fly and still shows Home ----
    ctx,pg=new_page(b, 1024, 1366, 2, reduced=True)
    boot(pg); skip_splash(pg)
    pg.evaluate(seed_js(40, prog=3))
    pg.reload(wait_until='domcontentloaded')
    pg.wait_for_function("document.documentElement.dataset.ready==='1'", timeout=15000)
    pg.evaluate("window.__crSplashHide&&window.__crSplashHide(true)")
    pg.wait_for_function("!document.getElementById('splash') || document.getElementById('splash').classList.contains('out')", timeout=4000)
    pg.wait_for_timeout(500)
    rm=pg.evaluate("""()=>({splash:!!document.getElementById('splash'), splashOn:document.documentElement.classList.contains('splash-on'),
      clones:document.querySelectorAll('.splands img').length,
      ids:[...document.querySelectorAll('#contRow .rc[data-id]')].map(el=>el.dataset.id),
      stuck:[...document.querySelectorAll('#contRow .rc')].filter(el=>el.classList.contains('spwait')||parseFloat(getComputedStyle(el).opacity)<0.5).length,
      homeHidden:document.getElementById('home').classList.contains('hidden')})""")
    ok(f'{lab}: reduced motion skips the fly-off and still shows Continue Reading on Home',
       not rm['splashOn'] and rm['clones']==0 and set(pins).issubset(set(rm['ids'])) and rm['stuck']==0 and not rm['homeHidden'],
       json.dumps(rm))
    ctx.close()

    # ---- Other viewports: fly-off + Home layout holds ----
    for name,w,h,dpr in [('ipad-landscape',1366,1024,2),('iphone-portrait',390,844,3),('ipad-splitish',700,1024,2)]:
        ctx,pg=new_page(b, w, h, dpr)
        boot(pg); skip_splash(pg)
        pg.evaluate(seed_js(80, prog=3, snap_exclude_prog=True))
        pg.reload(wait_until='domcontentloaded')
        pg.wait_for_function("document.getElementById('splash') && document.getElementById('splash').classList.contains('has')", timeout=15000)
        pump_fly(pg, 300)
        mid=midflight_info(pg)
        shot=os.path.join(SH, f'webkit-v81-fly-{name}.png')
        pg.screenshot(path=shot, full_page=False)
        print(f'MID {name}', json.dumps(mid), 'shot', os.path.getsize(shot) if os.path.isfile(shot) else 0, flush=True)
        ok(f'{name}: mid-flight, covers fly outward (no shelf-landing clones)',
           mid.get('started') and mid.get('fly') and mid.get('nFlying',0)>=4 and mid.get('clones',-1)==0,
           json.dumps(mid))
        pg.wait_for_function("window.__crSplashFly && window.__crSplashFly.done && !document.getElementById('splash')", timeout=4000)
        home=home_state(pg)
        ok(f'{name}: after the fly-off, Home layout is unchanged (Continue Reading under the spine shelf, with progress bars)',
           not home['splash'] and not home['splashOn'] and not home['homeHidden']
           and set(pins).issubset(set(home['ids'])) and sum(1 for b in home['bars'] if b['pl'])>=3 and home['inRows'] and home['afterVol'],
           json.dumps(home))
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
