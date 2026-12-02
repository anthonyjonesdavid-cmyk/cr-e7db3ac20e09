"""cr-v91 suite: Home shelf icons are one vertical column on the left; spines use the right; no right-side icons.
python3 test/e2e_v91.py [webkit]  (server on 127.0.0.1:8823)
"""
import sys, os, json
from playwright.sync_api import sync_playwright

URL='http://127.0.0.1:8823/'; ENG=sys.argv[1] if len(sys.argv)>1 else 'webkit'
HERE=os.path.dirname(os.path.abspath(__file__))
SH=os.path.join(HERE,'..','shots'); os.makedirs(SH,exist_ok=True)
# v90 carousel heights — v91 must not shrink them
V90={'ipad-port':{'cf':753,'hero':763},'ipad-land':{'cf':542,'hero':552},
     'split':{'cf':447,'hero':457},'iphone':{'cf':366,'hero':376}}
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
      const rec={id:'v91-'+i, title:s+' #'+k, series:s, cover:buf, pages:22, added:Date.now()-i*1000, aspect:0.66, coverV:1, page:0,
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
  const hits=(a,b)=>!!(a&&b && a.b>b.t+1 && a.t<b.b-1 && a.r>b.l+1 && a.l<b.r-1);
  const ids=['settingsBtn','tabs-home','tabs-library','tabs-timeline','tabs-recent','cfShuffle','importBtn'];
  const nodes={
    settingsBtn:document.getElementById('settingsBtn'),
    'tabs-home':document.querySelector('#tabs [data-tab=home]'),
    'tabs-library':document.querySelector('#tabs [data-tab=library]'),
    'tabs-timeline':document.querySelector('#tabs [data-tab=timeline]'),
    'tabs-recent':document.querySelector('#tabs [data-tab=recent]'),
    cfShuffle:document.getElementById('cfShuffle'),
    importBtn:document.getElementById('importBtn')
  };
  const icons=ids.map(k=>{
    const el=nodes[k], b=box(el), cs=el&&getComputedStyle(el);
    return {id:k, box:b, w:b&&b.w, h:b&&b.h, vis:!!(el&&cs&&cs.visibility!=='hidden'&&cs.display!=='none'&&b&&b.w>2),
      on:el&&el.classList.contains('on')};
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
  const shufOn=nodes.cfShuffle&&nodes.cfShuffle.classList.contains('on');
  const orderNow=window.__cr&&window.__cr.carousel?window.__cr.carousel.order():null;
  return {
    icons, sameX, incY, onRight, onLeft, minTap, overlap, nOverlap:overlap.length,
    nVis:visI.length,
    onShelf:!!(sh&&bar&&sh.contains(bar)),
    barParent:bar&&bar.parentElement&&(bar.parentElement.id||bar.parentElement.className),
    hero:box(hero), cf:box(cf), shelf:box(sh),
    cw:cf&&getComputedStyle(cf).getPropertyValue('--cw').trim(),
    spines:visibleSpines.length, covers:document.querySelectorAll('#cf .cf-item img').length,
    shufOn, orderNow,
    beforePlus:nodes.importBtn&&nodes.importBtn.previousElementSibling===nodes.cfShuffle,
    homeOn:document.querySelector('#tabs [data-tab=home]')&&document.querySelector('#tabs [data-tab=home]').classList.contains('on'),
    vw:innerWidth, vh:innerHeight
  };
}'''

def check_home(pg, name, shot=None):
    pg.evaluate("window.__crLayoutHome&&window.__crLayoutHome()")
    pg.wait_for_timeout(200)
    info=pg.evaluate(INFO)
    print('HOME', name, json.dumps({k:info[k] for k in info if k!='icons'}, default=str), flush=True)
    print('ICONS', name, json.dumps(info['icons']), flush=True)
    # v92: Home and + left the Home column (import is in Settings). The remaining icons stay in one left-hand column.
    ok(f'{name}: Home shelf icons are a left-hand vertical column (same x, increasing y)',
       info['nVis']>=5 and info['sameX'] and info['incY'] and info['onLeft'] and not info['onRight']
       and info['onShelf'] and info['minTap']>=36,
       {k:info[k] for k in ('nVis','sameX','incY','onLeft','onRight','onShelf','minTap','icons')})
    ok(f'{name}: no icons on the right side of the shelf',
       not info['onRight'] and info['onLeft'] and info['icons'][-1]['box'] and info['icons'][-1]['box']['r']<info['vw']*0.45,
       info['icons'][-1])
    ok(f'{name}: spines do not overlap the buttons and still render',
       info['nOverlap']==0 and info['spines']>=1 and info['covers']>0, {'overlap':info['overlap'],'spines':info['spines']})
    base=V90[name]
    cf_h=info['cf']['h'] if info['cf'] else 0
    hero_h=info['hero']['h'] if info['hero'] else 0
    ok(f'{name}: carousel is not smaller than v90 (cf {cf_h} >= {base["cf"]-2}, hero {hero_h} >= {base["hero"]-2})',
       cf_h>=base['cf']-2 and hero_h>=base['hero']-2, {'cf':cf_h,'hero':hero_h,'base':base,'cw':info['cw']})
    if shot:
        pg.screenshot(path=shot, full_page=False)
        print('SHOT', shot, flush=True)
    return info

def switch_ok(pg, tab, vis_id):
    pg.click(f'#tabs [data-tab={tab}]')
    pg.wait_for_timeout(200)
    st=pg.evaluate("""(tab)=>{
      const btns=[...document.querySelectorAll('#tabs button')].map(b=>({tab:b.dataset.tab,on:b.classList.contains('on'),sel:b.getAttribute('aria-selected')==='true'}));
      const vis={home:!document.getElementById('home').classList.contains('hidden'),
        library:!document.getElementById('library').classList.contains('hidden'),
        timeline:!document.getElementById('timeline').classList.contains('hidden'),
        recent:!document.getElementById('recent').classList.contains('hidden')};
      return {btns,vis};
    }""", tab)
    ok(f'Switch to {tab}: view is showing and only that tab is active',
       st['vis'][vis_id] and sum(1 for v in st['vis'].values() if v)==1
       and all((b['on'] and b['sel'])==(b['tab']==tab) for b in st['btns']), st)
    return st

with sync_playwright() as p:
    b=getattr(p,ENG).launch()

    ctx=b.new_context(viewport={'width':1024,'height':1366}, has_touch=True, device_scale_factor=2)
    ctx.add_init_script("window.__crNoScan=true; window.__crNoBag=true;")
    pg=ctx.new_page()
    pg.on('pageerror', lambda e: errors.append(str(e)) if 'access control checks' not in str(e).lower() and 'cross-origin' not in str(e).lower() else None)
    boot(pg)
    info=check_home(pg, 'ipad-port', os.path.join(SH,'webkit-v91-home.png'))

    # shuffle still works
    before=pg.evaluate("()=>({order:window.__cr.carousel.order(), on:document.getElementById('cfShuffle').classList.contains('on')})")
    pg.click('#cfShuffle'); pg.wait_for_timeout(350)
    after=pg.evaluate("()=>({order:window.__cr.carousel.order(), on:document.getElementById('cfShuffle').classList.contains('on')})")
    ok('Shuffle toggles release order and the button highlight',
       before['order']=='chrono' and not before['on'] and after['order']=='shuffle' and after['on'], {'before':before,'after':after})
    pg.click('#cfShuffle'); pg.wait_for_timeout(250)

    # import input stays wired (the + control itself may be hidden; Add Comics lives in Settings as of v92)
    plus=pg.evaluate("()=>!!document.getElementById('fileIn')")
    ok('Import file input is still present', plus)

    switch_ok(pg,'library','library')
    # other screens keep a compact horizontal row
    librow=pg.evaluate("""()=>{
      const tabs=[...document.querySelectorAll('#tabs button')].map(b=>b.getBoundingClientRect());
      const ys=tabs.map(t=>Math.round(t.y)), xs=tabs.map(t=>Math.round(t.x));
      const horiz=(Math.max(...ys)-Math.min(...ys))<=4 && (Math.max(...xs)-Math.min(...xs))>40;
      const bar=document.querySelector('.topbar').getBoundingClientRect();
      return {horiz, barH:Math.round(bar.height), n:tabs.length, ys, xs};
    }""")
    print('LIBROW', json.dumps(librow), flush=True)
    ok('Library keeps the compact horizontal icon row',
       librow['horiz'] and librow['n']==4 and librow['barH']<=56, librow)
    switch_ok(pg,'timeline','timeline')
    switch_ok(pg,'recent','recent')
    switch_ok(pg,'home','home')
    again=pg.evaluate(INFO)
    ok('Returning to Home restores the left-hand vertical column',
       again['nVis']>=5 and again['sameX'] and again['incY'] and again['onLeft'] and not again['onRight'] and again['onShelf'],
       {k:again[k] for k in ('nVis','sameX','incY','onLeft','onRight','onShelf')})
    ctx.close()

    for name,w,h,dpr in [('ipad-land',1366,1024,2),('split',768,1024,2),('iphone',390,844,3)]:
        ctx=b.new_context(viewport={'width':w,'height':h}, has_touch=True, device_scale_factor=dpr)
        ctx.add_init_script("window.__crNoScan=true; window.__crNoBag=true;")
        pg=ctx.new_page()
        pg.on('pageerror', lambda e: errors.append(str(e)) if 'access control checks' not in str(e).lower() and 'cross-origin' not in str(e).lower() else None)
        boot(pg)
        check_home(pg, name, os.path.join(SH, f'webkit-v91-home-{name}.png'))
        switch_ok(pg,'library','library')
        switch_ok(pg,'home','home')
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
