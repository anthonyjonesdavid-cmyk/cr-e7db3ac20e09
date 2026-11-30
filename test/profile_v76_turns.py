"""Profile landscape 2-up page turns in WebKit at iPad landscape (1366x1024).
Usage: python3 test/profile_v76_turns.py [webkit] [out.json]
Server must already be on 127.0.0.1:8823.
"""
import sys, os, json, time
from playwright.sync_api import sync_playwright

URL='http://127.0.0.1:8823/'
ENG=sys.argv[1] if len(sys.argv)>1 and not sys.argv[1].endswith('.json') else 'webkit'
OUT=sys.argv[-1] if sys.argv[-1].endswith('.json') else os.path.join(os.path.dirname(__file__),'..','shots','v76_before.json')
HERE=os.path.dirname(os.path.abspath(__file__))
T=os.path.join(HERE,'..','testpdfs')
SPREAD=os.path.join(T,'Turn_Spread_01.pdf')
TWIN=os.path.join(T,'Twin_Moon_01.pdf')
LINES=os.path.join(T,'Ink_Lines_01.pdf')
os.makedirs(os.path.dirname(os.path.abspath(OUT)), exist_ok=True)

MEASURE='''(dur)=>{
  return new Promise((resolve)=>{
    const frames=[], tasks=[];
    const hooks={toDataURL:0, toDataURLMs:0, decode:0};
    const proto=HTMLCanvasElement.prototype;
    const orig=proto.toDataURL;
    proto.toDataURL=function(){ const t0=performance.now(); const r=orig.apply(this,arguments); hooks.toDataURL++; hooks.toDataURLMs+=performance.now()-t0; return r; };
    let last=performance.now(), start=last, goMs=0, setupMs=0, animStart=0;
    let raf=0, over=false;
    const po=(()=>{ try{ const o=new PerformanceObserver(list=>{ for(const e of list.getEntries()) tasks.push({n:e.name,d:Math.round(e.duration*10)/10,t:Math.round(e.startTime)}); }); o.observe({entryTypes:['longtask']}); return o; }catch(e){ return null; } })();
    const tick=(now)=>{
      if(over) return;
      frames.push(Math.round((now-last)*10)/10);
      last=now;
      if(now-start>dur+900){ finish(); return; }
      raf=requestAnimationFrame(tick);
    };
    const finish=()=>{
      if(over) return; over=true; cancelAnimationFrame(raf);
      proto.toDataURL=orig;
      try{ po&&po.disconnect(); }catch(e){}
      const cr=window.__cr||{};
      const animFrames=frames.filter((_,i)=>{ /* filled below */ return true; });
      resolve({
        frames, tasks, hooks,
        goMs, setupMs, animStart,
        vi:cr.R&&cr.R.vi, n:cr.R&&cr.R.n, spread:!!(cr.R&&cr.R.spread), fold:!!(cr.R&&cr.R.fold),
        views:(cr.R&&cr.R.views||[]).map(v=>v&&v.slice?v.slice():v),
        mode:cr.flip&&cr.flip.mode, curl:!!(cr.useCurl&&cr.useCurl()),
        cache:cr.cache&&cr.cache(),
        animating:!!cr.animating, hasFlip:!!cr.flip
      });
    };
    raf=requestAnimationFrame(tick);
    requestAnimationFrame(()=>{
      const t0=performance.now();
      try{ window.__cr.go(-1, 620); }catch(e){}
      setupMs=Math.round((performance.now()-t0)*10)/10;
      animStart=performance.now()-start;
      const waitDone=()=>{
        const cr=window.__cr||{};
        if((!cr.animating && !cr.flip) || performance.now()-start>dur+800){
          // allow landing drop
          setTimeout(finish, 80);
        } else setTimeout(waitDone, 20);
      };
      setTimeout(waitDone, 40);
    });
  });
}'''

