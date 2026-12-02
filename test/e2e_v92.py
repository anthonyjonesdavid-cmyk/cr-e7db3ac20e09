"""cr-v92 suite: no Home icon or + on the Home column; Add Comics in Settings; Home icon on other screens.
python3 test/e2e_v92.py [webkit]  (server on 127.0.0.1:8823)
"""
import sys, os, json
from playwright.sync_api import sync_playwright

URL='http://127.0.0.1:8823/'; ENG=sys.argv[1] if len(sys.argv)>1 else 'webkit'
HERE=os.path.dirname(os.path.abspath(__file__))
SH=os.path.join(HERE,'..','shots'); os.makedirs(SH,exist_ok=True)
res=[]; errors=[]
def ok(name,cond,extra=''):
    res.append(bool(cond)); print(('PASS' if cond else 'FAIL'),f'[{ENG}]',name,'' if cond else str(extra)[:2200],flush=True)

SEED='''async ()=>{
  const make=(label,r,g,b)=>{
    const c=document.createElement('canvas'); c.width=160; c.height=240;
    const x=c.getContext('2d'); x.fillStyle=`rgb(${r},${g},${b})`; x.fillRect(0,0,160,240);
    x.fillStyle='#fff'; x.font='bold 22px sans-serif'; x.textAlign='center';
    x.fillText(String(label),80,130);
    return new Promise(res=>c.toBlob(b=>b.arrayBuffer().then(res),'image/jpeg',.8));
  };
  const series=['X-Factor','Uncanny X-Men','Avengers','Daredevil','Thor','Fantastic Four'];
  const comics=[], thumbs=[];
  let i=0;
  for(const s of series){
    for(let k=1;k<=10;k++,i++){
      const buf=await make(s.split(' ')[0]+' '+k, (i*37)%200+20, (i*53)%200+20, (i*19)%200+20);
      const rec={id:'v92-'+i, title:s+' #'+k, series:s, cover:buf, pages:22, added:Date.now()-i*1000, aspect:0.66, coverV:1, page:0,
        progress:k==1?0.4:0, lastRead:k==1?Date.now()-i*500:0};
      comics.push(rec); thumbs.push({id:rec.id, series:rec.series, title:rec.title, buf});
    }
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
    r.onsuccess=()=>{ const d=r.result, t=d.transaction('comics','readwrite'); const s=t.objectStore('comics');
      s.clear(); comics.forEach(c=>s.put(c)); t.oncomplete=()=>{d.close();res();}; t.onerror=()=>rej(t.error); };
    r.onerror=()=>rej(r.error);
  });
  return comics.length;
}'''

def skip_splash(pg):
    pg.evaluate("window.__crSplashHide&&window.__crSplashHide(true)")
    pg.wait_for_function("!document.getElementById('splash')", timeout=15000)

def boot(pg):
    pg.goto(URL); pg.wait_for_selector('html[data-ready]', timeout=30000)
    skip_splash(pg)
    pg.evaluate(SEED)
    pg.reload(); pg.wait_for_selector('html[data-ready]', timeout=30000)
    skip_splash(pg)
    pg.wait_for_function("window.__cr && window.__cr.comics && window.__cr.comics.length>=40", timeout=30000)
    pg.wait_for_timeout(250)
    pg.evaluate("window.__crLayoutHome&&window.__crLayoutHome()")
    pg.wait_for_timeout(200)

