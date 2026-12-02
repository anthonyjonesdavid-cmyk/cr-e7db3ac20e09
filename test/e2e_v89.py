"""cr-v89 suite: Writers/Artists section is gone from every series/book page; covers still render.
python3 test/e2e_v89.py [webkit]  (server on 127.0.0.1:8823)
"""
import sys, os, json
from playwright.sync_api import sync_playwright

URL='http://127.0.0.1:8823/'; ENG=sys.argv[1] if len(sys.argv)>1 else 'webkit'
HERE=os.path.dirname(os.path.abspath(__file__))
SH=os.path.join(HERE,'..','shots'); os.makedirs(SH,exist_ok=True)
res=[]; errors=[]
def skip_splash(pg):
    pg.evaluate("window.__crSplashHide&&window.__crSplashHide(true)")
    pg.wait_for_function("!document.getElementById('splash')", timeout=15000)
def ok(name,cond,extra=''):
    res.append(bool(cond)); print(('PASS' if cond else 'FAIL'),f'[{ENG}]',name,'' if cond else str(extra)[:1800],flush=True)

SEED='''async ()=>{
  const make=(label,r,g,b)=>{
    const c=document.createElement('canvas'); c.width=120; c.height=182;
    const x=c.getContext('2d'); x.fillStyle=`rgb(${r},${g},${b})`; x.fillRect(0,0,120,182);
    x.fillStyle='#fff'; x.font='bold 22px sans-serif'; x.textAlign='center';
    x.fillText(String(label),60,100);
    return new Promise(res=>c.toBlob(b=>b.arrayBuffer().then(res),'image/jpeg',.7));
  };
  const series=[
    {name:'X-Factor', n:6, writers:['Louise Simonson','Bob Layton','Chris Claremont'], artists:['Walter Simonson','Jim Lee']},
    {name:'Uncanny X-Men', n:5, writers:['Chris Claremont'], artists:['Jim Lee','John Byrne']},
    {name:'Avengers', n:4, writers:['Kurt Busiek'], artists:['George Perez']}
  ];
  const comics=[], thumbs=[];
  let i=0;
  for(const s of series){
    for(let k=1;k<=s.n;k++,i++){
      const buf=await make(s.name.split(' ')[0]+' '+k, (i*37)%200+20, (i*53)%200+20, (i*19)%200+20);
      const rec={id:'ser-'+i, title:s.name+' #'+k, series:s.name, cover:buf, pages:22, added:Date.now()-i*1000, aspect:0.66, coverV:99, page:0, progress:0, lastRead:0,
        creditsV:1, metaCredits:{writer:s.writers, artist:s.artists, cover:[]}};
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
  return {n:comics.length, series:series.map(s=>s.name)};
}'''

def page_info(pg, name):
    return pg.evaluate("""(name)=>{
      const hero=document.getElementById('seriesHero');
      const grid=document.getElementById('libGrid');
      const scoped=document.getElementById('shelf').classList.contains('scoped');
      const text=(hero&&hero.innerText)||'';
      const all=document.body.innerText;
      const chips=[...document.querySelectorAll('#seriesHero .crn, #seriesHero .scred, #seriesHero .credits, #libScroll .scred')];
      const covers=[...document.querySelectorAll('#libGrid .lc')];
      const titles=covers.map(c=>c.dataset.title||'');
      const heroCf=!!document.querySelector('#seriesHero #scf, #seriesHero .hero, #seriesHero .cf');
      const gap=(()=>{
        const h=document.querySelector('#seriesHero .hero, #seriesHero .scoph');
        const g=grid&&grid.getBoundingClientRect();
        if(!h||!g||!covers.length) return null;
        const hr=h.getBoundingClientRect();
        return {heroBottom:hr.bottom, gridTop:g.top, gap:g.top-hr.bottom, firstCoverTop:covers[0].getBoundingClientRect().top};
      })();
      const hasWriters=/\\bWriters\\b/.test(text);
      const hasArtists=/\\bArtists\\b/.test(text);
      const credits=window.__cr.credits&&window.__cr.comics
        ? window.__cr.comics.filter(c=>c.series===name).map(c=>window.__cr.credits.of(c)).filter(Boolean).length
        : 0;
      return {scoped, series:window.__cr&&window.__cr.comics?null:null, heroHTML:(hero&&hero.innerHTML||'').slice(0,200),
        hasWriters, hasArtists, chips:chips.length, covers:covers.length, titles,
        heroCf, gap, creditsOnIssues:credits, tab:document.querySelector('#tabs .on')&&document.querySelector('#tabs .on').dataset.tab};
    }""", name)

