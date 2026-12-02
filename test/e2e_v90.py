"""cr-v90 suite: segmented tab bar is gone; 40x40 icon tabs live on the Home shelf; carousel is taller than v89.
python3 test/e2e_v90.py [webkit]  (server on 127.0.0.1:8823)
"""
import sys, os, json
from playwright.sync_api import sync_playwright

URL='http://127.0.0.1:8823/'; ENG=sys.argv[1] if len(sys.argv)>1 else 'webkit'
HERE=os.path.dirname(os.path.abspath(__file__))
SH=os.path.join(HERE,'..','shots'); os.makedirs(SH,exist_ok=True)
# v89 baselines measured at the same viewports (cf height, hero height)
V89={'ipad-port':{'cf':713,'hero':723,'bar':53},'ipad-land':{'cf':502,'hero':512,'bar':53},
     'split':{'cf':407,'hero':417,'bar':53},'iphone':{'cf':328,'hero':338,'bar':53}}
res=[]; errors=[]
def ok(name,cond,extra=''):
    res.append(bool(cond)); print(('PASS' if cond else 'FAIL'),f'[{ENG}]',name,'' if cond else str(extra)[:2000],flush=True)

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
      const rec={id:'v90-'+i, title:s+' #'+k, series:s, cover:buf, pages:22, added:Date.now()-i*1000, aspect:0.66, coverV:1, page:0,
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
  const tabs=document.getElementById('tabs');
  const bar=document.querySelector('.topbar');
  const hero=document.querySelector('#homeScroll .hero');
  const cf=document.getElementById('cf');
  const sh=document.querySelector('#homeScroll .volshelf');
  const cr=document.getElementById('contRow');
  const hs=document.getElementById('homeScroll');
  const gear=document.getElementById('settingsBtn');
  const shuffle=document.getElementById('cfShuffle');
  const plus=document.getElementById('importBtn');
  const r=el=>{ if(!el) return null; const b=el.getBoundingClientRect(); return {t:Math.round(b.top),b:Math.round(b.bottom),l:Math.round(b.left),r:Math.round(b.right),w:Math.round(b.width),h:Math.round(b.height),x:Math.round(b.x),y:Math.round(b.y)}; };
  const btns=tabs?[...tabs.querySelectorAll('button')].map(b=>{
    const br=b.getBoundingClientRect(), cs=getComputedStyle(b);
    return {tab:b.dataset.tab, label:b.getAttribute('aria-label')||'', text:(b.textContent||'').replace(/\\s+/g,'').trim(),
      on:b.classList.contains('on'), sel:b.getAttribute('aria-selected')==='true', hasSvg:!!b.querySelector('svg'),
      w:Math.round(br.width), h:Math.round(br.height), box:r(b),
      bg:cs.backgroundColor, color:cs.color};
  }):[];
  const seg=document.querySelector('#shelf .segctl, .topbar .segctl, #tabs.segctl');
  const tabLabels=btns.map(b=>b.text);
  const onShelf=!!(sh && bar && sh.contains(bar));
  const homeOn=document.getElementById('home') && !document.getElementById('home').classList.contains('hidden');
  const vis={home:!document.getElementById('home').classList.contains('hidden'),
    library:!document.getElementById('library').classList.contains('hidden'),
    timeline:!document.getElementById('timeline').classList.contains('hidden'),
    recent:!document.getElementById('recent').classList.contains('hidden')};
  const cfr=r(cf), sr=r(shuffle), pr=r(plus), gr=r(gear), shr=r(sh);
  const overCf=(a,b)=>!!(a&&b && a.b>b.t+4 && a.t<b.b-4 && a.r>b.l+4 && a.l<b.r-4);
  // v91: the left-hand column may rise a little into the #cf box (the full-width reflection band).
  // Still fail if a tool covers the centred carousel cover itself.
  const midCover=document.querySelector('#cf .cf-item[data-slot="0"] img')||document.querySelector('#cf .cf-item img');
  const midr=r(midCover);
  const heroPad=hero?getComputedStyle(hero).paddingTop:'';
  const sat=getComputedStyle(document.documentElement).getPropertyValue('--sat').trim();
  return {
    vis, tab:window.__cr?null:null, uiTab:(()=>{ try{ return document.querySelector('#tabs button.on')?.dataset.tab; }catch(e){ return null; } })(),
    nTabs:btns.length, btns, hasSeg:!!seg, tabLabels,
    onShelf, barParent:bar&&bar.parentElement&&(bar.parentElement.id||bar.parentElement.className),
    hero:r(hero), cf:cfr, shelf:shr, cont:r(cr), bar:r(bar), hs:r(hs), hsClient:hs&&hs.clientHeight,
    cw:cf&&getComputedStyle(cf).getPropertyValue('--cw').trim(),
    gear:gr, shuffle:sr, plus:pr,
    beforePlus:plus && plus.previousElementSibling===shuffle,
    sameSize:sr&&pr && Math.abs(sr.w-pr.w)<=4 && Math.abs(sr.h-pr.h)<=4,
    overCf:overCf(sr,midr), gearOverCf:overCf(gr,midr),
    toolsOnShelf:onShelf && shr && sr && sr.t>=shr.t-8 && sr.b<=shr.b+8,
    heroPad, sat,
    vw:innerWidth, vh:innerHeight,
    covers:document.querySelectorAll('#cf .cf-item img').length,
    spines:document.querySelectorAll('#homeScroll .spine').length
  };
}'''

def check_home(pg, name, shot=None):
    if name=='ipad-port':
        # give CoverFlow a beat to apply size after dock
        pg.evaluate("window.__crLayoutHome&&window.__crLayoutHome()")
        pg.wait_for_timeout(200)
    info=pg.evaluate(INFO)
    print('HOME', name, json.dumps({k:info[k] for k in info if k not in ('btns',)}, default=str), flush=True)
    print('BTNS', name, json.dumps(info['btns']), flush=True)
    ok(f'{name}: segmented text tab bar is gone',
       not info['hasSeg'] and info['nTabs']==4 and all(b['text']=='' and b['hasSvg'] for b in info['btns']),
       info)
    labels=[b['label'] for b in info['btns']]
    ok(f'{name}: four icon tabs (Home, Library, Timeline, Recently Added), 36–40px tappable targets',
       labels==['Home','Library','Timeline','Recently Added']
       and all(36<=b['w']<=42 and 36<=b['h']<=42 for b in info['btns']),
       info['btns'])
    active=[b for b in info['btns'] if b['tab']=='home'][0]
    ok(f'{name}: Home tab is the highlighted active tab',
       active['on'] and active['sel'] and not any(b['on'] for b in info['btns'] if b['tab']!='home')
       and info['vis']['home'] and not info['vis']['library'],
       active)
    ok(f'{name}: icon tools sit on the volume shelf (not over the carousel), shuffle still next to +',
       info['onShelf'] and info['toolsOnShelf'] and info['beforePlus'] and info['sameSize']
       and not info['overCf'] and not info['gearOverCf']
       and info['gear'] and info['shuffle'] and info['plus']
       and info['spines']>=1 and info['covers']>0,
       {k:info[k] for k in ('onShelf','toolsOnShelf','beforePlus','sameSize','overCf','gearOverCf','barParent','gear','shuffle','plus','shelf')})
    base=V89[name]
    cf_h=info['cf']['h'] if info['cf'] else 0
    hero_h=info['hero']['h'] if info['hero'] else 0
    ok(f'{name}: carousel is taller than in v89 (cf {cf_h} > {base["cf"]}, hero {hero_h} > {base["hero"]})',
       cf_h>base['cf'] and hero_h>base['hero'],
       {'cf':cf_h,'hero':hero_h,'base':base,'cw':info['cw']})
    # carousel starts at the top (no 53px header)
    if info['hero']:
        ok(f'{name}: carousel has moved up (hero top < v89 bar height, no leftover header gap)',
           info['hero']['t']<=16, info['hero'])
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
      const bar=document.querySelector('.topbar');
      const onShelf=!!(bar && bar.closest('#homeScroll .volshelf'));
      const compact=bar && bar.getBoundingClientRect().height<=56+1;
      const nIcons=[...document.querySelectorAll('#tabs button svg')].length;
      const covers=document.querySelectorAll('#libGrid .lc, #recGrid .lc, #tlScroll .tcb').length;
      return {btns,vis,onShelf,compact,barH:bar&&Math.round(bar.getBoundingClientRect().height),nIcons,covers,
        parent:bar&&bar.parentElement&&(bar.parentElement.id||bar.parentElement.className)};
    }""", tab)
    print('TAB', tab, json.dumps(st), flush=True)
    ok(f'Switch to {tab}: view is showing and only that tab is active',
       st['vis'][vis_id] and sum(1 for v in st['vis'].values() if v)==1
       and all((b['on'] and b['sel'])==(b['tab']==tab) for b in st['btns']),
       st)
    if tab!='home':
        ok(f'{tab}: same compact icon set is available (no tall segmented bar, not on the Home shelf)',
           st['nIcons']==4 and not st['onShelf'] and st['compact'] and (st['barH'] or 0)<=56, st)
    return st

with sync_playwright() as p:
    b=getattr(p,ENG).launch()

    # --- iPad portrait, main behaviour + screenshots ---
    ctx=b.new_context(viewport={'width':1024,'height':1366}, has_touch=True, device_scale_factor=2)
    ctx.add_init_script("window.__crNoScan=true; window.__crNoBag=true;")
    pg=ctx.new_page()
    pg.on('pageerror', lambda e: errors.append(str(e)) if 'access control checks' not in str(e).lower() and 'cross-origin' not in str(e).lower() else None)
    boot(pg)
    check_home(pg, 'ipad-port', os.path.join(SH,'webkit-v90-home.png'))

    # scroll memory: Library scroll, leave, return
    switch_ok(pg,'library','library')
    pg.wait_for_selector('#libGrid .lc', timeout=8000)
    pg.screenshot(path=os.path.join(SH,'webkit-v90-library.png'), full_page=False)
    print('SHOT', os.path.join(SH,'webkit-v90-library.png'), flush=True)
    lib_covers=pg.evaluate("()=>document.querySelectorAll('#libGrid .lc').length")
    ok('Library still renders covers', lib_covers>=40, lib_covers)
    pg.evaluate("()=>{ const s=document.getElementById('libScroll'); s.scrollTop=Math.min(400, s.scrollHeight-s.clientHeight); return s.scrollTop; }")
    y0=pg.evaluate("()=>document.getElementById('libScroll').scrollTop")
    switch_ok(pg,'home','home')
    switch_ok(pg,'library','library')
    y1=pg.evaluate("()=>document.getElementById('libScroll').scrollTop")
    ok('Library scroll-position memory is kept when switching away and back', y1==y0 and y0>0, {'y0':y0,'y1':y1})

    switch_ok(pg,'timeline','timeline')
    switch_ok(pg,'recent','recent')
    rec_covers=pg.evaluate("()=>document.querySelectorAll('#recGrid .lc').length")
    ok('Recently Added still renders covers', rec_covers>=40, rec_covers)
    switch_ok(pg,'home','home')
    # back on Home, tools should be on the shelf again
    again=pg.evaluate(INFO)
    ok('Returning to Home docks the icons back on the shelf', again['onShelf'] and again['toolsOnShelf'] and again['vis']['home'], again['barParent'])
    ctx.close()

    # --- other viewports ---
    for name,w,h in [('ipad-land',1366,1024),('split',768,1024),('iphone',390,844)]:
        ctx=b.new_context(viewport={'width':w,'height':h}, has_touch=True, device_scale_factor=2 if name!='iphone' else 3)
        ctx.add_init_script("window.__crNoScan=true; window.__crNoBag=true;")
        pg=ctx.new_page()
        pg.on('pageerror', lambda e: errors.append(str(e)) if 'access control checks' not in str(e).lower() and 'cross-origin' not in str(e).lower() else None)
        boot(pg)
        check_home(pg, name, os.path.join(SH, f'webkit-v90-home-{name}.png'))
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
