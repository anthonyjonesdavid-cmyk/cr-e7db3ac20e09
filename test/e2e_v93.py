"""cr-v93 suite: Home tools live inside a pinned book spine; shuffle is green on / white off with no circle.
python3 test/e2e_v93.py [webkit]  (server on 127.0.0.1:8823)
"""
import sys, os, json, re
from playwright.sync_api import sync_playwright

URL='http://127.0.0.1:8823/'; ENG=sys.argv[1] if len(sys.argv)>1 else 'webkit'
HERE=os.path.dirname(os.path.abspath(__file__))
SH=os.path.join(HERE,'..','shots'); os.makedirs(SH,exist_ok=True)
V92={'ipad-port':{'cf':753,'hero':763},'ipad-land':{'cf':542,'hero':552},
     'split':{'cf':447,'hero':457},'iphone':{'cf':366,'hero':376}}
res=[]; errors=[]
def ok(name,cond,extra=''):
    res.append(bool(cond)); print(('PASS' if cond else 'FAIL'),f'[{ENG}]',name,'' if cond else str(extra)[:2200],flush=True)

def parse_rgb(s):
    m=re.search(r'rgba?\(\s*([\d.]+)\s*,\s*([\d.]+)\s*,\s*([\d.]+)', s or '')
    if not m: return None
    return tuple(int(float(m.group(i))) for i in (1,2,3))

def close_color(s, rgb, tol=20):
    p=parse_rgb(s)
    return bool(p) and all(abs(p[i]-rgb[i])<=tol for i in range(3))

def bg_clear(s):
    p=parse_rgb(s)
    if not p: return (s or '') in ('transparent','rgba(0, 0, 0, 0)','rgba(0,0,0,0)')
    if 'rgba' in (s or '') :
        a=re.search(r',\s*([\d.]+)\s*\)', s)
        if a and float(a.group(1))<=0.05: return True
    return p==(0,0,0) and 'rgba' in (s or '')

