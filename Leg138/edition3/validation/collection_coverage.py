"""Probe one registered row and its evidence in each historical collection; check all media TSV headers."""
import collections
import json
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'api'))
import leg138 as api

def main():
    science=collections.Counter();failures=[]
    for d in api.collections({'origin':'edition'}):
        dataset=d['dataset_id'];science[d['storage']]+=1
        result=next(api.generate('rows',{'dataset':dataset,'origin':'edition'}),None)
        if result is None and int(d['records']):failures.append([dataset,'no first row in declared nonempty dataset'])
        elif result and not any(p.get('sha256') for p in result['evidence']):failures.append([dataset,'first row missing witness hash'])
    for d in api.media_index().values():
        first=next(api.stream(ROOT/d['data_path'],tab=True),None)
        if first is None and int(d['rows']):failures.append([d['dataset_id'],'no first row in registered media TSV'])
        elif first and list(first)!=api.headers(d['header']):failures.append([d['dataset_id'],'media header mismatch'])
    report={'passed':not failures,'scope':'Probes declared nonempty collections and verifies provenance is exposed on the first historical row. Checks a first row and registered header for every nonempty electronic TSV. These checks do not independently adjudicate the other values.','edition_collections':sum(science.values()),'edition_storage':dict(science),'media_streams':len(api.media_index()),'failures':failures}
    target=ROOT/'validation/collection_coverage.json';target.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report))
    if failures:raise SystemExit(1)
if __name__=='__main__':main()
