"""Independent offline checks for source identity, literal types, cells, and issued streams.

Run with Python 3.11+, without -O. Source PDFs and shipboard ZIP are optional.
The data API subprocess is isolated from third-party packages, OCR and networking.
"""
import argparse
from collections import Counter, defaultdict
import csv
from decimal import Decimal
import gzip
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import subprocess
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
HASH = re.compile(r"[0-9a-f]{64}")
def csv_rows(path):
    path = ROOT / path
    op = gzip.open if path.suffix == ".gz" else open
    with op(path, "rt", encoding="utf-8-sig", newline="") as stream:
        yield from csv.DictReader(stream)

def unique(rows, key):
    res = {}
    for row in rows:
        k = row[key]
        assert k and k not in res, (key, k)
        res[k] = row
    return res

def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()

# Run each query independently, with normal CLI parsing and JSON serialization.
# Relative workspace source paths outside the edition are never used as input.
def api(route, **params):
    guard = """import runpy, sys
from pathlib import Path
api=Path(sys.argv.pop(1)).resolve()
root=api.parents[1]
allowed=[root,Path(sys.base_prefix).resolve()]
def audit(event, args):
    if event.startswith(('socket.', 'subprocess.', 'os.system', 'os.posix_spawn')):
        raise RuntimeError('unexpected network or child process: '+event)
    if event=='open' and isinstance(args[0],str):
        p=Path(args[0]).resolve()
        if p.suffix.lower() in {'.pdf','.jpg','.jpeg','.png','.jp2','.tif','.webp'}:
            raise RuntimeError('unexpected source-image read: '+str(p))
        if not any(p.is_relative_to(a) for a in allowed):
            raise RuntimeError('read outside edition/runtime: '+str(p))
sys.addaudithook(audit)
sys.argv[0]=str(api)
runpy.run_path(str(api),run_name='__main__')"""
    p = subprocess.run([sys.executable, "-I", "-S", "-B", "-c", guard, str(ROOT/"api/leg138.py"), route,
                        *(f"{k}={v}" for k,v in params.items())], check=True,
                       text=True, capture_output=True, cwd=ROOT)
    return json.loads(p.stdout)["rows"]

def one(route, **params):
    result = api(route, **params)
    assert len(result) == 1, (route,params,len(result))
    return result[0]

def smear_check(docs):
    fields = {(r["site"],int(r["column_ordinal"])):r["field_key"] for r in csv_rows("cores/fields.csv")}
    pages = {(r["site"],int(r["pdf_page"])):r for r in csv_rows("cores/pages.csv")}
    rows = unique(csv_rows("cores/smear_sample_rows.csv"), "row_id")
    base = unique(csv_rows("cores/baseline_cells.csv.gz"),"cell_id")
    cells = unique(csv_rows("cores/smear_cells.csv.gz"),"cell_id")
    reviewed = unique(csv_rows("cores/reviewed_cells.csv"),"cell_id")
    assert set(cells)==set(base) and set(reviewed)<=set(cells)
    counts, tokens, page_ids, changed, old_states = Counter(),Counter(),defaultdict(set),0,Counter()
    for ident,c in cells.items():
        b, r = base[ident], rows[c["row_id"]]
        assert c["prior_edition_reading"]==b["edition_reading"] and c["prior_status"]==b["status"] and c["prior_evidence"]==b["reading_evidence"]
        k, v, s=c["field_key"],c["edition_reading"],c["status"]
        sk=(c["site"],int(c["pdf_page"])); p=pages[sk]; y=int(c["page_row"]); x=int(c["column_ordinal"])
        assert (y,x) not in page_ids[sk]; page_ids[sk].add((y,x))
        assert fields[c["site"],x]==k
        assert r[k]==v and r["sample_key"]==c["sample_key"] and docs["IRSmear"+c["site"]]["sha256"]==c["source_sha256"]==p["source_sha256"]
        assert c["source_url"]==p["source_url"] and r["pdf_page"]==c["pdf_page"]
        x0,y0,x1,y1=map(float,(c["x0_pt"],c["y0_pt"],c["x1_pt"],c["y1_pt"]))
        assert x0<x1 and y0<y1 and x0>=0 and y0>=0
        if ident in reviewed:
            assert reviewed[ident]["reading"]==v and c["reading_evidence"]==reviewed[ident]["method"]
        changed+=v!=b["edition_reading"]; old_states[b["status"]]+=1
        if k in ("sample_label","lithology"):
            assert not c["unit"]
            tokens["identifier" if k=="sample_label" else "lithology code"]+=1
        else:
            assert c["unit"]==("m below seafloor" if k=="depth_mbsf" else "%")
            if v in ("", "*", "-"):
                permitted={"":{"no_text_low_ink","visual_blank"},"*":{"visual_trace","source_trace_symbol"},"-":{"visual_dash"}}
                assert s in permitted[v], (ident,s,v)
                tokens[{"":"empty","*":"trace","-":"dash"}[v]]+=1
            else:
                assert Decimal(v).is_finite()
                tokens["numeric literal"]+=1
        counts[s]+=1
    for sk,p in pages.items():
        grid={(y,x) for y in range(1,int(p["printed_rows"])+1) for x in range(1,int(p["printed_columns"])+1)}
        assert page_ids[sk]==grid,sk
    return dict(sites=len(set(k[0] for k in pages)),pages=len(pages),sample_rows=len(rows),cells=len(cells),reviewed=len(reviewed),
                changed_literals=changed,current_statuses=counts,baseline_statuses=old_states,typed_literals=tokens)