SEED='''async ()=>{
  const make=(label,r,g,b)=>{
    const c=document.createElement('canvas'); c.width=160; c.height=240;
    const x=c.getContext('2d'); x.fillStyle=`rgb(${r},${g},${b})`; x.fillRect(0,0,160,240);
    x.fillStyle='#fff'; x.font='bold 22px sans-serif'; x.textAlign='center';
    x.fillText(String(label),80,130);
    return new Promise(res=>c.toBlob(b=>b.arrayBuffer().then(res),'image/jpeg',.8));
  };
  const series=['300','X-Factor','Uncanny X-Men','Avengers','Daredevil','Thor','Fantastic Four','Iron Man','Spider-Man','Hulk','Wolverine','Captain America','Black Panther','Doctor Strange','Guardians','Eternals'];
  const comics=[], thumbs=[];
  let i=0;
  for(const s of series){
    for(let k=1;k<=8;k++,i++){
      const buf=await make(s.split(' ')[0]+' '+k, (i*37)%200+20, (i*53)%200+20, (i*19)%200+20);
      const rec={id:'v93-'+i, title:s+' #'+k, series:s, cover:buf, pages:22, added:Date.now()-i*1000, aspect:0.66, coverV:1, page:0,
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
  const sp=document.querySelector('#homeScroll .spine.sp-tools');
  const bar=document.querySelector('.topbar');
  const sh=document.querySelector('#homeScroll .volshelf');
  const series=[...document.querySelectorAll('#homeScroll .vs-s > .spine')];
  const first=series[0];
  const scs=sp&&getComputedStyle(sp), fcs=first&&getComputedStyle(first);
  const shuf=document.getElementById('cfShuffle');
  const shcs=shuf&&getComputedStyle(shuf);
  const ids=['settingsBtn','tabs-library','tabs-timeline','tabs-recent','cfShuffle'];
  const nodes={
    settingsBtn:document.getElementById('settingsBtn'),
    'tabs-library':document.querySelector('#tabs [data-tab=library]'),
    'tabs-timeline':document.querySelector('#tabs [data-tab=timeline]'),
    'tabs-recent':document.querySelector('#tabs [data-tab=recent]'),
    cfShuffle:shuf
  };
  const icons=ids.map(k=>{
    const el=nodes[k], b=box(el), cs=el&&getComputedStyle(el);
    const mw=cs?parseFloat(cs.minWidth)||0:0, mh=cs?parseFloat(cs.minHeight)||0:0;
    return {id:k, box:b, w:b&&b.w, h:b&&b.h, vis:vis(el),
      bg:cs&&cs.backgroundColor, color:cs&&cs.color, radius:cs&&cs.borderRadius, mw, mh,
      tap:Math.min(Math.max(b?b.w:0, mw), Math.max(b?b.h:0, mh))};
  });
  const visI=icons.filter(ic=>ic.vis&&ic.box);
  const xs=visI.map(ic=>ic.box.x), ys=visI.map(ic=>ic.box.y);
  const sameX=xs.length>=5 && (Math.max(...xs)-Math.min(...xs))<=4;
  let incY=ys.length>=5; for(let i=0;i<ys.length-1;i++) if(!(ys[i]<ys[i+1])) incY=false;
  const rules=sp?[...sp.querySelectorAll('.sp-rule')].map(box):[];
  const mid=innerWidth/2;
  const cf=document.getElementById('cf');
  const hero=document.querySelector('#homeScroll .hero');
  const spines=series.map(box).filter(Boolean);
  const overlap=[];
  for(const ic of visI){
    for(let i=0;i<spines.length;i++){
      if(hits(ic.box, spines[i])) overlap.push({icon:ic.id, spine:i});
    }
  }
  let clipped=false;
  if(sp){
    const tr=box(sp);
    for(const ic of visI){
      const svg=nodes[ic.id]&&nodes[ic.id].querySelector('svg');
      const sb=box(svg);
      if(sb && (sb.t<tr.t-1 || sb.b>tr.b+1 || sb.l<tr.l-1 || sb.r>tr.r+1)) clipped=true;
    }
  }
  return {
    hasTool:!!sp, inSpine:!!(sp&&bar&&sp.contains(bar)), tag:sp&&sp.tagName, act:sp&&sp.getAttribute('data-act'),
    role:sp&&sp.getAttribute('role'),
    tool:box(sp), first:box(first),
    toolRadius:scs&&scs.borderRadius, firstRadius:fcs&&fcs.borderRadius,
    nRules:rules.length, rules,
    icons, order:visI.map(ic=>ic.id), nVis:visI.length, sameX, incY, clipped,
    minTap:visI.length?Math.min(...visI.map(ic=>ic.tap)):0,
    onLeft:visI.every(ic=>ic.box.r<mid), onRight:visI.some(ic=>ic.box.l>mid),
    shuf:{bg:shcs&&shcs.backgroundColor, color:shcs&&shcs.color, radius:shcs&&shcs.borderRadius, on:!!(shuf&&shuf.classList.contains('on'))},
    homeVis:vis(document.querySelector('#tabs [data-tab=home]')),
    plusVis:vis(document.getElementById('importBtn')),
    onShelf:!!(sh&&bar&&sh.contains(bar)),
    hero:box(hero), cf:box(cf),
    nOverlap:overlap.length, overlap, spines:spines.length, covers:document.querySelectorAll('#cf .cf-item img').length,
    vw:innerWidth, vh:innerHeight
  };
}'''

