"""cr-v94 suite: no RTL toggle (always LTR); Width starts on the selected issue only, with an end-of-issue choice.
python3 test/e2e_v94.py [webkit]  (server on 127.0.0.1:8823)
"""
import sys, os, json
from playwright.sync_api import sync_playwright

URL='http://127.0.0.1:8823/'; ENG=sys.argv[1] if len(sys.argv)>1 else 'webkit'
HERE=os.path.dirname(os.path.abspath(__file__))
SH=os.path.join(HERE,'..','shots'); os.makedirs(SH,exist_ok=True)
PDFDIR=os.path.join(HERE,'..','testpdfs')
LTR_PDF=os.path.join(PDFDIR,'Turn_LTR_01.pdf'); LTR_TITLE='Turn LTR 01'
SERIES=[f'Scroll Jump 0{i}' for i in range(1,6)]
res=[]; errors=[]
def ok(name,cond,extra=''):
    res.append(bool(cond)); print(('PASS' if cond else 'FAIL'),f'[{ENG}]',name,'' if cond else str(extra)[:1600],flush=True)

def ensure_pdfs():
    os.makedirs(PDFDIR, exist_ok=True)
    from reportlab.pdfgen import canvas
    from reportlab.lib.pagesizes import letter
    w,h=letter
    if not os.path.isfile(LTR_PDF):
        c=canvas.Canvas(LTR_PDF, pagesize=letter)
        for i in range(1,9):
            c.setFillColorRGB(0.94,0.94,0.90); c.rect(0,0,w,h,fill=1,stroke=0)
            c.setFillColorRGB(0.12,0.12,0.14); c.setFont('Helvetica-Bold', 72)
            c.drawCentredString(w/2, h/2+20, f'PAGE {i}')
            c.setFont('Helvetica', 18); c.drawCentredString(w/2, h/2-40, LTR_TITLE)
            c.showPage()
        c.save()
    paths=[]
    for i,title in enumerate(SERIES,1):
        path=os.path.join(PDFDIR, f'Scroll_Jump_0{i}.pdf')
        paths.append(path)
        if os.path.isfile(path): continue
        c=canvas.Canvas(path, pagesize=letter)
        for p in range(1,5):
            c.setFillColorRGB(0.16+i*0.06, 0.18, 0.32-i*0.03); c.rect(0,0,w,h,fill=1,stroke=0)
            c.setFillColorRGB(1,1,1); c.setFont('Helvetica-Bold', 56)
            c.drawCentredString(w/2, h/2+24, title)
            c.setFont('Helvetica-Bold', 36)
            c.drawCentredString(w/2, h/2-40, f'PAGE {p}')
            c.showPage()
        c.save()
    return paths

IPAD=r"""
(function(){ try{
  Object.defineProperty(navigator,'userAgent',{configurable:true,get:function(){ return 'Mozilla/5.0 (iPad; CPU OS 18_2 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.2 Mobile/15E148 Safari/604.1'; }});
  Object.defineProperty(navigator,'platform',{configurable:true,get:function(){ return 'MacIntel'; }});
  Object.defineProperty(navigator,'maxTouchPoints',{configurable:true,get:function(){ return 5; }});
  try{ Object.defineProperty(navigator,'standalone',{configurable:true,get:function(){ return true; }}); }catch(e){}
  const mm=window.matchMedia;
  window.matchMedia=function(q){ const m=mm.call(window,q); if(/display-mode:\s*standalone/.test(q)){ return {matches:true, media:q, onchange:null, addListener:function(){}, removeListener:function(){}, addEventListener:function(){}, removeEventListener:function(){}, dispatchEvent:function(){return false;}}; } return m; };
}catch(e){} })();
"""

def dismiss(pg):
    pg.evaluate("window.__crSplashHide&&window.__crSplashHide(true)")
    pg.evaluate("()=>window.__crSplashDone||Promise.resolve()")
    try: pg.wait_for_function("!document.getElementById('splash')", timeout=8000)
    except Exception: pass
    pg.wait_for_timeout(80)

