"""Typed local WTC transport. Only study.obtain downloads the pinned NOAA record."""
import re, os, sys, json, uuid, subprocess, time, hashlib, fcntl
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).absolute().parent.resolve()
STATE=ROOT/'state'
import runpy
study=runpy.run_path(str(ROOT/'study.py'))
def read(p):return json.loads(p.read_text(encoding='utf8'))
def write(p,data):
    temp=p.with_suffix('.'+uuid.uuid4().hex+'.tmp')
    temp.write_text(json.dumps(data,ensure_ascii=False,allow_nan=False),encoding='utf8')
    temp.replace(p)
def validate(a):
    if not isinstance(a,dict):raise ValueError('Use named demo options')
    a=dict(a);action=a.setdefault('action','run')
    if action not in ('run','restyle','export'):raise ValueError('Unknown demo action')
    if action=='run':
        dataset=a.setdefault('dataset','china_lr04')
        if dataset not in ('lr04','china','china_lr04'):raise ValueError('Use lr04, china or china_lr04')
        for k,v in dict(min_period=8 if dataset=='lr04' else 4,max_period=128,palette='parula',arrows=True,coi=True,significance=True,review=False,show_result=True,monte_carlo=300,phase_threshold=.7,scale_step=.1,padding=True).items():
            a.setdefault(k,v)
    else:
        a.pop('dataset',None)
    allowed={'action','show_result'}
    if action!='export':allowed.update(('min_period','max_period','arrows','coi','significance','palette','phase_threshold'))
    if action=='run':allowed.update(('dataset','review','monte_carlo','scale_step','padding'))
    if set(a)-allowed:raise ValueError('Invalid options for this operation')
    for k,lo,hi in [('monte_carlo',30,2000),('phase_threshold',0,1),('scale_step',.05,.2)]:
        if k in a and (type(a[k]) not in (float,int) or not lo<=a[k]<=hi):raise ValueError('Invalid '+k)
    if 'monte_carlo' in a and int(a['monte_carlo'])!=a['monte_carlo']:raise ValueError('Integer count required')
    for k in ('min_period','max_period'):
        if k in a and (type(a[k]) not in (int,float) or not 3<=a[k]<=256):raise ValueError('Periods must be in [3,256] kyr')
    if a.get('min_period',0)>=a.get('max_period',257):raise ValueError('Invalid period range')
    if a.get('palette','parula') not in ('parula','jet','turbo','gray','hot','cool'):raise ValueError('Unsupported palette')
    for k in ('arrows','coi','significance','review','show_result','padding'):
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
def point_context(result):
    """The age axis is in ka BP. Compare unique ages, not click order."""
    picked=result.get('points') or []
    if not picked:return result
    ages={}
    for p in picked:
        t=p['age_ka']
        if t not in ages:
            ages[t]={'age_ka':t,'ids':[]}
            for k in ('at_23','at_41'):
                z=p[k]
                ages[t][k]=z['R2'] if z['within_coi'] else None
        ages[t]['ids'].append(p['id'])
    rows=[ages[t] for t in sorted(ages,reverse=True)]
    unique={p['age_ka']:p for p in picked}
    table=['| 选点（老→新） | 年龄 ka | 23 kyr R² | 41 kyr R² | 18–24 kyr 过线 | 36–46 kyr 过线 |',
           '|:--|--:|--:|--:|--:|--:|']
    for row in rows:
        p=unique[row['age_ka']]
        cells=['/'.join(row['ids']),format(row['age_ka'],'g')]
        for k in ('at_23','at_41'):
            cells.append(format(row[k],'.3f') if row[k] is not None else 'COI 外')
        for b in ('band_18_24','band_36_46'):
            n=p[b]['cells']
            if n:
                f=p[b]['above95_fraction']
                cells.append(f'{round(f*n)}/{n} ({f:.1%})')
            else:cells.append('无有效格点')
        table.append('| '+' | '.join(cells)+' |')
    result['comparison_markdown']='\n'.join(table)+'\n\n过线数 / 有效格点数：前后各 20 kyr，周期 ≤ COI，逐点 95% 阈值；格点不独立。'
    result['age_axis']='左新右老。Age (ka BP) 向右增大；按地质时间从老到新要从右往左读。'
    order=' → '.join('/'.join(r['ids'])+' ('+format(r['age_ka'],'g')+' ka)' for r in rows)
    result['time_order']='从老到新：'+order
    result['matched_R2_old_to_young']=rows
    if len(rows)>1:
        result['R2_change_youngest_minus_oldest']={
            k:round(rows[-1][k]-rows[0][k],5)
            for k in ('at_23','at_41') if rows[-1][k] is not None and rows[0][k] is not None}
    return result
