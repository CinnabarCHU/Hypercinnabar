"""Materialize versioned smear-slide cells and LaTeX matrices without OCR."""
import csv
import gzip
import io
import json
import re
from collections import Counter,defaultdict
from pathlib import Path

ROOT=Path(__file__).resolve().parent
def read(name):
    path=ROOT/name
    stream=gzip.open(path,'rt',encoding='utf-8',newline='') if path.suffix=='.gz' else path.open(encoding='utf-8',newline='')
    with stream:
        return list(csv.DictReader(stream))

def tex(value):
    return ''.join({'%':r'\%', '&':r'\&','#':r'\#','_':r'\_','{':r'\{','}':r'\}', '$':r'\$'}.get(c,c) for c in str(value))

def make_tex(groups,fields,by_page):
    out=ROOT.parent/'latex/smears'
    out.mkdir(parents=True,exist_ok=True)
    layouts=[]
    for (site,pg),cells in groups.items():
        doc='IRSmear'+site
        cols=[f for f in fields if f['site']==site]; n=len(cols)
        widths=[86,46,26]+[23.5]*(n-3)
        x=[13]
        for w in widths:x.append(x[-1]+w)
        rows=dict()
        for c in cells:rows.setdefault(int(c['page_row']),{})[int(c['column_ordinal'])-1]=c
        W=x[-1]+13; rowh=11.4;top=140;H=top+rowh*len(rows)+32
        parts=['% Derived from the materialized print matrix. One positioned TeX text element per nonempty source cell.']
        def text(xx,y,val,size=8,face='S',angle=0):
            parts.append(r'\PlaceText'+f'{{{xx:.2f}}}{{{y:.2f}}}{{{angle}}}{{1}}{{{face}}}{{{size}}}{{{tex(val)}}}')
        def rule(xx,y,w,h): parts.append(r'\RuleAt'+f'{{{xx:.2f}}}{{{y:.2f}}}{{{w:.2f}}}{{{h:.2f}}}')
        text(x[0],13,'Smear-slide summary (%)',11,'SB')
        text(x[0],27,'Leg 138   /   Site '+site+'   /   printed page '+by_page[(site,pg)]['printed_page'],8)
        text(x[0],39,'D = dominant lithology     M = minor lithology     * = trace',7)
        for i,c in enumerate(cols):
            if i and c['printed_group'] and c['printed_group']!=cols[i-1]['printed_group']:
                text(x[i]+2,52,c['printed_group'],7,'SB')
            if i<3:
                lab=['Core, section,','Depth','Lith.'][i];text(x[i]+2,120,lab,7.5,'SB')
                text(x[i]+2,133,['interval (cm)','(mbsf)',''][i],7.1)
            else:text(x[i]+13,135,c['printed_label'],6.7,'S',90)
        for no,cc in rows.items():
            y=top+(no-1)*rowh
            rule(x[0],y,x[-1]-x[0],.17)
            for i,c in cc.items():
                if c['edition_reading']:text(x[i]+2.2,y+8.6,c['edition_reading'],7.5 if i<2 else 8.0)
        bottom=top+len(rows)*rowh
        for xx in x:rule(xx,56,.22,bottom-56)
        for y in [56,top,bottom]:rule(x[0],y,x[-1]-x[0],.50)
        text(x[0],bottom+15,'Percentages, trace symbols, printed dashes and empty cells retain their distinct source readings.',7)
        (out/f'{doc}-{int(pg):03}.tex').write_text('\n'.join(parts)+'\n')
        layouts.append([doc,pg,f'{W:.2f}',f'{H:.2f}'])
    with (out/'layout.csv').open('w',newline='') as f:
        w=csv.writer(f);w.writerow(['doc_id','pdf_page','width','height']);w.writerows(layouts)

def main():
    baseline=read('baseline_cells.csv.gz');notes={r['cell_id']:r for r in read('reviewed_cells.csv')}
    by_page={(c['site'],c['pdf_page']):c for c in read('pages.csv')};groups=defaultdict(list)
    current=[];hole='';site='';sample='';fields=read('fields.csv');row_ids={}
    for previous in baseline:
        r=previous.copy();n=notes.get(r['cell_id'])
        r.update(prior_status=previous['status'],prior_edition_reading=previous['edition_reading'],prior_evidence=previous['reading_evidence'])
        if n:
            value=n['reading'];r['edition_reading']=value
            r['status']=('visual_blank' if value=='' else 'visual_trace' if value=='*' else 'visual_dash' if value=='-' else 'visual_reading')
            r['reading_evidence']=n['method']
        if r['field_key']=='sample_label':
            if site!=r['site']:hole='';site=r['site']
            short=r['edition_reading'].replace(' ','');m=re.fullmatch(r'(?:([A-Z])-)?(\d+)-(\d+|CC),(\d+(?:\.\d+)?)',short)
            if not m:raise ValueError((r['cell_id'],short))
            if m[1]:hole=m[1]
            # Omitted holes are carried forward within a site. No inference about measurement identity.
            sample=f"138-{site}{hole}-{int(m[2])}-{int(m[3]) if m[3]!='CC' else 'CC'},{m[4]}"
            row_ids[r['row_id']]=sample
        page=by_page[r['site'],r['pdf_page']]
        unit=('' if r['field_key'] in ['sample_label','lithology'] else 'm below seafloor' if r['column_ordinal']=='2' else '%')
        r.update(source_url=page['source_url'],source_sha256=page['source_sha256'],sample_key=sample,unit=unit)
        current.append(r);groups[(r['site'],r['pdf_page'])].append(r)
    assert len(baseline)==25194 and len(notes)==651 and len(row_ids)==1156
    with (ROOT/'smear_cells.csv.gz').open('wb') as archive,gzip.GzipFile(filename='',mode='wb',mtime=0,fileobj=archive) as z,io.TextIOWrapper(z,encoding='utf-8',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=current[0]);writer.writeheader();writer.writerows(current)
    columns=list(dict.fromkeys(r['field_key'] for r in current))
    with (ROOT/'smear_sample_rows.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=['row_id','sample_key','site','pdf_page','printed_page','source_url','source_sha256',*columns]);w.writeheader()
        for sitepage,cc in groups.items():
            byrow={}
            for c in cc:
                item=byrow.setdefault(c['row_id'],{k:c[k] for k in ('row_id','sample_key','site','pdf_page','printed_page','source_url','source_sha256')})
                item[c['field_key']]=c['edition_reading']
            w.writerows(byrow.values())
    make_tex(groups,fields,by_page)
    stats=dict(sites=len(set(r['site'] for r in current)),pages=len(groups),rows=len(row_ids),cells=len(current),new_visual_decisions=len(notes),
               changed_value_vs_previous=sum(r['prior_edition_reading']!=r['edition_reading'] for r in current),current_statuses=dict(Counter(r['status'] for r in current)))
    (ROOT/'verification.json').write_text(json.dumps(stats,indent=2)+'\n')
    print(stats)
if __name__=='__main__':main()
