"""Prepare editable XeLaTeX leaf, tabular, contact-sheet and narrative sources."""
import argparse
import csv
import gzip
import hashlib
import json
import math
import re
import sqlite3
import unicodedata
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path
from fontTools.ttLib import TTFont
import pymupdf as fitz

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
OUT=HERE
GEN=OUT/'generated'
FONTS={'R':'NotoSerif-Regular','I':'NotoSerif-Italic','B':'NotoSerif-Bold','BI':'NotoSerif-BoldItalic','S':'NotoSans-Regular','SI':'NotoSans-Italic','SB':'NotoSans-Bold','SBI':'NotoSans-BoldItalic','D':'DejaVuSans','Y':'NotoSansSymbols2-Regular','M':'NotoSansMath-Regular'}
metrics={}
for k,name in FONTS.items():
    f=TTFont(HERE/'fonts'/(name+'.ttf'),lazy=True);m=f.getBestCmap();u=f['head'].unitsPerEm
    metrics[k]={chr(c):f['hmtx'][n][0]/u for c,n in m.items()};f.close()
DANGER={c:'{\\char'+str(ord(c))+'}' for c in '#$%&~_^{}\\'}
DANGER.update({'\u00ad':'','\t':' ','\n':' ','\r':' ','\u00a0':' '})
issues=Counter()
def escape(s):
    return ''.join(DANGER.get(c,c) for c in s)
def numeric(x):
    return ('%.2f'%x).rstrip('0').rstrip('.') if abs(x)>=.005 else '0'
def command(name,*aa):
    return '\\'+name+''.join('{'+str(a)+'}' for a in aa)+'\n'
def spec(c):
    return ('\ufeff'+c).encode('utf-16be').hex()
def linkname(d,p):
    return f'{d}.p{p}'
