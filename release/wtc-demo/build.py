"""Reproducible demo overlay on the verified Light release. Only the build needs SciPy."""
import sys, io, json, zipfile, hashlib, tarfile, urllib.request, shutil
from pathlib import Path
import numpy as np
from scipy.io import loadmat
here=Path(__file__).resolve().parent
repo=here.parents[1]
target=Path(sys.argv[1]).resolve()/'Acycle_Harness_Light_0.7.2-demo.6'
target.mkdir(parents=True,exist_ok=True)
base=Path(sys.argv[2]) if len(sys.argv)>2 else target.parent/'light.zip'
if not base.exists():
    url='https://github.com/CinnabarCHU/Hypercinnabar/releases/download/acycle-3.1.1-harness-v0.7.2-rc.2/Acycle_Harness_Light_0.7.2-3.zip'
    base.write_bytes(urllib.request.urlopen(url,timeout=90).read())
def sha(b):return hashlib.sha256(b).hexdigest()
assert sha(base.read_bytes())=='c407bda69e35d88cf1392f9da4472f27bd9a3fa0aca2da6dcc7ae1bcb76355f2'
outer=zipfile.ZipFile(base)
def original(n):return outer.read('Acycle_Harness_Light_0.7.2-3/'+n)
src=zipfile.ZipFile(io.BytesIO(original('payload.zip')))
spec=json.loads(src.read('manifest.json'))['files']
def get(n):
    h=spec[n]['sha256']; b=src.read('objects/'+h);assert sha(b)==h;return b
for name in ['Install.command','Remove.command','Check.command','Open-Acycle.command','LICENSE']:
    f=target/name;f.write_bytes(original(name))
    if name.endswith('command'):f.chmod(0o755)
def save(n,s):
    f=target/n;f.parent.mkdir(exist_ok=True,parents=True);f.write_text(s,encoding='utf-8')
