"""cr-v85 suite: Inks bake no longer leaves a black gap in vertical scroll; Home carousel shuffle toggle; Width-mode next-issue scroll; status-bar strip follows the page.
python3 test/e2e_v85.py [webkit]  (server on 127.0.0.1:8823)
"""
import sys, os, json, time, subprocess
from playwright.sync_api import sync_playwright

URL='http://127.0.0.1:8823/'; ENG=sys.argv[1] if len(sys.argv)>1 else 'webkit'
HERE=os.path.dirname(os.path.abspath(__file__))
T=os.path.join(HERE,'..','testpdfs'); SH=os.path.join(HERE,'..','shots'); os.makedirs(SH,exist_ok=True)
PDF=os.path.join(T,'Long_Scroll_01.pdf'); TITLE='Long Scroll 01'
BUDGET_MB=200
res=[]; errors=[]; notes={}
def ok(name,cond,extra=''):
    res.append(bool(cond)); print(('PASS' if cond else 'FAIL'),f'[{ENG}]',name,'' if cond else str(extra)[:1600],flush=True)

if not os.path.isfile(PDF):
    import subprocess; subprocess.check_call([sys.executable, os.path.join(HERE,'gen_long_scroll.py')])

IPAD=r"""
(function(){ try{
  Object.defineProperty(navigator,'userAgent',{configurable:true,get:function(){ return 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.2 Safari/605.1.15'; }});
  Object.defineProperty(navigator,'platform',{configurable:true,get:function(){ return 'MacIntel'; }});
  Object.defineProperty(navigator,'maxTouchPoints',{configurable:true,get:function(){ return 5; }});
  try{ Object.defineProperty(navigator,'gpu',{configurable:true,get:function(){ return undefined; }}); }catch(e){}
}catch(e){} })();
"""

TRACK=r"""
(function(){
  const list=[]; window.__crCanv=list;
  const ce=Document.prototype.createElement;
  Document.prototype.createElement=function(t,o){ const el=ce.call(this,t,o); if(String(t).toLowerCase()==='canvas') list.push(typeof WeakRef==='function'?new WeakRef(el):{deref:()=>el}); return el; };
  window.__crCanvMem=function(){ let b=0,n=0; for(let i=list.length-1;i>=0;i--){ const c=list[i].deref(); if(!c||!(c.width*c.height)){ if(!c||c.__crSeen) list.splice(i,1); else c.__crSeen=1; continue; } if(!c.__crHasCtx) continue; b+=c.width*c.height*4; n++; } return {bytes:b,n}; };
  const gc=HTMLCanvasElement.prototype.getContext;
  HTMLCanvasElement.prototype.getContext=function(type,opts){ const x=gc.call(this,type,opts); if(x) this.__crHasCtx=1; return x; };
})();
"""

SAMPLE=r"""
(function(){
  const sc=document.createElement('canvas'); sc.width=12; sc.height=12;
  const sx=sc.getContext('2d',{willReadFrequently:true});
  window.__crClassify=function(d,sr){
    const r=d.getBoundingClientRect(), p=+d.dataset.p;
    const top=Math.max(r.top,sr.top), bot=Math.min(r.bottom,sr.bottom);
    const vis=Math.max(0,bot-top);
    const ph=d.querySelector('img.pg-ph');
    const cs=[...d.querySelectorAll(':scope>canvas:not(.tile)')].filter(c=>getComputedStyle(c).display!=='none');
    const live=cs.filter(c=>c.width*c.height);
    if(live.some(c=>!(c.width*c.height))&&!live.length) return {p,state:'white',why:'released',vis};
    if(!live.length){
      if(ph&&ph.naturalWidth>4) return {p,state:'placeholder',why:'thumb',vis};
      return {p,state:'black',why:d.classList.contains('loading')?'loading':'empty',vis};
    }
    const c=live.find(x=>x.classList.contains('inks-baked'))||live[0];
    if(vis<24) return {p,state:'art',why:'sliver',cw:c.width,kind:c.className,vis};
    const f0=(top-r.top)/Math.max(1,r.height), f1=(bot-r.top)/Math.max(1,r.height);
    try{
      sx.clearRect(0,0,12,12);
      sx.drawImage(c,0,Math.floor(f0*c.height),c.width,Math.max(1,Math.floor((f1-f0)*c.height)),0,0,12,12);
      const px=sx.getImageData(0,0,12,12).data; let wh=0,blk=0,n=0;
      for(let i=0;i<px.length;i+=4){ n++; const Y=(px[i]+px[i+1]+px[i+2])/3; if(px[i]>235&&px[i+1]>235&&px[i+2]>235) wh++; if(Y<28) blk++; }
      if(wh/n>0.9) return {p,state:'white',why:'pixels',cw:c.width,kind:c.className,vis};
      if(blk/n>0.92) return {p,state:'black',why:'pixels',cw:c.width,kind:c.className,vis};
      return {p,state:'art',why:c.classList.contains('inks-baked')?'baked':(c.classList.contains('inks-approx')?'approx':'plain'),cw:c.width,kind:c.className,vis};
    }catch(e){ return {p,state:'white',why:'draw:'+e.name,vis}; }
  };
  window.__crEnterRun=async function(dir, step, pause){
    const st=document.getElementById('stage'), sr=()=>st.getBoundingClientRect();
    const seen=new Set(), entered=[], samples=[];
    let peak=0, peakLive=0, frames=0;
    const snap=()=>{
      const box=sr();
      document.querySelectorAll('#stage.fitw .pg').forEach(d=>{
        const r=d.getBoundingClientRect(); if(r.bottom<=box.top+8||r.top>=box.bottom-8) return;
        const p=+d.dataset.p, rec=window.__crClassify(d,box);
        samples.push(rec);
        if(p>=(window.__cr.R&&window.__cr.R.n)) return;  // skip the end card
        if(!seen.has(p)&&rec.vis>=40){ seen.add(p); entered.push(rec); }
      });
      const m=window.__crCanvMem().bytes; if(m>peak) peak=m;
      const lv=window.__cr.canvasMem?window.__cr.canvasMem().bytes:0; if(lv>peakLive) peakLive=lv;
    };
    const end=()=>dir>0?st.scrollTop+st.clientHeight>=st.scrollHeight-2:st.scrollTop<=0;
    snap();
    while(!end()){
      st.scrollTop+=dir*step; frames++;
      await new Promise(r=>requestAnimationFrame(r));
      if(pause) await new Promise(r=>setTimeout(r,pause));
      snap();
      if(frames>5000) break;
    }
    return {frames, entered, samples, peak, peakLive};
  };
})();
"""

