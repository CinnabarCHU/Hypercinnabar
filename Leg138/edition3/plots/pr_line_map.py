"""Verify all selected PR cache arrays against original disk rows and record their locators."""
import argparse,csv,hashlib,sys
from pathlib import Path
import numpy as np
from build import S,rows
from itertools import groupby
sys.path.insert(0,str(S/'pr_composite'))
from collect_released import site_tracks
import read_disc
def native_map(primary):
    source={r['source_path']:{'url':r['source_url'],'sha256':r['source_sha256']} for r in rows(S/'pr_composite/source_tracks.csv')}
    for rel,desc in source.items():
        if hashlib.sha256((primary/rel).read_bytes()).hexdigest()!=desc['sha256']:raise ValueError('Source hash differs: '+rel)
    fields='site quantity segment first_index length source_path first_line splice hole core section'.split()
    with (S/'pr_composite/line_map.csv').open('w') as f:
        writer=csv.DictWriter(f,fields,lineterminator='\n');writer.writeheader()
        for site in range(844,855):
            original,*_=site_tracks(site,primary,read_disc,source)
            for key,records in original.items():
                runs=[];old=None
                for r in records:
                    if old is None or old[0]!=r[0] or r[2]<old[2] or r[2]-old[2]>.30:runs.append([])
                    runs[-1].append(r);old=r
                with np.load(S/f'prcache/{site}_{key}.npz') as cache:
                    assert len(runs)==len(cache)
                    for n,block in enumerate(runs):
                        assert np.array_equal(cache[f'r{n}'],np.asarray([a[2:] for a in block]))
                        for _,items in groupby(enumerate(block),key=lambda pair:pair[1][1]-pair[0]):
                            items=list(items);i,first=items[0];(splice,path,hole,core,section),line=first[:2]
                            writer.writerow(dict(site=site,quantity=key,segment=f'r{n}',first_index=i+1,length=len(items),source_path=path,first_line=line,splice=splice+1,hole=hole,core=core,section=section))
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('primary',type=Path,help='released media directory containing SITE_844, etc.');native_map(p.parse_args().primary)
