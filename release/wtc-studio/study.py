"""Acycle WTC field workflow. All generated series are normal, visible two-column files."""
import bisect, collections, hashlib, json, math, os, re, tempfile, time, urllib.request
from pathlib import Path

NOAA='https://www.ncei.noaa.gov/pub/data/paleo/speleothem/asia/china/cheng2016composite-noaa.txt'
DIGEST='701ea9a896bf7d81111fd7c395c61c55d8835879a39d98d1a91d5dcae28c045b'
RAW='cheng2016composite-noaa.txt'
XY='Cheng2016.txt'
LR='LR04stack5320ka.txt'
C='Cheng2016-mean_0_640-bin1.txt'
M='LR04stack5320ka_0_640-rsp1.txt'
PAIRS={'china_lr04':[C,M], 'china':[C,'La04_precession.txt'],
       'lr04':['LR04stack5320ka_0_2600-rsp1.txt','La04_obliquity.txt']}
ETP='Example-La2004-1E.5T-1P-0-2000.txt'
CLIPPED='LR04_0_2000ka.txt'
VERSION='dcba4279168745b563e0535b954297023dd62fc7'
INPUTS={LR:'230d5614c5b5ccdcbac32f45667210feac2f35131f12daaa17445ee16f972e35',
        ETP:'9653ac0d10ea7e4bad40afd4b553bacc3901b9c38e88b3da598e12f23565354f'}
PAIRS['lr04_etp']=[CLIPPED,ETP]
def digest(blob):return hashlib.sha256(blob).hexdigest()
def safe(ws,n):
    if not isinstance(n,str) or not re.fullmatch(r'[\w][\w .()-]{0,130}\.txt',n) or (ws/n).is_symlink():
        raise ValueError('只接受工作区根目录中普通的两列 .txt 文件。')
    return ws/n
def read_xy(ws,n):
    f=safe(ws,n)
    if not f.is_file() or f.stat().st_size>3_000_000:raise ValueError('需要工作区内的两列文件：'+n)
    b=f.read_bytes()
    rows=[]
    for s in b.decode('utf-8-sig').splitlines():
        if not s.strip():continue
        v=s.replace(',',' ').split()
        if len(v)!=2:raise ValueError('请提供无表头的两列数值：'+n)
        t,y=map(float,v)
        if not math.isfinite(t) or not math.isfinite(y):raise ValueError('存在无效数值：'+n)
        rows.append((t,y))
    if len(rows)<3 or len(rows)>20000:raise ValueError('数据长度异常：'+n)
    return rows,digest(b)
def emit(ws,n,b):
    if re.fullmatch(r'[a-z0-9_]+-WTC-[0-9TZ-]+[a-f0-9]{12}\.(?:png|svg|mat|csv)',n):
        f=ws/n
        if f.is_symlink():raise ValueError('Output cannot be a symlink')
    else:f=safe(ws,n)
    if f.exists():
        if not f.is_file() or f.read_bytes()!=b:raise ValueError('已保留同名不同内容的文件，请先改名或选用人工结果：'+n)
        return False
    with tempfile.NamedTemporaryFile(dir=ws,prefix='.incoming-',delete=False) as tmp:
        tmp.write(b)
    try:
        os.link(tmp.name,f)
    finally:Path(tmp.name).unlink(missing_ok=True)
    return True
def table(ws,n,rows):
    data=''.join(f'{t:.12g}\t{v:.12g}\n' for t,v in rows)
    emit(ws,n,data.encode())
