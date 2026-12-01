"""cr-v88 suite: foil shine on 3-4 opening-grid covers; skipped under reduced motion; fly-off kept.
python3 test/e2e_v88.py [webkit]  (server on 127.0.0.1:8823)
"""
import sys, os, json
from playwright.sync_api import sync_playwright

URL='http://127.0.0.1:8823/'; ENG=sys.argv[1] if len(sys.argv)>1 else 'webkit'
HERE=os.path.dirname(os.path.abspath(__file__))
SH=os.path.join(HERE,'..','shots'); os.makedirs(SH,exist_ok=True)
res=[]; errors=[]
def ok(name,cond,extra=''):
    res.append(bool(cond)); print(('PASS' if cond else 'FAIL'),f'[{ENG}]',name,'' if cond else str(extra)[:1600],flush=True)

def seed_js(n, prog=0):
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
        thumbs.push({{id:rec.id, series:rec.series, title:rec.title, buf}});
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

FOIL_INFO='''()=>{
  const el=document.getElementById('splash');
  const cells=[...document.querySelectorAll('#splash .spcell.foil')];
  const foils=[...document.querySelectorAll('#splash .spcell.foil .spfoil')];
  const canvases=el?el.querySelectorAll('canvas').length:0;
  const info=window.__crSplashFoil||null;
  const styles=foils.map(f=>{
    const s=getComputedStyle(f);
    return {op:s.opacity, mix:s.mixBlendMode, pos:s.position, anim:s.animationName, dur:s.animationDuration, delay:s.animationDelay};
  });
  const ids=[...new Set(cells.map(c=>{ const im=c.querySelector('img'); return (im&&(im.dataset.id||im.dataset.key))||''; }))].filter(Boolean);
  const delays=styles.map(s=>parseFloat(s.delay)||0);
  const durs=styles.map(s=>parseFloat(s.dur)||0);
  return {has:!!(el&&el.classList.contains('has')), nCells:cells.length, nFoils:foils.length, unique:ids.length, ids,
    canvases, info, styles, delays, durs, homeHidden:document.getElementById('home')&&document.getElementById('home').classList.contains('hidden')};
}'''

def new_page(b, w=1024, h=1366, dpr=2, reduced=False):
    kwargs=dict(viewport={'width':w,'height':h},has_touch=True,device_scale_factor=dpr)
    if reduced: kwargs['reduced_motion']='reduce'
    ctx=b.new_context(**kwargs)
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