def check_home(pg, name, shot=None, shuffle_on=False):
    pg.evaluate("window.__crLayoutHome&&window.__crLayoutHome()")
    pg.wait_for_timeout(200)
    info=pg.evaluate(INFO)
    print('HOME', name, json.dumps({k:info[k] for k in info if k!='icons'}, default=str), flush=True)
    print('ICONS', name, json.dumps(info['icons']), flush=True)
    tool, first=info.get('tool') or {}, info.get('first') or {}
    ok(f'{name}: icons sit inside a tool spine element that matches the series spine height',
       info['hasTool'] and info['inSpine'] and info['tag']=='DIV' and not info['act']
       and tool and first and abs(tool['h']-first['h'])<=3 and abs(tool['t']-first['t'])<=3 and abs(tool['b']-first['b'])<=3
       and info['nRules']>=2 and info['toolRadius']==info['firstRadius']
       and 48<=tool['w']<=80,
       {k:info[k] for k in ('hasTool','inSpine','tag','act','tool','first','nRules','toolRadius','firstRadius')})
    ok(f'{name}: five white icons stacked in the spine (gear, Library, Timeline, Recently Added, Shuffle), no Home or +',
       info['order']==['settingsBtn','tabs-library','tabs-timeline','tabs-recent','cfShuffle']
       and info['nVis']==5 and info['sameX'] and info['incY'] and info['onLeft'] and not info['onRight']
       and info['onShelf'] and info['minTap']>=36
       and (not info['homeVis']) and (not info['plusVis'])
       and not info['clipped'],
       {k:info[k] for k in ('order','nVis','sameX','incY','onLeft','minTap','clipped','homeVis','plusVis')})
    ok(f'{name}: spines do not overlap the icons and still render',
       info['nOverlap']==0 and info['spines']>=1 and info['covers']>0, {'overlap':info['overlap'],'spines':info['spines']})
    # shuffle chrome
    sh=info['shuf']
    if shuffle_on:
        ok(f'{name}: shuffle is on — no circle background, icon is iOS green',
           sh['on'] and bg_clear(sh['bg']) and close_color(sh['color'], (52,199,89), 20)
           and (not sh['radius'] or sh['radius'] in ('0px','0')),
           sh)
    else:
        ok(f'{name}: shuffle is off — no circle background, icon is white',
           (not sh['on']) and bg_clear(sh['bg']) and close_color(sh['color'], (255,255,255), 20)
           and (not sh['radius'] or sh['radius'] in ('0px','0')),
           sh)
    base=V92[name]
    cf_h=info['cf']['h'] if info['cf'] else 0
    hero_h=info['hero']['h'] if info['hero'] else 0
    ok(f'{name}: carousel is not smaller than v92 (cf {cf_h} >= {base["cf"]-2}, hero {hero_h} >= {base["hero"]-2})',
       cf_h>=base['cf']-2 and hero_h>=base['hero']-2, {'cf':cf_h,'hero':hero_h,'base':base})
    if shot:
        pg.screenshot(path=shot, full_page=False)
        print('SHOT', shot, flush=True)
    return info