def obtain(ws,url):
    if url and url not in [NOAA,'https://www.ncei.noaa.gov/access/paleo-search/study/20450','https://doi.org/10.25921/xv05-8s73']:
        raise ValueError('本版只接受 Cheng et al. (2016) NOAA 20450 的指定链接：'+NOAA)
    raw=safe(ws,RAW)
    live=not raw.exists()
    retrieval='downloaded' if live else 'local_verified'
    if live:
        try:
            with urllib.request.urlopen(NOAA,timeout=9) as response:
                if response.geturl()!=NOAA:raise ValueError('NOAA 地址发生变化。')
                b=response.read(2_000_001)
        except OSError:
            # If the server cannot be reached, process the byte-identical archived raw series.
            b=(Path(__file__).resolve().parent/'reference'/RAW).read_bytes()
            retrieval='archive_raw'
    else:
        if not raw.is_file() or raw.stat().st_size>2_000_000:raise ValueError('NOAA 文件异常。')
        b=raw.read_bytes()
    if digest(b)!=DIGEST:
        raise ValueError('NOAA 数据与核对过的原件不同。请确认记录版本，原文件保留。')
    if live:emit(ws,RAW,b)
    lines=b.decode('utf-8-sig').splitlines()
    k=lines.index('age_calkaBP\td18OcarbVPDB')
    rows=[tuple(map(float,s.split())) for s in lines[k+1:] if s.strip() and not s.startswith('#')]
    if len(rows)!=8353:raise ValueError('NOAA 行数变化。')
    table(ws,XY,rows)
    return dict(source=NOAA,doi='10.25921/xv05-8s73',retrieval=retrieval,
        sha256=DIGEST,raw_file=RAW,series_file=XY,rows=len(rows),unique_ages=len(set(t for t,y in rows)))
def manual_check(ws,files,end,step=1):
    if len(files)!=2 or files[0]==files[1]:raise ValueError('需要两个不同的文件。')
    hd=[]
    for n in files:
        rows,h=read_xy(ws,n);hd.append(h)
        if end%step or len(rows)!=end//step+1 or any(abs(t-step*j)>1e-8 for j,(t,y) in enumerate(rows)):
            raise ValueError(f'{n} 需要从 0 到 {end} ka、年龄递增、每 {step} kyr 一行、无缺值和重复年龄。')
        if len(set(y for _,y in rows))<2:raise ValueError('常值序列不能分析：'+n)
    if hd[0]==hd[1]:raise ValueError('两列记录完全相同，请检查。')
    return hd

def interpolator(rows):
    age=[t for t,y in rows]
    if any(t>=u for t,u in zip(age,age[1:])):raise ValueError('年龄轴必须递增。')
    def at(a):
        if a<age[0] or a>age[-1]:raise ValueError('不允许外推。')
        i=bisect.bisect_left(age,a)
        if age[i]==a:return rows[i][1]
        t,y=rows[i-1];u,z=rows[i]
        return y+(z-y)*((a-t)/(u-t))
    return at
def resample(ws,key,end,files):
    if key!='lr04':
        rows,_=read_xy(ws,XY)
        groups=collections.defaultdict(list)
        for t,y in rows:groups[t].append(y)
        clean=sorted((t,sum(v)/len(v)) for t,v in groups.items())
        table(ws,'Cheng2016-mean.txt',clean)
        at=interpolator(clean)
        times=[t for t,y in clean]
        values=[]
        for j in range(end+1):
            lo=max(times[0],j-.5);hi=min(times[-1],j+.5)
            xs=[lo]+times[bisect.bisect_right(times,lo):bisect.bisect_left(times,hi)]+[hi]
            area=sum((at(x)+at(y))*(y-x)/2 for x,y in zip(xs,xs[1:]))
            values.append((j,round(area/(hi-lo),8)))
        table(ws,C,values)
    if key!='china':
        lr,_=read_xy(ws,LR)
        segment=[(t,y) for t,y in lr if 0<=t<=end]
        table(ws,f'LR04stack5320ka_0_{end}.txt',segment)
        at=interpolator(segment)
        table(ws,M if key=='china_lr04' else PAIRS['lr04'][0],[(j,at(j)) for j in range(end+1)])
def catalog(ws):
    return {'workspace':str(ws),'available':[f.name for f in sorted(ws.glob('*.txt')) if f.is_file() and not f.is_symlink()][:50],
        'china':{'source':NOAA,'downloaded':(ws/RAW).is_file(),'title':'Cheng et al. (2016), four-cave δ18O composite'},
        'LR04':{'native':LR,'age_ka':[0,5320]},'pairs':PAIRS}

