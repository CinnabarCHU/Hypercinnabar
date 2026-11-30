"""Build the page, line and editorial-reading edition from original publisher PDFs.

Requires PyMuPDF for authoring. Read and export the frozen database with SQLite
or the standard-library leg138.py client. Source page indices start at 1.
"""
import argparse
import collections
import csv
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import fitz

BASE=Path(__file__).resolve().parents[1]

def rows(path):
    with path.open(encoding='utf-8-sig',newline='') as fp:
        yield from csv.DictReader(fp)

def js(data):
    return json.dumps(data,ensure_ascii=False,separators=(',',':'))

DDL="""
CREATE TABLE documents(doc_id TEXT PRIMARY KEY,series TEXT,title TEXT,url TEXT,sha256 TEXT,bytes INTEGER,pages INTEGER,sort_order REAL,role TEXT,legacy_id TEXT);
CREATE TABLE pages(doc_id TEXT,pdf_page INTEGER,folio TEXT,folio_status TEXT,width REAL,height REAL,rotation INTEGER,extraction TEXT,n_lines INTEGER,characters INTEGER,review_scope TEXT,PRIMARY KEY(doc_id,pdf_page)) WITHOUT ROWID;
CREATE TABLE lines(line_id INTEGER PRIMARY KEY,doc_id TEXT,pdf_page INTEGER,ordinal INTEGER,block_no INTEGER,line_no INTEGER,x0 REAL,y0 REAL,x1 REAL,y1 REAL,dx REAL,dy REAL,text TEXT,method TEXT);
CREATE INDEX lines_page ON lines(doc_id,pdf_page,ordinal);
CREATE VIRTUAL TABLE line_search USING fts5(text,content='lines',content_rowid='line_id',tokenize='unicode61 remove_diacritics 2');
CREATE TABLE readings(id INTEGER PRIMARY KEY,doc_id TEXT,pdf_page INTEGER,ordinal INTEGER,block_id TEXT,role TEXT,text TEXT,scope TEXT,version TEXT,bbox TEXT,evidence_json TEXT);
CREATE INDEX readings_page ON readings(doc_id,pdf_page,ordinal);
CREATE VIRTUAL TABLE reading_search USING fts5(text,content='readings',content_rowid='id');
"""
def register_smear_folios(db,base):
    path=base/'cores/pages.csv'
    if path.exists():
        for r in rows(path):
            doc='IRSmear'+r['site']
            witness=db.execute('SELECT sha256 FROM documents WHERE doc_id=?',(doc,)).fetchone()
            if not witness or witness[0]!=r['source_sha256']:raise ValueError('Smear plate hash mismatch: '+doc)
            db.execute("UPDATE pages SET folio=?,folio_status='registered_smear_plate_folio' WHERE doc_id=? AND pdf_page=?",(r['printed_page'],doc,int(r['pdf_page'])))
def register_vcd_folios(db,base):
    path=base/'validation/source_checks/vcd_printed_folios.csv'
    if not path.exists():return
    for r in rows(path):
        witness=db.execute('SELECT sha256 FROM documents WHERE doc_id=?',(r['doc_id'],)).fetchone()
        if not witness or witness[0]!=r['source_sha256']:raise ValueError('VCD source hash mismatch: '+r['doc_id'])
        cursor=db.execute('UPDATE pages SET folio=?,folio_status=? WHERE doc_id=? AND pdf_page=?',(r['printed_folio'],r['edition_status'],r['doc_id'],int(r['pdf_page'])))
        if cursor.rowcount!=1:raise ValueError('VCD folio has no unique physical page')