SUM='''(raw)=>{
  const frames=raw.frames||[];
  const long=n=>frames.filter(d=>d>=n).length;
  const sorted=frames.slice().sort((a,b)=>a-b);
  const pct=p=>sorted.length?sorted[Math.min(sorted.length-1, Math.floor((p/100)*(sorted.length-1)))]:0;
  return {
    n:frames.length,
    max:frames.length?Math.max(...frames):0,
    mean:frames.length?Math.round(frames.reduce((a,b)=>a+b,0)/frames.length*10)/10:0,
    p95:pct(95), p99:pct(99),
    over32:long(32), over50:long(50), over80:long(80), over120:long(120),
    setupMs:raw.setupMs, goMs:raw.goMs, animStart:raw.animStart,
    toDataURL:raw.hooks&&raw.hooks.toDataURL, toDataURLMs:raw.hooks&&Math.round(raw.hooks.toDataURLMs*10)/10,
    longTasks:raw.tasks||[],
    vi:raw.vi, spread:raw.spread, fold:raw.fold, mode:raw.mode, curl:raw.curl,
    cache:raw.cache, views:raw.views
  };
}'''

def dismiss(pg):
    pg.evaluate("window.__crSplashHide&&window.__crSplashHide(true)")
    pg.wait_for_function("!document.getElementById('splash')||document.getElementById('splash').classList.contains('fly')||document.getElementById('splash').classList.contains('out')")
    pg.wait_for_timeout(150)

def wait_render(pg,t=25000):
    pg.wait_for_function('document.querySelectorAll(".view .pg.loading").length===0 && document.querySelectorAll(".view .pg canvas").length>0',timeout=t)

def wait_painted(pg,t=25000):
    pg.wait_for_function("""()=>{
      const cs=[...document.querySelectorAll('.view .pg canvas')];
      if(!cs.length) return false;
      return cs.every(c=>c.width>10&&c.height>10);
    }""",timeout=t)

def set_prefs(pg, page_turn='swipe', inks=False):
    pg.evaluate("""({page_turn,inks})=>{
      localStorage.setItem('cr.pageTurn', JSON.stringify(page_turn));
      localStorage.setItem('cr.inks', JSON.stringify(!!inks));
      localStorage.setItem('cr.fitWidth', JSON.stringify(false));
      localStorage.setItem('cr.fitSingle', JSON.stringify(false));
      localStorage.setItem('cr.singleLandscape', JSON.stringify(false));
    }""", {'page_turn':page_turn,'inks':inks})

def open_c(pg, title):
    pg.evaluate("()=>{ if(!document.getElementById('reader').classList.contains('hidden')){ window.__cr && window.__cr.R && window.__cr.cancelFlipNow && window.__cr.cancelFlipNow(); document.getElementById('rBack') && document.getElementById('rBack').click(); } }")
    pg.wait_for_timeout(80)
    pg.click('#tabs [data-tab=library]'); pg.wait_for_timeout(120)
    pg.locator(f'.lc[data-title="{title}"]').click(); pg.wait_for_selector('#reader:not(.hidden)')
    wait_render(pg); wait_painted(pg)

def info(pg):
    return pg.evaluate("""()=>{
      const R=window.__cr.R;
      return {vi:R.vi,n:R.n,spread:R.spread,fold:R.fold,half:R.half,views:R.views,w:document.getElementById('stage').clientWidth,h:document.getElementById('stage').clientHeight};
    }""")

def jump_view(pg, k):
    pg.evaluate("(k)=>window.__cr.jumpToView(k)", k)
    wait_render(pg); wait_painted(pg)

def measure(pg, warmup_ms=700):
    pg.wait_for_timeout(warmup_ms)
    raw=pg.evaluate(MEASURE, 620)
    # wait until settled
    try:
        pg.wait_for_function("()=>!window.__cr.animating && !window.__cr.flip && !document.querySelector('.flip')", timeout=4000)
    except Exception:
        pass
    summary=pg.evaluate(SUM, raw)
    return summary

