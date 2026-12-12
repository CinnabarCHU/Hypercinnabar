"""Local-only visual check on the user's own MATLAB Desktop, no Harness or network."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import time

def preview(d,cfg,stopped):
    # Copy the pinned raw file before any request. study.obtain verifies its SHA-256.
    raw=d/'reference/cheng2016composite-noaa.txt'
    shutil.copyfile(raw,d/'workspace'/raw.name)
    owner=hashlib.sha256(os.urandom(32)).hexdigest()
    results=d/'Results'
    results.mkdir()
    def call(action,**params):
        stopped(d)
        req=dict(action=action,_owner=owner,**params)
        run=subprocess.run([cfg['python'],'-I',str(d/'demo.py')],cwd=d,input=json.dumps(req),
                           capture_output=True,text=True,timeout=965)
        try:v=json.loads(run.stdout)
        except ValueError:raise RuntimeError('MATLAB 通信失败，请查看本场 state/matlab-launch.log。') from None
        if run.returncode or v.get('status')!='completed':
            raise RuntimeError(v.get('message','未收到 MATLAB 的完成记录。'))
        stopped(d)
        return v
    def save(tag,v):
        if v.get('analysis_id')!=job:raise RuntimeError('当前图窗不属于这次预览。')
        for key,f in v['artifacts'].items():
            if key in ('png','svg','mat','csv'):
                shutil.copyfile(f,results/(tag+'.'+key))
    print('正在核对随包的 NOAA 原件并导入两条记录。',flush=True)
    src=call('download',dataset='china_lr04',show_workspace=True)['noaa']
    if src['retrieval']!='local_verified':raise RuntimeError('预览要求使用本地归档。')
    time.sleep(.9)
    v=call('run',dataset='china_lr04',_choice='auto',review=True,show_result=True)
    if v.get('computed') or v.get('stage')!='awaiting_review':raise RuntimeError('未打开参数窗。')
    job=v['review_id']
    print('正在修改 3 个参数并按下 Run by myself。',flush=True)
    press=call('movie_edit',job=job)
    if not press.get('manual_callback') or press.get('job')!=job:raise RuntimeError('按钮回执不匹配。')
    orig=call('collect',_review_id=job)
    save('01_WTC',orig)
    print('正在图面显示 A–D 的现场读数。',flush=True)
    sel=call('movie_mark',job=job)
    if sel.get('selection_count')!=4 or len(sel.get('tip_modes',[]))!=4:raise RuntimeError('现场读数不完整。')
    points=call('points',include_plot=True)
    save('02_ABCD',points)
    styled=call('restyle',min_period=10,max_period=100,palette='turbo',arrows=False,show_result=True)
    save('03_Turbo',styled)
    verified=call('movie_show',job=job)
    if not verified.get('verified') or orig['median_R2']!=styled['median_R2'] or points['points']!=styled['points']:
        raise RuntimeError('重绘校验没有通过。')
    report=dict(preview=True,analysis_id=job,parameters=orig['parameters'],control_source=orig.get('control_source'),
                tip_modes=sel['tip_modes'],points=points['points'],identical_R2=True,source=src)
    (results/'Preview.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
    print('预览完成。四个读数显示方式依次为',' / '.join(sel['tip_modes']),flush=True)
    print('已核对重绘前后 R² 矩阵及四个点。结果在',results,flush=True)