def ticket(cfg):
    name=hashlib.sha256(cfg['owner'].encode()).hexdigest()
    return STATE/('review-'+name+'.json')
def active(cfg,ws,expected=None):
    marker=ticket(cfg)
    if not marker.is_file():raise ValueError('No review in this chat. Open a parameter preview first.')
    t=read(marker);rid=t['id']
    if not re.fullmatch(r'[0-9]{8}T[0-9]{6}Z-[a-f0-9]{12}',rid) or (expected and rid!=expected):
        raise ValueError('This form was superseded. Check the current review.')
    run=ws/'.acycle'/'runs'/rid
    if not (run/'outputs').resolve().is_relative_to(ws) or run.is_symlink():raise ValueError('Invalid review')
    request=read(run/'request.json')
    if request['options']['owner']!=cfg['owner'] or not request['options'].get('review'):
        raise ValueError('Review belongs to another session.')
    return t,run,request
def collect(cfg,ws,action,expected=None):
    t,run,req=active(cfg,ws,expected)
    finished=run/'completed.json'
    stop=time.monotonic()+(600 if action=='wait' else 0)
    history=[]
    def drain():
        while True:
            seq=len(history)+1
            path=run/f'interaction-{seq:06d}.json'
            if not path.is_file():return
            row=read(path)
            if row.get('analysis_id')!=t['id'] or row.get('seq')!=seq or row.get('event') not in ('user_started','user_failed'):
                raise ValueError('Mismatched WTC activity')
            history.append(row)
            if action=='wait' and cfg.get('stream') and seq>cfg.get('seen',0):
                print('@activity '+json.dumps({key:row[key] for key in ('event','seq','analysis_id')}),file=sys.stderr,flush=True)

    while not finished.is_file():
        drain()
        folder=current()
        if not folder or folder.name!=t['desktop']:
            return dict(status='completed',stage='review_closed',history=history[-32:],event='desktop_disconnected',instruction='专用桌面已关闭，未收到本次完成记录。')
        if time.monotonic()>=stop:
            last=history[-1] if history else {}
            if last.get('event') in ('user_failed','user_started'):
                return dict(status='completed',stage='manual_retry' if last['event']=='user_failed' else 'manual_running',
                    event=last['event'],analysis_id=t['id'],history=history[-32:],computed=False,
                    instruction='本次尚无成功回执。修正后可在原窗重试，或等待完成，再用 collect 取回，不要代跑。')
            return dict(status='completed',stage='awaiting_review',review_id=t['id'],computed=False,
                instruction='仍在等你操作，没有再次计算。运行后告诉我“取回刚才的结果”即可。')
        time.sleep(.3)
    record=read(finished)
    drain()
    if record.get('analysis_id')!=t['id']:raise ValueError('Mismatched analysis id.')
    if record.get('stage')=='review_closed':
        return dict(status='completed',stage='review_closed',event='user_cancelled',analysis_id=t['id'],
            history=history[-32:],instruction='参数窗已关闭，本次没有完成分析。')
    if record.get('executed_by')=='user':record['event']='user_completed'
    if history:record['history']=history[-32:]
    if action=='inspect':return dict(status='completed',action='inspect',event=record.get('event'),stage='already_executed',review=record['review'],analysis_id=t['id'],executed_by=record['executed_by'])
    record['reused']=action!='execute' or record['executed_by']=='user'
    return deliver(cfg,ws,dict(action=action),req.get('data'),record,run)

