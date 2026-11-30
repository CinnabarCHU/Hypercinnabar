"""Read-only ODP Leg 138 corpus, scientific record and original-publication API."""
import argparse
from contextlib import closing
import csv
from decimal import Decimal, InvalidOperation
import functools
import gzip
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import itertools
import json
import mimetypes
from pathlib import Path
import re
import shutil
import sqlite3
import sys
from urllib.parse import parse_qs, urlsplit, unquote

ROOT=Path(__file__).resolve().parents[1]
ED=ROOT/'data/edition'
sys.path.insert(0,str(ED/'tools'))
import serve as prior
LEGACY={*prior.V2_ENDPOINTS,'sites','plans','evidence','fields','items','sources','rotation-stages','collations','figure-reproductions'}
ROUTES={
 'schema':'Parameters, views, pagination, provenance and edition conventions',
 'documents':'Original publications, roles, page counts, SHA-256 and URLs', 'pages':'Physical leaves and edition-specific folios',
 'lines':'Published text-layer lines with geometric coordinates', 'readings':'Scoped editorial readings with original line evidence and witness hash',
 'page-text':'Full source page as ordered electronic text lines, plus its separately scoped reviewed blocks', 'search':'FTS phrase search across source lines and edited readings', 'collections':'Frozen scientific datasets and independently issued electronic distributions',
 'rows':'Full data rows, version and source pointers', 'value':'One scientific field of a row, in its original distribution or edition',
 'objects':'Located figures, plates, tables and other source objects', 'graphics':'Scientific plots, source tracings and retained image regions',
 'points':'Values placed in scientific diagrams and their series provenance', 'media':'Disc/digital datasets and payloads with distribution roles; view=members lists individual source witnesses',
 'smear':'Current or earlier complete smear-slide grid', 'photos':'Photographic source manifest or scan-region metadata',
 'edition':'Named endpoints of the pinned scientific edition', 'record-search':'Search scientific values or labels in one registered dataset',
 **{k:'Scientific-edition view: '+k for k in sorted(LEGACY)}}
PARAMS={
 'documents':'doc series q role','pages':'doc page folio series','lines':'doc page q ordinal','readings':'doc page q ordinal',
 'page-text':'doc series page folio q', 'search':'q doc series domain','collections':'series q kind dataset site origin','rows':'dataset site sample ordinal field q origin',
 'record-search':'dataset site sample ordinal field q origin','value':'dataset site sample ordinal field q origin',
 'objects':'doc page kind number q','graphics':'doc page kind number q','points':'doc page number figure panel series q',
 'media':'dataset doc page series family kind site q view','smear':'doc page site sample field status edition row_id cell_id view',
 'photos':'core_id site doc page q role view','edition':'name','schema':''}
BASEARGS={'limit','offset'}
EXAMPLES=[
 ['search','q=organic carbon','doc=IR11'],['readings','doc=IR11','page=1'],
 ['value','dataset=IR.carbonate_repeat_runs','ordinal=1','field=carbonate_pct'],
 ['rows','dataset=SR.C39.TABLE2.CD','ordinal=1'],['rows','dataset=SR.C39.TABLE2.CORRECTED','ordinal=1'],
 ['media','family=age_mcd','site=846'],['smear','site=846','field=sample_label'],['geography','site=846','age=5']]
def pack(v):return json.dumps(v,ensure_ascii=False,separators=(',',':'))
def database(name):
    db=sqlite3.connect((ROOT/'data'/name).as_uri()+'?mode=ro&immutable=1',uri=True);db.row_factory=sqlite3.Row;return db
def stream(path,tab=False):
    op=gzip.open if path.suffix=='.gz' else open
    with op(path,'rt',encoding='utf-8-sig',newline='') as inp:
        yield from csv.DictReader(inp,delimiter='\t' if tab else ',')
@functools.lru_cache(maxsize=32)
def listing(rel):
    p=ROOT/rel
    return list(stream(p)) if p.is_file() else []
