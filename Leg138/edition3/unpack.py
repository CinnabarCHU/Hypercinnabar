"""Extract selected public edition packages using Python's standard library."""
import argparse
import csv
import hashlib
import io
from pathlib import Path, PurePosixPath
import tempfile
import zipfile

ROOT=Path(__file__).resolve().parent

def digest(path):
    h=hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda:stream.read(1024*1024),b''):h.update(chunk)
    return h.hexdigest()

def extract(name,meta,target,verify):
    src=ROOT/meta['path']
    if src.is_file():
        if digest(src)!=meta['sha256']:raise ValueError('Archive checksum mismatch: '+name)
        witness=src
    else:
        # Some logical ZIPs are stored as smaller Git objects; assemble at most one in memory.
        with (ROOT/'package_parts.csv').open(encoding='utf8') as index:
            pieces=sorted((r for r in csv.DictReader(index) if r['package']==meta['path']),key=lambda r:int(r['sequence']))
        if not pieces:raise FileNotFoundError(src)
        chunks=[]
        for i,row in enumerate(pieces,1):
            part=(ROOT/row['part']).resolve()
            if not part.is_relative_to(ROOT) or int(row['sequence'])!=i:raise ValueError('Invalid part path or sequence')
            data=part.read_bytes()
            if len(data)!=int(row['bytes']) or hashlib.sha256(data).hexdigest()!=row['sha256']:raise ValueError('Part checksum mismatch: '+row['part'])
            chunks.append(data)
        data=b''.join(chunks)
        if len(data)!=int(meta['bytes']) or hashlib.sha256(data).hexdigest()!=meta['sha256']:raise ValueError('Archive checksum mismatch: '+name)
        witness=io.BytesIO(data)
    with zipfile.ZipFile(witness) as z:
        members=z.infolist()
        if len(members)!=int(meta['member_count']) or z.testzip() is not None:raise ValueError('Invalid archive: '+name)
        for m in members:
            path=PurePosixPath(m.filename)
            if path.is_absolute() or '..' in path.parts or '\\' in m.filename or m.is_dir():raise ValueError('Invalid archive member: '+m.filename)
            out=(target/Path(*path.parts)).resolve()
            if not out.is_relative_to(target):raise ValueError('Destination escapes target: '+m.filename)
            if verify:continue
            data=z.read(m)
            if out.exists():
                if not out.is_file() or out.read_bytes()!=data:raise ValueError('Existing file differs: '+str(out))
                continue
            out.parent.mkdir(parents=True,exist_ok=True)
            with tempfile.NamedTemporaryFile(dir=out.parent,delete=False) as tmp:
                tmp.write(data)
            temp=Path(tmp.name);temp.chmod(0o644);temp.replace(out)
    print(name,meta['member_count'],'members',meta['sha256'])

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('groups',nargs='*',help='Archive stems, for example tex-sr31-40');p.add_argument('--list',action='store_true');p.add_argument('--verify',action='store_true');p.add_argument('--output',type=Path,default=ROOT);a=p.parse_args()
    with (ROOT/'packages.csv').open(encoding='utf-8',newline='') as f:reg={Path(r['path']).stem:r for r in csv.DictReader(f)}
    if a.list:
        for n,r in reg.items():print(n,r['member_count'],r['bytes'],r['sha256'])
    else:
        for group in a.groups or list(reg):
            if group not in reg:p.error('Unknown package: '+group)
            extract(group,reg[group],a.output.resolve(),a.verify)