shutil.copytree(here/'files',target,dirs_exist_ok=True,ignore=shutil.ignore_patterns('__pycache__','*.pyc'))
# Keep only one copy of the original desktop with its pinned sources.
files={k:v for k,v in spec.items() if k.startswith('acycle/')}
with zipfile.ZipFile(target/'payload.zip','w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
    for h in sorted({e['sha256'] for e in files.values()}):
        b=src.read('objects/'+h);assert sha(b)==h
        z.writestr('objects/'+h,b)
    z.writestr('manifest.json',json.dumps(dict(files=files)))
save('DISTRIBUTION.json',json.dumps(dict(version='0.7.2-demo.6',base='0.7.2-3',payload_sha256=sha((target/'payload.zip').read_bytes()),file_count=len(files)),indent=2))
# Ship only Acycle source inputs; NOAA data must actually be fetched or supplied.
la=loadmat(io.BytesIO(get('acycle/upstream/master/data/La04.mat')))['data']
assert np.array_equal(la[:2601,0],np.arange(2601))
pairs={'La04_obliquity':la[:2601,[0,2]],'La04_precession':la[:641,[0,3]]}
(target/'inputs').mkdir(exist_ok=True)
(target/'inputs/LR04stack5320ka.txt').write_bytes(get('acycle/upstream/master/data/Examples/LR04stack5320ka.txt'))
for name,data in pairs.items():
    np.savetxt(target/'inputs'/(name+'.txt'),data,delimiter='\t',fmt=['%d','%.17g'])
photo=target.parent/'Signal_1.tif'
if not photo.exists():
    photo.write_bytes(urllib.request.urlopen("https://zenodo.org/records/7556983/files/Signal_1.tif?download=1",timeout=80).read(100000))
assert sha(photo.read_bytes())=='8e1957b6c8c51a0eba310f55f48a968b8d7384c83738f5bf311b6d7583ecff93'
shutil.copyfile(photo,target/'inputs/Signal_1.tif')
save('inputs/SHA256.json' ,json.dumps({f.name:sha(f.read_bytes()) for f in sorted((target/'inputs').glob('*')) if f.suffix in ('.txt','.tif')},indent=2))
# Separate named copy of the distributed GUI. Leave both upstream trees untouched.
code='acycle/upstream/master/code/'
def script(n):
    return get(code+n+'.m').decode('utf-8',errors='replace').replace('\r\n','\n')
def changed(s,key,new):
    assert key in s,key
    return s.replace(key,new)
def store(n,s):
    save('desktop/'+n+'.m','% Demo adaptation of Acycle 3.1.1 (dcba427), see SOURCES.md\n'+s)
gui=script('guicode/waveletGUI')
gui=changed(gui,'function varargout = waveletGUI(varargin)','function varargout = demoWaveletGUI(varargin)')
gui=gui[:gui.index('acgui.state(handles.waveletGUIfig, handles);')]+"""demoConfigure(handles,ctx.demoOptions);
acgui.state(handles.waveletGUIfig,handles);
varargout{1}=handles.waveletGUIfig;
end

"""+gui[gui.index('function handles = buildUI'):]
gui=changed(gui,"figure('Name','Acycle: Wavelet',","figure('Visible','off','Name','Acycle: Wavelet',")
gui=changed(gui,"[~,period,~,coi] = wavelet(data(:,2),dt,pad,dss,s0,j1,mother,param);",
    "fac=4*pi/(6+sqrt(38)); period=fac*s0; coi=fac/sqrt(2)*dt*floor((numel(time)-1)/2);")
gui=changed(gui,'delete(src);','close(src);')  # Cmd/Ctrl-W must signal review cancellation too
gui=changed(gui,'wavecoh_readGUI;','demoRead;')
gui=changed(gui,'wavecoh_update_plots;','demoPlots;')
store('demoWaveletGUI',gui)
read=script('package/wavelet/wavecoh_readGUI')
read=changed(read,"s2(s2 == ' ') = [];","s2 = strtrim(s2);")
store('demoRead',changed(read,'wtcML;','demoWtcML;'))
store('demoWtcML',changed(script('package/wavelet/wtcML'),'wtcsignif(','demoWtcSignif('))
sig=changed(script('package/wavelet/wtcsignif'),'wtcsignif(','demoWtcSignif(')
sig=changed(sig,'last.mccount>=mccount','last.mccount==mccount')
sig=changed(sig,'if (last.mccount==mccount) && (isequal(checkvalues,last.checkvalues))',
    'if (last.mccount==mccount) && isequal(checkvalues,last.checkvalues) && isequal(ar1,last.ar1) && isequal(pad,last.pad)')
sig=changed(sig,"save(cachefilename,'mccount','checkvalues','wtcsig')","save(cachefilename,'mccount','checkvalues','wtcsig','ar1','pad')")
sig=changed(sig,"cachedir=fullfile(cachedir,'.cache');","cachedir=fullfile(cachedir,'.cache'); if ~isfolder(cachedir), mkdir(cachedir); end")
store('demoWtcSignif',sig)
draw=script('package/wavelet/wavecoh_update_plots')
draw=changed(changed(draw,'wavecoh_update_wtc','demoMap'),'wavecoh_update_xwt','demoCross')
draw=draw.replace('[0.54,0.54,0.42,0.40]','[0.406,0.21,0.576,0.70]')
for j in [1,2]:
    draw=changed(draw,f"ylabel('Value of series #{j}')",f"demoSeriesLabel(handles.edit{j}.String,{j})")
store('demoPlots',changed(draw,'figure(handles.waveletGUIfig)','% Focus stays on the result.'))
for kind,file in [('wtc','demoMap'),('xwt','demoCross')]:
    s=script('package/wavelet/wavecoh_update_'+kind)
    s=changed(s,'pcolor(','imagesc(').replace('shading interp','')
    if kind=='xwt': s=s.replace('[0.54,0.08,0.42,0.40]','[0.04,0.06,0.45,0.34]')
    if kind=='wtc':
        s += """
if plot_swap == 0
    demoAxis=gca;
    xlabel(demoAxis,'Age (ka)');
    title(demoAxis,'Wavelet coherence (R^2)');
    oldPos=demoAxis.Position;
    cb=colorbar(demoAxis,'eastoutside');
    cb.Units='normalized';
    cb.Position=[.917 oldPos(2) .013 oldPos(4)];
    cb.Ticks=0:.2:1;
    demoAxis.Position=oldPos;
end
"""
    store(file,s)
# Reuse the shipped, session-authorized attachment code with local SVG delivery.
with tarfile.open(fileobj=io.BytesIO(get('packages/dsh-acycle-0.7.2.tgz')),mode='r:gz') as pkg:
    js=pkg.extractfile('package/attachments.mjs').read().decode()
    js=changed(js,"const OUTPUT_EXTENSIONS = new Set([","const OUTPUT_EXTENSIONS = new Set(['.svg', ")
    js=changed(js,"['.csv', '.mat', '.zip']","['.svg', '.csv', '.mat', '.zip']")
    js=changed(js,'...pngPaths.slice(0, 3), ...usefulFiles','...pngPaths.slice(0, 1), ...usefulFiles, ...pngPaths.slice(1)')
    save('attachments.mjs',js)
# Keep the verified profile checks, ownership checks and official install/remove CLI.
s=original('setup.py').decode()
s=s[:s.index('def python_environment')]+s[s.index('def choose'):]
s=s[:s.index('def package_bundle')]+(here/'installer.py.inc').read_text()+'\n\n'+s[s.index('def host('):]
s=changed(s,'dsh-acycle','dsh-acycle-wtc-demo6').replace('0.7.2-light.3','0.7.2-demo.6')
s=s.replace('preset-acycle','preset-wtcdemo6').replace('acycle-native','wtcdemo6-native')
s=s[:s.index("    print('接入完成")]+"""    print('演示版安装完成。重新打开 Harness，选择 Acycle Demo 6，新建会话。')


"""+s[s.index('def remove('):]
s=s[:s.index('def check(')]+"""def check(root=ROOT):
    settings=configured(root)
    unpack(root)
    package_bundle(settings,root)
    run([settings['python'],'-I',root/'demo.py','check'])


def open_acycle(root=ROOT):
    run([configured(root)['python'],'-I',root/'demo.py','warm'])


"""+s[s.index('def main('):]
save('setup.py',s)
print(target)
