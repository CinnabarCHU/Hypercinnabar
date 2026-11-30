"""Read the original released splice controls and data rows; AGPL-3.0, from Hypercinnabar Leg138."""
from bisect import bisect_right
from collections import defaultdict
import numpy as np

def site_tracks(site,primary,api,manifest):
    root=primary/f'SITE_{site}';cut=root/f'SPLICE.{site}'
    pairs=[line.split() for line in cut.read_text().splitlines() if line.strip()]
    depths=np.array([float(z[0]) for z in pairs]);holes=[chr(64+int(z[1])) for z in pairs]
    if len(pairs)<2 or np.any(np.diff(depths)<0):raise ValueError(cut)
    starts=depths.tolist();series=defaultdict(list);sources=[]
    def reader(path):
        rel=path.relative_to(primary).as_posix();return rel,api.layout(rel),api.data_rows(path,rel)
    def emitted(rel,quantity,stage,valfields,unit,formula,used,total):
        m=manifest[rel]
        sources.append(dict(site=site,quantity=quantity,source_path=rel,source_url=m['url'],source_sha256=m['sha256'],source_stage=stage,
                       native_depth_field='mcd' if quantity!='splice_controls' else 'mcd_start',native_value_field=valfields,
                       source_unit=unit,conversion_to_print_axis=formula,readable_rows=total,selected_rows=used))
    ctl=cut.relative_to(primary).as_posix()
    emitted(ctl,'splice_controls','published hole-switch controls','hole_number','mcd | A=1, B=2, ...','[start,next_start)',len(pairs),len(pairs))
    for quantity,folder,pattern in [('grape','GRAPE',f'GR{site}.MCD'),('susceptibility','SUS','SUS*.FIN'),('reflectance','COLOR','COL*.FIN')]:
        direct=quantity=='grape' or (site==847 and quantity=='susceptibility')
        if site==847 and quantity=='susceptibility':pattern='SUS847.MCD'
        for path in sorted((root/folder).glob(pattern)):
            rel,fields,stream=reader(path); idx={s:i for i,s in enumerate(fields)}
            if api.classification(rel)[0]=='color_binary':
                emitted(rel,'reflectance','parallel binary witness; ASCII counterparts selected','see binary_color844.csv.gz','% reflectance','not duplicated in trace',0,0);continue
            quantity_fields={'grape':['density_g_cm3','smoothed_density_g_cm3'],'susceptibility':['susceptibility_instrument_units'],
                             'reflectance':['blue_450_500_pct','red_650_700_pct','infrared_850_900_pct']}[quantity]
            selected=total=0
            for line,status,raw in stream:
                if status!='data':continue
                total+=1;dep=float(raw[idx['mcd']]);hole=raw[idx['hole']]
                interval=bisect_right(starts,dep)-1
                if not direct and not(0<=interval<len(starts)-1 and hole==holes[interval]):continue
                core=raw[idx['core']];sect=raw[idx['section']]
                if not direct and site==844 and hole=='B' and 18.3<=dep<21.5 and core.lstrip('0')=='4':continue
                vals=[float(raw[idx[k]]) for k in quantity_fields]
                if not np.all(np.isfinite(vals)) or not np.isfinite(dep):raise ValueError((rel,line))
                # The render breaks at every section, source, hole switch, decreasing depth or large gap.
                segment=(interval,rel,hole,core,sect)
                series[quantity].append((segment,line,dep,*vals));selected+=1
            unit={'grape':'g/cm3','susceptibility':'instrument units','reflectance':'reflectance percent'}[quantity]
            conversion={'grape':'use released, uncorrected smoothed density; no additional smoothing',
                      'susceptibility':'multiply by 0.63 for the 10^-5 SI axis; IR2 PDF 20, print p32',
                      'reflectance':'three FIN fields in percent; disk README lines 163–175'}[quantity]
            stage='released composite MCD series' if direct else 'released hole FIN, independently selected with published switch controls'
            emitted(rel,quantity,stage,'|'.join(quantity_fields),unit,conversion,selected,total)
    stats=[]
    for quantity,rr in series.items():
        rr.sort(key=lambda x:(x[0][0],x[0][1],x[1]))
        dd=np.array([r[2] for r in rr]);stats.append(dict(site=site,quantity=quantity,rows=len(rr),min_mcd=round(np.min(dd),3),max_mcd=round(np.max(dd),3),
                produced_quantity='released composite smooth' if quantity=='grape' else 'published raw-unit composite × 0.63' if quantity=='susceptibility' and site==847 else 'independent FIN splice',
                figure_filter_verified='no'))
    return series,sources,stats

