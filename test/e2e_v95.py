"""cr-v95 suite: Width mode skips a blank leading page and starts on the cover.
python3 test/e2e_v95.py [webkit]  (server on 127.0.0.1:8823)
"""
import sys, os, json, io
from playwright.sync_api import sync_playwright

URL='http://127.0.0.1:8823/'; ENG=sys.argv[1] if len(sys.argv)>1 else 'webkit'
HERE=os.path.dirname(os.path.abspath(__file__))
SH=os.path.join(HERE,'..','shots'); os.makedirs(SH,exist_ok=True)
T=os.path.join(HERE,'..','testpdfs'); os.makedirs(T,exist_ok=True)
LEAD1=os.path.join(T,'Width_Lead_01.pdf'); TITLE1='Width Lead 01'
LEAD2=os.path.join(T,'Width_Lead_02.pdf'); TITLE2='Width Lead 02'
SOLID=os.path.join(T,'Solid_Start_01.pdf'); TITLE_S='Solid Start 01'
res=[]; errors=[]
def ok(name,cond,extra=''):
    res.append(bool(cond)); print(('PASS' if cond else 'FAIL'),f'[{ENG}]',name,'' if cond else str(extra)[:1600],flush=True)

def ensure_pdfs():
    from PIL import Image, ImageDraw, ImageFont
    from reportlab.pdfgen import canvas
    from reportlab.lib.utils import ImageReader
    W,H,S=663,1024,2
    def font(sz):
        for f in ('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf','/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf'):
            if os.path.exists(f): return ImageFont.truetype(f,sz)
        return ImageFont.load_default()
    def put(c,im):
        b=io.BytesIO(); im.convert('RGB').save(b,'JPEG',quality=92); b.seek(0)
        c.setPageSize((W,H)); c.drawImage(ImageReader(b),0,0,W,H); c.showPage()
    def blank():
        # fully black page; only a small white TM & (c) 2005 MARVEL label near the bottom center
        im=Image.new('RGB',(W*S,H*S),(4,4,4)); d=ImageDraw.Draw(im)
        t='TM & \u00a9 2005 MARVEL'; f=font(11*S); tw=d.textlength(t,font=f)
        bw,bh=tw+28*S,26*S; x0=(W*S-bw)/2; y0=H*S-70*S
        d.rectangle([x0,y0,x0+bw,y0+bh],fill=(246,246,246)); d.text((x0+14*S,y0+7*S),t,fill=(10,10,10),font=f)
        return im
    def cover(title, color, label='COVER'):
        im=Image.new('RGB',(W*S,H*S),color); d=ImageDraw.Draw(im)
        d.rectangle([0,0,W*S,int(H*S*0.28)],fill=(220,40,40))
        d.text((40*S,50*S),title,fill=(255,255,255),font=font(48*S))
        d.text((40*S,int(H*S*0.48)),label,fill=(255,255,255),font=font(90*S))
        return im
    def story(n, color):
        im=Image.new('RGB',(W*S,H*S),(240,236,226)); d=ImageDraw.Draw(im)
        d.rectangle([40*S,40*S,W*S-40*S,H*S-40*S],fill=color,outline=(0,0,0),width=4*S)
        d.text((W*S/2-80*S,H*S/2-40*S),f'PAGE {n}',fill=(255,255,255),font=font(64*S))
        return im
    if not os.path.isfile(LEAD1):
        c=canvas.Canvas(LEAD1); c.setTitle(TITLE1)
        put(c,blank()); put(c,cover(TITLE1,(18,22,80))); put(c,story(3,(40,90,160))); put(c,story(4,(60,50,140)))
        c.save()
    if not os.path.isfile(LEAD2):
        c=canvas.Canvas(LEAD2); c.setTitle(TITLE2)
        put(c,blank()); put(c,cover(TITLE2,(18,60,40),'COVER 2')); put(c,story(3,(30,120,70))); put(c,story(4,(20,90,50)))
        c.save()
    if not os.path.isfile(SOLID):
        c=canvas.Canvas(SOLID); c.setTitle(TITLE_S)
        put(c,cover(TITLE_S,(20,70,140),'PAGE 1')); put(c,story(2,(80,40,40))); put(c,story(3,(40,80,40)))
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
      localStorage.setItem('cr.skipBlack', JSON.stringify(true));
      localStorage.setItem('cr.pageTurn', JSON.stringify('swipe'));
      localStorage.setItem('cr.inks', JSON.stringify(false));
    }""", on)

def open_title(pg, title):
    close_reader(pg)
    pg.click('#tabs [data-tab=library]', force=True); pg.wait_for_timeout(100)
    pg.locator(f'.lc[data-title="{title}"]').click(); pg.wait_for_selector('#reader:not(.hidden)')
    pg.wait_for_function("document.getElementById('stage')&&document.getElementById('stage').classList.contains('fitw')", timeout=30000)
    pg.wait_for_function("document.querySelector('#stage.fitw .pg:not([data-end])')", timeout=30000)
    pg.wait_for_timeout(250)

def strip_info(pg):
    return pg.evaluate("""()=>{
      const pgs=[...document.querySelectorAll('#stage.fitw .pg:not([data-end])')].map(d=>({p:+d.dataset.p, cid:d.dataset.cid, top:d.offsetTop, hasCanvas:!!d.querySelector('canvas:not(.tile)')}));
      const first=pgs[0];
      const units=window.__cr.fit&&window.__cr.fit.units&&window.__cr.fit.units();
      const comic=window.__cr.R.comic||{};
      const txt=document.getElementById('pgText')&&document.getElementById('pgText').textContent;
      return {
        title:comic.title, pageSaved:comic.page, cur:window.__cr.fit&&window.__cr.fit.cur,
        seq:window.__cr.R.seq, skip:[...(window.__cr.R.skip||[])],
        black:comic.blackPages, white:comic.whitePages,
        nPages:comic.pages, first, pages:pgs,
        unitsN:units&&units.length, chrome:txt,
        scrollTop:document.getElementById('stage').scrollTop
      };
    }""")

def main():
    ensure_pdfs()
    with sync_playwright() as p:
        b=getattr(p,ENG).launch()
        ctx=b.new_context(viewport={'width':1024,'height':1366}, has_touch=True, device_scale_factor=2)
        ctx.add_init_script("window.__crNoScan=true; window.__crNoBag=true;")
        ctx.add_init_script(IPAD)
        pg=ctx.new_page()
        pg.on('pageerror', lambda e: errors.append(str(e)) if 'access control checks' not in str(e).lower() and 'cross-origin' not in str(e).lower() else None)
        pg.goto(URL); pg.wait_for_selector('html[data-ready]'); dismiss(pg)
        pg.set_default_timeout(180000)
        pg.set_input_files('#fileIn', [LEAD1, LEAD2, SOLID])
        pg.wait_for_function("""()=>['Width Lead 01','Width Lead 02','Solid Start 01'].every(t=>[...document.querySelectorAll('#libGrid .lc')].some(e=>e.dataset.title==t)) && !document.querySelector('.toast .tb')""", timeout=180000)

        set_width(pg, True)
        open_title(pg, TITLE1)
        info=strip_info(pg)
        print('LEAD1', json.dumps(info, default=str), flush=True)
        ok('Width mode skips a blank black first page with a small copyright label',
           info.get('first') and info['first']['p']==1 and 0 not in [x['p'] for x in info.get('pages') or []]
           and 0 in (info.get('skip') or []) and (info.get('seq') or [None])[0]==1
           and info.get('cur')==1 and (info.get('scrollTop') or 0)<=(info['first'].get('top') or 0)+2,
           info)
        ok('after skipping the blank, the page counter is consistent with the visible pages (cover is 1)',
           info.get('unitsN')==3 and info.get('nPages')==4 and (info.get('chrome') or '').startswith('1')
           and '/ 3' in (info.get('chrome') or ''),
           info)
        ok('saved position is the cover (first real page), not the skipped blank',
           info.get('pageSaved')==1, info)

        shot=os.path.join(SH,'webkit-v95-width-start.png')
        pg.evaluate("()=>window.__cr.toggleUI(true)"); pg.wait_for_timeout(200)
        pg.screenshot(path=shot)
        ok('Width-mode opening-at-the-cover screenshot written', os.path.isfile(shot), shot)

        # Non-blank first page is kept
        open_title(pg, TITLE_S)
        solid=strip_info(pg)
        print('SOLID', json.dumps(solid, default=str), flush=True)
        ok('a non-blank first page is not skipped in Width mode',
           solid.get('first') and solid['first']['p']==0 and 0 not in (solid.get('skip') or [])
           and (solid.get('seq') or [None])[0]==0 and solid.get('cur')==0
           and solid.get('unitsN')==3 and solid.get('nPages')==3,
           solid)

        # Continue to next issue also skips its leading blank
        open_title(pg, TITLE1)
        pg.evaluate("""async ()=>{
          const st=document.getElementById('stage');
          for(let i=0;i<80;i++){
            const el=document.querySelector('#stage.fitw .pg.fit-end, #stage.fitw .pg[data-end="1"]');
            if(el){ st.scrollTop=Math.max(0, el.offsetTop-8); break; }
            st.scrollTop=st.scrollHeight; await new Promise(r=>setTimeout(r,60));
          }
        }""")
        pg.wait_for_selector('#fitEndNext', timeout=20000)
        pg.click('#fitEndNext')
        pg.wait_for_function("document.querySelector('#stage.fitw .fit-div')", timeout=30000)
        pg.wait_for_timeout(400)
        # scroll onto the next issue's first visible page
        nxt=pg.evaluate("""async ()=>{
          const st=document.getElementById('stage');
          const div=document.querySelector('#stage.fitw .fit-div');
          const first=div&&div.nextElementSibling;
          if(first) st.scrollTop=first.offsetTop;
          await new Promise(r=>setTimeout(r,250));
          await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)));
          const pgs=[...document.querySelectorAll('#stage.fitw .pg:not([data-end])')]
            .filter(d=>d.dataset.cid===(window.__cr.R.comic&&window.__cr.R.comic.id))
            .map(d=>+d.dataset.p);
          return {
            title:window.__cr.R.comic&&window.__cr.R.comic.title,
            cur:window.__cr.fit&&window.__cr.fit.cur,
            seq:window.__cr.R.seq, skip:[...(window.__cr.R.skip||[])],
            pages:pgs, first:pgs[0], chrome:document.getElementById('pgText')&&document.getElementById('pgText').textContent
          };
        }""")
        print('CONTINUE', json.dumps(nxt, default=str), flush=True)
        ok("Continue to #N also skips the next issue's blank leading page and starts on its cover",
           nxt.get('title')==TITLE2 and nxt.get('first')==1 and 0 not in (nxt.get('pages') or [])
           and 0 in (nxt.get('skip') or []) and nxt.get('cur')==1,
           nxt)

        ok('no page errors', not errors, errors)
        ctx.close(); b.close()

    failed=sum(1 for x in res if not x)
    print(f'{sum(res)}/{len(res)} passed', flush=True)
    sys.exit(1 if failed else 0)

if __name__=='__main__':
    main()