def read(path):
    if not path.exists():return []
    with path.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def write(path,rows,fields):
    with path.open('w',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(rows)
def bbox(s):
    if not s:return None
    if isinstance(s,list):a=s
    else:
        try:a=json.loads(s)
        except ValueError:a=[float(x) for x in re.findall(r'-?\d+(?:\.\d+)?',s)]
    return a if len(a)==4 and a[2]>a[0] and a[3]>a[1] else None
def nativekey(s):
    return s.strip().lower().replace('figure','').replace('fig.','').strip().lstrip('0')
def getwidth(s,f='R',size=10):
    return size*sum(metrics[f].get(c,metrics['D'].get(c,.62)) for c in s)
def runs(text,face,size):
    font=face;buf=[];result=[];typ=None
    for c in text:
        if c in '\r\n\t\u00a0':c=' '
        if c in ('\u00ad','\ufeff'):continue
        if ord(c)<32 or 127<=ord(c)<160:
            issues['control U+%04X'%ord(c)]+=1;continue
        f=next((n for n in (face,'D','M','Y') if c in metrics[n]),None)
        if f is None:
            issues['unavailable U+%04X'%ord(c)]+=1
            c='□';f='D'
        if f!=typ and buf:
            result.append((typ,''.join(buf)));buf=[]
        typ=f;buf.append(c)
    if buf:result.append((typ,''.join(buf)))
    return ''.join(escape(t) if f==face else '{\\selectface{'+f+'}{'+numeric(size)+'}'+escape(t)+'}' for f,t in result)
def text(x,y,t,face='R',size=10,span=None,ang=0,fit=False):
    if not t:return ''
    size=max(2,min(42,round(size*4)/4))
    factor=1
    if span is not None and span>0:
        width=getwidth(t,face,size)
        if width:
            ratio=span/width
            factor=ratio if not fit else min(1,ratio)
            factor=max(.32,min(2.0,factor))
            if abs(factor-1)<.018:factor=1
    return command('PlaceText',numeric(x),numeric(y),numeric(ang),numeric(factor),face,numeric(size),runs(t,face,size))
def wrap(s,width,face,size):
    lines=[]
    for par in s.splitlines() or ['']:
        ws=par.split();ln=''
        for w in ws:
            if ln and getwidth(ln+' '+w,face,size)>width:
                lines.append(ln);ln=w
            else:ln+=' '+w if ln else w
        lines.append(ln)
    return lines
class Book:
    def __init__(self,docs,leaves,assets,proofs,tables,smears,photos):
        self.docs=docs;self.leaves=leaves;self.assets=assets;self.proofs=proofs;self.tables=tables;self.smears=smears;self.photos=photos
        self.count=0;self.map=[];self.placements=[];self.dependencies=set();self.tablemap=[];self.old=None;self.files=[]
    def stream(self,name):
        self.files.append(name)
        if self.old:self.old.close()
        self.old=(GEN/(name+'.tex')).open('w',encoding='utf-8');return self.old.write
    def start(self,emit,w,h,anchor,title,sublabel='',outline=None,level=3):
        self.count+=1;emit(command('BeginLeaf',numeric(w),numeric(h)))
        emit(command('LeafDestination',anchor))
        if outline:emit(command('Outline',level,spec(outline),anchor))
        emit(text(24,19,'OCEAN DRILLING PROGRAM    /    LEG 138','SB',8))
        emit(text(24,36,title,'S',10.5,span=w-170,fit=True))
        if sublabel:
            width=getwidth(sublabel,'S',7.5);emit(text(w-24-min(width,132),33,sublabel,'S',7.5,132,fit=True))
        emit('{\\color[HTML]{57756C}'+command('RuleAt',24,43,numeric(w-48),.62)+'}\n')
    def end(self,emit,w,h,src=None,aux=None):
        emit('{\\color[HTML]{849992}'+command('RuleAt',24,numeric(h-24),numeric(w-48),.34)+'}\n')
        if src:
            url,label=src
            emit(text(24,h-10,label,'S',7.5,w-150,fit=True))
            emit(command('ExternalLink',24,numeric(h-10),numeric(min(w-150,getwidth(label,'S',7.5)+8)),10,url.encode('ascii').hex()))
        if aux:
            anchor,lab=aux;emit(text(w-196,h-10,lab,'S',7.5,132,fit=True));emit(command('InternalLink',numeric(w-196),numeric(h-10),126,10,anchor))
        val=str(self.count);emit(text(w-24-getwidth(val,'SB',8),h-10,val,'SB',8))
        emit(command('EndLeaf'))
    def front(self):
        emit=self.stream('00-introduction')
        self.start(emit,612,792,'title','Research edition','', 'Eastern Equatorial Pacific',1)
        emit(r'\special{pdf:docinfo << /Title(Ocean Drilling Program Leg 138 - Eastern Equatorial Pacific) /Subject(Source-linked research edition) >>}'+'\n')
        emit(text(42,183,'Eastern Equatorial Pacific','R',36,520,fit=True))
        emit(text(43,218,'Ocean Drilling Program · Leg 138','S',20))
        emit(text(43,249,'Sites 844–854  |  6 May–5 July 1991','S',12))
        for i,line in enumerate(['Scientific Prospectus · Preliminary Report','Initial Reports · Scientific Results']):
            emit(text(44,316+i*24,line,'I',16))
        for i,line in enumerate(wrap('Each publisher PDF leaf is reconstructed in sequence. The page footer opens its exact source. Checked reading texts and tables have separately labelled reading leaves. The contents and PDF outline link to each source document.',502,'R',11)):
            emit(text(44,410+i*17,line,'R',11))
        for i,line in enumerate(wrap('The printed geometry, a numerical reconstruction and an independently released digital table can preserve different information. The source register and figure notes identify these independently. Numbered graphical plates and core photos retain their publication labels.',502,'R',11)):
            emit(text(44,514+i*17,line,'R',11))
        emit(text(44,670,'Edited document sources · XeLaTeX · UTF-8','S',8.5))
        self.end(emit,612,792,('https://www-odp.tamu.edu/publications/leg138.html','Publisher · Leg 138'))
        for start in range(0,len(self.docs),24):
            self.start(emit,612,792,'contents'+str(start),'Contents','SOURCE DOCUMENTS','Contents' if start==0 else None,1)
            y=77
            for d in self.docs[start:start+24]:
                title=d['title'];emit(text(28,y,d['doc_id'],'SB',8.6,74,fit=True))
                emit(text(108,y,title,'R',9.3,460,fit=True));emit(command('InternalLink',27,y,551,13,linkname(d['doc_id'],1)));y+=28
            self.end(emit,612,792)
    def doc(self,d,raw,proof_only=False):
        docid=d['doc_id'];emit=self.stream(docid);photos=self.photos.get(docid,[])
        first_gallery='gallery.'+docid
        for pageno,pg in enumerate(raw,1):
            key=(docid,pageno);leaf=self.leaves.get(key,{})
            folio=leaf.get('folio') or '';src=(d['url']+'#page='+str(pageno),f"Publisher PDF   /   {docid}   /   leaf {pageno}"+(f"   /   printed {folio}" if folio else ''))
            heading=f"{d['series']}   /   {d['title']}"
            add=self.smears.get(key);src_w,src_h=pg['w'],pg['h']
            sw,sh=([float(add['width']),float(add['height'])] if add else [src_w,src_h])
            if add:w,h=sw+40,sh+84
            elif sw/sh>1.65:w,h= min(1440,max(792,sw)),max(612,min(900,sh))
            elif sw>sh:w,h=792,612
            else:w,h=612,792
            page_anchor=linkname(*key)
            self.start(emit,w,h,page_anchor,heading,'PRINT LAYOUT')
            if pageno==1:
                first=next(x for x in self.docs if x['series']==d['series'])
                if first['doc_id']==docid:emit(command('Outline',1,spec({'SP':'Scientific Prospectus','PR':'Preliminary Report','IR':'Initial Reports','SR':'Scientific Results'}.get(d['series'],d['series'])),page_anchor))
                emit(command('Outline',2,spec(d['doc_id']+' · '+d['title']),page_anchor))
            emit(command('Outline',3,spec('PDF leaf '+str(pageno)+(' · printed '+folio if folio else '')),page_anchor))
            orig_page=self.count;scale=min((w-35)/src_w,(h-79)/src_h);xoff=(w-src_w*scale)/2;yoff=49+(h-79-src_h*scale)/2
            arts=self.assets.get(key,[]);omit=[];supp=[];visible=0;masked=0
            if add:
                name=f'smears/{docid}-{pageno:03}.tex'
                emit('{\\offX=20bp\\offY=48bp'+command('input',name)+'}\n')
            else:
                for a in arts:
                    if not a.get('asset'):continue
                    bb=bbox(a.get('bbox'));asset=a['asset']
                    if not bb or a.get('as_supplement'):supp.append(a);continue
                    boxw,boxh=bb[2]-bb[0],bb[3]-bb[1]
                    if boxw<3 or boxh<3:continue
                    # Keep the original diagram's physical aspect ratio, including
                    # scientific re-renders that use a different outside margin.
                    aw,ah=asset_size(asset)
                    trim=caption_trim(asset) if a.get('method')=='data_redraw' else 0
                    ah-=trim;ratio=min(boxw/aw,boxh/ah)
                    rw,rh=aw*ratio,ah*ratio
                    bx=bb[0]+(boxw-rw)/2;by=bb[1]+(boxh-rh)/2
                    emit(command('CroppedArt',numeric(xoff+bx*scale),numeric(yoff+(by+rh)*scale),numeric(rw*scale),numeric(rh*scale),'../'+asset,numeric(trim)))
                    self.dependencies.add(asset);omit.append(bb)
                    self.placements.append({'doc_id':docid,'pdf_page':pageno,'modern_page':self.count,'item_id':a.get('item_id') or a.get('number'),'method':a.get('method',''),'asset':asset,'source_box':json.dumps(bb),'modern_box':json.dumps([round(i,2) for i in (xoff+bx*scale,yoff+by*scale,xoff+(bx+rw)*scale,yoff+(by+rh)*scale)]),'role':'source_position'})
                for bi,li,ox,oy,x0,y0,x1,y1,ln,ss,aa,ff,t in pg['items']:
                    cx,cy=(x0+x1)/2,(y0+y1)/2
                    if any(b[0]<=cx<=b[2] and b[1]<=cy<=b[3] for b in omit):masked+=1;continue
                    if x1<=0 or y1<=0 or x0>sw or y0>sh:continue
                    emit(text(xoff+ox*scale,yoff+oy*scale,t,ff,ss*scale,ln*scale,aa));visible+=1
            self.end(emit,w,h,src,(first_gallery,'Companion colour boards') if photos else None)
            if key in self.proofs:self.reading(emit,d,pageno,self.proofs[key],src)
            for t in self.tables.get(key,[]):self.table(emit,d,pageno,t,src)
            for a in supp:self.supplement_art(emit,d,pageno,a,src)
            if docid=='SR39' and pageno==3:self.versions(emit,d,pageno,src)
            self.map.append({'doc_id':docid,'pdf_page':pageno,'printed_folio':folio,'modern_first':orig_page,'modern_last':self.count,'source_url':src[0],'source_sha256':d['sha256'],'native_runs_set':visible,'native_runs_inside_restored_art':masked,'mode':'materialized_print_matrix' if add else 'source_geometry_and_typeset_text'})
        if photos:self.gallery(emit,d,photos,first_gallery)
    def supplement_art(self,emit,d,page,a,src):
        asset=a['asset'];self.dependencies.add(asset);w,h=612,792;aw,ah=asset_size(asset)
        title=f"{d['doc_id']} · {a.get('item_id') or a.get('number') or 'Figure'}"
        self.start(emit,w,h,f'art.{self.count+1}',title,'FIGURE COMPANION')
        ratio=min(545/aw,535/ah);ww,hh=aw*ratio,ah*ratio
        xx=(w-ww)/2;yy=73
        emit(command('Art',numeric(xx),numeric(yy+hh),numeric(ww),numeric(hh),'../'+asset))
        desc=a.get('scope') or a.get('caption') or a.get('method','')
        for j,line in enumerate(wrap(desc,530,'R',9.5)[:8]):emit(text(40,617+j*13,line,'R',9.5,532,fit=True))
        self.end(emit,w,h,src)
        self.placements.append(dict(doc_id=d['doc_id'],pdf_page=page,modern_page=self.count,item_id=a.get('item_id') or a.get('number'),method=a.get('method'),asset=asset,source_box=a.get('bbox') or '',modern_box=json.dumps([xx,yy,xx+ww,yy+hh]),role='figure_comparison'))
    def reading(self,emit,d,page,r,src):
        blocks=r['blocks'];parts=[]
        for b in blocks:
            role=b.get('role','body')
            if role in {'running_head','running_header','folio'}:continue
            face='SB' if role in ('heading','title','table_header') else ('I' if role in ('caption','byline','author_affiliation') else 'R')
            size=11 if face=='SB' else 10.75
            parts.extend([(t,face,size,15.5) for t in wrap(b['text'],516,face,size)] + [('',face,size,6)])
        if not parts:return
        y=100;first=True
        while parts:
            self.start(emit,612,792,'reading.'+str(self.count+1),d['doc_id']+' · Collated reading','EDITORIAL READING')
            scope=r.get('review_scope','').strip()
            for j,t in enumerate(wrap(scope,515,'I',8.5)[:3]):emit(text(42,65+j*11,t,'I',8.5))
            y=106
            while parts and y+parts[0][-1]<742:
                t,f,s,lead=parts.pop(0)
                if t:emit(text(45,y,t,f,s))
                y+=lead
            self.end(emit,612,792,src)
    def table(self,emit,d,page,t,src):
        nrows=len(t['rows']);cols=t['cols'];fields=len(cols);docid=d['doc_id']
        if not fields:return
        nfirst=self.count+1
        for offset in range(0,fields,8):
            idx=list(range(offset,min(offset+8,fields)))
            if offset:idx=[0]+idx
            w,h=(792,612) if len(idx)>6 else (612,792)
            room=w-57
            lens=[]
            for k in idx:
                samples=[getwidth(str(r[k]),'S',7.65) for r in t['rows']]
                lens.append(min(185,max(44,getwidth(cols[k].replace('_',' '),'SB',7.2)*.51,sorted(samples)[int(len(samples)*.88)]+7)))
            widths=[room*i/sum(lens) for i in lens]
            def open_segment():
                self.start(emit,w,h,'table.'+str(self.count+1),f"{t['item']}  ·  {t['label'].replace('_',' ')}",'TABULAR EDITION')
                view=('Numeric fields from the associated distributed file.' if t['role']=='named_native' or 'native' in t['label'] else 'Published table transcription and editorial field names.')
                line=view+('  [?] identifies cells with an unresolved reading.' if t['flags'] else '')
                emit(text(28,60,line,'I',8.2,room,fit=True))
                if fields>len(idx):
                    emit(text(28,73,'Columns '+str(offset+1)+'–'+str(idx[-1]+1)+' of '+str(fields)+'; primary row field repeats on continued panels.','S',7.3))
                y=89 if fields>len(idx) else 77
                names=[wrap(cols[k].replace('_',' '),cw-6,'SB',7.2) for k,cw in zip(idx,widths)]
                for kk,cw,words in zip(idx,widths,names):
                    x=29+sum(widths[:idx.index(kk)])
                    for j,word in enumerate(words):emit(text(x,y+10*j,word,'SB',7.2,cw-5,fit=True))
                y+=10*max(map(len,names))+3
                emit('{\\color[HTML]{5E7C73}'+command('RuleAt',27,numeric(y-5),numeric(room),.65)+'}\n')
                return y+5
            y=open_segment()
            for row in t['rows']:
                cells=[wrap(str(row[k]),cw-6,'R',7.5) for k,cw in zip(idx,widths)]
                nr=max(map(len,cells))
                for start in range(0,nr,35):
                    cnt=min(nr-start,35);rh=cnt*9.8+4
                    if y+rh>h-42:self.end(emit,w,h,src);y=open_segment()
                    x=29
                    for ls,cw in zip(cells,widths):
                        for j,word in enumerate(ls[start:start+cnt]):
                            if word:emit(text(x,y+9.8*j,word,'R',7.5,cw-5,fit=True))
                        x+=cw
                    y+=rh;emit('{\\color[HTML]{CED7D4}'+command('RuleAt',27,numeric(y-7.5),numeric(room),.22)+'}\n')
            self.end(emit,w,h,src)
        self.tablemap.append(dict(doc_id=docid,pdf_page=page,item_id=t['item'],rows=nrows,fields=fields,representation=t['role'],modern_first=nfirst,modern_last=self.count,source_sha256=t['sha256'],source_file=t['source'],flags='|'.join(t['flags'])))
    def versions(self,emit,d,page,src):
        self.start(emit,612,792,'sr39.versions','SR 39 · Table 2 versions','PUBLICATION NOTE')
        paragraphs=[
            'Oxygen and carbon isotopes · electronic Table 2',
            'The 1995 CD-ROM distribution contains 197 records from Site 844. On 29 March 2000 the publisher posted a corrected ASCII file with 2,472 records, covering Sites 844–854. The two released data files have distinct version identities.',
            'For 194 of the original rows, sample and laboratory code match when whitespace is removed. The remaining three have literal identifier differences. All 197 paired records preserve depth, offset, composite depth, age and the two isotope values.',
            'The following examples use the isotope columns in their source order. Literal laboratory-code spellings are retained.'
        ]
        y=85
        for i,para in enumerate(paragraphs):
            for line in wrap(para,520,'SB' if i==0 else 'R',12 if i==0 else 10.5):
                emit(text(42,y,line,'SB' if i==0 else 'R',12 if i==0 else 10.5));y+=16
            y+=12
        cols=[42,183,315,420,486];headers=['Sample / interval (cm)','Laboratory code','Distribution','δ¹⁸O','δ¹³C']
        for x,hdr in zip(cols,headers):emit(text(x,y,hdr,'SB',8.5))
        y+=8;emit(command('RuleAt',42,y,520,.45));y+=14
        for row in [
            ['844B-1H-1, 0–150','S93/1059','Both','0.58','0.19'],
            ['844B-26X-6, 0–150','S93/ 790','1995 CD','−0.09','2.04'],
            ['844B-26X-6, 0–150','S93/@790','2000 ASCII','−0.09','2.04'],
            ['846B-1H-1, 0–150','S93/ 791','2000 ASCII','0.77','0.27'],
            ['854C-3H-6, 0–150','S93/1691','2000 ASCII','−1.69','−0.45']]:
            for x,value in zip(cols,row):emit(text(x,y,value,'R',9))
            y+=20
        for msg in ['CD lines 183–184 record separate laboratory entries at 844B-27X-CC. The corrected distribution spells the section “27X-cc” on lines 189–190 and retains both determinations.',
                    'In the Figure 2 reconstruction, equal-age repeat measurements retain their separate markers. Lines break at repeats and outside the published axes. Off-scale records remain in the source table.',
                    'Exact source SHA-256 digests are indexed with each distribution in the research corpus.']:
            for line in wrap(msg,520,'I',9):
                emit(text(42,y,line,'I',9));y+=14
            y+=12
        self.end(emit,612,792,src)
    def gallery(self,emit,d,photos,first_anchor):
        for start in range(0,len(photos),12):
            self.start(emit,612,792,first_anchor if start==0 else first_anchor+'.'+str(start),d['doc_id']+' · Companion core photographs','COLOUR DISTRIBUTION','Companion core photographs' if start==0 else None,3)
            emit(text(26,61,'Separate publisher colour boards. Click a board for its full-resolution distribution.','I',8.6))
            for i,row in enumerate(photos[start:start+12]):
                path=row.get('thumbnail','');url=row.get('source_url','')
                if not path or not (ROOT/path).exists():continue
                self.dependencies.add(path);aw,ah=asset_size(path);fac=min(123/aw,181/ah)
                x=28+(i%4)*141;y=77+(i//4)*218;ww,hh=aw*fac,ah*fac
                emit(command('Art',numeric(x+(123-ww)/2),numeric(y+hh),numeric(ww),numeric(hh),'../'+path))
                if url:emit(command('ExternalLink',numeric(x),numeric(y+hh),125,numeric(hh),url.encode('ascii').hex()))
                emit(text(x,y+192,row['matched_photo_id']+'  /  leaf '+row['pdf_page'],'SB',8.4,132,fit=True))
                if row.get('label_conflict') in ('1','True','true'):
                    emit(text(x,y+205,'Print label: '+row.get('printed_photo_id',''),'S',7.3,132,fit=True))
                self.placements.append(dict(doc_id=d['doc_id'],pdf_page=row['pdf_page'],modern_page=self.count,item_id=row['matched_photo_id'],method='companion_colour_photo',asset=path,source_box='',modern_box=json.dumps([x+(123-ww)/2,y,x+(123+ww)/2,y+hh]),role='separate_colour_distribution'))
            self.end(emit,612,792,(d['url'],d['doc_id']+' · original core-description sheets'))
    def finish(self):
        if self.old:self.old.close()
        (GEN/'book.tex').write_text('% UTF-8 editable page sources, ordered by publication.\n'+''.join(command('input','generated/'+f) for f in self.files))
        write(OUT/'page_map.csv',self.map,list(self.map[0]))
        write(OUT/'placements.csv',self.placements,['doc_id','pdf_page','modern_page','item_id','method','asset','source_box','modern_box','role'])
        write(OUT/'table_map.csv',self.tablemap,['doc_id','pdf_page','item_id','rows','fields','representation','modern_first','modern_last','source_sha256','source_file','flags'])
        deps=[{'path':n,'bytes':(ROOT/n).stat().st_size,'sha256':hashlib.sha256((ROOT/n).read_bytes()).hexdigest()} for n in sorted(self.dependencies)]
        write(OUT/'asset_dependencies.csv',deps,['path','bytes','sha256'])
        (OUT/'preparation.json').write_text(json.dumps({'source_documents':len(self.docs),'source_pages':len(self.map),'modern_pages':self.count,'placed_art':len(self.placements),'tables':len(self.tablemap),'fallback_glyphs':dict(issues)},indent=2,ensure_ascii=False)+'\n')
@lru_cache(maxsize=6000)
def asset_size(n):
    path=ROOT/n
    if path.suffix.lower()=='.pdf':
        with fitz.open(path) as p:
            rect=p[0].rect;return rect.width,rect.height
    from PIL import Image
    with Image.open(path) as p:return p.size
@lru_cache(maxsize=400)
def caption_trim(asset):
    # The published caption is independently typeset as text in its original
    # position. Some numerical renderers also output a complete bottom caption.
    with fitz.open(ROOT/asset) as pdf:
        p=pdf[0];height=p.rect.height
        for block in p.get_text('dict')['blocks']:
            if block['type']!=0:continue
            for line in block['lines']:
                content=''.join(s['text'] for s in line['spans'])
                if line['bbox'][1]>height*.6 and re.match(r'^Fig(?:ure|\.)\s*\d+\.',content.strip()):
                    return max(0,height-line['bbox'][1]-1)
    return 0

def art():
    artwork=defaultdict(list)
    for row in read(ROOT/'graphics/objects.csv'):
        path=row.get('asset','')
        if path and (ROOT/path).is_file():
            artwork[row['doc_id'],int(row['pdf_page'])].append(dict(row))
    for row in read(ROOT/'plots/manifest.csv'):
        path=row.get('asset','')
        if not path or not (ROOT/path).is_file():continue
        row=dict(row);key=row['doc_id'],int(row['pdf_page'])
        tt=nativekey(row.get('number') or row.get('figure',''));gt=row.get('item_id') or row.get('figure','')
        print_rows=[r for r in artwork[key] if r['asset'].startswith('graphics/')]
        exact=[r for r in print_rows if r.get('item_id')==gt]
        same_number=[r for r in print_rows if nativekey(r.get('number',''))==tt and r.get('kind','').lower() in ('figure','fig','foldout','plot')]
        matches=exact or same_number
        if len(matches)==1:
            found=matches[0]
            row['bbox']=row.get('original_bbox_pt') or row.get('bbox') or found.get('bbox','')
            if found.get('as_supplement') or row['method']=='partial_data_redraw':row['as_supplement']=True
            elif row['bbox']:
                found['as_supplement']=True
                found['scope']='Published figure, restored from its print geometry. Reconstruction on the source-layout leaf: '+row['scope']
        else:row['bbox']=row.get('original_bbox_pt') or row.get('bbox','')
        row['item_id']=gt or row['doc_id']+' Figure '+str(row.get('number'))
        artwork[key].append(row)
    base=next((r for r in artwork['SR39',4] if r.get('figure')=='SR.C39.FIGURE2'),None)
    if base:
        for suffix,method,explanation in [
            ('_colour','editorial_colour_variant','Editorial hues distinguish the sites. Fourteen Hole 848C records appear separately in this expanded view. The print has no separate legend key for these samples.'),
            ('_cd','historical_version_diagnostic','Same plotting workflow applied to the 1995 CD-ROM table. Its 197 records all belong to Site 844. This comparison shows the effect of the source version on the plotted series.')]:
            derived=dict(base, asset=base['asset'].replace('.pdf',suffix+'.pdf'), as_supplement=True, method=method, scope=explanation)
            if (ROOT/derived['asset']).is_file():artwork['SR39',4].append(derived)
    return artwork
def main():
    global OUT,GEN
    par=argparse.ArgumentParser(description=__doc__)
    par.add_argument('--native',type=Path,required=True)
    par.add_argument('--tables',type=Path,required=True)
    par.add_argument('--documents',nargs='*')
    par.add_argument('--output-dir',type=Path,default=HERE)
    args=par.parse_args();OUT=args.output_dir;GEN=OUT/'generated';GEN.mkdir(parents=True,exist_ok=True)
    docs=sorted(read(ROOT/'sources/documents.csv'),key=lambda d:float(d['order']))
    if args.documents:docs=[d for d in docs if d['doc_id'] in args.documents]
    with sqlite3.connect(ROOT/'data/corpus.sqlite') as c:
        c.row_factory=sqlite3.Row
        leaves={(r['doc_id'],r['pdf_page']):dict(r) for r in c.execute('SELECT doc_id,pdf_page,folio FROM pages')}
    for item in read(ROOT/'cores/pages.csv'):
        key='IRSmear'+item['site'],int(item['pdf_page'])
        if item.get('printed_page'):leaves.setdefault(key,{})['folio']=item['printed_page']
    for item in read(ROOT/'validation/source_checks/vcd_printed_folios.csv'):
        leaves.setdefault((item['doc_id'],int(item['pdf_page'])),{})['folio']=item['printed_folio']
    proofs={}
    for path in (ROOT/'data/edition/revision').glob('text_*/pages.jsonl'):
        for line in path.open():
            r=json.loads(line);proofs[r['doc_id'].replace('.C',''),int(r['source_page'])]=r
    tables=defaultdict(list)
    for t in json.loads(args.tables.read_text()):tables[t['doc_id'],t['pdf_page']].append(t)
    smears={(r['doc_id'],int(r['pdf_page'])):r for r in read(HERE/'smears/layout.csv')}
    photos=defaultdict(list)
    for r in read(ROOT/'sources/photos/vcd_links.csv'):photos[r['doc_id']].append(r)
    book=Book(docs,leaves,art(),proofs,tables,smears,photos);book.front()
    for d in docs:
        raw=json.load(gzip.open(args.native/(d['doc_id']+'.json.gz')))
        book.doc(d,raw)
        print(d['doc_id'],len(raw),book.count,flush=True)
    book.finish()
if __name__=='__main__':main()