def deliver(cfg,ws,a,prep,record,run):
    rid=run.name;out=run/'outputs'
    files={k:str(out/('WTC.'+k)) for k in ('png','svg','mat')}
    for k,v in files.items():
        f=Path(v)
        if not f.is_file() or f.stat().st_size<256 or f.is_symlink():raise RuntimeError('Missing WTC.'+k)
    if b'<svg' not in Path(files['svg']).read_bytes()[:4096]:raise ValueError('SVG validation failed')
    if record.get('points'):
        import csv
        table_file=out/'WTC.csv'
        with table_file.open('x',encoding='utf-8-sig',newline='') as f:
            writer=csv.writer(f)
            fields=('id','age_ka','period_kyr','R2','ratio95','within_coi','phase_deg')
            writer.writerow([*fields,'R2_23','R2_41','n95_18_24','valid_18_24','n95_36_46','valid_36_46'])
            for p in sorted(record['points'],key=lambda z:-z['age_ka']):
                row=[p[k] for k in fields]+[p[k]['R2'] if p[k]['within_coi'] else None for k in ('at_23','at_41')]
                for k in ('band_18_24','band_36_46'):
                    n=p[k]['cells'];row.extend([round(p[k]['above95_fraction']*n) if n else 0,n])
                writer.writerow(row)
        files['csv']=str(table_file)
    value=dict(status='completed',run_id=rid,artifacts=files,action=a['action'],**record)
    if prep:value['preparation']=prep
    # Keep immutable run files for the session, plus visible, per-run working copies.
    for ext,f in files.items():
        study['emit'](ws,value['dataset']+'-WTC-'+rid+'.'+ext,Path(f).read_bytes())
    if not record.get('workspace_display'):
        try:
            value['workspace_display']=perform(cfg,ws,{'action':'refresh'})
        except Exception as e:
            value['workspace_display']={'warning':str(e)[:200]}
    write(run/'result.json',value)
    return value

def perform(cfg,ws,a,prep=None):
    folder=start(cfg,a['action'] in ('run','refresh','cip1'))
    rid=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ-')+uuid.uuid4().hex[:12]
    run=ws/'.acycle'/'runs'/rid;out=run/'outputs'
    if not out.resolve().is_relative_to(ws):raise ValueError('Unsafe output directory')
    out.mkdir(parents=True,exist_ok=False)
    request=folder/(rid+'.request');reply=folder/(rid+'.reply')
    a={**a,'owner':cfg['owner'],'request_id':rid}
    write(run/'request.json',{'options':a,'data':prep})
    write(request,dict(options=a,deadline=time.time()+90))
    stop=time.monotonic()+900
    try:
        while not reply.is_file():
            if time.monotonic()>stop or current()!=folder:raise TimeoutError('Desktop closed or timed out; inspect the desktop before retrying.')
            time.sleep(.25)
        record=read(reply)
        if not record.pop('ok'):
            if a['action'] in ('execute','inspect') and (ws/'.acycle'/'runs'/a['review_id']/'completed.json').is_file():
                return collect(cfg,ws,a['action'],a['review_id'])
            raise RuntimeError(record.get('message','Desktop error'))
        if a['action']=='cip1':return deliver_core(cfg,ws,a,record,run)
        if a['action']=='refresh':
            return record
        if a['action']=='run' and record.get('stage')=='awaiting_review':
            assert record['review_id']==rid
            write(ticket(cfg),dict(id=rid,desktop=folder.name))
        point_context(record)
        if record.get('stage')=='awaiting_review' or a['action'] in ('points','clear_points') and not a.get('include_plot',False):
            value=dict(status='completed',action=a['action'],**record)
            if prep:value['preparation']=prep
            write(run/'result.json',value)
            return value
        if a['action']=='execute':
            return collect(cfg,ws,'execute',a['review_id'])
        if a['action']=='run':ticket(cfg).unlink(missing_ok=True)
        return deliver(cfg,ws,a,prep,record,run)
    finally:
        request.unlink(missing_ok=True);reply.unlink(missing_ok=True)
