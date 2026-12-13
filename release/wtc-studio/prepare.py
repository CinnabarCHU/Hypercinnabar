"""Create a fresh, authenticated-by-hash Acycle runtime from the same public Light release."""
from pathlib import Path
from zipfile import ZipFile
import sys, os, json, io, hashlib, urllib.request, shutil, runpy, time
here=Path(__file__).resolve().parent
root=Path(os.environ["STUDIO"]).resolve()
take=root/"Takes"/"take-20261213-000000-00000001"
state=take/"state"
sha=lambda b: hashlib.sha256(b).hexdigest()
def get(url,expected):
    for i in range(3):
        try:
            with urllib.request.urlopen(url, timeout=75) as f:
                raw=f.read()
            if sha(raw)!=expected:raise ValueError('unexpected input hash')
            return raw
        except OSError:
            if i==2:raise
            time.sleep(1)
def prepare():
    for sub in ['workspace','state','inputs','reference','runtime']:
        (take/sub).mkdir(parents=True,exist_ok=True)
    (root/'state').mkdir(exist_ok=True)
    for file in ['demo.py','study.py','start_acycle.m','shot.json']:
        shutil.copyfile(here/file,take/file)
    shutil.copytree(here/'desktop',take/'desktop')
    url='https://github.com/CinnabarCHU/Hypercinnabar/releases/download/acycle-3.1.1-harness-v0.7.2-rc.2/Acycle_Harness_Light_0.7.2-3.zip'
    archive=ZipFile(io.BytesIO(get(url,'c407bda69e35d88cf1392f9da4472f27bd9a3fa0aca2da6dcc7ae1bcb76355f2')))
    z=ZipFile(io.BytesIO(archive.read('Acycle_Harness_Light_0.7.2-3/payload.zip')))
    files=json.loads(z.read('manifest.json'))['files']
    for name,meta in files.items():
        if not name.startswith('acycle/'):continue
        dest=(take/'runtime'/name).resolve()
        assert dest.is_relative_to(take/'runtime')
        data=z.read('objects/'+meta['sha256'])
        assert sha(data)==meta['sha256']
        dest.parent.mkdir(parents=True,exist_ok=True)
        dest.write_bytes(data)
    # Use the two Acycle Example catalog entries from the same pinned upstream.
    # Some Light packages omit example assets. Fetch only the exact missing file.
    study=runpy.run_path(str(take/'study.py'))
    checks=study['INPUTS'];sources={}
    for filename,digest in checks.items():
        native=take/'runtime/acycle/upstream/master/data/Examples'/filename
        if native.is_file():
            b=native.read_bytes()
            origin='Acycle Light / data/Examples'
        else:
            b=get('https://raw.githubusercontent.com/mingsongli/acycle/'+study['VERSION']+'/data/Examples/'+filename,digest)
            origin='Acycle upstream / data/Examples'
        assert sha(b)==digest,filename
        (take/'inputs'/filename).write_bytes(b)
        sources[filename]=dict(retrieval=origin,sha256=digest)
    (take/'inputs/SHA256.json').write_text(json.dumps(checks))
    (take/'inputs/examples.json').write_text(json.dumps(sources))
    shot=json.loads((take/'shot.json').read_text())
    settings=dict(root=str(take),workspace=str(take/'workspace'),matlab=shutil.which('matlab'),python=sys.executable,pace=shot['pace'],tip_hold_seconds=shot['tip_hold_seconds'])
    (state/'settings.json').write_text(json.dumps(settings))
    print('WTC inputs and Acycle files verified.')
if __name__=='__main__':prepare()
