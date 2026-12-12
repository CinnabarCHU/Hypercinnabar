"""Replay the actual public demo results to the provider without desktop access."""
import os, json, http.client, re
from pathlib import Path
def run():
    key = os.environ.get('DEEPSEEK_API_KEY')
    if not key:
        print('Follow-up skipped: no provider')
        return
    root = Path('wtc-evidence')
    data = json.loads((root / 'reading.json').read_text())
    import runpy
    replay=runpy.run_path(str(Path(__file__).parent/'files'/'demo.py'))
    replay['point_context'](data['evidence'])
    # Same presentation.display_markdown format as the host, anonymized location.
    run_id='20261212T071500Z-a1b2c3d4e5f6'
    folder=f'/tmp/Acycle Demo/workspace/.acycle/runs/{run_id}/outputs'
    display='\n\n'.join(('!' if k=='png' else '')+f'[{run_id}: {k}](<{folder}/WTC.{k}>)' for k in ['png','svg','mat','csv'])
    data['evidence']['presentation']={'display_markdown':display,'model_visual_inspection':False}
    spec = json.loads(Path('wtc-schema.json').read_text())
    messages = [{'role':'system', 'content':spec['prompt']},
        {'role':'user', 'content':'请先给我看中国石笋和 LR04 小波相干的参数。'},
        {'role':'assistant','content':'已打开 Acycle 参数窗，等待你修改。'+json.dumps(data['review'],ensure_ascii=False)}]
    report = {}
    def complete(tools=True):
        req = dict(model='deepseek-flash',thinking={'type':'disabled'},messages=messages,max_tokens=1800)
        if tools:
            req['tools']=[{'type':'function','function':dict(name='acycle_wtc_demo',description=spec['description'],parameters=spec['schema'])}]
        c=http.client.HTTPSConnection('api.deepseek.com',timeout=45)
        try:
            c.request('POST','/chat/completions',json.dumps(req),{'Authorization':'Bearer '+key,'Content-Type':'application/json'})
            resp=c.getresponse()
            assert resp.status==200
            choice=json.loads(resp.read())['choices'][0]
            assert choice['finish_reason']!='length'
            return choice['message']
        finally:
            c.close()
    def step(prompt, expected, output):
        messages.append({'role':'user','content':prompt})
        m=complete()
        calls=m['tool_calls'];assert len(calls)==1
        f=calls[0]['function']; args=json.loads(f['arguments'])
        assert f['name']=='acycle_wtc_demo' and args['action']==expected
        if expected=='points':assert args.get('include_plot') is True
        print('Follow-up selected:',expected)
        report[expected]=True
        messages.append(dict(role='assistant',content=m.get('content') or '',tool_calls=calls))
        messages.append(dict(role='tool',tool_call_id=calls[0]['id'],content=json.dumps(output,ensure_ascii=False)))
    initial = list(messages)
    step('我已经在 Acycle 里点了 Run by myself，帮我把刚才的结果拿回来，不要重算。','collect',
         dict(stage='result',executed_by='user',form_closed=True,visible=True))
    messages[:] = initial
    step('我改好了，按窗体当前参数执行，算完关闭参数窗，保留结果图。','execute',
         dict(stage='result',parameters=data['parameters'],changes=data['changes'],form_closed=True,visible=True))
    messages.append(dict(role='assistant',content='已用修改后的设置计算，参数窗已关闭，结果窗保留供你点选。'))
    step('请读我点的 A、B、C、D，给我标记过的 SVG。400 ka 左右是从 23 转到 41 kyr 吗？请对照 355、400、440 ka 两个尺度的 R²，区分观测和可能的机制。','points',data['evidence'])
    reply=complete(False)['content'].strip()
    assert len(reply)>20 and not re.search(r'sk-|https?://|/home/|/Users/',reply,re.I)
    report.update(reply=reply,exact_table=data["evidence"]["comparison_markdown"] in reply,links_copied=display in reply,svg_preserved=folder+'/WTC.svg' in reply and 'sandbox:' not in reply)
    print('Follow-up preserved marked SVG path:',report['svg_preserved'])
    (root/'interpretation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
    print('Follow-up interpretation received:',len(reply))
try:run()
except Exception as exc:print('Follow-up unverified:',type(exc).__name__)