with sync_playwright() as p:
    b=getattr(p,ENG).launch()
    ctx=b.new_context(viewport={'width':1024,'height':1366}, has_touch=True, device_scale_factor=2)
    ctx.add_init_script("window.__crNoScan=true; window.__crNoBag=true;")
    pg=ctx.new_page()
    pg.on('pageerror', lambda e: errors.append(str(e)) if 'access control checks' not in str(e).lower() and 'cross-origin' not in str(e).lower() else None)
    pg.goto(URL); pg.wait_for_selector('html[data-ready]', timeout=30000)
    skip_splash(pg)
    seeded=pg.evaluate(SEED)
    ok('seeded several series with creator credits', seeded['n']>=15 and set(seeded['series'])=={'X-Factor','Uncanny X-Men','Avengers'}, seeded)
    pg.reload(); pg.wait_for_selector('html[data-ready]', timeout=30000)
    skip_splash(pg)
    pg.wait_for_function("window.__cr && window.__cr.comics && window.__cr.comics.length>=15", timeout=30000)

    # credits data is still available for other surfaces
    stored=pg.evaluate("""()=>{
      const c=window.__cr.comics.find(x=>x.series==='X-Factor');
      const k=c&&window.__cr.credits.of(c);
      return {ok:!!k, writer:k&&k.writer, artist:k&&k.artist};
    }""")
    print('STORED', json.dumps(stored), flush=True)
    ok('Stored creator credits are still available (X-Factor writers/artists exist in data)',
       stored['ok'] and 'Louise Simonson' in (stored['writer'] or []) and 'Walter Simonson' in (stored['artist'] or []), stored)

    notes={}
    for name, ncov in [('X-Factor',6),('Uncanny X-Men',5),('Avengers',4)]:
        pg.evaluate("(s)=>window.__cr.qs.seeAll('series',s)", name)
        pg.wait_for_function("document.getElementById('shelf').classList.contains('scoped') && document.querySelector('#libGrid .lc')", timeout=10000)
        pg.wait_for_timeout(250)
        info=page_info(pg, name)
        notes[name]=info
        print('SERIES', name, json.dumps({k:info[k] for k in info if k not in ('titles','heroHTML')}, default=str), flush=True)
        ok(f'{name}: no Writers/Artists section on the series page',
           info['scoped'] and not info['hasWriters'] and not info['hasArtists'] and info['chips']==0
           and '.scred' not in (info['heroHTML'] or '') and '.credits' not in (info['heroHTML'] or ''),
           info)
        ok(f'{name}: header and covers still render ({ncov} issues)',
           info['heroCf'] and info['covers']==ncov and all(name in t for t in info['titles'])
           and info['gap'] is not None and info['gap']['gap']>=-2 and info['gap']['gap']<=40,
           info)
        if name=='X-Factor':
            pg.screenshot(path=os.path.join(SH,'webkit-v89-series.png'))
            print('SHOT', os.path.join(SH,'webkit-v89-series.png'), flush=True)

    # Issue Info / action sheet still shows credits (other surfaces are unchanged)
    cid=pg.evaluate("()=>window.__cr.comics.find(x=>x.series==='X-Factor').id")
    pg.evaluate("id=>{ window.__cr.credits.sheet(id); return 1 }", cid)
    pg.wait_for_selector('.mwrap .credits, .mwrap .crn', timeout=8000)
    info_ui=pg.evaluate("""()=>{
      const w=document.querySelector('.mwrap');
      const text=w?(w.innerText||''):'';
      const chips=[...document.querySelectorAll('.mwrap .crn')].map(b=>b.textContent);
      return {open:!!w, text:text.slice(0,400), chips, hasWriter:/Writer/.test(text), hasLouise:chips.includes('Louise Simonson')||/Louise Simonson/.test(text)};
    }""")
    print('ISSUE INFO', json.dumps(info_ui), flush=True)
    ok('Issue Info still shows creator credits (not removed from other surfaces)',
       info_ui['open'] and info_ui['hasWriter'] and info_ui['hasLouise'], info_ui)
    pg.evaluate("""()=>{ const b=document.querySelector('.mwrap [data-r=cancel], .mwrap [data-r=done]'); if(b) b.click(); else document.querySelector('.mwrap')?.remove(); }""")
    pg.wait_for_function("!document.querySelector('.mwrap')", timeout=5000)

    # Home layout still has its usual chrome
    pg.click('#tabs [data-tab=home]'); pg.wait_for_timeout(200)
    home=pg.evaluate("""()=>({tabs:!!document.getElementById('tabs'), importBtn:!!document.getElementById('importBtn'),
      shuffle:!!document.getElementById('cfShuffle'), hero:!!document.getElementById('cf'),
      scred:!!document.querySelector('#home .scred, #homeScroll .scred')})""")
    ok('Home layout is unchanged (no series credits block on Home)',
       home['tabs'] and home['importBtn'] and home['shuffle'] and home['hero'] and not home['scred'], home)

    if errors:
        for e in errors: print('PAGEERROR', e, flush=True)
        ok('no page errors', False, errors[:4])
    else:
        ok('no page errors', True)

    ctx.close(); b.close()

failed=sum(1 for x in res if not x)
print(f'\n{len(res)-failed}/{len(res)} passed, {failed} failed  [{ENG}]', flush=True)
sys.exit(1 if failed else 0)
