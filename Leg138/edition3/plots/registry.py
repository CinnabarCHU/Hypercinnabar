"""Index each physical leaf of the numerical figure edition."""
import csv,json,re
from pathlib import Path
from build import A,ROOT,S,rows
FIELDS='doc_id pdf_page kind number figure asset scope method style source_data bbox points'.split()
def build():
    selected=[r for r in rows(S/'inventory.csv') if r['status']=='data_code_redraw']
    indexes={name:{r['item_id']:r for r in rows(S/name/'manifest.csv')} for name in ('ir','carbon','depth','sr','composite')}
    sr_inputs={'SR.C06.FIGURE11':'source/sr/sr06_data.csv','SR.C27.FIGURE3':'source/sr/c27_t1.csv'}
    records=[]
    for r in selected:
        item=r['item_id'];n=int(re.search(r'F(?:IGURE)?0*(\d+)$',item)[1]);doc=r['doc_id'].replace('.C','')
        for p in map(int,r['source_pdf_pages'].split('|')):
            method='data_redraw';scope=r['qualification'];asset=item+'.pdf'
            if item=='IR11.F07':
                asset=f'IR11_F07_p{p}.pdf';data='source/composite/series.csv.gz';method='partial_data_redraw';scope='GRAPE and magnetic susceptibility only. Density differs systematically from the published trace. Optical, lithologic and interpretation columns omitted. Gaussian kernel is an editorial estimate.'
            elif doc=='PR':
                method='partial_data_redraw'
                if 'property_panels' in r['redraw_extent']:
                    asset=f'PR_F{n}_p{p}.pdf';data='source/prcache';scope='Three property tracks only: GRAPE, magnetic susceptibility and three reflectance bands. Laterally adjacent interpretive columns omitted. See scan_trace_checks.csv for track-specific discrepancies.'
                else:
                    site=r['site'];asset=f'Site{site}_intervals.pdf';data='source/pr/ir_mean_intervals.csv';scope='IR interval means in PR frames. Individually resolved PR marks use their graphic witness where available. The PR underlying discrete samples and exact data version remain incomplete.'
            elif item in sr_inputs:
                data=sr_inputs[item];asset=f"{doc}_Figure{n}.pdf"
            elif item in indexes['sr']:data='source/sr/data.json.gz'
            else:
                family=next(k for k in ('ir','carbon','depth') if item in indexes[k]);data=f"source/{family}/"+('intervals.csv' if family=='depth' else 'points.csv.gz')
            if not (A/asset).is_file():raise FileNotFoundError(asset)
            records.append(dict(doc_id=doc,pdf_page=p,kind='figure',number=n,figure=item,asset='plots/assets/'+asset,scope=scope,method=method,style='Monochrome print reference; vector axes and character or line encodings. See field-specific source layout.',source_data='plots/'+data,bbox='',points='plots/points.csv.gz'))
    for sidecar in sorted((ROOT/'additions').glob('*.csv')):
        records.extend(rows(sidecar))
    records.sort(key=lambda x:(x['doc_id'],int(x['pdf_page']),int(x['number'])))
    with (ROOT/'manifest.csv').open('w') as f:
        w=csv.DictWriter(f,FIELDS,lineterminator='\n');w.writeheader();w.writerows(records)
if __name__=='__main__':build()
