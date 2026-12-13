"""Run the official DSH Web client in a dedicated macOS app window.
All requests, drafts and tool results use the real seven-turn Studio preset.
"""
import hashlib,os,re,sys,subprocess as sp,json,time,shutil,signal,contextlib
from pathlib import Path
from urllib.parse import urlparse
from prepare import root,take,here,state
from live_profile import home,dsh,workspace,small,body_px
from screen import waitfor,start,stop,out
from playwright.sync_api import sync_playwright
now=lambda:int(time.time()*1000)
read=lambda path:json.loads(path.read_text())
def write(path,data):
    t=path.with_suffix('.tmp')
    t.write_text(json.dumps(data,ensure_ascii=False))
    t.replace(path)
def log(text):
    print(time.strftime('%H:%M:%S'),text,flush=True)
def btn(page,pattern):
    return page.get_by_role('button',name=re.compile('^('+pattern+')$',re.I)).last
def sidebar(page):
    show=btn(page,'打开侧边栏|Open sidebar|Show sidebar|打開側邊欄')
    if show.is_visible():
        show.click()
        page.wait_for_timeout(750)
def new_in(page,name):
    row=page.locator('[data-row-key^="workspace:"]').filter(has_text=re.compile(name,re.I)).first
    row.hover()
    page.wait_for_timeout(300)
    return row.locator('button[aria-label*="新建会话"],button[aria-label*="new session" i],button[aria-label*="新增對話"]').last
def selected(page):
    return page.locator('[data-conversation-session]:visible').first.get_attribute('data-conversation-session')
def initialize(page):
    page.set_default_timeout(12500)
    wait=page.wait_for_timeout
    button=lambda pattern:page.get_by_role('button',name=re.compile('^('+pattern+')$',re.I)).last
    add=button("Add workspace|添加工作区|新增工作區|添加工作區")
    page.locator('button[aria-label]').first.wait_for(state='attached',timeout=60000)
    wait(1800)
    accept=button('Continue|继续|繼續')
    if accept.is_visible():
        accept.click()
        wait(1400)
    if page.get_by_text(re.compile('^(添加 API Key|Add API key|登录|Sign in)$',re.I)).first.is_visible():
        raise RuntimeError('DeepSeek authentication was not ready')
    sidebar(page)
    add.wait_for(state='visible',timeout=40000)
    log('Opening fresh workspace')
    add.click()
    button('编辑路径|Edit path|編輯路徑').click()
    field=page.locator('input[aria-label="编辑路径"],input[aria-label="Edit path" i],input[aria-label="編輯路徑"]').last
    field.fill(str(workspace)+'/')
    field.press('Enter')
    wait(1100)
    button('打开|Open|打開').click()
    wait(1500)
    sidebar(page)
    new_in(page,'默认工作区|Default workspace|預設工作區').click()
    wait(950)
    sidebar(page)
    page.mouse.move(14,60)
    sz=page.evaluate("getComputedStyle(document.body).getPropertyValue('--dsh-content-font-size').trim()")
    log('Harness content font '+sz)
    if sz!=str(body_px)+'px':raise RuntimeError('Harness font size did not apply')
    return selected(page)
def begin_session(page,old,event):
    wait=page.wait_for_timeout
    plus=new_in(page,'^workspace')
    plus.hover()
    wait(800)
    event('New session')
    plus.click(delay=220)
    wait(1350)
    if not selected(page) or selected(page)==old:raise RuntimeError('Wrong workspace selected')
    preset=page.locator('button[title*="预设"],button[title*="agent preset" i],button[title*="預設"]').last
    if not preset.count():
        preset=page.get_by_text(re.compile('^(标准模式|Standard mode|標準模式)$',re.I)).last
    event('Preset')
    preset.click(delay=190)
    wait(850)
    page.get_by_text('Acycle',exact=True).last.click()
    wait(1200)
    page.locator('[data-composer-seat] [contenteditable=true]').first.wait_for()
    collapse=btn(page,'收起侧边栏|Close sidebar|Hide sidebar|Collapse sidebar|收起側邊欄')
    if collapse.is_visible():
        event('Collapse sidebar')
        collapse.click(delay=180)
        wait(850)
    page.mouse.move(14,60)
    page.bring_to_front()
    target=hashlib.sha256(selected(page).encode()).hexdigest()
    for _ in range(45):
        for f in (root/'state/listeners').glob('*.json'):
            rec=read(f)
            if rec['id']==target and rec.get('empty') and 0<=now()-rec.get('ui',0)<2200:
                log('LIVE composer ready')
                return rec['id']
        wait(400)
    raise RuntimeError('No visible LIVE editor')
