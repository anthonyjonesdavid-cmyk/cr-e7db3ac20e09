"""cr-v97 suite: custom series issue order persists and drives next-issue; Reset restores auto;
reading-list spines open the list and vanish when it is deleted.
python3 test/e2e_v97.py [webkit]  (server on 127.0.0.1:8823)
"""
import sys, os, json
from playwright.sync_api import sync_playwright

URL='http://127.0.0.1:8823/'; ENG=sys.argv[1] if len(sys.argv)>1 else 'webkit'
HERE=os.path.dirname(os.path.abspath(__file__))
SH=os.path.join(HERE,'..','shots'); os.makedirs(SH,exist_ok=True)
res=[]
def ok(name,cond,extra=''):
    res.append(bool(cond)); print(('PASS' if cond else 'FAIL'),f'[{ENG}]',name,'' if cond else str(extra)[:2200],flush=True)

SEED=r'''async ()=>{
  const make=(label,r,g,b)=>{
    const c=document.createElement('canvas'); c.width=160; c.height=240;
    const x=c.getContext('2d'); x.fillStyle=`rgb(${r},${g},${b})`; x.fillRect(0,0,160,240);
    x.fillStyle='#fff'; x.font='bold 20px sans-serif'; x.textAlign='center';
    x.fillText(String(label),80,130);
    return new Promise(res=>c.toBlob(b=>b.arrayBuffer().then(res),'image/jpeg',.85));
  };
  const recs=[
    {id:'v97-x1', title:'X-Men #1', series:'X-Men', rgb:[180,30,30], label:'XM 1'},
    {id:'v97-xa', title:'X-Men Annual #1', series:'X-Men', rgb:[30,80,180], label:'ANN 1'},
    {id:'v97-x2', title:'X-Men #2', series:'X-Men', rgb:[180,120,20], label:'XM 2'},
    {id:'v97-x3', title:'X-Men #3', series:'X-Men', rgb:[20,140,70], label:'XM 3'},
    {id:'v97-nf', title:'Nightfall 01', series:'Nightfall', rgb:[200,20,40], label:'NF 1'},
    {id:'v97-it', title:'Iron Tide 01', series:'Iron Tide', rgb:[40,40,48], label:'IT 1'},
    {id:'v97-300', title:'300 #1', series:'300', rgb:[90,70,40], label:'300'}
  ];
  const comics=[], thumbs=[];
  for(const r of recs){
    const buf=await make(r.label,...r.rgb);
    const rec={id:r.id, title:r.title, series:r.series, cover:buf, pages:4, added:Date.now(), aspect:0.66, coverV:1, page:0, progress:0, lastRead:0};
    comics.push(rec); thumbs.push({id:rec.id, series:rec.series, title:rec.title, buf});
  }
  await new Promise((res,rej)=>{ const r=indexedDB.open('cr-splash',1);
    r.onupgradeneeded=()=>r.result.createObjectStore('k');
    r.onsuccess=()=>{ const d=r.result, t=d.transaction('k','readwrite'); t.objectStore('k').put(thumbs,'thumbs'); t.oncomplete=()=>{d.close();res();}; t.onerror=()=>rej(t.error); };
    r.onerror=()=>rej(r.error);
  });
  await new Promise((res,rej)=>{ const r=indexedDB.open('comic-reader',3);
    r.onupgradeneeded=()=>{ const d=r.result; if(!d.objectStoreNames.contains('comics')) d.createObjectStore('comics',{keyPath:'id'});
      if(!d.objectStoreNames.contains('chunks')) d.createObjectStore('chunks',{keyPath:['id','i']});
      if(!d.objectStoreNames.contains('queues')) d.createObjectStore('queues',{keyPath:'id'});
      if(!d.objectStoreNames.contains('overrides')) d.createObjectStore('overrides',{keyPath:'k'}); };
    r.onsuccess=()=>{ const d=r.result, t=d.transaction(['comics','queues'],'readwrite');
      const s=t.objectStore('comics'); s.clear(); comics.forEach(c=>s.put(c));
      const q=t.objectStore('queues'); q.clear();
      q.put({id:'q-inferno',name:'Inferno',items:['v97-nf','v97-it'],created:Date.now()-1e6,updated:Date.now()});
      t.oncomplete=()=>{d.close();res();}; t.onerror=()=>rej(t.error); };
    r.onerror=()=>rej(r.error);
  });
  try{ localStorage.removeItem('cr.seriesOrd'); }catch(e){}
  return comics.length;
}'''

