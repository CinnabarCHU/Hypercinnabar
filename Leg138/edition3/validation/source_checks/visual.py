"""Render publication-vs-actual-edition inspection panels. Requires PyMuPDF and Pillow."""
import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
import fitz
from PIL import Image, ImageChops

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]

def read_csv(name):
    with (ROOT/name).open() as f:return list(csv.DictReader(f))

def string_sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def view(page, box):
    clip=fitz.Rect(box) & page.rect
    scale=min(2.3,980/max(clip.width,clip.height))
    pix=page.get_pixmap(matrix=fitz.Matrix(scale,scale),clip=clip,alpha=False)
    return Image.frombytes('RGB',(pix.width,pix.height),pix.samples)

def png(im):
    f=io.BytesIO();im.save(f,'PNG',optimize=True);return f.getvalue()

def wrap(p,box,text,size=9):
    n=p.insert_textbox(fitz.Rect(box),text,fontsize=size,fontname='helv',color=(.13,.17,.22),lineheight=1.22)
    assert n>=0,(box,text)

def main():
    a=argparse.ArgumentParser(description=__doc__);a.add_argument('pdf',type=Path);a.add_argument('publisher_pdf_dir',type=Path)
    a.add_argument('--out',type=Path,default=HERE/'visual_pairs.pdf');a.add_argument('--json',type=Path,default=HERE/'visual_details.json')
    a.add_argument('--proof',action='store_true',help='inspect the ten-leaf layout proof rather than the complete release PDF')
    o=a.parse_args()
    docs={r['doc_id']:r for r in read_csv('sources/documents.csv')}
    leaves={(r['doc_id'],r['pdf_page']):r for r in read_csv('latex/page_map.csv')}
    placements=read_csv('latex/placements.csv'); plots=read_csv('plots/manifest.csv')
    out=fitz.open(); ed=fitz.open(o.pdf); data=[]; receipts={"edition_pdf_sha256":string_sha(o.pdf),"edition_pages":len(ed),"pairs":data}
    if not o.proof:
        assert len(ed)==json.loads((ROOT/'latex/preparation.json').read_text())['modern_pages']
    cases=[
      ('IR11','33','IR11.F23','Site 846 | Figure 23: interval sedimentation rates',1,
       "Read the direction of time vertically and the sedimentation rate horizontally. The ten interval rates reproduce the black steps, with age increasing downward. Modern ticks and type are smaller, with slight differences in spacing."),
      ('SR39','4','SR.C39.FIGURE2','SR chapter 39 | Figure 2: bulk carbon-isotope series',7,
       "Compare the age and isotope axes, the legend and its ten site symbols. This modern monochrome figure uses the corrected electronic Table 2. An earlier reconstruction added a line to the lower plot edge at 1.8729 Ma. The revised renderer breaks at off-scale records. Corrected Table 2 lines 22-23 preserve both analyses at that age (-1.15 and +0.70 per mille). Site 848 treatments differ between the caption and printed legend."),
      ('IRCore846','41','IRCore846.core_photo-41','Site 846 | photographic panel for cores 42X and 43X',3,
       "The printed sheet (folio 545) places two core boards at right. Compare the order of the boards, sediment segments, gaps, section rulers and grayscale tones. The edition reproduces the optical panel at thumbnail resolution."),
      ('IRSmear846','1','','Site 846 | smear-slide table and reading order',4,
       "The publisher's estimated percentages can be read in the modern LaTeX grid. Compare the first rows with the original sample labels, depth, textures and compositional fields. The following overview contains the entire source leaf and the entire modern grid."),
    ]
    for doc,num,obj,title,proofpage,note in cases:
        leaf=leaves[doc,num]; src=fitz.open(o.publisher_pdf_dir/(doc+'.pdf'))
        orig=src[int(num)-1];mp=int(leaf['modern_first']);method=leaf['mode']
        if obj:
            place=next(x for x in placements if x['item_id']==obj and x['role']=='source_position')
            mp=int(place['modern_page']);sc=json.loads(place['source_box']);mc=json.loads(place['modern_box']);method=place['method']
            if doc in ('IR11','SR39'):
                assert 'data_redraw' in method,(doc,obj,method)
        else:
            sc=orig.rect
        pg=ed[(proofpage if o.proof else mp)-1]
        if not obj:mc=pg.rect
        npaths=sum(1 for d in pg.get_cdrawings() if (fitz.Rect(d['rect'])+(-0.25,-0.25,0.25,0.25)).intersects(fitz.Rect(mc)))
        images=[i for i in pg.get_image_info() if fitz.Rect(i['bbox']).intersects(fitz.Rect(mc))]
        if doc in ('IR11','SR39'):
            assert npaths>=4 and not images,(doc,npaths,len(images))
        if doc.startswith('IRCore'):assert len(images)>=1
        if doc.startswith('IRSmear'):assert '37' in pg.get_text() and '40' in pg.get_text()
        original=view(orig,sc); edimage=view(pg,mc)
        p=out.new_page(width=790,height=645)
        wrap(p,(25,18,765,46),title,17)
        ref=f"Publisher PDF leaf {num}";display=leaf['printed_folio'] or ('545' if doc=='IRCore846' else None)
        if display:ref+=f' / printed folio {display}'
        wrap(p,(25,54,384,76),ref,10);wrap(p,(405,54,761,76),f'Modern physical page {mp} / {method}',10)
        left=fitz.Rect(23,86,387,523);right=fitz.Rect(402,86,766,523)
        p.draw_rect(left,color=(.81,.83,.84),width=.5);p.draw_rect(right,color=(.81,.83,.84),width=.5)
        p.insert_image(left,stream=png(original),keep_proportion=True);p.insert_image(right,stream=png(edimage),keep_proportion=True)
        wrap(p,(25,543,760,603),note);wrap(p,(25,612,760,640),'Click the left panel for its publisher page. Both panels are raster witnesses rendered for inspection here.')
        p.insert_link({'kind':fitz.LINK_URI,'from':left,'uri':leaf['source_url']})
        foreign=next((q for q in plots if q['doc_id']==doc and q['figure']==obj),{})
        data.append(dict(source_doc_id=doc,source_pdf_leaf=int(num),printed_folio=display,source_sha256=docs[doc]['sha256'],
                         source_url=leaf['source_url'],modern_page=mp,source_box=list(sc),modern_box=list(mc),method=method,
                         intersecting_vector_paths=npaths,intersecting_raster_images=len(images),data_scope=foreign.get('scope')))
        src.close()
    if not o.proof:
        reg={r['core_id']:r for r in read_csv('sources/photos/manifest.csv')}; arr=[]
        for ident in ['846B42X','846B43X']:
            s=next(x for x in placements if x['item_id']==ident and x['role']=='separate_colour_distribution');n=int(s['modern_page'])
            pg=ed[n-1];b=json.loads(s['modern_box']);im_in=view(pg,b);r=reg[ident]
            red,green,blue=im_in.split()
            has_color=any(ImageChops.difference(x,y).getextrema()[1]>15 for x,y in [(red,green),(red,blue),(green,blue)])
            assert has_color and digest_thumbnail(r)
            arr.append(dict(core_id=ident,page=n,modern_box=b,publisher_pdf=r['source_url'],source_photo_sha256=r['pdf_sha256'],
                            thumbnail_sha256=r['thumbnail_sha256'],contains_chromatic_pixels=has_color))
        receipts['separate_colour_gallery']=arr
    out.set_metadata({'title':'ODP Leg 138 | Original and modern-plate checks','author':'Leg 138 research edition'})
    out.save(o.out,garbage=4,deflate=True,no_new_id=True);out.close();ed.close()
    o.json.write_text(json.dumps(receipts,indent=2,ensure_ascii=False)+'\n')

def digest_thumbnail(row):
    return string_sha(ROOT/row['thumbnail'])==row['thumbnail_sha256']

if __name__=='__main__':main()