@functools.lru_cache(maxsize=1)
def media_index():return {r['dataset_id']:r for r in listing('media/datasets.csv')}
@functools.lru_cache(maxsize=100)
def headers(path):return json.loads((ROOT/path).read_text(encoding='utf-8')).get('fields',[])
@functools.lru_cache(maxsize=1)
def doc_index():
    with closing(database('corpus.sqlite')) as db:return {r['doc_id']:dict(r) for r in db.execute('SELECT * FROM documents')}
def doc_key(text):
    if not text:return ''
    if text in doc_index():return text
    for r in doc_index().values():
        if r['legacy_id']==text:return r['doc_id']
    return text
@functools.lru_cache(maxsize=1)
def folio_index():
    with closing(database('corpus.sqlite')) as db:return {(r[0],r[1]):(r[2],r[3]) for r in db.execute('SELECT doc_id,pdf_page,folio,folio_status FROM pages')}
def page_link(doc,page,scope='source_page',bbox=None):
    r=doc_index().get(doc_key(doc))
    if not r:return None
    folio,status=folio_index().get((r['doc_id'],int(page)),('',None)) if page else ('',None)
    return {'doc_id':r['doc_id'],'pdf_page':int(page) if page else None,'printed_folio':folio or None,'folio_status':status,'source_url':r['url']+('#page='+str(page) if page else ''),'sha256':r['sha256'],'scope':scope,'bbox_pt':bbox}
def unpack(v):
    try:return json.loads(v)
    except (TypeError,ValueError):return v
def norm(s):return re.sub(r'\s+',' ',str(s).lower()).strip()
def same_sample(a,b):return re.sub(r'\s+','','' if a is None else str(a)).casefold().replace('–','-')==re.sub(r'\s+','',b).casefold().replace('–','-')
def core_interval(r):
    # Only form a full selector where all individually published columns exist.
    required=('site','hole','core','core_type','section','top_cm','bottom_cm')
    if not all(str(r.get(k,'')).strip() for k in required):return None
    site=str(r['site']).strip();hole=str(r['hole']).strip().upper()
    if hole.startswith(site):hole=hole[len(site):]
    if not re.fullmatch(r'\d{3}',site) or not re.fullmatch(r'[A-Z]',hole):return None
    try:
        fmt=lambda key:format(Decimal(str(r[key])).normalize(),'f')
        top,bottom=fmt('top_cm'),fmt('bottom_cm')
    except (ValueError,InvalidOperation):return None
    return f"138-{site}{hole}-{r['core']}{r['core_type']}-{r['section']},{top}-{bottom}"
def choose_sample(vals,query):
    for key,value in vals.items():
        if any(s in norm(key) for s in ('sample','laboratory_id','core_section','core-section','core, section','sample_row_id','run_record_id')) and same_sample(value,query):return True
    selector=core_interval(vals)
    return bool(selector and same_sample(selector.removeprefix('138-'),query.removeprefix('138-')))
def matching(r,a,mapping):
    for param,key in mapping.items():
        if a.get(param) and norm(r.get(key,''))!=norm(a[param]):return False
    return not a.get('q') or norm(a['q']) in norm(pack(r))
