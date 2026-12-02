"""cr-v96 suite: Width mode left-edge swipe returns Home; mid-screen drag and vertical scroll do not exit.
python3 test/e2e_v96.py [webkit]  (server on 127.0.0.1:8823)
"""
import sys, os, json, io
from playwright.sync_api import sync_playwright

URL='http://127.0.0.1:8823/'; ENG=sys.argv[1] if len(sys.argv)>1 else 'webkit'
HERE=os.path.dirname(os.path.abspath(__file__))
SH=os.path.join(HERE,'..','shots'); os.makedirs(SH,exist_ok=True)
T=os.path.join(HERE,'..','testpdfs'); os.makedirs(T,exist_ok=True)
PDF=os.path.join(T,'Edge_Swipe_01.pdf'); TITLE='Edge Swipe 01'
res=[]; errors=[]
def ok(name,cond,extra=''):
    res.append(bool(cond)); print(('PASS' if cond else 'FAIL'),f'[{ENG}]',name,'' if cond else str(extra)[:1600],flush=True)

def ensure_pdf():
    if os.path.isfile(PDF): return
    from reportlab.pdfgen import canvas
    from reportlab.lib.pagesizes import letter
    from PIL import Image, ImageDraw, ImageFont
    from reportlab.lib.utils import ImageReader
    W,H,S=663,1024,2
    def font(sz):
        for f in ('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf','/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf'):
            if os.path.exists(f): return ImageFont.truetype(f,sz)
        return ImageFont.load_default()
    def page(n, color):
        im=Image.new('RGB',(W*S,H*S),color); d=ImageDraw.Draw(im)
        d.text((40*S,80*S),TITLE,fill=(255,255,255),font=font(44*S))
        d.text((40*S,400*S),f'PAGE {n}',fill=(255,255,255),font=font(90*S))
        b=io.BytesIO(); im.convert('RGB').save(b,'JPEG',quality=90); b.seek(0)
        return b
    c=canvas.Canvas(PDF); c.setTitle(TITLE)
    for i,col in enumerate([(20,40,120),(40,90,50),(140,40,40),(40,40,40)],1):
        c.setPageSize((W,H)); c.drawImage(ImageReader(page(i,col)),0,0,W,H); c.showPage()
    c.save()

IPAD=r"""
(function(){ try{
  Object.defineProperty(navigator,'userAgent',{configurable:true,get:function(){ return 'Mozilla/5.0 (iPad; CPU OS 18_2 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.2 Mobile/15E148 Safari/604.1'; }});
  Object.defineProperty(navigator,'platform',{configurable:true,get:function(){ return 'MacIntel'; }});
  Object.defineProperty(navigator,'maxTouchPoints',{configurable:true,get:function(){ return 5; }});
  try{ Object.defineProperty(navigator,'standalone',{configurable:true,get:function(){ return true; }}); }catch(e){}
  const mm=window.matchMedia;
  window.matchMedia=function(q){ const m=mm.call(window,q); if(/display-mode:\s*standalone/.test(q)){ return {matches:true, media:q, onchange:null, addListener:function(){}, removeListener:function(){}, addEventListener:function(){}, removeEventListener:function(){}, dispatchEvent:function(){return false;}}; } return m; };
}catch(e){} })();
"""

SWIPE=r"""
async ({x0,y0,x1,y1,steps,hold,up})=>{
  const st=document.getElementById('stage');
  const fire=(type,x,y)=>{
    const ev=new PointerEvent(type,{bubbles:true,cancelable:true,composed:true,pointerId:1,pointerType:'touch',
      clientX:x,clientY:y,buttons:type==='pointerup'||type==='pointercancel'?0:1,isPrimary:true,view:window});
    st.dispatchEvent(ev);
  };
  fire('pointerdown',x0,y0);
  const n=steps||16;
  for(let i=1;i<=n;i++){
    fire('pointermove', x0+(x1-x0)*i/n, y0+(y1-y0)*i/n);
    await new Promise(r=>requestAnimationFrame(r));
  }
  if(hold) await new Promise(r=>setTimeout(r,hold));
  if(up!==false) fire('pointerup',x1,y1);
  return {tx:document.getElementById('reader').style.transform||'', back:document.getElementById('reader').classList.contains('edge-back')};
}
"""