def core_options(q):
    a={'channel':'luma','first_kyr':23,'second_kyr':41,'probe_m':0,'show_result':True,'action':'cip1'}
    if set(q)-set(a):raise ValueError('Unsupported core option')
    a.update(q)
    if a['channel'] not in ('red','green','blue','luma') or type(a['show_result']) is not bool:raise ValueError('Invalid channel or display')
    for k in ('first_kyr','second_kyr','probe_m'):
        if type(a[k]) not in (float,int) or not ((0<=a[k]<=26.38) if k=='probe_m' else (15<=a[k]<=50)):
            raise ValueError('Invalid clock or depth: '+k)
    if a['first_kyr']==a['second_kyr']:raise ValueError('Choose two different periods')
    return a

def deliver_core(cfg,ws,a,r,run):
    import csv,math
    def same(x,y):return math.isfinite(x) and math.isclose(x,y,rel_tol=1e-9,abs_tol=1e-8)
    if r['rows']!=1146 or r['channel']!=a['channel'] or r['period_kyr']!=[a['first_kyr'],a['second_kyr'],405]:
        raise ValueError('Wrong core or clock settings')
    if not (.2<=r['short_mtm_m']<=.5 and 3<=r['long_hann_m']<=8):raise ValueError('Peak outside measurement band')
    files={k:run/'outputs'/name for k,name in dict(png='Core.png',svg='Core.svg',ages='Ages.csv',proxy='Proxy.txt',mtm='MTM.txt').items()}
    for p in files.values():
        if not p.is_file() or p.is_symlink() or p.stat().st_size<50:raise ValueError('Missing '+p.name)
    levels=sorted({0,4,7.5,15,22.5,25,26.38,a['probe_m']})
    with files['ages'].open(encoding='utf-8-sig') as f:
        rows=[list(map(float,row)) for row in list(csv.reader(f))[1:]]
    if len(rows)!=len(levels) or len(r['table'])!=len(rows):raise ValueError('Missing levels')
    table=['| 深度 (m) | A (kyr) | B (kyr) | C (kyr) |','|--:|--:|--:|--:|']
    for i,(z,row) in enumerate(zip(levels,rows)):
        if len(row)!=4 or not same(row[0],z) or not all(same(x,y) for x,y in zip(row,r['table'][i],strict=True)):
            raise ValueError('Spreadsheet mismatch')
        for j,T in enumerate(r['period_kyr']):
            lam=r['long_hann_m' if j==2 else 'short_mtm_m']
            if not (same(r['rate_cm_kyr'][j],100*lam/T) and same(row[j+1],z*T/lam) and
                    same(r['duration_kyr'][j],26.38*T/lam) and (not i or rows[i-1][j+1]<row[j+1])):
                raise ValueError('Inconsistent units or ages')
        table.append('| '+' | '.join([f'{z:.6g}']+[f'{v:.1f}' for v in row[1:]])+' |')
    r.update(age_markdown='\n'.join(table),source='Sinnesael et al. (2019), CIP 1, Signal_1.tif, doi:10.5281/zenodo.7556983',
        input_sha256=read(ROOT/'inputs/SHA256.json')['Signal_1.tif'],formula='age_kyr = depth_m * period_kyr / wavelength_m; top = 0, older down',
        sensitivity_long_mtm_kyr=26.38*405/r['long_mtm_m'],sensitivity_short_hann_kyr=[26.38*t/r['short_hann_m'] for t in r['period_kyr'][:2]],
        method='Pixel centres, linear detrend, Acycle redconfML NW=2 NFFT=2048, Hann FFT NFFT=16384. Local max in 0.2–0.5 m (A,B: MTM), 3–8 m (C: Hann).',
        caution='预选频带、恒速、无缺失的条件比较，不是独立盲测或置信区间。长波仅数个周期，要报告换成 MTM 后的时长；两个方法使用同一数据，逐点阈值不验证轨道归属。',
        status='completed',run_id=run.name,action='cip1',artifacts={k:str(p) for k,p in files.items()})
    for k,p in files.items():
        name='CIP1-'+run.name+p.suffix if k in ('png','svg','ages') else 'CIP1-'+r['channel']+'-'+p.name
        study['emit'](ws,name,p.read_bytes())
    try:r['workspace_display']=perform(cfg,ws,{'action':'refresh'})
    except Exception as e:r['workspace_display']={'warning':str(e)[:200]}
    write(run/'result.json',r)
    return r

