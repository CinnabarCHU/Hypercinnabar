"""Compare data-predicted sample coordinates with nearby original ink, no OCR."""
import argparse,csv,hashlib
from pathlib import Path
import fitz
import numpy as np
from scipy.ndimage import distance_transform_edt
from build import ROOT,S,rows,readjson
from isotopes import SPECS,values,DATA_ROWS
def audit(pdf_root):
    result=[];outliers=[]
    def compare(doc,page,figure,panel,frame,xlimits,ylimits,xy):
        path=pdf_root/(doc+'.pdf')
        with fitz.open(path) as pdf:
            p=pdf[page-1];scale=2.5
            im=p.get_pixmap(matrix=fitz.Matrix(scale,scale),colorspace=fitz.csGRAY,alpha=False)
            g=np.frombuffer(im.samples,np.uint8).reshape(im.h,im.w)
        x0,y0,x1,y1=frame;xl,xh=xlimits;yt,yb=ylimits
        x,y=np.array(xy).T
        u=(x0+(x-xl)/(xh-xl)*(x1-x0))*scale;v=(y0+(y-yt)/(yb-yt)*(y1-y0))*scale
        inside=(u>(x0+2.5)*scale)&(u<(x1-2.5)*scale)&(v>(y0+2.5)*scale)&(v<(y1-2.5)*scale)
        # Keep mid-grey curves, then exclude frame, adjacent labels and legends.
        bounds=[int(np.floor(q*scale)) for q in (x0+1.2,y0+1.2,x1-1.2,y1-1.2)]
        left,top,right,bottom=bounds
        dt=distance_transform_edt(g[top:bottom,left:right]>205)/scale
        dist=dt[np.rint(v[inside]).astype(int)-top,np.rint(u[inside]).astype(int)-left]
        if doc.startswith('IR'):
            block=[r for r in tt if r['reported_hole']==panel]
            for idx,distance in zip(np.flatnonzero(inside),dist):
                if distance>2:
                    r=block[idx];outliers.append(dict(figure=figure,hole=panel,sample=r['sample_label'],depth_mbsf=r['depth_mbsf'],thermal_conductivity=r['thermal_conductivity'],source_table=r['source_path'],source_line=r['source_line'],nearest_ink_pt=round(float(distance),3),reading='original value retained; unresolved chart-versus-table location'))
        # Null diagnostic on the same depths: reflect the predicted x coordinates
        # across the horizontal midpoint. This can still intersect other curves.
        null=dt[np.rint(v[inside]).astype(int)-top,np.clip(np.rint((x0+x1)*scale-u[inside]).astype(int)-left,0,dt.shape[1]-1)]
        result.append(dict(doc_id=doc,pdf_page=page,figure=figure,panel=panel,points=len(x),interior_points=len(dist),median_distance_pt=round(float(np.median(dist)),3),p90_distance_pt=round(float(np.percentile(dist,90)),3),within_2pt_frac=round(float(np.mean(dist<=2)),4),reflected_within_2pt_frac=round(float(np.mean(null<=2)),4),source_sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
    tt=rows(S/'thermal/thermal_conductivity.csv')
    for a in readjson(S/'thermal/axes.json'):
        for frame,hole in zip(a['frames'],a['holes']):
            xy=[(float(r['thermal_conductivity']),float(r['depth_mbsf'])) for r in tt if r['reported_hole']==hole]
            compare(a['doc_id'],a['pdf_page'],a['figure'],hole,frame,a['x'][:2],[0,a['y'][0]],xy)
    for f,a in SPECS.items():
        for i,frame in enumerate(a['frames']):
            compare('SR39',a['page'],f'SR.C39.FIGURE{f}',i+1,frame,a['ages'][i],a['ylims'][i][::-1],[(x,y) for j,_,x,y,_ in values(f) if i==j])
    compare('SR39',4,'SR.C39.FIGURE2',1,[85.55,53.2,85.55+(523.75-85.55)*17/16,403],[0,17],[3,-1],[(float(r['age_ma']),float(r['d13c'])) for r in DATA_ROWS if r['site_codes']!='848'])
    with (ROOT/'checks/new_frame_comparison.csv').open('w') as f:
        w=csv.DictWriter(f,result[0],lineterminator='\n');w.writeheader();w.writerows(result)
    with (ROOT/'checks/thermal_outliers.csv').open('w') as f:
        w=csv.DictWriter(f,list(outliers[0]),lineterminator='\n');w.writeheader();w.writerows(outliers)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('pdf_root',type=Path,help='directory containing IR09.pdf ... IR19.pdf and SR39.pdf');audit(p.parse_args().pdf_root)