rows=[]
with sync_playwright() as p:
    b=getattr(p,ENG).launch()
    ctx=b.new_context(viewport={'width':1366,'height':1024}, has_touch=True, device_scale_factor=2)
    ctx.add_init_script("window.__crNoScan=true; window.__crNoBag=true;")
    pg=ctx.new_page()
    pg.goto(URL)
    pg.wait_for_selector('html[data-ready]')
    dismiss(pg)
    pg.set_input_files('#fileIn',[SPREAD,TWIN,LINES])
    pg.wait_for_function('document.querySelectorAll("#libGrid .lc").length>=3 && !document.querySelector(".toast .tb")',timeout=180000)

    cases=[
        ('Turn Spread 01','swipe',False,'nonfold-spread'),
        ('Turn Spread 01','swipe',True,'nonfold-spread'),
        ('Turn Spread 01','curl',False,'nonfold-spread'),
        ('Turn Spread 01','curl',True,'nonfold-spread'),
        ('Twin Moon 01','swipe',False,'fold'),
        ('Twin Moon 01','swipe',True,'fold'),
        ('Twin Moon 01','curl',False,'fold'),
        ('Twin Moon 01','curl',True,'fold'),
        ('Ink Lines 01','swipe',False,'nonfold-cover-to-spread'),
        ('Ink Lines 01','curl',False,'nonfold-cover-to-spread'),
    ]
    for title, style, inks, kind in cases:
        set_prefs(pg, style, inks)
        # reopen so prefs apply (inks/pageTurn are read live from store, but inks.set may need a toggle)
        open_c(pg, title)
        pg.evaluate("""(inks)=>{
          if(window.__cr.inks && window.__cr.inks.set) window.__cr.inks.set(!!inks);
        }""", inks)
        wait_painted(pg)
        if inks:
            try:
                pg.evaluate("()=>window.__cr.inks.whenSettled?window.__cr.inks.whenSettled():Promise.resolve()")
                wait_painted(pg)
            except Exception:
                pass
        st=info(pg)
        # For 2-up spreads, jump to a mid pair so the turn is spread-to-spread
        target=None
        views=st['views'] or []
        for i,v in enumerate(views):
            nxt=views[i+1] if i+1<len(views) else None
            if v and nxt and len([x for x in v if x is not None])>=2 and len([x for x in nxt if x is not None])>=2:
                target=i
                break
        if target is None:
            # fold: just use a middle sheet
            if st['fold'] and len(views)>3:
                target=2
            else:
                target=st['vi']
        if target!=st['vi']:
            jump_view(pg, target)
            if inks:
                try:
                    pg.evaluate("()=>window.__cr.inks.whenSettled?window.__cr.inks.whenSettled():Promise.resolve()")
                except Exception:
                    pass
            wait_painted(pg)
        before=info(pg)
        # warm turn (neighbors should have had time)
        warm=measure(pg, 900)
        after=info(pg)
        row={'title':title,'style':style,'inks':inks,'kind':kind,'label':f"{kind} {style} inks={'on' if inks else 'off'}",
             'before':before,'after_vi':after['vi'],'warm':warm}
        rows.append(row)
        print(json.dumps({k:row[k] for k in ('label','before')}|{'warm':{k:warm[k] for k in warm if k not in ('views','longTasks','cache')}}, default=str), flush=True)
        # go back to library for next case
        pg.evaluate("()=>{ window.__cr.cancelFlipNow&&window.__cr.cancelFlipNow(); document.getElementById('rBack')&&document.getElementById('rBack').click(); }")
        pg.wait_for_timeout(200)

    b.close()

payload={'when':time.strftime('%Y-%m-%d %H:%M:%S %z'),'viewport':[1366,1024],'dpr':2,'engine':ENG,'rows':rows}
with open(OUT,'w') as f: json.dump(payload,f,indent=2)
print('WROTE', OUT)
# short table
print('\n=== SUMMARY ===')
for r in rows:
    w=r['warm']
    print(f"{r['label']:40s} setup={w['setupMs']:7.1f}ms  max={w['max']:7.1f}  p95={w['p95']:6.1f}  >50={w['over50']:2d}  >80={w['over80']:2d}  >120={w['over120']:2d}  toDataURL={w['toDataURL']} ({w['toDataURLMs']}ms)  mode={w.get('mode')} vi {r['before']['vi']}->{r['after_vi']}")
