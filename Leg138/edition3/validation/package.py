"""Create a compact research bundle with per-member digests; the finished book is distributed separately."""
import argparse
import hashlib
import sys
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT=Path(__file__).resolve().parents[1]
SKIP={'.git','__pycache__','.DS_Store','.pytest_cache','ODP138_Modern.pdf','SHA256SUMS'}
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('output',type=Path)
    ap.add_argument('--acceptance',type=Path)
    args=ap.parse_args()
    output=args.output.resolve()
    if output.is_relative_to(ROOT):sys.exit('Choose an output path outside the corpus.')
    entries={p.relative_to(ROOT).as_posix():p for p in ROOT.rglob('*') if p.is_file() and not SKIP.intersection(p.relative_to(ROOT).parts) and p.suffix not in ('.aux','.pyc','.log','.xdv','.wal','.shm')}
    if args.acceptance: entries['ODP138_Acceptance.html']=args.acceptance
    sums=[]
    def append(z,name,contents):
        item=ZipInfo('ODP138/'+name,date_time=(2000,1,1,0,0,0))
        item.create_system=3
        item.external_attr=0o100644<<16
        z.writestr(item,contents,compress_type=ZIP_DEFLATED,compresslevel=6)
    with ZipFile(output,'w',allowZip64=True) as z:
        for name,p in sorted(entries.items()):
            raw=p.read_bytes()
            sums.append(hashlib.sha256(raw).hexdigest()+'  '+name+'\n')
            append(z,name,raw)
        append(z,'SHA256SUMS',''.join(sums).encode('utf-8'))
    print(f'{output.name}: {len(entries):,} files plus SHA256SUMS, {output.stat().st_size:,} bytes')
if __name__=='__main__':main()
