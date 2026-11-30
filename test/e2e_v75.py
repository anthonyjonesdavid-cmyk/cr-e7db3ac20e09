"""cr-v75 suite: smoother launch cover grid, and no repeated issues sitting together.
python3 test/e2e_v75.py [webkit]  (server on 127.0.0.1:8823)

Measures dropped frames and long tasks during the opening panorama, compared
to a baseline recorded on cr-v74 (same iPad-portrait WebKit harness, 40 covers):
  before: 27 frames in ~5.3s, mean 194.9ms, max 1303ms, 9 frames >50ms, event-loop max 450ms
After the fix the grid must stay much closer to a steady frame time for the
whole intro, then reveal Home as usual.

Also checks:
  - a large library fills the grid with no repeats at all
  - a small library (plus a duplicate file of the same issue) never places
    identical covers next to each other, including diagonally
"""
import sys, os, json
from playwright.sync_api import sync_playwright
URL='http://127.0.0.1:8823/'; ENG=sys.argv[1] if len(sys.argv)>1 else 'webkit'
HERE=os.path.dirname(os.path.abspath(__file__)); SH=os.path.join(HERE,'..','shots'); os.makedirs(SH,exist_ok=True)
res=[]; errors=[]
def ok(name,cond,extra=''):
    res.append(bool(cond)); print(('PASS' if cond else 'FAIL'),f'[{ENG}]',name,'' if cond else str(extra)[:900],flush=True)

# Baseline captured on cr-v74, iPad portrait WebKit, 40 seeded covers (see CHANGELOG / this header).
BEFORE=dict(nFrames=27, meanFrame=194.9, maxFrame=1303, long50=9, maxLoop=450)

def seed_js(n, extra_dup=False):
    return f'''async ()=>{{
      const make=(label,r,g,b)=>{{
        const c=document.createElement('canvas'); c.width=120; c.height=182;
        const x=c.getContext('2d'); x.fillStyle=`rgb(${{r}},${{g}},${{b}})`; x.fillRect(0,0,120,182);
        x.fillStyle='#fff'; x.font='bold 28px sans-serif'; x.fillText(String(label),16,100);
        return new Promise(res=>c.toBlob(b=>b.arrayBuffer().then(res),'image/jpeg',.7));
      }};
      const thumbs=[], comics=[];
      const N={n};
      for(let i=0;i<N;i++){{
        const buf=await make(i+1, (i*37)%200+20, (i*53)%200+20, (i*19)%200+20);
        const rec={{id:'seed-'+i, title:'Seed Series '+(i+1), series:'Seed Series', cover:buf, pages:1, added:Date.now()-i*1000, aspect:0.66, coverV:99}};
        thumbs.push({{id:rec.id, series:rec.series, title:rec.title, buf}});
        comics.push(rec);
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
      return {{n:comics.length, unique:{n}}};
    }}'''

OBS='''()=>new Promise(done=>{
  const frames=[], steady=[], longTasks=[];
  let hasAt=0, last=performance.now(), start=last, inSteady=false;
  try{
    const po=new PerformanceObserver(list=>{
      for(const e of list.getEntries()) longTasks.push({n:e.name,d:Math.round(e.duration),t:Math.round(e.startTime)});
    });
    po.observe({type:'longtask',buffered:true});
  }catch(e){}
  let loopLast=last; const delays=[];
  const iv=setInterval(()=>{ const n=performance.now(); delays.push(n-loopLast); loopLast=n; },16);
  function tick(now){
    const dt=now-last; last=now; frames.push(dt);
    const el=document.getElementById('splash');
    if(el && el.classList.contains('has') && !inSteady){ inSteady=true; hasAt=now-start; }
    if(inSteady && el && !el.classList.contains('fly') && !el.classList.contains('out')) steady.push(dt);
    if(!el || el.classList.contains('fly') || el.classList.contains('out') || now-start>6800){
      clearInterval(iv);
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
        maxLoop:Math.round(Math.max(0,...delays)*10)/10,
        splashOn:document.documentElement.classList.contains('splash-on')});
      return;
    }
    requestAnimationFrame(tick);
  }
  requestAnimationFrame(tick);
})'''

