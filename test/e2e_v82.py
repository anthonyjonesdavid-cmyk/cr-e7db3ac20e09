"""cr-v82 suite: faster AI upscale (right-sized, progressive tiles, skip-when-sharp, progress ring).
python3 test/e2e_v82.py [webkit]  (server on 127.0.0.1:8823)

Baseline captured on cr-v81, iPad-portrait WebKit, wasm, no WebGPU, worker already warm:
  256x384     4.37s   (~6 tiles at 128)
  512x768    18.48s   (~24 tiles)
  1024x1536  74.88s   (96 tiles, no input cap)
  1680x2520  94.57s   (typical reader-retina page, ~2 MP after the v80 cap)
  1988x3056  90.40s   (realistic source, 126 tiles after the v80 cap)
  mean ~0.75–0.80s per 128px tile
"""
import sys, os, json, re, time
from playwright.sync_api import sync_playwright

URL='http://127.0.0.1:8823/'; ENG=sys.argv[1] if len(sys.argv)>1 else 'webkit'
HERE=os.path.dirname(os.path.abspath(__file__))
T=os.path.join(HERE,'..','testpdfs'); SH=os.path.join(HERE,'..','shots'); os.makedirs(SH,exist_ok=True)
LETTERING=os.path.join(T,'Lettering_Lowres_01.pdf')
res=[]; errors=[]; notes={}
def ok(name,cond,extra=''):
    res.append(bool(cond)); print(('PASS' if cond else 'FAIL'),f'[{ENG}]',name,'' if cond else str(extra)[:1200],flush=True)

BEFORE={
    'realistic_1988x3056_s': 90.40,
    'typical_1680x2520_s': 94.57,
    'medium_512x768_s': 18.48,
    'per_tile_s': 0.77,
}

IPAD=r"""
(function(){
  try{
    Object.defineProperty(navigator,'userAgent',{configurable:true,get:function(){ return 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.2 Safari/605.1.15'; }});
    Object.defineProperty(navigator,'platform',{configurable:true,get:function(){ return 'MacIntel'; }});
    Object.defineProperty(navigator,'maxTouchPoints',{configurable:true,get:function(){ return 5; }});
    try{ Object.defineProperty(navigator,'gpu',{configurable:true,get:function(){ return undefined; }}); }catch(e){}
  }catch(e){}
})();
"""

HOOK=r"""
(function(){
  window.__crTileLog=[];
  const Orig=window.Worker;
  window.Worker=function(url,opts){
    const w=new Orig(url,opts);
    try{
      if(String(url).indexOf('upscale-worker')>=0){
        w.addEventListener('message',function(ev){
          const m=ev.data||{}, t=performance.now();
          if(m.cmd==='tile') window.__crTileLog.push({t,frac:m.frac,tile:true,x:m.x,y:m.y,w:m.width,h:m.height,firstMs:m.firstMs});
          if(m.cmd==='done') window.__crTileLog.push({t,done:true,ms:m.ms,backend:m.backend,tiles:m.tiles,firstMs:m.firstMs});
          if(m.cmd==='ready') window.__crTileLog.push({t,ready:true,backend:m.backend});
        });
      }
    }catch(e){}
    return w;
  };
  window.Worker.prototype=Orig.prototype;
})();
"""

def ensure_lettering_pdf():
    if os.path.isfile(LETTERING) and os.path.getsize(LETTERING)>800: return
    from PIL import Image, ImageDraw, ImageFont
    from reportlab.pdfgen import canvas
    from reportlab.lib.utils import ImageReader
    import io
    os.makedirs(os.path.dirname(LETTERING), exist_ok=True)
    FT='/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
    font=ImageFont.truetype(FT, 42); small=ImageFont.truetype(FT, 18)
    c=canvas.Canvas(LETTERING, pagesize=(400,578))
    im=Image.new('RGB',(180,260),(236,228,210)); d=ImageDraw.Draw(im)
    d.rectangle([4,4,175,255], outline=(20,20,20), width=2)
    tw=d.textlength('WATCH', font=font); d.text(((180-tw)/2, 70), 'WATCH', font=font, fill=(20,20,20))
    cap='PAGE 1'; tw=d.textlength(cap, font=small); d.text(((180-tw)/2, 160), cap, font=small, fill=(20,20,20))
    buf=io.BytesIO(); im.save(buf, format='PNG'); buf.seek(0)
    c.drawImage(ImageReader(buf), 0, 0, width=400, height=578, preserveAspectRatio=False, mask='auto')
    c.showPage(); c.save()

