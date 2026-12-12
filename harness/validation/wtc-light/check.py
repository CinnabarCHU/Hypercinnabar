"""Check the public 0.7.2-3 tool dispatcher, not a model or a GUI session."""
import hashlib, io, json, os, shutil, sys, tempfile, urllib.request, zipfile
from pathlib import Path
import h5py, numpy as np
from scipy.io import loadmat

asset='https://github.com/CinnabarCHU/Hypercinnabar/releases/download/acycle-3.1.1-harness-v0.7.2-rc.2/Acycle_Harness_Light_0.7.2-3.zip'
sha=lambda b:hashlib.sha256(b).hexdigest()
raw=urllib.request.urlopen(asset,timeout=75).read()
assert sha(raw)=='c407bda69e35d88cf1392f9da4472f27bd9a3fa0aca2da6dcc7ae1bcb76355f2'
rt=Path(tempfile.mkdtemp()); workspace=rt/'workspace'; workspace.mkdir()
out=Path.cwd()/'light-check'; out.mkdir()
with zipfile.ZipFile(io.BytesIO(raw)) as outer:
    payload=outer.read('Acycle_Harness_Light_0.7.2-3/payload.zip')
with zipfile.ZipFile(io.BytesIO(payload)) as z:
    for n,d in json.loads(z.read('manifest.json'))['files'].items():
        if not n.startswith(('menu/','packages/acycle_deepseek-0.7.2-')): continue
        blob=z.read('objects/'+d['sha256']); assert sha(blob)==d['sha256']
        if n.endswith('.whl'):
            with zipfile.ZipFile(io.BytesIO(blob)) as w: w.extractall(rt/'python')
        else:
            p=rt/n; assert p.resolve().is_relative_to(rt/'menu')
            p.parent.mkdir(exist_ok=True,parents=True); p.write_bytes(blob)
sys.path.insert(0,str(rt/'python'))
os.environ['ACYCLE_MENU_ROOT']=str(rt/'menu')
os.environ['ACYCLE_ROOT']=str(rt/'menu/upstream/master')
from acycle_deepseek.tools import dispatch, RunError
cave=np.loadtxt(Path(__file__).parents[1]/'wtc-demo/china_1ka.tsv')
la=loadmat(rt/'menu/upstream/master/data/La04.mat')['data'][:641,[0,3]]
assert np.array_equal(cave[:,0],la[:,0])
args={'menu':'menu_waveletGUI'}; op='WaveletCoherence'
cat=dispatch('acycle_menu_catalog',dict(args,operation=op),workspace)
p=dict(operation=op,dat1=cave.tolist(),dat2=la.tolist(),pad=1,dss=.1,param=6,MonteCarloCount=300)
run=dispatch('acycle_menu_analyzer',dict(args,params=p),workspace)
assert run['completion']=='done'
jd=Path(run['output_dir']).parent/run['journal']
with h5py.File(str(jd)+'.retval.mat') as h:
    r=h['value']; r2=r['Rsq'][()].T; period=r['period'][()].ravel(); coi=r['coi'][()].ravel()
    idx=(period[:,None]<=coi)&(period[:,None]>=18)&(period[:,None]<=24)
    assert r2.shape==idx.shape and np.isfinite(r2).all()
    np.save(out/'R2.npy',r2)
    receipt=dict(release='0.7.2-3',operation=op,menu=args['menu'],version=cat['revision_pin'],
                 n=int(idx.sum()),median=float(np.median(r2[idx])),mc=300,seed=20261209)
print('Verified analyzer',receipt,flush=True)
def save():
    (out/'test.json').write_text(json.dumps(receipt,indent=2))
save()
style=dict(operation=op,plot_series=1,plot_swap=0,plot_2d=1,plot_linelog=0,plot_colorgrid=[],
    plot_colormap='parula',plot_flipx=0,plot_flipy=0,plot_phase=1,plot_coi=1,
    plot_sl=1,plot_log2pow=0,Yticks=[4,8,16,24,32,41,64,128],unit='kyr',unit_type=2)
def draw():
    q=dict(args,analyzer_run_id=run['run_id'],plt=style,dat={'pt1':4,'pt2':128})
    return dispatch('acycle_menu_plotter',q,workspace)
try:
    g=draw(); receipt['stock_phase']='ok'
except RunError as err:
    print(str(err)[:380],flush=True)
    if 'wtcthreshold' not in str(err): raise
    receipt['stock_phase']='undefined wtcthreshold'; save()
    # Reuse the immutable analyzer journal. Only the plotter changes in this disposable test copy.
    f=Path('matlab/+acmaster/+WaveletCoherence/plotter.m')
    shutil.copyfile(f,rt/'menu'/f)
    g=draw()
    receipt['test_branch_phase']=g['completion']
save()
for name,f in g['artifacts'].items():
    if name.startswith('figure_'): shutil.copyfile(f,out/Path(f).name)
assert len(list(out.glob('figure_*.png')))>=2 and g['completion']=='done'
print('Menu plot receipt',receipt)