with sync_playwright() as p:
    b=getattr(p,ENG).launch()

    # Seed, then a real launch so the opening grid has covers
    ctx,pg=new_page(b)
    boot(pg); skip_splash(pg)
    seeded=pg.evaluate(seed_js(40, prog=3))
    ok('seeded library for the opening grid', seeded['n']==40, seeded)
    pg.reload(wait_until='domcontentloaded')
    pg.wait_for_function("document.getElementById('splash')&&document.getElementById('splash').classList.contains('has')", timeout=15000)
    # foil starts on the next frames after .has
    pg.wait_for_function("window.__crSplashFoil && window.__crSplashFoil.n>=0", timeout=4000)
    # mid-shine: wait until at least one overlay is visible, or a short beat
    try:
        pg.wait_for_function("""()=>{
          const foils=[...document.querySelectorAll('#splash .spcell.foil .spfoil')];
          return foils.some(f=>parseFloat(getComputedStyle(f).opacity)>0.15);
        }""", timeout=1500)
    except Exception:
        pg.wait_for_timeout(180)
    info=pg.evaluate(FOIL_INFO)
    print('FOIL', json.dumps({k:info[k] for k in info if k!='styles'}), 'styles', info.get('styles'), flush=True)
    ok('Foil shine applies to 3 or 4 unique covers in the opening grid',
       info['has'] and 3<=info['nCells']<=4 and info['unique']==info['nCells'] and (info['info'] or {}).get('n')==info['nCells'],
       info)
    ok('Foil is a CSS overlay (no canvas in the splash, mix-blend-mode, absolutely positioned)',
       info['canvases']==0 and info['nFoils']==info['nCells'] and info['styles'] and all(s['pos']=='absolute' and s['mix'] in ('screen','plus-lighter','overlay','color-dodge') for s in info['styles']),
       info)
    ok('Shine durations are about 600–900 ms and the covers are slightly staggered',
       info['durs'] and all(0.55<=d<=0.95 for d in info['durs']) and (len(info['delays'])<=1 or max(info['delays'])-min(info['delays'])>0.04),
       {'durs':info['durs'],'delays':info['delays']})
    pg.screenshot(path=os.path.join(SH,'webkit-v88-foil.png'))
    print('SHOT', os.path.join(SH,'webkit-v88-foil.png'), flush=True)

    # Fly-off still happens (do not wait the full 5s: request hide now, after shine has been seen)
    pg.evaluate("window.__crSplashHide&&window.__crSplashHide(true)")
    pg.wait_for_function("window.__crSplashFly&&window.__crSplashFly.started", timeout=4000)
    mid=pg.evaluate("""()=>{
      const el=document.getElementById('splash');
      const fly=window.__crSplashFly||{};
      const tiles=[...el.querySelectorAll('.sprow img,.sprow i')].filter(t=>t.style.visibility!=='hidden' && t.style.transform);
      const flying=tiles.filter(t=>{
        const m=(t.style.transform||'').match(/translate3d\\(([\\-\\d.]+)px,\\s*([\\-\\d.]+)px/);
        const dx=m?+m[1]:0, dy=m?+m[2]:0; return Math.hypot(dx,dy)>80;
      });
      return {started:!!fly.started, nTiles:fly.tiles||0, nFlying:flying.length, fly:el&&el.classList.contains('fly')};
    }""")
    print('FLY', json.dumps(mid), flush=True)
    ok('The opening grid still flies outward after the shine',
       mid['started'] and mid['fly'] and mid['nFlying']>=8, mid)
    ctx.close()

    # Reduced motion: no foil, splash still goes away
    ctx,pg=new_page(b, reduced=True)
    boot(pg); skip_splash(pg)
    pg.evaluate(seed_js(40, prog=3))
    pg.reload(wait_until='domcontentloaded')
    pg.wait_for_selector('html[data-ready]', timeout=15000)
    # reduced motion skips the fly-off; wait for has or for splash to already be gone
    try:
        pg.wait_for_function("document.getElementById('splash')&&document.getElementById('splash').classList.contains('has') || !document.getElementById('splash') || document.getElementById('splash').classList.contains('out')", timeout=8000)
    except Exception:
        pass
    pg.wait_for_timeout(250)
    rm=pg.evaluate("""()=>{
      const el=document.getElementById('splash');
      const foil=window.__crSplashFoil||null;
      const n=document.querySelectorAll('#splash .spcell.foil, #splash .spfoil').length;
      // overlay nodes may exist at opacity 0; "shine applied" means .foil class or a running animation
      const shining=document.querySelectorAll('#splash .spcell.foil').length;
      return {foil, shining, splash:!!el, splashOn:document.documentElement.classList.contains('splash-on'),
        out:!!(el&&(el.classList.contains('out')||!el)), has:!!(el&&el.classList.contains('has'))};
    }""")
    print('REDUCED', json.dumps(rm), flush=True)
    ok('Reduced motion skips the foil shine',
       rm['shining']==0 and (rm['foil'] is None or rm['foil'].get('n')==0 or rm['foil'].get('skipped') is True),
       rm)
    # still can dismiss / leave the intro
    pg.evaluate("window.__crSplashHide&&window.__crSplashHide(true)")
    pg.wait_for_function("!document.getElementById('splash') || document.getElementById('splash').classList.contains('out') || !document.documentElement.classList.contains('splash-on')", timeout=5000)
    ok('Reduced motion still dismisses the opening grid',
       pg.evaluate("()=>!document.documentElement.classList.contains('splash-on') || !document.getElementById('splash') || document.getElementById('splash').classList.contains('out')"),
       rm)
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