INFO='''()=>{
  const box=el=>{ if(!el) return null; const b=el.getBoundingClientRect(); return {t:Math.round(b.top),b:Math.round(b.bottom),l:Math.round(b.left),r:Math.round(b.right),w:Math.round(b.width),h:Math.round(b.height),x:Math.round(b.x),y:Math.round(b.y)}; };
  const vis=el=>{ if(!el) return false; const cs=getComputedStyle(el), b=el.getBoundingClientRect();
    return cs.visibility!=='hidden' && cs.display!=='none' && b.width>2 && b.height>2; };
  const hits=(a,b)=>!!(a&&b && a.b>b.t+1 && a.t<b.b-1 && a.r>b.l+1 && a.l<b.r-1);
  const ids=['settingsBtn','tabs-home','tabs-library','tabs-timeline','tabs-recent','cfShuffle','importBtn'];
  const nodes={
    settingsBtn:document.getElementById('settingsBtn'),
    'tabs-home':document.querySelector('#tabs [data-tab=home]'),
    'tabs-library':document.querySelector('#tabs [data-tab=library]'),
    'tabs-timeline':document.querySelector('#tabs [data-tab=timeline]'),
    'tabs-recent':document.querySelector('#tabs [data-tab=recent]'),
    cfShuffle:document.getElementById('cfShuffle'),
    importBtn:document.getElementById('importBtn'),
    selBtn:document.getElementById('selBtn')
  };
  const icons=ids.map(k=>{
    const el=nodes[k], b=box(el);
    return {id:k, box:b, w:b&&b.w, h:b&&b.h, vis:vis(el), on:el&&el.classList.contains('on')};
  });
  const sh=document.querySelector('#homeScroll .volshelf');
  const bar=document.querySelector('.topbar');
  const cf=document.getElementById('cf');
  const hero=document.querySelector('#homeScroll .hero');
  const spines=[...document.querySelectorAll('#homeScroll .spine:not(.sp-tools)')].map(box).filter(Boolean);
  const visibleSpines=spines.filter(s=>s.r>0 && s.l<innerWidth && s.b>0 && s.t<innerHeight);
  const overlap=[];
  for(const ic of icons){
    if(!ic.vis||!ic.box) continue;
    for(let i=0;i<visibleSpines.length;i++){
      if(hits(ic.box, visibleSpines[i])) overlap.push({icon:ic.id, spine:i, ic:ic.box, sp:visibleSpines[i]});
    }
  }
  const visI=icons.filter(ic=>ic.vis&&ic.box);
  const xs=visI.map(ic=>ic.box.x), ys=visI.map(ic=>ic.box.y);
  const sameX=xs.length>=5 && (Math.max(...xs)-Math.min(...xs))<=4;
  let incY=ys.length>=5; for(let i=0;i<ys.length-1;i++) if(!(ys[i]<ys[i+1])) incY=false;
  const mid=innerWidth/2;
  const onRight=visI.some(ic=>ic.box.l>mid);
  const onLeft=visI.every(ic=>ic.box.r<mid);
  const minTap=visI.length?Math.min(...visI.map(ic=>Math.min(ic.w,ic.h))):0;
  const order=visI.map(ic=>ic.id);
  return {
    icons, order, sameX, incY, onRight, onLeft, minTap, overlap, nOverlap:overlap.length,
    nVis:visI.length,
    onShelf:!!(sh&&bar&&sh.contains(bar)),
    hero:box(hero), cf:box(cf), shelf:box(sh),
    spines:visibleSpines.length, covers:document.querySelectorAll('#cf .cf-item img').length,
    homeVis:vis(nodes['tabs-home']), plusVis:vis(nodes.importBtn), selVis:vis(nodes.selBtn),
    fileIn:!!document.getElementById('fileIn'),
    vw:innerWidth, vh:innerHeight
  };
}'''

