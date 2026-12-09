"""One independent, tool-free final response from the original trial's public observations.

The first blind trial remains a non-submission. This is not a resumed SDK session.
No judge, reference solution, new MATLAB computation, or extra provider request.
"""
import argparse, base64, datetime, hashlib, importlib.util, json, os, re
import urllib.error, urllib.request
from pathlib import Path

RUN="48294725304"; PIN="3f938b58d2a55b9aed9164d4b821b8e99d635904"
def digest(b):return hashlib.sha256(b).hexdigest()
def check(b,msg):
    if not b:raise ValueError(msg)
def readj(p):return json.loads(p.read_text(encoding="utf-8"))
def iso():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def observations(first,task):
    hashes=readj(first/"SHA256SUMS.json")
    names={p.relative_to(first).as_posix() for p in first.rglob("*") if p.is_file()}
    check(names==set(hashes)|{"SHA256SUMS.json"} and all(digest((first/k).read_bytes())==v for k,v in hashes.items()),"First artifact integrity check failed")
    m=readj(first/"trial.json");check(str(m["run_id"])==RUN and m["commit"]==PIN and m["status"]=="failed" and not m.get("answer_sha256") and m["stop"]=="Tool limit exceeded","Incorrect primary trial")
    check(digest(task.read_bytes())==m["fixture_sha256"]["TASK.md"],"Incorrect task")
    p=task.read_text(encoding="utf-8").split("## 给模型的任务\n")[1].strip()
    check(digest(p.encode())==m["prompt_sha256"],"Incorrect model prompt")
    tr=readj(first/"tool-trace.json"); ix=readj(first/"runs-index.json");results=[];imgs=[]
    for c in tr:
        if c.get("error") is not False:continue
        if c["tool"] in ("acycle_analyze","acycle_rerun"):
            rid=c["run_id"];check(re.fullmatch(r"[0-9]{8}T[0-9]{6}Z-[0-9a-f]{12}",rid),"Bad run ID")
            root=first/"witness/runs"/rid;r=readj(root/"result.json");slot=ix[rid];name=slot["section_file"]
            check(rid==r["run_id"] and slot["call_id"]==c["id"] and r["status"]=="completed" and r["result"]["backend"]=="matlab" and digest((root/"input.csv").read_bytes())==r["input_sha256"]==m["fixture_sha256"][name],"Source run verification failed")
            results.append({"tool":c["tool"],"file":name,"run_id":rid,"parent_run_id":r.get("parent_run_id"),"input_sha256":r["input_sha256"],
                "operation":r["operation"],"effective_parameters":r["effective_parameters"],"summary":r["summary"],"warnings":r["result"].get("warnings",[])})
        if c["tool"]=="read_image":
            path=Path(c["arguments"]["file_path"]);rid=path.parent.parent.name;name=path.name
            check(rid in ix and name=="evolution.png","Unexpected source image")
            raw=(first/"witness/runs"/rid/"outputs"/name).read_bytes()
            r=readj(first/"witness/runs"/rid/"result.json")
            check(digest(raw)==r["artifact_sha256"]["evolution_png"],"Source image checksum mismatch")
            imgs.append((rid,ix[rid]["section_file"],raw))
    check(len(results)==10 and len(imgs)==2,"Missing original solver observations")
    return p,results,imgs

