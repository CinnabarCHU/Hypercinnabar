"""Bake portable publication navigation and query examples into a single offline HTML."""
import csv
import html
import json
import re
from pathlib import Path
from leg138 import ROOT, doc_index, run, folio_index, pack
HERE=Path(__file__).resolve().parent
CASES=[
 ('站章中的有机碳','search',{'q':'organic carbon','doc':'IR11','limit':'3'}),
 ('碳酸盐重复测量','value',{'dataset':'IR.carbonate_repeat_runs','field':'carbonate_pct','limit':'3'}),
 ('随盘碳同位素表','value',{'dataset':'SR.C39.TABLE2.CD','field':'δ¹⁸O','ordinal':'1'}),
 ('出版方勘误表','value',{'dataset':'SR.C39.TABLE2.CORRECTED','field':'δ¹⁸O','ordinal':'1'}),
 ('涂片校读前后','smear',{'cell_id':'S845.P02.R034.C04','limit':'1'}),
 ('光学图与岩芯描述','photos',{'core_id':'138-846B-30X','view':'links','limit':'1'}),
 ('重绘与原刊图形','graphics',{'doc':'IR09','number':'28','limit':'3'}),
 ('五百万年前的站位','geography',{'site':'846','age':'5','limit':'1'})]
def build():
    docs=list(doc_index().values())
    cross={(r['doc_id'],int(r['pdf_page'])):r for r in csv.DictReader((ROOT/'latex/page_map.csv').open())}
    pages={}
    for (doc,p),(fol,status) in folio_index().items():
        m=cross.get((doc,p),{});pages.setdefault(doc,[]).append([p,fol,m.get('modern_first'),m.get('modern_last')])
    displays=[{'label':label,'route':route,'args':args,'result':run(route,args)} for label,route,args in CASES]
    payload=pack({'docs':docs,'pages':pages,'examples':displays}).replace('<','\\u003c')
    src=(HERE/'index_template.html').read_text().replace('__STATIC_PAYLOAD__',payload)
    (ROOT/'index.html').write_text(src,encoding='utf-8')
if __name__=='__main__':build()