def new_page(p, w=1024, h=1366, dpr=2):
    ctx=p.new_context(viewport={'width':w,'height':h},has_touch=True,device_scale_factor=dpr)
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
    lab='ipad-portrait'

    # ---- Large library: no repeats, measure the intro ----
    ctx,pg=new_page(b)
    boot(pg); skip_splash(pg)
    seeded=pg.evaluate(seed_js(100, False))
    ok(f'{lab}: seeded a large library of unique issues', seeded['unique']==100, json.dumps(seeded))
    pg.reload(wait_until='domcontentloaded')
    after=pg.evaluate(OBS)
    g=after.get('grid') or {}
    ok(f'{lab}: large library fills the grid with no repeats at all',
       g.get('cells',0)>=40 and g.get('unique')==g.get('cells') and g.get('repeats')==0 and g.get('neighbors')==0 and after.get('hasImgs',0)>0,
       json.dumps(after))

    # Frame / long-task comparison against the cr-v74 baseline
    A,S=after['all'], after['steady']
    ok(f'{lab}: intro is smoother than cr-v74 (max frame {A["max"]}ms vs {BEFORE["maxFrame"]}ms, mean {A["mean"]}ms vs {BEFORE["meanFrame"]}ms, {A["long50"]} frames>50ms vs {BEFORE["long50"]}, {A["n"]} frames vs {BEFORE["nFrames"]})',
       A['max']<BEFORE['maxFrame']*0.4 and A['mean']<BEFORE['meanFrame']*0.4 and A['long50']<BEFORE['long50'] and A['n']>BEFORE['nFrames']*2 and after['maxLoop']<BEFORE['maxLoop'],
       json.dumps({'before':BEFORE,'after':{'all':A,'steady':S,'maxLoop':after['maxLoop'],'duration':after['duration']}}))
    # Once the covers are up, the rest of the few seconds stays close to a steady cadence.
    # Headless WebKit rAF often sits ~16–32ms; flag long hitches, not 22ms frames.
    ok(f'{lab}: after covers appear, the remaining intro has no multi-hundred-ms hitches',
       S['n']>40 and S['max']<250 and S['long50']<=6 and S['mean']<50,
       json.dumps(S))

    pg.wait_for_function("!document.getElementById('splash') || !document.getElementById('splash').isConnected", timeout=4000)
    home=pg.evaluate("""()=>({splash:!!document.getElementById('splash'), splashOn:document.documentElement.classList.contains('splash-on'),
      homeHidden:document.getElementById('home').classList.contains('hidden'),
      shelfHidden:document.getElementById('shelf').classList.contains('hidden'),
      covers:document.querySelectorAll('#home img').length,
      text:(document.getElementById('homeScroll')||{}).innerText||''})""")
    ok(f'{lab}: Home appears normally after the panorama (covers, not a blank screen)',
       not home['splash'] and not home['splashOn'] and not home['homeHidden'] and not home['shelfHidden'] and home['covers']>0 and 'seed series' in home['text'].lower(),
       json.dumps({k:home[k] for k in ('splash','splashOn','homeHidden','covers','text')}|{'text':home['text'][:80]}))
    ctx.close()

    # ---- Small library + a duplicate file of the same issue ----
    ctx,pg=new_page(b)
    boot(pg); skip_splash(pg)
    seeded=pg.evaluate(seed_js(4, True))
    ok(f'{lab}: seeded 4 unique issues plus a duplicate file of issue 1', seeded['n']==5, json.dumps(seeded))
    pg.reload(wait_until='domcontentloaded')
    small=pg.evaluate(OBS)
    sg=small.get('grid') or {}
    ok(f'{lab}: small library dedupes by series + issue number (duplicate file counts as one)',
       sg.get('unique')==4,
       json.dumps(sg))
    ok(f'{lab}: small library has no identical neighbors (horizontal, vertical, or diagonal)',
       sg.get('unique')==4 and sg.get('repeats')>0 and sg.get('neighbors')==0 and sg.get('cells',0)>sg.get('unique',0),
       json.dumps(sg))
    pg.wait_for_function("!document.getElementById('splash') || !document.getElementById('splash').isConnected", timeout=4000)
    home=pg.evaluate("""()=>({splash:!!document.getElementById('splash'), splashOn:document.documentElement.classList.contains('splash-on'),
      homeHidden:document.getElementById('home').classList.contains('hidden'), covers:document.querySelectorAll('#home img').length})""")
    ok(f'{lab}: Home appears normally after the small-library intro',
       not home['splash'] and not home['splashOn'] and not home['homeHidden'] and home['covers']>0,
       json.dumps(home))
    ctx.close()

    if errors:
        for e in errors: print('PAGEERROR', e, flush=True)
        ok(f'{lab}: no page errors', False, errors[:4])
    else:
        ok(f'{lab}: no page errors', True)

    # Print a compact before/after table for the report
    print('\nFRAME NUMBERS (iPad portrait WebKit)', flush=True)
    print(f"  before cr-v74: frames={BEFORE['nFrames']}  mean={BEFORE['meanFrame']}ms  max={BEFORE['maxFrame']}ms  >50ms={BEFORE['long50']}  maxLoop={BEFORE['maxLoop']}ms", flush=True)
    print(f"  after  cr-v75: frames={A['n']}  mean={A['mean']}ms  max={A['max']}ms  >50ms={A['long50']}  maxLoop={after['maxLoop']}ms  steady mean={S['mean']}ms max={S['max']}ms", flush=True)
    b.close()

failed=sum(1 for x in res if not x)
print(f'\n{len(res)-failed}/{len(res)} passed, {failed} failed', flush=True)
sys.exit(1 if failed else 0)
