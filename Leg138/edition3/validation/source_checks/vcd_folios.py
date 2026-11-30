"""Render rotated VCD folios in publisher PDFs for a visual read and check each page."""
import argparse
import csv
import hashlib
import json
from pathlib import Path

import fitz
from PIL import Image,ImageDraw,ImageFilter

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
# Read from the first folio images. Subsequent printed numerals were checked on contact sheets.
FIRST={844:397,845:449,846:505,847:595,848:1099,849:1133,850:1217,851:1267,852:1353,853:1391,854:1419}

def render(pdf_dir,out):
    out.mkdir(parents=True,exist_ok=True)
    docs={r["doc_id"]:r for r in csv.DictReader(open(ROOT/"sources/documents.csv"))}
    records=[]
    for site,start in FIRST.items():
        key=f"IRCore{site}"; src=pdf_dir/(key+".pdf");dmeta=docs[key]
        assert hashlib.sha256(src.read_bytes()).hexdigest()==dmeta["sha256"]
        with fitz.open(src) as doc:
            sheet=Image.new("RGB",(640,((len(doc)+7)//8)*51+32),"white")
            draw=ImageDraw.Draw(sheet);draw.text((5,5),f"Site {site} | publisher PDF leaf above printed folio",fill='black')
            for i,p in enumerate(doc):
                ph=p.rect.height
                clip=fitz.Rect(14,ph-153,60,ph-13) if i%2==0 else fitz.Rect(14,13,60,153)
                pix=p.get_pixmap(matrix=fitz.Matrix(2.5,2.5),clip=clip,colorspace=fitz.csGRAY,alpha=False)
                im=Image.frombytes("L",(pix.width,pix.height),pix.samples).rotate(90,expand=True)
                mask=im.point(lambda x:255 if x<155 else 0)
                # Salt-and-pepper specks extend the crop on some older sheets.
                mask=mask.filter(ImageFilter.MedianFilter(3)); bb=mask.getbbox()
                tile=(i%8*80,32+i//8*51);draw.text((tile[0]+4,tile[1]),str(i+1),fill='#587583')
                if bb is not None:
                    im=im.crop((max(0,bb[0]-2),max(0,bb[1]-2),min(im.width,bb[2]+2),min(im.height,bb[3]+2)))
                    im.thumbnail((74,26));sheet.paste(im,(tile[0]+4,tile[1]+17))
                records.append(dict(doc_id=key,pdf_page=i+1,printed_folio=start+i,
                                    source_sha256=dmeta["sha256"],source_url=dmeta["url"]+f"#page={i+1}",
                                    bbox_pt=json.dumps(list(clip)),edition_status="visually_read_rotated_printed_folio"))
            sheet.save(out/(key+".png"),optimize=True)
    return records

if __name__=="__main__":
    a=argparse.ArgumentParser(description=__doc__);a.add_argument("pdf_dir",type=Path);a.add_argument("sheets",type=Path)
    a.add_argument("--csv",type=Path);args=a.parse_args()
    rows=render(args.pdf_dir,args.sheets)
    if args.csv:
        with args.csv.open("w",newline="") as out:
            w=csv.DictWriter(out,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
