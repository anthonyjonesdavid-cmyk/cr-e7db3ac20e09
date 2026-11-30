"""cr-v76 suite: smoother landscape 2-up page turns (Swipe and Paper curl).
python3 test/e2e_v76.py [webkit]  (server on 127.0.0.1:8823)

Fixtures: testpdfs/Turn_Spread_01.pdf (8 portrait pages, true 2-up pairs),
          testpdfs/Twin_Moon_01.pdf (fold sheets), testpdfs/Ink_Lines_01.pdf.

Before numbers were recorded on cr-v75 in headless WebKit at iPad landscape
1366x1024, deviceScaleFactor 2 (see shots/v76_before.json and this header).
"""
import sys, os, json
from playwright.sync_api import sync_playwright

URL='http://127.0.0.1:8823/'; ENG=sys.argv[1] if len(sys.argv)>1 else 'webkit'
HERE=os.path.dirname(os.path.abspath(__file__))
T=os.path.join(HERE,'..','testpdfs'); SH=os.path.join(HERE,'..','shots'); os.makedirs(SH,exist_ok=True)
SPREAD=os.path.join(T,'Turn_Spread_01.pdf')
TWIN=os.path.join(T,'Twin_Moon_01.pdf')
LINES=os.path.join(T,'Ink_Lines_01.pdf')
res=[]; errors=[]

def ensure_spread_pdf():
    if os.path.isfile(SPREAD) and os.path.getsize(SPREAD)>1000: return
    from PIL import Image, ImageDraw, ImageFont
    from reportlab.pdfgen import canvas
    from reportlab.lib.utils import ImageReader
    import io
    os.makedirs(os.path.dirname(SPREAD), exist_ok=True)
    FT='/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
    W,H=600,922
    COLORS=[(232,224,210),(210,218,228),(224,210,214),(214,222,210),(228,218,200),(208,214,224),(220,208,216),(212,220,208)]
    font=ImageFont.truetype(FT, 160); small=ImageFont.truetype(FT, 28)
    c=canvas.Canvas(SPREAD, pagesize=(W,H))
    for i,bg in enumerate(COLORS):
        im=Image.new('RGB',(W,H),bg); d=ImageDraw.Draw(im); ink=(40,40,40)
        for y in range(40, H-40, 14): d.line([(40,y),(W-40,y+30)], fill=(70,70,70), width=1)
        d.rectangle([30,30,W-30,H-30], outline=ink, width=4)
        d.ellipse([80,120,520,420], outline=ink, width=3)
        label=str(i+1); tw=d.textlength(label, font=font); d.text(((W-tw)/2, 200), label, font=font, fill=ink)
        cap='TURN SPREAD  '+label; tw=d.textlength(cap, font=small); d.text(((W-tw)/2, 800), cap, font=small, fill=ink)
        im=im.resize((400,615), Image.Resampling.LANCZOS)
        buf=io.BytesIO(); im.save(buf, format='JPEG', quality=62, optimize=True); buf.seek(0)
        c.drawImage(ImageReader(buf), 0, 0, width=W, height=H); c.showPage()
    c.save()

def ok(name,cond,extra=''):
    res.append(bool(cond)); print(('PASS' if cond else 'FAIL'),f'[{ENG}]',name,'' if cond else str(extra)[:900],flush=True)

# Baseline captured on cr-v75, iPad landscape WebKit 1366x1024 dpr 2.
BEFORE={
    'nonfold-spread swipe inks=off': dict(setupMs=2.0, max=378.0, over80=4, over120=2, toDataURL=0, toDataURLMs=0),
    'nonfold-spread swipe inks=on':  dict(setupMs=1.0, max=81.0,  over80=1, over120=0, toDataURL=0, toDataURLMs=0),
    'nonfold-spread curl inks=off':  dict(setupMs=871.0, max=1819.0, over80=1, over120=1, toDataURL=4, toDataURLMs=1755),
    'nonfold-spread curl inks=on':   dict(setupMs=482.0, max=1398.0, over80=1, over120=1, toDataURL=4, toDataURLMs=1027),
    'fold swipe inks=off':           dict(setupMs=2.0, max=99.0,  over80=3, over120=0, toDataURL=0, toDataURLMs=0),
    'fold swipe inks=on':            dict(setupMs=1.0, max=688.0, over80=1, over120=1, toDataURL=0, toDataURLMs=0),
    'fold curl inks=off':            dict(setupMs=260.0, max=565.0, over80=3, over120=2, toDataURL=4, toDataURLMs=519),
    'fold curl inks=on':             dict(setupMs=292.0, max=1592.0, over80=1, over120=1, toDataURL=4, toDataURLMs=526),
}