def wait_painted(pg,t=60000):
    pg.wait_for_function("""()=>{
      const cs=[...document.querySelectorAll('.view .pg canvas, #stage .pg canvas')];
      if(!cs.length) return false;
      return cs.some(c=>c.width>10&&c.height>10);
    }""",timeout=t)

def close_reader(pg):
    pg.evaluate("()=>{ const b=document.getElementById('rBack'); if(b&&!document.getElementById('reader').classList.contains('hidden')) b.click(); }")
    pg.wait_for_timeout(150)

def open_title(pg, title, fit=False):
    close_reader(pg)
    pg.click('#tabs [data-tab=library]', force=True); pg.wait_for_timeout(100)
    pg.locator(f'.lc[data-title="{title}"]').click(); pg.wait_for_selector('#reader:not(.hidden)')
    if fit:
        pg.wait_for_function("document.getElementById('stage')&&document.getElementById('stage').classList.contains('fitw')", timeout=30000)
        pg.wait_for_function("document.querySelector('#stage.fitw .pg')", timeout=30000)
    else:
        wait_painted(pg)

def wait_idle(pg,t=4000):
    try:
        pg.wait_for_function("()=>!window.__cr.animating && !window.__cr.flip && !document.querySelector('.flip')", timeout=t)
    except Exception:
        pass

def mark_rtl_saved(pg):
    return pg.evaluate("""async ()=>{
      const cs=window.__cr.comics||[];
      const c=cs.find(x=>x.title==='Turn LTR 01')||cs[0];
      if(!c) return {ok:false};
      c.rtl=true;
      await new Promise((res,rej)=>{
        const r=indexedDB.open('comic-reader');
        r.onerror=()=>rej(r.error);
        r.onsuccess=()=>{
          const d=r.result, t=d.transaction('comics','readwrite');
          t.objectStore('comics').put(c);
          t.oncomplete=()=>{ d.close(); res(); };
          t.onerror=()=>rej(t.error);
        };
      });
      return {ok:true,id:c.id,rtl:!!c.rtl};
    }""")

def set_width(pg, on=True, page=None, title=None):
    pg.evaluate("""(o)=>{
      localStorage.setItem('cr.fitWidth', JSON.stringify(!!o.on));
      localStorage.setItem('cr.pageTurn', JSON.stringify('swipe'));
      localStorage.setItem('cr.inks', JSON.stringify(false));
      if(o.page!=null && o.title){
        const c=(window.__cr.comics||[]).find(x=>x.title===o.title);
        if(c){ c.page=o.page; c.progress=(o.page+1)/Math.max(1,c.pages||4); }
      }
    }""", {'on':on,'page':page,'title':title})

def bar_info(pg):
    return pg.evaluate("""()=>{
      const top=document.getElementById('rtop');
      const rtl=document.getElementById('rRtl');
      const spread=document.getElementById('rSpread');
      const fit=document.getElementById('rFit');
      const txt=(top&&top.innerText)||'';
      const vis=e=>{
        if(!e) return null;
        const cs=getComputedStyle(e); if(cs.display==='none'||cs.visibility==='hidden') return {ok:false,hidden:true,t:(e.innerText||'').trim()};
        const b=e.getBoundingClientRect();
        return {ok:b.width>0&&b.height>0, hidden:false, x:b.x,y:b.y,w:b.width,h:b.height,t:(e.innerText||'').trim()};
      };
      const s=vis(spread), f=vis(fit);
      const gap=(s&&s.ok&&f&&f.ok)?(f.x-(s.x+s.w)):null;
      return {
        hasRtl:!!rtl, rtlVisible:!!(rtl&&rtl.offsetParent),
        text:txt, hasRtlWord:/RTL/i.test(txt),
        spread:s, fit:f, gap,
        rtlFlag:!!(window.__cr&&window.__cr.R&&window.__cr.R.rtl),
        savedRtl:!!((window.__cr.comics||[]).find(x=>x.title==='Turn LTR 01')||{}).rtl,
        vi:window.__cr.R.vi, n:window.__cr.R.n, first:(window.__cr.R.views[window.__cr.R.vi]||[])[0]
      };
    }""")

