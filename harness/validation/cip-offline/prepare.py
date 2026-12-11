"""Freeze just one participant's inputs. All download/installation precedes model access."""
from pathlib import Path
from zipfile import ZipFile
from urllib.request import urlopen, Request
import csv, hashlib, io, json, os, sys
import numpy as np
P=Path
Z='https://zenodo.org/records/7556983/files/'
C='https://www.cyclostratigraphy.org/fileadmin/user_upload/Microsite_Cyclostratigraphy/CIP_cases/CIPII/'
L='https://github.com/CinnabarCHU/Hypercinnabar/releases/download/acycle-3.1.1-harness-v0.7.2-rc.2/Acycle_Harness_Light_0.7.2-3.zip'
src={
'A':('set1.tif',Z+'Signal_1.tif?download=1','8e1957b6c8c51a0eba310f55f48a968b8d7384c83738f5bf311b6d7583ecff93'),
'B':('set2.xls',Z+'Signal_2.xls?download=1','b77fe5596e701eef7a42a63bfe28d037cd6d748b8773c0dc9d50706f024aa33f'),
'C':('set3.csv',Z+'Signal_3.csv?download=1','12362944ddd7fb048b179086a0443d6a1e5dad0b55ea00258b0e9ed37c41ea6a'),
'D':('set4.zip',C+'CIP2.0_Case_1.zip','cf9f6efec6573089a07a7dfeb3dc000facbf5e825d25af1f4c2f0facc584c7c0'),
'E':('set5.xls',C+'CIP2_Case2.xls','04f1dbf8dc1d26030263f7328b3730743b5401e790e9d924d4d7ed2542cc31a7'),
'fig':('original_t3.pdf',Z+'CIP_CaseStudies_corrected.pdf?download=1','854dfbed81db52a3f48418460b47e1a9adf38975a29784d8195c8fcf745a2b1d'),
'light':('light.zip',L,'c407bda69e35d88cf1392f9da4472f27bd9a3fa0aca2da6dcc7ae1bcb76355f2')}
def sha(b):return hashlib.sha256(b).hexdigest()
def fetch(k):
 name,url,checksum=src[k]; cache=os.getenv('CIP_PREP_CACHE')
 if cache:b=(P(cache)/name).read_bytes()
 else:
  for i in range(3):
   try:
    with urlopen(Request(url,headers={'User-Agent':'academic-reproducibility/1'}),timeout=65) as resp:b=resp.read(100_000_001)
    break
   except OSError:
    if i==2:raise
 if sha(b)!=checksum:raise ValueError('Pinned academic or release file failed checksum: '+k)
 return b