def check_home(pg, name, shot=None):
    pg.evaluate("window.__crLayoutHome&&window.__crLayoutHome()")
    pg.wait_for_timeout(200)
    info=pg.evaluate(INFO)
    print('HOME', name, json.dumps({k:info[k] for k in info if k!='icons'}, default=str), flush=True)
    print('ICONS', name, json.dumps(info['icons']), flush=True)
    ok(f'{name}: no Home icon and no + on the Home column',
       (not info['homeVis']) and (not info['plusVis']) and 'tabs-home' not in info['order'] and 'importBtn' not in info['order'],
       {k:info[k] for k in ('homeVis','plusVis','order','icons')})
    ok(f'{name}: column is gear, Library, Timeline, Recently Added, Shuffle (left, same x, increasing y)',
       info['order']==['settingsBtn','tabs-library','tabs-timeline','tabs-recent','cfShuffle']
       and info['nVis']==5 and info['sameX'] and info['incY'] and info['onLeft'] and not info['onRight']
       and info['onShelf'] and info['minTap']>=36,
       {k:info[k] for k in ('order','nVis','sameX','incY','onLeft','onRight','onShelf','minTap')})
    ok(f'{name}: spines do not overlap the buttons and still render',
       info['nOverlap']==0 and info['spines']>=1 and info['covers']>0, {'overlap':info['overlap'],'spines':info['spines']})
    if shot:
        pg.screenshot(path=shot, full_page=False)
        print('SHOT', shot, flush=True)
    return info

def screen_chrome(pg, where):
    return pg.evaluate("""()=>{
      const vis=el=>{ if(!el) return false; const cs=getComputedStyle(el), b=el.getBoundingClientRect();
        return cs.visibility!=='hidden' && cs.display!=='none' && b.width>2 && b.height>2; };
      const home=document.querySelector('#tabs [data-tab=home]');
      const plus=document.getElementById('importBtn');
      const sel=document.getElementById('selBtn');
      return {homeVis:vis(home), plusVis:vis(plus), selVis:vis(sel),
        homeOn:home&&home.classList.contains('on'),
        libOn:document.querySelector('#tabs [data-tab=library]')?.classList.contains('on')};
    }""")

def switch_ok(pg, tab, vis_id):
    # Home tab is hidden on Home; from other screens it is visible.
    pg.click(f'#tabs [data-tab={tab}]', force=True)
    pg.wait_for_timeout(200)
    st=pg.evaluate("""(tab)=>{
      const visEl=el=>{ if(!el) return false; const cs=getComputedStyle(el), b=el.getBoundingClientRect();
        return cs.visibility!=='hidden' && cs.display!=='none' && b.width>2 && b.height>2; };
      const btns=[...document.querySelectorAll('#tabs button')].map(b=>({tab:b.dataset.tab,on:b.classList.contains('on'),sel:b.getAttribute('aria-selected')==='true',vis:visEl(b)}));
      const vis={home:!document.getElementById('home').classList.contains('hidden'),
        library:!document.getElementById('library').classList.contains('hidden'),
        timeline:!document.getElementById('timeline').classList.contains('hidden'),
        recent:!document.getElementById('recent').classList.contains('hidden')};
      return {btns,vis,plusVis:visEl(document.getElementById('importBtn')),
        homeVis:visEl(document.querySelector('#tabs [data-tab=home]')),
        selVis:visEl(document.getElementById('selBtn'))};
    }""", tab)
    print('TAB', tab, json.dumps(st), flush=True)
    ok(f'Switch to {tab}: view is showing and only that tab is active',
       st['vis'][vis_id] and sum(1 for v in st['vis'].values() if v)==1
       and all((b['on'] and b['sel'])==(b['tab']==tab) for b in st['btns']), st)
    if tab!='home':
        ok(f'{tab}: Home icon is visible so you can get back, and + is not in the top row',
           st['homeVis'] and not st['plusVis'], st)
    return st

