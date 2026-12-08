"""cr-v100 suite: Resume button on series pages (and reading-list pages).
- resume opens the most recently read in-progress issue at its saved page (page mode and Width)
- finished last-read issue -> next issue in order, at its start
- v97 custom Edit Order is respected for "next"
- nothing read -> "Start #1"; whole series read -> hidden
python3 test/e2e_v100.py [webkit]  (server on 127.0.0.1:8823)
"""
import sys, os, json, io
from playwright.sync_api import sync_playwright

URL='http://127.0.0.1:8823/'; ENG=sys.argv[1] if len(sys.argv)>1 else 'webkit'
HERE=os.path.dirname(os.path.abspath(__file__))
SH=os.path.join(HERE,'..','shots'); os.makedirs(SH,exist_ok=True)
T=os.path.join(HERE,'..','testpdfs'); os.makedirs(T,exist_ok=True)
SERIES='Shelf Saga'
TITLES=['Shelf Saga #1','Shelf Saga #2','Shelf Saga Annual #1','Shelf Saga #3']
COLORS={'Shelf Saga #1':(170,30,40),'Shelf Saga #2':(30,70,170),'Shelf Saga Annual #1':(190,140,20),'Shelf Saga #3':(30,140,70)}
res=[]
def ok(name,cond,extra=''):
    res.append(bool(cond)); print(('PASS' if cond else 'FAIL'),f'[{ENG}]',name,'' if cond else str(extra)[:2200],flush=True)

def pdf_path(title): return os.path.join(T, title.replace('#','No')+'.pdf')
def fname(title): return title+'.pdf'

def ensure_pdfs():
    from reportlab.pdfgen import canvas
    from PIL import Image, ImageDraw, ImageFont
    from reportlab.lib.utils import ImageReader
    W,H,S=663,1024,2
    def font(sz):
        for f in ('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf','/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf'):
            if os.path.exists(f): return ImageFont.truetype(f,sz)
        return ImageFont.load_default()
    for title in TITLES:
        out=os.path.join(T, fname(title))
        if os.path.isfile(out): continue
        c=canvas.Canvas(out); c.setTitle(title)
        base=COLORS[title]
        for i in range(1,7):
            col=tuple(min(255,v+i*12) for v in base)
            im=Image.new('RGB',(W*S,H*S),col); d=ImageDraw.Draw(im)
            d.text((40*S,80*S),title,fill=(255,255,255),font=font(40*S))
            d.text((40*S,400*S),f'PAGE {i}',fill=(255,255,255),font=font(90*S))
            b=io.BytesIO(); im.save(b,'JPEG',quality=88); b.seek(0)
            c.setPageSize((W,H)); c.drawImage(ImageReader(b),0,0,W,H); c.showPage()
        c.save()

def dismiss(pg):
    pg.evaluate("window.__crSplashHide&&window.__crSplashHide(true)")
    try: pg.wait_for_function("!document.getElementById('splash')", timeout=10000)
    except Exception: pass
    pg.wait_for_timeout(80)

SET_STATE='''async (st)=>{
  // st: {title: {page, progress, lastRead}} plus optional order ids and queue
  const put=async (store,val)=>new Promise((res,rej)=>{ const r=indexedDB.open('comic-reader');
    r.onsuccess=()=>{ const d=r.result, t=d.transaction(store,'readwrite'); t.objectStore(store).put(val); t.oncomplete=()=>{d.close();res();}; t.onerror=()=>rej(t.error); };
    r.onerror=()=>rej(r.error); });
  for(const c of window.__cr.comics){ const s=st.comics[c.title]; if(!s) continue;
    c.series=st.series; c.seriesManual=true; c.page=s.page||0; c.progress=s.progress||0; c.lastRead=s.lastRead||0; await put('comics',c); }
  if(st.order){ const ids=st.order.map(t=>window.__cr.comics.find(c=>c.title===t).id); localStorage.setItem('cr.seriesOrd',JSON.stringify({[st.series]:ids})); }
  else localStorage.removeItem('cr.seriesOrd');
}'''