def native_plot(segment,etp,dest):
    # Render data on the original age coordinates. Never launch a GUI backend.
    from matplotlib import rc_context
    from matplotlib.figure import Figure
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    with rc_context({'path.simplify':False,'font.family':'DejaVu Sans','axes.unicode_minus':True}):
        fig=Figure(figsize=(10,3.95),dpi=150,facecolor='white')
        FigureCanvasAgg(fig)
        a,b=fig.subplots(2,1,sharex=True)
        fig.subplots_adjust(left=.058,right=.968,top=.889,bottom=.185,hspace=.54)
        for ax,rows,label,color in [(a,segment,'LR04    δ¹⁸O (‰)','#06576e'),(b,etp,'La04 ETP','#96451a')]:
            x,y=zip(*rows)
            ax.plot(x,y,color=color,lw=.84)
            ax.set_xlim(0,2000)
            ax.set_axisbelow(True)
            ax.grid(axis='x',lw=.6,color='#dbe3e8')
            ax.spines[['top','right','left']].set_visible(False)
            ax.spines['bottom'].set_color('#aab7bf')
            ax.tick_params(length=0,labelsize=13,pad=6,colors='#243741')
            ax.set_title(label,loc='left',color=color,fontsize=16,fontweight='bold',pad=7)
            ax.set_title(f'n = {len(rows):,}',loc='right',fontsize=13,color='#536977',pad=7)
        a.set_yticks([3,4,5])
        b.set_yticks([-2,0,2,4])
        b.set_xticks(range(0,2001,250))
        b.set_xlabel('Age (ka)',fontsize=14,color='#243741',labelpad=5)
        fig.savefig(dest,format='png')
        fig.clear()

def examples(ws,state,q,act):
    folder=state.parent/'inputs'
    for name,expected in INPUTS.items():
        raw=(folder/name).read_bytes()
        if digest(raw)!=expected:raise ValueError('Changed Acycle example '+name)
        if act=='prepare':emit(ws,name,raw)
        elif digest(safe(ws,name).read_bytes())!=expected:raise ValueError('Example changed after preview')
    lr,_=read_xy(ws,LR)
    etp,_=read_xy(ws,ETP)
    segment=[(t,y) for t,y in lr if 0<=t<=2000]
    if len(segment)!=1251 or segment[0][0]!=0 or segment[-1][0]!=2000:raise ValueError('Unexpected LR04 domain')
    step=sorted(set(u[0]-v[0] for v,u in zip(segment,segment[1:])))
    if step!=[1,2,2.5] or [t for t,_ in etp]!=list(range(2001)):raise ValueError('Unexpected age grid')
    if act=='prepare':table(ws,CLIPPED,segment)
    clip,clip_hash=read_xy(ws,CLIPPED)
    if clip!=segment:raise ValueError('Clipped LR04 values have changed')
    native=dict(dataset='lr04_etp',files=[CLIPPED,ETP],hashes=[clip_hash,INPUTS[ETP]],
                rows=[len(clip),len(etp)],age_ka=[0,2000],intervals_kyr=[step,[1]])
    source=dict(upstream=VERSION,examples=json.loads((folder/'examples.json').read_text()),
                lr04_native_rows=len(lr),lr04_clipped_rows=len(clip),lr04_spacing_kyr=step,
                etp_rows=len(etp),age_ka=[0,2000],etp_spacing_kyr=1)
    checked=state/'checked-lr04_etp.json'
    if act=='prepare':
        checked.unlink(missing_ok=True)
        return dict(stage='native',source=source,native=native,resampled=False)
    if act!='run':raise ValueError('Expected the WTC sampling check or a confirmed interval')
    common=[t for t,y in clip]==[t for t,y in etp] and len(step)==1
    if common:raise ValueError('The two original time grids unexpectedly match')
    if 'step_kyr' not in q:
        checked.write_text(json.dumps(native))
        quality={}
        for label,values in [('LR04',clip),('La04_ETP',etp)]:
            ts=[x for x,y in values]
            quality[label]=dict(samples=len(values),nonfinite=sum(not math.isfinite(v) for row in values for v in row),
                repeated_ages=len(ts)-len(set(ts)),increasing=all(a<b for a,b in zip(ts,ts[1:])))
        return dict(stage='needs_interval',quality=quality,native=native,resampled=False,computed=False,default_kyr=etp[1][0]-etp[0][0],
            reason='两条记录覆盖相同的年龄范围，但采样时刻不同。WTC 需要相同的等间距年龄网格。',
            grid=dict(reference='La04 ETP',series='LR04',method='linear'))
    if not checked.exists() or json.loads(checked.read_text())!=native:
        raise ValueError('Run the sampling check on the previewed inputs first')
    dt=q['step_kyr']
    if type(dt) is not int or dt not in (1,4):raise ValueError('Invalid WTC interval')
    grid=range(0,2001,dt)
    at=interpolator(clip)
    paths=[f'LR04_0_2000ka_{dt}kyr.txt',ETP if dt==1 else f'La2004_ETP_0_2000ka_{dt}kyr.txt']
    table(ws,paths[0],[(j,at(j)) for j in grid])
    if dt!=1:table(ws,paths[1],etp[::dt])
    checks=manual_check(ws,paths,2000,dt)
    raw_ages={t for t,_ in clip}
    source.update(step_kyr=dt,aligned_rows=len(grid),lr04_interpolated=sum(j not in raw_ages for j in grid),
                  procedure='LR04 linear interpolation directly from native samples. ETP at matching original ages. No extrapolation, inversion or added filter.')
    record=dict(files=paths,sha256=checks,step_kyr=dt,rows=len(grid))
    return dict(stage='ready',record=record,source=source,grid_ka=[0,2000,dt])

