from prepare import root,here,take
from pathlib import Path
import json,os,sys,shutil,subprocess as sp
small=os.getenv('STUDIO_WIDTH')=='1280'
body_px=16 if small else 21
name='dsh-acycle-workspace'
dsh=root/'harness/node_modules/.bin/dsh'
home=root/'home'
workspace=take/'workspace'
def install():
    env={**os.environ,'DSH_HOME':str(home)}
    sp.run([str(dsh),'web','--help'],env=env,check=True,stdout=sp.DEVNULL,timeout=100)
    profile=home/'profiles/web'
    pkg=profile/'node_modules'/name
    pkg.mkdir(exist_ok=True,parents=True)
    src={'name':name,'version':'0.7.2-studio.2','license':'GPL-3.0-or-later','type':'module',
        'main':'panel-host.mjs','exports':{'.':'./panel-host.mjs','./client':'./client.js','./session':'./index.mjs','./package.json':'./package.json'},
        'engines':{'node':'>=24.9.0','dsh':'0.2.2-rc.5'},
        'dsh':{'client':{'platform':'web','inject':['@deepseek-ai/dsh-api-remotes','@deepseek-ai/dsh-api-session-controller','@deepseek-ai/dsh-client-ui-conversation']},'bundle':{'patch':'./cordis.patch.yml'}}}
    native={'id':'acycleWorkspace-native','name':name+'/session','config':{
        'python':sys.executable,'demoRoot':str(root),'workspace':str(workspace)}}
    preset={'id':'preset-acycleWorkspace','name':'@deepseek-ai/dsh-agent-preset','config':{
        'id':'acycle-workspace','name':'Acycle','order':0,
        'description':'连接 Acycle 工作区，读取数据并使用当前分析工具。',
        'plugins':[native,{'id':'acycleWorkspace-web','name':'@deepseek-ai/dsh-tool-web',
               'config':{'search':True,'fetch':True,'searchTimeoutMs':50000,'fetchTimeoutMs':35000,'fetchMaxOutputChars':22000}},{'id':'acycleWorkspace-present','name':'@deepseek-ai/dsh-tool-present'}]}}
    (pkg/'package.json').write_text(json.dumps(src))
    (pkg/'cordis.patch.yml').write_text(json.dumps([{'insert':[{'id':'acycleWorkspace-ui','name':name},preset]}],ensure_ascii=False))
    for n in ['index.mjs','capabilities.mjs','papers.mjs','panel-host.mjs','transport.mjs','client.js','attachments.mjs']:
        shutil.copyfile(here/n,pkg/n)
    # Use the official in-app directory picker on all operating systems.
    # A native macOS folder sheet cannot be operated by a web controller.
    (profile/'cordis.patch.yml').write_text(json.dumps([
        {'id':'ui-theme','config':{'fontSize':body_px}},
        {'id':'directory-picker','disabled':True},
        {'id':'workspace-controller','config':{'documentsDirectory':str(root)}},
        {'insert':[
          {'id':'wtc-picker','name':'@deepseek-ai/dsh-host-directory-picker-browse'},
          {'id':'wtc-directory-view','name':'@deepseek-ai/dsh-client-ui-directory-picker-browse'}]}
    ]))
    p=profile/'package.json' 
    config=json.loads(p.read_text())
    config['dependencies'][name]=src['version']
    bundles=config['dsh']['profile']['bundles']
    if name not in bundles:bundles.append(name)
    p.write_text(json.dumps(config))
if __name__=='__main__':install()