def dismiss(pg):
    pg.evaluate("window.__crSplashHide&&window.__crSplashHide(true)")
    pg.evaluate("()=>window.__crSplashDone||Promise.resolve()")
    try: pg.wait_for_function("!document.getElementById('splash')", timeout=8000)
    except Exception: pass
    pg.wait_for_timeout(80)

def close_reader(pg):
    pg.evaluate("()=>{ const b=document.getElementById('rBack'); if(b&&!document.getElementById('reader').classList.contains('hidden')) b.click(); }")
    pg.wait_for_timeout(150)

def set_width(pg, on=True):
    pg.evaluate("""(on)=>{
      localStorage.setItem('cr.fitWidth', JSON.stringify(!!on));
      localStorage.setItem('cr.pageTurn', JSON.stringify('swipe'));
      localStorage.setItem('cr.inks', JSON.stringify(false));
    }""", on)

def open_c(pg, title=TITLE, page=None):
    close_reader(pg)
    if page is not None:
        pg.evaluate("""async ({title,page})=>{
          const c=(window.__cr.comics||[]).find(x=>x.title===title); if(!c) return;
          c.page=page; c.progress=(page+1)/Math.max(1,c.pages||4);
          await new Promise((res,rej)=>{ const r=indexedDB.open('comic-reader');
            r.onsuccess=()=>{ const d=r.result, t=d.transaction('comics','readwrite'); t.objectStore('comics').put(c); t.oncomplete=()=>{d.close();res();}; };
            r.onerror=()=>rej(r.error); });
        }""", {'title':title,'page':page})
    pg.click('#tabs [data-tab=library]', force=True); pg.wait_for_timeout(100)
    pg.locator(f'.lc[data-title="{title}"]').click(); pg.wait_for_selector('#reader:not(.hidden)')
    pg.wait_for_function("document.getElementById('stage')&&document.getElementById('stage').classList.contains('fitw')", timeout=30000)
    pg.wait_for_function("document.querySelector('#stage.fitw .pg:not([data-end]) canvas')", timeout=30000)
    pg.wait_for_timeout(200)

def where(pg):
    return pg.evaluate("""()=>{
      const reader=document.getElementById('reader'), shelf=document.getElementById('shelf'), home=document.getElementById('home');
      const vis=el=>!!(el&&!el.classList.contains('hidden')&&el.offsetParent!==null);
      const c=(window.__cr.comics||[]).find(x=>x.title==='Edge Swipe 01');
      return {
        reader:!reader.classList.contains('hidden'),
        shelf:vis(shelf), home:vis(home),
        tab:shelf&&(shelf.classList.contains('hometab')?'home':shelf.classList.contains('libtab')?'library':'other'),
        comic:window.__cr.R&&window.__cr.R.comic&&window.__cr.R.comic.title,
        savedPage:c&&c.page, cur:window.__cr.fit&&window.__cr.fit.cur,
        scrollTop:document.getElementById('stage')&&document.getElementById('stage').scrollTop,
        tx:reader.style.transform||'', edge:reader.classList.contains('edge-back')
      };
    }""")

