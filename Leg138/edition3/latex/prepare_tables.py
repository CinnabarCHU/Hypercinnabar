"""Identify materialized source-linked reading tables in the preceding edition."""
import argparse
import csv
import hashlib
import io
import json
import re
from pathlib import Path
from zipfile import ZipFile

def archive_tables(archive, registry, output):
    out=[]
    with ZipFile(archive) as z, registry.open(encoding='utf-8-sig') as f:
        for r in csv.DictReader(f):
            if r['kind']!='table':
                continue
            raw=z.read('Leg138_Full_Edition/'+r['file'])
            assert hashlib.sha256(raw).hexdigest()==r['sha256']
            rows=list(csv.DictReader(io.StringIO(raw.decode('utf-8-sig'))))
            if not rows:continue
            cols=r['display_columns'].split('|') if r['display_columns'] else [k for k in rows[0] if k not in ('item_id','pdf_page','print_page','bbox_pt','bbox','source_pdf_page','source_print_page','source_quote','source_path','surface_row') and not k.endswith('__status')]
            cols=[c for c in cols if c in rows[0]]
            # Field review is attached to each value flagged by its paired source field.
            flagged=set()
            selected=[]
            for rr in rows:
                cells=[]
                for c in cols:
                    val=rr.get(c,'') or ''
                    key=rr.get(c+'__status','')
                    if key and any(s in key.lower() for s in ('review','disagree','ink_without_string','differ','conflict','uncertain','unresolved','candidate')):
                        val=val+' [?]';flagged.add(c)
                    cells.append(val)
                selected.append(cells)
            out.append(dict(doc_id=r['doc_id'].replace('.C',''),pdf_page=int(r['source_page']),item=r['item_id'],label=r['label'],role=r['representation'] or r['label'],note=r['editorial_note'],cols=cols,rows=selected,flags=sorted(flagged),source=r['source_path'],sha256=r['sha256']))
    output.write_text(json.dumps(out,ensure_ascii=False),encoding='utf-8')
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('archive','registry','out'):ap.add_argument('--'+n,type=Path,required=True)
    a=ap.parse_args();archive_tables(a.archive,a.registry,a.out)