def set_state(pg, comics, order=None):
    pg.evaluate(SET_STATE, {'comics':comics,'series':SERIES,'order':order})
    pg.reload(); pg.wait_for_selector('html[data-ready]', timeout=30000); dismiss(pg)
    pg.wait_for_function("window.__cr && window.__cr.comics && window.__cr.comics.length>=4", timeout=30000)
    pg.wait_for_timeout(200)

def open_series(pg):
    pg.evaluate("()=>{ const b=document.querySelector('#tabs [data-tab=home]'); }")
    sp=pg.locator(f'#homeScroll .spine[data-series="{SERIES}"]')
    if not sp.is_visible():
        pg.click('#tabs [data-tab="home"]', force=True)
    sp.wait_for(state='visible', timeout=10000)
    sp.click()
    pg.wait_for_selector('#seriesHero .serbar', timeout=10000)
    pg.wait_for_timeout(150)

def btn(pg):
    return pg.evaluate('''()=>{ const b=document.getElementById('resumeBtn'); if(!b) return null;
      const r=b.getBoundingClientRect(), o=document.getElementById('ordBtn')||document.getElementById('qEditBtn'); const ro=o&&o.getBoundingClientRect();
      return {text:b.textContent.trim(), id:b.dataset.id, start:b.dataset.start||null, q:b.dataset.q||null, w:Math.round(r.width), h:Math.round(r.height),
        right:Math.round(r.right), ordLeft:ro?Math.round(ro.left):null, ordH:ro?Math.round(ro.height):null, ordW:ro?Math.round(ro.width):null,
        sameRow: ro? Math.abs((r.top+r.bottom)/2-(ro.top+ro.bottom)/2)<3 : null}; }''')

def title_of(pg, cid):
    return pg.evaluate("(id)=>{ const c=window.__cr.comics.find(x=>x.id===id); return c&&c.title; }", cid)

READER='''()=>{ const c=window.__cr.R&&window.__cr.R.comic; const fit=window.__cr.fit;
  return {open:!document.getElementById('reader').classList.contains('hidden'), title:c&&c.title, savedPage:c&&c.page,
    fitOn:!!(fit&&fit.on), fitCur:fit&&fit.cur, counter:(document.getElementById('pgText')||{}).textContent||''}; }'''

def close_reader(pg):
    pg.evaluate("()=>{ const b=document.getElementById('rBack'); if(b&&!document.getElementById('reader').classList.contains('hidden')) b.click(); }")
    pg.wait_for_timeout(300)

def set_width(pg, on):
    pg.evaluate("(on)=>{ localStorage.setItem('cr.fitWidth', JSON.stringify(!!on)); localStorage.setItem('cr.pageTurn', JSON.stringify('swipe')); }", on)

