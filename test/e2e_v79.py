"""cr-v79 suite: Off / Sharpen / AI slides like an iOS segmented control.
python3 test/e2e_v79.py [webkit]  (server on 127.0.0.1:8823)

The same control is used in Settings and in the reader ••• menu.
The pill follows a drag (transform only, rAF), snaps on release, and
the mode is committed only after the snap — never mid-drag.
"""
import sys, os, json
from playwright.sync_api import sync_playwright

URL='http://127.0.0.1:8823/'; ENG=sys.argv[1] if len(sys.argv)>1 else 'webkit'
HERE=os.path.dirname(os.path.abspath(__file__))
T=os.path.join(HERE,'..','testpdfs'); SH=os.path.join(HERE,'..','shots'); os.makedirs(SH,exist_ok=True)
LETTERING=os.path.join(T,'Lettering_Lowres_01.pdf')
res=[]; errors=[]
def ok(name,cond,extra=''):
    res.append(bool(cond)); print(('PASS' if cond else 'FAIL'),f'[{ENG}]',name,'' if cond else str(extra)[:1200],flush=True)

def ensure_lettering_pdf():
    if os.path.isfile(LETTERING) and os.path.getsize(LETTERING)>800: return
    from PIL import Image, ImageDraw, ImageFont
    from reportlab.pdfgen import canvas
    from reportlab.lib.utils import ImageReader
    import io
    os.makedirs(os.path.dirname(LETTERING), exist_ok=True)
    FT='/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
    SW,SH=180,260
    font=ImageFont.truetype(FT, 42); small=ImageFont.truetype(FT, 18)
    words=['WATCH','COMIC','KAPOW','SHARP']
    colors=[(236,228,210),(220,214,204),(228,220,200),(214,210,204)]
    PW,PH=400,578
    c=canvas.Canvas(LETTERING, pagesize=(PW,PH))
    for i,(word,bg) in enumerate(zip(words,colors)):
        im=Image.new('RGB',(SW,SH),bg); d=ImageDraw.Draw(im); ink=(20,20,20)
        d.rectangle([4,4,SW-5,SH-5], outline=ink, width=2)
        tw=d.textlength(word, font=font)
        d.text(((SW-tw)/2, 70), word, font=font, fill=ink)
        cap='PAGE '+str(i+1); tw=d.textlength(cap, font=small)
        d.text(((SW-tw)/2, 160), cap, font=small, fill=ink)
        buf=io.BytesIO(); im.save(buf, format='PNG'); buf.seek(0)
        c.drawImage(ImageReader(buf), 0, 0, width=PW, height=PH, preserveAspectRatio=False, mask='auto')
        c.showPage()
    c.save()

def dismiss(pg):
    pg.evaluate("window.__crSplashHide&&window.__crSplashHide(true)")
    pg.wait_for_function("!document.getElementById('splash')||document.getElementById('splash').classList.contains('fly')||document.getElementById('splash').classList.contains('out')")
    pg.wait_for_timeout(120)

def wait_render(pg,t=25000):
    pg.wait_for_function('document.querySelectorAll(".view .pg.loading").length===0 && document.querySelectorAll(".view .pg canvas, #stage.fitw .pg canvas").length>0',timeout=t)

def wait_painted(pg,t=25000):
    pg.wait_for_function("""()=>{
      const cs=[...document.querySelectorAll('.view .pg canvas, #stage.fitw .pg canvas')];
      if(!cs.length) return false;
      return cs.every(c=>c.width>10&&c.height>10);
    }""",timeout=t)

def set_prefs(pg, upscale='off'):
    pg.evaluate("""(u)=>{
      localStorage.setItem('cr.upscale', JSON.stringify(u));
      localStorage.setItem('cr.pageTurn', JSON.stringify('swipe'));
      localStorage.setItem('cr.inks', JSON.stringify(false));
      localStorage.setItem('cr.singleLandscape', JSON.stringify(true));
    }""", upscale)

def stored(pg):
    return pg.evaluate("""()=>{ try{ return JSON.parse(localStorage.getItem('cr.upscale')||'\"off\"'); }catch(e){ return 'off'; } }""")

def close_reader(pg):
    pg.evaluate("()=>{ window.__cr&&window.__cr.cancelFlipNow&&window.__cr.cancelFlipNow(); const b=document.getElementById('rBack'); if(b) b.click(); }")
    pg.wait_for_timeout(150)

def show_ui(pg):
    pg.evaluate("""()=>{ const r=document.getElementById('reader'); if(r&&!r.classList.contains('ui')) r.classList.add('ui'); }""")
    pg.wait_for_timeout(80)

