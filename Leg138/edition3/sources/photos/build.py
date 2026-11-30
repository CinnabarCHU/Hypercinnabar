"""Regenerate compact optical previews and cross-publication checks from archived originals.
Run from any directory using the command in README.md. Native source JPEGs remain unchanged.
"""
import argparse,csv,hashlib,re,json,datetime,zipfile,sys,io,gzip,math,concurrent.futures
from pathlib import Path
import fitz
from PIL import Image
import numpy as np,cv2
BASE=Path(__file__).resolve().parent
cv2.setNumThreads(1)
def rows(name):
 with gzip.open(BASE/(name+'.csv.gz'),'rt') as f:return list(csv.DictReader(f))
def dump(name,rr):
 with (BASE/name).open('w',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(rr[0]));w.writeheader();w.writerows(rr)
def thumb(img,size):
 img.thumbnail(size,Image.Resampling.LANCZOS); b=io.BytesIO();img.save(b,'JPEG',quality=76,optimize=True,subsampling=0);return b.getvalue()
def feature(g):
 return cv2.SIFT_create(nfeatures=1800,contrastThreshold=.014).detectAndCompute(g,None)
def register(color,printed):
 """Match gradients of the board photograph to the scan independent of core labels."""
 src=cv2.cvtColor(color,cv2.COLOR_RGB2GRAY);p,dp=feature(src);q,dq=feature(printed)
 if dp is None or dq is None or min(len(dp),len(dq))<5:return 0,0,0,0,''
 pairs=cv2.BFMatcher().knnMatch(dp,dq,k=2)
 good=[m for pair in pairs if len(pair)==2 for m,n in [pair] if m.distance<.76*n.distance]
 if len(good)<5:return len(good),0,0,0,''
 a=np.float32([p[m.queryIdx].pt for m in good])
 b=np.float32([q[m.trainIdx].pt for m in good])
 M, mask=cv2.estimateAffinePartial2D(a,b,method=cv2.RANSAC,ransacReprojThreshold=3,maxIters=4000,confidence=.999)
 if M is None:return len(good),0,0,0,''
 select=mask.ravel().astype(bool);a=a[select];b=b[select]
 area=cv2.contourArea(cv2.convexHull(a))/(src.shape[0]*src.shape[1]) if len(a)>2 else 0.
 err=float(np.median(np.linalg.norm((a@M[:,:2].T+M[:,2])-b,axis=1)))
 return len(good),int(select.sum()),round(area,4),round(err,3),json.dumps(M.round(5).tolist(),separators=(',',':'))