def dismiss(pg):
    pg.evaluate("window.__crSplashHide&&window.__crSplashHide(true)")
    # wait until the opening grid is actually gone, not just starting its fly-off
    pg.evaluate("()=>window.__crSplashDone||Promise.resolve()")
    pg.wait_for_function("!document.getElementById('splash')")
    pg.wait_for_timeout(80)

def set_prefs(pg, inks=True, upscale=None):
    pg.evaluate("""(o)=>{
      localStorage.setItem('cr.pageTurn', JSON.stringify('swipe'));
      localStorage.setItem('cr.inks', JSON.stringify(!!o.inks));
      localStorage.setItem('cr.inksStrength', JSON.stringify(0.5));
      localStorage.setItem('cr.fitWidth', JSON.stringify(true));
      localStorage.setItem('cr.fitSingle', JSON.stringify(false));
    }""", {'inks':inks})

def close_reader(pg):
    pg.evaluate("()=>{ const b=document.getElementById('rBack'); if(b&&!document.getElementById('reader').classList.contains('hidden')) b.click(); }")
    pg.wait_for_timeout(150)

def open_c(pg):
    close_reader(pg)
    pg.click('#tabs [data-tab=library]'); pg.wait_for_timeout(100)
    pg.locator(f'.lc[data-title="{TITLE}"]').click(); pg.wait_for_selector('#reader:not(.hidden)')
    pg.wait_for_function("document.querySelector('#stage.fitw .pg canvas')", timeout=60000)

def to_top(pg):
    pg.evaluate("()=>{ const s=document.getElementById('stage'); s.scrollTop=0; }"); pg.wait_for_timeout(250)

def summarize(run):
    ent=run['entered']; by={}
    for x in ent: by[x['state']]=by.get(x['state'],0)+1
    bad=[x for x in ent if x['state'] in ('black','white')]
    return {'frames':run['frames'],'n':len(ent),'by':by,
            'bad_pages':sorted({x['p'] for x in bad}),
            'bad':bad[:8],
            'peakMB':round(run['peak']/1048576,1),'peakLiveMB':round(run.get('peakLive',0)/1048576,1)}

