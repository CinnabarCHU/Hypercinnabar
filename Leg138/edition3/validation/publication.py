"""Verify the delivered PDF using its actual URI actions, native glyphs and placed images."""
import argparse
import bisect
import csv
import gzip
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path
import fitz

ROOT=Path(__file__).resolve().parents[1]

def records(path):
    return list(csv.DictReader(path.open(encoding='utf-8-sig',newline='')))

def sha(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda:f.read(1<<20),b''):h.update(chunk)
    return h.hexdigest()

def matrix_check(pdf, mapping):
    by_page=defaultdict(list)
    with gzip.open(ROOT/'cores/smear_cells.csv.gz','rt',encoding='utf-8',newline='') as f:
        for row in csv.DictReader(f):
            by_page['IRSmear'+row['site'],row['pdf_page']].append(row)
    failures=[]
    count=Counter()
    for key,rows in by_page.items():
        page=pdf[int(mapping[key]['modern_first'])-1]
        spans=[s for b in page.get_text('dict',flags=fitz.TEXTFLAGS_DICT &~fitz.TEXT_PRESERVE_IMAGES)['blocks'] for line in b['lines'] for s in line['spans']]
        head=next(s for s in spans if s['text']=='Smear-slide summary (%)')
        dx,dy=head['origin'][0]-13,head['origin'][1]-13
        centres={}; max_row=max(int(r['page_row']) for r in rows)
        for s in spans:
            x,y=s['origin']
            rr=round((y-dy-148.6)/11.4)+1
            if not 1<=rr<=max_row or abs((rr-1)*11.4+148.6+dy-y)>.25:continue
            cx=x-dx
            cc=min(range(1,33),key=lambda k:abs(cx-(column_x(k)+2.2)))
            if abs(cx-(column_x(cc)+2.2))>.3:
                failures.append([key,'unexpected span',s['text'],x,y])
            else:centres[rr,cc]=centres.get((rr,cc),'')+s['text']
        for r in rows:
            token=centres.pop((int(r['page_row']),int(r['column_ordinal'])),'')
            if token!=r['edition_reading']:failures.append([r['cell_id'],r['edition_reading'],token])
            count['nonempty' if token else 'blank']+=1
        if centres:failures.append([key,'extra cell text',str(centres)])
    return {'pages':len(by_page),'cells':sum(count.values()),**count,'differences':len(failures),'first_differences':failures[:12]}

def column_x(c):
    if c<=4:return [13,99,145,171][c-1]
    return 171+(c-4)*23.5

def audit(path):
    docs=records(ROOT/'sources/documents.csv')
    mapping={(r['doc_id'],r['pdf_page']):r for r in records(ROOT/'latex/page_map.csv')}
    assert len(mapping)==sum(int(r['pages']) for r in docs)==2542
    pdf=fitz.open(path); source_errors=[]; embedded=Counter()
    for d in docs:
        for n in range(1,int(d['pages'])+1):
            r=mapping[d['doc_id'],str(n)]
            expected=d['url']+'#page='+str(n)
            p=pdf[int(r['modern_first'])-1]
            actual=[a.get('uri','') for a in p.get_links()]
            if expected not in actual or r['source_sha256']!=d['sha256']:
                source_errors.append([d['doc_id'],n])
    for p in pdf:
        # Inline page-size image substitution would violate the reconstruction policy.
        rect=p.rect
        for info in p.get_image_info():
            area=(fitz.Rect(info['bbox']) & rect).get_area()/rect.get_area()
            embedded['image_placements']+=1
            if area>=.95:embedded['covering_95pct_or_more']+=1
    deps=records(ROOT/'latex/asset_dependencies.csv')
    missing=[r['path'] for r in deps if not (ROOT/r['path']).is_file() or sha(ROOT/r['path'])!=r['sha256']]
    m=matrix_check(pdf,mapping)
    assert not source_errors and not missing and m['differences']==0,(source_errors[:2],missing[:2],m)
    if embedded['covering_95pct_or_more']:raise AssertionError('A covering bitmap requires review')
    return {'pdf_pages':len(pdf),'file_bytes':path.stat().st_size,'sha256':sha(path),'source_documents':len(docs),
        'source_leaves_with_exact_publisher_URI_and_digest':len(mapping),'url_errors':source_errors,
        'embedded_bitmap_placements':embedded['image_placements'],'individual_bitmaps_covering_95pct_of_any_output_page':embedded['covering_95pct_or_more'],
        'smear_pdf_cell_comparison':m,'distinct_hashed_latex_art_inputs':len(deps),'missing_or_changed_art_inputs':missing,
        'bookmarks':len(pdf.get_toc()),'note':'Native PDF cell comparison checks agreement with the saved reading, including all empty entries. Source transcription accuracy is independent.'}

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('pdf',type=Path)
    parser.add_argument('--output',type=Path)
    args=parser.parse_args()
    result=json.dumps(audit(args.pdf),ensure_ascii=False,indent=2)+'\n'
    if args.output:args.output.write_text(result)
    else:print(result)
