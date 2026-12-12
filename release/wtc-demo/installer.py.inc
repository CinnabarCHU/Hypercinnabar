def package_bundle(settings,root=ROOT):
    native={'id':'wtcdemo6-native','name':PACKAGE,'config':{
        'python':settings['python'],'demoRoot':str(root),'workspace':settings['workspace']}}
    preset={'id':'preset-wtcdemo6','name':'@deepseek-ai/dsh-agent-preset','config':{
        'id':'acycle-wtc-demo6','name':'Acycle Demo 6','order':0,
        'description':'Acycle Agent Toolkit · 参数交接 · 小波相干 · CIP 岩芯定年',
        'plugins':[native,{'id':'wtcdemo6-present','name':'@deepseek-ai/dsh-tool-present'},
            {'id':'wtcdemo6-ask','name':'@deepseek-ai/dsh-tool-ask-user'}]}}
    metadata={'name':PACKAGE,'version':PACKAGE_VERSION,'license':'GPL-3.0-or-later',
        'type':'module','main':'index.mjs','exports':{'.':'./index.mjs','./package.json':'./package.json'},
        'engines':{'node':'>=24.9.0','dsh':' || '.join(SUPPORTED)},
        'dsh':{'bundle':{'patch':'./cordis.patch.yml'}},'acycleLightAddon':{'root':str(root),'sourceVersion':'0.7.2-3'}}
    entries={'package.json':json.dumps(metadata,ensure_ascii=False).encode(),
        'cordis.patch.yml':json.dumps([{'insert':[preset]}],ensure_ascii=False,indent=2).encode()}
    for n in ('index.mjs','attachments.mjs','LICENSE'):entries[n]=(root/n).read_bytes()
    buf=io.BytesIO()
    with gzip.GzipFile(fileobj=buf,mode='wb',mtime=0,filename='') as gz:
        with tarfile.open(fileobj=gz,mode='w') as tar:
            for n,b in entries.items():
                item=tarfile.TarInfo('package/'+n);item.size=len(b);item.mode=0o644
                tar.addfile(item,io.BytesIO(b))
    content=buf.getvalue()
    path=root/'state'/(PACKAGE+'-'+PACKAGE_VERSION+'-'+sha(content)[:16]+'.tgz')
    path.write_bytes(content)
    write_json(root/'state/native-plugin.json',native)
    return path


def prepare(args,root=ROOT):
    if sys.version_info < (3,11):raise ValueError('请使用 Python 3.11 或更新版本。')
    previous=root/'state/settings.json'
    old=configured(root) if previous.exists() else {}
    matlab=choose(args.matlab or old.get('matlab'),
                  [Path('/Applications/MATLAB_R2024a.app/bin/matlab')],
                  'MATLAB 可执行文件，例如 /Applications/MATLAB_R2024a.app/bin/matlab',args.interactive)
    if not matlab.is_file() or not os.access(matlab,os.X_OK):raise ValueError('找不到可执行的 MATLAB：'+str(matlab))
    unpack(root)
    upstream=root/'runtime/acycle/upstream'
    (upstream/'acycle/doc').mkdir(exist_ok=True)
    for source in ['master','acycle']:
        (upstream/source/'code/package/wavelet/.cache').mkdir(exist_ok=True)
    workspace=Path(args.workspace or old.get('workspace') or root/'workspace').expanduser().resolve()
    workspace.mkdir(parents=True,exist_ok=True)
    for f in (root/'inputs').glob('*'):
        if f.suffix not in ('.txt','.tif'):continue
        path=workspace/f.name
        if path.exists() and (path.is_symlink() or path.read_bytes()!=f.read_bytes()):
            raise ValueError('为保留已有记录，请使用空白演示目录：'+str(path))
        if not path.exists():shutil.copyfile(f,path)
    settings={**old,'matlab':str(matlab),'workspace':str(workspace),'root':str(root),'python':sys.executable}
    write_json(previous,settings)
    print('演示插件已准备：',package_bundle(settings,root))
    return settings
