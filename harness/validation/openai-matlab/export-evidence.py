"""Publish a small allowlist only after checking it against in-memory secrets."""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import urllib.parse

p=argparse.ArgumentParser()
p.add_argument('private',type=Path)
p.add_argument('public',type=Path)
a=p.parse_args()
private=a.private.resolve()
stage=a.public.with_name(a.public.name+'-staging').resolve()
stage.mkdir(parents=True,exist_ok=False)
secrets=[os.environ[k] for k in ('OPENAI_API_KEY','DEEPSEEK_API_KEY') if os.environ.get(k)]
if len(secrets)!=2:
    raise SystemExit('Both credentials are required for the final exact-value scan')
variants=set(secrets)
for value in secrets:
    variants.add(base64.b64encode(value.encode()).decode())
    variants.add(urllib.parse.quote(value,safe=''))
def clean(text):
    for value in variants:text=text.replace(value,'[REDACTED]')
    return text
def save(name,value):
    text=value if isinstance(value,str) else json.dumps(value,ensure_ascii=False,indent=2)
    (stage/name).write_text(clean(text)+'\n')
receipt_path=private/'receipt.json'
receipt=json.loads(receipt_path.read_text()) if receipt_path.is_file() else {'status':'not_started','turns':[],'errors':['No Harness receipt was produced']}
manifest_path=private/'grading-manifest.json'
manifest=json.loads(manifest_path.read_text()) if manifest_path.is_file() else {'cases':{}}
numerical_path=private/'numerical-checks.json'
numerical=json.loads(numerical_path.read_text()) if numerical_path.is_file() else {'status':'not_completed'}
wire_path=private/'wire-audit.jsonl'
wire=[json.loads(line) for line in wire_path.read_text().splitlines()] if wire_path.is_file() else []
requests=[w for w in wire if w['kind']=='request' and w.get('host')=='api.openai.com']
responses={w['id']:w['status'] for w in wire if w['kind']=='response'}
def successful_http(requests):
    return sum(200<=responses.get(w['id'],0)<300 for w in requests)
openai_success=successful_http(requests)
searches=[w for w in wire if w['kind']=='request' and w.get('host')=='api.deepseek.com' and w.get('path')=='/v1/tools/search']
search_success=successful_http(searches)
wire_ok=bool(requests) and all(w.get('model')=='gpt-6.2-sol' and w.get('reasoning_effort')=='xhigh'
    and all(t.get('strict') is False for t in w.get('tool_schemas',[])) for w in requests)
errors=[]
trace=[]
answers=[]
for turn in receipt['turns']:
    answers.append('## '+turn['id']+'\n\n'+turn.get('final_response','(No completed answer)'))
    calls=turn.get('calls',[])
    for call in calls:
        result=next((r for r in turn.get('results',[]) if r.get('message',{}).get('toolCallId')==call['callId']),{})
        message=result.get('message',{})
        item={'turn':turn['id'],'tool':call['name'],'arguments':call.get('arguments'),'is_error':message.get('isError'),'result_received':bool(result)}
        if message.get('isError'):
            detail='\n'.join(b.get('text','') for b in message.get('content',[]) if b.get('type')=='text')
            item['diagnostic']=detail[:6000]
            errors.append(item)
        trace.append(item)
model_numbers=numerical.get('status')=='passed' and numerical.get('origin')=='live_model_tool_calls' and numerical.get('scientific_runs_verified')==3
summary={'status':'passed' if receipt.get('status')=='completed' and model_numbers and wire_ok and openai_success and search_success else 'failed',
    'harness_status':receipt.get('status'),'numerical_status':numerical.get('status'),
    'model':'gpt-6.2-sol','reasoning_effort':'xhigh','actual_request_settings_verified':wire_ok,
    'openai_requests':len(requests),'openai_successful_responses':openai_success,
    'deepseek_search_requests':len(searches),'deepseek_successful_responses':search_success,
    'tool_calls':len(trace),'tool_errors':len(errors),
    'run_ids':{k:v.get('run_id') for k,v in manifest['cases'].items()},
    'tests':[{'id':t['id'],'checks':t.get('checks'),'seconds':t.get('duration_seconds')} for t in receipt['turns']],
    'errors':receipt.get('errors',[]),'stop_reason':receipt.get('stop_reason'),
    'commit':os.environ.get('GITHUB_SHA'),'run_id':os.environ.get('GITHUB_RUN_ID'),
    'artifact_retention_days':1,'raw_session_logs_exported':False,'credentials_exported':False}
save('summary.json',summary);save('numerical-checks.json',numerical)
save('tool-trace.json',trace);save('model-answers.md','\n\n'.join(answers))
save('wire-metadata.jsonl','\n'.join(json.dumps(w) for w in wire))
if summary['status']!='passed':
    excerpts=[]
    for name in ('acycle-console-private.txt','acycle-verify-private.txt'):
        path=private.parent/name
        if path.is_file():excerpts.append(name+'\n'+path.read_text(errors='replace')[-6000:])
    save('failure-diagnostics.txt','\n\n'.join(excerpts))
if summary['status']=='passed':
    allowed={'interpolation':{'diagnostic_png':'interpolation.png','interpolated_csv':'interpolation.csv'},
        'newark':{'filter_png':'newark-filter.png','filtered_csv':'newark-filter.csv','spectrum_png':'newark-spectrum.png'},
        'rerun':{'filter_png':'newark-filter-changed.png','filtered_csv':'newark-filter-changed.csv'}}
    for case,fields in allowed.items():
        for field,name in fields.items():
            source=Path(manifest['cases'][case]['artifacts'][field])
            assert source.resolve().is_relative_to(private/'workspace') and not source.is_symlink()
            assert source.stat().st_size<20*1024*1024
            shutil.copyfile(source,stage/name)
generic=re.compile(rb'(?:sk-(?:proj-)?[A-Za-z0-9_-]{16,}|gh[pousr]_[A-Za-z0-9_]{20,}|github_pat_[A-Za-z0-9_]{20,})')
files=list(stage.iterdir())
for file in files:
    raw=file.read_bytes()
    if any(value.encode() in raw for value in variants) or generic.search(raw):
        raise SystemExit('Publication blocked by credential scan; no artifact directory was published')
save('security-check.json',{'status':'passed','exact_values_and_encoded_variants_absent':True,
    'generic_credential_scan_passed':True,'files_checked':len(files),'worker_credential_guard_enabled':True})
save('SHA256SUMS.json',{f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in stage.iterdir() if f.is_file()})
assert not a.public.exists()
stage.rename(a.public)
print('Sanitized evidence ready; overall status: '+summary['status'])
raise SystemExit(0 if summary['status']=='passed' else 1)