def main():
    ensure_pdf()
    with sync_playwright() as p:
        b=getattr(p,ENG).launch()
        ctx=b.new_context(viewport={'width':1024,'height':1366}, has_touch=True, device_scale_factor=2)
        ctx.add_init_script("window.__crNoScan=true; window.__crNoBag=true;")
        ctx.add_init_script(IPAD)
        pg=ctx.new_page()
        pg.on('pageerror', lambda e: errors.append(str(e)) if 'access control checks' not in str(e).lower() and 'cross-origin' not in str(e).lower() else None)
        pg.goto(URL); pg.wait_for_selector('html[data-ready]'); dismiss(pg)
        pg.set_default_timeout(120000)
        pg.set_input_files('#fileIn', [PDF])
        pg.wait_for_function('[...document.querySelectorAll("#libGrid .lc")].some(e=>e.dataset.title=="%s") && !document.querySelector(".toast .tb")'%TITLE, timeout=180000)
        set_width(pg, True)

        # Mid-screen horizontal drag must not exit
        open_c(pg, TITLE, page=0)
        mid=pg.evaluate(SWIPE, {'x0':400,'y0':700,'x1':820,'y1':700,'steps':16,'hold':0,'up':True})
        pg.wait_for_timeout(280)
        wmid=where(pg)
        print('MID DRAG', json.dumps({'swipe':mid,'where':wmid}), flush=True)
        ok('a horizontal drag that starts mid-screen does not exit Width mode',
           wmid.get('reader') is True and wmid.get('comic')==TITLE, wmid)

        # Vertical scroll must not exit, and should actually scroll
        before=pg.evaluate("()=>document.getElementById('stage').scrollTop")
        vert=pg.evaluate(SWIPE, {'x0':500,'y0':400,'x1':500,'y1':900,'steps':18,'hold':0,'up':True})
        # also native scroll in case pointer events don't move overflow
        pg.evaluate("()=>{ const s=document.getElementById('stage'); s.scrollTop=s.scrollTop+400; }")
        pg.wait_for_timeout(200)
        wvert=where(pg)
        print('VERT', json.dumps({'before':before,'swipe':vert,'where':wvert}), flush=True)
        ok('vertical scrolling in Width mode does not exit the reader',
           wvert.get('reader') is True and wvert.get('comic')==TITLE, wvert)

        # Left-edge short swipe cancels (does not exit)
        open_c(pg, TITLE, page=2)
        short=pg.evaluate(SWIPE, {'x0':10,'y0':720,'x1':40,'y1':720,'steps':8,'hold':40,'up':True})
        pg.wait_for_timeout(300)
        wshort=where(pg)
        print('SHORT', json.dumps({'swipe':short,'where':wshort}), flush=True)
        ok('a short left-edge swipe released early cancels and stays in the reader',
           wshort.get('reader') is True and wshort.get('comic')==TITLE and not wshort.get('edge'), wshort)

        # Mid-swipe screenshot, then complete the swipe to Home
        open_c(pg, TITLE, page=2)
        midsw=pg.evaluate(SWIPE, {'x0':8,'y0':740,'x1':260,'y1':740,'steps':14,'hold':80,'up':False})
        print('MID SWIPE', json.dumps(midsw), flush=True)
        shot=os.path.join(SH,'webkit-v96-edge-swipe.png')
        pg.screenshot(path=shot)
        ok('mid-swipe screenshot written', os.path.isfile(shot) and midsw.get('back') is True, {'shot':shot,'swipe':midsw})
        # continue the same pointer past the commit threshold, then release
        pg.evaluate("""async ()=>{
          const st=document.getElementById('stage');
          const fire=(type,x)=>{
            st.dispatchEvent(new PointerEvent(type,{bubbles:true,cancelable:true,composed:true,pointerId:1,pointerType:'touch',clientX:x,clientY:740,buttons:type==='pointerup'?0:1,isPrimary:true,view:window}));
          };
          for(let i=1;i<=10;i++){ fire('pointermove', 260+(520-260)*i/10); await new Promise(r=>requestAnimationFrame(r)); }
          fire('pointerup',520);
        }""")
        try:
            pg.wait_for_function("document.getElementById('reader').classList.contains('hidden')", timeout=4000)
        except Exception:
            pass
        pg.wait_for_timeout(250)
        whome=where(pg)
        print('HOME', json.dumps(whome), flush=True)
        ok('a left-edge swipe past the threshold exits Width mode back to the Home screen',
           whome.get('reader') is False and whome.get('home') is True and whome.get('tab')=='home'
           and not whome.get('comic'), whome)
        ok('reading position is saved on the way out',
           whome.get('savedPage')==2, whome)

        ok('no page errors', not errors, errors)
        ctx.close(); b.close()

    failed=sum(1 for x in res if not x)
    print(f'{sum(res)}/{len(res)} passed', flush=True)
    sys.exit(1 if failed else 0)

if __name__=='__main__':
    main()
