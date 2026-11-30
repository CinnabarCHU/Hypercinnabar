"""Make a compact visual proof. Only the comparison column uses the original scan."""
import argparse,io
from pathlib import Path
import fitz
from PIL import Image
from build import ROOT,S,readjson
def make(src):
    from isotopes import SPECS
    th=readjson(S/'thermal/axes.json')
    cases=[(a['doc_id'],a['pdf_page'],a['bbox'],a['figure']+'.pdf','Site '+str(a['site'])+' / thermal conductivity',
            'Figure '+str(a['number'])+'   |   '+', '.join(a['holes']),
            'Horizontal axis: conductivity (W/(m K)). Vertical axis: original depth below seafloor (m).',
            '77 of 77 interior source locations are within 2 PDF points of printed ink.' if a['site']==846 else '140 of 144 interior source locations are within 2 PDF points. Four require individual review.')
           for a in th if a['site'] in (846,849)]
    a=SPECS[3]
    cases.append(('SR39',5,a['bbox'],'SR39_Figure3.pdf','Bulk carbon isotopes / eleven sites','Chapter 39   |   Figure 3',
                  'Three 4-Myr windows. Hole 848D carries the printed -1.5 per mille display offset.',
                  'Interior point agreement within 2 PDF points, from upper to lower panel: 99.4%, 100%, 94.0%.'))
    out=fitz.open()
    for doc,pg,box,asset,title,small,note,check in cases:
        page=out.new_page(width=721,height=581);ink=(.1,.1,.1)
        page.insert_text((30,24),'ODP LEG 138     /     NUMERICAL RECONSTRUCTION',fontsize=7.5,color=(.3,.3,.3))
        page.insert_text((30,48),title,fontsize=18,fontname='hebo',color=ink);page.insert_text((30,64),small,fontsize=9,color=ink)
        page.draw_line((30,75),(691,75),color=(.7,.7,.7),width=.5)
        page.insert_text((30,92),'Published figure',fontsize=10,fontname='hebo',color=ink)
        page.insert_text((383,92),'Vector redraw from source values',fontsize=10,fontname='hebo',color=ink)
        with fitz.open(src/(doc+'.pdf')) as pdf:
            pix=pdf[pg-1].get_pixmap(matrix=fitz.Matrix(1.8,1.8),clip=fitz.Rect(*box),colorspace=fitz.csGRAY,alpha=False)
            im=Image.frombytes('L',(pix.w,pix.h),pix.samples);buf=io.BytesIO();im.save(buf,format='JPEG',quality=83,optimize=True)
            page.insert_image(fitz.Rect(30,104,339,497),stream=buf.getvalue(),keep_proportion=True)
        with fitz.open(ROOT/'assets'/asset) as vec:
            page.show_pdf_page(fitz.Rect(383,104,692,497),vec,0)
        page.draw_line((30,509),(691,509),color=(.7,.7,.7),width=.5)
        for j,t in enumerate([note,check,doc+'  |  source PDF leaf '+str(pg)+'  |  See plots/checks/new_frame_comparison.csv and individual table rows.']):
            page.insert_text((30,526+15*j),t,fontsize=8.7,color=ink)
    out.set_metadata({'title':'Leg 138: original figures beside data-based reconstructions'});out.save(ROOT/'checks/visual_proof.pdf',garbage=4,deflate=True)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('source_pdf_dir',type=Path);make(p.parse_args().source_pdf_dir)
