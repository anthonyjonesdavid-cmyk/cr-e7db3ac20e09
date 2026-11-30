"""cr-v74 suite: page preview while scrubbing — the thumbnail follows the thumb,
shows the right page number and image, lands on that page on release, and
respects RTL and Width / 1 page. Also checks that v72/v73 Inks behaviour is intact.
python3 test/e2e_v74.py [webkit]  (server on 127.0.0.1:8823)
Fixtures: testpdfs/Twin_Moon_01.pdf, testpdfs/Ink_Lines_01.pdf,
          testpdfs/spreads/Facing_Pages_01.pdf."""
import sys, os, json
from PIL import Image
from playwright.sync_api import sync_playwright
URL='http://127.0.0.1:8823/'; ENG=sys.argv[1] if len(sys.argv)>1 else 'webkit'
HERE=os.path.dirname(os.path.abspath(__file__)); T=os.path.join(HERE,'..','testpdfs'); SH=os.path.join(HERE,'..','shots'); os.makedirs(SH,exist_ok=True)
TWIN=os.path.join(T,'Twin_Moon_01.pdf')
LINES=os.path.join(T,'Ink_Lines_01.pdf')
FACING=os.path.join(T,'spreads','Facing_Pages_01.pdf')
res=[]; errors=[]
def ok(name,cond,extra=''):
    res.append(bool(cond)); print(('PASS' if cond else 'FAIL'),f'[{ENG}]',name,'' if cond else str(extra)[:800],flush=True)

def dismiss(pg):
    pg.evaluate("window.__crSplashHide&&window.__crSplashHide(true)")
    pg.wait_for_function("!document.getElementById('splash')||document.getElementById('splash').classList.contains('fly')||document.getElementById('splash').classList.contains('out')")
    pg.wait_for_timeout(200)
def wait_render(pg,t=20000):
    pg.wait_for_function('document.querySelectorAll(".view .pg.loading").length===0 && document.querySelectorAll(".view .pg canvas").length>0',timeout=t)
def wait_fit(pg,t=20000):
    pg.wait_for_function('document.querySelector("#stage.fitw") && document.querySelectorAll("#stage.fitw .pg canvas").length>0',timeout=t)
def wait_painted(pg,t=20000):
    pg.wait_for_function("""()=>{
      const c=document.querySelector('.view .pg canvas');
      if(!c||!c.width||!c.height) return false;
      try{
        const x=c.getContext('2d',{willReadFrequently:true}); if(!x) return false;
        const pts=[[c.width>>1,c.height>>1],[c.width*0.25,c.height*0.4],[c.width*0.75,c.height*0.4],[16,16]];
        for(const p of pts){
          const mid=x.getImageData(p[0]|0,p[1]|0,8,8).data;
          for(let i=0;i<mid.length;i+=4){ if(mid[i]+mid[i+1]+mid[i+2]<750) return true; }
        }
        return c.classList.contains('inks-baked') && c.width>10;
      }catch(e){ return c.width>10; }
    }""",timeout=t)
def wait_settled(pg):
    pg.evaluate("()=>window.__cr&&window.__cr.inks&&window.__cr.inks.whenSettled?window.__cr.inks.whenSettled():Promise.resolve()")
    wait_painted(pg)
def open_c(pg,title):
    pg.click('#tabs [data-tab=library]'); pg.wait_for_timeout(150)
    pg.locator(f'.lc[data-title="{title}"]').click(); pg.wait_for_selector('#reader:not(.hidden)')
    wait_render(pg)
def back(pg):
    pg.evaluate('__cr.toggleUI(true)'); pg.wait_for_timeout(80)
    pg.click('#rBack'); pg.wait_for_function("document.getElementById('reader').classList.contains('hidden')",timeout=10000)
    pg.wait_for_timeout(150)
def show_ui(pg):
    pg.evaluate('__cr.toggleUI(true)'); pg.wait_for_timeout(80)
def lum(rgb): return 0.2126*rgb[0]+0.7152*rgb[1]+0.0722*rgb[2]
def mean_box(im, box):
    x0,y0,x1,y1=[int(v) for v in box]
    x0,y0=max(0,x0),max(0,y0); x1,y1=min(im.size[0],x1),min(im.size[1],y1)
    if x1<=x0 or y1<=y0: return (0,0,0)
    c=im.crop((x0,y0,x1,y1)).resize((1,1), Image.Resampling.BOX)
    return c.getpixel((0,0))[:3]