def main(path,src,dest,edition):
    docs=list(rows(path));alias={r['url'].lower():r['doc_id'] for r in rows(edition/'data/documents.csv')}
    old={(r['doc_id'],int(r['source_page'])):r for r in rows(edition/'edition2/pages.csv')}
    reviews={}
    for p in sorted((edition/'revision').glob('text_*/pages.jsonl')):
        for line in p.read_text(encoding='utf-8').splitlines():
            x=json.loads(line);reviews[x['doc_id'],int(x['source_page'])]=x
    dest.parent.mkdir(parents=True,exist_ok=True)
    tmp=dest.with_suffix('.building');tmp.unlink(missing_ok=True)
    db=sqlite3.connect(tmp); db.executescript('PRAGMA journal_mode=OFF; PRAGMA synchronous=OFF;'+DDL)
    sql='INSERT INTO lines VALUES(NULL,?,?,?,?,?,?,?,?,?,?,?,?,?)'
    for d in docs:
        doc=d['doc_id']; pdf=src/(doc+'.pdf'); name=alias.get(d['url'].lower(),'')
        if hashlib.sha256(pdf.read_bytes()).hexdigest()!=d['sha256']:raise ValueError('Source file mismatch: '+doc)
        db.execute('INSERT INTO documents VALUES(?,?,?,?,?,?,?,?,?,?)',(doc,d['series'],d['title'],d['url'],d['sha256'],int(d['bytes']),int(d['pages']),float(d["order"]),d['role'],name))
        with fitz.open(pdf) as publication:
            if len(publication)!=int(d['pages']):raise ValueError(doc)
            pages=[]
            for i,pg in enumerate(publication,1):
                c=0;buf=[]; possible=[]
                for b in pg.get_text('dict',flags=fitz.TEXTFLAGS_TEXT)['blocks']:
                    if b['type']!=0:continue
                    for line_no,ln in enumerate(b['lines'],1):
                        text=''.join(s['text'] for s in ln['spans'])
                        if not text.strip():continue
                        x0,y0,x1,y1=[round(n,3) for n in ln['bbox']]
                        if re.fullmatch(r'\d{1,4}',text.strip()) and y0>.90*pg.cropbox.height:
                            possible.append((y0,text.strip()))
                        buf.append((doc,i,len(buf)+1,b['number'],line_no,x0,y0,x1,y1,*ln['dir'],text,'publisher_text_layer'));c+=len(text)
                db.executemany(sql,buf)
                prior=old.get((name,i),{}); review=reviews.get((name,i),{})
                scope=review.get('review_scope') or prior.get('reading_text_status') or ''
                folio=review.get('printed_folio') or review.get('printed_page') or prior.get('printed_page') or ''
                status='reviewed_printed_folio' if review.get('printed_folio') or review.get('printed_page') else 'prior_edition_folio' if folio else 'unidentified_or_unnumbered'
                pages.append(([doc,i,str(folio),status,round(pg.cropbox.width,3),round(pg.cropbox.height,3),pg.rotation,'publisher_text_layer' if c else 'no_publisher_text',len(buf),c,scope],possible))
                if review:
                    if review['witness_sha256']!=d['sha256']:raise ValueError(f'Visual review hash mismatch: {doc} {i}')
                    for j,b in enumerate(review['blocks'],1):
                        rect=b.get('bbox_pt')
                        detail={'review_method':review.get('review_method') or 'prior_editorial_collation','overlay_only':review.get('overlay_only'),
                                'source_lines':b.get('source_lines',[]),'source_addresses':b.get('source_addresses',[]),'line_bboxes_pt':b.get('line_bboxes_pt',[]),'source_line_ordinals':b.get('line_ordinals',[])}
                        db.execute('INSERT INTO readings VALUES(NULL,?,?,?,?,?,?,?,?,?,?)',(doc,i,j,b['id'],b['role'],b['text'],scope,'upstream_16c20bbc',js(rect) if rect else None,js(detail)))
            offsets=collections.Counter(int(v)-row[1] for row,possible in pages for v in set(n for y,n in possible))
            for row,possible in pages:
                if not row[2]:
                    agreed=[num for y,num in sorted(possible,reverse=True) if offsets[int(num)-row[1]]>=max(2,len(pages)*.2)]
                    if agreed:
                        row[2],row[3]=agreed[0],'publisher_footer_with_sequence_support'
                db.execute('INSERT INTO pages VALUES(?,?,?,?,?,?,?,?,?,?,?)',row)
    register_smear_folios(db,BASE)
    register_vcd_folios(db,BASE)
    db.executescript("INSERT INTO line_search(line_search) VALUES('rebuild'); INSERT INTO reading_search(reading_search) VALUES('rebuild');")
    db.commit(); assert db.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
    print(db.execute("select (select count(*) from documents),(select count(*) from pages),(select count(*) from lines),(select count(*) from readings)").fetchone())
    db.close();tmp.replace(dest)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--sources',required=True,type=Path);p.add_argument('--registry',type=Path,default=BASE/'sources/documents.csv');p.add_argument('--output',type=Path,default=BASE/'data/corpus.sqlite');p.add_argument('--edition',type=Path,default=BASE/'data/edition')
    a=p.parse_args();main(a.registry,a.sources,a.output,a.edition)
