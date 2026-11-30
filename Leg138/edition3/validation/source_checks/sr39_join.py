"""Independent pixel and source-record check for the out-of-bounds SR39 Fig. 2 join."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import fitz

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
FRAME=fitz.Rect(48,46,556,478)
# Calibration against printed axis ticks. X=0 and 16 Ma; y=3 and -1 per mille.
X0,X16,Y3,YNEG1=85.55,523.75,53.2,403.0
AGE=1.8729
X=lambda v:X0+v*(X16-X0)/16
Y=lambda v:Y3+(3-v)*(YNEG1-Y3)/4
CHECK=fitz.Rect(X(AGE-.045),Y(-.40),X(AGE+.045),Y(-.90))

def measure(p,rect):
    z=p.get_pixmap(matrix=fitz.Matrix(6,6),clip=rect,colorspace=fitz.csGRAY,alpha=False)
    return dict(clip_pdf_pt=list(rect),width=z.width,height=z.height,
                gray_minimum=min(z.samples),ink_pixels_below_180=sum(v<180 for v in z.samples),
                roi_pixel_sha256=hashlib.sha256(z.samples).hexdigest())

def docsha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('chapter',type=Path);parser.add_argument('--previous',type=Path)
    parser.add_argument('--modern',type=Path);parser.add_argument('--out',type=Path,default=HERE/'sr39_join.json')
    o=parser.parse_args();assert docsha(o.chapter)=='18e62011cec4125cbda4aa8720b62e7658b64e910a9c917587d8e196d1e98d89'
    data=ROOT/'media/native/sr/official/39_02.txt';raw=data.read_bytes().splitlines()
    lines=[raw[n].decode('ascii').split('\t') for n in [21,22]]
    assert [(v[0],v[4],v[5],v[7]) for v in lines]==[('844B-4H-3,0-150','1.8729','S93/1076','-1.15'),('844B-4H-3,0-150','1.8729','S93/1111','0.70')]
    result=dict(source_lines=[22,23],source_sha256=docsha(data),source_literal_rows=lines,
                publisher_chapter_sha256=docsha(o.chapter),source_pdf_leaf=4,printed_folio=800,
                age_window_Ma=[AGE-.045,AGE+.045],isotope_window_per_mille=[-.90,-.40],
                publisher=measure(fitz.open(o.chapter)[3],CHECK))
    assert result['publisher']['ink_pixels_below_180']==0
    for name,file in [('previous_asset',o.previous),('new_asset',ROOT/'plots/assets/SR39_Figure2.pdf')]:
        if file is None:continue
        p=fitz.open(file)[0];q=measure(p,CHECK*FRAME.torect(p.rect))
        result[name]=dict(sha256=docsha(file),**q)
        assert (q['ink_pixels_below_180']>0)==(name=='previous_asset'),(name,q)
    if o.modern:
        with (ROOT/'latex/placements.csv').open() as f:
            loc=next(r for r in csv.DictReader(f) if r['item_id']=='SR.C39.FIGURE2' and r['role']=='source_position')
        page=int(loc['modern_page']);p=fitz.open(o.modern)[page-1];clip=CHECK*FRAME.torect(fitz.Rect(json.loads(loc['modern_box'])))
        result['printed_modern']=dict(sha256=docsha(o.modern),modern_page=page,**measure(p,clip))
        assert result['printed_modern']['ink_pixels_below_180']==0
    o.out.write_text(json.dumps(result,indent=2)+'\n')

if __name__=='__main__':main()