def seed_home_js(n=12):
    return f'''async ()=>{{
      const make=(label,r,g,b)=>{{
        const c=document.createElement('canvas'); c.width=120; c.height=182;
        const x=c.getContext('2d'); x.fillStyle=`rgb(${{r}},${{g}},${{b}})`; x.fillRect(0,0,120,182);
        x.fillStyle='#fff'; x.font='bold 28px sans-serif'; x.textAlign='center';
        x.fillText(String(label),60,100);
        return new Promise(res=>c.toBlob(b=>b.arrayBuffer().then(res),'image/jpeg',.7));
      }};
      const comics=[];
      for(let i=0;i<{n};i++){{
        const buf=await make(i+1, (i*37)%200+20, (i*53)%200+20, (i*19)%200+20);
        comics.push({{id:'hero-'+i, title:'Hero Series '+(i+1), series:'Hero Series', cover:buf, pages:20, added:Date.now()-i*1000, aspect:0.66, coverV:99, page:0, progress:0, lastRead:0,
          metaDate:{{y:1990+i,m:1+(i%12)}}, dateV:99}});
      }}
      await new Promise((res,rej)=>{{ const r=indexedDB.open('comic-reader',3);
        r.onupgradeneeded=()=>{{ const d=r.result; if(!d.objectStoreNames.contains('comics')) d.createObjectStore('comics',{{keyPath:'id'}});
          if(!d.objectStoreNames.contains('chunks')) d.createObjectStore('chunks',{{keyPath:['id','i']}});
          if(!d.objectStoreNames.contains('queues')) d.createObjectStore('queues',{{keyPath:'id'}});
          if(!d.objectStoreNames.contains('overrides')) d.createObjectStore('overrides',{{keyPath:'k'}}); }};
        r.onsuccess=()=>{{ const d=r.result, t=d.transaction('comics','readwrite'); comics.forEach(c=>t.objectStore('comics').put(c)); t.oncomplete=()=>{{d.close();res();}}; t.onerror=()=>rej(t.error); }};
        r.onerror=()=>rej(r.error);
      }});
    }}'''