def skip_splash(pg):
    pg.evaluate("window.__crSplashHide&&window.__crSplashHide(true)")
    pg.wait_for_function("!document.getElementById('splash')", timeout=15000)

def boot(pg, reuse=False):
    if not reuse:
        pg.goto(URL)
        pg.wait_for_selector('html[data-ready]', timeout=30000)
        skip_splash(pg)
        pg.evaluate(SEED)
    pg.reload()
    pg.wait_for_selector('html[data-ready]', timeout=30000)
    skip_splash(pg)
    pg.evaluate("window.__crNoScan=true; window.__crNoBag=true")
    pg.wait_for_function("window.__cr && window.__cr.comics && window.__cr.comics.length>=7", timeout=30000)
    pg.wait_for_timeout(250)
    try: pg.evaluate("window.__crLayoutHome&&window.__crLayoutHome()")
    except Exception: pass
    pg.wait_for_timeout(150)

def go_home(pg):
    on=pg.evaluate("()=>!!document.getElementById('home') && !document.getElementById('home').classList.contains('hidden')")
    if not on:
        pg.click('#tabs [data-tab="home"]')
    pg.wait_for_selector('#home:not(.hidden) #homeScroll .volshelf', timeout=10000)
    pg.wait_for_timeout(120)

def grid_titles(pg):
    return pg.evaluate("()=>[...document.querySelectorAll('#libGrid .lc')].map(b=>b.dataset.title||b.getAttribute('aria-label'))")

def order_of(pg):
    return pg.evaluate("()=>window.__cr.order.of('X-Men').map(c=>c.title)")

def nexts(pg):
    return pg.evaluate("""()=>{
      const t=title=>__cr.comics.find(c=>c.title===title);
      const n=c=> (window.__cr.nextIssue?window.__cr.nextIssue(c):null);
      return {
        after1: (n(t('X-Men #1'))||{}).title||null,
        after2: (n(t('X-Men #2'))||{}).title||null,
        after3: (n(t('X-Men #3'))||{}).title||null,
        afterA: (n(t('X-Men Annual #1'))||{}).title||null,
        order: __cr.order.of('X-Men').map(c=>c.title)
      };
    }""")

AUTO=['X-Men #1','X-Men Annual #1','X-Men #2','X-Men #3']
CUSTOM=['X-Men #1','X-Men #2','X-Men #3','X-Men Annual #1']

def open_series(pg):
    go_home(pg)
    sp=pg.locator('#homeScroll .spine[data-series="X-Men"]')
    sp.wait_for(state='visible', timeout=10000)
    sp.click()
    pg.wait_for_selector('#ordBtn', timeout=10000)
    pg.wait_for_timeout(80)

def open_edit(pg):
    pg.click('#ordBtn')
    pg.wait_for_selector('#eoList', timeout=8000)

def list_edit_titles(pg):
    return pg.evaluate("()=>[...document.querySelectorAll('#eoList li')].map(x=>x.querySelector('b').textContent)")

def move_annual_to_end(pg):
    # auto is #1, Annual, #2, #3 — tap Annual's down arrow twice
    for _ in range(2):
        pg.evaluate("""()=>{
          const li=[...document.querySelectorAll('#eoList li')].find(x=>x.querySelector('b').textContent.includes('Annual'));
          const b=li&&li.querySelector('[data-mv="1"]'); if(b) b.click();
        }""")
        pg.wait_for_timeout(60)