def literal(q):return '"'+q.replace('"','""')+'"'
def publication(route,a):
    with closing(database('corpus.sqlite')) as db:
        cols={'doc':'doc_id','series':'series','role':'role','folio':'folio','page':'pdf_page','ordinal':'ordinal'}
        if route=='search':
            term=a.get('q','').strip()
            if not term:raise ValueError('q must contain a search phrase')
            domains={'lines':('lines','line_search','line_id'),'readings':('readings','reading_search','id')}
            wanted=a.get('domain','all')
            if wanted!='all' and wanted not in domains:raise ValueError('domain must be lines, readings or all')
            for name,(table,fts,pk) in domains.items():
                if wanted not in ('all',name):continue
                args=[literal(term)];where=[fts+' MATCH ?']
                if a.get('doc'):where.append('t.doc_id=?');args.append(doc_key(a['doc']))
                if a.get('series'):where.append('d.series=?');args.append(a['series'].upper())
                sql=f"SELECT t.*,p.folio FROM {fts} JOIN {table} t ON {fts}.rowid=t.{pk} JOIN documents d ON t.doc_id=d.doc_id JOIN pages p ON p.doc_id=t.doc_id AND p.pdf_page=t.pdf_page WHERE "+' AND '.join(where)+' ORDER BY rank,t.'+pk
                for r in db.execute(sql,args):yield locate(dict(r),name)
            return
        where=[];params=[]
        for k in PARAMS[route].split():
            if not a.get(k):continue
            if k=='q':
                column={'documents':'title','lines':'text','readings':'text'}[route]
                where.append('instr(lower(t.'+column+'),lower(?))>0');params.append(a[k]);continue
            if k=='series' and route=='pages':
                where.append("t.doc_id IN (SELECT doc_id FROM documents WHERE series=?)");params.append(a[k].upper());continue
            where.append('t.'+cols[k]+'=?');params.append(doc_key(a[k]) if k=='doc' else a[k])
        sql='SELECT t.*'+(',p.folio' if route in ('lines','readings') else '')+' FROM '+route+' t'
        if route in ('lines','readings'):sql+=' JOIN pages p ON t.doc_id=p.doc_id AND t.pdf_page=p.pdf_page'
        if where:sql+=' WHERE '+' AND '.join(where)
        sql+=' ORDER BY '+{'documents':'sort_order','pages':'t.doc_id,t.pdf_page','lines':'t.doc_id,t.pdf_page,t.ordinal','readings':'t.doc_id,t.pdf_page,t.ordinal'}[route]
        for r in db.execute(sql,params):yield locate(dict(r),route)
def page_text(a):
    with closing(database('corpus.sqlite')) as db:
        opts={k:v for k,v in a.items() if k in ('doc','series','page','folio')}
        phrase=norm(a.get('q',''))
        for page in publication('pages',opts):
            key=(page['doc_id'],page['pdf_page'])
            lines=[r[0] for r in db.execute('SELECT text FROM lines WHERE doc_id=? AND pdf_page=? ORDER BY ordinal',key)]
            literal='\n'.join(lines)
            search_forms=(norm(literal),norm(re.sub(r'(?<=\w)[–-]\n(?=\w)','',literal)))
            if phrase and not any(phrase in candidate for candidate in search_forms):continue
            reviewed=[{'ordinal':r['ordinal'],'block_id':r['block_id'],'role':r['role'],'text':r['text'],'scope':r['scope'],'version':r['version']} for r in db.execute('SELECT * FROM readings WHERE doc_id=? AND pdf_page=? ORDER BY ordinal',key)]
            yield {'doc_id':key[0],'pdf_page':key[1],'folio':page['folio'],'text':literal,'line_count':len(lines),'order':'publisher_text_object_order','reviewed_blocks':reviewed,'evidence':page['evidence']}
def locate(r,route):
    if route=='documents':return r
    box=None
    if 'x0' in r:box=[r[k] for k in ('x0','y0','x1','y1')]
    if 'bbox' in r:box=unpack(r.pop('bbox'))
    if 'evidence_json' in r:r['review_evidence']=unpack(r.pop('evidence_json'))
    r['layer']=route; r['evidence']=page_link(r['doc_id'],r['pdf_page'],'line' if route=='lines' else 'reading_block' if route=='readings' and box else 'source_page',box)
    return r

@functools.lru_cache(maxsize=512)
def source_file(path):
    if not path:return None
    with closing(database('science.sqlite')) as db:
        row=db.execute('SELECT local_path,url,sha256 FROM assets WHERE local_path IN (?,?,?) ORDER BY CASE WHEN local_path=? THEN 0 ELSE 1 END LIMIT 1',(path,'ir/primary/'+path,'sr/primary/official/'+path,path)).fetchone()
    return dict(row) if row else None
@functools.lru_cache(maxsize=2048)
def asset_url(url):
    with closing(database('science.sqlite')) as db:
        a=db.execute('SELECT local_path,url,sha256 FROM assets WHERE url=? LIMIT 1',(url,)).fetchone()
    return dict(a) if a else None
@functools.lru_cache(maxsize=1024)
def item_info(item):
    if not item:return {}
    with closing(database('science.sqlite')) as db:
        r=db.execute('SELECT doc_id,pdf_page,last_page,title,status FROM items WHERE item_id=?',(item,)).fetchone()
    return dict(r) if r else {}