NOW=1_790_000_000_000
def run(browser, size, tag, width_mode):
    phone=size[0]<600
    ua_pad='Mozilla/5.0 (iPad; CPU OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1'
    ua_phone='Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1'
    ctx=browser.new_context(viewport={'width':size[0],'height':size[1]}, device_scale_factor=3 if phone else 2,
        is_mobile=phone, has_touch=True, user_agent=ua_phone if phone else ua_pad)
    ctx.add_init_script("window.__crNoScan=true; window.__crNoBag=true;")
    pg=ctx.new_page()
    errors=[]
    pg.on('pageerror', lambda e: None if 'access control checks' in str(e).lower() else errors.append(str(e)))
    pg.goto(URL); pg.wait_for_selector('html[data-ready]', timeout=30000); dismiss(pg)
    # fresh library
    pg.evaluate('''async ()=>{ await new Promise((res,rej)=>{ const r=indexedDB.open('comic-reader');
      r.onsuccess=()=>{ const d=r.result, names=['comics','chunks','queues'].filter(n=>d.objectStoreNames.contains(n)); const t=d.transaction(names,'readwrite');
        names.forEach(n=>t.objectStore(n).clear()); t.oncomplete=()=>{d.close();res();}; t.onerror=()=>rej(t.error); }; r.onerror=()=>rej(r.error); });
      localStorage.removeItem('cr.seriesOrd'); }''')
    pg.reload(); pg.wait_for_selector('html[data-ready]', timeout=30000); dismiss(pg)
    pg.set_input_files('#fileIn', [os.path.join(T,fname(t)) for t in TITLES])
    pg.wait_for_function("window.__cr && window.__cr.comics && window.__cr.comics.length>=4", timeout=240000)
    pg.wait_for_timeout(500)
    set_width(pg, width_mode)
    mode='Width' if width_mode else 'page'

    # 1. nothing read -> Start #1
    set_state(pg, {t:{'page':0,'progress':0,'lastRead':0} for t in TITLES})
    open_series(pg)
    b=btn(pg)
    ok(f'{tag}/{mode} nothing read yet: button says "Start #1"', b and b['text']=='Start #1' and title_of(pg,b['id'])=='Shelf Saga #1', json.dumps(b))
    ok(f'{tag}/{mode} Resume is 40px+ and same height as Edit Order, on the same row just left of it',
       b and b['h']>=40 and b['w']>=40 and b['ordH'] and abs(b['h']-b['ordH'])<=1 and b['sameRow'] and b['right']<=b['ordLeft'] and b['ordLeft']-b['right']<=16, json.dumps(b))
    pg.click('#resumeBtn')
    pg.wait_for_function("!document.getElementById('reader').classList.contains('hidden') && window.__cr.R && window.__cr.R.comic", timeout=60000)
    pg.wait_for_timeout(800)
    r=pg.evaluate(READER)
    ok(f'{tag}/{mode} Start #1 opens issue #1 at the start', r['open'] and r['title']=='Shelf Saga #1' and (r['fitCur'] if r['fitOn'] else r['savedPage']) in (0,None), json.dumps(r))
    close_reader(pg)

    # 2. in-progress #2 at page index 3 (4th page) -> Resume #2 at that page
    set_state(pg, {'Shelf Saga #1':{'page':5,'progress':1,'lastRead':NOW-5000},
                   'Shelf Saga #2':{'page':3,'progress':4/6,'lastRead':NOW},
                   'Shelf Saga Annual #1':{}, 'Shelf Saga #3':{}})
    open_series(pg)
    b=btn(pg)
    ok(f'{tag}/{mode} in-progress #2 (most recently read): button says "Resume #2"', b and b['text']=='Resume #2' and title_of(pg,b['id'])=='Shelf Saga #2', json.dumps(b))
    if tag=='ipad' and width_mode:
        pg.screenshot(path=os.path.join(SH,'webkit-v100-resume.png'), full_page=False)
        print('SHOT shots/webkit-v100-resume.png  (test covers: Shelf Saga #1/#2/Annual #1/#3; button "Resume #2" left of Edit Order)', flush=True)
    pg.click('#resumeBtn')
    pg.wait_for_function("!document.getElementById('reader').classList.contains('hidden') && window.__cr.R && window.__cr.R.comic", timeout=60000)
    pg.wait_for_timeout(1200)
    r=pg.evaluate(READER)
    cur = r['fitCur'] if r['fitOn'] else pg.evaluate("()=>{ const ps=(window.__cr.R.views[window.__cr.R.vi]||[]); return Array.isArray(ps)?ps[0]:(ps&&ps.p); }")
    ok(f'{tag}/{mode} Resume #2 opens #2 at its saved page (index 3)', r['open'] and r['title']=='Shelf Saga #2' and cur==3, json.dumps({'r':r,'cur':cur}))
    ok(f'{tag}/{mode} Resume #2 uses {mode} mode as saved', (r['fitOn'] is True) if width_mode else (r['fitOn'] is False), json.dumps(r))
    close_reader(pg)

    # 3. last-read #2 finished, automatic order (#1,#2,#3,Annual) -> next is #3 at start
    set_state(pg, {'Shelf Saga #1':{'page':5,'progress':1,'lastRead':NOW-5000},
                   'Shelf Saga #2':{'page':5,'progress':1,'lastRead':NOW},
                   'Shelf Saga Annual #1':{}, 'Shelf Saga #3':{}})
    open_series(pg)
    b=btn(pg)
    auto=pg.evaluate("()=>window.__cr.order.of('Shelf Saga').map(c=>c.title)")
    ok(f'{tag}/{mode} finished #2, automatic order {auto}: button says "Resume #3"', b and b['text']=='Resume #3' and title_of(pg,b['id'])=='Shelf Saga #3', json.dumps({'b':b,'auto':auto}))

    # 4. custom order: #1, #2, Annual, #3 -> after finished #2 next is Annual
    set_state(pg, {'Shelf Saga #1':{'page':5,'progress':1,'lastRead':NOW-5000},
                   'Shelf Saga #2':{'page':5,'progress':1,'lastRead':NOW},
                   'Shelf Saga Annual #1':{}, 'Shelf Saga #3':{}},
              order=['Shelf Saga #1','Shelf Saga #2','Shelf Saga Annual #1','Shelf Saga #3'])
    open_series(pg)
    b=btn(pg)
    cust=pg.evaluate("()=>window.__cr.order.of('Shelf Saga').map(c=>c.title)")
    ok(f'{tag}/{mode} finished #2, custom order {cust}: button says "Resume Annual #1"', b and b['text']=='Resume Annual #1' and title_of(pg,b['id'])=='Shelf Saga Annual #1', json.dumps({'b':b,'cust':cust}))
    pg.click('#resumeBtn')
    pg.wait_for_function("!document.getElementById('reader').classList.contains('hidden') && window.__cr.R && window.__cr.R.comic", timeout=60000)
    pg.wait_for_timeout(1200)
    r=pg.evaluate(READER)
    cur = r['fitCur'] if r['fitOn'] else pg.evaluate("()=>{ const ps=(window.__cr.R.views[window.__cr.R.vi]||[]); return Array.isArray(ps)?ps[0]:(ps&&ps.p); }")
    ok(f'{tag}/{mode} Resume after a finished issue opens the next custom-order issue (Annual) at its start', r['open'] and r['title']=='Shelf Saga Annual #1' and cur in (0,None), json.dumps({'r':r,'cur':cur}))
    close_reader(pg)

    # 5. everything read -> hidden
    set_state(pg, {t:{'page':5,'progress':1,'lastRead':NOW-i*1000} for i,t in enumerate(TITLES)})
    open_series(pg)
    b=btn(pg)
    ok(f'{tag}/{mode} series fully read: Resume hidden', b is None, json.dumps(b))

    # 6. reading-list page (custom list order #3, #1) — trivial support
    if tag=='ipad' and not width_mode:
        pg.evaluate('''async ()=>{ const ids=['Shelf Saga #3','Shelf Saga #1'].map(t=>window.__cr.comics.find(c=>c.title===t).id);
          const q={id:'q-saga',name:'Saga List',items:ids,created:Date.now(),updated:Date.now()};
          await new Promise((res,rej)=>{ const r=indexedDB.open('comic-reader'); r.onsuccess=()=>{ const d=r.result, t=d.transaction('queues','readwrite'); t.objectStore('queues').put(q); t.oncomplete=()=>{d.close();res();}; t.onerror=()=>rej(t.error); }; }); }''')
        set_state(pg, {t:{'page':5,'progress':1,'lastRead':NOW} if t=='Shelf Saga #3' else {} for t in TITLES})
        pg.evaluate("()=>{ const s=document.querySelector('#homeScroll .spine[data-kind=queue]'); if(s) s.click(); }")
        pg.wait_for_selector('#seriesHero .serbar', timeout=10000); pg.wait_for_timeout(200)
        b=btn(pg)
        ok(f'{tag} reading-list page: finished #3 -> next in list order is #1 ("Resume #1")', b and b['text']=='Resume #1' and b['q']=='q-saga' and title_of(pg,b['id'])=='Shelf Saga #1', json.dumps(b))

    ok(f'{tag}/{mode} no page errors', not errors, json.dumps(errors[:5]))
    ctx.close()

def main():
    ensure_pdfs()
    with sync_playwright() as p:
        b=getattr(p, ENG).launch()
        try:
            run(b, (1024,1366), 'ipad', width_mode=False)
            run(b, (1024,1366), 'ipad', width_mode=True)
            run(b, (390,844), 'iphone', width_mode=False)
        finally:
            b.close()
    failed=sum(1 for x in res if not x)
    print(f'\n{len(res)-failed}/{len(res)} passed', flush=True)
    if failed: sys.exit(1)

if __name__=='__main__':
    main()
