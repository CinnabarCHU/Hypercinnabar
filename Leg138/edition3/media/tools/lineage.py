"""Describe published and tested relationships without merging rows or altering their values."""
import argparse
import gzip
import hashlib
from pathlib import Path
from build_media import HOME, readcsv, writecsv, copy_evidence


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--upstream',type=Path,required=True)
    a=ap.parse_args()
    reg=readcsv(HOME/'datasets.csv')
    lookup={r['member_path']:r for r in reg}
    edges=[]
    def edge(src,dst,kind,level,evidence,note):
        if not src or not dst:return
        edges.append(dict(input_dataset=src['dataset_id'],published_output=dst['dataset_id'],relationship=kind,assertion_scope=level,evidence=evidence,note=note))
    rr=HOME/'evidence/ship/replay'
    for x in readcsv(rr/'grape_replay.csv'):
        dest=lookup.get(x['reference_path'])
        if x['process']=='SPLICE':continue
        for p in x['input_path'].split(' + '):
            edge(lookup.get(p),dest,x['process'],x['status'],'media/evidence/ship/replay/grape_replay.csv',x['note'])
    for s in range(844,855):
        base=f'SITE_{s}/'
        m=lookup.get(base+f'GRAPE/GR{s}.MCD')
        edge(lookup.get(base+f'SPLICE.{s}'),m,'published hole-switch control for splice','row-level comparison','media/evidence/ship/replay/grape_source_lines.csv.gz','Left-closed/right-open intervals. Site 844 selected 157 further FIN rows outside the delivered MCD sequence.')
        for r in reg:
            p=r['member_path']
            if r['site']!=str(s):continue
            if r['family']=='grape_fin':
                edge(r,m,'FIN hole source for MCD splice','sample identity and original source row','media/evidence/ship/replay/grape_source_lines.csv.gz','See exact selected membership and depth/density comparison. Smoothed corrected FIN density is a separate field.')
            elif r['family']=='color_ten':
                dest=lookup.get(p.rsplit('.',1)[0]+'.FIN')
                edge(r,dest,'10 reported bands vs 3 reported bands','paired occurrence or binary exception','media/evidence/ship/replay/reflectance_ten_to_three.csv','Bands 1,5,9 compared. Source depth differences retained. Binary Site 844 B has separate field-level byte-map evidence.')
            elif r['family']=='spectra_511':
                hole=Path(p).name[3]
                for t in reg:
                    if t['family']=='color_ten' and t['site']==str(s) and Path(t['member_path']).name.startswith(f'COL{s}{hole}'):
                        edge(r,t,'calibrated pixels to ten 50-nm mean bands','candidate by file site and hole; occurrence tests summarized per site','media/evidence/ship/replay/reflectance_511_to_ten.csv','Original pixel header calibration. This file-level association does not assert every occurrence is present in both or equivalent.')
    for r in readcsv(HOME/'evidence/ship/edition2/water_distribution_differences.csv'):
        key=('water',r['chem_file'],r['table_file'])
        if key not in seen:
            seen.add(key)
            edge(lookup.get(r['chem_file']),lookup.get(r['table_file']),'different published representations of pore-water results','comparison only','media/evidence/ship/edition2/water_distribution_differences.csv','Original discrepant tokens and source line numbers retained, without an inferred correction.')
    known={x['dataset_id']:x for x in reg}
    edge(known['SR.C39.TABLE2.CD'],known['SR.C39.TABLE2.CORRECTED'],'publisher replacement','explicit publisher erratum','media/evidence/sr/errata.csv','Different released rows for same table. Both are directly readable. See publisher corrigendum for preferred version.')
    noaa={r['filename']:r for r in reg if r['family']=='NOAA'}
    for site in ['846','849']:
        for suffix in ['a','b']:
            edge(noaa[site+'_appendix_'+suffix+'.txt'],noaa[site+'_final_d18o_d13c.age'],'reported source-series association to author final product','readme attribution only','media/external/witnesses/NOAA/readme_mix1995.txt.gz','Individual observations, age control and the released age-based final series are independently accessible.')
    writecsv(HOME/'lineage.csv',edges)
    base=a.upstream/'sr/core/edition2'
    later={x['doi'].rsplit('.',1)[-1]:x for x in readcsv(HOME/'external/distributions.csv')}
    hist=[]
    for w in readcsv(base/'data/witnesses.csv'):
        n=w['PANGAEA_id'];path=base/w['compressed_file'];data=gzip.decompress(path.read_bytes())
        assert hashlib.sha256(data).hexdigest()==w['original_sha256']
        dest='media/evidence/sr/prior/'+path.name;copy_evidence(path,HOME.parent/dest)
        new=later.get(n,{})
        hist.append(dict(doi='10.1594/PANGAEA.'+n,prior_witness=dest,prior_sha256=w['original_sha256'],prior_source_url=w['url'],current_witness=new.get('witness',''),current_sha256=new.get('sha256',''),comparison=('same_bytes' if new['sha256']==w['original_sha256'] else 'independent_retrieval_bytes_differ') if new else 'supporting_comparison_outside_chapter_supplements',scope='Site 677 outside expedition; SR15 comparison only' if n in ['701308','701312'] else 'historical witness used in prior review'))
    writecsv(HOME/'external/prior_witness_versions.csv',hist)

seen=set()
if __name__=='__main__':main()
