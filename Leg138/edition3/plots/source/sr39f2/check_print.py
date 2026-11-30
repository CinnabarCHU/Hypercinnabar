"""Compare table-derived point positions to the printed ink in a supplied SR39 PDF."""
import argparse
import csv
import gzip
import hashlib
import json
from pathlib import Path

import fitz
import numpy as np
from scipy.ndimage import distance_transform_edt

parser=argparse.ArgumentParser()
parser.add_argument('chapter',type=Path)
args=parser.parse_args()
if hashlib.sha256(args.chapter.read_bytes()).hexdigest()!='18e62011cec4125cbda4aa8720b62e7658b64e910a9c917587d8e196d1e98d89':
    raise SystemExit('Provide the archived SR39 chapter, identified in sources/documents.csv.')
page=fitz.open(args.chapter)[3]
scale=3
pix=page.get_pixmap(matrix=fitz.Matrix(scale,scale),colorspace=fitz.csGRAY)
im=np.frombuffer(pix.samples,dtype='u1').reshape(pix.height,pix.width)
d=distance_transform_edt(im>135)/scale
x0,x16,y3,yminus1=85.55,523.75,53.2,403.0
folder=Path(__file__).resolve().parent
with gzip.open(folder/'figure2-points.csv.gz','rt') as f:
    rows=[r for r in csv.DictReader(f) if r['selection']=='legend_series' and r['inside_print_axes']=='1']
def audit(shift):
    x=np.array([x0+float(r['age_ma'])*(x16-x0)/16 for r in rows])
    y=np.array([y3+(3-float(r['d13c']))*(yminus1-y3)/4 for r in rows])
    return d[((y+shift)*scale).round().astype(int),(x*scale).round().astype(int)]
measure=audit(0)
print(json.dumps({'method':'Distance in source PDF points to any grayscale ink <=135 at 216dpi; proximity can also come from overlapping tracks or their joins.',
    'visible_rows':len(rows),'within_1pt':int((measure<=1).sum()),'within_2pt':int((measure<=2).sum()),
    'median_distance_pt':float(np.median(measure)),
    'control_shift_down_12pt_within_2pt':int((audit(12)<=2).sum())},indent=2))