def open_c(pg, title):
    close_reader(pg)
    pg.click('#tabs [data-tab=library]'); pg.wait_for_timeout(100)
    pg.locator(f'.lc[data-title="{title}"]').click(); pg.wait_for_selector('#reader:not(.hidden)')
    wait_render(pg); wait_painted(pg)

def open_settings(pg):
    # close any open modal first
    pg.evaluate("""()=>{ const w=document.querySelector('.mwrap'); if(w) w.remove(); }""")
    pg.click('#settingsBtn')
    pg.wait_for_selector('#sUpscale', timeout=8000)
    pg.wait_for_timeout(80)
    pg.evaluate("()=>{ const s=document.getElementById('sUpscale'); if(s) window.__cr.upscale.layoutSeg(s); }")

def close_settings(pg):
    pg.evaluate("""()=>{ const b=[...document.querySelectorAll('.mwrap .btn,.mwrap button')].find(x=>/done/i.test(x.textContent||'')); if(b) b.click(); else { const w=document.querySelector('.mwrap'); if(w) w.remove(); } }""")
    pg.wait_for_timeout(80)

PILL='''(sel)=>{
  const root=document.querySelector(sel); if(!root) return {ok:false};
  const pill=root.querySelector('.upseg-pill');
  const r=root.getBoundingClientRect(), pr=pill?pill.getBoundingClientRect():null;
  const cs=pill?getComputedStyle(pill):null;
  let x=0; const m=cs&&cs.transform;
  if(m && m!=='none'){ const mt=m.match(/matrix\\((.+)\\)/); if(mt) x=parseFloat(mt[1].split(',')[4]); }
  const st=window.__cr.upscale.segStat||{};
  return {
    ok:true, x, w:pr&&pr.width, h:r.height, rootW:r.width,
    touchAction:getComputedStyle(root).touchAction,
    on:[...root.querySelectorAll('[data-up].on')].map(b=>b.dataset.up),
    dataset:root.dataset.mode,
    committed:window.__cr.upscale.mode(),
    stored:JSON.parse(localStorage.getItem('cr.upscale')||'"off"'),
    dragging:!!window.__cr.upscale.segBusy(),
    pending:st.pending||null,
    handlerMax:st.handlerMax||0,
    live:st.live||null
  };
}'''

DRAG='''async ({sel, fromFrac, toFrac, steps, hold})=>{
  const root=document.querySelector(sel); if(!root) return {ok:false, error:'no control'};
  const r=root.getBoundingClientRect();
  const y=r.top+r.height/2;
  const x0=r.left+Math.max(4, r.width*fromFrac);
  const x1=r.left+Math.min(r.width-4, r.width*toFrac);
  const st=window.__cr.upscale.segStat; st.handlerMax=0; st.lastHandler=0; st.longTasks=0;
  let long=0;
  let po=null;
  try{ po=new PerformanceObserver(list=>{ for(const e of list.getEntries()) if(e.duration>=50) long++; }); po.observe({entryTypes:['longtask']}); }catch(e){}
  const fire=(type,x,buttons)=>{
    const ev=new PointerEvent(type,{bubbles:true,cancelable:true,composed:true,pointerId:7,pointerType:'touch',clientX:x,clientY:y,buttons,isPrimary:true,view:window,width:24,height:24});
    root.dispatchEvent(ev);
  };
  const readX=()=>{
    const pill=root.querySelector('.upseg-pill'); if(!pill) return 0;
    const m=getComputedStyle(pill).transform;
    if(!m||m==='none') return 0;
    const mt=m.match(/matrix\\((.+)\\)/); return mt?parseFloat(mt[1].split(',')[4]):0;
  };
  fire('pointerdown', x0, 1);
  await new Promise(res=>requestAnimationFrame(()=>res()));
  const samples=[];
  for(let i=1;i<=steps;i++){
    const x=x0+(x1-x0)*i/steps;
    fire('pointermove', x, 1);
    await new Promise(res=>requestAnimationFrame(()=>res()));
    samples.push({
      pillX:readX(),
      committed:window.__cr.upscale.mode(),
      stored:JSON.parse(localStorage.getItem('cr.upscale')||'"off"'),
      pending:st.pending||null,
      live:st.live||null,
      dragging:!!window.__cr.upscale.segBusy()
    });
  }
  let midMenu=null;
  if(hold){
    // mid-drag: a pointerdown outside must not close the menu or commit
    document.body.dispatchEvent(new PointerEvent('pointerdown',{bubbles:true,cancelable:true,composed:true,pointerId:99,pointerType:'touch',clientX:8,clientY:8,buttons:1,view:window}));
    midMenu=!!document.querySelector('.menu');
  }
  fire('pointerup', x1, 0);
  try{ if(po) po.disconnect(); }catch(e){}
  st.longTasks=long;
  return {
    ok:true, samples, long, handlerMax:st.handlerMax,
    height:r.height, touchAction:getComputedStyle(root).touchAction,
    atRelease:{
      committed:window.__cr.upscale.mode(),
      stored:JSON.parse(localStorage.getItem('cr.upscale')||'"off"'),
      pending:st.pending||null,
      pillX:readX(), live:st.live||null
    },
    midMenu
  };
}'''

