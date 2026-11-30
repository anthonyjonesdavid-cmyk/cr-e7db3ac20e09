"""cr-v77 suite: a real 3D page flip in two-page view (and single-page).
python3 test/e2e_v77.py [webkit]  (server on 127.0.0.1:8823)

The default Swipe style turns a sheet over the spine: front lifts, back
(the incoming page) shows past 90°, and it lands on the other half.
Paper curl is unchanged. Width is unchanged.

Fixture: testpdfs/Turn_Spread_01.pdf (8 portrait pages; generated if missing).
Mid-flip screenshots are written to shots/webkit-v77-flip-30.png and
shots/webkit-v77-flip-60.png.
"""
import sys, os, json
from playwright.sync_api import sync_playwright

URL='http://127.0.0.1:8823/'; ENG=sys.argv[1] if len(sys.argv)>1 else 'webkit'
HERE=os.path.dirname(os.path.abspath(__file__))
T=os.path.join(HERE,'..','testpdfs'); SH=os.path.join(HERE,'..','shots'); os.makedirs(SH,exist_ok=True)
SPREAD=os.path.join(T,'Turn_Spread_01.pdf')
LINES=os.path.join(T,'Ink_Lines_01.pdf')
res=[]; errors=[]
def ok(name,cond,extra=''):
    res.append(bool(cond)); print(('PASS' if cond else 'FAIL'),f'[{ENG}]',name,'' if cond else str(extra)[:900],flush=True)

# Animation-window baseline from cr-v76 (iPad landscape WebKit 1366x1024 dpr 2).
V76={'swipe_off': dict(setupMs=2.0, max=77.0), 'swipe_on': dict(setupMs=11.0, max=77.0)}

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

MEASURE='''(dur)=>{
  return new Promise((resolve)=>{
    const frames=[], animFrames=[];
    const hooks={toDataURL:0, toDataURLMs:0, sawBack:false, past90:false, maxAbsAngle:0};
    const proto=HTMLCanvasElement.prototype, orig=proto.toDataURL;
    proto.toDataURL=function(){ const t0=performance.now(); const r=orig.apply(this,arguments); hooks.toDataURL++; hooks.toDataURLMs+=performance.now()-t0; return r; };
    let last=performance.now(), start=last, setupMs=0, animStart=0, animEnd=0, over=false, raf=0;
    const tick=(now)=>{
      if(over) return;
      const dt=Math.round((now-last)*10)/10; last=now; frames.push(dt);
      const cr=window.__cr||{};
      if(cr.animating) animFrames.push(dt);
      const fl=cr.flip;
      if(fl&&typeof fl.p==='number'){
        const a=Math.abs((fl.p||0)*180);
        if(a>hooks.maxAbsAngle) hooks.maxAbsAngle=a;
        if(a>=90) hooks.past90=true;
      }
      const back=document.querySelector('.flipper > .face.back');
      if(back && getComputedStyle(back).visibility!=='hidden') hooks.sawBack=true;
      if(now-start>dur+900){ finish(); return; }
      raf=requestAnimationFrame(tick);
    };
    const finish=()=>{
      if(over) return; over=true; cancelAnimationFrame(raf); proto.toDataURL=orig;
      const cr=window.__cr||{};
      resolve({frames, animFrames, hooks, setupMs, animStart, animEnd, vi:cr.R&&cr.R.vi});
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
          animEnd=performance.now()-start; setTimeout(finish, 80);
        } else setTimeout(waitDone, 20);
      };
      setTimeout(waitDone, 40);
    });
  });
}'''

