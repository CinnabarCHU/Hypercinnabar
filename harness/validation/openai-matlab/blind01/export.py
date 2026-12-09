"""Export sealed model answer and allowlisted MATLAB records. No grading or truth."""
import argparse, base64, hashlib, json, os, re, shutil, urllib.parse
from pathlib import Path

def digest(b): return hashlib.sha256(b).hexdigest()
def require(ok,msg):
    if not ok: raise ValueError(msg)
def extract_submission(text):
    def bad(_): raise ValueError("nonfinite JSON")
    dec=json.JSONDecoder(parse_constant=bad); choices={}
    for m in re.finditer(r"\{",text):
        try: val,_=dec.raw_decode(text[m.start():])
        except ValueError: continue
        if isinstance(val,dict) and set(val)=={"A","B"} and all(isinstance(i,dict) for i in val.values()):
            choices[json.dumps(val,sort_keys=True,allow_nan=False)]=val
    return next(iter(choices.values())) if len(choices)==1 else None

def main(private,public):
    key=os.environ.get("OPENAI_API_KEY")
    require(key and len(key)>=12,"Missing OpenAI credential for final scan")
    forbidden=[key,base64.b64encode(key.encode()).decode(),urllib.parse.quote(key,safe="")]
    private=private.resolve(); stage=public.with_name(public.name+"-staging")
    stage.mkdir(parents=True,exist_ok=False);require(not public.exists(),"Output already exists")
    def save(name,value):
        p=stage/name;p.parent.mkdir(parents=True,exist_ok=True)
        p.write_text(json.dumps(value,indent=2,ensure_ascii=False,allow_nan=False)+"\n",encoding="utf-8")
    def readj(p):return json.loads(p.read_text(encoding="utf-8"))
    rp=private/"receipt.json"
    rec=readj(rp) if rp.is_file() else {"status":"not_started","tool_trace":[]}
    if not rp.is_file():
        log=private.parent/"blind-console-private.log"
        if log.is_file():
            lines=[s for s in log.read_text(errors="replace").splitlines() if re.search(r"error|not found|missing|mismatch|refus",s,re.I)]
            msg=" ".join(lines[-3:])[:700]
            for secret in forbidden:msg=msg.replace(secret,"[REDACTED]")
            rec["diagnostic"]=re.sub(r"\bsk-[\w.*-]+","[REDACTED]",msg)
    answer_path=private/"answer.md"; sub=None
    if answer_path.is_file():
        raw=answer_path.read_bytes();require(digest(raw)==rec.get("answer_sha256"),"Frozen answer hash mismatch")
        (stage/"answer.md").write_bytes(raw);sub=extract_submission(raw.decode())
        if sub is not None:save("submission.json",sub)
    cited=set()
    if sub:
        for s in sub.values():
            ids=s.get("run_ids")
            if isinstance(ids,dict):cited.update(v for v in ids.values() if isinstance(v,str))
    wire_path=private/"wire.jsonl"; wire=[json.loads(x) for x in wire_path.read_text().splitlines() if x] if wire_path.is_file() else []
    responses={w["id"]:w.get("status",0) for w in wire if w["kind"]=="response"}
    served={}
    for w in wire:
        if w["kind"]=="served":served[w["id"]]=w
    req=[w for w in wire if w["kind"]=="request"]; settings=[]
    for w in req:
        ts=w.get("tool_schemas",[]); settings.append({"host":w["host"],"path":w["path"],"model":w.get("model"),"effort":w.get("reasoning_effort"),
            "status":responses.get(w["id"],0),"served":{k:v for k,v in served.get(w["id"],{}).items() if k not in ("id","kind")},
            "tool_choice":w["tool_choice"],"budget_reason":w["budget_reason"],"counts_before":w["counts_before"],"max_output_tokens":w["max_output_tokens"],"tool_names":[t["name"] for t in ts],"strict_false":all(t.get("strict") is False for t in ts)})
    reserved={"bash","shell","powershell","web_fetch","web_search","terminal","pty","exec"}
    # Only published Acycle tools and the usual local SDK helpers are permitted.
    allowed_helpers={"working_directory","present","read_image","skill"}
    policy=bool(settings) and all(w["host"]=="api.openai.com" and w["path"]=="/v1/responses" and w["model"]=="gpt-6.2-astra" and w["effort"]=="max"
        and w["strict_false"] and all(n not in reserved and (n.startswith("acycle_") or n in allowed_helpers) for n in w["tool_names"]) for w in settings)
    forced=[i for i,w in enumerate(settings) if w["budget_reason"] and 200<=w["status"]<300]
    policy=policy and len(settings)<=24 and len(forced)<=1 and (not forced or forced==[len(settings)-1]) and all(not w["budget_reason"] or w["tool_choice"]=="none" for w in settings)
    save("wire-settings.json",settings);trace=rec["tool_trace"];save("tool-trace.json",trace)
    source={n:h for n,h in rec.get("fixture_sha256",{}).items() if n.endswith(".csv")}
    runs={}; notes=[]; used=0
    scientific=[c for c in trace if c.get("tool") in ("acycle_analyze","acycle_rerun") and c.get("error") is False]
    for call in sorted(scientific,key=lambda c:c.get("run_id","") not in cited):
        rid=call.get("run_id")
        if rid in runs:continue
        if not isinstance(rid,str) or not re.fullmatch(r"[0-9]{8}T[0-9]{6}Z-[a-f0-9]{12}",rid):
            notes.append("Successful scientific tool did not expose a regular run ID.");continue
        folder=private/"workspace"/".acycle"/"runs"/rid
        def valid(src):
            return src.is_file() and not src.is_symlink() and src.resolve().is_relative_to(folder.resolve()) and folder.resolve().is_relative_to(private/"workspace")
        journal=folder/"result.json"
        try:
            require(valid(journal) and journal.stat().st_size<2000000,"Missing or oversized result")
            r=readj(journal);require(r["run_id"]==rid and r["status"]=="completed" and r["result"]["backend"]=="matlab","Not a completed MATLAB record")
            input_hash=r["input_sha256"];orig=next((k for k,v in source.items() if v==input_hash),None)
            runs[rid]={"tool":call["tool"],"call_id":call["id"],"section_file":orig,"operation":r["operation"],
                "matlab_release":r["provenance"]["matlab_release"],"coordinate_range":r["effective_parameters"].get("coordinate_range"),
                "effective_parameters":r["effective_parameters"],"peaks":r["summary"].get("peaks",[]),"cited":rid in cited,"witness":False}
            if not orig or r["operation"]!="analyze":continue
            rawfile=folder/"input.csv";spec=folder/"outputs"/"spectrum_robust.csv"
            require(valid(rawfile) and valid(spec),"Incomplete spectrum witness")
            require(spec.stat().st_size<=48*1024**2 and used+spec.stat().st_size<=160*1024**2,"Spectrum witness exceeds export budget")
            require(digest(rawfile.read_bytes())==input_hash and digest(spec.read_bytes())==r["artifact_sha256"]["robust_spectrum_csv"],"MATLAB witness hash mismatch")
            out=stage/"witness"/"runs"/rid;(out/"outputs").mkdir(parents=True)
            for f in (journal,rawfile,spec):shutil.copyfile(f,out/f.relative_to(folder))
            used+=spec.stat().st_size;runs[rid]["witness"]=True
            for label in ("spectrum","evolution"):
                fig=folder/"outputs"/(label+".png")
                if ((rid in cited and label=="spectrum") or label=="evolution") and valid(fig) and fig.stat().st_size<2*1024**2 and digest(fig.read_bytes())==r["artifact_sha256"].get(label+"_png"):
                    shutil.copyfile(fig,out/"outputs"/fig.name)
        except (KeyError,ValueError,OSError,StopIteration) as exc:notes.append(rid+": "+str(exc)[:240])
    save("runs-index.json",runs)
    meta={k:rec[k] for k in ("status","started_utc","finished_utc","sdk","plugin_sha256","session_id","model","reasoning_effort","tool_budget","final_turns","finish_reason","fixture_sha256","prompt_sha256","answer_sha256","diagnostic","stop") if k in rec}
    meta.update(run_id=os.environ.get("GITHUB_RUN_ID"),commit=os.environ.get("GITHUB_SHA"),artifact_retention_days=1,wire_verified=policy,
        submission_mode=("reserved_same_session" if forced else "natural_same_session") if rec.get("status")=="answered" else "no_final",
        openai_requests=len(req),http_2xx=sum(200<=w["status"]<300 for w in settings),tool_calls=len(trace),tool_errors=sum(bool(c.get("error")) for c in trace),
        submission_parsed=sub is not None,cited_runs_with_witness=sorted(rid for rid,r in runs.items() if rid in cited and r["witness"]),
        witness_notes=notes,truth_available_to_runner=False,raw_session_logs_exported=False)
    save("trial.json",meta)
    pattern=re.compile(rb"(?:sk-(?:proj-)?[A-Za-z0-9_-]{16,}|gh[pousr]_[A-Za-z0-9_]{20,}|github_pat_[A-Za-z0-9_]{20,}|-----BEGIN [A-Z ]*PRIVATE KEY-----)")
    files=[p for p in stage.rglob("*") if p.is_file()]
    for f in files:
        b=f.read_bytes()
        require(not any(x.encode() in b for x in forbidden) and not pattern.search(b),"Credential scan blocked all publication")
    save("security-check.json",{"scan":"passed","files_checked":len(files),"raw_session_logs_exported":False})
    save("SHA256SUMS.json",{p.relative_to(stage).as_posix():digest(p.read_bytes()) for p in sorted(stage.rglob("*")) if p.is_file()})
    stage.rename(public)
    print("Frozen final answer:",bool(meta.get("answer_sha256")),"; successful provider responses:",meta["http_2xx"],"; MATLAB records:",len(runs))
    return 0 if rec.get("status")=="answered" and policy and meta["http_2xx"]>0 else 1

if __name__=="__main__":
    ap=argparse.ArgumentParser();ap.add_argument("private",type=Path);ap.add_argument("public",type=Path);a=ap.parse_args()
    raise SystemExit(main(a.private,a.public))