def main():
 p=argparse.ArgumentParser();p.add_argument('source_zip',type=Path);p.add_argument('publisher_dir',type=Path);p.add_argument('--workers',type=int,default=4)
 a=p.parse_args()
 photos=rows('photos');labels=rows('vcd_page_identities');cores={r['core_id'] for r in photos}
 # One published page contains separate descriptions and boards for both 42X and 43X.
 with (BASE/'vcd_secondary_records.csv').open() as h:
  for extra in csv.DictReader(h):
   if extra['printed_photo_identifier']:
    labels.append(dict(site=extra['site'],pdf_page=extra['pdf_page'],form_id=extra['core_id'],photo_id=extra['printed_photo_identifier'],
     separate_photo_candidate_by_form='',edition_two_evidence='reviewed_second_printed_board_on_same_page',placement='second'))
 link_by_core={}
 for r in labels:
  pid=r['photo_id']
  matched=pid if pid in cores else r['form_id'] if r['separate_photo_candidate_by_form'] and r['form_id'] in cores else ''
  r['linked_candidate']=matched
  if matched:
   link_by_core.setdefault(matched,[]).append(r)
 def do(r):
  cid=r['core_id']; key='Leg138/plates/primary/'+r['source_path']
  with zipfile.ZipFile(a.source_zip) as z:pdfbytes=z.read(key)
  digest=hashlib.sha256(pdfbytes).hexdigest()
  if digest!=r['pdf_sha256']:raise ValueError('Changed source PDF for '+cid)
  with fitz.open(stream=pdfbytes,filetype='pdf') as pdf:
   info=pdf[0].get_images(full=True)
   if len(pdf)!=1 or len(info)!=1:raise ValueError('Changed optical layout: '+cid)
   xref=info[0][0];jpeg=pdf.xref_stream_raw(xref)
  jhash=hashlib.sha256(jpeg).hexdigest()
  if jhash!=r['jpeg_sha256']:raise ValueError('Changed native JPEG '+cid)
  with Image.open(io.BytesIO(jpeg)) as im:
   if im.mode!='RGB':raise ValueError(cid)
   w,h=im.size; im.draft('RGB',(w//4,h//4));im.load()
   regim=im.copy();regim.thumbnail((620,690),Image.Resampling.LANCZOS)
   b=thumb(im,(250,320));thumbfile=BASE/'thumbnails'/(cid+'.jpg');thumbfile.write_bytes(b)
  pairs=[]
  for lab in link_by_core.get(cid,[]):
   docid='IRCore'+lab['site'];idx=int(lab['pdf_page'])
   with fitz.open(a.publisher_dir/(docid+'.pdf')) as scan:
    pg=scan[idx-1];rect=pg.rect; clip=fitz.Rect(rect.width*.40,0,rect.width,rect.height)
    pix=pg.get_pixmap(matrix=fitz.Matrix(1.05,1.05),clip=clip,colorspace=fitz.csGRAY,alpha=False)
    target=np.frombuffer(pix.samples,dtype=np.uint8).reshape(pix.height,pix.width)
   g,n,area,err,aff=register(np.asarray(regim),target)
   status='photographic_feature_match' if n>=12 and n/max(1,g)>=.22 and area>=.06 and err<=1.7 else 'label_association_only'
   if lab['photo_id'] not in cores and status=='label_association_only':status='form_candidate_unconfirmed'
   pairs.append(dict(doc_id=docid,pdf_page=idx,form_id=lab['form_id'],printed_photo_id=lab['photo_id'],matched_photo_id=cid,placement=lab.get('placement','primary'),thumbnail='sources/photos/thumbnails/'+cid+'.jpg',
     match_basis=lab['edition_two_evidence'],registration=status,label_conflict=int(lab['form_id']!=lab['photo_id']),source_url=r['source_url'],photo_pdf_sha256=digest,
     native_jpeg_sha256=jhash,ratio_test_matches=g,affine_inliers=n,source_hull_area_fraction=area,median_inlier_error_px=err,
     affine_source_to_print_clip=aff,search_clip_pt=json.dumps(tuple(clip)),print_scale=1.05,registration_src_width=regim.width,registration_src_height=regim.height))
  with Image.open(io.BytesIO(b)) as prev:pw,ph=prev.size
  out=dict(core_id=cid,site=r['site'],source_url=r['source_url'],pdf_sha256=digest,pdf_bytes=len(pdfbytes),pdf_page=1,jpeg_xref=xref,jpeg_sha256=jhash,
    native_width=w,native_height=h,native_jpeg_bytes=len(jpeg),thumbnail='sources/photos/thumbnails/'+cid+'.jpg',thumbnail_width=pw,thumbnail_height=ph,thumbnail_sha256=hashlib.sha256(b).hexdigest(),
    thumbnail_color='publisher native RGB optical image; Lanczos downsampling; JPEG',roi_layout=r['geometric_status'])
  return out,pairs
 with concurrent.futures.ThreadPoolExecutor(a.workers) as pool:done=list(pool.map(do,photos))
 manifest=[r for r,_ in done];links=sorted([r for _,rr in done for r in rr],key=lambda r:(r['doc_id'],r['pdf_page']))
 dump('manifest.csv',manifest);dump('vcd_links.csv',links)
 print(len(manifest),len(links),sum(r['registration']=='photographic_feature_match' for r in links))
if __name__=='__main__':main()
