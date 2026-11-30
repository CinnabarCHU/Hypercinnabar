"""Create an offline source distribution containing every figure read by XeLaTeX."""
import argparse
import csv
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

root=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('zip_path',type=Path)
args=p.parse_args()
required={root/r['path'] for r in csv.DictReader((root/'latex/asset_dependencies.csv').open())}
for directory in ['latex','plots','graphics/code']:
    required.update(p for p in (root/directory).rglob('*') if p.is_file())
for name in ['sources/documents.csv','sources/photos/manifest.csv','sources/photos/vcd_links.csv',
             'graphics/objects.csv','graphics/located.csv','graphics/reviewed_corrections.csv','graphics/coverage.json',
             'graphics/layout_review_queue.csv','graphics/publication_anchors.csv','validation/source_checks/vcd_printed_folios.csv','cores/pages.csv']:
    required.add(root/name)
args.zip_path.parent.mkdir(exist_ok=True,parents=True)
with ZipFile(args.zip_path,'w',compression=ZIP_DEFLATED,compresslevel=6,allowZip64=True) as z:
    for path in sorted(required):
        if '__pycache__' in path.parts or path.suffix in {'.pyc','.aux','.log','.xdv'}:continue
        if not path.is_file():raise FileNotFoundError(path)
        name='ODP138/'+path.relative_to(root).as_posix()
        info=ZipInfo(name,(2000,1,1,0,0,0))
        info.external_attr=0o100644<<16
        info.compress_type=ZIP_DEFLATED
        z.writestr(info,path.read_bytes(),compresslevel=6)
print(args.zip_path)