def check_settings_add(pg, shot=None):
    pg.click('#settingsBtn')
    pg.wait_for_selector('#sAddComics, .mwrap', timeout=8000)
    pg.wait_for_timeout(150)
    info=pg.evaluate("""()=>{
      const btn=document.getElementById('sAddComics');
      const modal=document.querySelector('.mwrap .modal, .mwrap');
      const r=btn&&btn.getBoundingClientRect(), mr=modal&&modal.getBoundingClientRect();
      const label=(btn&&(btn.textContent||'').replace(/\\s+/g,' ').trim())||'';
      const nearTop=!!(btn&&modal&&(r.top-mr.top)<=120);
      return {has:!!btn, label, nearTop, t:r&&Math.round(r.top), mt:mr&&Math.round(mr.top), w:r&&Math.round(r.width), h:r&&Math.round(r.height)};
    }""")
    print('SETTINGS', json.dumps(info), flush=True)
    ok('Settings has a visible Add Comics button near the top',
       info['has'] and info['label']=='Add Comics' and info['nearTop'] and (info['w'] or 0)>=80 and (info['h'] or 0)>=36, info)
    if shot:
        pg.screenshot(path=shot, full_page=False)
        print('SHOT', shot, flush=True)
    pg.click('#sAddComics')
    pg.wait_for_selector('.menu.imp, .menu', timeout=5000)
    pg.wait_for_timeout(120)
    menu=pg.evaluate("""()=>{
      const m=document.querySelector('.menu.imp')||document.querySelector('.menu');
      const items=m?[...m.querySelectorAll('button')].map(b=>(b.textContent||'').replace(/\\s+/g,' ').trim()):[];
      const ids={miDrive:!!document.getElementById('miDrive'), miFolder:!!document.getElementById('miFolder'), miFiles:!!document.getElementById('miFiles')};
      const settingsOpen=!!document.querySelector('.mwrap');
      return {open:!!m, items, ids, settingsOpen, fileIn:!!document.getElementById('fileIn')};
    }""")
    print('IMPORTMENU', json.dumps(menu), flush=True)
    ok('Add Comics opens the same import menu (Drive, entire folder, Files)',
       menu['open'] and menu['ids']['miDrive'] and menu['ids']['miFolder'] and menu['ids']['miFiles']
       and menu['fileIn']
       and any('Google Drive' in x for x in menu['items'])
       and any('Folder' in x for x in menu['items'])
       and any('Files' in x for x in menu['items']), menu)
    # dismiss the menu
    pg.keyboard.press('Escape')
    pg.evaluate("document.querySelector('.menu')?.remove()")
    pg.wait_for_timeout(80)