def writej(p,v):p.write_text(json.dumps(v,ensure_ascii=False,allow_nan=False),encoding='utf-8')
def prepare(k,d):
 import pandas as pd
 from PIL import Image
 d.mkdir(parents=True,exist_ok=False); b=fetch(k); imgs=[];supp={}
 unit='cm' if k=='E' else 'm'
 U={
 'A':('Pelagic carbonate-rich late Miocene core, top to bottom 26.38 m. The Tortonian–Messinian boundary is estimated at 15–20 m from independent seismic/biostratigraphy; no Pliocene. The core was recovered complete and continuous. The supplied RGB core strip is imaged top to bottom. Numeric tools can measure row-median red, green, blue, or luminance at pixel centers. Determine duration, uncertainties, suspect gaps if evidence, possible 2.4 Myr eccentricity extremes and depths. Floating age is kyr OLDER than the top at 0 m. Absolute tuning is optional.',[4,7.5,15,22.5,25]),
 'B':('High latitude Quaternary magnetic susceptibility with unknown climate response. Youngest sediments were not recovered. Site biostratigraphy only bounds all samples within 0.5–2 Ma; these limits are not tie points. Estimate total top-to-base elapsed time and separately the time represented by retained sediment. Assess any internal hiatus, its depth/duration if supported, and possible 405-kyr extrema with uncertainty. Floating age is kyr YOUNGER than the bottom; state bottom coordinate (nominal 10 m). Absolute tuning optional.',[2,4,6,8]),
 'C':('Late Devonian Famennian outer carbonate ramp, Australia. A 394.5 m stratigraphic section sampled every 15 cm; conodont samples at approximately 10-m spacing. See the provided stratigraphic sketch and chart; the numerical coordinate is HEIGHT IN METRES, increasing upwards. Estimate duration, evidence of any gaps, possible 2.4-Myr eccentricity extrema with uncertainties. Floating age is kyr YOUNGER than the base (0 m). No dated astronomical phase template is supplied.',[145,155,175,185,350]),
 'D':('Early to middle Eocene composite marine Al/Ti XRF ratio, two-hole splice. Independently investigate astronomical imprint across 140–285 m composite depth. Rate precession, obliquity and eccentricity separately on 1 (none) to 5 (clear). Examine possible hiatus(es). Give relative (kyr OLDER than 140 m) and if supported absolute ages (Ma). Estimate the duration and uncertainty of C23r using measured boundary depths. If supported, discuss any event at 225–245 m; extracting an eccentricity waveform or celestial frequencies is optional. The supplied calcareous fossil ages are independent, sometimes discordant brackets, not exact points. Reversal depths have no absolute ages supplied. Do not rely on any pre-existing tuned solution.',list(range(150,281,10))),
 'E':('Magnetic susceptibility core from offshore Southeast Asia, attributed by magnetostratigraphy to the Brunhes normal chron. Assess whether there is an astronomical imprint (1=none, 5=clear); identify or reject precession, obliquity and eccentricity, estimate total duration. Supply a floating chronology in kyr OLDER than the record top and the age of the bottom. Absolute tuning, including top age, is optional. An inconclusive or non-orbital result is valid if justified. Depth units are cm.',[100,200,300,400,500])
 }
 prompt,levels=U[k]; channels=['proxy']
 if k=='A':
  im=Image.open(io.BytesIO(b)).convert('RGB');a=np.array(im);y=np.median(a,axis=1);x=(np.arange(len(y))+.5)*26.38/len(y)
  channels=['red','green','blue','luma']
  for j,c in enumerate(channels):np.savetxt(d/(c+'.csv'),np.column_stack([x,y[:,j] if j<3 else y@[.2126,.7152,.0722]]),delimiter=',',fmt='%.12g')
  im.resize((144,im.height),Image.Resampling.NEAREST).save(d/'view1.png');imgs=['view1.png']
 elif k in ('B','E'):
  a=pd.read_excel(io.BytesIO(b),header=0,usecols=[0,1]).apply(pd.to_numeric,errors='raise').to_numpy(float)
  if k=='B':a[:,0]/=100
  if k=='E':levels=levels+[float(a[-1,0])]
 elif k=='C':
  import fitz
  a=np.loadtxt(io.BytesIO(b),delimiter=',',skiprows=1)
  pdf=fitz.open(stream=fetch('fig'),filetype='pdf')
  for j,idx in enumerate((3,4)):
   page=pdf[idx]; pix=page.get_pixmap(matrix=fitz.Matrix(1.5,1.5),clip=page.get_image_rects(page.get_images()[0][0])[0])
   name='view'+str(j+1)+'.png';pix.save(d/name);imgs.append(name)
 else:
  import openpyxl
  with ZipFile(io.BytesIO(b)) as z:
   p='CIP2.0_Case_1/IODP_Site_U1514_'
   a=pd.read_csv(io.BytesIO(z.read(p+'splice_AlTi.csv'))).iloc[:,:2].to_numpy(float)
   a=a[np.isfinite(a).all(axis=1)&(a[:,0]>=140)&(a[:,0]<=285)]
   wb=openpyxl.load_workbook(io.BytesIO(z.read(p+'biostrat_datums.xlsx')),read_only=True,data_only=True)
   supp={'reversal_boundary_mcd':[],'fossil_age_Ma_and_mcd_brackets':[]}
   for row in list(wb['Paleomag'].values)[4:]:
    if isinstance(row[3],(float,int)):supp['reversal_boundary_mcd'].append([row[0],row[3]])
   for sheet,j in [('Nannofossil biostrat',6),('Foraminifer biostrat',7)]:
    for row in list(wb[sheet].values)[5:]:
     if isinstance(row[1],(int,float)) and isinstance(row[4],(int,float)) and isinstance(row[j],(int,float)):
      supp['fossil_age_Ma_and_mcd_brackets'].append([row[0],row[1],*sorted([row[4],row[j]])])
 if k!='A':
  if not np.isfinite(a).all() or len(a)<100:raise ValueError('invalid observations')
  np.savetxt(d/'proxy.csv',a,delimiter=',',fmt='%.14g');x=a[:,0]
 h={p.name:sha(p.read_bytes()) for p in d.iterdir() if p.is_file()}
 writej(d/'brief.json',dict(prompt=prompt,levels=levels,unit=unit,channels=channels,images=imgs,context=supp,rows=len(x),range=[float(np.min(x)),float(np.max(x))],hashes=h))
def runtime(d):
 if d.exists():raise ValueError('Requires fresh directory')
 d.mkdir(parents=True)
 with ZipFile(io.BytesIO(fetch('light'))) as outer:
  data=outer.read('Acycle_Harness_Light_0.7.2-3/payload.zip')
 with ZipFile(io.BytesIO(data)) as z:
  manifest=json.loads(z.read('manifest.json'))['files']
  for n,x in manifest.items():
   numerical=n.startswith('menu/upstream/master/code/seriesanalysis/') and n.endswith('.m')
   gui=n=='menu/upstream/master/code/guicode/RobotGUI.m'
   wheel=n=='packages/acycle_deepseek-0.7.2-py3-none-any.whl'
   if not (numerical or gui or wheel):continue
   b=z.read('objects/'+x['sha256']);assert sha(b)==x['sha256']
   if numerical or gui:
    q=d/'upstream'/P(n).relative_to('menu/upstream/master')
    q.parent.mkdir(parents=True,exist_ok=True);q.write_bytes(b)
   else:
    with ZipFile(io.BytesIO(b)) as w:
     target=d/'adapter';target.mkdir(exist_ok=True)
     for f in w.namelist():
      if f.startswith('acycle_deepseek/matlab/') and f.count('/')==2 and (f.endswith('.m') or f.endswith('/source_registry.json')):(target/P(f).name).write_bytes(w.read(f))
 assert all((d/p).is_file() for p in ('adapter/acycle_batch.m','adapter/source_registry.json','upstream/code/seriesanalysis/redconfML.m','upstream/code/guicode/RobotGUI.m'))
if __name__=='__main__':
 k,d,r=sys.argv[1:];prepare(k,P(d));runtime(P(r))
 print('Verified participant inputs and numerical runtime; no provider credential used.')