def fill_canvas_js(w,h):
    return f'''()=>{{
      const c=document.createElement('canvas'); c.width={w}; c.height={h};
      const x=c.getContext('2d');
      x.fillStyle='#ece4d2'; x.fillRect(0,0,{w},{h});
      x.fillStyle='#141414';
      const step=Math.max(24, Math.round({h}/40));
      x.font='bold '+Math.round(step*1.1)+'px sans-serif';
      for(let y=step,i=1;y<{h}-step;y+=step,i++) x.fillText('WATCH '+i+'  The quick brown fox jumps over the lazy dog', 20, y);
      x.strokeStyle='#333'; x.lineWidth=4; x.strokeRect(8,8,{w}-16,{h}-16);
      window.__benchC=c;
    }}'''

def dismiss(pg):
    pg.evaluate("window.__crSplashHide&&window.__crSplashHide(true)")
    pg.wait_for_function("!document.getElementById('splash')||document.getElementById('splash').classList.contains('fly')||document.getElementById('splash').classList.contains('out')")
    pg.wait_for_timeout(120)

ensure_lettering_pdf()

with sync_playwright() as p:
    b=getattr(p,ENG).launch()
    ctx=b.new_context(viewport={'width':1024,'height':1366}, has_touch=True, device_scale_factor=2)
    ctx.add_init_script("window.__crNoScan=true; window.__crNoBag=true;")
    ctx.add_init_script(IPAD)
    ctx.add_init_script(HOOK)
    pg=ctx.new_page()
    pg.on('pageerror', lambda e: errors.append(str(e)) if 'access control checks' not in str(e).lower() and 'cross-origin' not in str(e).lower() else None)
    pg.goto(URL); pg.wait_for_selector('html[data-ready]'); dismiss(pg)
    pg.set_default_timeout(180000)

    env=pg.evaluate("""()=>({isIos:!!(/iPad|iPhone|iPod/.test(navigator.userAgent)||(navigator.platform==='MacIntel'&&navigator.maxTouchPoints>1)),
      dpr:window.devicePixelRatio, gpu:typeof navigator.gpu, hasUpscale:!!(window.__cr&&window.__cr.upscale)})""")
    print('ENV', json.dumps(env), flush=True)
    ok('iPad spoof, wasm path (navigator.gpu undefined), Upscale present',
       env.get('isIos') is True and env.get('gpu')=='undefined' and env.get('hasUpscale'), env)

    # Warm the worker once
    warm=pg.evaluate("""async()=>{
      window.__cr.upscale.set('ai');
      const c=document.createElement('canvas'); c.width=64; c.height=64;
      c.getContext('2d').fillRect(0,0,64,64);
      const r=await window.__cr.upscale.processCanvas(c);
      return {backend:r.backend, aiMs:r.aiMs, aiW:r.aiW, aiH:r.aiH};
    }""")
    print('WARM', json.dumps(warm), flush=True)
    ok('worker inits on wasm', warm.get('backend')=='wasm', warm)

    # Historical 2x hook: 96x128 → 192x256 (v78/v80 compat)
    hook=pg.evaluate("""async()=>{
      const src=document.createElement('canvas'); src.width=96; src.height=128;
      const x=src.getContext('2d'); x.fillStyle='#ece4d2'; x.fillRect(0,0,96,128);
      x.fillStyle='#141414'; x.font='bold 28px sans-serif'; x.textAlign='center'; x.fillText('WATCH',48,58);
      window.__crTileLog=[];
      const r=await window.__cr.upscale.processCanvas(src);
      return {aiW:r.aiW, aiH:r.aiH, aiMs:r.aiMs, firstMs:r.firstMs, tiles:r.tiles, inW:r.inW, inH:r.inH, skipped:!!r.skipped, backend:r.backend};
    }""")
    print('HOOK 96x128', json.dumps(hook), flush=True)
    ok('default hook still produces a 2x canvas (96×128 → 192×256) by feeding a /4 input to the 4x model',
       hook.get('aiW')==192 and hook.get('aiH')==256 and hook.get('skipped') is False
       and hook.get('inW')==48 and hook.get('inH')==64, hook)

    # Already sharp: a typical reader-retina page displayed at the same CSS size
    pg.evaluate(fill_canvas_js(1680,2520))
    skip=pg.evaluate("""async()=>{
      const t0=performance.now();
      const r=await window.__cr.upscale.processCanvas(window.__benchC, {cssW:840});
      const el=document.getElementById('upProg');
      return {skipped:!!r.skipped, alreadySharp:!!r.alreadySharp, aiMs:r.aiMs, aiW:r.aiW, aiH:r.aiH,
        wall:Math.round(performance.now()-t0), tiles:r.tiles||0,
        progText:el?(el.querySelector('.upprog-txt')||{}).textContent||'':'',
        progShown:el?!el.hidden:false, progSharp:el?el.classList.contains('sharp'):false,
        timesSkip:!!(window.__cr.upscale.times&&window.__cr.upscale.times.skipped)};
    }""")
    print('SKIP 1680x2520 cssW=840', json.dumps(skip), flush=True)
    ok('a typical reader-retina page (already at screen size) is skipped as already sharp, in well under a second',
       skip.get('skipped') is True and skip.get('alreadySharp') is True and skip.get('tiles')==0
       and skip.get('wall',9999)<1000, skip)
    ok('skip shows an “Already sharp” state on the progress control',
       'already sharp' in (skip.get('progText') or '').lower() and skip.get('progSharp') is True, skip)

    # Realistic 1988x3056 source, displayed at a 13" iPad page size (~840 CSS px wide) — also already sharp
    pg.evaluate(fill_canvas_js(1988,3056))
    real=pg.evaluate("""async()=>{
      const t0=performance.now();
      const r=await window.__cr.upscale.processCanvas(window.__benchC, {cssW:840});
      return {skipped:!!r.skipped, alreadySharp:!!r.alreadySharp, wall:Math.round(performance.now()-t0),
        aiW:r.aiW, aiH:r.aiH, tiles:r.tiles||0};
    }""")
    print('SKIP 1988x3056 cssW=840', json.dumps(real), flush=True)
    ok('a 1988×3056 page shown at iPad screen size is skipped as already sharp (was %.1fs on v81)'%BEFORE['realistic_1988x3056_s'],
       real.get('skipped') is True and real.get('wall',9999)<1000 and real.get('tiles')==0, real)

    # A softer page that does need work: 500x750 source, 840 CSS wide @2x = 1680x2520 target
    pg.evaluate("window.__crTileLog=[]")
    pg.evaluate(fill_canvas_js(500,750))
    t0=time.time()
    soft=pg.evaluate("""async()=>{
      const t0=performance.now();
      let sawProg=false, progTexts=[];
      const iv=setInterval(()=>{
        const el=document.getElementById('upProg');
        if(el && !el.hidden){ sawProg=true; progTexts.push((el.querySelector('.upprog-txt')||{}).textContent||''); }
      }, 30);
      const r=await window.__cr.upscale.processCanvas(window.__benchC, {cssW:840});
      clearInterval(iv);
      const log=window.__crTileLog||[];
      const tiles=log.filter(x=>x.tile);
      const first=tiles[0]?Math.round(tiles[0].t-(tiles[0].t- (r.firstMs||0))):r.firstMs;
      const el=document.getElementById('upProg');
      return {aiW:r.aiW, aiH:r.aiH, aiMs:r.aiMs, firstMs:r.firstMs, tiles:r.tiles, inW:r.inW, inH:r.inH,
        skipped:!!r.skipped, backend:r.backend, wall:Math.round(performance.now()-t0),
        nTileMsgs:tiles.length, firstTileAt:tiles[0]?Math.round(tiles[0].firstMs||r.firstMs):r.firstMs,
        sawProg, progTexts:progTexts.slice(0,8),
        hiddenAfter:el?el.hidden||!el.classList.contains('on'):true};
    }""")
    soft['wallSec']=round(time.time()-t0,2)
    print('SOFT 500x750→screen', json.dumps(soft), flush=True)
    notes['soft']=soft
    ok('a soft page is right-sized (input ≈ screen/4, output ≈ screen) and finishes far faster than a v81 full-page run',
       soft.get('skipped') is False
       and 1600<= (soft.get('aiW') or 0) <=1760 and 2400<= (soft.get('aiH') or 0) <=2640
       and 400<= (soft.get('inW') or 0) <=450 and 600<= (soft.get('inH') or 0) <=660
       and (soft.get('tiles') or 99)<=20
       and (soft.get('aiMs') or 9e9) < BEFORE['typical_1680x2520_s']*1000*0.4, soft)
    ok('first visible tile arrives within two seconds',
       (soft.get('firstMs') or 9e9) < 2000 and (soft.get('nTileMsgs') or 0)>=1, soft)
    ok('a tiny progress ring / percent appears while the page is processing',
       soft.get('sawProg') is True and any(re.search(r'\d', t or '') for t in (soft.get('progTexts') or [])), soft)

    # Medium page without cssW still 2x, but with fewer/smaller tiles than v81
    pg.evaluate(fill_canvas_js(512,768))
    med=pg.evaluate("""async()=>{
      const r=await window.__cr.upscale.processCanvas(window.__benchC);
      return {aiW:r.aiW, aiH:r.aiH, aiMs:r.aiMs, firstMs:r.firstMs, tiles:r.tiles, inW:r.inW, inH:r.inH, skipped:!!r.skipped};
    }""")
    print('MED 512x768 default-2x', json.dumps(med), flush=True)
    ok('a 512×768 hook run still returns 2x, and is faster than the v81 18.5s baseline (right-sized input)',
       med.get('aiW')==1024 and med.get('aiH')==1536 and med.get('skipped') is False
       and (med.get('aiMs') or 9e9) < BEFORE['medium_512x768_s']*1000*0.7, med)

    # Turn smoothness: import the lettering pdf, turn while AI is pending on a soft page
    # (keep this light — we already know the pause-during-turn path from v78)
    # Use processCanvas path is enough for speed; still do a reader turn if we can import.
    # Load lettering and open it.
    try:
        pg.evaluate("window.__crSplashHide&&window.__crSplashHide(true)")
        with open(LETTERING,'rb') as f: data=f.read()
        pg.evaluate("""async (b64)=>{
          const bin=atob(b64), arr=new Uint8Array(bin.length);
          for(let i=0;i<bin.length;i++) arr[i]=bin.charCodeAt(i);
          const file=new File([arr],'Lettering_Lowres_01.pdf',{type:'application/pdf'});
          if(window.__crImportFiles) return window.__crImportFiles([file]);
          // fallback: use Drive-less import if the shelf exposes it
          const ev=new Event('change'); 
          return {ok:false, n:arr.length};
        }""", __import__('base64').b64encode(data).decode())
    except Exception as e:
        print('import skip', e, flush=True)

    # Direct turn-smoothness check: while a soft AI job is in flight, a go() setup stays cheap
    # if reader isn't open, just assert paused() during a fake turn flag if available.
    # v78-style: measure that send/paint path yields when isTurning().
    turn=pg.evaluate("""()=>({
      hasGo:typeof window.__cr.go==='function',
      paused:!!(window.__cr.upscale&&window.__cr.upscale.paused()),
      fallback:window.__cr.upscale.fallback()
    })""")
    ok('AI did not latch a fallback after the speed-path runs',
       turn.get('fallback') is False, turn)

    # Save after-numbers
    notes['before']=BEFORE
    notes['after']={'hook':hook,'skip':skip,'real':real,'soft':soft,'med':med}
    with open(os.path.join(SH,'v82-ai-after.json'),'w') as f: json.dump(notes,f,indent=2)

    if errors:
        for e in errors: print('PAGEERROR', e, flush=True)
        ok('no page errors', False, errors[:4])
    else:
        ok('no page errors', True)

    ctx.close(); b.close()

failed=sum(1 for x in res if not x)
print(f'\n{len(res)-failed}/{len(res)} passed, {failed} failed  [{ENG}]', flush=True)
print('BEFORE (v81 wasm, warm): 1988x3056=%.1fs  1680x2520=%.1fs  512x768=%.1fs'%(BEFORE['realistic_1988x3056_s'],BEFORE['typical_1680x2520_s'],BEFORE['medium_512x768_s']), flush=True)
sys.exit(1 if failed else 0)