def collections(a):
    origin=a.get('origin','')
    if origin not in ('','edition','media'):raise ValueError('origin must be edition or media')
    if origin!='media':
        with closing(database('science.sqlite')) as db:
            for row in db.execute('SELECT * FROM datasets ORDER BY dataset_id'):
                r=dict(row);r['fields']=unpack(r.pop('fields_json'));r['origin']='edition'
                if matching(r,a,{'dataset':'dataset_id','series':'series','kind':'storage','site':'scope_site'}):yield r
    if origin!='edition':
        for r in media_index().values():
            if matching(r,a,{'dataset':'dataset_id','series':'series','kind':'kind','site':'site'}):
                yield dict(r,origin='media',fields=headers(r['header']))
def version_kind(ident,d):
    if ident=='SR.C39.TABLE2.CORRECTED':return 'publisher_corrected_distribution_2000'
    if ident=='SR.C39.TABLE2.CD':return 'published_disc_version'
    if ident in ('IR.carbonate_repeat_runs','IR.carbonate_repeat_samples'):return 'separate_carbonate_runs' if ident.endswith('runs') else 'published_repeat_summary'
    return d.get('storage') or d.get('kind')
def stream_science(db,ident,d,a):
    storage=d['storage'];item=d['item_id'] or ''
    if storage=='csv':
        for i,r in enumerate(stream(ED/d['local_path']),1):
            if a.get('ordinal') and i!=int(a['ordinal']):continue
            if a.get('site') and str(r.get('site',''))!=str(a['site']) and d['scope_site']!=a['site'] and not prior.matches_site(r,a['site']):continue
            yield i,r
    elif storage=='sr_rows':
        cond=['dataset_id=?'];args=[ident]
        if a.get('ordinal'):cond.append('record_no=?');args.append(int(a['ordinal']))
        if a.get('site'):cond.append('instr(sites,?)>0');args.append('|'+a['site']+'|')
        for x in db.execute('SELECT * FROM sr_rows WHERE '+' AND '.join(cond)+' ORDER BY record_no',args):
            fields=json.loads(d['fields_json']);vs=unpack(x['values_json'])
            values=dict(zip(fields,vs)) if isinstance(vs,list) and len(fields)==len(vs) else vs
            record={'record_no':x['record_no'],'first_line':x['line_first'],'last_line':x['line_last'],'sites':x['sites'].strip('|'),'values':values,**unpack(x['raw_json'])}
            extra=db.execute('SELECT record_json FROM sr_apparatus WHERE dataset_id=? AND record_no=?',(ident,x['record_no'])).fetchone()
            if extra:record['editorial_review']=unpack(extra[0])
            yield x['record_no'],record
    elif storage=='native_ir':
        for x in db.execute("SELECT * FROM native_ir WHERE item_id=? AND (?='' OR line_number=?) ORDER BY line_number",(item,a.get('ordinal',''),a.get('ordinal',''))):
            if not a.get('site') or d['scope_site']==a['site']:yield x['line_number'],dict(x)
    else:
        offset=0;endpoint='item-rows' if storage=='ir_print_rows' else 'sr-table-rows'
        while True:
            chunk=prior.endpoint(db,ED,endpoint,{'item':item,'site':a.get('site',''),'offset':str(offset),'limit':'1000'})
            for i,r in enumerate(chunk,offset+1):
                if not a.get('ordinal') or i==int(a['ordinal']):yield i,r
            if len(chunk)<1000:return
            offset+=1000