def switch_ok(pg, tab, vis_id):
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
      const sh=document.getElementById('cfShuffle'), shcs=sh&&getComputedStyle(sh);
      return {btns,vis,homeVis:visEl(document.querySelector('#tabs [data-tab=home]')),
        plusVis:visEl(document.getElementById('importBtn')),
        shufVis:visEl(sh), shufBg:shcs&&shcs.backgroundColor, shufColor:shcs&&shcs.color, shufOn:sh&&sh.classList.contains('on')};
    }""", tab)
    print('TAB', tab, json.dumps(st), flush=True)
    ok(f'Switch to {tab}: view is showing and only that tab is active',
       st['vis'][vis_id] and sum(1 for v in st['vis'].values() if v)==1
       and all((b['on'] and b['sel'])==(b['tab']==tab) for b in st['btns']), st)
    if tab!='home':
        ok(f'{tab}: Home icon is visible so you can get back, and + is not in the top row',
           st['homeVis'] and not st['plusVis'], st)
    return st

with sync_playwright() as p:
    b=getattr(p,ENG).launch()

    ctx=b.new_context(viewport={'width':1024,'height':1366}, has_touch=True, device_scale_factor=2)
    ctx.add_init_script("window.__crNoScan=true; window.__crNoBag=true;")
    pg=ctx.new_page()
    pg.on('pageerror', lambda e: errors.append(str(e)) if 'access control checks' not in str(e).lower() and 'cross-origin' not in str(e).lower() else None)
    boot(pg)
    check_home(pg, 'ipad-port', os.path.join(SH,'webkit-v93-home-off.png'), shuffle_on=False)

    # pinned: tool spine stays put while series spines scroll
    pin=pg.evaluate("""()=>{
      const vs=document.querySelector('#homeScroll .vs-s');
      const sp=document.querySelector('#homeScroll .spine.sp-tools');
      const first=document.querySelector('#homeScroll .vs-s > .spine');
      if(!vs||!sp||!first) return {ok:false};
      const b0={tool:Math.round(sp.getBoundingClientRect().x), first:Math.round(first.getBoundingClientRect().x), sl:vs.scrollLeft};
      vs.scrollLeft=Math.min(160, vs.scrollWidth-vs.clientWidth);
      const b1={tool:Math.round(sp.getBoundingClientRect().x), first:Math.round(first.getBoundingClientRect().x), sl:vs.scrollLeft};
      vs.scrollLeft=0;
      return {ok:true, b0, b1};
    }""")
    print('PIN', json.dumps(pin), flush=True)
    ok('Tool spine is pinned at the left: it stays put while series spines scroll beside it',
       pin.get('ok') and pin['b1']['sl']>40 and abs(pin['b1']['tool']-pin['b0']['tool'])<=2 and pin['b1']['first']<pin['b0']['first']-40,
       pin)

    # tool spine is not tappable as a series
    before=pg.evaluate("()=>({tab:document.getElementById('shelf').classList.contains('hometab'), scoped:document.getElementById('shelf').classList.contains('scoped'), series:window.__cr&&window.__cr.ui&&window.__cr.ui.series})")
    # click the top band (decorative, not an icon)
    pg.evaluate("""()=>{
      const r=document.querySelector('#homeScroll .spine.sp-tools .sp-rule');
      if(!r) return;
      const b=r.getBoundingClientRect();
      const ev=(t)=>r.dispatchEvent(new MouseEvent(t,{bubbles:true,cancelable:true,clientX:b.left+b.width/2,clientY:b.top+b.height/2,view:window}));
      ev('click');
    }""")
    pg.wait_for_timeout(250)
    after=pg.evaluate("()=>({tab:document.getElementById('shelf').classList.contains('hometab'), scoped:document.getElementById('shelf').classList.contains('scoped'), series:window.__cr&&window.__cr.ui&&window.__cr.ui.series, home:!document.getElementById('home').classList.contains('hidden')})")
    ok('Clicking the tool spine body does not open a series',
       after['home'] and after['tab'] and not after['scoped'] and not after.get('series'),
       {'before':before,'after':after})

    # shuffle on
    pg.click('#cfShuffle'); pg.wait_for_timeout(350)
    check_home(pg, 'ipad-port', os.path.join(SH,'webkit-v93-home-on.png'), shuffle_on=True)
    pg.click('#cfShuffle'); pg.wait_for_timeout(250)

    switch_ok(pg,'library','library')
    switch_ok(pg,'timeline','timeline')
    switch_ok(pg,'recent','recent')
    switch_ok(pg,'home','home')
    again=pg.evaluate(INFO)
    ok('Returning to Home keeps the icons inside the pinned tool spine',
       again['hasTool'] and again['inSpine'] and again['nVis']==5 and again['sameX'] and again['onShelf'],
       {k:again[k] for k in ('hasTool','inSpine','nVis','sameX','onShelf')})
    ctx.close()

    for name,w,h,dpr in [('ipad-land',1366,1024,2),('split',768,1024,2),('iphone',390,844,3)]:
        ctx=b.new_context(viewport={'width':w,'height':h}, has_touch=True, device_scale_factor=dpr)
        ctx.add_init_script("window.__crNoScan=true; window.__crNoBag=true;")
        pg=ctx.new_page()
        pg.on('pageerror', lambda e: errors.append(str(e)) if 'access control checks' not in str(e).lower() and 'cross-origin' not in str(e).lower() else None)
        boot(pg)
        check_home(pg, name, os.path.join(SH, f'webkit-v93-home-{name}.png'), shuffle_on=False)
        pg.click('#cfShuffle'); pg.wait_for_timeout(300)
        check_home(pg, name, os.path.join(SH, f'webkit-v93-home-{name}-on.png'), shuffle_on=True)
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