def main():
    series_pdfs=ensure_pdfs()
    with sync_playwright() as p:
        b=getattr(p,ENG).launch()
        ctx=b.new_context(viewport={'width':1024,'height':1366}, has_touch=True, device_scale_factor=2)
        ctx.add_init_script("window.__crNoScan=true; window.__crNoBag=true;")
        ctx.add_init_script(IPAD)
        pg=ctx.new_page()
        pg.on('pageerror', lambda e: errors.append(str(e)) if 'access control checks' not in str(e).lower() and 'cross-origin' not in str(e).lower() else None)
        pg.goto(URL); pg.wait_for_selector('html[data-ready]'); dismiss(pg)
        pg.set_default_timeout(180000)
        pg.set_input_files('#fileIn', [LTR_PDF]+series_pdfs)
        pg.wait_for_function("""()=>['Turn LTR 01','Scroll Jump 01','Scroll Jump 05'].every(t=>[...document.querySelectorAll('#libGrid .lc')].some(e=>e.dataset.title==t)) && !document.querySelector('.toast .tb')""", timeout=180000)

        # ---------- RTL removed; always LTR ----------
        marked=mark_rtl_saved(pg)
        print('MARKED', json.dumps(marked), flush=True)
        ok('test comic can have a leftover rtl flag saved (from before v94)', marked.get('ok') and marked.get('rtl') is True, marked)

        pg.reload(); pg.wait_for_selector('html[data-ready]'); dismiss(pg)
        set_width(pg, False)
        open_title(pg, LTR_TITLE)
        pg.evaluate("()=>window.__cr.toggleUI(true)")
        pg.wait_for_timeout(200)
        bar=bar_info(pg)
        print('BAR PORT', json.dumps(bar), flush=True)
        ok('reader top bar has no RTL button', not bar['hasRtl'] and not bar['rtlVisible'] and not bar['hasRtlWord'], bar)
        ok('Width button is still in the top bar', bar['fit'] and bar['fit']['ok'] and 'Width' in (bar['fit']['t'] or ''), bar)
        ok('saved RTL on the comic is ignored: reading direction stays LTR (R.rtl is false)',
           bar['rtlFlag'] is False and bar['savedRtl'] is True, bar)

        before=pg.evaluate("()=>({vi:window.__cr.R.vi, first:(window.__cr.R.views[window.__cr.R.vi]||[]).filter(x=>x!=null)[0]})")
        pg.keyboard.press('ArrowRight'); wait_idle(pg); wait_painted(pg)
        after_r=pg.evaluate("()=>({vi:window.__cr.R.vi, first:(window.__cr.R.views[window.__cr.R.vi]||[]).filter(x=>x!=null)[0]})")
        print('TURN_RIGHT', json.dumps({'before':before,'after':after_r}), flush=True)
        ok('ArrowRight turns forward in LTR (next page / next view)',
           after_r['vi']>before['vi'] or (after_r['first'] is not None and before['first'] is not None and after_r['first']>before['first']),
           {'before':before,'after':after_r})
        pg.keyboard.press('ArrowLeft'); wait_idle(pg); wait_painted(pg)
        after_l=pg.evaluate("()=>({vi:window.__cr.R.vi, first:(window.__cr.R.views[window.__cr.R.vi]||[]).filter(x=>x!=null)[0]})")
        print('TURN_LEFT', json.dumps({'from':after_r,'after':after_l}), flush=True)
        ok('ArrowLeft turns backward in LTR (previous page / previous view)',
           after_l['vi']==before['vi'] or (after_l['first']==before['first']),
           {'from':after_r,'after':after_l,'start':before})

        # Landscape: 1 page + Width visible, no RTL gap (matches the reader's top-bar screenshot)
        pg.set_viewport_size({'width':1366,'height':1024}); pg.wait_for_timeout(400)
        pg.evaluate("()=>window.__cr.toggleUI(true)"); pg.wait_for_timeout(200)
        barL=bar_info(pg)
        print('BAR LAND', json.dumps(barL), flush=True)
        ok('in landscape, 1 page and Width sit next to each other with no leftover RTL gap',
           barL['spread'] and barL['spread']['ok'] and '1 page' in (barL['spread']['t'] or '')
           and barL['fit'] and barL['fit']['ok'] and 'Width' in (barL['fit']['t'] or '')
           and barL['gap'] is not None and 0<=barL['gap']<=16
           and not barL['hasRtl'] and not barL['hasRtlWord'], barL)
        shot=os.path.join(SH,'webkit-v94-reader-topbar.png')
        pg.screenshot(path=shot)
        ok('reader top bar screenshot written', os.path.isfile(shot), shot)

        close_reader(pg)
        pg.set_viewport_size({'width':1024,'height':1366}); pg.wait_for_timeout(200)
        pg.click('#tabs [data-tab=library]', force=True); pg.wait_for_timeout(120)
        pg.locator(f'.lc[data-title="{LTR_TITLE}"]').click(button='right')
        pg.wait_for_selector('#aEdit'); pg.click('#aEdit'); pg.wait_for_selector('#eTitle')
        edit=pg.evaluate("""()=>{
          const rtl=document.getElementById('eRtl');
          const box=document.querySelector('.mwrap');
          const txt=(box&&box.innerText)||'';
          return {hasERtl:!!rtl, hasManga:/right-to-left|manga|\\bRTL\\b/i.test(txt), hasTitle:!!document.getElementById('eTitle')};
        }""")
        print('EDIT', json.dumps(edit), flush=True)
        ok('Edit comic sheet has no Right-to-left / manga option',
           edit['hasTitle'] and not edit['hasERtl'] and not edit['hasManga'], edit)
        pg.evaluate("()=>{ document.querySelectorAll('.mwrap').forEach(e=>e.remove()); }")
        pg.wait_for_timeout(80)

        pg.click('#settingsBtn', force=True); pg.wait_for_selector('#sAddComics')
        st=pg.evaluate("""()=>{
          const box=document.querySelector('.mwrap');
          const txt=(box&&box.innerText)||'';
          return {open:!!box && !!document.getElementById('sAddComics'), hasRtl:/right-to-left|manga|\\bRTL\\b/i.test(txt)};
        }""")
        print('SETTINGS', json.dumps(st), flush=True)
        ok('Settings has no RTL option', st['open'] and not st['hasRtl'], st)
        pg.evaluate("()=>{ document.querySelectorAll('.mwrap').forEach(e=>e.remove()); }")
        pg.wait_for_timeout(80)

        # ---------- Width: start only on the selected issue; no upward chain / jump ----------
        set_width(pg, True, page=0, title='Scroll Jump 04')
        open_title(pg, 'Scroll Jump 04', fit=True)
        pg.wait_for_timeout(300)
        start=pg.evaluate("""()=>{
          const st=document.getElementById('stage');
          const pgs=[...document.querySelectorAll('#stage.fitw .pg')];
          const first=pgs.find(d=>!d.dataset.end && d.dataset.p!=null);
          const above=first?pgs.filter(d=>d!==first && d.offsetTop<first.offsetTop):[];
          const chain=(window.__cr.fitStats().chain||[]).map(x=>x.title);
          return {
            title:window.__cr.R.comic&&window.__cr.R.comic.title,
            chain, nChain:chain.length,
            firstCid:first&&first.dataset.cid, firstP:first&&+first.dataset.p,
            comicId:window.__cr.R.comic&&window.__cr.R.comic.id,
            above:above.map(d=>({cid:d.dataset.cid,p:+d.dataset.p,end:!!d.dataset.end,top:d.offsetTop})),
            scrollTop:st.scrollTop, firstTop:first&&first.offsetTop,
            cur:window.__cr.fit&&window.__cr.fit.cur
          };
        }""")
        print('WIDTH START', json.dumps(start), flush=True)
        ok('Width mode opens only the selected issue, with no previous issues attached above page 1',
           start.get('title')=='Scroll Jump 04' and start.get('nChain')==1 and start.get('chain')==['Scroll Jump 04']
           and start.get('firstP')==0 and start.get('firstCid')==start.get('comicId')
           and not start.get('above')
           and (start.get('scrollTop') or 0)<=(start.get('firstTop') or 0)+2,
           start)

        # Try to scroll up / stay at the top: must not prepend earlier issues or jump 3-4 back
        jumped=pg.evaluate("""async ()=>{
          const st=document.getElementById('stage');
          const startTitle=window.__cr.R.comic&&window.__cr.R.comic.title;
          const titles=[];
          for(let i=0;i<30;i++){
            st.scrollTop=0;
            await new Promise(r=>setTimeout(r,40));
            titles.push({
              title:window.__cr.R.comic&&window.__cr.R.comic.title,
              chain:(window.__cr.fitStats().chain||[]).map(x=>x.title),
              cur:window.__cr.fit&&window.__cr.fit.cur,
              firstP:+((document.querySelector('#stage.fitw .pg:not([data-end])')||{}).dataset.p||0)
            });
          }
          const last=titles[titles.length-1];
          return {startTitle, last, jumped:titles.some(t=>t.title!==startTitle || (t.chain&&t.chain.length)!==1 || (t.chain&&t.chain[0])!==startTitle)};
        }""")
        print('WIDTH NO JUMP', json.dumps(jumped), flush=True)
        ok('scrolling up does not prepend earlier issues or jump to a different issue',
           jumped.get('jumped') is False and jumped.get('last') and jumped['last']['title']=='Scroll Jump 04'
           and jumped['last']['chain']==['Scroll Jump 04'] and jumped['last']['firstP']==0,
           jumped)

        # Saved mid-issue position still works, still no earlier issues above
        close_reader(pg)
        set_width(pg, True, page=2, title='Scroll Jump 04')
        # persist page to IDB so openReader sees it
        pg.evaluate("""async ()=>{
          const c=(window.__cr.comics||[]).find(x=>x.title==='Scroll Jump 04');
          if(!c) return;
          c.page=2; c.progress=0.75;
          await new Promise((res,rej)=>{ const r=indexedDB.open('comic-reader');
            r.onsuccess=()=>{ const d=r.result, t=d.transaction('comics','readwrite'); t.objectStore('comics').put(c); t.oncomplete=()=>{d.close();res();}; };
            r.onerror=()=>rej(r.error); });
        }""")
        open_title(pg, 'Scroll Jump 04', fit=True)
        pg.wait_for_timeout(350)
        mid=pg.evaluate("""()=>{
          const chain=(window.__cr.fitStats().chain||[]).map(x=>x.title);
          const pgs=[...document.querySelectorAll('#stage.fitw .pg:not([data-end])')];
          const other=pgs.filter(d=>d.dataset.cid!==(window.__cr.R.comic&&window.__cr.R.comic.id));
          return {title:window.__cr.R.comic&&window.__cr.R.comic.title, cur:window.__cr.fit&&window.__cr.fit.cur, chain, other:other.length, firstP:+(pgs[0]&&pgs[0].dataset.p)};
        }""")
        print('WIDTH SAVED', json.dumps(mid), flush=True)
        ok('saved reading position inside the selected issue still works, without earlier issues above it',
           mid.get('title')=='Scroll Jump 04' and mid.get('cur')==2 and mid.get('chain')==['Scroll Jump 04']
           and mid.get('other')==0 and mid.get('firstP')==0, mid)

        # ---------- End-of-issue choice, then Continue ----------
        close_reader(pg)
        set_width(pg, True, page=0, title='Scroll Jump 04')
        pg.evaluate("""async ()=>{
          const c=(window.__cr.comics||[]).find(x=>x.title==='Scroll Jump 04');
          if(!c) return;
          c.page=0; c.progress=0;
          await new Promise((res,rej)=>{ const r=indexedDB.open('comic-reader');
            r.onsuccess=()=>{ const d=r.result, t=d.transaction('comics','readwrite'); t.objectStore('comics').put(c); t.oncomplete=()=>{d.close();res();}; };
            r.onerror=()=>rej(r.error); });
        }""")
        open_title(pg, 'Scroll Jump 04', fit=True)
        end=pg.evaluate("""async ()=>{
          const st=document.getElementById('stage');
          for(let i=0;i<80;i++){
            const el=document.querySelector('#stage.fitw .pg.fit-end, #stage.fitw .pg[data-end="1"]');
            if(el){ st.scrollTop=Math.max(0, el.offsetTop-12); break; }
            st.scrollTop=st.scrollHeight;
            await new Promise(r=>setTimeout(r,60));
          }
          await new Promise(r=>setTimeout(r,200));
          const el=document.querySelector('#stage.fitw .pg.fit-end, #stage.fitw .pg[data-end="1"]');
          if(el) st.scrollTop=Math.max(0, el.offsetTop-8);
          await new Promise(r=>setTimeout(r,120));
          const btn=document.getElementById('fitEndNext'), lib=document.getElementById('fitEndLib');
          const br=btn&&btn.getBoundingClientRect(), lr=lib&&lib.getBoundingClientRect();
          const vis=r=>!!(r&&r.height>8&&r.bottom>0&&r.top<innerHeight);
          return {
            hasEnd:!!el, hasDiv:!!document.querySelector('#stage.fitw .fit-div'),
            chain:(window.__cr.fitStats().chain||[]).map(x=>x.title),
            title:window.__cr.R.comic&&window.__cr.R.comic.title,
            nextLabel:btn&&(btn.innerText||'').trim(), libLabel:lib&&(lib.innerText||'').trim(),
            nextVis:vis(br), libVis:vis(lr),
            kicker:el&&(el.querySelector('.fit-end-kicker')||{}).textContent
          };
        }""")
        print('END CARD', json.dumps(end), flush=True)
        ok('end of an issue shows Continue to the next issue and Back to Library, without auto-appending',
           end.get('hasEnd') and not end.get('hasDiv') and end.get('chain')==['Scroll Jump 04']
           and end.get('nextVis') and 'Continue to #5' in (end.get('nextLabel') or '')
           and end.get('libVis') and 'Back to Library' in (end.get('libLabel') or ''),
           end)
        endshot=os.path.join(SH,'webkit-v94-end-of-issue.png')
        pg.screenshot(path=endshot)
        ok('end-of-issue choice screenshot written', os.path.isfile(endshot), endshot)

        pg.click('#fitEndNext')
        pg.wait_for_function("document.querySelector('#stage.fitw .fit-div')", timeout=30000)
        pg.wait_for_timeout(350)
        cont=pg.evaluate("""async ()=>{
          const st=document.getElementById('stage');
          const div=document.querySelector('#stage.fitw .fit-div');
          const nxt=div&&div.nextElementSibling;
          if(nxt) st.scrollTop=nxt.offsetTop+Math.min(80, nxt.offsetHeight*0.15);
          await new Promise(r=>setTimeout(r,250));
          await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)));
          await new Promise(r=>setTimeout(r,200));
          const comics=window.__cr.comics||[];
          const a=comics.find(c=>c.title==='Scroll Jump 04');
          return {
            div:div&&div.textContent.trim(),
            chain:(window.__cr.fitStats().chain||[]).map(x=>x.title),
            title:window.__cr.R.comic&&window.__cr.R.comic.title,
            chrome:document.getElementById('rTitle')&&document.getElementById('rTitle').textContent,
            prevProgress:a&&a.progress,
            id:window.__cr.R.comic&&window.__cr.R.comic.id,
            hash:location.hash
          };
        }""")
        print('CONTINUE', json.dumps(cont), flush=True)
        ok('choosing Continue appends the next issue so you can keep scrolling into it',
           cont.get('div') and 'Scroll Jump 05' in (cont.get('div') or '')
           and cont.get('chain')==['Scroll Jump 04','Scroll Jump 05']
           and cont.get('title')=='Scroll Jump 05' and 'Scroll Jump 05' in (cont.get('chrome') or '')
           and (cont.get('prevProgress')==1),
           cont)

        ok('no page errors', not errors, errors)
        ctx.close(); b.close()

    failed=sum(1 for x in res if not x)
    print(f'{sum(res)}/{len(res)} passed', flush=True)
    sys.exit(1 if failed else 0)

if __name__=='__main__':
    main()
