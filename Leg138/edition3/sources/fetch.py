"""Fetch hash-pinned Leg 138 publication originals into a separate local archive."""
import argparse,csv,hashlib,os,tempfile,urllib.request,zipfile,shutil
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
BASE=Path(__file__).resolve().parent
def table(name):
 with (BASE/name).open(encoding='utf-8',newline='') as f:return list(csv.DictReader(f))
def main():
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument('--dest',type=Path,required=True,help='Directory to receive original document/core-photo PDFs')
 p.add_argument('--id',action='append',default=[],help='Publication ID (IR11, SR15, SP...) or archive-photo ID (846A1H)')
 p.add_argument('--all-publications',action='store_true');p.add_argument('--all-photos',action='store_true')
 p.add_argument('--workers',type=int,default=3);p.add_argument('--archive-dir',type=Path,help='Use frozen source ZIPs from this directory instead of network')
 args=p.parse_args()
 pubs={r['doc_id']:(r['url'],r['sha256']) for r in table('documents.csv')}
 photos={r['core_id']:(r['source_url'],r['pdf_sha256']) for r in table('photos/manifest.csv')}
 idx=pubs|photos
 names=list(dict.fromkeys(args.id+(list(pubs) if args.all_publications else [])+(list(photos) if args.all_photos else [])))
 if not names or not set(names)<=idx.keys():p.error('Supply valid document/optical IDs or a collection switch. See documents.csv and photos/manifest.csv.')
 backup={r['doc_id']:(r['archive_name'],r['archive_path']) for r in table('backup_documents.csv')}
 args.dest.mkdir(parents=True,exist_ok=True)
 def save(id):
  url,expected=idx[id];dest=args.dest/(id+'.pdf')
  if dest.exists():
   with dest.open('rb') as f:digest=hashlib.file_digest(f,'sha256').hexdigest()
   if digest!=expected:raise ValueError(f'{dest} is an existing different document; preserve it and choose a separate destination.')
   return id+' verified'
  with tempfile.NamedTemporaryFile(dir=args.dest,delete=False,prefix=id+'.',suffix='.part') as file:tmp=Path(file.name)
  try:
   with tmp.open('wb') as sink:
    if args.archive_dir:
     zname,member=backup[id] if id in pubs else ('ODP138_Sources_Core_Plates.zip','Leg138/plates/primary/VOLUME/CORES/IMAGES/'+url.rsplit('/',1)[1])
     with zipfile.ZipFile(args.archive_dir/zname) as z,z.open(member) as raw:shutil.copyfileobj(raw,sink)
    else:
     with urllib.request.urlopen(url,timeout=100) as raw:shutil.copyfileobj(raw,sink)
   with tmp.open('rb') as f:digest=hashlib.file_digest(f,'sha256').hexdigest()
   if digest!=expected:raise ValueError(f'{id}: source digest differs ({digest}). Frozen version not replaced.')
   os.replace(tmp,dest)
   return id+' acquired and verified'
  finally:
   tmp.unlink(missing_ok=True)
 with ThreadPoolExecutor(max(1,min(args.workers,10))) as pool:
  for result in pool.map(save,names):print(result)
if __name__=='__main__':main()
