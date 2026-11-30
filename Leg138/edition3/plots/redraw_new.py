"""Plot the T–depth profiles from the released IR tables, keeping source row order."""
import csv
import json
import math
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import AutoMinorLocator,FixedLocator,FuncFormatter
import numpy as np
from build import A,ROOT,S,rows,readjson
from registry import FIELDS
def thermal():
    table=rows(S/'thermal/thermal_conductivity.csv')
    records=[]
    for a in readjson(S/'thermal/axes.json'):
        frames=a['frames'];native=a['source_table']
        x0=min(r[0] for r in frames)-43;y0=min(r[1] for r in frames)-37
        x1=max(r[2] for r in frames)+9;y1=max(r[3] for r in frames)+8
        w=x1-x0;h=y1-y0
        fig=plt.figure(figsize=(w/72,h/72))
        for i,(hole,(l,t,r,b)) in enumerate(zip(a['holes'],frames)):
            subset=[v for v in table if v['site']==str(a['site']) and v['reported_hole']==hole]
            ax=fig.add_axes([(l-x0)/w,(y1-b)/h,(r-l)/w,(b-t)/h])
            vals=[(float(v['thermal_conductivity']),float(v['depth_mbsf'])) for v in subset if v['thermal_conductivity'] and v['depth_mbsf']]
            xx,yy=zip(*vals)
            ax.plot(xx,yy,color='.08',lw=.46 if a['site']!=854 else .95,marker='o' if a['markers'] else None,ms=2.05 if a['site']!=854 else 3,markeredgewidth=0)
            xm,xM,dx=a['x'];ym,dy=a['y'];ax.set_xlim(xm,xM);ax.set_ylim(ym,0)
            first=.6 if a['site']==854 else xm
            ax.xaxis.set_major_locator(FixedLocator(np.arange(first,xM+1e-6,dx)));ax.yaxis.set_major_locator(FixedLocator(np.arange(0,ym+.1,dy)))
            ax.xaxis.set_major_formatter(FuncFormatter(lambda x,_:f'{x:g}'))
            ax.xaxis.set_minor_locator(AutoMinorLocator(2));ax.yaxis.set_minor_locator(AutoMinorLocator(2))
            ax.tick_params(axis='both',which='major',length=2.8,width=.55,direction='in',top=True,bottom=True,right=True,labeltop=True,labelbottom=False,labelleft=i==0,labelsize=6.7,pad=1.4)
            ax.tick_params(axis='both',which='minor',length=1.4,width=.4,direction='in',top=True,right=True)
            if i==0:ax.set_ylabel('Depth (mbsf)',fontsize=7.5,labelpad=4)
            ax.set_title('Thermal conductivity (W/(m·K))',fontsize=7.4,pad=13)
        name=a['figure']+'.pdf'
        fig.savefig(A/name,metadata={'CreationDate':None,'Title':a['figure']});plt.close(fig)
        omitted=' The right-hand lithologic / physical-property unit strips are omitted.' if a['units_omitted'] else ''
        records.append(dict(doc_id=a['doc_id'],pdf_page=a['pdf_page'],kind='figure',number=a['number'],figure=a['figure'],asset='plots/assets/'+name,scope='All tabulated conductivity records for '+', '.join(a['holes'])+' vs. reported depth below seafloor. Published row order.'+omitted,method='partial_data_redraw' if a['units_omitted'] else 'data_redraw',style='Monochrome, depth downward, original frame aspect and top ticks. Source gray tones retained as black lines.'+' Published point markers.' if a['markers'] else 'Monochrome thin continuous line; original frame aspect and top ticks.',source_data='plots/source/thermal/thermal_conductivity.csv',bbox=','.join(map(str,a['bbox'])),points='plots/points.csv.gz'))
    with (ROOT/'additions/thermal.csv').open('w') as f:
        w=csv.DictWriter(f,FIELDS,lineterminator='\n');w.writeheader();w.writerows(records)
def build():
    plt.rcParams.update({'font.family':'Liberation Sans','axes.linewidth':.55,'pdf.fonttype':42,'path.simplify':False})
    thermal()
if __name__=='__main__':build()
