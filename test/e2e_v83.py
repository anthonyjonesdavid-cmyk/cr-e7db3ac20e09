"""cr-v83 suite: opening grid uses the pre-v81 outward fly-off; v81 flicker fix is kept.
python3 test/e2e_v83.py [webkit]  (server on 127.0.0.1:8823)
"""
import sys, os, json
from playwright.sync_api import sync_playwright

URL='http://127.0.0.1:8823/'; ENG=sys.argv[1] if len(sys.argv)>1 else 'webkit'
HERE=os.path.dirname(os.path.abspath(__file__))
SH=os.path.join(HERE,'..','shots'); os.makedirs(SH,exist_ok=True)
res=[]; errors=[]
def ok(name,cond,extra=''):
    res.append(bool(cond)); print(('PASS' if cond else 'FAIL'),f'[{ENG}]',name,'' if cond else str(extra)[:1200],flush=True)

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
      return {{n:comics.length, unique:{n}, prog:PROG}};
    }}'''

OBS='''()=>new Promise(done=>{
  const mut={srcChanges:0, childAdds:0, childRemoves:0, srcStable:false, nImgs:0};
  let armed=false, startSrc=[], hasAt=0, start=performance.now(), inSteady=false;
  const mo=new MutationObserver(list=>{
    if(!armed) return;
    for(const m of list){
      if(m.type==='attributes'&&m.attributeName==='src') mut.srcChanges++;
      if(m.type==='childList'){ mut.childAdds+=m.addedNodes.length; mut.childRemoves+=m.removedNodes.length; }
    }
  });
  function arm(el){
    armed=true;
    const spin=el.querySelector('.spin')||el;
    mo.observe(spin,{subtree:true,childList:true,attributes:true,attributeFilter:['src']});
    startSrc=[...el.querySelectorAll('.sprow img')].map(i=>i.src);
    mut.nImgs=startSrc.length;
  }
  function tick(now){
    const el=document.getElementById('splash');
    if(el && el.classList.contains('has') && !inSteady){ inSteady=true; hasAt=now-start; if(!armed) arm(el); }
    if(!el || el.classList.contains('fly') || el.classList.contains('out') || now-start>6800){
      mo.disconnect();
      const imgs=el?[...el.querySelectorAll('.sprow img')]:[];
      const endSrc=imgs.map(i=>i.src);
      mut.srcStable=armed && startSrc.length===endSrc.length && startSrc.every((s,i)=>s===endSrc[i]);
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
      done({hasAt:Math.round(hasAt), splashClass:el?el.className:'gone', hasImgs:el?el.querySelectorAll('img').length:0,
        grid:g?{rows:g.rows,cols:g.cols,cells:g.rows*g.cols,unique,repeats,neighbors}:null, mut});
      return;
    }
    requestAnimationFrame(tick);
  }
  requestAnimationFrame(tick);
})'''

MID=r'''()=>{
  const fly=window.__crSplashFly||{};
  const el=document.getElementById('splash');
  const tiles=el?[...el.querySelectorAll('.sprow img,.sprow i')].filter(t=>t.style.visibility!=='hidden' && t.style.transform):[];
  const flying=tiles.map(t=>{
    const m=(t.style.transform||'').match(/translate3d\(([-\d.]+)px,\s*([-\d.]+)px/);
    const dx=m?+m[1]:0, dy=m?+m[2]:0;
    return {id:(t.dataset&&t.dataset.id)||'', dist:Math.hypot(dx,dy)};
  }).filter(t=>t.dist>80);
  const cs=el?getComputedStyle(el):null;
  return {started:!!fly.started, done:!!fly.done, nTiles:fly.tiles||0, nFlying:flying.length,
    clones:document.querySelectorAll('#splash .splands img, .splands img').length,
    splashClass:el?el.className:'gone',
    fly:!!(el&&el.classList.contains('fly')),
    reveal:!!(el&&el.classList.contains('reveal')),
    bg:cs?cs.backgroundColor:'',
    splashOn:document.documentElement.classList.contains('splash-on'),
    landOn:document.documentElement.classList.contains('splash-land')};
}'''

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

def pump_fly(pg, ms=300):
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
        bars:rcs.filter(el=>el.querySelector('.pl:not(.none)')).length,
        afterVol:!!(row && row.previousElementSibling && row.previousElementSibling.classList.contains('volshelf')),
        inRows:!!(row && row.parentElement && row.parentElement.classList.contains('rows')),
        covers:document.querySelectorAll('#home img').length,
        tabs:!!document.getElementById('tabs'),
        importBtn:!!document.getElementById('importBtn')
      };
    }""")

def luma_of(path):
    from PIL import Image
    im=Image.open(path).convert('RGB')
    if im.size[0]*im.size[1]==0: return 0
    r,g,b=im.resize((1,1), Image.BOX).getpixel((0,0))
    return 0.2126*r+0.7152*g+0.0722*b

PINS=['seed-0','seed-1','seed-2']

with sync_playwright() as p:
    b=getattr(p,ENG).launch()

    for name,w,h,dpr in [('ipad-portrait',1024,1366,2),('ipad-landscape',1366,1024,2),
                         ('iphone-portrait',390,844,3),('ipad-splitish',700,1024,2)]:
        ctx,pg=new_page(b, w, h, dpr)
        boot(pg); skip_splash(pg)
        seeded=pg.evaluate(seed_js(120, prog=3))
        ok(f'{name}: seeded library', seeded['unique']==120 and seeded['prog']==3, json.dumps(seeded))
        pg.reload(wait_until='domcontentloaded')
        after=pg.evaluate(OBS)
        g=after.get('grid') or {}
        mut=after.get('mut') or {}
        print(f'GRID {name}', json.dumps(g), 'MUT', json.dumps(mut), flush=True)
        ok(f'{name}: opening grid fills with no repeats and no identical neighbors',
           g.get('cells',0)>=12 and g.get('unique')==g.get('cells') and g.get('repeats')==0 and g.get('neighbors')==0 and after.get('hasImgs',0)>0,
           json.dumps(g))
        ok(f'{name}: after covers appear, no tile changes image until fly-out',
           mut.get('srcStable') is True and mut.get('srcChanges',1)==0 and mut.get('childAdds',1)==0 and mut.get('childRemoves',1)==0 and mut.get('nImgs',0)>0,
           json.dumps(mut))
        ctx.close()

        # Fresh context, re-seed, sample luma then catch mid-fly-off and Home.
        ctx,pg=new_page(b, w, h, dpr)
        boot(pg); skip_splash(pg)
        pg.evaluate(seed_js(120, prog=3))
        pg.reload(wait_until='domcontentloaded')
        pg.wait_for_function("document.getElementById('splash') && document.getElementById('splash').classList.contains('has')", timeout=15000)
        luma_samples=[]
        cw,ch=min(600,w-40),min(600,h-40)
        clip={'x':max(0,(w-cw)//2),'y':max(0,(h-ch)//2),'width':cw,'height':ch}
        for i in range(6):
            path=os.path.join(SH, f'webkit-v83-intro-luma-{name}-{i}.jpg')
            if pg.evaluate("()=>{ const el=document.getElementById('splash'); return !el || el.classList.contains('fly') || el.classList.contains('out'); }"):
                break
            pg.screenshot(path=path, full_page=False, clip=clip, type='jpeg', quality=40)
            luma_samples.append(luma_of(path))
            pg.wait_for_timeout(50)
        jumps=[abs(luma_samples[i]-luma_samples[i-1]) for i in range(1,len(luma_samples))]
        blank=[L for L in luma_samples if L<2 or L>200]
        print(f'LUMA {name}', luma_samples, 'jumps', jumps, flush=True)
        ok(f'{name}: intro frame samples have no blank/white flashes or large luminance flips',
           len(luma_samples)>=3 and not blank and (not jumps or max(jumps)<25),
           json.dumps({'luma':luma_samples,'jumps':jumps}))

        pump_fly(pg, 300)
        mid=pg.evaluate(MID)
        shot=os.path.join(SH, f'webkit-v83-fly-{name}.png')
        pg.screenshot(path=shot, full_page=False)
        print(f'MID {name}', json.dumps(mid), 'shot', os.path.getsize(shot) if os.path.isfile(shot) else 0, flush=True)
        ok(f'{name}: mid-flight, covers fly outward like before (no shelf-landing clones)',
           mid.get('started') and mid.get('fly') and mid.get('nFlying',0)>=4 and mid.get('clones',-1)==0 and mid.get('reveal'),
           json.dumps(mid))
        ok(f'{name}: mid-flight screenshot was saved', os.path.isfile(shot) and os.path.getsize(shot)>15000, shot)

        pg.wait_for_function("window.__crSplashFly && window.__crSplashFly.done && !document.getElementById('splash')", timeout=4000)
        home=home_state(pg)
        after=os.path.join(SH, f'webkit-v83-home-{name}.png')
        pg.screenshot(path=after, full_page=False)
        ok(f'{name}: after the fly-off, Home is up with its usual layout (Continue Reading under the spine shelf)',
           (not home['splash'] and not home['splashOn'] and not home['homeHidden'] and not home['shelfHidden']
            and set(PINS).issubset(set(home['ids'])) and home['bars']>=3 and home['inRows'] and home['afterVol']
            and home['tabs'] and home['importBtn'] and home['covers']>0),
           json.dumps(home))
        ctx.close()

    # Reduced motion
    ctx,pg=new_page(b, 1024, 1366, 2, reduced=True)
    boot(pg); skip_splash(pg)
    pg.evaluate(seed_js(40, prog=3))
    pg.reload(wait_until='domcontentloaded')
    pg.wait_for_function("document.documentElement.dataset.ready==='1'", timeout=15000)
    pg.evaluate("window.__crSplashHide&&window.__crSplashHide(true)")
    pg.wait_for_function("!document.getElementById('splash') || document.getElementById('splash').classList.contains('out')", timeout=4000)
    pg.wait_for_timeout(500)
    rm=pg.evaluate("""()=>({splash:!!document.getElementById('splash'), splashOn:document.documentElement.classList.contains('splash-on'),
      clones:document.querySelectorAll('.splands img').length, fly:window.__crSplashFly||null,
      ids:[...document.querySelectorAll('#contRow .rc[data-id]')].map(el=>el.dataset.id),
      homeHidden:document.getElementById('home').classList.contains('hidden')})""")
    ok('reduced motion skips the fly-off and still shows Continue Reading on Home',
       not rm['splashOn'] and rm['clones']==0 and set(PINS).issubset(set(rm['ids'])) and not rm['homeHidden'],
       json.dumps(rm))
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