def peek(pg, v):
    return pg.evaluate("""(v)=>new Promise(r=>{
      const s=document.querySelector('#scrub');
      const t0=performance.now();
      s.value=String(v);
      s.dispatchEvent(new Event('input',{bubbles:true}));
      const inputMs=performance.now()-t0;
      requestAnimationFrame(()=>requestAnimationFrame(()=>r(inputMs)));
    })""", v)

def release(pg):
    pg.evaluate("""()=>{ const s=document.querySelector('#scrub'); s.dispatchEvent(new Event('change',{bubbles:true})); }""")

def bubble_state(pg):
    return pg.evaluate("""()=>{
      const b=document.getElementById('bubble'), s=document.getElementById('scrub');
      const br=b.getBoundingClientRect(), track=s.getBoundingClientRect();
      const imgs=[...b.querySelectorAll('img')].map(i=>({src:!!i.getAttribute('src'), p:i.dataset.p, on:i.classList.contains('on'), w:i.naturalWidth, complete:i.complete}));
      const n=+s.max, v=+s.value, frac=n>1?(v-1)/(n-1):0;
      const rtl=s.dir==='rtl';
      const xOnBar=(rtl?1-frac:frac)*(track.width-16)+8;
      const cs=getComputedStyle(s);
      const bcs=getComputedStyle(b);
      const scr=getComputedStyle(s.parentElement);
      return {
        on:b.classList.contains('on'), hidden:b.classList.contains('hidden'), out:b.classList.contains('out'),
        label:(b.querySelector('span')||{}).textContent||'', kind:b.querySelector('.bt').dataset.kind,
        x:br.x, y:br.y, w:br.width, h:br.height, cx:br.x+br.width/2, bottom:br.bottom,
        thumbX:track.left+xOnBar, vw:innerWidth, vh:innerHeight,
        scrub:{v, n, dir:s.dir, ta:cs.touchAction, h:track.height, barTa:scr.touchAction},
        imgs, slots:[...b.querySelectorAll('.bs')].map(el=>({off:el.classList.contains('off'), half:el.classList.contains('half'), L:el.classList.contains('L'), R:el.classList.contains('R')})),
        pgText:document.getElementById('pgText').textContent,
        ui:document.getElementById('reader').classList.contains('ui'),
        inks:document.getElementById('reader').classList.contains('inks'),
        imgFilter:getComputedStyle(b.querySelector('img')).filter,
        opacity:bcs.opacity, vis:bcs.visibility,
        vi:window.__cr&&window.__cr.R&&window.__cr.R.vi,
        first:((window.__cr&&window.__cr.R&&window.__cr.R.views[window.__cr.R.vi])||[]).filter(x=>x!=null)[0],
        fitOn:window.__cr&&window.__cr.fit&&window.__cr.fit.on,
        fitCur:window.__cr&&window.__cr.fit&&window.__cr.fit.cur,
        fitH:window.__cr&&window.__cr.fit&&window.__cr.fit.curH
      };
    }""")

def wait_thumb(pg, t=15000):
    pg.wait_for_function("""()=>{
      const img=document.querySelector('#bubble img');
      return !!(img && img.classList.contains('on') && img.complete && img.naturalWidth>0);
    }""", timeout=t)

