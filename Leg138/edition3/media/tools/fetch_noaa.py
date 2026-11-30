"""Retrieve the ten NOAA Mix (2000-041) tables with accompanying notes. Keep separate editions and depth scales."""
import argparse
import hashlib
import re
from pathlib import Path

from build_media import HEAD, HOME, output, readcsv, record, register_schema, writecsv
from fetch_external import compress, fetch

BASE='https://www.ncei.noaa.gov/pub/data/paleo/paleocean/by_contributor/mix1995/'
EXT='noaa_mix_2000_041'
FILES={
    '846_appendix_a.txt':('846','SR43',3,'reported individual species/lab isotope observations with shipboard depth scales'),
    '846_appendix_b.txt':('846','SR43',1,'depositional age model and sedimentation rate'),
    '846_final_d18o_d13c.age':('846','SR43',1,'published final isotope series on the author age and revised composite depth scales'),
    '849_appendix_a.txt':('849','SR17',2,'reported individual species isotope observations with shipboard depth scales'),
    '849_appendix_b.txt':('849','SR17',2,'age model for the revised composite depth scale'),
    '849_appendix_c.txt':('849','SR17',2,'smoothed and interpolated stable-isotope series'),
    '849_appendix_d.txt':('677','SR17',2,'comparison site 677 age model; outside Leg 138'),
    '849_appendix_e.txt':('607','SR17',2,'comparison site 607 age model; outside Leg 138'),
    '849_appendix_f.txt':('704','SR17',2,'comparison site 704 age model; outside Leg 138'),
    '849_final_d18o_d13c.age':('849','SR17',1,'published final isotope series on the author age and revised composite depth scales'),
    'readme_mix1995.txt':('','',0,'author readme; dataset contribution 2000-041. Papers SR17 and SR43.')
}


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--cache',type=Path,required=True);a=ap.parse_args()
    index=fetch(BASE,a.cache/'index.html').decode('utf-8')
    listed=set(re.findall('href="([^"/]+(?:txt|age))"',index,re.I))
    if listed!=set(FILES):raise ValueError('Distribution membership changed: '+repr(listed^set(FILES)))
    registry=[];members=[];datasets=[]
    for name,(site,doc,skip,role) in FILES.items():
        src=fetch(BASE+name,a.cache/name);h=hashlib.sha256(src).hexdigest()
        witness='media/external/witnesses/NOAA/'+name+'.gz';compress(src,HOME.parent/witness)
        r=dict(dataset_id='',source_file=name,source_url=BASE+name,sha256=h,source_bytes=len(src),
               witness=witness,site=site,doc_id=doc or 'SR17|SR43',role=role,rows='')
        path='NOAA/'+name
        members.append(dict(series='SR',member_path=path,source_url=BASE+name,source_sha256=h,bytes=len(src),kind=EXT,local_evidence=witness,site=site,doc_id=doc or 'SR17|SR43'))
        if skip:
            lines=src.decode('ascii').splitlines();header_idx=1 if name.startswith('849_appendix') else 0
            fields=lines[header_idx].split()
            if name=='846_appendix_a.txt':fields[3]='Depth_cm'
            row=record('REPO.'+doc+'.NOAA.'+name,'SR',doc,site,path,BASE+name,h,'external',EXT,'NOAA',role+'. Cite original paper plus Mix, 2000, contribution 2000-041.')
            _,_,cols=output(row,['source_line',*fields],([n+1,*s.split()] for n,s in enumerate(lines[skip:],start=skip) if s.strip()))
            register_schema(row,cols);datasets.append(row);r.update(rows=row['rows'],dataset_id=row['dataset_id'])
        registry.append(r)
    writecsv(HOME/'external/noaa.csv',registry)
    for name,data,fields in [('datasets',datasets,HEAD),('members',members,None)]:
        writecsv(HOME/(name+'.csv'),[r for r in readcsv(HOME/(name+'.csv')) if r['kind']!=EXT]+data,fields)


if __name__=='__main__':main()
