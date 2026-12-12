"""Typed local WTC transport. No network libraries or model credentials needed."""
import os, sys, json, uuid, subprocess, time, hashlib, fcntl
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).absolute().parent.resolve()
STATE=ROOT/'state'
def read(p):return json.loads(p.read_text(encoding='utf8'))
def write(p,data):
    temp=p.with_suffix('.tmp')
    temp.write_text(json.dumps(data,ensure_ascii=False,allow_nan=False),encoding='utf8')
    temp.replace(p)
def validate(a):
    if not isinstance(a,dict):raise ValueError('Use named demo options')
    a=dict(a);action=a.setdefault('action','run')
    if action not in ('run','restyle','export'):raise ValueError('Unknown demo action')
    if action=='run':
        dataset=a.setdefault('dataset','lr04')
        if dataset not in ('lr04','china'):raise ValueError('Use lr04 or china')
        for k,v in dict(min_period=8 if dataset=='lr04' else 4,max_period=128,palette='parula',arrows=True,coi=True,significance=True).items():
            a.setdefault(k,v)
    else:
        a.pop('dataset',None)
    if set(a)-{'action','dataset','min_period','max_period','arrows','coi','significance','palette'}:raise ValueError('Invalid demo option')
    if action=='export' and len(a)>1:raise ValueError('Use restyle to change the plot')
    for k in ('min_period','max_period'):
        if k in a and (type(a[k]) not in (int,float) or not 3<=a[k]<=256):raise ValueError('Periods must be in [3,256] kyr')
    if a.get('min_period',0)>=a.get('max_period',257):raise ValueError('Invalid period range')
    if a.get('palette','parula') not in ('parula','jet','turbo','gray','hot','cool'):raise ValueError('Unsupported palette')
    for k in ('arrows','coi','significance'):
        if k in a and type(a[k]) is not bool:raise ValueError('Boolean expected for '+k)
    return a
def alive(pid):
    if not isinstance(pid,int) or pid<=1:return False
    try:os.kill(pid,0);return True
    except OSError:return False
def current():
    try:
        meta=read(STATE/'desktop.json')
        folder=Path(meta['folder']).resolve(strict=True)
        if folder.parent==STATE and folder.is_dir() and alive(meta['pid']):return folder
    except (OSError,KeyError,ValueError):pass
def start(cfg,allow_launch=True):
    d=current()
    if d:return d
    if not allow_launch:raise ValueError('No demo window. Ask to run LR04 or China first.')
    # Only static, local code. A parent Harness cancellation must not terminate this desktop.
    safe={k:v for k,v in os.environ.items() if k in ('LANG','LANGUAGE','LC_ALL','LC_CTYPE','PATH','HOME','USER','LOGNAME','SHELL','TMPDIR','TMP','TEMP','DISPLAY','XAUTHORITY','MLM_LICENSE_FILE','LM_LICENSE_FILE','MATLAB_PREFDIR','MW_BATCH_LICENSING_ONLINE','__CF_USER_TEXT_ENCODING','XDG_RUNTIME_DIR','XDG_CONFIG_HOME','DBUS_SESSION_BUS_ADDRESS')}
    statement="try, addpath('"+str(ROOT).replace("'","''")+"'); start_acycle; catch e, disp(getReport(e)); end"
    with (STATE/'matlab-launch.log').open('ab') as log:
        proc=subprocess.Popen([cfg['matlab'],'-desktop','-sd',str(ROOT),'-r',statement],cwd=ROOT,
                          env=safe,stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
    for _ in range(600):
        d=current()
        if d:return d
        if proc.poll() not in (None,0):break
        time.sleep(.4)
    raise RuntimeError('Desktop not ready. Check state/matlab-launch.log and the MATLAB license. Try Open-Acycle.command.')
def check_inputs(ws):
    for name,h in read(ROOT/'inputs/SHA256.json').items():
        p=ws/name
        if p.is_symlink() or not p.is_file() or hashlib.sha256(p.read_bytes()).hexdigest()!=h:
            raise ValueError('Demo input missing or changed: '+name)
def perform(cfg,ws,a):
    folder=start(cfg,a['action']=='run')
    rid=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ-')+uuid.uuid4().hex[:12]
    run=ws/'.acycle'/'runs'/rid;out=run/'outputs'
    if not out.resolve().is_relative_to(ws):raise ValueError('Unsafe output directory')
    out.mkdir(parents=True,exist_ok=False)
    request=folder/(rid+'.request');reply=folder/(rid+'.reply')
    write(run/'request.json',a)
    write(request,dict(options=a,deadline=time.time()+90))
    stop=time.monotonic()+900
    try:
        while not reply.is_file():
            if time.monotonic()>stop or current()!=folder:raise TimeoutError('Desktop closed or timed out; inspect the desktop before retrying.')
            time.sleep(.25)
        record=read(reply)
        if not record.pop('ok'):raise RuntimeError(record.get('message','Desktop error'))
        files={k:str(out/('WTC.'+k)) for k in ('png','svg','mat')}
        for k,v in files.items():
            f=Path(v)
            if not f.is_file() or f.stat().st_size<256 or f.is_symlink():raise RuntimeError('Missing WTC.'+k)
        if b'<svg' not in Path(files['svg']).read_bytes()[:4096]:raise ValueError('SVG validation failed')
        value=dict(status='completed',run_id=rid,artifacts=files,action=a['action'],**record)
        write(run/'result.json',value)
        return value
    finally:
        request.unlink(missing_ok=True);reply.unlink(missing_ok=True)
def main():
    cfg=read(STATE/'settings.json');ws=Path(cfg['workspace']).resolve()
    if cfg['root']!=str(ROOT):raise ValueError('Reinstall the demo from its new location')
    check_inputs(ws)
    mode=sys.argv[1] if len(sys.argv)>1 else 'call'
    if mode=='check':
        if not os.access(cfg['matlab'],os.X_OK):raise ValueError('Check MATLAB executable')
        return dict(inputs='verified',desktop_connected=bool(current()),matlab=cfg['matlab'],workspace=str(ws))
    with (STATE/'desktop.lock').open('a') as fd:
        try:fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:raise RuntimeError('The desktop is busy. Wait for the current analysis.')
        if mode=='warm':start(cfg);return dict(desktop_ready=True)
        return perform(cfg,ws,validate(json.load(sys.stdin)))
if __name__=='__main__':
    try:print(json.dumps(main(),ensure_ascii=False,allow_nan=False))
    except Exception as e:
        print(json.dumps({'status':'error','message':str(e)[:800]},ensure_ascii=False));sys.exit(1)