def activate(which,chrome,matlab,page,token=None):
    # Wait for the MATLAB event loop to raise / lower only the target figure(s).
    if token:
        receipt=state/'layers.txt'
        for _ in range(125):
            if receipt.exists() and receipt.read_text().strip()==token:break
            page.wait_for_timeout(60)
        else:raise RuntimeError('Acycle did not acknowledge the new window order')
    sp.run(['/usr/bin/osascript','-l','JavaScript',str(here/'front.js'),which,str(chrome.pid),str(matlab)],timeout=5,stdout=sp.DEVNULL,stderr=sp.DEVNULL,check=True)
    if which=='chat':
        page.bring_to_front()
        page.wait_for_function("document.visibilityState==='visible' && document.hasFocus()",timeout=4200)
    page.wait_for_timeout(280)
    if page.evaluate("document.visibilityState")!='visible':
        raise RuntimeError('Harness is no longer visible on the desktop')
def view_native(page):
    # Keep the actual wide image in view while reading the reply. The only UI
    # operation here is a scroll, and only if the composer hides part of it.
    for _ in range(16):
        box=page.evaluate("""() => {
          const pic=[...document.images].filter(im=>im.complete && im.naturalHeight>0 &&
            Math.abs(im.naturalWidth/im.naturalHeight-2.53)<.08 &&
            im.getBoundingClientRect().width>220).at(-1)
          if(!pic)return null
          const r=pic.getBoundingClientRect()
          if(r.top<86 || r.bottom>innerHeight-134)
            pic.scrollIntoView({block:'center',behavior:'smooth'})
          return [Math.round(r.width),Math.round(r.height)]
        }""")
        if box:return box
        page.wait_for_timeout(125)
    return None
def view_reading(page,answer):
    # Frame the actual final text even if Harness has scrolled to an image.
    # Read only text positions. Never edit the assistant's message or its DOM.
    prose=re.sub(r'!\[[^\]]*\]\([^)]*\)','',answer)
    prose=re.sub(r'\[([^\]]+)\]\([^)]*\)',r'\1',prose)
    prose=re.sub(r'(?m)^\s*(?:\d+[.)、]|[-*])\s*','',prose)
    locate=r"""answer => {
      const root=[...document.querySelectorAll('[data-conversation-session]')].find(x=>x.getBoundingClientRect().width)
      if(!root)return null
      const norm=s=>s.toLowerCase().replace(/[^0-9a-z\u4e00-\u9fff]/g,'')
      const text=norm(answer)
      if(text.length<14)return null
      const walk=document.createTreeWalker(root,NodeFilter.SHOW_TEXT),nodes=[]
      let shown='',node
      while((node=walk.nextNode())){
        const s=norm(node.textContent)
        if(!s||!node.parentElement?.getClientRects().length)continue
        const range=document.createRange()
        range.selectNodeContents(node)
        const rect=range.getBoundingClientRect()
        if(rect.height<1||rect.width<1)continue
        nodes.push({at:shown.length,top:rect.top,bottom:rect.bottom})
        shown+=s
      }
      const a=shown.lastIndexOf(text.slice(0,14)),b=shown.lastIndexOf(text.slice(-12))
      if(a<0)return null
      const first=nodes.findLast(n=>n.at<=a)
      const last=b<a?first:nodes.findLast(n=>n.at<=b+11)
      return [Math.round(first.top),Math.round(last.bottom)]
    }"""
    page.wait_for_timeout(900)
    pos=page.evaluate(locate,prose)
    for _ in range(2):
        if not pos or (pos[0]>=82 and pos[1]<=512):break
        page.mouse.move(420,288)
        page.mouse.wheel(0,pos[0]-96)
        page.wait_for_timeout(650)
        pos=page.evaluate(locate,prose)
    page.mouse.move(14,60)
    return pos

