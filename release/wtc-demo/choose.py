"""One non-streaming DeepSeek tool selection. No API credentials reach the desktop."""
import os,json,http.client
from pathlib import Path
prompt='我准备对中国石笋和 LR04 做小波相干，请先在 Acycle 里展示参数，先不要计算，等我改完。'
spec=json.loads(Path('wtc-schema.json').read_text())
plan={'mode':'controlled','args':{'action':'run','dataset':'china_lr04','review':True}}
key=os.environ.get('DEEPSEEK_API_KEY')
if key:
    c=http.client.HTTPSConnection('api.deepseek.com',timeout=45)
    try:
        body=json.dumps({'model':'deepseek-flash','thinking':{'type':'disabled'},'max_tokens':450,
         'messages':[{'role':'system','content':spec['prompt']},{'role':'user','content':prompt}],
         'tools':[{'type':'function','function':{'name':'acycle_wtc_demo','description':spec['description'],'parameters':spec['schema']}}]})
        c.request('POST','/chat/completions',body,{'Authorization':'Bearer '+key,'Content-Type':'application/json'})
        h=c.getresponse();print('DeepSeek HTTP',h.status)
        if h.status==200:
            f=json.loads(h.read())['choices'][0]['message']['tool_calls'][0]['function']
            a=json.loads(f['arguments'])
            assert a.get('review') is True and f['name']=='acycle_wtc_demo' and a.get('dataset','china_lr04')=='china_lr04' and a.get('action','run')=='run'
            assert not set(a)-set(spec['schema']['properties']) and all(isinstance(v,(bool,int,float)) or v in ('china_lr04','run','parula','jet','turbo','gray','cool','hot') for v in a.values())
            plan={'mode':'deepseek-flash','args':a}
    except Exception as e:print('Provider selection not verified:',type(e).__name__)
    finally:c.close()
print('Tool selection:',plan['mode'])
Path('wtc-plan.json').write_text(json.dumps(plan))