def summarize(raw):
    frames=raw.get('animFrames') or raw.get('frames') or []
    hooks=raw.get('hooks') or {}
    def long(n): return sum(1 for d in frames if d>=n)
    return {
        'n':len(frames),'max':max(frames) if frames else 0,
        'mean':round(sum(frames)/len(frames),1) if frames else 0,
        'over80':long(80),'over120':long(120),
        'setupMs':raw.get('setupMs') or 0,
        'animStart':raw.get('animStart') or 0,'animEnd':raw.get('animEnd') or 0,
        'toDataURL':hooks.get('toDataURL') or 0,
        'sawBack':hooks.get('sawBack'),'past90':hooks.get('past90'),
        'maxAbsAngle':hooks.get('maxAbsAngle'),'vi':raw.get('vi')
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

def set_prefs(pg, page_turn='swipe', inks=False, rtl=False, width=False, single=False):
    pg.evaluate("""(o)=>{
      localStorage.setItem('cr.pageTurn', JSON.stringify(o.page_turn));
      localStorage.setItem('cr.inks', JSON.stringify(!!o.inks));
      localStorage.setItem('cr.fitWidth', JSON.stringify(!!o.width));
      localStorage.setItem('cr.fitSingle', JSON.stringify(!!o.single));
      localStorage.setItem('cr.singleLandscape', JSON.stringify(!!o.single));
      localStorage.setItem('cr.rtl', JSON.stringify(!!o.rtl));
    }""", {'page_turn':page_turn,'inks':inks,'width':width,'single':single,'rtl':rtl})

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
      const v=R.views[R.vi]||[];
      return {vi:R.vi,n:R.n,spread:R.spread,fold:R.fold,rtl:!!R.rtl,views:R.views,pages:v.slice(),
        w:st.clientWidth,h:st.clientHeight,canvases:document.querySelectorAll('#stage canvas').length,
        fitOn:!!(window.__cr.fit&&window.__cr.fit.on),
        pageTurn:localStorage.getItem('cr.pageTurn')};
    }""")

def jump_view(pg,k):
    pg.evaluate("(k)=>window.__cr.jumpToView(k)",k)
    wait_render(pg); wait_painted(pg)

def mid_spread(st):
    views=st.get('views') or []
    for i,v in enumerate(views):
        nxt=views[i+1] if i+1<len(views) else None
        if v and nxt and len([x for x in v if x is not None])>=2 and len([x for x in nxt if x is not None])>=2:
            return i
    return st.get('vi') or 0

FLIP_STATE='''(p)=>{
  if(typeof p==='number'){
    if(!window.__cr.flip){
      const ok=window.__cr.startFlip(-1);
      if(!ok||!window.__cr.flip) return {error:'startFlip failed', ok:false};
    }
    window.__cr.flip.setP(p);
  }
  const fl=window.__cr.flip, wrap=document.querySelector('.flip:not(.curl)'), flipper=document.querySelector('.flipper');
  const front=document.querySelector('.flipper > .face.front');
  const back=document.querySelector('.flipper > .face.back');
  const cs=(el)=>el?getComputedStyle(el):null;
  const fcs=cs(flipper), fr=cs(front), bk=cs(back);
  const pageOf=(el)=>{
    if(!el) return null;
    if(el.dataset&&el.dataset.p!=null&&el.dataset.p!=='') return +el.dataset.p;
    const ch=el.querySelector('[data-p]');
    return ch&&ch.dataset.p!==''?+ch.dataset.p:null;
  };
  const canvases=(el)=>el?[...el.querySelectorAll('canvas')].map(c=>({w:c.width,h:c.height,baked:c.classList.contains('inks-baked')})):[];
  const ang=(()=>{ const t=fcs&&fcs.transform||''; const m=t.match(/rotateY\\(([-0-9.]+)deg\\)/); if(m) return +m[1];
    // matrix3d: decompose rotateY from m11 (=cos) and m13 (=-sin) roughly
    if(t.startsWith('matrix3d')){ const n=t.slice(9,-1).split(',').map(Number); const cos=n[0], sin=-n[8]; return Math.atan2(sin,cos)*180/Math.PI; }
    return null;
  })();
  return {
    hasWrap:!!wrap, hasFlipper:!!flipper, hasFront:!!front, hasBack:!!back, hasCast:!!document.querySelector('.flip-cast'),
    mode:fl&&fl.mode, p:fl&&fl.p, t:fl&&fl.t, vdir:fl&&fl.vdir,
    ts:fcs&&fcs.transformStyle, wts:fcs&&fcs.webkitTransformStyle,
    bf:fcs&&fcs.backfaceVisibility, wbf:fcs&&fcs.webkitBackfaceVisibility,
    frontBf:fr&&fr.backfaceVisibility, backBf:bk&&bk.backfaceVisibility,
    frontVis:fr&&fr.visibility, backVis:bk&&bk.visibility,
    flipperVis:fcs&&fcs.visibility,
    angle:ang, transform:fcs&&fcs.transform,
    frontPage:pageOf(front), backPage:pageOf(back),
    frontCv:canvases(front), backCv:canvases(back),
    vi:window.__cr.R.vi, views:window.__cr.R.views,
    preserve:(fcs&&(fcs.transformStyle==='preserve-3d'||fcs.webkitTransformStyle==='preserve-3d'))
  };
}'''

def flip_state(pg, p=None):
    return pg.evaluate(FLIP_STATE, p)

def measure_turn(pg, warmup=900):
    pg.wait_for_timeout(warmup)
    raw=pg.evaluate(MEASURE, 620)
    try:
        pg.wait_for_function("()=>!window.__cr.animating && !window.__cr.flip && !document.querySelector('.flip')", timeout=4000)
    except Exception:
        pass
    return summarize(raw)

ensure_spread_pdf()

with sync_playwright() as p:
    b=getattr(p,ENG).launch()
    ctx=b.new_context(viewport={'width':1366,'height':1024}, has_touch=True, device_scale_factor=2)
    ctx.add_init_script("window.__crNoScan=true; window.__crNoBag=true;")
    pg=ctx.new_page()
    pg.on('pageerror', lambda e: errors.append(str(e)) if 'access control checks' not in str(e).lower() and 'cross-origin' not in str(e).lower() else None)
    pg.goto(URL); pg.wait_for_selector('html[data-ready]'); dismiss(pg)
    files=[SPREAD]
    if os.path.isfile(LINES): files.append(LINES)
    pg.set_input_files('#fileIn', files)
    pg.wait_for_function('document.querySelectorAll("#libGrid .lc").length>=1 && !document.querySelector(".toast .tb")',timeout=180000)

    # ---- LTR 2-up: structure, 30% / 60% poses, landing ----
    set_prefs(pg, 'swipe', False, rtl=False)
    open_c(pg, 'Turn Spread 01')
    st=info(pg)
    ok('landscape: Turn Spread opens in 2-up (not fold, not Width)',
       st['spread'] and not st['fold'] and not st['fitOn'] and st['w']>st['h'], json.dumps(st))
    target=mid_spread(st)
    if target!=st['vi']:
        jump_view(pg, target)
    st=info(pg)
    pg.wait_for_timeout(800)  # let neighbours pre-render
    cur=st['pages']; nxt=(st['views'] or [[]])[st['vi']+1] if st['vi']+1<len(st['views'] or []) else None
    # forward turn from a 2-up pair: front = current right, back = next left
    expect_front=cur[1] if cur and len(cur)>1 else None
    expect_back=nxt[0] if nxt and len(nxt)>0 else None
    ok('landscape: starting on a 2-up pair with a 2-up neighbour',
       expect_front is not None and expect_back is not None, json.dumps({'cur':cur,'nxt':nxt,'st':st}))

    s30=flip_state(pg, 0.30)
    shot30=os.path.join(SH,f'{ENG}-v77-flip-30.png')
    pg.screenshot(path=shot30, full_page=False)
    ok('landscape: at ~30% both faces exist, the front (outgoing page) is showing, and the flipper is a 3D sheet (not clipped away)',
       s30.get('hasFront') and s30.get('hasBack') and s30.get('preserve')
       and s30.get('frontVis')=='visible'
       and s30.get('flipperVis')=='visible'
       and (s30.get('bf') in (None,'visible') or s30.get('wbf')=='visible')
       and s30.get('frontPage')==expect_front
       and s30.get('backPage')==expect_back
       and s30.get('frontCv') and s30.get('backCv')
       and (s30.get('angle') is None or abs(s30.get('angle',0))<90),
       json.dumps(s30))

    s60=flip_state(pg, 0.60)
    shot60=os.path.join(SH,f'{ENG}-v77-flip-60.png')
    pg.screenshot(path=shot60, full_page=False)
    ang=s60.get('angle')
    past90 = ang is not None and abs(ang)>=90
    ok('landscape: at ~60% the sheet has rotated past 90° and the back face is the incoming page (still visible, not clipped away)',
       s60.get('hasFront') and s60.get('hasBack') and s60.get('backVis')=='visible' and s60.get('flipperVis')=='visible'
       and s60.get('backPage')==expect_back and s60.get('frontPage')==expect_front
       and s60.get('backCv') and past90
       and s60.get('hasCast'),
       json.dumps(s60))
    print(f'SHOTS {shot30} {shot60}', flush=True)

    # finish the turn and check landing
    pg.evaluate("()=>{ if(window.__cr.flip) window.__cr.flip.setP(1); if(window.__cr.animating!==undefined){ /* finishFlip via go's path */ } }")
    # Use the real finish: cancel mid-hold and play through
    pg.evaluate("()=>{ window.__cr.cancelFlipNow(); }")
    wait_painted(pg)
    jump_view(pg, target)
    pg.wait_for_timeout(500)
    before=info(pg)
    pg.evaluate("()=>window.__cr.go(-1,620)")
    try:
        pg.wait_for_function("()=>!window.__cr.animating && !window.__cr.flip && !document.querySelector('.flip')", timeout=4000)
    except Exception:
        pass
    wait_painted(pg)
    after=info(pg)
    ok('landscape LTR: a completed forward flip lands on the next spread (the back face’s page is now on the left)',
       after['vi']==before['vi']+1 and after['pages'] and after['pages'][0]==expect_back,
       json.dumps({'before':before,'after':after,'expect_back':expect_back}))

    # ---- Frame metrics similar to v76 ----
    jump_view(pg, target)
    pg.wait_for_timeout(400)
    m=measure_turn(pg, 800)
    ok('landscape: Swipe flip stays as smooth as cr-v76 (no PNG encode, no huge hitch, ~620ms)',
       m['toDataURL']==0 and m['max']<250 and 400<=(m['animEnd']-m['animStart'] if m['animEnd']>m['animStart'] else m['animEnd'])<=1100
       and m['past90'] and m['sawBack'],
       json.dumps({'v76':V76,'after':m}))

    # Inks on, one more warm turn for metrics
    pg.evaluate("()=>{ if(window.__cr.inks&&window.__cr.inks.set) window.__cr.inks.set(true); }")
    try:
        pg.evaluate("()=>window.__cr.inks.whenSettled?window.__cr.inks.whenSettled():Promise.resolve()")
    except Exception:
        pass
    wait_painted(pg)
    jump_view(pg, target)
    pg.wait_for_timeout(700)
    m_in=measure_turn(pg, 700)
    ok('landscape: Swipe flip with Inks on stays smooth (no mid-turn PNG, max frame < 250ms)',
       m_in['toDataURL']==0 and m_in['max']<250 and m_in.get('vi')==target+1,
       json.dumps(m_in))
    pg.evaluate("()=>{ if(window.__cr.inks&&window.__cr.inks.set) window.__cr.inks.set(false); }")

    # ---- RTL landing ----
    close_reader(pg)
    set_prefs(pg, 'swipe', False, rtl=True)
    open_c(pg, 'Turn Spread 01')
    # apply rtl if store didn't flip the flag on an already-open reader
    pg.evaluate("()=>{ const r=window.__cr; if(r&&!r.R.rtl){ const b=document.getElementById('rRtl'); if(b) b.click(); } }")
    pg.wait_for_timeout(200)
    wait_painted(pg)
    st=info(pg)
    target=mid_spread(st)
    jump_view(pg, target)
    pg.wait_for_timeout(600)
    before=info(pg)
    # In RTL, "forward" in reading order is the other way. go(-1) is a leftward swipe
    # (visual), dest depends on rtl. Record dest from startFlip without finishing? We'll
    # start a flip, read fl.t, cancel, then go and compare.
    dest=pg.evaluate("""()=>{
      const ok=window.__cr.startFlip(-1);
      const t=ok&&window.__cr.flip?window.__cr.flip.t:null;
      const back=document.querySelector('.flipper > .face.back');
      const page=back&&((back.dataset.p!=null&&back.dataset.p!=='')?+back.dataset.p:(back.querySelector('[data-p]')&&+back.querySelector('[data-p]').dataset.p));
      const mode=window.__cr.flip&&window.__cr.flip.mode;
      const vdir=window.__cr.flip&&window.__cr.flip.vdir;
      window.__cr.cancelFlipNow();
      return {ok,t,page,mode,vdir,rtl:window.__cr.R.rtl,vi:window.__cr.R.vi};
    }""")
    ok('landscape RTL: a leftward swipe starts a 3D flip whose back face is a real destination page',
       dest.get('ok') and dest.get('t') is not None and dest.get('page') is not None and dest.get('rtl') is True,
       json.dumps(dest))
    pg.wait_for_timeout(400)
    before=info(pg)
    pg.evaluate("()=>window.__cr.go(-1,620)")
    try:
        pg.wait_for_function("()=>!window.__cr.animating && !window.__cr.flip && !document.querySelector('.flip')", timeout=4000)
    except Exception:
        pass
    wait_painted(pg)
    after=info(pg)
    ok('landscape RTL: the flip lands on the destination spread predicted by the back face',
       after['vi']==dest['t'] and dest['page'] in (after.get('pages') or []),
       json.dumps({'dest':dest,'before':before,'after':after}))

    # ---- Paper curl still exists as the other style ----
    close_reader(pg)
    set_prefs(pg, 'curl', False, rtl=False)
    open_c(pg, 'Turn Spread 01')
    st=info(pg)
    jump_view(pg, mid_spread(st))
    pg.wait_for_timeout(400)
    saw=pg.evaluate("""()=>new Promise(r=>{
      let curl=false, flap=false, flipper=false;
      const t0=performance.now();
      window.__cr.go(-1,620);
      const tick=()=>{ if(document.querySelector('.flip.curl')) curl=true;
        if(document.querySelector('.curl-flap')) flap=true;
        if(document.querySelector('.flipper')) flipper=true;
        if((!window.__cr.animating&&!window.__cr.flip)||performance.now()-t0>2000) r({curl,flap,flipper,vi:window.__cr.R.vi});
        else requestAnimationFrame(tick); };
      requestAnimationFrame(tick);
    })""")
    ok('landscape: Paper curl is still the peel style (curl flap, not the 3D flipper)',
       saw['curl'] and saw['flap'] and not saw['flipper'], json.dumps(saw))

    ctx.close()

    # ---- Single-page portrait flip + Width unaffected ----
    ctx=b.new_context(viewport={'width':1024,'height':1366}, has_touch=True, device_scale_factor=2)
    ctx.add_init_script("window.__crNoScan=true; window.__crNoBag=true;")
    pg=ctx.new_page()
    pg.on('pageerror', lambda e: errors.append('portrait: '+str(e)) if 'access control checks' not in str(e).lower() and 'cross-origin' not in str(e).lower() else None)
    pg.goto(URL); pg.wait_for_selector('html[data-ready]'); dismiss(pg)
    files=[SPREAD]
    if os.path.isfile(LINES): files.append(LINES)
    pg.set_input_files('#fileIn', files)
    pg.wait_for_function('document.querySelectorAll("#libGrid .lc").length>=1 && !document.querySelector(".toast .tb")',timeout=180000)
    set_prefs(pg, 'swipe', False, rtl=False, single=False, width=False)
    title='Ink Lines 01' if os.path.isfile(LINES) else 'Turn Spread 01'
    open_c(pg, title)
    st=info(pg)
    ok('portrait: opens as a single-page view (not 2-up)',
       (not st['spread']) and st['w']<=st['h'] and st['canvases']>=1, json.dumps(st))
    pg.wait_for_timeout(400)
    s60=pg.evaluate("""()=>{
      const ok=window.__cr.startFlip(-1);
      if(!ok||!window.__cr.flip) return {ok:false};
      window.__cr.flip.setP(0.6);
      const back=document.querySelector('.flipper > .face.back');
      const flipper=document.querySelector('.flipper');
      const fcs=flipper&&getComputedStyle(flipper);
      const t=fcs&&fcs.transform||'';
      let angle=null;
      const m=t.match(/rotateY\\(([-0-9.]+)deg\\)/);
      if(m) angle=+m[1];
      else if(t.startsWith('matrix3d')){ const n=t.slice(9,-1).split(',').map(Number); angle=Math.atan2(-n[8],n[0])*180/Math.PI; }
      return {
        ok:true, mode:window.__cr.flip.mode, p:window.__cr.flip.p,
        hasBack:!!back, backVis:back&&getComputedStyle(back).visibility,
        flipperVis:fcs&&fcs.visibility, verso:!!(back&&back.classList.contains('verso')),
        angle, preserve:(fcs&&(fcs.transformStyle==='preserve-3d'||fcs.webkitTransformStyle==='preserve-3d')),
        hasCv:!!(back&&back.querySelector('canvas'))
      };
    }""")
    shot_p=os.path.join(SH,f'{ENG}-v77-flip-single-60.png')
    pg.screenshot(path=shot_p, full_page=False)
    ok('portrait: single-page flip shows a verso back face past 90° (sheet is not hidden)',
       s60.get('ok') and s60.get('hasBack') and s60.get('backVis')=='visible' and s60.get('flipperVis')=='visible'
       and s60.get('verso') and s60.get('hasCv') and s60.get('angle') is not None and abs(s60.get('angle'))>=90,
       json.dumps(s60))
    pg.evaluate("()=>window.__cr.cancelFlipNow()")
    before=info(pg)
    pg.evaluate("()=>window.__cr.go(-1,620)")
    try:
        pg.wait_for_function("()=>!window.__cr.animating && !window.__cr.flip", timeout=4000)
    except Exception:
        pass
    after=info(pg)
    ok('portrait: a single-page swipe flip still advances to the next page',
       after['vi']==before['vi']+1, json.dumps({'before':before,'after':after}))

    set_prefs(pg, 'swipe', False, width=True)
    close_reader(pg)
    pg.click('#tabs [data-tab=library]'); pg.wait_for_timeout(100)
    pg.locator(f'.lc[data-title="{title}"]').click(); pg.wait_for_selector('#reader:not(.hidden)')
    pg.evaluate("""()=>{
      const on=window.__cr.fit&&window.__cr.fit.on;
      if(!on){ const b=document.getElementById('rFit')||document.getElementById('rWidth'); if(b) b.click(); }
    }""")
    pg.wait_for_timeout(300)
    try:
        pg.wait_for_function('document.querySelector("#stage.fitw") && document.querySelectorAll("#stage canvas").length>0', timeout=20000)
        width_ok=True
    except Exception as e:
        width_ok=False
    st=info(pg)
    ok('portrait: Width mode still paints pages and is not a 3D flip',
       width_ok and st['canvases']>=1 and st['fitOn'], json.dumps(st))

    ctx.close()
    if errors:
        for e in errors: print('PAGEERROR', e, flush=True)
        ok('no page errors', False, errors[:4])
    else:
        ok('no page errors', True)
    b.close()

failed=sum(1 for x in res if not x)
print(f'\n{len(res)-failed}/{len(res)} passed, {failed} failed', flush=True)
sys.exit(1 if failed else 0)