def main():
    cfg=read(STATE/'settings.json');ws=Path(cfg['workspace']).resolve()
    if cfg['root']!=str(ROOT):raise ValueError('Reinstall the demo from its new location')
    check_inputs(ws)
    mode=sys.argv[1] if len(sys.argv)>1 else 'call'
    if mode=='check':
        if not os.access(cfg['matlab'],os.X_OK):raise ValueError('Check MATLAB executable')
        return dict(inputs='verified',desktop_connected=bool(current()),matlab=cfg['matlab'],workspace=str(ws))
    if mode=='call':
        q=json.load(sys.stdin)
        if not isinstance(q,dict):raise ValueError('Expected named arguments')
        act=q.get('action','run')
        cfg['owner']=str(q.pop('_owner','local'))
        if act=='wait':cfg.update(stream=bool(q.get('_stream')),seen=int(q.get('_seen',0)))
        if act in ('wait','collect'):return collect(cfg,ws,act,q.get('_review_id'))
    with (STATE/'desktop.lock').open('a') as fd:
        try:fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:raise RuntimeError('The desktop is busy. Wait for the current analysis.')
        if mode=='warm':start(cfg);return dict(desktop_ready=True)
        show=q.pop('show_workspace',False)
        if act in ('inspect','execute','points','clear_points'):
            opts={'action':act}
            if act in ('inspect','execute'):
                t,run,_=active(cfg,ws)
                opts['review_id']=t['id']
                if (run/'completed.json').is_file():return collect(cfg,ws,act,t['id'])
                if act=='execute' and any(run.glob('interaction-*.json')):
                    v=collect(cfg,ws,'collect',t['id'])
                    if v['stage']!='manual_retry':return v
                folder=current()
                if not folder or folder.name!=t['desktop']:raise ValueError('The original Acycle desktop was closed.')
            for key in ('show_result','include_plot'):
                if key in q:
                    if type(q[key]) is not bool:raise ValueError('Boolean expected: '+key)
                    opts[key]=q[key]
            return perform(cfg,ws,opts)
        if act=='cip1':return perform(cfg,ws,core_options(q))
        if act=='catalog':return {'status':'completed',**study['catalog'](ws)}
        if act in ('restyle','export'):return perform(cfg,ws,validate(q))
        if act=='refresh':
            return dict(status='completed',**study['catalog'](ws),workspace_display=perform(cfg,ws,{'action':'refresh'}))
        if act not in ('run','resume','prepare','download'):raise ValueError('Invalid action')
        q.setdefault('dataset','china_lr04')
        if q['dataset'] not in study['PAIRS']:raise ValueError('Unsupported dataset pair')
        if act=='download' and q['dataset']=='lr04':raise ValueError('LR04 is bundled; choose china_lr04 for NOAA.')
        opts=validate({**{k:v for k,v in q.items() if k not in ('url','_choice','manual_files')},'action':'run'})
        prep=study['prepare'](ws,STATE,q,act)
        if current() or show:
            try:prep['workspace_display']=perform(cfg,ws,{'action':'refresh'})
            except Exception as e:prep['workspace_display']={'warning':str(e)[:200]}
        else:prep['workspace_display']={'refreshed':False,'reason':'Acycle closed; files are on disk.'}
        if prep['stage']!='ready' or act=='prepare':
            return dict(status='completed',**prep)
        opts['files']=prep['record']['files']
        opts['hashes']=prep['record']['sha256']
        return perform(cfg,ws,opts,prep)
if __name__=='__main__':
    try:print(json.dumps(main(),ensure_ascii=False,allow_nan=False))
    except Exception as e:
        print(json.dumps({'status':'error','message':str(e)[:800]},ensure_ascii=False));sys.exit(1)
