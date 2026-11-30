"""Draw Leg 138 SR chapter 39, Figure 2 from two published table snapshots."""
import csv
import gzip
import io
import json
from collections import Counter
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.path import Path as MplPath

HERE = Path(__file__).resolve().parent
PLOTS = HERE.parent.parent
OUTPUT = PLOTS / 'assets'
OUTPUT.mkdir(exist_ok=True)
with gzip.open(HERE / 'table2-corrected.tsv.gz', 'rt') as f:
    corrected = list(csv.DictReader(f, delimiter='\t'))
with gzip.open(HERE / 'table2-cd.tsv.gz', 'rt') as f:
    disc = list(csv.DictReader(f, delimiter='\t'))

# Each marker definition follows the position of its sign in the printed two-row key.
def strokes(segments):
    vertices, codes = [], []
    for segment in segments:
        vertices.extend(segment)
        codes.extend([MplPath.MOVETO] + [MplPath.LINETO] * (len(segment) - 1))
    return MplPath(vertices, codes)

cross = [[(-1,-1),(1,1)], [(-1,1),(1,-1)]]
markers = {'844':'^', '845':'o', '846':'D', '847':'+', '849':'x',
           '850':strokes(cross + [[(-.55,-.65),(-.55,.65)],[(.55,-.65),(.55,.65)]]),
           '851':strokes([[(-1,0),(1,0)],[(0,-1),(0,1)],[(-.65,0),(0,.7),(.65,0)]]),
           '852':strokes(cross + [[(-1,-1),(1,-1)],[(-1,1),(1,1)]]),
           '853':'1', '854':strokes([[(-.8,0),(-.4,.75),(.4,.75),(.8,0),(.4,-.75),(-.4,-.75),(-.8,0)],[(0,0),(0,.85)]])}
# 848C has points in the table, but no sign in the original Figure 2 legend.
colours = dict(zip([*markers, '848'], ['#0072B2','#CC6677','#2C7634','#93438B','#7C5818','#008885',
                       '#424B8C','#A7460C','#6B652A','#8F567F','#303030']))
geometry = (48, 46, 556, 478)
x0, x16, y3, ym1 = 85.55, 523.75, 53.2, 403.0
width, height = geometry[2] - geometry[0], geometry[3] - geometry[1]
axes_rect = [(x0-geometry[0])/width, (geometry[3]-ym1)/height,
             (x16-x0)*17/16/width, (ym1-y3)/height]
point_rows = []
for r in corrected:
    hole, age, d13 = r['sample'].split('-')[0], float(r['age_ma']), float(r['d13c'])
    choice = 'legend_series' if r['site_codes'] in markers else ('caption_excludes_848D' if hole=='848D' else '848C_caption_only')
    point_rows.append({**r,'selection':choice,'inside_print_axes':int(0<=age<=17 and -1<=d13<=3)})
with (HERE/'figure2-points.csv.gz').open('wb') as raw, gzip.GzipFile(filename='',fileobj=raw,mode='wb',mtime=0) as z, io.TextIOWrapper(z,encoding='utf-8',newline='') as f:
    w=csv.DictWriter(f,point_rows[0].keys(),lineterminator='\n')
    w.writeheader()
    w.writerows(point_rows)