def filter_state(pg):
    return pg.evaluate("""()=>{
      const f=document.getElementById('crInks');
      const ink=f&&f.querySelector('feComponentTransfer[result="ink"] feFuncR');
      const blur=f&&f.querySelector('feGaussianBlur');
      const boost=f&&f.querySelector('feComposite[result="unsharp"]');
      const sl=document.getElementById('rInksStrength');
      const row=document.getElementById('inksRow');
      const reader=document.getElementById('reader');
      return {
        table:ink&&ink.getAttribute('tableValues'),
        n:ink&&(ink.getAttribute('tableValues')||'').trim().split(/\\s+/).length,
        blur:blur&&blur.getAttribute('stdDeviation'),
        k2:boost&&boost.getAttribute('k2'), k3:boost&&boost.getAttribute('k3'),
        contrast:reader&&getComputedStyle(reader).getPropertyValue('--inks-contrast').trim(),
        slider:sl&&{value:sl.value,min:sl.min,max:sl.max},
        rowHidden:row&&row.classList.contains('hidden'),
        on:document.querySelector('#rInks')?.classList.contains('on'),
        storeInks:localStorage.getItem('cr.inks'),
        storeStrength:localStorage.getItem('cr.inksStrength'),
        strength:window.__cr&&window.__cr.inks&&window.__cr.inks.strength(),
        css:[...document.querySelectorAll('style')].map(s=>s.textContent||'').join('\\n')
      };
    }""")

V71_TABLE='0 0.02 0.04 0.08 0.18 0.36 0.60 0.64 0.68 0.715 0.75 0.785 0.82 0.86 0.90 0.925 0.95 0.965 0.98 0.99 1'