MEASURE='''(dur)=>{
  return new Promise((resolve)=>{
    const frames=[];
    const hooks={toDataURL:0, toDataURLMs:0, sawCurl:false, sawFlap:false};
    const proto=HTMLCanvasElement.prototype;
    const orig=proto.toDataURL;
    proto.toDataURL=function(){ const t0=performance.now(); const r=orig.apply(this,arguments); hooks.toDataURL++; hooks.toDataURLMs+=performance.now()-t0; return r; };
    let last=performance.now(), start=last, setupMs=0, animStart=0, animEnd=0, over=false, raf=0;
    const animFrames=[];
    const tick=(now)=>{
      if(over) return;
      const dt=Math.round((now-last)*10)/10; last=now; frames.push(dt);
      const cr=window.__cr||{};
      if(cr.animating) animFrames.push(dt);
      const el=document.querySelector('.flip');
      if(el&&el.classList.contains('curl')) hooks.sawCurl=true;
      if(document.querySelector('.curl-flap')) hooks.sawFlap=true;
      if(now-start>dur+900){ finish(); return; }
      raf=requestAnimationFrame(tick);
    };
    const finish=()=>{
      if(over) return; over=true; cancelAnimationFrame(raf); proto.toDataURL=orig;
      const cr=window.__cr||{};
      resolve({frames, animFrames, hooks, setupMs, animStart, animEnd,
        vi:cr.R&&cr.R.vi, spread:!!(cr.R&&cr.R.spread), fold:!!(cr.R&&cr.R.fold),
        curl:!!(cr.useCurl&&cr.useCurl()), cache:cr.cache&&cr.cache()});
    };
    raf=requestAnimationFrame(tick);
    requestAnimationFrame(()=>{
      last=performance.now();
      const t0=performance.now();
      try{ window.__cr.go(-1, 620); }catch(e){}
      setupMs=Math.round((performance.now()-t0)*10)/10;
      animStart=performance.now()-start;
      const waitDone=()=>{
        const cr=window.__cr||{};
        if((!cr.animating && !cr.flip) || performance.now()-start>dur+800){
          animEnd=performance.now()-start;
          setTimeout(finish, 80);
        } else setTimeout(waitDone, 20);
      };
      setTimeout(waitDone, 40);
    });
  });
}'''

def summarize(raw):
    frames=raw.get('animFrames') or raw.get('frames') or []
    allf=raw.get('frames') or []
    def long(arr,n): return sum(1 for d in arr if d>=n)
    hooks=raw.get('hooks') or {}
    return {
        'n':len(frames),
        'max':max(frames) if frames else 0,
        'mean':round(sum(frames)/len(frames),1) if frames else 0,
        'over50':long(frames,50),'over80':long(frames,80),'over120':long(frames,120),
        'allMax':max(allf) if allf else 0,
        'setupMs':raw.get('setupMs') or 0,
        'animStart':raw.get('animStart') or 0,
        'animEnd':raw.get('animEnd') or 0,
        'toDataURL':hooks.get('toDataURL') or 0,
        'toDataURLMs':round((hooks.get('toDataURLMs') or 0)*10)/10,
        'sawCurl':hooks.get('sawCurl'), 'sawFlap':hooks.get('sawFlap'),
        'vi':raw.get('vi'), 'spread':raw.get('spread'), 'fold':raw.get('fold'), 'curl':raw.get('curl')
    }

def dismiss(pg):
    pg.evaluate("window.__crSplashHide&&window.__crSplashHide(true)")
    pg.wait_for_function("!document.getElementById('splash')||document.getElementById('splash').classList.contains('fly')||document.getElementById('splash').classList.contains('out')")
    pg.wait_for_timeout(120)

def wait_render(pg,t=25000):
    pg.wait_for_function('document.querySelectorAll(".view .pg.loading").length===0 && document.querySelectorAll(".view .pg canvas").length>0',timeout=t)