with sync_playwright() as p:
    b=getattr(p,ENG).launch()

    # ---------- Home shuffle (fresh profile, seeded library) ----------
    def home_ctx(w=1024,h=1366):
        ctx=b.new_context(viewport={'width':w,'height':h}, has_touch=True, device_scale_factor=2)
        ctx.add_init_script("window.__crNoScan=true; window.__crNoBag=true;")
        ctx.add_init_script(IPAD)
        pg=ctx.new_page()
        pg.on('pageerror', lambda e: errors.append(str(e)) if 'access control checks' not in str(e).lower() and 'cross-origin' not in str(e).lower() else None)
        pg.goto(URL); pg.wait_for_selector('html[data-ready]'); dismiss(pg)
        pg.evaluate(seed_home_js(12))
        pg.reload(); pg.wait_for_selector('html[data-ready]'); dismiss(pg)
        pg.wait_for_function("document.querySelector('#cf')&&window.__cr&&window.__cr.carousel && window.__cr.comics.length>=12", timeout=30000)
        return ctx,pg

    ctx,pg=home_ctx()
    info=pg.evaluate("""()=>{
      const order=window.__cr.carousel.order();
      const ids=window.__cr.carousel.list().map(c=>c.id);
      const chrono=window.__cr.carousel.chrono().map(c=>c.id);
      const btn=document.getElementById('cfShuffle');
      return {order, ids, chrono, hasBtn:!!btn, pressed:btn&&btn.getAttribute('aria-pressed'), on:btn&&btn.classList.contains('on'),
        btnVisible:btn&&getComputedStyle(btn).display!=='none'&&btn.getBoundingClientRect().width>10};
    }""")
    print('HOME CHRONO', json.dumps({k:info[k] for k in info if k!='ids' and k!='chrono'}), 'ids', info['ids'][:6], flush=True)
    ok('Home default is Chronological (oldest to newest), with a visible shuffle toggle',
       info['order']=='chrono' and info['ids']==info['chrono'] and info['hasBtn'] and info['pressed']=='false' and info['btnVisible'], info)
    pg.screenshot(path=os.path.join(SH,'webkit-v85-home-chrono.png'))

    pg.click('#cfShuffle'); pg.wait_for_timeout(400)
    shuf=pg.evaluate("""()=>{
      const order=window.__cr.carousel.order();
      const ids=window.__cr.carousel.list().map(c=>c.id);
      const chrono=window.__cr.carousel.chrono().map(c=>c.id);
      const btn=document.getElementById('cfShuffle');
      const adj=ids.some((id,i)=>i&&id===ids[i-1]) || (ids.length>1&&ids[0]===ids[ids.length-1]);
      const cf=document.getElementById('cf');
      const n=cf?cf.querySelectorAll('.cf-item[data-id]').length:0;
      return {order, ids, chrono, same:ids.join()===chrono.join(), adj, pressed:btn&&btn.getAttribute('aria-pressed'), on:btn&&btn.classList.contains('on'), slots:n, loop:ids.length>1};
    }""")
    print('HOME SHUFFLE', json.dumps({k:shuf[k] for k in shuf if k not in ('ids','chrono')}), 'ids', shuf['ids'][:8], flush=True)
    ok('Tapping the toggle shuffles the Home carousel (not release order), highlights the icon, and still loops',
       shuf['order']=='shuffle' and shuf['same'] is False and shuf['on'] is True and shuf['pressed']=='true' and shuf['loop'] is True and len(shuf['ids'])==len(shuf['chrono']), shuf)
    ok('Shuffled order does not put the same issue next to itself (including the loop)',
       shuf['adj'] is False, shuf)
    pg.screenshot(path=os.path.join(SH,'webkit-v85-home-shuffle.png'))

    kept=pg.evaluate("()=>window.__cr.carousel.list().map(c=>c.id)")
    pg.evaluate("()=>{ if(window.__cr.dates&&window.__cr.dates.render) window.__cr.dates.render(); else if(window.__cr.carousel) { /* re-render Home */ } }")
    # force a Home re-render without toggling
    pg.click('#tabs [data-tab=library]'); pg.wait_for_timeout(80)
    pg.click('#tabs [data-tab=home]'); pg.wait_for_timeout(300)
    again=pg.evaluate("()=>({order:window.__cr.carousel.order(), ids:window.__cr.carousel.list().map(c=>c.id), on:document.getElementById('cfShuffle').classList.contains('on')})")
    ok('Shuffle order is stable across a Home re-render (does not reshuffle by itself)',
       again['order']=='shuffle' and again['ids']==kept and again['on'] is True, again)

    stored=pg.evaluate("()=>JSON.parse(localStorage.getItem('cr.carouselOrder')||'null')")
    ok('Shuffle choice is persisted as cr.carouselOrder', stored=='shuffle', stored)

    pg.click('#cfShuffle'); pg.wait_for_timeout(300)
    back=pg.evaluate("()=>({order:window.__cr.carousel.order(), ids:window.__cr.carousel.list().map(c=>c.id), chrono:window.__cr.carousel.chrono().map(c=>c.id), on:document.getElementById('cfShuffle').classList.contains('on')})")
    ok('Tapping again restores Chronological release order and clears the highlight',
       back['order']=='chrono' and back['ids']==back['chrono'] and back['on'] is False, back)
    ctx.close()

    # iPhone-sized Home still has a usable toggle
    ctx,pg=home_ctx(390,844)
    iph=pg.evaluate("""()=>{
      const b=document.getElementById('cfShuffle'), r=b&&b.getBoundingClientRect();
      return {ok:!!b, w:r&&r.width, h:r&&r.height, x:r&&r.x, y:r&&r.y, vw:innerWidth, vh:innerHeight, overlapsCenter:r&&Math.abs((r.x+r.width/2)-innerWidth/2)<40};
    }""")
    print('IPHONE TOGGLE', json.dumps(iph), flush=True)
    ok('iPhone-sized Home shows a compact shuffle button that is not sitting on the centre cover',
       iph['ok'] and (iph['w'] or 0)>=30 and (iph['h'] or 0)>=30 and iph['overlapsCenter'] is False, iph)
    ctx.close()

    # ---------- Inks scroll (import the 44-page comic) ----------
    ctx=b.new_context(viewport={'width':1024,'height':1366}, has_touch=True, device_scale_factor=2)
    ctx.add_init_script("window.__crNoScan=true; window.__crNoBag=true;")
    ctx.add_init_script(IPAD); ctx.add_init_script(TRACK); ctx.add_init_script(SAMPLE)
    pg=ctx.new_page()
    pg.on('pageerror', lambda e: errors.append(str(e)) if 'access control checks' not in str(e).lower() and 'cross-origin' not in str(e).lower() else None)
    pg.goto(URL); pg.wait_for_selector('html[data-ready]'); dismiss(pg)
    pg.set_default_timeout(180000)
    pg.set_input_files('#fileIn', [PDF])
    pg.wait_for_function('[...document.querySelectorAll("#libGrid .lc")].some(e=>e.dataset.title=="%s") && !document.querySelector(".toast .tb")'%TITLE, timeout=180000)

    set_prefs(pg, inks=True); open_c(pg)
    pg.evaluate("""()=>{ window.__crInksDelay=450; window.__crSlow=180; if(window.__cr.inks&&window.__cr.inks.set) window.__cr.inks.set(true); }""")
    to_top(pg); pg.wait_for_timeout(2000)

    # Normal speed: ~0.22 viewport every 80ms — bake delay is 450ms, so without the fix the next page would still be black
    normal=pg.evaluate("()=>window.__crEnterRun(1, Math.round(document.getElementById('stage').clientHeight*0.22), 80)")
    sn=summarize(normal)
    print('NORMAL DOWN', json.dumps(sn), flush=True)
    print('FIT', json.dumps(pg.evaluate('()=>window.__cr.fitStats()')), flush=True)
    notes['normal']=sn
    ok('Inks on, normal scroll: no page enters the viewport black or blank (plain or baked art is already there)',
       sn['by'].get('black',0)==0 and sn['by'].get('white',0)==0 and sn['n']>=8, sn)
    ok('Inks on, normal scroll: canvas memory stays under 200 MB and no page goes white',
       sn['peakMB']<BUDGET_MB and sn['by'].get('white',0)==0, sn)

    # mid-scroll screenshot while still on Inks
    pg.evaluate("()=>{ const s=document.getElementById('stage'); s.scrollTop=s.scrollHeight*0.35; }")
    pg.wait_for_timeout(800)
    pg.evaluate("""()=>{ const s=document.getElementById('stage'); s.scrollTop+=220; }""")
    pg.wait_for_timeout(400)
    pg.screenshot(path=os.path.join(SH,'webkit-v85-scroll-inks.png'))
    shot=pg.evaluate("""()=>{
      const st=document.getElementById('stage'), box=st.getBoundingClientRect();
      return [...document.querySelectorAll('#stage.fitw .pg')].map(d=>window.__crClassify(d,box)).filter(x=>x.vis>20);
    }""")
    print('SHOT', json.dumps(shot), flush=True)
    main=max(shot, key=lambda x:x.get('vis') or 0) if shot else None
    ok('Mid-scroll Inks screenshot shows page art, not a black gap',
       shot and main and main['state']=='art' and all(x['state'] in ('art','placeholder') for x in shot), shot)

    # Fast flick from the top
    to_top(pg); pg.wait_for_timeout(800)
    fast=pg.evaluate("()=>window.__crEnterRun(1, Math.round(document.getElementById('stage').clientHeight*0.95), 0)")
    sf=summarize(fast)
    print('FAST DOWN', json.dumps(sf), flush=True)
    notes['fast']=sf
    ok('Inks on, fast flick: no page enters as solid black or white (a low-res placeholder is the worst case)',
       sf['by'].get('black',0)==0 and sf['by'].get('white',0)==0, sf)
    ok('Inks on, fast flick: canvas memory stays under 200 MB',
       sf['peakMB']<BUDGET_MB, sf)

    # scroll back up, still no white/black
    up=pg.evaluate("()=>window.__crEnterRun(-1, Math.round(document.getElementById('stage').clientHeight*0.4), 20)")
    su=summarize(up)
    print('UP', json.dumps(su), flush=True)
    ok('Scrolling back up: no black or white pages enter the viewport',
       su['by'].get('black',0)==0 and su['by'].get('white',0)==0, su)

    if errors:
        for e in errors: print('PAGEERROR', e, flush=True)
        ok('no page errors', False, errors[:6])
    else:
        ok('no page errors', True)

    with open(os.path.join(SH,'v85-notes.json'),'w') as f: json.dump(notes,f,indent=2,default=str)
    ctx.close()

    # ---------- Width mode: keep scrolling into the next issue ----------
    W1=os.path.join(T,'Width_Next_01.pdf'); W2=os.path.join(T,'Width_Next_02.pdf')
    if not (os.path.isfile(W1) and os.path.isfile(W2)):
        subprocess.check_call([sys.executable, os.path.join(HERE,'gen_width_next.py')])
    ctx=b.new_context(viewport={'width':1024,'height':1366}, has_touch=True, device_scale_factor=2)
    ctx.add_init_script("window.__crNoScan=true; window.__crNoBag=true;")
    ctx.add_init_script(IPAD)
    pg=ctx.new_page()
    pg.on('pageerror', lambda e: errors.append(str(e)) if 'access control checks' not in str(e).lower() and 'cross-origin' not in str(e).lower() else None)
    pg.goto(URL); pg.wait_for_selector('html[data-ready]'); dismiss(pg)
    pg.set_default_timeout(180000)
    pg.set_input_files('#fileIn', [W1, W2])
    pg.wait_for_function("""()=>['Width Next 01','Width Next 02'].every(t=>[...document.querySelectorAll('#libGrid .lc')].some(e=>e.dataset.title==t)) && !document.querySelector('.toast .tb')""", timeout=180000)

    def open_title(title):
        close_reader(pg)
        pg.click('#tabs [data-tab=library]'); pg.wait_for_timeout(100)
        pg.locator(f'.lc[data-title="{title}"]').click()
        pg.wait_for_selector('#reader:not(.hidden)')
        pg.wait_for_function("document.querySelector('#stage.fitw .pg canvas')", timeout=60000)

    set_prefs(pg, inks=False); open_title('Width Next 01')
    to_top(pg); pg.wait_for_timeout(400)

    # v94: scrolling to the end of issue 1 must show a choose-next card, not auto-append #2
    reached=pg.evaluate("""async ()=>{
      const st=document.getElementById('stage');
      const cid=()=>window.__cr.R.comic&&window.__cr.R.comic.id;
      for(let i=0;i<120;i++){
        const end=document.querySelector('#stage.fitw .pg.fit-end, #stage.fitw .pg[data-end="1"]');
        if(end){ st.scrollTop=Math.max(0, end.offsetTop-40); break; }
        const last=[...document.querySelectorAll('#stage.fitw .pg')].filter(d=>d.dataset.cid===cid()).pop();
        if(last) st.scrollTop=Math.max(0, last.offsetTop-st.clientHeight+120);
        await new Promise(r=>setTimeout(r,70));
      }
      await new Promise(r=>setTimeout(r,200));
      const end=document.querySelector('#stage.fitw .pg.fit-end, #stage.fitw .pg[data-end="1"]');
      if(end) st.scrollTop=Math.max(0, end.offsetTop-20);
      await new Promise(r=>setTimeout(r,150));
      const btn=document.getElementById('fitEndNext'), lib=document.getElementById('fitEndLib');
      const stats=window.__cr.fitStats();
      const br=btn&&btn.getBoundingClientRect(), lr=lib&&lib.getBoundingClientRect();
      return {
        hasEnd:!!end, hasDiv:!!document.querySelector('#stage.fitw .fit-div'),
        chain:stats.chain, title:window.__cr.R.comic&&window.__cr.R.comic.title,
        nextLabel:btn&&(btn.innerText||'').trim(), libLabel:lib&&(lib.innerText||'').trim(),
        nextVis:!!(br&&br.height>8&&br.bottom>0&&br.top<innerHeight),
        libVis:!!(lr&&lr.height>8&&lr.bottom>0&&lr.top<innerHeight)
      };
    }""")
    print('WIDTH NEXT END CARD', json.dumps(reached, default=str), flush=True)
    ok('Width mode does not auto-append the next issue: an end-of-issue choice is shown instead',
       reached.get('hasEnd') and not reached.get('hasDiv')
       and reached.get('chain') and len(reached['chain'])==1
       and reached['chain'][0]['title']=='Width Next 01'
       and reached.get('nextVis') and 'Continue to #2' in (reached.get('nextLabel') or '')
       and reached.get('libVis') and 'Back to Library' in (reached.get('libLabel') or ''),
       reached)

    pg.screenshot(path=os.path.join(SH,'webkit-v85-width-next-divider.png'))

    # Choose Continue — then the next issue is chained, with a slim title divider
    pg.click('#fitEndNext')
    pg.wait_for_function("document.querySelector('#stage.fitw .fit-div')", timeout=30000)
    pg.wait_for_timeout(300)
    after=pg.evaluate("""()=>{
      const div=document.querySelector('#stage.fitw .fit-div');
      const first2=div&&div.nextElementSibling;
      const pre=first2?{cid:first2.dataset.cid,p:+first2.dataset.p,hasCanvas:!!first2.querySelector('canvas:not(.tile)'),hasPh:!!first2.querySelector('img.pg-ph'),loading:first2.classList.contains('loading')}:null;
      const r=div&&div.getBoundingClientRect();
      return {
        div:div&&div.textContent.trim(), nDivs:document.querySelectorAll('#stage.fitw .fit-div').length,
        chain:(window.__cr.fitStats().chain||[]), pre,
        visible:!!(r&&r.bottom>0&&r.top<innerHeight), y:r&&r.y, h:r&&r.height
      };
    }""")
    print('WIDTH NEXT DIVIDER', json.dumps(after, default=str), flush=True)
    ok('After Continue, Width mode appends the next issue in series order, with a slim divider showing its title',
       after.get('div') and 'Width Next 02' in after['div'] and after.get('nDivs')==1
       and after.get('chain') and len(after['chain'])>=2
       and after['chain'][0]['title']=='Width Next 01' and after['chain'][1]['title']=='Width Next 02',
       after)
    ok("The next issue's first pages are preloaded (canvas or placeholder, not a black empty box) before you arrive",
       after.get('pre') and (after['pre'].get('hasCanvas') or after['pre'].get('hasPh')), after.get('pre'))
    shot=after
    print('WIDTH NEXT SHOT', json.dumps(shot, default=str), flush=True)
    ok('Width next-issue screenshot shows the divider with the next issue title',
       shot.get('visible') and shot.get('div') and 'Width Next 02' in shot['div'] and (shot.get('h') or 0)<80, shot)

    crossed=pg.evaluate("""async ()=>{
      const st=document.getElementById('stage');
      const div=document.querySelector('#stage.fitw .fit-div');
      const nxt=div&&div.nextElementSibling;
      if(nxt) st.scrollTop=nxt.offsetTop+Math.min(80, nxt.offsetHeight*0.15);
      await new Promise(r=>setTimeout(r,250));
      // give the scroll handler a couple of frames to adopt
      await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)));
      await new Promise(r=>setTimeout(r,200));
      const comics=window.__cr.comics||[];
      const a=comics.find(c=>c.title==='Width Next 01'), b=comics.find(c=>c.title==='Width Next 02');
      const stats=window.__cr.fitStats();
      return {
        title:window.__cr.R.comic&&window.__cr.R.comic.title,
        id:window.__cr.R.comic&&window.__cr.R.comic.id,
        hash:location.hash,
        chrome:document.getElementById('rTitle')&&document.getElementById('rTitle').textContent,
        cur:window.__cr.fit&&window.__cr.fit.cur,
        a:{progress:a&&a.progress,page:a&&a.page},
        b:{progress:b&&b.progress,page:b&&b.page,title:b&&b.title},
        comic:stats.comic
      };
    }""")
    print('WIDTH NEXT ADOPT', json.dumps(crossed, default=str), flush=True)
    ok('Crossing the divider adopts the next issue (title, URL, current comic) and marks the previous issue finished',
       crossed.get('title')=='Width Next 02' and 'Width Next 02' in (crossed.get('chrome') or '')
       and crossed.get('id') and ('#/read/'+crossed['id']) in (crossed.get('hash') or ''),
       crossed)
    # tighten the hash check using id
    ok('Previous issue progress is saved as finished so Continue Reading is correct',
       (crossed.get('a') or {}).get('progress')==1 and crossed.get('title')=='Width Next 02', crossed)

    ended=pg.evaluate("""async ()=>{
      const st=document.getElementById('stage');
      for(let i=0;i<40;i++){
        st.scrollTop=st.scrollHeight;
        await new Promise(r=>setTimeout(r,50));
        if(document.querySelector('#stage.fitw .pg[data-end="1"]')) break;
      }
      const end=document.querySelector('#stage.fitw .pg[data-end="1"]');
      const divs=[...document.querySelectorAll('#stage.fitw .fit-div')].map(d=>d.textContent.trim());
      let endText='';
      if(end){
        const c=end.querySelector('canvas');
        if(c){
          const x=document.createElement('canvas'); x.width=200; x.height=80;
          const g=x.getContext('2d'); g.drawImage(c,0,c.height*0.35,c.width,c.height*0.2,0,0,200,80);
        }
      }
      const rTitle=document.getElementById('rTitle')&&document.getElementById('rTitle').textContent;
      return {hasEnd:!!end, nDivs:divs.length, divs, title:window.__cr.R.comic&&window.__cr.R.comic.title, chain:(window.__cr.fitStats().chain||[]).map(x=>x.title)};
    }""")
    print('WIDTH NEXT END', json.dumps(ended, default=str), flush=True)
    ok("The last issue in Width mode still ends on The End / Back to Library, with no extra divider after it",
       ended.get('hasEnd') and ended.get('nDivs')==1 and ended.get('title')=='Width Next 02', ended)

    ctx.close()

    # ---------- Status-bar strip follows the page's top edge ----------
    ctx=b.new_context(viewport={'width':1024,'height':1366}, has_touch=True, device_scale_factor=2)
    ctx.add_init_script("window.__crNoScan=true; window.__crNoBag=true;")
    ctx.add_init_script(IPAD)
    pg=ctx.new_page()
    pg.on('pageerror', lambda e: errors.append(str(e)) if 'access control checks' not in str(e).lower() and 'cross-origin' not in str(e).lower() else None)
    pg.goto(URL); pg.wait_for_selector('html[data-ready]'); dismiss(pg)
    pg.set_default_timeout(180000)
    W1=os.path.join(T,'Width_Next_01.pdf')
    if not os.path.isfile(W1):
        subprocess.check_call([sys.executable, os.path.join(HERE,'gen_width_next.py')])
    pg.set_input_files('#fileIn', [W1])
    pg.wait_for_function("""()=>[...document.querySelectorAll('#libGrid .lc')].some(e=>e.dataset.title=='Width Next 01') && !document.querySelector('.toast .tb')""", timeout=180000)
    set_prefs(pg, inks=False)
    close_reader(pg)
    pg.click('#tabs [data-tab=library]'); pg.wait_for_timeout(100)
    pg.locator('.lc[data-title="Width Next 01"]').click()
    pg.wait_for_selector('#reader:not(.hidden)')
    pg.wait_for_function("document.querySelector('#stage.fitw .pg canvas')", timeout=60000)
    top=pg.evaluate("""async ()=>{
      document.documentElement.style.setProperty('--sat','54px');
      document.getElementById('reader').classList.remove('ui');
      const st=document.getElementById('stage'); st.scrollTop=0;
      await new Promise(r=>setTimeout(r,80));
      if(window.__cr.pageTop) window.__cr.pageTop.sync();
      await new Promise(r=>setTimeout(r,250));  // allow the 200ms colour transition
      const cs=getComputedStyle(document.getElementById('reader'),'::before');
      const rgb=(s)=>{ const m=String(s||'').match(/rgba?\\((\\d+)[, ]+(\\d+)[, ]+(\\d+)/); return m?[+m[1],+m[2],+m[3]]:null; };
      const bg=cs.backgroundColor, col=window.__cr.pageTop&&window.__cr.pageTop.color, sample=window.__cr.pageTop&&window.__cr.pageTop.sample&&window.__cr.pageTop.sample();
      const a=rgb(bg), b=sample;
      const dist=(a&&b)?Math.hypot(a[0]-b[0],a[1]-b[1],a[2]-b[2]):null;
      const Y=a?(0.2126*a[0]+0.7152*a[1]+0.0722*a[2])/255:null;
      const shelf=getComputedStyle(document.querySelector('.topbar')||document.querySelector('.libbar')||document.body).backgroundColor;
      return {bg, col, sample, dist, Y, h:cs.height, sat:getComputedStyle(document.documentElement).getPropertyValue('--sat').trim(), inks:document.getElementById('reader').classList.contains('inks'), shelf};
    }""")
    print('TOPBAR', json.dumps(top, default=str), flush=True)
    ok('Reader status-bar strip is visible and takes a colour from the page (not plain black)',
       top.get('h')=='54px' and top.get('sample') and top.get('bg') and top['bg']!='rgb(0, 0, 0)' and (top.get('dist') is not None and top['dist']<48) and (top.get('Y') is None or top['Y']<=0.50), top)
    pg.screenshot(path=os.path.join(SH,'webkit-v85-topbar-fit.png'))

    # Inks: the strip should follow the displayed (desaturated) page, not the colour original
    pg.evaluate("()=>{ if(window.__cr.inks) window.__cr.inks.set(true); }")
    pg.wait_for_timeout(400)
    pg.evaluate("()=>{ document.getElementById('stage').scrollTop=0; document.getElementById('reader').classList.remove('ui'); if(window.__cr.pageTop) window.__cr.pageTop.sync(); }")
    pg.wait_for_timeout(280)
    inks=pg.evaluate("""()=>{
      const cs=getComputedStyle(document.getElementById('reader'),'::before');
      const rgb=(s)=>{ const m=String(s||'').match(/rgba?\\((\\d+)[, ]+(\\d+)[, ]+(\\d+)/); return m?[+m[1],+m[2],+m[3]]:null; };
      const a=rgb(cs.backgroundColor); if(!a) return {bg:cs.backgroundColor};
      const mx=Math.max(...a), mn=Math.min(...a);
      const sat=mx? (mx-mn)/mx : 0;
      return {bg:cs.backgroundColor, sat, inks:document.getElementById('reader').classList.contains('inks'), sample:window.__cr.pageTop&&window.__cr.pageTop.sample&&window.__cr.pageTop.sample()};
    }""")
    print('TOPBAR INKS', json.dumps(inks, default=str), flush=True)
    ok('With Inks on, the status-bar strip uses the displayed (desaturated) page colour',
       inks.get('inks') is True and (inks.get('sat') is not None and inks['sat']<0.35), inks)

    # Home / Library chrome is still black — leave the shelf alone
    pg.evaluate("()=>{ const b=document.getElementById('rBack'); if(b) b.click(); }")
    pg.wait_for_timeout(200)
    shelf=pg.evaluate("""()=>{
      const bar=document.querySelector('.topbar, .libbar');
      const bg=bar&&getComputedStyle(bar).backgroundColor;
      const readerHidden=document.getElementById('reader').classList.contains('hidden');
      const pt=getComputedStyle(document.getElementById('reader')).getPropertyValue('--page-top').trim();
      return {bg, readerHidden, pt};
    }""")
    print('TOPBAR SHELF', json.dumps(shelf), flush=True)
    ok('Home and Library bars stay black; the page-top colour does not leak onto the shelf',
       shelf.get('readerHidden') is True and shelf.get('bg') in ('rgb(0, 0, 0)','rgba(0, 0, 0, 1)','#000','#000000') and (not shelf.get('pt') or shelf['pt'] in ('#000','rgb(0, 0, 0)','')), shelf)

    ctx.close(); b.close()

failed=sum(1 for x in res if not x)
print(f'\n{len(res)-failed}/{len(res)} passed, {failed} failed  [{ENG}]', flush=True)
sys.exit(1 if failed else 0)
