"""Discover and read PANGAEA supplement records by DOI. Cache remote responses outside the edition.
Run after build_media.py. A citation alone never promotes a dataset to a chapter supplement.
"""
import argparse
import csv
import gzip
import hashlib
import json
import re
import time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from build_media import HOME, HEAD, readcsv, writecsv, record, register_schema, output


def fetch(url, dest):
    if dest.exists():
        return dest.read_bytes()
    for attempt in range(3):
        try:
            req = Request(url, headers={'User-Agent':'Leg138-research-edition/1.0'})
            with urlopen(req, timeout=25) as response:
                data = response.read()
            dest.parent.mkdir(parents=True, exist_ok=True)
            temp = dest.with_suffix(dest.suffix + '.part')
            temp.write_bytes(data)
            temp.replace(dest)
            return data
        except OSError:
            if attempt == 2:
                raise
            time.sleep(1+attempt)


def search(ref, cache):
    # Query direct DOI attribution and skip hits that only refer to the paper.
    docs = []
    page = 1
    while True:
        params = {'query':'relatedIdentifiers.relatedIdentifier:"'+ref+'"','page[size]':100,'page[number]':page}
        data = json.loads(fetch('https://api.datacite.org/dois?'+urlencode(params),cache/(ref.replace('/','_')+f'.{page}.json')))
        docs.extend(d['attributes'] for d in data['data'] if d['id'].startswith('10.1594/pangaea.'))
        if not data['links'].get('next'):
            return docs
        page += 1


def links(doc):
    return [(r['relatedIdentifier'].lower(),r['relationType']) for r in doc.get('relatedIdentifiers',[]) if r['relatedIdentifierType'].upper()=='DOI']


def get_results(pool, func, keys):
    futures = [(k,pool.submit(func,k)) for k in sorted(keys)]
    results, problems = {}, {}
    for key, job in futures:
        try:
            results[key] = job.result()
        except (ValueError, OSError, KeyError) as err:
            problems[key] = str(err)
    return results, problems


def compress(data,path):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_bytes(gzip.compress(data,compresslevel=6,mtime=0))