TAP='''async ({sel, value})=>{
  const root=document.querySelector(sel); if(!root) return {ok:false};
  const btn=root.querySelector('[data-up="'+value+'"]'); if(!btn) return {ok:false,error:'no button'};
  const st=window.__cr.upscale.segStat; st.handlerMax=0;
  const r=btn.getBoundingClientRect();
  const x=r.left+r.width/2, y=r.top+r.height/2;
  const fire=(type,buttons)=>{
    btn.dispatchEvent(new PointerEvent(type,{bubbles:true,cancelable:true,composed:true,pointerId:3,pointerType:'touch',clientX:x,clientY:y,buttons,isPrimary:true,view:window}));
  };
  const beforeX=(()=>{ const m=getComputedStyle(root.querySelector('.upseg-pill')).transform; if(!m||m==='none') return 0; const mt=m.match(/matrix\\((.+)\\)/); return mt?parseFloat(mt[1].split(',')[4]):0; })();
  const beforeMode=window.__cr.upscale.mode();
  fire('pointerdown',1);
  fire('pointerup',0);
  const afterX=(()=>{ const m=getComputedStyle(root.querySelector('.upseg-pill')).transform; if(!m||m==='none') return 0; const mt=m.match(/matrix\\((.+)\\)/); return mt?parseFloat(mt[1].split(',')[4]):0; })();
  return {ok:true, beforeX, afterX, beforeMode, atTapCommitted:window.__cr.upscale.mode(), pending:st.pending, snapping:root.classList.contains('snapping')};
}'''

ensure_lettering_pdf()