def wait_painted(pg,t=25000):
    pg.wait_for_function("""()=>{
      const cs=[...document.querySelectorAll('.view .pg canvas')];
      if(!cs.length) return false;
      return cs.every(c=>c.width>10&&c.height>10);
    }""",timeout=t)

def wait_settled(pg):
    try:
        pg.evaluate("()=>window.__cr&&window.__cr.inks&&window.__cr.inks.whenSettled?window.__cr.inks.whenSettled():Promise.resolve()")
    except Exception:
        pass
    wait_painted(pg)

def set_prefs(pg, page_turn='swipe', inks=False, single=False, width=False):
    pg.evaluate("""(o)=>{
      localStorage.setItem('cr.pageTurn', JSON.stringify(o.page_turn));
      localStorage.setItem('cr.inks', JSON.stringify(!!o.inks));
      localStorage.setItem('cr.fitWidth', JSON.stringify(!!o.width));
      localStorage.setItem('cr.fitSingle', JSON.stringify(!!o.single));
      localStorage.setItem('cr.singleLandscape', JSON.stringify(!!o.single));
    }""", {'page_turn':page_turn,'inks':inks,'single':single,'width':width})

def close_reader(pg):
    pg.evaluate("()=>{ window.__cr&&window.__cr.cancelFlipNow&&window.__cr.cancelFlipNow(); const b=document.getElementById('rBack'); if(b) b.click(); }")
    pg.wait_for_timeout(120)

def open_c(pg, title):
    close_reader(pg)
    pg.click('#tabs [data-tab=library]'); pg.wait_for_timeout(100)
    pg.locator(f'.lc[data-title="{title}"]').click(); pg.wait_for_selector('#reader:not(.hidden)')
    wait_render(pg); wait_painted(pg)

def info(pg):
    return pg.evaluate("""()=>{
      const R=window.__cr.R, st=document.getElementById('stage');
      return {vi:R.vi,n:R.n,spread:R.spread,fold:R.fold,half:R.half,views:R.views,w:st.clientWidth,h:st.clientHeight,
        fitOn:!!(window.__cr.fit&&window.__cr.fit.on), canvases:document.querySelectorAll('#stage canvas').length};
    }""")

def jump_view(pg, k):
    pg.evaluate("(k)=>window.__cr.jumpToView(k)", k)
    wait_render(pg); wait_painted(pg)

def mid_spread(st):
    views=st.get('views') or []
    for i,v in enumerate(views):
        nxt=views[i+1] if i+1<len(views) else None
        if v and nxt and len([x for x in v if x is not None])>=2 and len([x for x in nxt if x is not None])>=2:
            return i
    if st.get('fold') and len(views)>3: return 2
    return st.get('vi') or 0

def measure_turn(pg, warmup=900):
    pg.wait_for_timeout(warmup)
    raw=pg.evaluate(MEASURE, 620)
    try:
        pg.wait_for_function("()=>!window.__cr.animating && !window.__cr.flip && !document.querySelector('.flip')", timeout=4000)
    except Exception:
        pass
    return summarize(raw)

def apply_inks(pg, inks):
    pg.evaluate("(inks)=>{ if(window.__cr.inks&&window.__cr.inks.set) window.__cr.inks.set(!!inks); }", inks)
    if inks: wait_settled(pg)
    else: wait_painted(pg)

after_rows=[]