def evidence(d,r,origin):
    item=r.get('source_item') or r.get('item_id') or d.get('item_id');i=item_info(item)
    doc=doc_key(d.get('doc_id') or i.get('doc_id'));page=r.get('chapter_pdf_page') or r.get('pdf_page')
    regional=d.get('pdf_page') or i.get('pdf_page')
    box=r.get('source_row_bbox_pt') or r.get('bbox_pdf_points') or r.get('bbox')
    if isinstance(box,str):
        try:box=[float(v) for v in box.strip('[]').split(',')]
        except ValueError:box=None
    links=[]
    if doc:
        p=page_link(doc,page or regional,'record_in_publication' if page else d.get('scope_of_page') or ('table_anchor' if regional else 'document_context'),box if page else None)
        if p:
            if r.get('pdf_row_y_pt'):p['row_y_pt']=float(r['pdf_row_y_pt'])
            links.append(p)
    if origin=='media':
        links.append({'scope':'issued_digital_source','url':d['source_url'],'sha256':d['source_sha256'],'member_path':d['member_path'],
                      'source_line':r.get('source_line') or r.get('source_line_1'),'source_ordinal':r.get('source_ordinal')})
    else:
        s=r.get('source_witness') or source_file(r.get('source_path') or d.get('source_path')) or (asset_url(r['source_url']) if r.get('source_url') else None)
        if s:links.append({**s,'scope':'indexed_source_witness','first_line':r.get('first_line') or r.get('source_line') or r.get('line_number'),'last_line':r.get('last_line')})
        if not links or not any(v.get('sha256') for v in links):
            links.append({'scope':'frozen_edition_resource','path':'data/edition/'+d['local_path'],'sha256':file_digest(ED/d['local_path']) if (ED/d['local_path']).is_file() else None})
    return links
@functools.lru_cache(maxsize=512)
def file_digest(path):
    import hashlib
    with path.open('rb') as fp:return hashlib.file_digest(fp,'sha256').hexdigest()
UNITS={'organic_c_pct':'%','published_organic_c':'%','carbonate_pct':'%','d18o':'‰','d13c':'‰','age_ma':'Ma',
       'depth_mbsf':'m b.s.f.','depth_mcd':'m composite depth','depth_offset_m':'m','published_run_number':None}
def field_key(k):
    name=norm(k).replace('δ','d').translate(str.maketrans('¹²³⁸','1238')).replace(' ','')
    return name
def value_unit(k,ident):
    if k in ('d18o','d13c') and not ident.startswith('SR.C39.TABLE2'):return None
    # Percent and metric suffixes are part of these individual data dictionaries.
    if k.casefold().endswith('_pct'):return '%'
    return UNITS.get(k.casefold()) or {'mcd':'m composite depth','mbsf':'m b.s.f.','top_cm':'cm','bottom_cm':'cm'}.get(k.casefold())
def data_rows(route,a):
    ident=a.get('dataset','')
    if not ident:raise ValueError('Supply dataset from collections or media')
    if a.get('ordinal') and int(a['ordinal'])<1:raise ValueError('ordinal starts at 1')
    if route=='value' and not a.get('field'):raise ValueError('value requires field')
    with closing(database('science.sqlite')) as db:
        m=media_index().get(ident); row=db.execute('SELECT * FROM datasets WHERE dataset_id=?',(ident,)).fetchone()
        if a.get('origin') not in (None,'','media','edition'):raise ValueError('origin must be edition or media')
        origin=a.get('origin') or ('edition' if row else 'media')
        if origin=='media' and m:
            d=m
            if a.get('site') and d['site'] and d['site']!=a['site']:return
            iterable=enumerate(stream(ROOT/d['data_path'],tab=True),1)
        elif origin=='edition' and row:
            d=dict(row);iterable=stream_science(db,ident,d,a)
        else:raise ValueError('Unknown dataset for this origin')
        for ordinal,r in iterable:
            if a.get('ordinal') and ordinal!=int(a['ordinal']):continue
            vals=r.get('values',r)
            if not isinstance(vals,dict):vals={'values':vals}
            if a.get('site') and origin=='media' and not d['site'] and r.get('site')!=a['site']:continue
            if a.get('sample') and not choose_sample(vals,a['sample']):continue
            if a.get('q') and norm(a['q']) not in norm(pack(r)):continue
            prov={'dataset_id':ident,'ordinal':ordinal,'origin':origin,'version_role':version_kind(ident,d),'evidence':evidence(d,r,origin)}
            f=a.get('field')
            if f:
                hits=[k for k in vals if field_key(k)==field_key(f)]
                if not hits:continue
                k=hits[0];v=vals[k]
                prov['record_identifiers']={key:vals[key] for key in ('sample','sample_label','sample_key','laboratory_id','site','hole','run_record_id','published_run_number','sample_row_id','source_row','row_id','core','core_type','section','top_cm','bottom_cm') if key in vals}
                selector=core_interval(vals)
                if selector:prov['sample_selector_from_published_columns']=selector
                prov.update(field=k,value=v if v!='' else None,source_literal=v,unit=value_unit(k,ident),unit_status='named_in_field_or_published_context' if value_unit(k,ident) else 'consult_column_dictionary',
                            status=r.get('reading_status') or ('empty_in_distribution' if v in ('',None) else 'reported_in_selected_version'))
                if ident=='IR.ORGANIC_C' and k in ('organic_c_pct','published_organic_c'):
                    prov['source_literal']=vals['published_organic_c']
                    prov['footnote']={key:vals[key] for key in ('footnote_marker','footnote_role','footnote_source_line')}
                if v=='' and r.get('reading_status'):prov['status']='empty_in_edition_row_consult_cell_status'
                if prov['status'] in ('review_cells','provisional'):prov['quality_scope']='See field-level print-cells endpoint for detailed reading status'
            else:prov['record']=r
            yield prov
