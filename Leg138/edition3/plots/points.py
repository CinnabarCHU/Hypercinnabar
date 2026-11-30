"""Export the drawing inputs in reading order, with explicit source locators and roles."""
import csv,gzip,io,json,math
from collections import Counter
import numpy as np
from build import ROOT,S,rows,group,readjson,gaussian
from render_sr import pairs,GEO
from farrell_special import PANELS
FIELDS='doc_id pdf_page figure panel series sample source_path source_row x x_unit y y_unit variable value unit status'.split()
UNIT={'caco3_pct':'wt %','opal_pct':'wt %','terrigenous_pct':'wt %','toc_pct':'wt %','d13c':'‰ PDB','d18o':'‰ PDB','d13c_adjusted':'‰ PDB','d18o_adjusted':'‰ PDB','opal_mar':'g/(cm² kyr)','terrigenous_mar':'g/(cm² kyr)','caco3_mar':'g/(cm² kyr)','lsr_cm_kyr':'cm/kyr','dbd_g_cm3':'g/cm³','dbd':'g/cm³','uk37':'dimensionless'}
def build():
    manifest=rows(ROOT/'manifest.csv');meta={r['figure']:r for r in manifest};counts=Counter()
    with (ROOT/'points.csv.gz').open('wb') as raw,gzip.GzipFile(filename='',fileobj=raw,mode='wb',mtime=0,compresslevel=6) as zipped,io.TextIOWrapper(zipped,encoding='utf-8',newline='') as f:
        w=csv.writer(f,lineterminator='\n');w.writerow(FIELDS)
        def add(item,panel,series,sample,source,line,x,xu,y,yu,var,v,u,role,page=None):
            doc=meta[item]['doc_id'];p=str(page or meta[item]['pdf_page'])
            w.writerow([doc,p,item,panel,series,sample,source,line,x,xu,y,yu,var,v,u,role]);counts[(item,p,role)]+=1
        ilayout={r['item_id']:{p['field']:p for p in r['panels']} for r in readjson(S/'ir/plot_layout.json')}
        for r in rows(S/'ir/points.csv.gz'):
            item=r['item_id'];var=r['field'];v=r['chem_value_literal'];unit=ilayout[item][var]['unit']
            if r['status']!='plotted_numeric':continue
            add(item,r['panel'],r['plot_hole'],r['sample_prefix'],r['chem_file'],r['chem_line'],v,unit,r['plot_depth_literal'],'m bsf',var,v,unit,'plotted_numeric')
        for r in rows(S/'carbon/points.csv.gz'):
            if r['selection'] not in ('plotted','outside_printed_axis'):continue
            v=r['value'];var=r['field'];add(r['item_id'],var,r['hole'],r['sample'],r['table_path'],r['source_line'],v,'wt %',r['depth_mbsf'],'m bsf',var,v,'wt %',r['selection'])
        import render_depth
        bytable=group(rows(S/'depth/intervals.csv'),'table_id')
        for a in readjson(S/'depth/layout.json'):
            vals=bytable[a['table_id']];byseq={int(r['interval']):r for r in vals};yu='Ma' if a['axis']=='age' else 'm cd'
            for v,top,base,n in render_depth.series(a,vals):
                if v is None:continue
                r=byseq[int(n)]
                for y,which in [(top,'top'),(base,'base')]:
                    add(a['item_id'],a['axis'],r['site'],'',r['native_source'],r['rate_line'],v,'m/Myr',y,yu,'sedimentation_rate',v,'m/Myr','interval_'+which)
        for a in rows(S/'pr/pr_panel_axes.csv'):
            vname=a['quantity'];item='PR.F'+a['pr_figure']
            if a['interval_layer']=='individual_series_only':
                if vname!='organic_carbon_mar':continue
                for r in rows(S/'pr/pr_printed_marks.csv'):
                    if r['site']==a['site']:
                        add(item,vname,a['site'],'','plots/source/pr/pr_printed_marks.csv',r['mark'],r['age_Ma'],'Ma',r['value'],r['unit'],vname,r['value'],r['unit'],'read_from_printed_mark')
                continue
            for r in rows(S/'pr/ir_mean_intervals.csv'):
                if r['site']==a['site'] and r[vname]:
                    source=f"VOLUME/DATA/TABLES/CHAP_{int(r['site'])-835}/TABLE.{r['ir_table']}"
                    for key in ('young_Ma','old_Ma'):add(item,vname,a['site'],'',source,r['values_source_line'],r[key],'Ma',r[vname],a['unit'],vname,r[vname],a['unit'],'ir_comparison_interval_'+key)
        for a in readjson(S/'thermal/axes.json'):
            for r in rows(S/'thermal/thermal_conductivity.csv'):
                if r['site']!=str(a['site']):continue
                v=r['thermal_conductivity'];add(a['figure'],'thermal conductivity',r['reported_hole'],r['sample_label'],r['source_path'],r['source_line'],v,'W/(m·K)',r['depth_mbsf'],'m bsf','thermal_conductivity',v,'W/(m·K)','published_table_value')
        data=json.loads(gzip.decompress((S/'sr/data.json.gz').read_bytes()))
        def srseries(item,ds,xf,yf,site=None,lo=-1e9,hi=1e9,role='published_series_input'):
            for x,y,i in pairs(data,ds,xf,yf,site).T:
                if not lo<=x<=hi:continue
                r=data[ds][int(i)-1][1];hole=r.get('hole',str(site or ''));unit=UNIT.get(yf,'ordinal category')
                add(item,yf,hole,r.get('sample',''),ds,int(i),f'{x:g}','Ma' if xf=='age_ma' else 'm rmcd',f'{y:g}',unit,yf,f'{y:g}',unit,role)
        for f in (1,2,5,6):
            depth=f<=2;isotope='d18o' if f in (1,5) else 'd13c'
            srseries('SR.C15.FIGURE'+str(f),'SR.C15.TABLE3' if depth else 'SR.C15.TABLE5','depth_rmcd' if depth else 'age_ma',isotope+'_adjusted' if depth else isotope,lo=60 if depth else 1,hi=np.nextafter(260 if depth else 7,-np.inf))
        for i in range(5,15):
            g=GEO[str(i)];srseries('SR.C35.FIGURE'+str(i),g['dataset'],'age_ma',g['field'],lo=0,hi=13)
        srseries('SR.C35.FIGURE2','SR.C35.APPENDIXB','age_ma','opal_pct',847,0,3)
        for site in GEO['15']['sites']:
            for v in ('caco3_pct','caco3_mar'):srseries('SR.C35.FIGURE15','SR.C35.APPENDIXA','age_ma',v,site,0,16,'smoothing_input')
        for site in (846,850):
            srseries('SR.C35.FIGURE26','SR.C35.APPENDIXB','age_ma','opal_mar',site,0,12,'smoothing_input')
            for v,appendix,*_ in PANELS:srseries('SR.C35.FIGURE27','SR.C35.APPENDIX'+appendix,'age_ma',v,site,0,12,'smoothing_input')
        for r in rows(S/'sr/sr06_data.csv'):
            if r['panel_in_print']=='1' and r['within_printed_age_range']=='1' and r['rate_m_per_myr']:
                v=r['rate_m_per_myr'];add('SR.C06.FIGURE11',r['site'],r['site'],'','SR.C06.TABLE'+r['source_table'],r['row'],r['age_ma'],'Ma',v,'m/Myr','sedimentation_rate',v,'m/Myr','published_table_value')
        for r in rows(S/'sr/c27_t1.csv'):
            for var in ('toc_pct','caco3_pct','dbd','uk37'):
                if v:=r[var]:add('SR.C27.FIGURE3',var,'846',r['sample'],'plots/source/sr/c27_t1.csv',r['page']+'/'+r['printed_row'],v,UNIT[var],r['rmcd'],'m rmcd',var,v,UNIT[var],'printed_table_transcription')
        import isotopes
        for f,fmeta in isotopes.SPECS.items():
            var=fmeta['field']
            for i,r,x,y,v in isotopes.values(f):
                role='display_offset_minus_1.5' if y!=v else 'published_table_value'
                add('SR.C39.FIGURE'+str(f),str(i+1),r['site_codes'],r['sample'],'SR.C39.TABLE2.CORRECTED',r['source_ordinal'],x,'Ma',f'{y:.6g}','‰ PDB',var,v,'‰ PDB',role)
        for r in rows(S/'sr39f2/figure2-points.csv.gz'):
            if r['selection']=='legend_series':
                add('SR.C39.FIGURE2','main',r['site_codes'],r['sample'],'SR.C39.TABLE2.CORRECTED',r['source_ordinal'],r['age_ma'],'Ma',r['d13c'],'‰ PDB','d13c',r['d13c'],'‰ PDB','published_table_value' if r['inside_print_axes']=='1' else 'outside_print_axes')
        for a in readjson(S/'composite/regions.json'):
            for r in rows(S/'composite/series.csv.gz'):
                z=float(r['depth_mcd'])
                if a['depth_top_mcd']<=z<=a['depth_base_mcd']:
                    var=r['track'];u='g/cm³' if var=='grape' else '10^-5 SI';v=r['display_value']
                    add('IR11.F07',var,r['hole'],r['core']+'/'+r['section'],r['source_path'],r['native_line'],v,u,r['depth_mcd'],'m cd',var,v,u,'display_filtered',a['source_page'])
        locators={}
        for q in rows(S/'pr_composite/line_map.csv'):
            k=(q['site'],q['quantity'],q['segment']);start=int(q['first_index'])
            locators.setdefault(k,[]).append((start,start+int(q['length']),q))
        for p in rows(S/'pr_composite/panel_regions.csv'):
            key=p['panel'];site=p['site'];name=f'{site}_{key}.npz';lo,hi=map(float,(p['depth_top_m'],p['depth_bottom_m']))
            with np.load(S/'prcache'/name) as data:
                for segment,a in data.items():
                    if a[:,0].max()<lo or a[:,0].min()>hi:continue
                    v=[a[:,2]] if key=='grape' else [gaussian(a[:,1])*.63] if key=='susceptibility' else [gaussian(a[:,i]) for i in (1,2,3)]
                    locate={}
                    for start,end,q in locators[(site,key,segment)]:
                        for j in range(start-1,end-1):locate[j]=(q['source_path'],int(q['first_line'])+j-start+1,q['hole']+'/'+q['core']+'/'+q['section'])
                    for n,signal in enumerate(v):
                        label=('450–500 nm','650–700 nm','850–900 nm')[n] if key=='reflectance' else key
                        for ix in np.flatnonzero((a[:,0]>=lo)&(a[:,0]<=hi)):
                            value=f'{signal[ix]:.8g}';native,line,sample=locate[ix];add(p['figure'],key,label,sample,native,line,value,p['unit'],f'{a[ix,0]:.8g}','m cd',key,value,p['unit'],'released_smoothed' if key=='grape' else 'display_filtered',p['source_page'])
    with (ROOT/'checks/point_counts.csv').open('w') as out:
        w=csv.writer(out,lineterminator='\n');w.writerow(('figure','pdf_page','role','rows'));w.writerows((*k,v) for k,v in sorted(counts.items()))
if __name__=='__main__':build()
