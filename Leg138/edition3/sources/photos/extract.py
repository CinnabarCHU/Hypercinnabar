"""Extract the native camera JPEG, or a hash-checked unscaled RGB region of interest."""
import argparse,csv,gzip,hashlib,io,sys
from pathlib import Path
import fitz
from PIL import Image
BASE=Path(__file__).resolve().parent
def load(name):
 opener=gzip.open if name.endswith('.gz') else open
 with opener(BASE/name,'rt',encoding='utf8',newline='') as fh:return list(csv.DictReader(fh))
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('core_id');p.add_argument('input_pdf',type=Path);p.add_argument('output',type=Path);p.add_argument('--roi',help='Stable ROI identifier in regions.csv.gz; saves RGB without rescaling in PNG');a=p.parse_args()
 rec=next((r for r in load('manifest.csv') if r['core_id']==a.core_id),None)
 if rec is None:p.error('Unknown core')
 with a.input_pdf.open('rb') as f:
  if hashlib.file_digest(f,'sha256').hexdigest()!=rec['pdf_sha256']:raise ValueError('Input PDF is a different witness.')
 with fitz.open(a.input_pdf) as pdf:
  jpeg=pdf.xref_stream_raw(int(rec['jpeg_xref']))
 if hashlib.sha256(jpeg).hexdigest()!=rec['jpeg_sha256']:raise ValueError('Native JPEG content changed.')
 if not a.roi:
  if a.output.suffix.lower() not in ('.jpg','.jpeg'):p.error('Choose .jpg for unaltered native JPEG.')
  a.output.write_bytes(jpeg);return
 if a.output.suffix.lower()!='.png':p.error('Choose .png to retain the exact decoded RGB samples.')
 roi=next((r for r in load('regions.csv.gz') if r['roi_id']==a.roi and r['core_id']==a.core_id),None)
 if roi is None:p.error('The requested region is not listed on this board.')
 box=tuple(int(roi[k]) for k in ('left_px','top_px','right_px_exclusive','bottom_px_exclusive'))
 with Image.open(io.BytesIO(jpeg)) as im:
  crop=im.convert('RGB').crop(box)
  checksum=next(r['native_decoded_rgb_sha256'] for r in load('roi_rgb_checksums.csv.gz') if r['roi_id']==a.roi)
  if hashlib.sha256(crop.tobytes()).hexdigest()!=checksum:raise ValueError('Decoded RGB differs from archived sample values. Check the JPEG decoder version.')
  crop.save(a.output,'PNG')
if __name__=='__main__':main()
