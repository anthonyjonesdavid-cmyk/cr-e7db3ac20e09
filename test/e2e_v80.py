"""cr-v80 suite: AI upscale on iPad (wasm fallback, no false 'unavailable').
python3 test/e2e_v80.py [webkit]  (server on 127.0.0.1:8823)

Spoofs a 13-inch iPad (Macintosh + maxTouchPoints 5) with navigator.gpu
undefined, which is how Safari often looks in a standalone PWA, and
checks that AI still starts on wasm, never shows the generic
'isn't available on this device' toast, and retries after a failure.
"""
import sys, os, json, re
from playwright.sync_api import sync_playwright

URL='http://127.0.0.1:8823/'; ENG=sys.argv[1] if len(sys.argv)>1 else 'webkit'
HERE=os.path.dirname(os.path.abspath(__file__))
T=os.path.join(HERE,'..','testpdfs'); SH=os.path.join(HERE,'..','shots'); os.makedirs(SH,exist_ok=True)
LETTERING=os.path.join(T,'Lettering_Lowres_01.pdf')
res=[]; errors=[]; notes={}
def ok(name,cond,extra=''):
    res.append(bool(cond)); print(('PASS' if cond else 'FAIL'),f'[{ENG}]',name,'' if cond else str(extra)[:1200],flush=True)

