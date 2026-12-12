"""Optional paid cue check; only public participant-facing numbers leave this job."""
import json,os,http.client
from pathlib import Path
spec=json.loads(Path('wtc-schema.json').read_text())
d=Path('wtc-evidence')
data=spec['rendered'] if 'rendered' in spec else json.loads((d/'case1.json').read_text())
key=os.environ.get('DEEPSEEK_API_KEY')
if not key:print('Model unavailable');raise SystemExit
tools=[dict(type='function',function=dict(name=n,description=spec[a],parameters=spec[b])) for n,a,b in (
 ('acycle_cip1','coreDescription','coreSchema'),('acycle_wtc_demo','description','schema'))]
messages=[dict(role='system',content=spec['prompt']),dict(role='user',content='用 Acycle 分析第一代 CIP Case 1 的岩芯照片。请用默认设置比较 23 和 41 kyr 两种解释，另用长波作 405 kyr 交叉核对。给我五个指定深度的浮动年龄，别查标准答案。')]
def ask(select):
    c=http.client.HTTPSConnection('api.deepseek.com',timeout=55)
    try:
        request=dict(model='deepseek-flash',thinking={'type':'disabled'},max_tokens=250 if select else 1200,messages=messages)
        if select:request.update(tools=tools)
        c.request('POST','/chat/completions',json.dumps(request),{'Authorization':'Bearer '+key,'Content-Type':'application/json'})
        r=c.getresponse();print('Model status:',r.status)
        if r.status!=200:raise ValueError('unavailable')
        return json.loads(r.read())['choices'][0]['message']
    finally:c.close()
try:
    msg=ask(True);call=msg['tool_calls'][0];fn=call['function'];args=json.loads(fn['arguments'])
    valid=fn['name']=='acycle_cip1' and len(msg['tool_calls'])==1 and isinstance(args,dict) and all(k in {'channel','first_kyr','second_kyr','choose_period','show_result','probe_m'} and v=={'channel':'luma','first_kyr':23,'second_kyr':41,'choose_period':False,'show_result':True,'probe_m':0}[k] for k,v in args.items())
    print('Compatible with measured default:',valid)
    if valid:
        messages.extend([dict(role='assistant',content=None,tool_calls=[call]),dict(role='tool',tool_call_id=call['id'],content=json.dumps(data))])
        answer=ask(False)['content']
        assert key not in answer and 'sk-' not in answer
        (d/'reply.json').write_text(json.dumps(dict(function='acycle_cip1',args=args,answer=answer),ensure_ascii=False,indent=2))
except Exception as exc:print('Selection or reply unavailable:',type(exc).__name__)