@functools.lru_cache(maxsize=1)
def media_witnesses():
    return {r['member_path'].casefold():r for r in listing('media/members.csv')}
@functools.lru_cache(maxsize=1024)
def point_source(path):
    if not path:return None
    if path.startswith('plots/'):
        f=ROOT/path
        return {'scope':'plotting_input','path':path,'sha256':file_digest(f) if f.is_file() else None}
    if path.startswith('SR.'):
        with closing(database('science.sqlite')) as db:
            found=db.execute('SELECT source_path FROM datasets WHERE dataset_id=?',(path,)).fetchone()
            if found and found[0]:
                hit=source_file(found[0])
                if hit:return dict(hit,dataset_id=path,scope='scientific_dataset',source_ordinal_role='dataset_record')
    variants=(path,path.removeprefix('disc/primary/'),path.removeprefix('ir/primary/'),path.removeprefix('ir/primary/VOLUME/DATA/'),path.removeprefix('VOLUME/DATA/'))
    for v in variants:
        r=media_witnesses().get(v.casefold())
        if r:return {'scope':'issued_digital_source','url':r['source_url'],'sha256':r['source_sha256'],'member_path':r['member_path']}
    hit=source_file(path)
    if hit:return dict(hit,scope='indexed_source_witness')
    return {'scope':'named_plot_input','source_path':path}
@functools.lru_cache(maxsize=1)
def photo_index():
    return {r['core_id']:r for r in listing('sources/photos/manifest.csv')}