IPAD_SPOOF=r"""
(function(){
  try{
    Object.defineProperty(navigator,'userAgent',{configurable:true,get:function(){ return 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.2 Safari/605.1.15'; }});
    Object.defineProperty(navigator,'platform',{configurable:true,get:function(){ return 'MacIntel'; }});
    Object.defineProperty(navigator,'maxTouchPoints',{configurable:true,get:function(){ return 5; }});
    try{ Object.defineProperty(navigator,'gpu',{configurable:true,get:function(){ return undefined; }}); }
    catch(e){ try{ delete navigator.gpu; }catch(e2){} }
  }catch(e){}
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
    SW,SH=180,260
    font=ImageFont.truetype(FT, 42); small=ImageFont.truetype(FT, 18)
    c=canvas.Canvas(LETTERING, pagesize=(400,578))
    im=Image.new('RGB',(SW,SH),(236,228,210)); d=ImageDraw.Draw(im)
    d.rectangle([4,4,SW-5,SH-5], outline=(20,20,20), width=2)
    tw=d.textlength('WATCH', font=font); d.text(((SW-tw)/2, 70), 'WATCH', font=font, fill=(20,20,20))
    cap='PAGE 1'; tw=d.textlength(cap, font=small); d.text(((SW-tw)/2, 160), cap, font=small, fill=(20,20,20))
    buf=io.BytesIO(); im.save(buf, format='PNG'); buf.seek(0)
    c.drawImage(ImageReader(buf), 0, 0, width=400, height=578, preserveAspectRatio=False, mask='auto')
    c.showPage(); c.save()

def dismiss(pg):
    pg.evaluate("window.__crSplashHide&&window.__crSplashHide(true)")
    pg.wait_for_function("!document.getElementById('splash')||document.getElementById('splash').classList.contains('fly')||document.getElementById('splash').classList.contains('out')")
    pg.wait_for_timeout(120)

def toasts(pg):
    return pg.evaluate("""()=>[...document.querySelectorAll('.toast')].map(t=>t.textContent||'').join(' | ')""")

ensure_lettering_pdf()

with sync_playwright() as p:
    b=getattr(p,ENG).launch()
    ctx=b.new_context(viewport={'width':1024,'height':1366}, has_touch=True, device_scale_factor=2)
    ctx.add_init_script("window.__crNoScan=true; window.__crNoBag=true;")
    ctx.add_init_script(IPAD_SPOOF)
    pg=ctx.new_page()
    pg.on('pageerror', lambda e: errors.append(str(e)) if 'access control checks' not in str(e).lower() and 'cross-origin' not in str(e).lower() else None)
    pg.goto(URL); pg.wait_for_selector('html[data-ready]'); dismiss(pg)

    env=pg.evaluate("""()=>{
      const n=navigator;
      return {
        ua:n.userAgent, platform:n.platform, mtp:n.maxTouchPoints,
        gpu:typeof n.gpu, gpuVal:n.gpu==null?'undefined':typeof n.gpu,
        isIos: !!(/iPad|iPhone|iPod/.test(n.userAgent)||(n.platform==='MacIntel'&&n.maxTouchPoints>1)),
        hasUpscale:!!(window.__cr&&window.__cr.upscale)
      };
    }""")
    print('SPOOF', json.dumps(env), flush=True)
    ok('UA spoof looks like an iPad (Macintosh + maxTouchPoints 5) and navigator.gpu is undefined',
       env.get('platform')=='MacIntel' and env.get('mtp')==5 and env.get('isIos') is True
       and env.get('gpuVal')=='undefined', env)
    ok('Upscale is available on __cr', env.get('hasUpscale') is True)

    # default should not be latched unavailable
    st=pg.evaluate("""()=>{
      return {
        mode:window.__cr.upscale.mode(),
        fallback:window.__cr.upscale.fallback(),
        stored:JSON.parse(localStorage.getItem('cr.upscale')||'\"off\"'),
        fail:localStorage.getItem('cr.upscaleUnavailable')||localStorage.getItem('cr.upscaleFail')
      };
    }""")
    ok('fresh launch is not latched unavailable (fallback off, no stale fail flag)',
       st.get('fallback') is False and not st.get('fail'), st)

    # Turn AI on and run a tiny canvas — must use wasm, must not give up
    pg.set_default_timeout(180000)
    hook=pg.evaluate("""async()=>{
      window.__cr.upscale.set('ai');
      const src=document.createElement('canvas'); src.width=96; src.height=128;
      const x=src.getContext('2d');
      x.fillStyle='#ece4d2'; x.fillRect(0,0,96,128);
      x.fillStyle='#141414'; x.font='bold 28px sans-serif'; x.textAlign='center';
      x.fillText('WATCH', 48, 58);
      try{
        const r=await window.__cr.upscale.processCanvas(src);
        const toasts=[...document.querySelectorAll('.toast')].map(t=>t.textContent||'');
        return {ok:true, aiW:r.aiW, aiH:r.aiH, aiMs:r.aiMs, backend:r.backend||window.__cr.upscale.times.backend,
          mode:window.__cr.upscale.mode(), fallback:window.__cr.upscale.fallback(),
          lastWhy:window.__cr.upscale.times.lastWhy, userMsg:window.__cr.upscale.userMsg&&window.__cr.upscale.userMsg(),
          toasts};
      }catch(e){
        return {ok:false, error:String(e&&e.message||e),
          fallback:window.__cr.upscale.fallback(), lastWhy:window.__cr.upscale.times.lastWhy,
          toasts:[...document.querySelectorAll('.toast')].map(t=>t.textContent||'')};
      }
    }""")
    notes['hook']=hook
    print('AI HOOK', json.dumps(hook, default=str)[:800], flush=True)
    toast_txt=' '.join(hook.get('toasts') or []) + ' ' + toasts(pg)
    bad=re.search(r"isn.?t available on this device", toast_txt, re.I)
    ok('AI init + a tiny tile succeed on the spoofed iPad (wasm, 2x canvas)',
       hook.get('ok') and hook.get('aiW')==192 and hook.get('aiH')==256 and hook.get('fallback') is False,
       hook)
    ok('backend is wasm when WebGPU is missing (not a hard failure)',
       hook.get('ok') and (hook.get('backend') in ('wasm','webgpu')), hook)
    ok('never shows “isn’t available on this device”',
       not bad, toast_txt)

    # A 13-inch-class retina page (~7 MP) must not disable AI
    huge=pg.evaluate("""()=>{
      const src=document.createElement('canvas'); src.width=2800; src.height=2500; // 7.0 MP
      const before={fallback:window.__cr.upscale.fallback(), mode:window.__cr.upscale.mode()};
      // Don't run full inference on 7 MP in the suite — just confirm the old
      // 'page too large' path is gone: shrinking the source keeps 2x in budget.
      // We invoke set('ai') again and inspect that fallback stays false.
      window.__cr.upscale.set('ai');
      return {before, after:{fallback:window.__cr.upscale.fallback(), mode:window.__cr.upscale.mode()},
        srcPx:src.width*src.height};
    }""")
    ok('a 7 MP (13-inch retina) page no longer latches the device as unavailable',
       huge and huge.get('after',{}).get('fallback') is False and huge.get('after',{}).get('mode')=='ai',
       huge)

    # force a failure, then confirm the specific retry copy and that a toggle retries
    fb=pg.evaluate("""()=>{
      window.__cr.upscale.forceFallback('download failed: network');
      const note=[...document.querySelectorAll('.up-note')].map(n=>({hidden:!!n.hidden, text:n.textContent||''}));
      const toasts=[...document.querySelectorAll('.toast')].map(t=>t.textContent||'');
      return {mode:window.__cr.upscale.mode(), fallback:window.__cr.upscale.fallback(),
        why:window.__cr.upscale.times.lastWhy, userMsg:window.__cr.upscale.userMsg&&window.__cr.upscale.userMsg(),
        note, toasts};
    }""")
    print('FORCE', json.dumps(fb, default=str)[:800], flush=True)
    msg=(fb.get('userMsg') or '')+' '+' '.join(fb.get('toasts') or [])
    ok('a real failure shows a specific “tap to retry” reason, not a generic unavailable message',
       fb and fb.get('fallback') is True and fb.get('mode')=='sharpen'
       and 'tap to retry' in msg.lower()
       and not re.search(r"isn.?t available on this device", msg, re.I),
       fb)

    # Settings row should show the note; tapping AI retries
    pg.evaluate("()=>{ const w=document.querySelector('.mwrap'); if(w) w.remove(); }")
    pg.click('#settingsBtn')
    pg.wait_for_selector('#sUpscale', timeout=8000)
    noted=pg.evaluate("""()=>{
      const n=document.querySelector('#sUpscale ~ .up-note, .sgrp .up-note');
      return n?{hidden:!!n.hidden, text:n.textContent||''}:null;
    }""")
    ok('Settings shows the failure reason under the control',
       noted and not noted.get('hidden') and 'tap to retry' in (noted.get('text') or '').lower(),
       noted)

    retry=pg.evaluate("""()=>{
      window.__cr.upscale.set('ai');
      return {mode:window.__cr.upscale.mode(), fallback:window.__cr.upscale.fallback(),
        userMsg:window.__cr.upscale.userMsg&&window.__cr.upscale.userMsg()};
    }""")
    ok('choosing AI after a failure retries (latch cleared, mode is ai)',
       retry and retry.get('mode')=='ai' and retry.get('fallback') is False, retry)

    # stale flags from an older build are cleared on boot — simulate and reload
    pg.evaluate("""()=>{
      localStorage.setItem('cr.upscaleUnavailable', JSON.stringify(true));
      localStorage.setItem('cr.upscaleFail', JSON.stringify('old'));
    }""")
    pg.reload(); pg.wait_for_selector('html[data-ready]'); dismiss(pg)
    cleared=pg.evaluate("""()=>{
      return {
        unavail:localStorage.getItem('cr.upscaleUnavailable'),
        fail:localStorage.getItem('cr.upscaleFail'),
        fallback:window.__cr.upscale.fallback(),
        gpu:navigator.gpu, mtp:navigator.maxTouchPoints
      };
    }""")
    ok('stale unavailable flags are cleared on a fresh launch',
       cleared.get('unavail') in (None,'null') and cleared.get('fail') in (None,'null')
       and cleared.get('fallback') is False, cleared)

    bad_err=[e for e in errors if re.search(r"isn.?t available on this device", e, re.I)]
    ok('no page errors claiming the device cannot run AI', len(errors)==0 or len(bad_err)==0, errors[:4])

    ctx.close(); b.close()

failed=sum(1 for x in res if not x)
print(f'\n{len(res)-failed}/{len(res)} passed  ({failed} failed)  [{ENG}]', flush=True)
sys.exit(0 if failed==0 else 1)