with sync_playwright() as p:
    b=getattr(p,ENG).launch()
    ctx=b.new_context(viewport={'width':1024,'height':1366}, has_touch=True, device_scale_factor=2)
    ctx.add_init_script("window.__crNoScan=true; window.__crNoBag=true;")
    pg=ctx.new_page()
    pg.on('pageerror', lambda e: errors.append(str(e)) if 'access control checks' not in str(e).lower() and 'cross-origin' not in str(e).lower() else None)
    pg.goto(URL); pg.wait_for_selector('html[data-ready]'); dismiss(pg)
    pg.set_input_files('#fileIn', [LETTERING])
    pg.wait_for_function('document.querySelectorAll("#libGrid .lc").length>=1 && !document.querySelector(".toast .tb")',timeout=180000)

    set_prefs(pg, 'off')
    # apply in-memory default
    pg.evaluate("()=>window.__cr.upscale.set('off')")

    # ---- Settings: structure, hit area, touch-action ----
    open_settings(pg)
    info=pg.evaluate(PILL, '#sUpscale')
    ok('Settings uses the shared .upseg control with a sliding pill',
       info and info.get('ok') and info.get('w',0)>20 and info.get('h',0)>=44, info)
    ok('Settings control is at least 44px tall and has touch-action:none',
       info and info.get('h',0)>=44 and info.get('touchAction')=='none', info)
    ok('Settings starts on Off (default), mode not yet pending',
       info and info.get('committed')=='off' and info.get('stored')=='off' and info.get('on')==['off'], info)

    # ---- drag Off → AI: pill follows, mode stays Off until after snap ----
    drag=pg.evaluate(DRAG, {'sel':'#sUpscale','fromFrac':1/6,'toFrac':5/6,'steps':10,'hold':False})
    print('SETTINGS DRAG', json.dumps({k:drag[k] for k in drag if k!='samples'}, default=str), 'n=', len(drag.get('samples') or []), flush=True)
    samples=drag.get('samples') or []
    mid_ok=bool(samples) and all(s.get('committed')=='off' and s.get('stored')=='off' and s.get('pending') is None for s in samples)
    # pill should have moved toward the right during the drag
    xs=[s.get('pillX') or 0 for s in samples]
    followed=len(xs)>=3 and (max(xs)-min(xs))>20 and xs[-1]>xs[0]
    ok('during a Settings drag the pill follows the finger (transform moves right)',
       followed, {'xs':xs})
    ok('mode and cr.upscale stay Off during the drag (commit only on release)',
       mid_ok and drag.get('atRelease',{}).get('committed')=='off' and drag.get('atRelease',{}).get('stored')=='off',
       {'samples':samples, 'atRelease':drag.get('atRelease')})
    ok('on release the control queues a snap to AI (pending=ai) without having committed yet',
       drag.get('atRelease',{}).get('pending')=='ai' and drag.get('atRelease',{}).get('committed')=='off',
       drag.get('atRelease'))
    ok('pointermove handler stays cheap (max under 8ms) and no long tasks during the drag',
       (drag.get('handlerMax') or 0)<8 and (drag.get('long') or 0)==0,
       {'handlerMax':drag.get('handlerMax'),'long':drag.get('long')})

    # wait for snap + deferred commit
    pg.wait_for_timeout(550)
    after=pg.evaluate(PILL, '#sUpscale')
    ok('after the snap animation, mode and cr.upscale commit to AI',
       after and after.get('committed')=='ai' and after.get('stored')=='ai' and after.get('on')==['ai'],
       after)

    # screenshot of the control on AI
    shot=os.path.join(SH, f'{ENG}-v79-upseg.png')
    # crop the settings control
    box=pg.evaluate("""()=>{
      const s=document.getElementById('sUpscale'); if(!s) return null;
      const grp=s.closest('.sgrp')||s;
      const r=grp.getBoundingClientRect();
      return {x:r.x, y:r.y, width:r.width, height:r.height};
    }""")
    if box and box.get('width'):
        # clip in CSS pixels
        pg.screenshot(path=shot, clip={'x':max(0,box['x']-12),'y':max(0,box['y']-16),'width':min(box['width']+24,1024),'height':min(box['height']+24,400)})
    else:
        pg.screenshot(path=shot)
    ok('inspected screenshot of the control was saved', os.path.isfile(shot) and os.path.getsize(shot)>400, shot)
    print('SHOT', shot, os.path.getsize(shot) if os.path.isfile(shot) else 0, flush=True)

    # ---- tap moves the pill (AI → Sharpen) and commits after the snap ----
    tap=pg.evaluate(TAP, {'sel':'#sUpscale','value':'sharpen'})
    print('SETTINGS TAP', json.dumps(tap, default=str), flush=True)
    ok('a tap on Sharpen starts the pill moving and does not commit mid-gesture',
       tap and tap.get('ok') and tap.get('atTapCommitted')=='ai' and tap.get('pending')=='sharpen'
       and (tap.get('snapping') or (tap.get('afterX')!=tap.get('beforeX'))),
       tap)
    pg.wait_for_timeout(550)
    after=pg.evaluate(PILL, '#sUpscale')
    ok('after a tap, the pill is on Sharpen and the mode is committed',
       after and after.get('committed')=='sharpen' and after.get('stored')=='sharpen' and after.get('on')==['sharpen']
       and after.get('x',0)>10, after)

    close_settings(pg)

    # ---- persistence across reload ----
    pg.reload(); pg.wait_for_selector('html[data-ready]'); dismiss(pg)
    pg.wait_for_timeout(300)
    ok('cr.upscale is still sharpen after reload', stored(pg)=='sharpen', stored(pg))
    open_settings(pg)
    after=pg.evaluate(PILL, '#sUpscale')
    ok('Settings pill lands on Sharpen after reload (constructor reads cr.upscale)',
       after and after.get('committed')=='sharpen' and after.get('on')==['sharpen'] and after.get('x',0)>10,
       after)
    close_settings(pg)

    # ---- reader ••• menu: same component, menu stays open mid-drag ----
    # reset to off so a drag to AI is a real change
    pg.evaluate("()=>window.__cr.upscale.set('off')")
    open_c(pg, 'Lettering Lowres 01')
    show_ui(pg)
    pg.click('#rMore')
    pg.wait_for_selector('.menu .upseg', timeout=8000)
    pg.wait_for_timeout(80)
    pg.evaluate("()=>{ const s=document.querySelector('.menu .upseg'); if(s) window.__cr.upscale.layoutSeg(s); }")
    minfo=pg.evaluate(PILL, '.menu .upseg')
    ok('••• menu uses the same .upseg control, 44px tall, touch-action:none, starting on Off',
       minfo and minfo.get('ok') and minfo.get('h',0)>=44 and minfo.get('touchAction')=='none' and minfo.get('committed')=='off',
       minfo)
    drag=pg.evaluate(DRAG, {'sel':'.menu .upseg','fromFrac':1/6,'toFrac':5/6,'steps':10,'hold':True})
    print('MENU DRAG', json.dumps({k:drag[k] for k in drag if k!='samples'}, default=str), flush=True)
    samples=drag.get('samples') or []
    xs=[s.get('pillX') or 0 for s in samples]
    mid_ok=bool(samples) and all(s.get('committed')=='off' and s.get('stored')=='off' for s in samples)
    ok('••• menu: the pill follows a drag and the mode stays Off until release',
       mid_ok and len(xs)>=3 and xs[-1]>xs[0]+20, {'xs':xs,'atRelease':drag.get('atRelease')})
    ok('••• menu stays open mid-drag (an outside pointerdown does not close it)',
       drag.get('midMenu') is True and pg.evaluate("()=>!!document.querySelector('.menu .upseg')"),
       {'midMenu':drag.get('midMenu')})
    ok('••• menu pointermove handler stays cheap and has no long tasks',
       (drag.get('handlerMax') or 0)<8 and (drag.get('long') or 0)==0,
       {'handlerMax':drag.get('handlerMax'),'long':drag.get('long')})
    pg.wait_for_timeout(550)
    after=pg.evaluate(PILL, '.menu .upseg')
    # menu should still be open after release too (we no longer close on select)
    ok('••• menu: after snap, mode commits to AI and the menu is still open',
       after and after.get('ok') and after.get('committed')=='ai' and after.get('stored')=='ai' and after.get('on')==['ai'],
       after)

    # tap Off in the menu
    tap=pg.evaluate(TAP, {'sel':'.menu .upseg','value':'off'})
    ok('••• menu: a tap on Off queues a snap and does not commit immediately',
       tap and tap.get('ok') and tap.get('pending')=='off' and tap.get('atTapCommitted')=='ai', tap)
    pg.wait_for_timeout(550)
    after=pg.evaluate(PILL, '.menu .upseg')
    ok('••• menu: after the tap, Off is committed',
       after and after.get('committed')=='off' and after.get('stored')=='off', after)

    # close menu
    pg.evaluate("()=>{ document.querySelector('.menu')?.remove(); }")
    close_reader(pg)

    # ---- iPhone and split view: same control still meets 44px and still snaps ----
    def check_vp(w,h,name):
        pg.set_viewport_size({'width':w,'height':h})
        pg.wait_for_timeout(200)
        pg.evaluate("()=>window.__cr.upscale.set('off')")
        open_settings(pg)
        pg.evaluate("()=>{ const s=document.getElementById('sUpscale'); if(s) window.__cr.upscale.layoutSeg(s); }")
        info=pg.evaluate(PILL, '#sUpscale')
        ok(f'{name}: control is on screen, ≥44px tall, touch-action:none',
           info and info.get('ok') and info.get('h',0)>=44 and info.get('rootW',0)>80 and info.get('touchAction')=='none',
           info)
        drag=pg.evaluate(DRAG, {'sel':'#sUpscale','fromFrac':1/6,'toFrac':0.5,'steps':6,'hold':False})
        mid=all(s.get('committed')=='off' for s in (drag.get('samples') or []))
        xs=[s.get('pillX') or 0 for s in (drag.get('samples') or [])]
        ok(f'{name}: pill follows a drag and mode stays Off until release',
           mid and drag.get('atRelease',{}).get('committed')=='off' and len(xs)>=2 and xs[-1]>xs[0]+8,
           {'xs':xs,'atRelease':drag.get('atRelease'),'handlerMax':drag.get('handlerMax')})
        pg.wait_for_timeout(550)
        after=pg.evaluate(PILL, '#sUpscale')
        ok(f'{name}: release snaps to Sharpen (the nearest option) and then commits',
           after and after.get('committed')=='sharpen' and after.get('stored')=='sharpen', after)
        close_settings(pg)

    check_vp(390,844,'iphone-portrait')
    check_vp(700,1024,'ipad-splitish')

    up_err=[e for e in errors if e]
    ok('no page errors', len(up_err)==0, up_err[:4])

    ctx.close(); b.close()

failed=sum(1 for x in res if not x)
print(f'\n{len(res)-failed}/{len(res)} passed  ({failed} failed)  [{ENG}]', flush=True)
sys.exit(0 if failed==0 else 1)