def registry(route,a):
    if route=='media':
        path='media/members.csv' if a.get('view')=='members' else 'media/datasets.csv'
        for r in listing(path):
            if matching(r,a,{'doc':'doc_id','page':'pdf_page','series':'series','kind':'kind','family':'family','site':'site','dataset':'dataset_id'}):
                yield r
        return
    if route in ('objects','graphics','points'):
        paths={'objects':['graphics/objects.csv'],'graphics':['plots/manifest.csv','graphics/objects.csv'],'points':['plots/points.csv.gz']}[route]
        for rel in paths:
            if not (ROOT/rel).is_file():continue
            for r in stream(ROOT/rel):
                if route=='graphics' and r.get('kind','').lower() not in ('figure','plate','photo','photograph','foldout','map','diagram'):continue
                raw_figure=r.get('number') or r.get('figure','')
                num=re.search(r'F(?:IGURE)?(\d+)$',raw_figure,re.IGNORECASE)
                mapped=dict(r,number=str(int(num[1])) if num else raw_figure)
                if a.get('figure') and a['figure'] not in {mapped['number'],r.get('figure','')}:continue
                if matching(mapped,a,{'doc':'doc_id','page':'pdf_page','kind':'kind','number':'number','panel':'panel','series':'series'}):
                    if mapped.get('bbox'):mapped['bbox']=unpack(mapped['bbox'])
                    mapped['evidence']=page_link(r['doc_id'],r.get('pdf_page'),'source_object',mapped.get('bbox') or None)
                    if route=='points':mapped['data_source']=point_source(r.get('source_path'))
                    yield mapped
        return
    if route=='smear':
        if a.get('edition','current') not in ('current','baseline'):raise ValueError('edition must be current or baseline')
        view=a.get('view','cells')
        if view not in ('cells','rows'):raise ValueError('smear view must be cells or rows')
        if view=='rows' and a.get('edition')=='baseline':raise ValueError('Historical snapshot is organized as cells')
        fn='smear_sample_rows.csv' if view=='rows' else 'baseline_cells.csv.gz' if a.get('edition')=='baseline' else 'smear_cells.csv.gz'
        p=ROOT/'cores'/fn
        if not p.is_file():raise FileNotFoundError(p)
        for r in stream(p):
            doc='IRSmear'+r['site'];r['document_id']=doc
            if matching(r,a,{'doc':'document_id','page':'pdf_page','site':'site','sample':'sample_key','field':'field_key','status':'status','row_id':'row_id','cell_id':'cell_id'}):
                b=[float(r[k]) for k in ('x0_pt','y0_pt','x1_pt','y1_pt')] if 'x0_pt' in r else None
                yield dict(r,edition=a.get('edition','current'),evidence=page_link(doc,r['pdf_page'],'smear_cell' if b else 'sample_row',b))
        return
    if route=='photos':
        view=a.get('view','boards')
        paths={'boards':'sources/photos/manifest.csv','regions':'sources/photos/regions.csv.gz','links':'sources/photos/vcd_links.csv'}
        if view not in paths:raise ValueError('photos view must be boards, regions, or links')
        core=re.sub('[^0-9a-z]','',a.get('core_id','').casefold()).removeprefix('138')
        for r in listing(paths[view]):
            label=r.get('core_id') or r.get('matched_photo_id') or ''
            if view=='links':r=dict(r,site=label[:3])
            if core and core!=re.sub('[^0-9a-z]','',label.casefold()).removeprefix('138'):continue
            if matching(r,a,{'role':'role','site':'site','doc':'doc_id','page':'pdf_page'}):
                if view=='links':r=dict(r,vcd_evidence=page_link(r['doc_id'],r['pdf_page'],'VCD_printed_sheet',unpack(r.get('search_clip_pt'))))
                if view=='regions':
                    board=photo_index().get(r['core_id'],{})
                    r=dict(r,source_url=board.get('source_url'),pdf_sha256=board.get('pdf_sha256'),jpeg_sha256=board.get('jpeg_sha256'),native_width=board.get('native_width'),native_height=board.get('native_height'))
                yield r
        return
def schema():
    return {'edition':'ODP Leg 138 modern source edition','interface':'1.0','routes':ROUTES,'parameters':PARAMS,'examples':EXAMPLES,
            'coordinate_system':'PDF points in unrotated source page, upper-left origin; pdf_page and ordinals are one-based',
            'query_policy':'Reads frozen text and data with the standard library. Unidentified units are null. Whole table source pointers are labelled table_anchor; they do not locate a measurement on that page.',
            'identity':'Stable record location in this release is dataset_id, origin, ordinal. Sample labels can be repeated across tests or published versions.',
            'versions':'Use origin=edition or media when names are shared. Original Ch 39 CD and corrected table are independently materialized. No arithmetic applies corrections on read.',
            'empty_matches':'No matching record or registered field is not evidence of absence. Inspect dataset schema and source.',
            'legacy_endpoint_parameters':'Kept names and filters in data/edition/README.md; wrapper name= selects one for edition.'}
def generate(route,a):
    if route=='schema':yield schema();return
    if route in ('documents','pages','lines','readings','search'):yield from publication(route,a);return
    if route=='page-text':yield from page_text(a);return
    if route=='collections':yield from collections(a);return
    if route in ('rows','value','record-search'):yield from data_rows(route,a);return
    if route in ('objects','graphics','points','media','smear','photos'):yield from registry(route,a);return
    if route=='edition' or route in LEGACY:
        name=a.get('name') if route=='edition' else route
        allowed={*LEGACY,'documents','page','datasets','rows','search'}
        if name not in allowed:raise ValueError('Unsupported preserved endpoint')
        args={k:v for k,v in a.items() if k not in ('offset','limit','name')}
        with closing(database('science.sqlite')) as db:
            start=int(a.get('offset','0'));n=int(a.get('limit','50'))
            yield from prior.endpoint(db,ED,name,dict(args,offset=str(start),limit=str(n)))
        return
    raise KeyError('Unknown endpoint')
