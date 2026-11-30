"""Verify portable queries against the released data, without source PDFs, image access or network.

Run python validation/query.py. The child runs with isolated mode and no site
packages. The parent stages hard links to data/code only (copy fallback).
"""
import argparse
import csv
import gzip
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
BASE=Path(__file__).resolve().parents[1]
ALLOWED={'.py','.csv','.tsv','.gz','.sqlite','.json','.jsonl','.txt'}
def materialize(root,dest):
    for part in ('api','data','cores','graphics','media','plots','sources','latex'):
        for f in (root/part).rglob('*'):
            if not f.is_file() or f.suffix.lower() not in ALLOWED or f.name.endswith(('.svg.gz','.pdf.gz','.png.gz')):continue
            p=dest/f.relative_to(root);p.parent.mkdir(exist_ok=True,parents=True)
            try:os.link(f,p)
            except OSError:shutil.copyfile(f,p)
def child(staged):
    denied=[]
    def guard(event,args):
        if event in {'socket.connect','subprocess.Popen','os.system'} or (event=='open' and isinstance(args[0],(str,bytes)) and Path(os.fsdecode(args[0])).suffix.lower() in {'.pdf','.jpg','.jpeg','.png','.tif','.tiff','.svg'}):
            denied.append(event)
            raise RuntimeError('Isolated query requested a source scan, network, or external process')
    sys.addaudithook(guard)
    sys.path.insert(0,str(staged/'api'))
    import leg138 as api
    with api.database('corpus.sqlite') as d:
        count={t:d.execute('SELECT count(*) FROM '+t).fetchone()[0] for t in ['documents','pages','lines','readings']}
        assert count['documents']==100 and count['pages']==2542
        assert d.execute('SELECT count(*) FROM pages WHERE n_lines=0').fetchone()[0]==0
    with api.database('science.sqlite') as d:
        count['legacy_datasets']=d.execute('SELECT count(*) FROM datasets').fetchone()[0]
    count['published_media_streams']=len(api.media_index())
    count['published_media_rows']=sum(int(r['rows']) for r in api.media_index().values())
    checks=[]
    def get(route,**opts):
        return api.run(route,{k:str(v) for k,v in opts.items()})['rows']
    def check(label,actual,expected):
        if actual!=expected:raise AssertionError((label,actual,expected))
        checks.append(dict(check=label,result=actual))
    for series in ('SP','PR','IR','SR'):
        text=get('search',series=series,q='equatorial',limit=1)[0]
        loc=text['evidence']
        check(series+' search text with original geometry and hash',loc['scope']=='line' and len(loc['bbox_pt'])==4 and len(loc['sha256'])==64,True)
    cross=get('page-text',doc='IR11',page=1)[0]
    check('Page export preserves source line breaks and a separate curated reading',cross['line_count']==len(cross['text'].splitlines()) and bool(cross['reviewed_blocks']),True)
    block=get('readings',doc='IR11',page=1,limit=1)[0]
    check('Site 846 visually collated title/imprint links to folio 265',[block['folio'],bool(block['review_evidence']['line_bboxes_pt'])],['265',True])
    twins=get('value',dataset='IR.carbonate_repeat_runs',sample='IR09.T15:r001',field='carbonate_pct')
    check('Each printed repeat is independently queryable',[(r['record_identifiers']['run_record_id'],r['value'],r['unit'],r['evidence'][0]['printed_folio']) for r in twins],[('IR09.T15:r001:run1','2.33','%','162'),('IR09.T15:r001:run2','1.92','%','162')])
    versions=[]
    for ds in ('SR.C39.TABLE2.CD','SR.C39.TABLE2.CORRECTED'):
        c=get('collections',origin='edition',dataset=ds)[0]
        r=get('value',dataset=ds,sample='844B-1H-1, 0-150',field='δ¹⁸O',limit=1)[0]
        versions.append([ds,c['records'],r['value'],r['unit'],r['record_identifiers']['laboratory_id'],r['evidence'][1]['sha256']])
        assert r['evidence'][0]['scope']=='table_anchor'
    check('Stable isotope versions are separately materialized',[(x[1],x[2],x[3],x[4]) for x in versions],[(197,'0.58','‰','S93/1059'),(2472,'0.58','‰','S93/1059')])
    check('Digital witnesses have different source hashes',versions[0][-1]!=versions[1][-1],True)
    flag=get('value',dataset='IR.ORGANIC_C',field='organic_c_pct',sample='138-848-B-1H-1 145-150')[0]
    check('Organic-carbon source literal and footnote',[flag['value'],flag['source_literal'],flag['footnote']['footnote_role']],['0.17','a0.17','noncarbonate_residue_determination'])
    neg=get('value',dataset='IR.ORGANIC_C',field='organic_c_pct',sample='847B-22X-6 145-150')[0]
    check('Published negative value is retained',neg['value'],'-0.03')
    native=get('value',dataset='SHIP.SITE_846.CHEM.CARBON.846',field='organic_carbon_pct',ordinal=1)[0]
    check('Site 846 discrete electronic source',[native['value'],native['unit'],native['evidence'][1]['source_line']],['1.58','%','4'])
    interval=get('value',dataset='SHIP.SITE_846.CHEM.CARBON.846',field='organic_carbon_pct',sample='138-846B-1H-1,104-106')[0]
    check('Sample selection using discrete published core and interval fields',[interval['ordinal'],interval['value'],interval['sample_selector_from_published_columns']],[1,'1.58','138-846B-1H-1,104-106'])
    age=get('value',dataset='SHIP.SITE_846.MCD_AGE.846',field='age_Ma',ordinal=2)[0]
    check('Distributed depth–age product',[age['value'],age['unit']],['0.466','Ma'])
    positions=get('geography',site='846',age=5)[0]
    check('Original 5 Ma paleoposition uses longitude then latitude',positions['geometry']['coordinates'],[-94.42,-2.98])
    id='S845.P02.R034.C04'
    base=get('smear',cell_id=id,edition='baseline')[0];current=get('smear',cell_id=id)[0]
    check('Materialized smear reading and prior unresolved literal',[base['edition_reading'],current['edition_reading'],current['evidence']['printed_folio'],bool(current['evidence']['bbox_pt'])],['J -','-','666',True])
    photo=get('photos',view='links',core_id='138-846B-30X')[0]
    check('Conflict between printed photo label and verified board remains visible',[photo['printed_photo_id'],photo['matched_photo_id'],photo['label_conflict']],['346B30X','846B30X','1'])
    check('The rotated folio on Site 846 core form 41 is 545',get('pages',doc='IRCore846',page=41)[0]['folio'],'545')
    check('Source optical regions and board hash',bool(get('photos',view='regions',core_id='138-846B-30X')) and len(get('photos',core_id='138-846B-30X')[0]['jpeg_sha256'])==64,True)
    check('IR09 figure 28 has numeric and source-ink renditions',{r['method'] for r in get('graphics',doc='IR09',number='28')}=={'data_redraw','printed_gray_vectors'},True)
    check('Figure 6 of SR18 is on source page 9',get('graphics',doc='SR18',number=6)[0]['pdf_page'],'9')
    pts=get('points',doc='IR09',number='28',limit=1)
    check('Figure query returns recoverable source numerical row',bool(pts and pts[0]['value'] and pts[0]['source_row'] and pts[0]['source_path']),True)
    pts_sr=get('points',doc='SR39',number='2',limit=1)[0]
    check('SR39 plot source links to the corrected numerical witness',pts_sr['data_source']['dataset_id'],'SR.C39.TABLE2.CORRECTED')
    for family in ('PANGAEA','NOAA'):
        pkg=get('media',family=family,limit=1)[0]
        check(family+' research supplement identified and readable',pkg['kind'] and bool(get('rows',dataset=pkg['dataset_id'],origin='media',ordinal=1)),True)
    export=list(api.generate('value',dict(dataset='IR.carbonate_repeat_runs',sample='IR09.T15:r001',field='carbonate_pct')))
    check('Bulk export respects sample and preserves replicate values',[r['value'] for r in export],['2.33','1.92'])
    check('No OCR, prebuilt primary scan, network, or child process used',denied,[])
    print(json.dumps({'passed':True,'scope':'Isolated CPython -I -S; staged metadata, electronic tables and query indexes only. Original PDFs/photographs, rendered publication and OCR executables excluded. Hash and reading checks cover the listed use cases.','counts':count,'checks':checks},ensure_ascii=False,indent=2))
if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--isolated-data',type=Path);parser.add_argument('--output',type=Path,default=BASE/'validation/query.json');args=parser.parse_args()
    if args.isolated_data:child(args.isolated_data)
    else:
        with tempfile.TemporaryDirectory() as temp:
            staged=Path(temp)/'leg138';materialize(BASE,staged)
            proc=subprocess.run([sys.executable,'-I','-S',str(Path(__file__).resolve()),'--isolated-data',str(staged)],check=True,stdout=subprocess.PIPE,text=True)
            result=json.loads(proc.stdout);args.output.write_text(proc.stdout);print(len(result['checks']),'passed,',args.output)
