"""Build the portable companion-media tables from the checked ODP distribution and its published collation.

Usage: python build_media.py --upstream path/to/Leg138 --archives path/with/ODP138_Sources_*.zip
The collation input is github.com/CinnabarCHU/Hypercinnabar, commit in README.
All rows reference publication objects and independent electronic source locators.
"""
import argparse, csv, gzip, hashlib, io, itertools, json, os, re, shutil, zipfile
from collections import defaultdict, Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from read_shipboard import data_rows, layout

HOME = Path(__file__).resolve().parents[1]
HEAD = 'dataset_id series doc_id pdf_page article_page scope_of_page object_label site filename source_url source_sha256 member_path data_path format header rows kind family scope'.split()
def sha(b): return hashlib.sha256(b).hexdigest()
def readcsv(path):
    op=gzip.open if path.suffix=='.gz' else open
    with op(path,'rt',encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def writecsv(path,rows,fields=None):
    rows=list(rows);path.parent.mkdir(exist_ok=True,parents=True)
    with path.open('w',newline='',encoding='utf-8') as f:
        wr=csv.DictWriter(f,fieldnames=fields or list(rows[0]),extrasaction='ignore');wr.writeheader();wr.writerows(rows)
def write_tsv(path,cols,rows):
    path.parent.mkdir(exist_ok=True,parents=True)
    with path.open('wb') as raw,gzip.GzipFile(filename='',fileobj=raw,mode='wb',compresslevel=4,mtime=0) as pack,io.TextIOWrapper(pack,encoding='utf-8',newline='') as txt:
        writer=csv.writer(txt,delimiter='\t',lineterminator='\n');writer.writerow(cols);n=0
        for row in rows:
            if len(row)!=len(cols):raise ValueError((path,len(row),len(cols)))
            writer.writerow(row);n+=1
    return n
def slug(s):return re.sub(r'[^a-zA-Z0-9_-]+','-',s).strip('-')
def record(dataset_id,series,doc_id,site,member,uri,h,folder,kind,family,scope,pagesource=None,obj=''):
    pg,printed=(pagesource or ('',''))
    data_path='media/streams/'+folder+'/'+slug(dataset_id)+'.tsv.gz'
    return dict(dataset_id=dataset_id,series=series,doc_id=doc_id,pdf_page=pg,article_page=printed,scope_of_page='matched_report_object_caption' if pg else 'chapter_context_only' if doc_id else 'volume_companion',object_label=obj,site=site,filename=Path(member).name,source_url=uri,source_sha256=h,member_path=member,data_path=data_path,format='tsv.gz',header='',rows=0,kind=kind,family=family,scope=scope)
def output(r,cols,rows):
    dest=HOME.parent/r['data_path']
    n=write_tsv(dest,cols,rows);r['rows']=n
    schema=sha(json.dumps(cols,separators=(',',':')).encode())[:20]
    return r,schema,list(cols)
def register_schema(r,cols):
    name=sha(json.dumps(cols,separators=(',',':')).encode())[:20]
    path=HOME/'schemas'/f'{name}.json';path.parent.mkdir(exist_ok=True)
    if not path.exists():path.write_text(json.dumps(dict(fields=cols),ensure_ascii=False)+'\n')
    r['header']='media/schemas/'+path.name
def unzip_input(archive,name,out):
    target=out/name
    if not target.exists():
        target.mkdir(parents=True)
        with zipfile.ZipFile(archive) as z:
            for i in z.infolist():
                if i.filename.startswith('Leg138/'+name+'/primary/') and not i.is_dir() and not i.filename.lower().endswith('.pdf'):
                    p=target/i.filename.split('/primary/',1)[1];p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(z.read(i))
    return target
def check_src(raw,expected):
    b=raw.read_bytes()
    if sha(b)!=expected:raise ValueError(f'Source mismatch: {raw}')
    return b
def do_ship(job):
    record_,raw,relative,cols,expected=job
    check_src(raw,record_['source_sha256'])
    def scientific_rows():
        for n,status,v in data_rows(raw,relative):
            if status!='data':raise ValueError((relative,n,status))
            yield [n,*v]
    r,schema,cols=output(record_,['source_line',*cols],scientific_rows())
    if r['rows']!=int(expected):raise ValueError((relative,expected,r['rows']))
    return r,schema,cols
def copy_evidence(src,dest):
    dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(src,dest)
def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--upstream',type=Path,required=True);ap.add_argument('--archives',type=Path,required=True);ap.add_argument('--scratch',type=Path,required=True);ap.add_argument('--workers',type=int,default=4);a=ap.parse_args()
    disc=a.upstream/'disc/core';ir=a.upstream/'ir/core';sr=a.upstream/'sr/core'
    dz=unzip_input(a.archives/'ODP138_Sources_Shipboard_CD.zip','disc',a.scratch)
    irz=unzip_input(a.archives/'ODP138_Sources_SP_PR_IR.zip','ir',a.scratch)
    srz=unzip_input(a.archives/'ODP138_Sources_SR.zip','sr',a.scratch)
    stream=[];members=[];rawloc={r['path']:r for r in readcsv(disc/'sources.csv')}
    log_meta={r['source_file']:r for r in readcsv(disc/'edition2/log_sources.csv')}
    by_water=defaultdict(list)
    for row in readcsv(disc/'edition2/water.csv.gz'):by_water[row['source_file']].append(row)
    def from_csv(r,rows):
        if not rows:raise ValueError(r)
        cols=list(rows[0]);_,_,cols=output(r,cols,([row[c] for c in cols] for row in rows))
        register_schema(r,cols);stream.append(r)
    def member(series,path,meta,category,local,site='',doc_id=''):
        h=meta['sha256'];byte_count=meta['bytes'];key=(series,path)
        if key not in all_keys:
            all_keys.add(key);members.append(dict(series=series,member_path=path,source_url=meta['url'],source_sha256=h,bytes=byte_count,kind=category,local_evidence=local,site=site,doc_id=doc_id))
    all_keys=set()
    jobs=[]
    for s in readcsv(disc/'file_index.csv.gz'):
        name=s['path'];m=rawloc[name];site=s['site'];doc=f'IR{int(site)-835:02}' if site else '';role=s['record_role'];family=s['family'];raw=dz/name;h=m['sha256'];native='';description=s['description']
        rid='SHIP.'+name.replace('/','.')
        r=record(rid,'IR',doc,site,name,m['url'],h,'ship',role,family,description)
        if family in ('documentation','filesystem_map','fortran_source','fortran_include'):
            check_src(raw,h);native='media/native/ship/'+name;copy_evidence(raw,HOME.parent/native)
        elif family=='logs':
            check_src(raw,h);source=log_meta[name];r['scope']='Tool record; source_line_1..3 identify physical source rows. Printed tool units, -999.25 and asterisks are left literal; see logging dictionary.';from_csv(r,readcsv(disc/'edition2'/source['extract_path']))
        elif family=='interstitial':
            check_src(raw,h);r['scope']='Native water-chemistry measurements, with inherited hole context identified. Units and depth interpretation vary across sites; see water source collation.';from_csv(r,by_water[name])
        elif family=='color_binary':
            check_src(raw,h);r['kind']='decoded_binary_arrays';r['scope']='Nine decoded binary single-precision arrays; calibration/byte layout established against corresponding ASCII, see byte map, exceptions and verification.';from_csv(r,readcsv(disc/'edition2/binary_color844.csv.gz'))
        else:
            jobs.append((r,raw,name,layout(name),s['data_rows']))
        member('IR',name,m,family,native,site,doc)
    # Write affordable companions first, including original software, readmes, and recalibration evidence.
    for x in ['field_notes.csv','spectrum_files.csv.gz','replay/fortran_sources.csv','replay/splice_membership.csv','replay/grape_replay.csv','replay/reflectance_511_to_ten.csv','replay/reflectance_ten_to_three.csv','replay/grape_source_lines.csv.gz','replay/compiler.txt','edition2/binary_color_byte_map.csv.gz','edition2/binary_verification.json','edition2/binary_repair_notes.csv','edition2/native_headers.csv.gz','edition2/log_dictionary.csv.gz','edition2/water_sources.csv','edition2/water_marks.csv','edition2/water_print_units.csv','edition2/water_distribution_differences.csv','edition2/spectrum_duplicate_groups.csv','edition2/log_ratio_tests.csv','directory_listings.jsonl.gz']:
        copy_evidence(disc/x,HOME/'evidence'/'ship'/x)
    shutil.copytree(disc/'replay/patches',HOME/'evidence/ship/replay/patches',dirs_exist_ok=True)
    # Named IR table transcriptions use their native column boundaries and individual member hashes.
    ib={x['path']:x for x in readcsv(ir/'sources.csv')};ip=defaultdict(list)
    for p in readcsv(ir/'chapter_item_locations.csv'):ip[p['item_id']].append((p['pdf_page'],p['printed_page']))
    grouped=defaultdict(list)
    for ds in readcsv(ir/'datasets.csv'):
        if ds['representation']=='named_fields_from_distributed_tables':
            for row in readcsv(ir/ds['data_path']):grouped[row['item_id']].append(row)
        elif ds['representation']=='site846_previous_native_table':
            item=ds['source_items']
            if not grouped[item]:grouped[item]=readcsv(ir/ds['data_path'])
    for row in readcsv(ir/'carbonate_repeat_samples.csv'):
        if row['witness']=='electronic_table' or row['source_path'].startswith('VOLUME/DATA/TABLES/'):
            grouped[row['item_id']].append(row)
    for ds in readcsv(ir/'edition2_native/datasets.csv'):grouped[ds['source_items']]=readcsv(ir/ds['data_path'])
    for t in readcsv(ir/'native_tables.csv'):
        member_path=t['source_path'];meta=ib[member_path];check_src(irz/member_path,t['sha256']);item=t['item_id'];doc='IR'+t['chapter'].zfill(2);native='media/native/ir/'+member_path.removeprefix('VOLUME/DATA/')
        copy_evidence(irz/member_path,HOME.parent/native)
        r=record(item+'.companion','IR',doc,t['site'],member_path,meta['url'],meta['sha256'],'irtables','published_companion_table','IR_table','Original published digital table. Fields retain published precision and editorial qualifiers. Printed presence and page vary by object.',next(iter(ip[item]),None),item)
        assert grouped[item],item
        from_csv(r,grouped[item]);member('IR',member_path,meta,'IR_table',native,t['site'],doc)
    for sub in ['edition2_native/original_headings_and_notes.csv','edition2_native/review_queue.csv','disc_list_collation.csv','physical_table_headers.csv']:
        copy_evidence(ir/sub,HOME/'evidence/ir'/sub)
    # SR supplemental issue, with source-version-specific record keys and ambiguous rows kept.
    sm={r['source']:r for r in readcsv(sr/'source_manifest.csv')};sp={r['item_id']:(r['pdf_page'],r['print_page']) for r in readcsv(sr/'items.csv') if r['pdf_page']};srs=defaultdict(list)
    with gzip.open(sr/'records.jsonl.gz','rt',encoding='utf-8') as fd:
        for line in fd:
            row=json.loads(line);srs[row['d']].append(row)
    for t in readcsv(sr/'datasets.csv'):
        m=sm[t['source']];doc='SR'+t['chapter'].zfill(2);p=t['source'];meta=check_src(srz/p,t['sha256']);native='media/native/sr/'+p
        copy_evidence(srz/p,HOME.parent/native);member('SR',p,m,'SR_digital_table',native,t['sites'],doc)
        r=record(t['dataset_id'],'SR',doc,t['sites'],p,m['url'],m['sha256'],'srtables','publisher_correction' if t['dataset_id'].endswith('CORRECTED') else 'published_companion_table','SR_table',t['description'],sp.get(t['item_id']),t['item_id'])
        fields=json.loads(t['fields_json']);cols=['source_ordinal','source_line','source_line_end','site_codes','reading_status','source_note']+fields
        def srvalues():
            for row in srs[t['dataset_id']]:
                vals=row['v']
                yield [row['n'],row['lo'],row['hi'],'|'.join(map(str,row['s'])),'field_mapped' if vals is not None else 'unresolved_field_layout',row.get('note',''),*(vals if vals is not None else ['']*len(fields))]
        _,_,cols=output(r,cols,srvalues());assert r['rows']==int(t['records']);register_schema(r,cols);stream.append(r)
    for f,m in sm.items():
        if m['channel']=='ODP' and not f.lower().endswith(('.pdf','.htm','.html')) and ('/VOLUME/DATA/' in f or 'IMAGES' in f):
            raw=srz/f;check_src(raw,m['sha256']);copy=''
            if m['kind']=='cd_documentation':
                copy='media/native/sr/'+f;copy_evidence(raw,HOME.parent/copy)
            member('SR',f,m,m['kind'],copy,'','SR'+m['chapter'].zfill(2) if m['chapter'] else '')
    for s in ['field_roles.csv','nonrecord_lines.csv','unresolved_records.csv','errata.csv','distribution_tree.csv','edition2/data/row_apparatus.jsonl','edition2/data/row_witness_lines.csv']:
        copy_evidence(sr/s,HOME/'evidence/sr'/s)
    # Canonical membership includes TABLES directory manifests plus other supplemental assets.
    for collection,meta,base in [('IR',ib,irz),('SR',sm,srz)]:
        for p,m in meta.items():
            if ('VOLUME/DATA/' in p or (collection=='SR' and 'IMAGES/' in p)) and (collection,p) not in all_keys and (base/p).is_file():
                check_src(base/p,m['sha256']);native=''
                if p.upper().endswith(('.TXT','.TBL','.FOR','.F','.INC','.README')) and (base/p).stat().st_size<100000:
                    native='media/native/'+collection.lower()+'/'+p;copy_evidence(base/p,HOME.parent/native)
                member(collection,p,m,m.get('kind',m.get('role','ancillary')),native)
    writecsv(HOME/'members.csv',members)
    writecsv(HOME/'datasets.preview.csv',stream,HEAD)
    with ProcessPoolExecutor(max_workers=a.workers) as pool:
        for r,_,cols in pool.map(do_ship,jobs,chunksize=12):
            register_schema(r,cols);stream.append(r)
    writecsv(HOME/'datasets.csv',sorted(stream,key=lambda r:r['dataset_id']),HEAD)
    (HOME/'datasets.preview.csv').unlink(missing_ok=True)
    print(Counter(r['family'] for r in stream),sum(int(r['rows']) for r in stream),'rows',len(members),'members')
if __name__=='__main__':main()