def stream_check(docs):
    datasets=unique(csv_rows("media/datasets.csv"),"dataset_id")
    members=list(csv_rows("media/members.csv")); member={(r["source_url"],r["source_sha256"]) for r in members}
    total=0; by_series=Counter(); independent=[];schemas={}
    for ident,d in datasets.items():
        assert HASH.fullmatch(d["source_sha256"]) and d["source_url"]
        if d["doc_id"]:
            p=docs[d["doc_id"]]; assert not d["pdf_page"] or 1<=int(d["pdf_page"])<=int(p["pages"])
        if (d["source_url"],d["source_sha256"]) not in member:
            independent.append(ident)
        has = ROOT/d["header"]
        if has not in schemas:
            schemas[has]=json.loads(has.read_text())["fields"]
        with gzip.open(ROOT/d["data_path"],"rt",encoding="utf-8-sig",newline="") as f:
            t=csv.reader(f,delimiter="\t"); h=next(t); assert schemas[has]==h and h
            i=0
            for i,row in enumerate(t,1):
                assert len(row)==len(h),(ident,i,len(row),len(h))
        assert int(d["rows"])==i,(ident,d["rows"],i)
        total+=i; by_series[d["series"]]+=i
    return dict(datasets=len(datasets),rows=total,schemas=len(schemas),rows_by_series=by_series,
                distribution_members=len(members),datasets_not_in_distributor_member_list=len(independent),
                separately_indexed_series=dict(Counter(datasets[k]["family"] for k in independent)))

def db_check(docs):
    res={}
    for name in ("corpus","science"):
        p=(ROOT/"data"/(name+".sqlite"))
        with sqlite3.connect(p.as_uri()+"?mode=ro&immutable=1",uri=True) as db:
            assert db.execute("PRAGMA integrity_check").fetchall()==[("ok",)]
            out={}
            for t in (("documents","pages","lines","readings") if name=="corpus" else ("datasets","items")):
                out[t]=db.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
            res[name]=out
            if name=="corpus":
                pages=db.execute("SELECT doc_id,count(*),min(pdf_page),max(pdf_page) FROM pages GROUP BY doc_id").fetchall()
                assert set(docs)=={row[0] for row in pages}
                for ident,count,lo,hi in pages:assert int(docs[ident]["pages"])==count==hi and lo==1
            if name=="corpus":
                folios=list(csv_rows("validation/source_checks/vcd_printed_folios.csv"))
                for fol in folios:
                    state=db.execute("SELECT folio,folio_status FROM pages WHERE doc_id=? AND pdf_page=?",(fol["doc_id"],int(fol["pdf_page"]))).fetchone()
                    assert state==(fol["printed_folio"],fol["edition_status"]), (fol,state)
                out["vcd_rotated_folios_checked"]=len(folios)
    return res

