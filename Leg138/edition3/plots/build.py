"""Rebuild the scientific panels from deposited numerical records without original PDFs."""
from collections import defaultdict
import argparse,csv,gzip,io,json,sys,subprocess
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT=Path(__file__).resolve().parent
S=ROOT/'source'
A=ROOT/'assets'
sys.path.insert(0,str(S))
def rows(path):
    opener=gzip.open if path.suffix=='.gz' else open
    with opener(path,'rt',newline='') as stream:return list(csv.DictReader(stream))
def group(records,key):
    result=defaultdict(list)
    for row in records:result[row[key]].append(row)
    return result
def readjson(path):return json.loads(path.read_text())
def published_ir():
    import render_ir,render_carbon,render_depth
    for family,fn in [('ir',render_ir.draw),('carbon',render_carbon.plot)]:
        by=group(rows(S/family/'points.csv.gz'),'item_id')
        for spec in readjson(S/family/'plot_layout.json'):
            item=spec['item_id']
            fn(A/(item+'.pdf'),spec,by[item])
    by=group(rows(S/'depth/intervals.csv'),'table_id')
    for spec in readjson(S/'depth/layout.json'):
        parts=render_depth.series(spec,by[spec['table_id']])
        render_depth.render(spec,parts,A/(spec['item_id']+'.pdf'))
def published_sr():
    import render_sr as mod,render_sr06,render_sr27
    data=json.loads(gzip.decompress((S/'sr/data.json.gz').read_bytes()))
    for f in mod.ISO_PAGES:mod.isotope_figure(data,f)
    for f in range(5,15):mod.stacked(data,f)
    mod.farrell15(data)
    mod.farrell_special.draw(data,mod.pairs,mod.caption,mod.save)
    render_sr06.redraw(A)
    render_sr27.redraw(A/'SR27_Figure3.pdf')
def published_pr():
    import render_pr
    p=group(rows(S/'pr/pr_panel_axes.csv'),'site');iv=group(rows(S/'pr/ir_mean_intervals.csv'),'site')
    mk=group(rows(S/'pr/pr_printed_marks.csv'),'site')
    for site,a in p.items():render_pr.make_figure(int(site),a,iv[site],mk[site],readjson(S/'pr/captions.json')[site])
def gaussian(a):
    kernel=np.exp(-.5*((np.arange(20)-9.5)/4.)**2)
    return np.convolve(a,kernel,'full')[9:len(a)+9]/np.convolve(np.ones(len(a)),kernel,'full')[9:len(a)+9]
def tracks():
    """Display data-bearing tracks in their published order and physical aspect."""
    plt.rcParams.update({'font.family':'DejaVu Sans','axes.linewidth':.52,'pdf.fonttype':42})
    layout=group(rows(S/'pr_composite/panel_regions.csv'),'source_page')
    for pg,panels in layout.items():
        width=sum(float(p['x1_pt'])-float(p['x0_pt']) for p in panels)+44
        height=max(float(p['y1_pt'])-float(p['y0_pt']) for p in panels)+49
        fig=plt.figure(figsize=(width/72,height/72));left=34
        for i,p in enumerate(panels):
            key=p['panel']; site=p['site']
            span=float(p['x1_pt'])-float(p['x0_pt']);ax=fig.add_axes([left/width,10/height,span/width,(height-49)/height]);left+=span
            with np.load(S/f'prcache/{site}_{key}.npz') as data:
                for segment in data.values():
                    z=segment[:,0]; bounds=[float(p[k]) for k in ('depth_top_m','depth_bottom_m')]
                    if max(z)<bounds[0] or min(z)>bounds[1]:continue
                    series=[segment[:,2]] if key=='grape' else [gaussian(segment[:,1])*.63] if key=='susceptibility' else [gaussian(segment[:,col]) for col in (1,2,3)]
                    select=(z>=bounds[0]-.5)&(z<=bounds[1]+.5)
                    for n,values in enumerate(series):
                        style=[('-', .31,'.29'),((0,(2.3,1.5)),.33,'.14'),((0,(.48,1.35)),.40,'.10')][n] if key=='reflectance' else ('-',.37,'.12')
                        ax.plot(values[select],z[select],ls=style[0],lw=style[1],color=style[2],clip_on=True)
            ax.set_xlim(float(p['x_min']),float(p['x_max']));ax.set_ylim(float(p['depth_bottom_m']),float(p['depth_top_m']))
            ax.set_xticks([float(a) for a in p['x_ticks'].split('|') if a]);ax.xaxis.tick_top();ax.tick_params(axis='both',direction='in',labelsize=7,length=2,pad=2)
            ax.set_yticks(np.arange(float(p['first_numbered_depth_m']),float(p['last_numbered_depth_m'])+.01,10))
            if i:ax.tick_params(axis='y',labelleft=False)
            else:ax.set_ylabel('Composite depth (m)',size=8)
            ax.set_title({'grape':'GRAPE density','susceptibility':'Susceptibility','reflectance':'Reflectance'}[key]+'\n'+p['unit'],fontsize=7.7,pad=4)
        fig.savefig(A/('PR_F'+panels[0]['figure'].split('F')[-1]+'_p'+pg+'.pdf'),metadata={'CreationDate':None});plt.close(fig)
    old=group(rows(S/'composite/series.csv.gz'),'track')
    for spec in readjson(S/'composite/regions.json'):
        fig,axes=plt.subplots(1,2,figsize=(3.7,8),sharey=True);fig.subplots_adjust(left=.18,right=.98,top=.91,bottom=.05,wspace=.02)
        for ax,key,limits,unit in zip(axes,('grape','susceptibility'),spec['header_rate_bounds'][:2],('g/cm³','10⁻⁵ SI')):
            ax.set_xticks(spec['printed_numbered_x_ticks'][0 if key=='grape' else 1]);by=group(old[key],'segment');lo,hi=spec['depth_top_mcd'],spec['depth_base_mcd']
            for vals in by.values():
                a=np.array([(float(r['display_value']),float(r['depth_mcd'])) for r in vals if lo-.4<=float(r['depth_mcd'])<=hi+.4])
                if a.size:ax.plot(a[:,0],a[:,1],color='.1',lw=.5)
            ax.set(xlim=limits,ylim=(hi,lo));ax.xaxis.tick_top();ax.set_title(key.title()+'\n'+unit,fontsize=8)
            ax.tick_params(labelsize=7,direction='in');axes[0].set_ylabel('Composite depth (m)',fontsize=8)
        fig.savefig(A/f"IR11_F07_p{spec['source_page']}.pdf",metadata={'CreationDate':None});plt.close(fig)
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('group',choices=('all','ir','sr','pr','tracks','new'),nargs='?',default='all');g=p.parse_args().group;A.mkdir(exist_ok=True)
    if g=='all':
        for name in ('ir','sr','pr','tracks','new'):
            subprocess.run([sys.executable,__file__,name],check=True)
        return
    if g=='ir':published_ir()
    if g=='sr':published_sr()
    if g=='pr':published_pr()
    if g=='tracks':tracks()
    if g=='new':
        import redraw_new,isotopes,registry
        redraw_new.build()
        isotopes.render()
        subprocess.run([sys.executable,str(S/'sr39f2/draw.py')],check=True)
        registry.build()
if __name__=='__main__':main()