with sync_playwright() as p:
    b=getattr(p,ENG).launch()
    w,h,lab,dpr,sat,sab=1024,1366,'ipad-portrait',2,24,20
    ctx=b.new_context(viewport={'width':w,'height':h},has_touch=True,device_scale_factor=dpr)
    ctx.add_init_script(f"window.__crNoScan=true; window.__crNoBag=true; document.addEventListener('DOMContentLoaded',()=>{{document.documentElement.style.setProperty('--sat','{sat}px');document.documentElement.style.setProperty('--sab','{sab}px')}})")
    pg=ctx.new_page(); pg.on('pageerror',lambda e:errors.append(f'{lab}: {e}') if 'access control checks' not in str(e).lower() and 'cross-origin' not in str(e).lower() else None)
    pg.goto(URL); pg.wait_for_selector('html[data-ready]')
    dismiss(pg)

    pg.set_input_files('#fileIn',[TWIN,LINES,FACING])
    pg.wait_for_function('document.querySelectorAll("#libGrid .lc").length>=3 && !document.querySelector(".toast .tb")',timeout=180000)

    # ---------- Scrub preview on a 13-page comic ----------
    open_c(pg,'Twin Moon 01'); show_ui(pg); wait_painted(pg)

    hit=pg.evaluate("""()=>{
      const s=document.getElementById('scrub'), bar=s.parentElement, cs=getComputedStyle(s), bcs=getComputedStyle(bar);
      const r=s.getBoundingClientRect();
      return {ta:cs.touchAction, barTa:bcs.touchAction, h:r.height, w:r.width, max:+s.max, value:+s.value};
    }""")
    ok(f'{lab}: scrubber uses touch-action:none and a >=44px hit area',
       hit['ta']=='none' and hit['barTa']=='none' and hit['h']>=44 and hit['max']>=10,
       json.dumps(hit))

    hidden0=bubble_state(pg)
    ok(f'{lab}: preview is hidden before any drag',
       (hidden0['hidden'] or not hidden0['on']) and hidden0['vis'] in ('hidden','collapse') or hidden0['opacity']=='0' or hidden0['hidden'],
       json.dumps({k:hidden0[k] for k in ('on','hidden','out','opacity','vis','label')}))

    times=[]; path=[]
    for v in (1,3,5,8,13):
        ms=peek(pg,v); times.append(ms); wait_thumb(pg); st=bubble_state(pg); path.append(st)
    ok(f'{lab}: preview appears during a drag (on, above the bar, compact, number only)',
       path[0]['on'] and path[0]['w']>40 and path[0]['h']>60
       and all(st['bottom']<=st['vh']-20 for st in path)
       and path[-1]['label']=='13' and all(st['label']==str(v) for st,v in zip(path,(1,3,5,8,13)))
       and all('Page' not in st['label'] for st in path)
       and all(st['y']>0 and st['bottom']<st['vh']-10 for st in path),
       json.dumps([{k:st[k] for k in ('on','label','kind','cx','y','bottom','w','h','thumbX')} for st in path]))

    follow=all(path[i]['cx']+8 < path[i+1]['cx'] for i in range(len(path)-1))
    def _near(st):
        if abs(st['cx']-st['thumbX'])<=28: return True
        # clamped to the screen edge
        return st['x']<=9 or st['x']+st['w']>=st['vw']-9
    near=all(_near(st) for st in path)
    clamped=all(st['x']>=0 and st['x']+st['w']<=st['vw']+1 for st in path)
    ok(f'{lab}: preview follows the thumb left-to-right and stays on screen',
       follow and near and clamped,
       json.dumps([{'v':st['scrub']['v'],'cx':round(st['cx'],1),'thumbX':round(st['thumbX'],1),'x':round(st['x'],1),'w':round(st['w'],1)} for st in path]))

    ok(f'{lab}: input handler stays under 8ms (rAF-only updates)',
       all(t<8 for t in times),
       json.dumps([round(t,3) for t in times]))

    # mid pages should show the matching source page in the thumbnail
    mid=path[2]  # v=5 — in half/fold mode this is a view index, not a raw page
    expected_p=pg.evaluate('''()=>{ const R=window.__cr.R, k=4, v=R.views[k]||[]; return String((v.filter(x=>x!=null)[0])); }''')
    ok(f'{lab}: preview shows the correct page number and a real image',
       mid['label']=='5' and mid['imgs'][0]['on'] and mid['imgs'][0]['w']>20 and mid['imgs'][0]['p']==expected_p,
       json.dumps({'label':mid['label'],'imgs':mid['imgs'],'expected_p':expected_p}))

    # mid-drag screenshot at iPad portrait
    peek(pg,7); wait_thumb(pg); show_ui(pg)
    shot=os.path.join(SH,f'{ENG}-v74-scrub-preview-ipad-portrait.png')
    pg.screenshot(path=shot)
    st=bubble_state(pg)
    im=Image.open(shot).convert('RGB')
    W,H=im.size
    # bubble box in CSS pixels * dpr
    bx,by,bw,bh=st['x']*dpr, st['y']*dpr, st['w']*dpr, st['h']*dpr
    in_frame=bx>=0 and by>=0 and bx+bw<=W+2 and by+bh<=H+2
    # the thumb area should not be a flat empty grey — sample the upper 2/3 of the bubble
    crop=im.crop((int(bx+4), int(by+4), int(bx+bw-4), int(by+bh*0.72)))
    extrema=crop.convert('L').getextrema()
    contrast=extrema[1]-extrema[0]
    # page number strip under the thumb (bottom of the bubble) should be dark chrome, not empty white
    num=mean_box(im,(bx+4, by+bh*0.78, bx+bw-4, by+bh-2))
    ok(f'{lab}: mid-drag screenshot shows a thumbnail above the bar with contrast and a dark caption',
       in_frame and contrast>=40 and lum(num)<140 and st['on'] and st['label']=='7',
       json.dumps({'file':shot,'box':[round(bx),round(by),round(bw),round(bh)],'contrast':int(contrast),'num':list(num),'label':st['label']}))

    # release lands on that page, preview fades
    release(pg)
    pg.wait_for_timeout(80)
    fading=bubble_state(pg)
    wait_render(pg); wait_painted(pg)
    pg.wait_for_timeout(250)
    after=bubble_state(pg)
    ok(f'{lab}: releasing jumps to the previewed page',
       (after['pgText'] or '').replace(' ','').startswith('7/') and after['vi'] is not None,
       json.dumps({k:after[k] for k in ('first','pgText','vi','label')}))
    ok(f'{lab}: preview fades out after release',
       (fading['out'] or fading['opacity']!='1' or not fading['on']) and (after['hidden'] or not after['on']),
       json.dumps({'fading':{k:fading[k] for k in ('on','out','hidden','opacity')},'after':{k:after[k] for k in ('on','out','hidden','opacity')}}))

    # hides with auto-hiding chrome
    peek(pg,4); wait_thumb(pg); show_ui(pg)
    pg.evaluate('__cr.toggleUI(false)'); pg.wait_for_timeout(250)
    hid=pg.evaluate("""()=>{
      const b=document.getElementById('bubble'), bot=document.getElementById('rbot');
      const br=b.getBoundingClientRect(), rr=bot.getBoundingClientRect();
      const cs=getComputedStyle(bot);
      return {by:br.y, bh:br.height, botY:rr.y, botH:rr.height, vis:cs.visibility, ui:document.getElementById('reader').classList.contains('ui'), vh:innerHeight};
    }""")
    ok(f'{lab}: preview hides with the auto-hiding chrome',
       not hid['ui'] and (hid['vis']=='hidden' or hid['by']>=hid['vh']-2 or hid['botY']>=hid['vh']-2),
       json.dumps(hid))

    # ---------- RTL ----------
    show_ui(pg)
    pg.click('#rRtl'); pg.wait_for_timeout(200); show_ui(pg)
    rtl_path=[]
    for v in (1,7,13):
        peek(pg,v); wait_thumb(pg); rtl_path.append(bubble_state(pg))
    ok(f'{lab}: RTL scrub direction is reversed (page 1 on the right, last on the left)',
       rtl_path[0]['scrub']['dir']=='rtl' and rtl_path[0]['cx']>rtl_path[-1]['cx']+40
       and rtl_path[0]['label']=='1' and rtl_path[-1]['label']=='13'
       and all(abs(st['cx']-st['thumbX'])<=24 or st['x']<=1 or st['x']+st['w']>=st['vw']-1 for st in rtl_path)
       and all(st['x']>=0 and st['x']+st['w']<=st['vw']+1 for st in rtl_path),
       json.dumps([{'v':st['scrub']['v'],'cx':round(st['cx'],1),'thumbX':round(st['thumbX'],1),'dir':st['scrub']['dir']} for st in rtl_path]))
    release(pg); pg.wait_for_timeout(300)
    # turn RTL back off
    show_ui(pg); pg.click('#rRtl'); pg.wait_for_timeout(150); back(pg)

    # ---------- Width / 1 page + wide spread preview ----------
    open_c(pg,'Facing Pages 01'); show_ui(pg); wait_painted(pg)
    # default portrait: fold/half comics split a wide sheet, so unit 2 is the left half
    peek(pg,2); wait_thumb(pg); half0=bubble_state(pg)
    ok(f'{lab}: in portrait, a fold-style wide sheet previews the matching half (unit 2, left of page 2)',
       half0['on'] and half0['label']=='2' and half0['kind']=='half' and half0['slots'][0]['half'] and half0['slots'][0]['L']
       and half0['imgs'][0]['p']=='1' and half0['imgs'][0]['w']>20,
       json.dumps({k:half0[k] for k in ('on','label','kind','w','h','imgs','slots')}))
    release(pg); wait_render(pg); show_ui(pg)

    pg.click('#rFit'); wait_fit(pg); wait_painted(pg); show_ui(pg)
    peek(pg,2); wait_thumb(pg); fitw=bubble_state(pg)
    ok(f'{lab}: Width mode (whole sheet) previews the wide spread of that unit',
       fitw['on'] and fitw['label']=='2' and fitw['kind']=='wide' and fitw['imgs'][0]['p']=='1' and fitw['fitOn'] is True,
       json.dumps({k:fitw[k] for k in ('on','label','kind','imgs','fitOn','fitCur')}))
    # 1 page on: halves
    pg.click('#rSpread'); wait_fit(pg); wait_painted(pg); show_ui(pg)
    # units for facing pages with 1 page: cover, L, R, page3, L, R  => 6 units
    maxn=pg.evaluate('()=>+document.getElementById("scrub").max')
    # unit 2 is typically the left half of the 1.32 sheet (page index 1)
    peek(pg,2); wait_thumb(pg); half=bubble_state(pg)
    ok(f'{lab}: Width + 1 page previews the matching half (cropped, numbered as a unit)',
       half['on'] and half['kind']=='half' and half['slots'][0]['half'] and (half['slots'][0]['L'] or half['slots'][0]['R'])
       and half['label']=='2' and half['imgs'][0]['p']=='1' and maxn>=5,
       json.dumps({'half':{k:half[k] for k in ('on','label','kind','slots','imgs')},'max':maxn}))
    release(pg); wait_fit(pg)
    landed=bubble_state(pg)
    ok(f'{lab}: releasing in Width + 1 page lands on that half',
       landed['fitOn'] and landed['fitCur']==1 and landed['fitH'] in ('L','R'),
       json.dumps({k:landed[k] for k in ('fitOn','fitCur','fitH','pgText')}))
    # Width / 1 page are saved on the device — turn them off before the next comic
    pg.evaluate("""()=>{ if(window.__cr.fit&&window.__cr.fit.on) window.__cr.fit.set(false); localStorage.setItem('cr.fitWidth','false'); localStorage.setItem('cr.fitSingle','false'); }""")
    pg.wait_for_timeout(200)
    back(pg)

    # ---------- 2-up spread preview in landscape ----------
    pg.set_viewport_size({'width':1180,'height':820})
    open_c(pg,'Twin Moon 01'); show_ui(pg)
    # landscape may take a moment to finish 2-up layout
    pg.wait_for_timeout(400)
    try:
        wait_render(pg,30000); wait_painted(pg)
    except Exception:
        wait_fit(pg,15000); wait_painted(pg)
    # Twin Moon is a fold comic: landscape shows each scanned wide sheet whole (not 2-up pairs)
    peek(pg,3); wait_thumb(pg); sp=bubble_state(pg)
    ok(f'{lab}-landscape: a fold comic previews the whole scanned spread (wide thumbnail)',
       sp['on'] and sp['kind']=='wide' and sp['label']=='3' and sp['imgs'][0]['w']>10 and sp['w']>sp['h']*0.9,
       json.dumps({k:sp[k] for k in ('on','label','kind','w','h','imgs','slots')}))
    release(pg); pg.wait_for_timeout(200)
    back(pg)

    # True 2-up (paired pages) on a non-fold issue
    open_c(pg,'Ink Lines 01'); show_ui(pg); wait_render(pg); wait_painted(pg)
    spread_on=pg.evaluate('()=>!!window.__cr.R.spread')
    peek(pg,3); wait_thumb(pg); pair=bubble_state(pg)
    ok(f'{lab}-landscape: two-page 2-up previews both pages with a range label',
       spread_on and pair['on'] and pair['kind']=='spread' and '–' in pair['label']
       and not pair['slots'][1]['off'] and pair['imgs'][0]['w']>10 and pair['imgs'][1]['w']>10,
       json.dumps({'spread':spread_on,'st':{k:pair[k] for k in ('on','label','kind','slots','imgs')}}))
    release(pg); pg.wait_for_timeout(200)
    back(pg)

    # smaller viewports still show a preview on screen
    def check_vp(vw,vh,name,title='Twin Moon 01'):
        pg.set_viewport_size({'width':vw,'height':vh})
        open_c(pg,title); show_ui(pg); wait_painted(pg)
        peek(pg,3); wait_thumb(pg); st=bubble_state(pg)
        ok(f'{name}: preview stays on screen while scrubbing',
           st['on'] and st['x']>=0 and st['x']+st['w']<=st['vw']+1 and st['y']>=0 and st['bottom']<=st['vh']+1 and st['label'] in ('3','2–3','3–4'),
           json.dumps({k:st[k] for k in ('on','label','kind','x','y','w','h','vw','vh','cx')}))
        release(pg); pg.wait_for_timeout(200); back(pg)
    check_vp(390,844,'iphone-portrait')
    check_vp(700,1024,'ipad-splitish')
    pg.set_viewport_size({'width':w,'height':h})

    # ---------- Inks v72/v73 regression + inks look on the preview ----------
    open_c(pg,'Ink Lines 01'); show_ui(pg); wait_painted(pg)
    src=filter_state(pg)
    ok(f'{lab}: default SVG filter is still the v71 table + boost (blur 1.2, k2=5, k3=-4)',
       src['table'] and ' '.join(src['table'].split())==V71_TABLE and src['n']==21
       and src['blur'] is not None and abs(float(str(src['blur']).split()[0])-1.2)<1e-6
       and src.get('k2') is not None and abs(float(src['k2'])-5)<1e-6 and abs(float(src['k3'])+4)<1e-6,
       json.dumps({k:src[k] for k in ('table','n','blur','k2','k3')}))
    raw_css=src['css']
    ok(f'{lab}: CSS fallback still scales contrast via --inks-contrast (no contrast(3.2))',
       '--inks-contrast' in raw_css and 'contrast(3.2)' not in raw_css,
       'css snippet missing')

    ok(f'{lab}: slider starts hidden while Inks is off',
       src['rowHidden'] is True and not src['on'],
       json.dumps({k:src[k] for k in ('rowHidden','on','slider')}))

    show_ui(pg); pg.click('#rInks'); wait_settled(pg); show_ui(pg)
    on=filter_state(pg)
    ok(f'{lab}: Inks slider appears at default 50 (v71 look) and strength 0.5 persists',
       on['on'] and on['rowHidden'] is False and on['slider'] and on['slider']['value']=='50'
       and abs(float(on['strength'])-0.5)<1e-6 and on['storeInks']=='true',
       json.dumps({k:on[k] for k in ('on','rowHidden','slider','strength','storeInks','storeStrength')}))

    peek(pg,1); wait_thumb(pg); inkb=bubble_state(pg)
    ok(f'{lab}: with Inks on, the preview uses a cheap line-art CSS filter',
       inkb['on'] and inkb['inks'] and 'grayscale' in (inkb['imgFilter'] or '') and 'contrast' in (inkb['imgFilter'] or ''),
       json.dumps({k:inkb[k] for k in ('on','inks','imgFilter','label')}))
    release(pg); pg.wait_for_timeout(200); show_ui(pg)

    # rAF input on the Inks slider still stays cheap (v73)
    drag=pg.evaluate("""()=>new Promise(r=>{
      const sl=document.getElementById('rInksStrength');
      const times=[];
      for(const v of [20,40,60,80,100]){
        const t0=performance.now();
        sl.value=String(v);
        sl.dispatchEvent(new Event('input',{bubbles:true}));
        times.push(performance.now()-t0);
      }
      requestAnimationFrame(()=>requestAnimationFrame(()=>r({
        times, dragging:document.getElementById('reader').classList.contains('inks-dragging')||!!(window.__cr.inks&&window.__cr.inks.dragging()),
        val:sl.value
      })));
    })""")
    ok(f'{lab}: Inks slider input stays under 8ms mid-drag (v73, no bake in the handler)',
       all(t<8 for t in drag['times']) and drag['val']=='100',
       json.dumps(drag))
    pg.evaluate("""()=>{ const sl=document.getElementById('rInksStrength'); sl.dispatchEvent(new Event('change',{bubbles:true})); }""")
    wait_settled(pg)
    dark=filter_state(pg)
    ok(f'{lab}: Dark (1) still uses a stronger boost than v71 (k2>5, k3<-4) and persists',
       dark['k2'] is not None and float(dark['k2'])>5 and float(dark['k3'])<-4
       and abs(float(dark['strength'])-1)<1e-6 and dark['storeStrength'] not in (None,'0.5') and dark['slider']['value']=='100',
       json.dumps({k:dark[k] for k in ('k2','k3','strength','storeStrength','slider')}))

    # persist across reload
    pg.reload(); pg.wait_for_selector('html[data-ready]'); dismiss(pg)
    # hash may reopen the reader
    pg.wait_for_timeout(400)
    if not pg.evaluate("()=>!document.getElementById('reader').classList.contains('hidden')"):
        open_c(pg,'Ink Lines 01')
    else:
        wait_render(pg)
    show_ui(pg); wait_settled(pg)
    re=filter_state(pg)
    ok(f'{lab}: after reload, Inks stays on at strength 1 and the slider shows 100',
       re['on'] and re['storeInks']=='true' and abs(float(re['strength'])-1)<1e-6 and re['slider'] and re['slider']['value']=='100',
       json.dumps({k:re[k] for k in ('on','storeInks','storeStrength','strength','slider')}))

    # restore mid so we don't leave the device-looking state weird in later shots
    pg.evaluate("(s)=>window.__cr.inks.setStrength(s,true)", 0.5)
    wait_settled(pg)

    if errors:
        for e in errors: print('PAGEERROR', e, flush=True)
        ok(f'{lab}: no page errors', False, errors[:4])
    else:
        ok(f'{lab}: no page errors', True)

    b.close()

failed=sum(1 for x in res if not x)
print(f'\n{len(res)-failed}/{len(res)} passed, {failed} failed', flush=True)
sys.exit(1 if failed else 0)