def unique(fields):
    used=Counter()
    out=[]
    for field in fields:
        used[field]+=1
        out.append(field if used[field]==1 else f'{field} (column {len(out)+1})')
    return out


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--upstream',type=Path,required=True)
    ap.add_argument('--cache',type=Path,required=True)
    ap.add_argument('--workers',type=int,default=8)
    args=ap.parse_args()
    reg={}
    item={}
    for series in ['IR','SR']:
        core=args.upstream/series.lower()/'core'
        for r in readcsv(core/'chapters.csv'):
            if r['doi'] and r['chapter'].isdigit(): reg[r['doi'].lower()]=series+r['chapter'].zfill(2)
        for r in readcsv(core/('items.csv' if series=='SR' else 'chapter_items.csv')):
            if r['kind'] not in ('table','figure') or not r['pdf_page']:continue
            item[(series+r['chapter'].zfill(2),r['kind'],r['number'])]=(r['pdf_page'],r.get('printed_page') or r.get('print_page'),r['item_id'])
    folder=HOME/'external';folder.mkdir(exist_ok=True)
    metadata={}
    proven=set()
    log=[]
    with ThreadPoolExecutor(max_workers=args.workers) as executor:
        found,errors=get_results(executor,lambda doi:search(doi,args.cache/'queries'),reg)
        for chap,docid in reg.items():
            docs=found.get(chap,[])
            count=0
            for d in docs:
                metadata[d['doi']]=d
                if (chap,'IsSupplementTo') in links(d):
                    proven.add((d['doi'],chap,'IsSupplementTo'))
                    count+=1
            log.append(dict(chapter_doi=chap,doc_id=docid,query_status='error' if chap in errors else 'ok',pangaea_hits=len(docs),direct_supplements=count,detail=errors.get(chap,'')))
        roots={(doi,chap) for doi,chap,relation in proven if metadata[doi]['types']['resourceTypeGeneral']=='Collection'}
        # Children may only cite the chapter; use explicit parent collection membership.
        related,errors2=get_results(executor,lambda doi:search(doi,args.cache/'queries'),{d for d,c in roots})
        for par,chap in roots:
            children=related.get(par,[])
            log.append(dict(chapter_doi=par,doc_id=reg[chap],query_status='error' if par in errors2 else 'ok',pangaea_hits=len(children),direct_supplements='',detail=errors2.get(par,'')))
            for d in children:
                if (par,'IsPartOf') in links(d):
                    metadata[d['doi']]=d
                    if not any(p[0]==d['doi'] and p[1]==chap for p in proven):
                        proven.add((d['doi'],chap,'IsPartOf '+par+'; collection IsSupplementTo'))
            for d in found.get(chap,[]):
                if (par,'IsPartOf') in links(d) and not any(p[0]==d['doi'] and p[1]==chap for p in proven):
                    proven.add((d['doi'],chap,'IsPartOf '+par+'; collection IsSupplementTo'))
        writecsv(folder/'search_coverage.csv',sorted(log,key=lambda r:(r['doc_id'],r['chapter_doi'])))
        print('Chapter queries',len(found),len(errors),'collections',len(roots),'datasets or collections',len(proven),flush=True)
        def file_url(doi):
            return 'https://doi.pangaea.de/'+doi.replace('pangaea.','PANGAEA.')+'?format=textfile'
        ids={d for d,c,r in proven if metadata[d]['types']['resourceTypeGeneral']=='Dataset'}
        data,problems=get_results(executor,lambda doi:fetch(file_url(doi),args.cache/'ascii'/(doi.rsplit('.',1)[1]+'.txt')),ids)
    members=[]
    stream=[]
    report=[]
    for doi,chapter,rel in sorted(proven):
        doc=metadata[doi];doc_id=reg[chapter];series=doc_id[:2];short=doi.rsplit('.',1)[1];uri=file_url(doi)
        title=doc['titles'][0]['title'];authors=' | '.join(x['name'] for x in doc['creators']);rights=' | '.join(x.get('rights','') for x in doc['rightsList'])
        branch=dict(doi=doi,doc_id=doc_id,chapter_doi=chapter,relation=rel,title=title,authors=authors,year=doc.get('publicationYear',''),rights=rights,url=uri,status='collection_metadata',rows='',dataset_id='',object_match='',sha256='',witness='',error='')
        if doi in problems:branch.update(status='fetch_error',error=problems[doi])
        if doi in data:
            b=data[doi];digest=hashlib.sha256(b).hexdigest();witness=f'media/external/witnesses/PANGAEA.{short}.txt.gz'
            mpath=f'PANGAEA/{short}.txt'
            if len(b)>0 and b.startswith(b'/*'):
                compress(b,HOME.parent/witness);branch.update(sha256=digest,witness=witness)
                members.append(dict(series=series,member_path=mpath,source_url=uri,source_sha256=digest,bytes=len(b),kind='independent_repository_distribution',local_evidence=witness,site='',doc_id=doc_id))
                lines=b.decode('utf-8-sig').splitlines();stop=next((n for n,x in enumerate(lines) if x.strip()=='*/'),None)
                if stop is not None and stop+1<len(lines) and '\t' in lines[stop+1]:
                    cols=unique(lines[stop+1].split('\t'))
                    rawrows=[(i+1,s.split('\t')) for i,s in enumerate(lines[stop+2:],start=stop+2) if s]
                    problem=sum(len(row)!=len(cols) for i,row in rawrows)
                    if problem:
                        branch.update(status='irregular_layout',error=f'{problem} rows have column count different from heading; see complete witness')
                    else:
                        number=re.match(r'^\(?(Table|Figure)\s+T?(\d+)\b',title,re.I);page=None;label=''
                        if number:
                            matched=item.get((doc_id,number[1].lower(),number[2]))
                            if matched:page=matched[:2];label=matched[2]
                        site='|'.join(sorted(set(re.findall(r'\b138-(84[4-9]|85[0-4])(?=[A-K]?\b)',title))))
                        r=record('REPO.'+doc_id+'.PANGAEA.'+short,series,doc_id,site,mpath,uri,digest,'external','independent_repository_distribution','PANGAEA','Independent repository publication. Values/units refer to this DOI/version. Explicit supplement relationship is in external/distributions.csv.',page,label)
                        _,_,fields=output(r,['source_line',*cols],([i,*row] for i,row in rawrows))
                        register_schema(r,fields);stream.append(r)
                        branch.update(status='tabular_witness',rows=r['rows'],dataset_id=r['dataset_id'],object_match=label)
                else:branch['status']='metadata_only_text'
            else:branch.update(status='non_tsv_response',error='Repository did not deliver its text-file format.')
        report.append(branch)
    writecsv(folder/'distributions.csv',report)
    for name,records,flds in [('datasets',stream,HEAD),('members',members,None)]:
        before=[r for r in readcsv(HOME/(name+'.csv')) if r['kind']!='independent_repository_distribution']
        keyed={}
        if name=='members':
            for r in records:keyed[(r['series'],r['member_path'],r['doc_id'])]=r
            records=list(keyed.values())
        writecsv(HOME/(name+'.csv'),before+records,flds)
    print(Counter(r['status'] for r in report),len(stream),sum(int(r['rows']) for r in stream),'rows',flush=True)

if __name__=='__main__':main()
