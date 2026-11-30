"""Bulk isotope Figures 3 and 4 from corrected SR chapter 39 Table 2."""
import csv,gzip
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from build import A,ROOT,S,readjson
from registry import FIELDS
DATA=S/'sr39f2/table2-corrected.tsv.gz'
with gzip.open(DATA,'rt') as f: DATA_ROWS=list(csv.DictReader(f,delimiter='\t'))
MARKERS={'844':'^','845':'o','846':'D','847':'+','848':'.','849':'x','850':(4,2,45),'851':(4,2,0),'852':(6,2,25),'853':'1','854':'h'}
SPECS={3:{'page':5,'bbox':[84,43,477,613],'frames':[[118.5,49.8,467,223],[117,257,466.1,388],[118.0,425,467,555.7]],'ages':[(0,4),(4,8),(8,12)],'ylims':[(-2,2),(-1,2),(-.5,2.5)],'field':'d13c','label':'δ¹³C'},
4:{'page':7,'bbox':[19,40,525,475],'frames':[[55.7,48.5,520,399]],'ages':[(0,17)],'ylims':[(2,-2)],'field':'d18o','label':'bulk δ¹⁸O'}}
def values(f):
    a=SPECS[f]
    for r in DATA_ROWS:
        x=float(r['age_ma']);v=float(r[a['field']]);hole=r['sample'].split('-')[0]
        if f==4 and (r['site_codes']=='848' or (r['site_codes']=='845' and not -2<=v<=2)):continue
        y=(v-1.5) if f==3 and hole=='848D' else v
        for i,(lo,hi) in enumerate(a['ages']):
            if lo<=x<=hi:yield i,r,x,y,v
def render():
    plt.rcParams.update({'font.family':'DejaVu Sans','pdf.fonttype':42,'axes.linewidth':.52,'path.simplify':False})
    reg=[]
    for f,a in SPECS.items():
        x0,y0,x1,y1=a['bbox'];w=x1-x0;h=y1-y0;records=list(values(f))
        fig=plt.figure(figsize=(w/72,h/72))
        sites=[s for s in MARKERS if f==3 or s!='848']
        for i,((l,t,r,b),(lo,hi),yr) in enumerate(zip(a['frames'],a['ages'],a['ylims'])):
            ax=fig.add_axes([(l-x0)/w,(y1-b)/h,(r-l)/w,(b-t)/h])
            for site in sites:
                # 848C and 848D have different display offsets and are separate series.
                part=[v for v in records if v[0]==i and v[1]['site_codes']==site]
                for holekey in ('848C','848D') if site=='848' else (None,):
                    ps=sorted((v for v in part if holekey is None or v[1]['sample'].startswith(holekey)),key=lambda q:q[2])
                    ax.plot([v[2] for v in ps],[v[3] for v in ps],lw=.36,ls='-' if site in ('848','854') else (0,(1.2,1.6)),color='.12',marker=MARKERS[site],ms=1.75,mfc='none',mew=.43)
            ax.set(xlim=(lo,hi),ylim=yr,ylabel=a['label'])
            ys=np.arange(min(yr),max(yr)+.01,.5);ax.set_yticks(ys,labels=[f'{y:.1f}' for y in ys])
            ticks=np.arange(lo,hi+1e-6,.5 if f==3 else 2);ax.set_xticks(ticks,labels=[f'{v:.1f}' if f==3 else f'{v:g}' for v in ticks])
            ax.tick_params(direction='in',labelsize=6.5,length=2.4,pad=2);ax.yaxis.label.set_size(7.3);ax.spines[['right','top']].set_visible(False)
            if i==len(a['frames'])-1:ax.set_xlabel('Age (Ma)',size=7.4,labelpad=3)
            if f==3 and i==0:ax.text(2.52,-1.11,'ODP 848 − 1.5',fontsize=6.6)
        for k,site in enumerate(sites):
            if f==3:
                order=['844','845','846','847','848','849','850','851','852','853','854'];k=order.index(site);col=k%5;rr=k//5
                if site=='854':col,rr=5,.35
                x,y=128+58*col,591+12*rr
            else:
                col,rr=(k,0) if k<4 else (k-4,1);x,y=116+58.7*col,455+11.6*rr
            xx=(x-x0)/w;yy=(y1-y)/h
            fig.add_artist(Line2D([xx],[yy],transform=fig.transFigure,ls='',color='.14',marker=MARKERS[site],ms=3.6,mfc='none',mew=.5))
            fig.text(xx+5.3/w,yy,'ODP '+site,fontsize=6.5,va='center')
        name=f'SR39_Figure{f}.pdf';fig.savefig(A/name,metadata={'CreationDate':None,'Title':f'SR chapter 39, figure {f}'});plt.close(fig)
        scope=('All eleven sites, three 4-Myr windows. Subtract 1.5‰ from Hole 848D for display only, as stated in the printed caption; connect rows within each series in age order.' if f==3 else 'Ten sites, Site 848 excluded per caption. Four off-scale metalliferous Site 845 values excluded; other points retain corrected table values, including replicate analyses.')
        reg.append(dict(doc_id='SR39',pdf_page=a['page'],kind='figure',number=f,figure=f'SR.C39.FIGURE{f}',asset='plots/assets/'+name,scope=scope,method='data_redraw',style='Monochrome print geometry and legend layout. Point shapes and dash lengths are optical approximations.',source_data='plots/source/sr39f2/table2-corrected.tsv.gz',bbox=','.join(map(str,a['bbox'])),points='plots/points.csv.gz'))
    with (ROOT/'additions/sr39f34.csv').open('w') as out:
        w=csv.DictWriter(out,FIELDS,lineterminator='\n');w.writeheader();w.writerows(reg)
if __name__=='__main__':render()