def prepare(ws,state,q,act):
    if q['dataset']=='lr04_etp':return examples(ws,state,q,act)
    key=q['dataset']; end=2600 if key=='lr04' else 640
    paths=PAIRS[key]
    meta={'dataset':key,'expected_files':paths,'grid_ka':[0,end,1],'workspace':str(ws)}
    if key!='lr04':meta['noaa']=obtain(ws,q.get('url'))
    if act=='download':return dict(meta,stage='downloaded',**catalog(ws))
    plan=[]
    if key!='lr04':plan.append('石笋合并同龄观测（8353 → 6111），在每个整千年前后 0.5 kyr 内做时间加权平均')
    if key!='china':plan.append(f'截取 LR04 的 0–{end} ka，用线性插值补到 1 kyr 等间距')
    meta['proposal']='。'.join(plan)+f'。最终两列记录各 {end+1} 行，保留原始值方向，不外推。'
    progress=state/('prepared-'+key+'.json')
    need=meta|{'stage':'needs_choice'}
    if act=='resume':
        paths=q.get('manual_files',paths)
        if not isinstance(paths,list) or not all(isinstance(t,str) for t in paths):raise ValueError('文件名无效。')
        mode='manual'
    elif q.get('_choice')=='manual':
        return meta|{'stage':'manual','instruction':'请在 Acycle 中处理；完成后说“我处理好了”并注明两份文件名，第一列为年龄 ka，第二列为观测。'}
    else:
        if progress.exists():
            prev=json.loads(progress.read_text())
            try:
                if manual_check(ws,prev['files'],end)==prev['sha256']:
                    return meta|{'stage':'ready','reused':True,'record':prev}
            except (OSError,ValueError):pass
            need['prior_inputs_changed']=True
        if q.get('_choice')!='auto':return need
        mode='auto'
        resample(ws,key,end,paths)
    checks=manual_check(ws,paths,end)
    record=dict(files=paths,sha256=checks,mode=mode,rows=end+1,created_utc=time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()))
    tmp=progress.with_suffix('.tmp')
    tmp.write_text(json.dumps(record,ensure_ascii=False));tmp.replace(progress)
    return meta|{'stage':'ready','record':record,'reused':False}