def set_max(page):
    trigger=page.locator('button[aria-haspopup="menu"]:visible').filter(has_text=re.compile('DeepSeek.*Flash',re.I)).last
    trigger.wait_for(timeout=6500)
    if re.search('Max',trigger.inner_text(),re.I):return True
    if not re.search('High',trigger.inner_text(),re.I):
        raise RuntimeError('Unexpected initial model effort.')
    def choose(item):
        item.hover(timeout=4000)
        page.wait_for_timeout(600)
        item.click(delay=180,timeout=5000)
        page.wait_for_timeout(800)
    choose(trigger)
    choose(page.get_by_role('menuitem').filter(has_text=re.compile('High',re.I)).last)
    choose(page.get_by_role('menuitemradio',name=re.compile('^Max$',re.I)).last)
    for _ in range(40):
        if re.search('Max',trigger.inner_text(),re.I):
            page.mouse.move(14,60)
            page.wait_for_timeout(850)
            return True
        page.wait_for_timeout(150)
    raise RuntimeError('Max effort not selected.')

def film(page,chrome,matlab,sid):
    recorder=start()
    ts=time.monotonic()
    events=[]
    def event(msg):
        t=round(time.monotonic()-ts,2)
        events.append([t,msg]);log(str(t)+' '+msg)
    try:
        page.wait_for_timeout(1700)
        if recorder.poll()!=None:raise RuntimeError('Screen recorder stopped early')
        waitfor(root/'capture.mp4',8)
        sid=begin_session(page,sid,event)
        claim_start=time.monotonic()
        t=now()
        write(root/'state/start.json',dict(id=sid,name=take.name,issued=t,deadline=t+20000,expires=t+1170000))
        last=None;focus=None;preview=None;reading_bounds={}
        while time.monotonic()-ts<1175:
            if recorder.poll()!=None:raise RuntimeError('Screen recorder ended before the take')
            if (state/'focus.json').exists():
                cmd=read(state/'focus.json')
                if cmd['token']!=focus:
                    activate(cmd['target'],chrome,matlab,page,cmd['token'])
                    focus=cmd['token']
                    event('Foreground '+cmd['target'])
                    write(state/'focused.json',cmd)
            if (state/'progress.json').exists():
                s=read(state/'progress.json')
                if s['time']!=last:
                    last=s['time']
                    event('Step '+str(s['index']+1)+' '+s['stage'])
                    if s['stage']=='effort':
                        assert set_max(page)
                        event('High to Max in Harness')
                        write(state/'max.json',dict(selected=True))
                    if s['stage']=='preview':
                        page.wait_for_timeout(500)
                        preview=view_native(page)
                        if preview:event('Native curves in chat')
                    if s['stage'] in ('explained','answered','summarized'):
                        name={'explained':'Reading','answered':'Followup','summarized':'Literature'}[s['stage']]
                        bounds=view_reading(page,read(take/'Results'/(name+'.json'))['answer'])
                        reading_bounds[name]=bounds
                        if bounds:
                            event(name+' positioned')
                            if bounds[1]>517:
                                page.wait_for_timeout(6800)
                                page.mouse.move(460,325)
                                page.mouse.wheel(0,min(bounds[1]-486,310))
                                page.mouse.move(14,60)
                                event(name+' continued')
                if s['stage']=='done':break
                if s['stage']=='failed':
                    detail=s['detail']
                    if 'http' not in detail and 'sk-' not in detail:log(detail[:120])
                    raise RuntimeError('Studio stopped')
            if time.monotonic()-claim_start>24 and not (state/'claimed').exists():raise RuntimeError('Session did not claim the take')
            page.wait_for_timeout(130)
        else:raise RuntimeError('Take timeout')
    finally:
        stop(recorder)
        write(out/'Timing.json',events)
        # Keep only the named public figures, numerical products and replies.
        results=take/'Results'
        for name in ('Native.png','Native.json','Sampling.json','Reading.json','Followup.json',
                     'Style.json','Bands.json','Clicks.json','Turns.json','Literature.json','Pending.json','Execution.json'):
            src=results/name
            if src.is_file():shutil.copyfile(src,out/name)
        for stem,label in [('01_WTC','WTC'),('02_AB','Marked'),('03_Turbo','Turbo')]:
            for ext in ['png','svg','mat','json','csv']:
                src=results/(stem+'.'+ext)
                if src.is_file():shutil.copyfile(src,out/(label+'.'+ext))
    results=take/'Results'
    data=read(results/'01_WTC.json')
    reading=read(results/'Reading.json')
    assert data.get('analysis_id') and not data.get('points')
    assert reading['analysis_id']==data['analysis_id'] and reading['answer'].strip()
    assert hashlib.sha256((results/'01_WTC.png').read_bytes()).hexdigest()==reading['image_sha256']
    assert (take/'steps.log').read_text().count('Completed turn ')==7
    marked=read(results/'02_AB.json')
    final=read(results/'03_Turbo.json')
    clicked=read(results/'Clicks.json')
    follow=read(results/'Followup.json')
    assert reading['image_in_tool_result'] and follow['image_in_tool_result']
    for name,stem in [('Followup','02_AB'),('Style','03_Turbo')]:
        msg=read(results/(name+'.json'))
        assert msg['analysis_id']==data['analysis_id'] and msg['answer'].strip()
        assert msg['image_sha256']==hashlib.sha256((results/(stem+'.png')).read_bytes()).hexdigest()
    assert clicked['targets_ka_kyr']==[[1000,128],[1250,41]] and len(clicked['tip_modes'])==2
    assert len(marked['points'])==2 and marked['points']==clicked['points']
    assert final['points']==marked['points'][:1]
    before=read(results/'Pending.json')
    assert not before['computed'] and not before['manual_callback'] and before['job']==data['analysis_id']
    executed_by=data['review']['executed_by']
    assert executed_by in ('harness','user')
    if executed_by=='harness':assert before['current']==data['review']['current']
    turns=read(results/'Turns.json')
    assert [v['prompt'] for v in turns]==read(take/'shot.json')['prompts']
    assert [v['effort'] for v in turns]==['high']*4+['max']*3
    for idx,pattern in enumerate((r'小波|wavelet|\b[wx]tc\b|\bxwt\b',r'参数窗|参数框|配置窗|打开.{0,6}参数|预填|4\s*kyr')):
        if re.search(pattern,turns[idx]['answer'],re.I):log('Review earlier-than-requested content in answer '+str(idx+1))
    lit=read(results/'Literature.json')
    assert lit['answer'].strip() and isinstance(lit['calls'],list) and isinstance(lit['checked'],list)
    assert all(c['tool'] in ('web_search','web_fetch','verify_papers') and isinstance(c['success'],bool)
               for c in lit['calls'])
    seq=[label for _,label in events]
    # Fast collection can pass between two UI polls. Verify the actual
    # operations on the same job, without relying on a transient label.
    execution=read(results/'Execution.json')
    assert execution['analysis_id']==data['analysis_id'] and execution['executed_by']==executed_by
    assert execution['operations'] in (['inspect','execute'],['inspect','collect'])
    if execution['operations'][-1]=='collect':assert execution['reused']
    if executed_by=='user':assert execution['reused']
    assert seq.index('Step 3 editing')<seq.index('Step 3 back')<seq.index('Step 4 running')<seq.index('Step 4 computed')
    computing=seq[seq.index('Step 3 back'):seq.index('Step 4 computed')]
    assert 'Foreground matlab' not in computing
    assert 'Foreground chat' in computing
    assert seq.index('High to Max in Harness')<seq.index('Step 5 marking')<seq.index('Step 5 running')
    assert marked['parameters']==data['parameters'] and final['analysis_id']==marked['analysis_id']==data['analysis_id']
    style=final['parameters']
    assert style['arrows'] and style['full_phase'] and style['phase_threshold']==0 and style['coi']
    assert not style['significance'] and style['palette']=='turbo'
    for curve in ('xwt','wtc'):
        show=final['display_checks'][curve]
        assert show['drawn']==show['columns']*show['rows'] and show['below_065']>0
    source=read(take/'source.json')
    native=read(results/'Native.json')
    check=read(results/'Sampling.json')
    assert not native['resampled'] and not check['resampled'] and not check['computed']
    assert native['sha256']==hashlib.sha256((results/'Native.png').read_bytes()).hexdigest()
    assert check['default_kyr']==1 and source['step_kyr']==4 and source['aligned_rows']==501
    assert data['parameters']['max_period']==256 and data['review']['proposed']['max_period']==128
    write(out/'Verified.json',dict(turns=7,final_points=1,executed_by=executed_by,efforts=[r['effort'] for r in turns],
          literature_calls=lit['calls'],crossref_records=len(lit['checked']),reading_bounds=reading_bounds,native_preview_px=preview,default_kyr=1,body_px=body_px,changed_session=True,keep_harness_visible=True,
          source=source,points=2,tip_modes=clicked['tip_modes'],second_image=follow['image_in_tool_result'],model=reading['model'],image_in_tool_result=reading['image_in_tool_result']))
    print('Seven turns, result source, Max, A only, full phase and final answer verified. Image block:',reading['image_in_tool_result'],flush=True)
