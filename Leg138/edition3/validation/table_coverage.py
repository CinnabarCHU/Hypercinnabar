"""Inventory distinct printed tables separately from their machine readings and electronic distributions."""
import csv
import json
import sqlite3
from collections import Counter, defaultdict
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
def read(name):
    with (ROOT/name).open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def group(records,key):
    result=defaultdict(list)
    for row in records:result[row[key]].append(row)
    return result
def join(rows,key):
    return '|'.join(dict.fromkeys(str(r[key]) for r in rows if r.get(key) not in (None,'')))

def main():
    docs={r['doc_id']:r for r in read('sources/documents.csv')}
    portions=group([r for r in read('graphics/objects.csv') if r['kind']=='table'],'item_id')
    appendix=group(read('latex/table_map.csv'),'item_id')
    dist=group(read('media/datasets.csv'),'object_label')
    c=sqlite3.connect(ROOT/'data/science.sqlite');c.row_factory=sqlite3.Row
    ir={r['item_id']:dict(r) for r in c.execute('select * from ir_table_review')}
    sr={r['item_id']:dict(r) for r in c.execute('select * from sr_print_review')}
    items={r['item_id']:dict(r) for r in c.execute("select * from items where kind='table'")}
    data=[]
    for key in sorted(items.keys()|portions.keys()|ir.keys()|sr.keys()):
        item=items.get(key,{});g=portions[key];sections=appendix[key];dd=dist[key];i=ir.get(key,{});s=sr.get(key,{})
        doc=g[0]['doc_id'] if g else (item['doc_id'].replace('.C','') if item else ('IR'+key[2:4] if key.startswith('IR') else 'SR'+key[4:6]))
        ref=docs.get(doc,{})
        # A locator recorded only as an electronic entry is left distinct from a printed occurrence.
        leaves=join(g,'pdf_page');first_leaf=(leaves.split('|')[0] or str(item.get('pdf_page') or ''))
        data.append(dict(table_id=key,doc_id=doc,caption=g[0]['caption'] if g else item.get('title',''),original_pdf_leaves=leaves,
          original_url=ref.get('url','')+('#page='+first_leaf if first_leaf else ''),original_sha256=ref.get('sha256',''),
          locator_status=join(g,'geometry_basis') or item.get('status',''),
          ir_representation=i.get('representation',''),ir_quality=i.get('quality',''),ir_named_rows=i.get('named_rows',''),
          sr_reading=s.get('review',''),sr_prior_datasets=s.get('prior_datasets',''),
          official_file_ids=join([r for r in dd if r['family'] in {'IR_table','SR_table'}],'dataset_id'),
          repository_ids=join([r for r in dd if r['family'] in {'PANGAEA','NOAA'}],'dataset_id'),
          modern_table_versions=len(sections),modern_table_start=join(sections,'modern_first'),modern_table_end=join(sections,'modern_last')))
    out=ROOT/'validation/tables.csv'
    with out.open('w',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,data[0].keys(),lineterminator='\n');w.writeheader();w.writerows(data)
    print(json.dumps({'distinct_ids_in_union':len(data),'prior_catalog_table_ids':len(items),'ids_with_print_occurrence':sum(bool(r['original_pdf_leaves']) for r in data),
        'print_occurrences':sum(map(len,portions.values())),'ir_with_named_fields_or_prior_review':len(ir),'sr_with_positional_readings':len(sr),
        'sr_review_states':dict(Counter(r['review'] for r in sr.values())),
        'distinct_table_ids_with_official_electronic_distribution':sum(bool(r['official_file_ids']) for r in data),
        'table_ids_with_typeset_reading':sum(r['modern_table_versions']>0 for r in data),
        'typeset_representations_including_appendices':sum(map(len,appendix.values()))},indent=2))
if __name__=='__main__':main()