with sync_playwright() as p:
    b=getattr(p,ENG).launch()

    ctx=b.new_context(viewport={'width':1024,'height':1366}, has_touch=True, device_scale_factor=2)
    ctx.add_init_script("window.__crNoScan=true; window.__crNoBag=true;")
    pg=ctx.new_page()
    pg.on('pageerror', lambda e: errors.append(str(e)) if 'access control checks' not in str(e).lower() and 'cross-origin' not in str(e).lower() else None)
    boot(pg)
    check_home(pg, 'ipad-port', os.path.join(SH,'webkit-v92-home.png'))

    before=pg.evaluate("()=>({order:window.__cr.carousel.order(), on:document.getElementById('cfShuffle').classList.contains('on')})")
    pg.click('#cfShuffle'); pg.wait_for_timeout(350)
    after=pg.evaluate("()=>({order:window.__cr.carousel.order(), on:document.getElementById('cfShuffle').classList.contains('on')})")
    ok('Shuffle still toggles release order and the button highlight',
       before['order']=='chrono' and not before['on'] and after['order']=='shuffle' and after['on'], {'before':before,'after':after})
    pg.click('#cfShuffle'); pg.wait_for_timeout(250)

    check_settings_add(pg, os.path.join(SH,'webkit-v92-settings.png'))

    st=switch_ok(pg,'library','library')
    ok("Library keeps the Select button and does not show +",
       st['selVis'] and not st['plusVis'], st)
    switch_ok(pg,'timeline','timeline')
    switch_ok(pg,'recent','recent')

    # series page also keeps a Home icon
    pg.evaluate("()=>{ if(window.__cr&&window.__cr.qs&&window.__cr.qs.seeAll) window.__cr.qs.seeAll('series','X-Factor'); }")
    pg.wait_for_timeout(400)
    series=pg.evaluate("""()=>{
      const vis=el=>{ if(!el) return false; const cs=getComputedStyle(el), b=el.getBoundingClientRect();
        return cs.visibility!=='hidden' && cs.display!=='none' && b.width>2 && b.height>2; };
      return {homeVis:vis(document.querySelector('#tabs [data-tab=home]')),
        plusVis:vis(document.getElementById('importBtn')),
        covers:document.querySelectorAll('#libGrid .lc, .shero, #seriesGrid .lc').length,
        scope:!!document.querySelector('.shero, #libBack:not(.hidden), #shelf.scoped')};
    }""")
    print('SERIES', json.dumps(series), flush=True)
    ok('Series page keeps a Home icon and does not show +',
       series['homeVis'] and not series['plusVis'], series)

    # back home via the Home icon
    switch_ok(pg,'home','home')
    again=pg.evaluate(INFO)
    ok('Returning to Home hides the Home icon again and keeps the five-icon column',
       (not again['homeVis']) and (not again['plusVis']) and again['nVis']==5 and again['sameX'] and again['incY'] and again['onShelf'],
       {k:again[k] for k in ('homeVis','plusVis','nVis','sameX','incY','onShelf','order')})
    ctx.close()

    for name,w,h,dpr in [('ipad-land',1366,1024,2),('split',768,1024,2),('iphone',390,844,3)]:
        ctx=b.new_context(viewport={'width':w,'height':h}, has_touch=True, device_scale_factor=dpr)
        ctx.add_init_script("window.__crNoScan=true; window.__crNoBag=true;")
        pg=ctx.new_page()
        pg.on('pageerror', lambda e: errors.append(str(e)) if 'access control checks' not in str(e).lower() and 'cross-origin' not in str(e).lower() else None)
        boot(pg)
        check_home(pg, name, os.path.join(SH, f'webkit-v92-home-{name}.png'))
        switch_ok(pg,'library','library')
        switch_ok(pg,'home','home')
        check_settings_add(pg)
        ctx.close()

    # empty library still offers Add Comics
    ctx=b.new_context(viewport={'width':1024,'height':1366}, has_touch=True, device_scale_factor=2)
    ctx.add_init_script("window.__crNoScan=true; window.__crNoBag=true;")
    pg=ctx.new_page()
    pg.on('pageerror', lambda e: errors.append(str(e)) if 'access control checks' not in str(e).lower() and 'cross-origin' not in str(e).lower() else None)
    pg.goto(URL); pg.wait_for_selector('html[data-ready]', timeout=30000)
    skip_splash(pg)
    pg.wait_for_timeout(300)
    empty=pg.evaluate("""()=>{
      const b=document.getElementById('emptyAdd')||document.querySelector('.empty [data-act=add], .empty .pillbtn');
      const cs=b&&getComputedStyle(b), r=b&&b.getBoundingClientRect();
      const vis=!!(b&&cs&&cs.display!=='none'&&cs.visibility!=='hidden'&&r.width>2);
      return {has:!!b, vis, label:b&&(b.textContent||'').replace(/\\s+/g,' ').trim(), n:window.__cr&&window.__cr.comics?window.__cr.comics.length:-1};
    }""")
    print('EMPTY', json.dumps(empty), flush=True)
    ok('Empty library offers an Add Comics button',
       empty['has'] and empty['vis'] and empty['label']=='Add Comics' and empty['n']==0, empty)
    if empty['has']:
        pg.click('#emptyAdd, .empty [data-act=add]')
        pg.wait_for_selector('.menu.imp, .menu', timeout=5000)
        menu=pg.evaluate("""()=>{
          const m=document.querySelector('.menu.imp')||document.querySelector('.menu');
          const ids={miDrive:!!document.getElementById('miDrive'), miFolder:!!document.getElementById('miFolder'), miFiles:!!document.getElementById('miFiles')};
          return {open:!!m, ids};
        }""")
        ok('Empty-state Add Comics opens the same import menu',
           menu['open'] and menu['ids']['miDrive'] and menu['ids']['miFolder'] and menu['ids']['miFiles'], menu)
        pg.evaluate("document.querySelector('.menu')?.remove()")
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