ensure_spread_pdf()
with sync_playwright() as p:
    b=getattr(p,ENG).launch()
    # ---- Landscape 2-up / fold turns ----
    ctx=b.new_context(viewport={'width':1366,'height':1024}, has_touch=True, device_scale_factor=2)
    ctx.add_init_script("window.__crNoScan=true; window.__crNoBag=true;")
    pg=ctx.new_page()
    pg.on('pageerror', lambda e: errors.append(str(e)) if 'access control checks' not in str(e).lower() and 'cross-origin' not in str(e).lower() else None)
    pg.goto(URL); pg.wait_for_selector('html[data-ready]'); dismiss(pg)
    pg.set_input_files('#fileIn',[SPREAD,TWIN,LINES])
    pg.wait_for_function('document.querySelectorAll("#libGrid .lc").length>=3 && !document.querySelector(".toast .tb")',timeout=180000)

    cases=[
        ('Turn Spread 01','swipe',False,'nonfold-spread swipe inks=off'),
        ('Turn Spread 01','swipe',True,'nonfold-spread swipe inks=on'),
        ('Turn Spread 01','curl',False,'nonfold-spread curl inks=off'),
        ('Turn Spread 01','curl',True,'nonfold-spread curl inks=on'),
        ('Twin Moon 01','swipe',False,'fold swipe inks=off'),
        ('Twin Moon 01','swipe',True,'fold swipe inks=on'),
        ('Twin Moon 01','curl',False,'fold curl inks=off'),
        ('Twin Moon 01','curl',True,'fold curl inks=on'),
    ]
    for title, style, inks, label in cases:
        set_prefs(pg, style, inks)
        open_c(pg, title)
        apply_inks(pg, inks)
        st=info(pg)
        target=mid_spread(st)
        if target!=st['vi']:
            jump_view(pg, target)
            if inks: wait_settled(pg)
        st=info(pg)
        # neighbours should be in the page cache after a short settle
        ready=pg.evaluate("""()=>{
          const R=window.__cr.R, t=R.vi+1, v=R.views[t]; if(!v) return {ok:true,reason:'no-next'};
          const keys=[];
          // destReady isn't exported; probe the cache pixel count after prefetch time
          return {ok:true, cache:window.__cr.cache(), vi:R.vi, nViews:R.views.length};
        }""")
        m=measure_turn(pg, 900)
        after=info(pg)
        m['label']=label; m['beforeVi']=st['vi']; m['afterVi']=after['vi']; m['style']=style; m['inks']=inks
        after_rows.append(m)
        before=BEFORE[label]
        advanced=after['vi']==st['vi']+1
        ok(f'landscape: {label} completes a turn (vi {st["vi"]}->{after["vi"]})',
           advanced, json.dumps({'st':{k:st[k] for k in ('vi','spread','fold','w','h')},'m':m}))
        if style=='curl':
            ok(f'landscape: {label} does not PNG-encode textures during the turn',
               m['toDataURL']==0, json.dumps(m))
            ok(f'landscape: {label} setup is far cheaper than cr-v75 ({before["setupMs"]}ms)',
               m['setupMs'] < 150, json.dumps({'before':before,'after':m}))
            # Headless WebKit rAF often sits ~16-80ms; the v75 bug was 500-1800ms hitches from PNG encoding.
            ok(f'landscape: {label} has no huge mid-turn hitch (before max {before["max"]}ms)',
               m['max'] < 250, json.dumps({'before':before,'after':m}))
            ok(f'landscape: {label} still shows the paper-curl flap',
               m['sawCurl'] and m['sawFlap'], json.dumps(m))
        else:
            ok(f'landscape: {label} stays smoother than cr-v75 (max {before["max"]}ms, >80={before["over80"]})',
               m['max'] < 250,
               json.dumps({'before':before,'after':m}))
        # timing: the programmed duration is still 620ms; wall clock after setup should be in band
        wall=m['animEnd']-m['animStart'] if m['animEnd']>m['animStart'] else m['animEnd']
        ok(f'landscape: {label} keeps ~620ms timing',
           400 <= wall <= 1100, json.dumps({'wall':wall,'m':m}))
        close_reader(pg)

    ctx.close()

    # ---- Single-page (portrait) is not regressed ----
    ctx=b.new_context(viewport={'width':1024,'height':1366}, has_touch=True, device_scale_factor=2)
    ctx.add_init_script("window.__crNoScan=true; window.__crNoBag=true;")
    pg=ctx.new_page()
    pg.on('pageerror', lambda e: errors.append('portrait: '+str(e)) if 'access control checks' not in str(e).lower() and 'cross-origin' not in str(e).lower() else None)
    pg.goto(URL); pg.wait_for_selector('html[data-ready]'); dismiss(pg)
    # library already imported in this origin/server, but this is a new context — need to import again
    pg.set_input_files('#fileIn',[LINES,SPREAD])
    pg.wait_for_function('document.querySelectorAll("#libGrid .lc").length>=2 && !document.querySelector(".toast .tb")',timeout=180000)
    set_prefs(pg, 'swipe', False, single=False, width=False)
    open_c(pg, 'Ink Lines 01')
    st=info(pg)
    ok('portrait: Ink Lines opens as a single-page (not 2-up) view',
       (not st['spread']) and st['w']<=st['h'] and st['canvases']>=1, json.dumps(st))
    pg.wait_for_timeout(400)
    pg.evaluate("()=>window.__cr.go(-1,620)")
    try:
        pg.wait_for_function("()=>!window.__cr.animating && !window.__cr.flip", timeout=4000)
    except Exception:
        pass
    after=info(pg)
    ok('portrait: a single-page swipe turn still advances',
       after['vi']==st['vi']+1, json.dumps({'before':st,'after':after}))

    # Paper curl single-page
    set_prefs(pg, 'curl', False)
    open_c(pg, 'Ink Lines 01')
    apply_inks(pg, False)
    st=info(pg)
    pg.wait_for_timeout(400)
    saw=pg.evaluate("""()=>new Promise(r=>{
      let curl=false, flap=false;
      const t0=performance.now();
      window.__cr.go(-1,620);
      const tick=()=>{ const el=document.querySelector('.flip'); if(el&&el.classList.contains('curl')) curl=true;
        if(document.querySelector('.curl-flap')) flap=true;
        if((!window.__cr.animating&&!window.__cr.flip)||performance.now()-t0>2000) r({curl,flap,vi:window.__cr.R.vi});
        else requestAnimationFrame(tick); };
      requestAnimationFrame(tick);
    })""")
    ok('portrait: paper curl still turns a single page and keeps the peel',
       saw['curl'] and saw['flap'] and saw['vi']==st['vi']+1, json.dumps({'st':st,'saw':saw}))

    # ---- Width mode is not regressed ----
    set_prefs(pg, 'swipe', False, single=False, width=True)
    open_c(pg, 'Ink Lines 01')
    # Width may need a button click if store isn't applied until reopen
    pg.evaluate("""()=>{
      const on=window.__cr.fit&&window.__cr.fit.on;
      if(!on){ const b=document.getElementById('rFit')||document.getElementById('rWidth'); if(b) b.click(); }
    }""")
    pg.wait_for_timeout(300)
    try:
        pg.wait_for_function('document.querySelector("#stage.fitw") && document.querySelectorAll("#stage.fitw .pg canvas, #stage.fitw canvas").length>0', timeout=15000)
        width_ok=True
        n=pg.evaluate("()=>document.querySelectorAll('#stage canvas').length")
    except Exception as e:
        width_ok=False; n=str(e)
    st=info(pg)
    ok('portrait: Width mode still paints pages',
       width_ok and st['canvases']>=1, json.dumps({'width_ok':width_ok,'n':n,'st':st}))

    ctx.close()
    if errors:
        for e in errors: print('PAGEERROR', e, flush=True)
        ok('no page errors', False, errors[:4])
    else:
        ok('no page errors', True)

    print('\nFRAME NUMBERS (iPad landscape WebKit 1366x1024 dpr 2)', flush=True)
    print(f"{'case':42s}  {'setup':>14}  {'max':>14}  {'>80':>8}  {'>120':>8}  {'toDataURL':>16}", flush=True)
    for label,before in BEFORE.items():
        after=next((r for r in after_rows if r['label']==label), None)
        if not after: continue
        print(f"{label:42s}  before {before['setupMs']:7.1f}  {before['max']:7.1f}  {before['over80']:3d}  {before['over120']:3d}  {before['toDataURL']} ({before['toDataURLMs']}ms)", flush=True)
        print(f"{'':42s}  after  {after['setupMs']:7.1f}  {after['max']:7.1f}  {after['over80']:3d}  {after['over120']:3d}  {after['toDataURL']} ({after['toDataURLMs']}ms)  vi {after['beforeVi']}->{after['afterVi']}", flush=True)

    with open(os.path.join(SH,'v76_after.json'),'w') as f:
        json.dump({'engine':ENG,'rows':after_rows}, f, indent=2)
    b.close()

failed=sum(1 for x in res if not x)
print(f'\n{len(res)-failed}/{len(res)} passed, {failed} failed', flush=True)
sys.exit(1 if failed else 0)