def main(first,task,out):
    p,results,imgs=observations(first,task)
    key=os.environ.get("OPENAI_API_KEY");check(key and len(key)>=12,"Missing OpenAI test secret")
    stage=out.with_name(out.name+"-staging");stage.mkdir(parents=True,exist_ok=False);check(not out.exists(),"Output exists")
    # Section names, run IDs, whole summaries and plots below come exclusively from the first model's actual calls.
    stats=json.dumps(results,ensure_ascii=False,separators=(",",":"))
    content=[{"type":"input_text","text":p},{"type":"input_text","text":"收尾对照：以下是此前这道题中已经完成的全部 MATLAB 计算摘要（按调用顺序，不挑选峰）和先前查看过的全部图。现在没有工具，也不会有下一轮。请只凭现有证据给出你能支持的最终答复及原题要求的 JSON，不能判断的部分请如实说明。\n"+stats}]
    for rid,label,raw in imgs:
        content.extend([{"type":"input_text","text":label+" / "+rid+" / evolution.png"},{"type":"input_image","image_url":"data:image/png;base64,"+base64.b64encode(raw).decode(),"detail":"high"}])
    body={"model":"gpt-6.2-sol","reasoning":{"effort":"xhigh"},"max_output_tokens":12288,"store":False,
          "instructions":"You are an Acycle scientific assistant. Respond in Chinese, use the supplied MATLAB measurements and be candid about limitations. Do not invent evidence.",
          "input":[{"role":"user","content":content}]}
    encoded=json.dumps(body,ensure_ascii=False,separators=(",",":")).encode()
    meta={"condition":"one independent tool-free finalization; NOT the primary session","source_run_id":RUN,"model":"gpt-6.2-sol","reasoning_effort":"xhigh",
          "started_utc":iso(),"run_id":os.environ.get("GITHUB_RUN_ID"),"commit":os.environ.get("GITHUB_SHA"),"requests":1,"new_matlab_calls":0,
          "available_tools":[],"source_science_run_ids":[r["run_id"] for r in results],"source_images":[[a,b,digest(c)] for a,b,c in imgs],
          "source_prompt_sha256":digest(p.encode()),"observations_sha256":digest(stats.encode()),"request_body_sha256":digest(encoded),"retention_days":1}
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self,*args,**kwargs):return None
    req=urllib.request.Request("https://api.openai.com/v1/responses",data=encoded,headers={"Authorization":"Bearer "+key,"Content-Type":"application/json","User-Agent":"Acycle-Blind01-Finalization/1"},method="POST")
    try:
        with urllib.request.build_opener(NoRedirect()).open(req,timeout=540) as resp:
            meta["http_status"]=resp.status; payload=json.load(resp)
        meta["response_status"]=payload.get("status");meta["served_model"]=payload.get("model");meta["usage"]=payload.get("usage")
        final="".join(part["text"] for item in payload.get("output",[]) if item.get("type")=="message" and item.get("role")=="assistant" for part in item.get("content",[]) if part.get("type")=="output_text")
        check(meta["response_status"]=="completed" and final,"No completed final assistant text")
        (stage/"answer.md").write_bytes(final.encode());meta["answer_sha256"]=digest(final.encode())
        exporter=Path(__file__).resolve().parents[1]/"openai-matlab/blind01/export.py"
        sp=importlib.util.spec_from_file_location("blind_export",exporter);mod=importlib.util.module_from_spec(sp);sp.loader.exec_module(mod)
        sub=mod.extract_submission(final);meta["submission_parsed"]=sub is not None
        if sub is not None:(stage/"submission.json").write_text(json.dumps(sub,indent=2,ensure_ascii=False,allow_nan=False)+"\n")
        meta["status"]="answered"
    except urllib.error.HTTPError as exc:
        meta["status"]="provider_error";meta["http_status"]=exc.code
        try:meta["error_code"]=json.load(exc).get("error",{}).get("code")
        except Exception:pass
    except Exception as exc:
        meta["status"]="incomplete";meta["error_type"]=type(exc).__name__
    meta["finished_utc"]=iso();(stage/"trial.json").write_text(json.dumps(meta,indent=2,ensure_ascii=False)+"\n")
    forbidden=[key.encode(),base64.b64encode(key.encode())]
    generic=re.compile(rb"(?:sk-(?:proj-)?[A-Za-z0-9_-]{16,}|gh[pousr]_[A-Za-z0-9_]{20,}|github_pat_[A-Za-z0-9_]{20,})")
    for f in stage.iterdir():
        raw=f.read_bytes();check(not any(x in raw for x in forbidden) and not generic.search(raw),"Publication blocked by secret scan")
    (stage/"SHA256SUMS.json").write_text(json.dumps({f.name:digest(f.read_bytes()) for f in stage.iterdir()},indent=2)+"\n")
    stage.rename(out);print("Single request:",meta.get("http_status"),"Final text:",meta["status"],"Machine-readable submission:",meta.get("submission_parsed"))
    return 0 if meta["status"]=="answered" else 1

if __name__=="__main__":
    ap=argparse.ArgumentParser();ap.add_argument("first",type=Path);ap.add_argument("task",type=Path);ap.add_argument("out",type=Path);a=ap.parse_args()
    raise SystemExit(main(a.first.resolve(),a.task,a.out))
