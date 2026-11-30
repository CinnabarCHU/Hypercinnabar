"""Capture the publisher's selectable word layer and original display geometry.

Used only when preparing a new edition. XeLaTeX builds use generated UTF-8
source files and have no dependency on the source scans or this program.
"""
import argparse
import csv
import gzip
import json
import math
import subprocess
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import pymupdf as fitz

def extract(args):
    doc_id, source, directory = args
    result = []
    with fitz.open(source) as doc:
        for pg in doc:
            rotation = pg.rotation_matrix
            rectangles = []
            dic = pg.get_text('dict', flags=fitz.TEXTFLAGS_DICT & ~fitz.TEXT_PRESERVE_IMAGES)
            for bi,b in enumerate(dic['blocks']):
                for li,l in enumerate(b.get('lines',[])):
                    dx,dy=l['dir']
                    ddx,ddy=dx*rotation.a+dy*rotation.c,dx*rotation.b+dy*rotation.d
                    ang=round(-math.degrees(math.atan2(ddy,ddx)),2)
                    for s in l['spans']:
                        t=s['text'].strip()
                        if not t:continue
                        origin=fitz.Point(s['origin'])*rotation
                        bbox=fitz.Rect(s['bbox'])*rotation
                        ff=s['font'].lower()
                        face='S' if any(n in ff for n in ('helv','arial','sans','gothic')) else ''
                        if 'bold' in ff or s['flags']&16:face+='B'
                        if any(n in ff for n in ('italic','oblique')) or s['flags']&2:face+='I'
                        if not face:face='R'
                        # Correct the baseline for spaces stripped from a span.
                        # Most PDF scans use a horizontal offset to position each word.
                        raw=s['text']
                        if raw!=t and len(raw):
                            lead=(len(raw)-len(raw.lstrip()))/len(raw)
                            spanlen=abs(bbox.width*ddx)+abs(bbox.height*ddy)
                            origin.x+=lead*spanlen*ddx
                            origin.y+=lead*spanlen*ddy
                        length=(abs(bbox.width*ddx)+abs(bbox.height*ddy))*len(t)/max(1,len(raw))
                        rectangles.append([bi,li,*map(lambda a:round(a,2),[origin.x,origin.y,bbox.x0,bbox.y0,bbox.x1,bbox.y1,length,s['size']]),ang,face,t])
            result.append({'w':float(pg.rect.width),'h':float(pg.rect.height),'items':rectangles})
    dest=directory/(doc_id+'.json.gz')
    with gzip.open(dest,'wt',encoding='utf-8',compresslevel=2) as f:
        json.dump(result,f,ensure_ascii=False,separators=(',',':'))
    return doc_id,len(result),sum(len(p['items']) for p in result)
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sources',type=Path,required=True)
    parser.add_argument('--registry',type=Path,required=True)
    parser.add_argument('--out',type=Path,required=True)
    parser.add_argument('--jobs',type=int,default=4)
    args=parser.parse_args();args.out.mkdir(parents=True,exist_ok=True)
    with args.registry.open() as f:docs=list(csv.DictReader(f))
    jobs=[(p['doc_id'],args.sources/(p['doc_id']+'.pdf'),args.out) for p in docs]
    with ProcessPoolExecutor(args.jobs) as pool:
        for stats in pool.map(extract,jobs,chunksize=1):print(*stats,flush=True)
