"""Verify every stream shape and source locator. Optionally check original archive bytes, all spectral values and complete workflow replays."""
import argparse
import csv
import gzip
import hashlib
import io
import json
import zipfile
from collections import Counter
from pathlib import Path

from build_media import HOME, readcsv


def digest(b):return hashlib.sha256(b).hexdigest()


def assert_equal(actual,expected,context):
    if actual!=expected:raise ValueError((context,actual,expected))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archives',type=Path)
    parser.add_argument('--disc',type=Path)
    parser.add_argument('--replays',type=Path,help='Contains fresh fortran_replay, optics_replay and splice_replay')
    parser.add_argument('--output',type=Path)
    args=parser.parse_args()
    ds=readcsv(HOME/'datasets.csv');ms=readcsv(HOME/'members.csv');root=HOME.parent
    by_id={r['dataset_id']:r for r in ds};assert_equal(len(by_id),len(ds),'unique dataset IDs')
    member_digests={(m['series'],m['member_path'],m['source_sha256']) for m in ms}
    nrows=nSpectra=checked_pixels=0;families=Counter();stream_rows=Counter()
    for d in ds:
        key=(d['series'],d['member_path'],d['source_sha256'])
        if key not in member_digests:raise ValueError(('unlinked dataset',key))
        path=root/d['data_path'];header=json.loads((root/d['header']).read_text())['fields']
        actual=0
        opt=(args.disc/d['member_path']).read_bytes().splitlines() if args.disc and d['family']=='spectra_511' else None
        with gzip.open(path,'rt',encoding='utf8',newline='') as handle:
            table=csv.reader(handle,delimiter='\t');assert_equal(next(table),header,str(path))
            for row in table:
                actual+=1
                if len(row)!=len(header):raise ValueError((path,actual,'unexpected field count'))
                if opt is not None:
                    n=int(row[0]);line=opt[n-1];payload=line[45:45+6*511]
                    # Decode independently with whitespace tokenization, falling back to the declared six-byte width for adjacent values.
                    values=payload.decode('ascii').split()
                    if len(values)!=511:values=[payload[i:i+6].strip().decode('ascii') for i in range(0,len(payload),6)]
                    if values!=row[-511:]:raise ValueError((path,n,'published pixel array differs'))
                    checked_pixels+=len(values)
        assert_equal(actual,int(d['rows']),str(path));nrows+=actual;stream_rows[d['family']]+=actual;families[d['family']]+=1
        if opt is not None:nSpectra+=1
    for name,firsts in [('SHIP.SITE_846.GRAPE.GR846B.DAT',['1.274','1.287','1.307']),('SHIP.SITE_846.GRAPE.GR846B.FIN',['1.311'])]:
        with gzip.open(root/by_id[name]['data_path'],'rt') as f:
            rr=csv.DictReader(f,delimiter='\t')
            assert_equal([next(rr)['density_g_cm3'] for _ in firsts],firsts,name)
    with gzip.open(root/by_id['IR11.T10.companion']['data_path'],'rt') as f:
        first=next(csv.DictReader(f,delimiter='\t'))
        assert_equal((first['reported_hole'],first['sample_label'],first['organic_c_pct']),('846B','1H-1 104-106','1.58'),'organic carbon table test')
    assert_equal([by_id[k]['rows'] for k in ('SR.C39.TABLE2.CD','SR.C39.TABLE2.CORRECTED')],['197','2472'],'separate publisher versions')
    if args.disc:assert_equal((nSpectra,checked_pixels),(3803,63810103),'all original optical values')
    archives={};n_raw=0;n_local=0
    if args.archives:
        for group,filename in [('disc','ODP138_Sources_Shipboard_CD.zip'),('ir','ODP138_Sources_SP_PR_IR.zip'),('sr','ODP138_Sources_SR.zip')]:
            archives[group]=zipfile.ZipFile(args.archives/filename)
    for m in ms:
        path=m['member_path'];scope=m['kind'];h=m['source_sha256']
        if m['local_evidence']:
            local=root/m['local_evidence'];b=local.read_bytes()
            if local.suffix=='.gz':b=gzip.decompress(b)
            assert_equal((digest(b),len(b)),(h,int(m['bytes'])),str(local));n_local+=1
        if archives and scope not in ('independent_repository_distribution','noaa_mix_2000_041'):
            group='ir' if m['series']=='IR' and path.startswith('VOLUME/') else 'disc' if m['series']=='IR' else 'sr'
            b=archives[group].read('Leg138/'+group+'/primary/'+path)
            assert_equal((digest(b),len(b)),(h,int(m['bytes'])),path);n_raw+=1
    for archive in archives.values():archive.close()
    replay={}
    if args.replays:
        prior=HOME/'evidence/ship/replay'
        for name in ['fortran_replay','optics_replay','splice_replay']:
            for fresh in (args.replays/name).rglob('*'):
                if fresh.is_dir():continue
                rel=fresh.relative_to(args.replays/name)
                def read(p):return gzip.decompress(p.read_bytes()) if p.suffix=='.gz' else p.read_bytes()
                new=read(fresh);expected=read(prior/rel)
                assert_equal(digest(new),digest(expected),str(rel))
                replay[str(rel)]=digest(new)
        if not all(k in replay for k in ['grape_replay.csv','reflectance_511_to_ten.csv','splice_membership.csv']):raise ValueError('Missing replay outputs')
    report=dict(streams=len(ds),rows=nrows,unique_members=len(member_digests),source_members_checked_against_archive_bytes=n_raw,local_source_witnesses_checked=n_local,complete_original_spectra_checked=nSpectra,pixel_values_compared_to_original=checked_pixels,stream_count_by_family=dict(families),rows_by_family=dict(stream_rows),replay_output_match=sorted(replay),replay_content_sha256=replay)
    print(json.dumps(report,indent=2,ensure_ascii=False))
    if args.output:args.output.write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n')
if __name__=='__main__':main()