def validate(route,args):
    if route not in ROUTES:raise KeyError('Unknown endpoint')
    if route in PARAMS and route!='edition':
        bad=set(args)-set(PARAMS[route].split())-BASEARGS
        if bad:raise ValueError('Unsupported parameter(s): '+', '.join(sorted(bad)))
    for k in ('page','ordinal'):
        if args.get(k) and (not args[k].isdigit() or int(args[k])<1):raise ValueError(k+' starts at 1')
def run(route,args):
    validate(route,args)
    limit=int(args.get('limit','50'));offset=int(args.get('offset','0'))
    if limit<1 or limit>1000 or offset<0:raise ValueError('limit 1–1000, offset ≥0')
    g=generate(route,args)
    if route in LEGACY or route=='edition':
        data=list(g);more=len(data)==limit
    else:
        chunk=list(itertools.islice(g,offset,offset+limit+1));data=chunk[:limit];more=len(chunk)>limit
    return dict(endpoint=route,count=len(data),offset=offset,limit=limit,has_more=more,next_offset=offset+limit if more else None,rows=data,result_status='matches' if data else 'no_matching_records')
def kv(pairs):
    out={}
    for p in pairs:
        if '=' not in p:raise ValueError('Use field=value')
        k,v=p.split('=',1)
        if k in out:raise ValueError('Repeated parameter: '+k)
        out[k]=v
    return out
class Service(BaseHTTPRequestHandler):
    def do_HEAD(self):
        path=urlsplit(self.path).path
        target=(ROOT/(unquote(path).lstrip('/') or 'index.html')).resolve()
        if not target.is_relative_to(ROOT) or not target.is_file():self.send_error(404);return
        self.send_response(200);self.send_header('Content-Type',mimetypes.guess_type(target.name)[0] or 'application/octet-stream');self.send_header('Content-Length',str(target.stat().st_size));self.end_headers()
    def do_GET(self):
        uri=urlsplit(self.path)
        if uri.path.startswith('/api/'):
            try:
                params=parse_qs(uri.query,keep_blank_values=True)
                if any(len(v)!=1 for v in params.values()):raise ValueError('Repeated query parameter')
                resp=run(uri.path[5:],{k:v[0] for k,v in params.items()});status=200
            except (KeyError,ValueError,FileNotFoundError) as e:resp={'error':str(e)};status=400
            body=pack(resp).encode();self.send_response(status);self.send_header('Content-Type','application/json; charset=utf-8');self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body);return
        target=(ROOT/(unquote(uri.path).lstrip('/') or 'index.html')).resolve()
        if not target.is_relative_to(ROOT) or not target.is_file():self.send_error(404);return
        self.send_response(200);self.send_header('Content-Type',mimetypes.guess_type(target.name)[0] or 'application/octet-stream');self.send_header('Content-Length',str(target.stat().st_size));self.end_headers()
        with target.open('rb') as f:shutil.copyfileobj(f,self.wfile)
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('route');p.add_argument('args',nargs='*');p.add_argument('--port',type=int,default=8138);p.add_argument('--jsonl',action='store_true',help='Stream all matching rows, bypassing pagination for non-legacy endpoints');args=p.parse_args()
    if args.route=='serve':
        srv=ThreadingHTTPServer(('127.0.0.1',args.port),Service);print(f'http://127.0.0.1:{srv.server_port}/',flush=True)
        try:srv.serve_forever()
        except KeyboardInterrupt:pass
        finally:srv.server_close()
        return
    try:
        a=kv(args.args)
        if args.jsonl:
            if args.route not in ROUTES or args.route in LEGACY or args.route=='edition':raise ValueError('Use a non-legacy endpoint for streaming')
            validate(args.route,a)
            if 'limit' in a or 'offset' in a:raise ValueError('--jsonl streams the complete matching set; omit offset and limit')
            for row in generate(args.route,a):print(pack(row))
        else: print(json.dumps(run(args.route,a),ensure_ascii=False,indent=2))
    except (KeyError,ValueError,FileNotFoundError) as exc:p.error(str(exc))
if __name__=='__main__':main()