def source_receipts(docs, ship_zip):
    tested=[]
    a=one("value",dataset="IR.carbonate_repeat_runs",ordinal=51,field="carbonate_pct")
    b=one("value",dataset="IR.carbonate_repeat_runs",ordinal=52,field="carbonate_pct")
    for v,literal in [(a,"61.67"),(b,"59.75")]:
        assert v["field"]=="carbonate_pct" and v["source_literal"]==v["value"]==literal and v["unit"]=="%"
        assert v["evidence"][0]["pdf_page"]==37 and v["evidence"][0]["printed_folio"]=="301"
        assert v["evidence"][0]["sha256"]==docs["IR11"]["sha256"]
    assert a["record_identifiers"]["sample_row_id"]==b["record_identifiers"]["sample_row_id"]=="IR11.T11:r001"
    assert a["record_identifiers"]["run_record_id"]!=b["record_identifiers"]["run_record_id"]
    samp=one("rows",dataset="IR.carbonate_repeat_samples",sample="IR11.T11:r001")["record"]
    assert samp["sample_label"]=="1H-1,104-106" and samp["reported_hole"]=="846B" and samp["depth_mbsf"]=="1.05"
    tested.append({"case":"independent carbonate runs on one sample","sample_row":samp,"values":[a,b]})
    cells=[]
    for ident,label,unit in [("C01","B-1-01, 5",""),("C02",".05","m below seafloor"),("C18","37","%"),("C19","40","%")]:
        c=one("smear",cell_id="S846.P01.R003."+ident)
        assert c["edition_reading"]==label and c["unit"]==unit and c["evidence"]["printed_folio"]=="669"
        assert c["evidence"]["sha256"]==docs["IRSmear846"]["sha256"] and c["evidence"]["bbox_pt"]
        cells.append(c)
    baseline=one("smear",edition="baseline",cell_id=cells[0]["cell_id"])
    assert baseline["edition_reading"]==cells[0]["prior_edition_reading"]
    tested.append({"case":"smear slide with per-field coordinates, units and status","fields":cells,"sample_baseline":baseline})
    dist=[]
    for ident, member in [("CD","VOLUME/DATA/CHAP39/138150T2.TXT"),("CORRECTED","39_02.txt")]:
        table="SR.C39.TABLE2."+ident
        vals=one("rows",dataset=table,ordinal=1)
        orig=ROOT/"media/native/sr/official"/member; last=vals["evidence"][-1]; assert last["sha256"]==digest(orig)
        src=orig.read_bytes().splitlines()[int(last["first_line"])-1].split()
        assert vals["record"]["values"]["d18o"]==src[-2].decode()=="0.58" and vals["record"]["values"]["d13c"]==src[-1].decode()=="0.19"
        assert vals["evidence"][0]["scope"]=="table_anchor" and vals["evidence"][0]["printed_folio"]=="799"
        sel=api("value",dataset=table,sample="S93/ 791",field="d18o")
        if ident=="CD":
            assert not sel
        else:
            v=sel[0]; assert v["unit"]=="‰" and v["source_literal"]==v["value"]=="0.77" and v["evidence"][-1]["first_line"]==353
            assert b'0.77'==orig.read_bytes().splitlines()[352].split(b'\t')[-2]
        dist.append(dict(version=ident,first_sample=vals,site846_sample=sel))
    tested.append({"case":"published and corrected versions of the same SR table","records":dist})
    model=[one("value",dataset="SHIP.SITE_846.MCD_AGE.846",origin="media",ordinal=19,field=f) for f in ("mcd","age_Ma")]
    assert [(r["source_literal"],r["unit"]) for r in model]==[("342.700","m composite depth"),("10.000","Ma")]
    assert all(r["evidence"][-1]["source_line"]=="19" and r["evidence"][0]["scope"]=="chapter_context_only" for r in model)
    mm=model[0]["evidence"][-1]
    if ship_zip:
        with zipfile.ZipFile(ship_zip) as z:
            data=z.read(next(n for n in z.namelist() if n.endswith("/"+mm["member_path"])))
        assert hashlib.sha256(data).hexdigest()==mm["sha256"] and data.splitlines()[18].split()==[b'342.700',b'10.000']
    tested.append({"case":"separate digital age-model product; edition chapter is contextual","fields":model,"compared_original_zip":bool(ship_zip)})
    link=one("photos",view="links",doc="IRCore846",page=30)
    board=one("photos",core_id="846B30X")
    assert (link["form_id"],link["printed_photo_id"],link["matched_photo_id"])==("846B30X","346B30X","846B30X")
    assert link["label_conflict"]=="1" and link["registration"]=="photographic_feature_match"
    assert link["native_jpeg_sha256"]==board["jpeg_sha256"] and digest(ROOT/board["thumbnail"])==board["thumbnail_sha256"]
    assert (board["native_width"],board["native_height"])==("1798","2700")
    tested.append({"case":"VCD board, disputed printed caption and native color witness","link":link,"color_board":board})
    return tested

def main():
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument("--pdf-dir",type=Path,help="Publisher PDFs named by corpus doc ID")
    a.add_argument("--ship-zip",type=Path,help="ODP138_Sources_Shipboard_CD.zip")
    a.add_argument("--out",type=Path,default=HERE/"data_receipts.json")
    opt=a.parse_args()
    if not __debug__:raise RuntimeError("Assertions must be enabled")
    docs=unique(csv_rows("sources/documents.csv"),"doc_id")
    assert all(HASH.fullmatch(d["sha256"]) and d["url"].startswith("https://") and int(d["pages"])>0 and int(d["bytes"])>0 for d in docs.values())
    for d in docs.values():
        if opt.pdf_dir:
            p=opt.pdf_dir/(d["doc_id"]+".pdf"); assert digest(p)==d["sha256"] and p.stat().st_size==int(d["bytes"])
    result=dict(documents=len(docs),publisher_pdf_hashes_rechecked=len(docs) if opt.pdf_dir else 0,
                sqlite=db_check(docs),smear=smear_check(docs),electronic=stream_check(docs),
                receipts=source_receipts(docs,opt.ship_zip))
    opt.out.write_text(json.dumps(result,indent=2,ensure_ascii=False)+"\n")
    print(f'{opt.out}: {len(result["receipts"])} offline query receipts')

if __name__=="__main__": main()