def run():
    key=os.environ.pop('DEEPSEEK_API_KEY','')
    assert key, 'No configured DeepSeek test key'
    waitfor(state/'desktop.json',370)
    matlab=read(state/'desktop.json')['pid']
    log('MATLAB ready')
    app='/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
    browserDir=root/'isolated'
    logfile=root/'server.log'
    chrome=None
    env={k:v for k,v in os.environ.items() if k in ['PATH','HOME','LANG','SHELL','TMPDIR','USER','LOGNAME','LC_ALL']}
    with logfile.open('wb') as logf:
        server=sp.Popen([str(dsh),'web','--no-open','--port','0','--host','127.0.0.1'],cwd=workspace,
            env={**env,'DEEPSEEK_API_KEY':key,'DSH_HOME':str(home),'NO_COLOR':'1'},stdout=logf,stderr=sp.STDOUT,start_new_session=True)
    del key
    try:
        for _ in range(240):
            m=re.search(r'dsh web: (http://127\.0\.0\.1:\d+\S*)',logfile.read_text(errors='ignore'))
            if m:break
            if server.poll() is not None:raise RuntimeError('DSH closed before serving UI')
            time.sleep(.4)
        else:raise RuntimeError('DSH boot timeout')
        url=m[1];assert urlparse(url).hostname=='127.0.0.1'
        log('Official DeepSeek Harness Web server running')
        (browserDir/'Default').mkdir(parents=True,exist_ok=True)
        write(browserDir/'Default/Preferences',{'translate':{'enabled':False},
            'translate_blocked_languages':['en','zh','zh-CN'],'intl':{'accept_languages':'zh-CN,zh,en'}})
        chrome=sp.Popen([app,'--no-first-run','--no-default-browser-check','--disable-sync','--disable-background-networking',
            '--use-mock-keychain','--disable-search-engine-choice-screen','--lang=zh-CN','--disable-session-crashed-bubble',
            '--disable-features=Translate,TranslateUI','--window-size='+('780,680' if small else '1170,1032'),
            '--window-position='+('6,30' if small else '8,32'),'--remote-debugging-port=0',
            '--user-data-dir='+str(browserDir),'--app='+url],stdout=sp.DEVNULL,stderr=sp.DEVNULL)
        waitfor(browserDir/'DevToolsActivePort',45)
        port=int((browserDir/'DevToolsActivePort').read_text().splitlines()[0])
        with sync_playwright() as p:
            b=p.chromium.connect_over_cdp('http://127.0.0.1:'+str(port))
            for _ in range(65):
                page=next((pg for c in b.contexts for pg in c.pages if pg.url.startswith('http://127.0.0.1:')),None)
                if page:break
                time.sleep(.4)
            if not page:raise RuntimeError('No visible browser app window')
            activate('chat',chrome,matlab,page)
            sid=initialize(page)
            page.mouse.move(15,64)
            page.wait_for_timeout(800)
            log('Browser area '+str(page.evaluate('[screenX,screenY,outerWidth,outerHeight,innerWidth,innerHeight,devicePixelRatio]')))
            film(page,chrome,matlab,sid)
    finally:
        if chrome and chrome.poll() is None:chrome.terminate()
        if server.poll() is None:os.killpg(server.pid,signal.SIGTERM)
if __name__=='__main__':
    try:
        run()
        (state/'passed').touch()
    except BaseException as e:
        (state/'STOP').touch()
        import traceback
        last=traceback.extract_tb(e.__traceback__)
        log('Stopped '+type(e).__name__+' at '+','.join(str(f.lineno) for f in last if f.filename==__file__))
        if type(e)==RuntimeError:log(str(e)[:120])
        sys.exit(1)
    finally:(state/'finished').touch()