def run(browser, size, tag):
    ua_pad='Mozilla/5.0 (iPad; CPU OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1'
    ua_phone='Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1'
    phone=size[0]<600
    ctx=browser.new_context(viewport={'width':size[0],'height':size[1]},
        device_scale_factor=3 if phone else 2, is_mobile=phone, has_touch=True,
        user_agent=ua_phone if phone else ua_pad)
    pg=ctx.new_page()
    boot(pg)

    # --- automatic order on the series page ---
    open_series(pg)
    gt=grid_titles(pg)
    od=order_of(pg)
    ok(f'{tag} auto grid order is #1, Annual, #2, #3', gt==AUTO, json.dumps(gt))
    ok(f'{tag} auto seriesIssues matches grid', od==AUTO, json.dumps(od))
    n0=nexts(pg)
    ok(f'{tag} auto next-issue: #1 → Annual', n0['after1']=='X-Men Annual #1', json.dumps(n0))

    # --- visible Edit Order, 40px+ target, no long-press ---
    btn=pg.locator('#ordBtn')
    box=btn.bounding_box()
    vis=btn.is_visible()
    ok(f'{tag} Edit Order button visible (no long-press)', vis and box and box['height']>=40 and box['width']>=40,
       json.dumps(box))
    open_edit(pg)
    handles=pg.evaluate("""()=>{
      const hs=[...document.querySelectorAll('#eoList .ah')];
      const ups=[...document.querySelectorAll('#eoList [data-mv="-1"]')];
      const reset=document.getElementById('eoReset');
      const box=el=>{ const b=el.getBoundingClientRect(); return {w:Math.round(b.width),h:Math.round(b.height)}; };
      return {n:hs.length, h:hs.map(box), up:ups.map(box),
        reset:reset&&{w:Math.round(reset.getBoundingClientRect().width),h:Math.round(reset.getBoundingClientRect().height),t:reset.textContent.trim()},
        titles:[...document.querySelectorAll('#eoList b')].map(x=>x.textContent)};
    }""")
    ok(f'{tag} edit screen lists all four issues with handles', handles['n']==4 and handles['titles']==AUTO, json.dumps(handles))
    ok(f'{tag} drag handles are 40px+ tap targets', all(h['w']>=40 and h['h']>=40 for h in handles['h']), json.dumps(handles['h']))
    ok(f'{tag} up/down arrows are 40px+ tap targets', all(h['w']>=40 and h['h']>=40 for h in handles['up']), json.dumps(handles['up']))
    ok(f'{tag} Reset to automatic is inside the edit screen', bool(handles['reset']) and 'automatic' in (handles['reset']['t'] or '').lower() and handles['reset']['h']>=40, json.dumps(handles['reset']))

    if tag=='ipad':
        pg.wait_for_selector('.mwrap .modal #eoList', state='visible', timeout=8000)
        pg.wait_for_timeout(300)
        pg.screenshot(path=os.path.join(SH,'webkit-v97-edit-order.png'), full_page=False)
        print('SHOT shots/webkit-v97-edit-order.png  (test covers: X-Men #1, Annual #1, #2, #3 in the Edit Order list)', flush=True)

    move_annual_to_end(pg)
    titles_now=list_edit_titles(pg)
    ok(f'{tag} arrows move Annual to the end', titles_now==CUSTOM, json.dumps(titles_now))
    pg.click('#eoDone')
    pg.wait_for_function("!document.querySelector('.mwrap')", timeout=8000)
    pg.wait_for_timeout(200)
    gt2=grid_titles(pg)
    ok(f'{tag} series page grid follows custom order', gt2==CUSTOM, json.dumps(gt2))
    n1=nexts(pg)
    ok(f'{tag} custom order drives next-issue: #1→#2, #2→#3, #3→Annual',
       n1['after1']=='X-Men #2' and n1['after2']=='X-Men #3' and n1['after3']=='X-Men Annual #1' and n1['afterA'] is None,
       json.dumps(n1))

    # --- persist across reload ---
    boot(pg, reuse=True)
    open_series(pg)
    gt3=grid_titles(pg); n2=nexts(pg)
    ok(f'{tag} custom order persists across reload', gt3==CUSTOM and n2['order']==CUSTOM, json.dumps({'grid':gt3,'next':n2}))
    ok(f'{tag} next-issue still follows saved order after reload',
       n2['after1']=='X-Men #2' and n2['after3']=='X-Men Annual #1', json.dumps(n2))

    # --- Reset restores automatic ---
    open_edit(pg)
    pg.click('#eoReset')
    pg.wait_for_timeout(80)
    rst=list_edit_titles(pg)
    ok(f'{tag} Reset immediately restores automatic in the edit screen', rst==AUTO, json.dumps(rst))
    pg.click('#eoDone')
    pg.wait_for_function("!document.querySelector('.mwrap')", timeout=8000)
    pg.wait_for_timeout(200)
    gt4=grid_titles(pg); n3=nexts(pg)
    ok(f'{tag} Reset + Done restores auto order and next-issue',
       gt4==AUTO and n3['after1']=='X-Men Annual #1' and n3['order']==AUTO, json.dumps({'grid':gt4,'next':n3}))
    boot(pg, reuse=True)
    open_series(pg)
    ok(f'{tag} automatic order stays after reload', order_of(pg)==AUTO and nexts(pg)['after1']=='X-Men Annual #1', json.dumps(nexts(pg)))

    # --- reading list spine ---
    pg.click('#libBack')
    pg.wait_for_timeout(100)
    go_home(pg)
    info=pg.evaluate("""()=>{
      const tools=document.getElementById('toolSpine');
      const vs=[...document.querySelectorAll('#homeScroll .vs-s > .spine')];
      const kinds=vs.map(s=>({kind:s.dataset.kind||(s.classList.contains('sp-q')?'queue':s.dataset.misc?'misc':'series'),
        series:s.dataset.series||'', q:s.dataset.q||'', label:(s.getAttribute('aria-label')||s.innerText||'').trim(),
        hasArt:s.classList.contains('has-art') && !!s.querySelector('.sp-art img'),
        artSrc:(s.querySelector('.sp-art img')||{}).src||''}));
      const q=kinds.filter(k=>k.kind==='queue');
      const firstQ=vs.findIndex(s=>s.dataset.kind==='queue');
      const lastSeries=Math.max(-1,...vs.map((s,i)=>(s.dataset.kind==='queue'||s.dataset.misc)?-1:i));
      const parent=tools&&tools.parentElement;
      const toolsFirst=parent&&parent.firstElementChild===tools;
      return {n:vs.length, kinds, q, firstQ, lastSeries, toolsFirst};
    }""")
    qsp=info['q']
    ok(f'{tag} list spine appears on the Home shelf', len(qsp)==1 and 'Inferno' in qsp[0]['label'], json.dumps(info))
    ok(f'{tag} list spine sits after series spines (tools spine first)',
       info['toolsFirst'] and info['firstQ']>info['lastSeries'] and info['firstQ']>=0, json.dumps(info))
    ok(f'{tag} list spine uses art from the list’s first cover', bool(qsp and qsp[0]['hasArt'] and qsp[0]['artSrc']), json.dumps(qsp))

    if tag=='ipad':
        pg.evaluate("""()=>{ const s=document.querySelector('#homeScroll .spine.sp-q'); if(s) s.scrollIntoView({inline:'center',block:'nearest'}); }""")
        pg.wait_for_timeout(200)
        pg.screenshot(path=os.path.join(SH,'webkit-v97-list-spine.png'), full_page=False)
        print('SHOT shots/webkit-v97-list-spine.png  (test covers: Inferno list spine uses Nightfall 01 art, after series spines)', flush=True)

    pg.click('#homeScroll .spine.sp-q')
    pg.wait_for_selector('#library:not(.hidden)', timeout=8000)
    head=pg.evaluate("()=>{ const h=document.querySelector('.serbar h2, .scoph h2'); return h&&h.textContent.trim(); }")
    titles=grid_titles(pg)
    ok(f'{tag} tapping the list spine opens the list', head=='Inferno' and titles and titles[0].startswith('Nightfall'), json.dumps({'head':head,'titles':titles}))

    # delete the list; spine disappears
    pg.click('#qEditBtn')
    pg.wait_for_selector('#qeDelete', timeout=8000)
    pg.click('#qeDelete')
    pg.wait_for_selector('#confirmOk', timeout=8000)
    pg.click('#confirmOk')
    pg.wait_for_function("!document.querySelector('.mwrap')", timeout=8000)
    pg.wait_for_timeout(250)
    go_home(pg)
    gone=pg.evaluate("""()=>{
      const q=[...document.querySelectorAll('#homeScroll .spine[data-kind=queue], #homeScroll .spine.sp-q')];
      return {n:q.length, labels:q.map(s=>s.getAttribute('aria-label')), tools:!!document.getElementById('toolSpine')};
    }""")
    ok(f'{tag} list spine disappears when the list is deleted', gone['n']==0 and gone['tools'], json.dumps(gone))

    ctx.close()

def main():
    with sync_playwright() as p:
        browser=getattr(p, ENG).launch()
        try:
            run(browser, (1024,1366), 'ipad')
            run(browser, (390,844), 'iphone')
        finally:
            browser.close()
    failed=sum(1 for x in res if not x)
    print(f'\n{len(res)-failed}/{len(res)} passed', flush=True)
    if failed: sys.exit(1)

if __name__=='__main__':
    main()