def draw(name, *, colour=False, cd_only=False):
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':7.6,'axes.linewidth':.65,'pdf.fonttype':42})
    fig=plt.figure(figsize=(width/72,height/72))
    ax=fig.add_axes(axes_rect)
    rows=disc if cd_only else corrected
    displayed=dict(markers)
    if colour:
        displayed['848']='s'
    if cd_only:
        displayed={'844':markers['844']}
    for site,marker in displayed.items():
        series=sorted((r for r in rows if r['site_codes']==site and not r['sample'].startswith('848D')),key=lambda r:float(r['age_ma']))
        ages=[float(r['age_ma']) for r in series]
        values=[float(r['d13c']) for r in series]
        c=colours[site] if colour else '#191919'
        # A same-age laboratory repeat is an independent point. The printed frame
        # omits observations outside its limits. Never draw through them to its edge.
        line_ages, line_values = [], []
        previous_age = None
        for age, value in zip(ages, values):
            if age == previous_age:
                line_ages.append(float('nan'))
                line_values.append(float('nan'))
            is_visible = 0 <= age <= 17 and -1 <= value <= 3
            line_ages.append(age if is_visible else float('nan'))
            line_values.append(value if is_visible else float('nan'))
            previous_age = age
        ax.plot(line_ages,line_values,color=c,lw=.34,ls='-' if site=='854' else (0,(1.3,1.55)),zorder=2)
        ax.plot(ages,values,linestyle='none',color=c,marker=marker,markeredgewidth=.42,
                markersize=1.65,markerfacecolor='none',zorder=2)
    ax.set(xlim=(0,17),ylim=(-1,3),xlabel='Age (Ma)',ylabel='bulk δ¹³C')
    ax.set_xticks(range(0,17,2))
    ax.set_yticks([i/2 for i in range(-2,7)],labels=[f'{i/2:.1f}' for i in range(-2,7)])
    ax.tick_params(direction='in',length=2.5,width=.6,pad=3.0)
    ax.spines[['top','right']].set_visible(False)
    # Same sign positions in the two printed legend rows. The extra 848C sign is identified.
    for site,marker in displayed.items():
        if site == '848': row,column=0,4
        elif site=='854': row,column=1,5
        else:
            i=list(markers).index(site)
            row,column=(0,i) if i<4 else (1,i-4)
        x=(146+58.4*column-geometry[0])/width
        y=(geometry[3]-(460 if row==0 else 472))/height
        c=colours[site] if colour else '#191919'
        fig.add_artist(Line2D([x],[y],transform=fig.transFigure,marker=marker,markersize=3.5,
                            markeredgewidth=.8,markerfacecolor='none',color=c))
        fig.text(x+.014,y,('848C¹' if site=='848' else 'ODP '+site),size=7,va='center')
    fig.savefig(OUTPUT/name,metadata={'CreationDate':None,'ModDate':None})
    plt.close(fig)

draw('SR39_Figure2.pdf')
draw('SR39_Figure2_colour.pdf',colour=True)
draw('SR39_Figure2_cd.pdf',cd_only=True)
counts=Counter(r['selection'] for r in point_rows)
report={'corrected_table_rows':len(corrected),'cd_table_rows':len(disc),'selection_counts':dict(counts),
        'outside_frame_in_legend_series':sum(r['selection']=='legend_series' and not r['inside_print_axes'] for r in point_rows),
        'site_counts':dict(Counter(r['site_codes'] for r in point_rows)),
        'source_print_bbox_top_left_pt':geometry,
        'corrected_url':'https://www-odp.tamu.edu/publications/138_SR/39_02.txt',
        'corrected_source_sha256':'666e1f848bc6233c7dd888173f61586f6a615136df748b4e2a4aadbac12e56ce',
        'cd_source_sha256':'30a6656dcd0aa35174285fb9ed831ffe61318d09564f44abfcc97df833b54a83',
        'paper_url':'https://www-odp.tamu.edu/publications/138_SR/VOLUME/CHAPTERS/sr138_39.pdf#page=4'}
(HERE/'selection.json').write_text(json.dumps(report,indent=2)+'\n')
fields='doc_id pdf_page kind number figure asset scope method style source_data bbox points'.split()
row=['SR39','4','figure','2','SR.C39.FIGURE2','plots/assets/SR39_Figure2.pdf',
     'Corrected Table 2, ten printed legend sites. Caption only excludes Hole 848D. Fourteen 848C rows lack a printed key and are shown only in the colour companion. Dotted joins and marker geometry are approximations.',
     'data_redraw','Printed monochrome, measured axes, two-row key, original symbol families. Editorial colour companion separately named.','plots/source/sr39f2/table2-corrected.tsv.gz',
     json.dumps(geometry),'plots/source/sr39f2/figure2-points.csv.gz']
with (PLOTS/'additions/sr39f2.csv').open('w',newline='') as f:
    w=csv.writer(f,lineterminator='\n')
    w.writerows([fields,row])
