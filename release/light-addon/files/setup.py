"""Configure a removable Acycle add-on for an existing official macOS app."""
from __future__ import annotations

import argparse
import gzip
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import venv
import zipfile

ROOT = Path(__file__).resolve().parent
PACKAGE = 'dsh-acycle'
PACKAGE_VERSION = '0.7.2-light.3'
SUPPORTED = ('0.2.1-rc.3', '0.2.2-rc.5')


def read_json(path):
    return json.loads(path.read_text(encoding='utf-8'))


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + '.tmp')
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    temporary.replace(path)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def run(arguments, **kwargs):
    return subprocess.run([str(x) for x in arguments], check=True, **kwargs)


def relative_path(name):
    path = PurePosixPath(name)
    if not path.parts or path.is_absolute() or '..' in path.parts or '\\' in name:
        raise ValueError('Unsafe payload path: ' + name)
    return path


def unpack(root=ROOT):
    distribution = read_json(root / 'DISTRIBUTION.json')
    payload = root / 'payload.zip'
    if sha(payload.read_bytes()) != distribution['payload_sha256']:
        raise ValueError('payload.zip 校验失败，请重新下载。')
    target = root / 'runtime'
    with zipfile.ZipFile(payload) as archive:
        manifest = json.loads(archive.read('manifest.json'))
        for name in manifest['files']:
            relative_path(name)
        if target.exists():
            for name, info in manifest['files'].items():
                path = target / name
                if not path.is_file() or sha(path.read_bytes()) != info['sha256']:
                    raise ValueError('已有计算文件被改动或缺失，保留现场，不覆盖：' + str(path))
            return manifest
        with tempfile.TemporaryDirectory(prefix='.unpack-', dir=root) as temporary:
            stage = Path(temporary) / 'runtime'
            stage.mkdir()
            for name, info in manifest['files'].items():
                data = archive.read('objects/' + info['sha256'])
                if len(data) != info['bytes'] or sha(data) != info['sha256']:
                    raise ValueError('Payload object checksum mismatch: ' + name)
                path = stage / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)
            stage.replace(target)
    return manifest


def python_environment(root=ROOT):
    directory = root / '.venv'
    marker = directory / 'ACYCLE_ADDON_OWNED'
    if directory.exists() and not marker.is_file():
        raise ValueError('已有 .venv 不属于此安装器；请将接入包解压到一个新目录。')
    directory.mkdir(exist_ok=True)
    marker.write_text('Managed only by the Acycle light add-on.\n')
    executable = directory / 'bin/python'
    if not executable.is_file():
        venv.EnvBuilder(with_pip=True).create(directory)
    wheel = root / 'runtime/packages/acycle_deepseek-0.7.2-py3-none-any.whl'
    run([executable, '-I', '-m', 'pip', '--isolated', 'install', '--no-index',
         '--no-deps', '--disable-pip-version-check', wheel])
    return executable


def choose(value, defaults, message, interactive):
    if value:
        return Path(value).expanduser().absolute()
    existing = [str(p) for p in defaults if p.exists()]
    default = existing[0] if len(existing) == 1 else None
    if interactive:
        print(message)
        if existing:
            print('检测到：\n  ' + '\n  '.join(existing))
        answer = input(('回车采用 ' + default + '；或输入完整路径：') if default else '输入完整路径：').strip()
        if answer:
            return Path(answer).expanduser().absolute()
    if default:
        return Path(default)
    raise ValueError(message + '；请使用命令行参数指定。')


def configured(root=ROOT):
    settings = read_json(root / 'state/settings.json')
    if settings['root'] != str(root):
        raise ValueError('配置后目录被移动。请先移除旧插件，再重新配置。')
    return settings


def package_bundle(settings, root=ROOT):
    native = {'id': 'acycle-native', 'name': PACKAGE, 'config': {
        'python': str(root / 'bin/acycle-python'),
        'workspace': settings['workspace'], 'menuRoot': str(root / 'runtime/menu'),
        'acycleRoot': str(root / 'runtime/menu/upstream/master'),
        'matlabExecutable': settings['matlab'], 'backend': 'local',
        'guiSession': str(root / 'state/gui-not-open')}}
    preset = {'id': 'preset-acycle', 'name': '@deepseek-ai/dsh-agent-preset', 'config': {
        'id': 'acycle', 'name': 'Acycle MATLAB', 'order': 0,
        'description': 'Acycle 3.1.1 — local MATLAB and removable light add-on',
        'plugins': [native,
            {'id': 'acycle-skill-reader', 'name': '@deepseek-ai/dsh-tool-skill'},
            {'id': 'acycle-file-reader', 'name': '@deepseek-ai/dsh-tool-fs',
             'config': {'read': True, 'readImage': True, 'write': False, 'edit': False}},
            {'id': 'acycle-present', 'name': '@deepseek-ai/dsh-tool-present'},
            {'id': 'acycle-web', 'name': '@deepseek-ai/dsh-tool-web',
             'config': {'search': True, 'fetch': True, 'searchTimeoutMs': 60000}},
            {'id': 'acycle-ask-user', 'name': '@deepseek-ai/dsh-tool-ask-user'}]}}
    source = root / 'runtime/packages/dsh-acycle-0.7.2.tgz'
    target = root / ('state/dsh-acycle-' + PACKAGE_VERSION + '.tgz')
    temporary = target.with_suffix('.tmp')
    with tarfile.open(source, 'r:gz') as archive, temporary.open('wb') as out:
        with gzip.GzipFile(fileobj=out, mode='wb', mtime=0, filename='') as compressed:
            with tarfile.open(fileobj=compressed, mode='w') as rebuilt:
                for item in archive.getmembers():
                    relative_path(item.name)
                    if not item.isfile():
                        continue
                    data = archive.extractfile(item).read()
                    if item.name == 'package/package.json':
                        metadata = json.loads(data)
                        metadata['version'] = PACKAGE_VERSION
                        metadata['acycleLightAddon'] = {'root': str(root), 'sourceVersion': '0.7.2'}
                        data = (json.dumps(metadata, ensure_ascii=False, indent=2) + '\n').encode()
                    elif item.name == 'package/cordis.patch.yml':
                        data = (json.dumps([{'insert': [preset]}], ensure_ascii=False, indent=2) + '\n').encode()
                    info = tarfile.TarInfo(item.name)
                    info.size, info.mode, info.mtime = len(data), 0o644, 0
                    rebuilt.addfile(info, io.BytesIO(data))
    temporary.replace(target)
    # A new local configuration needs a new file: dependency reference so pnpm
    # cannot reuse an older cached archive with the same version and path.
    addressed = target.with_stem(target.stem + '-' + sha(target.read_bytes())[:16])
    if not addressed.exists():
        shutil.copyfile(target, addressed)
    write_json(root / 'state/native-plugin.json', native)
    write_json(root / 'state/mcp-server.json', {'mcpServers': {'acycle': {
        'command': str(root / 'bin/acycle-python'),
        'args': ['-m', 'acycle_deepseek.mcp', '--workspace', settings['workspace']]}}})
    return addressed


def prepare(args, root=ROOT):
    if sys.version_info < (3, 11):
        raise ValueError('请使用 Python 3.11 或更新版本；建议 3.12 / 3.13。')
    previous = root / 'state/settings.json'
    old = configured(root) if previous.exists() else {}
    matlab = choose(args.matlab or old.get('matlab'),
                    [Path('/Applications/MATLAB_R2024a.app/bin/matlab')],
                    '请选择本机 MATLAB 可执行文件（例如 /Applications/MATLAB_R2024a.app/bin/matlab）',
                    args.interactive)
    if not matlab.is_file() or not os.access(matlab, os.X_OK):
        raise ValueError('MATLAB 可执行文件不存在或不可执行：' + str(matlab))
    print('核验并展开计算代码和天文解数据……', flush=True)
    unpack(root)
    python_environment(root)
    workspace = Path(args.workspace or old.get('workspace') or root / 'workspace').expanduser().resolve()
    seed = not workspace.exists() and not args.workspace and not old.get('workspace')
    workspace.mkdir(parents=True, exist_ok=True)
    if seed:
        for sample in (root / 'runtime/study').iterdir():
            if sample.is_file():
                shutil.copyfile(sample, workspace / sample.name)
    copy_newark(root / 'Newark_Demo', workspace / 'Newark_Demo')
    settings = {**old, 'root': str(root), 'workspace': str(workspace), 'matlab': str(matlab),
                'python': str(root / '.venv/bin/python')}
    write_json(previous, settings)
    (root / 'bin').mkdir(exist_ok=True)
    wrapper = root / 'bin/acycle-python'
    wrapper.write_text('#!/bin/sh\nset -e\nroot=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd -P)\n'
                       'exec "$root/.venv/bin/python" -I "$root/addon_bridge.py" "$@"\n')
    wrapper.chmod(0o755)
    package_bundle(settings, root)
    print('本地准备完成。Python 包离线安装在 ' + str(root / '.venv'))
    return settings


def copy_newark(source, destination):
    if not source.is_dir():
        return
    files = [(p, destination / p.relative_to(source)) for p in source.rglob('*') if p.is_file()]
    for original, target in files:
        if target.exists() and (not target.is_file() or target.read_bytes() != original.read_bytes()):
            raise ValueError('保留已有 Newark 文件，请换一个目录或先备份：' + str(target))
    for original, target in files:
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.exists():
            shutil.copyfile(original, target)


def host(args, settings, root=ROOT, require_supported=True):
    if sys.platform != 'darwin':
        raise ValueError('官方 App 的自动接入仅支持 macOS；prepare/check 可在其他系统运行。')
    app = choose(args.app or settings.get('app'),
                 [Path('/Applications/DeepSeek Harness.app'), Path.home() / 'Applications/DeepSeek Harness.app'],
                 '请选择已安装的官方 DeepSeek Harness.app', args.interactive)
    cli = app / 'Contents/Resources/runtime/cli/bin/dsh'
    if not cli.is_file():
        raise ValueError('找不到官方 App 内置 dsh，请确认 App 路径和版本：' + str(cli))
    processes = subprocess.check_output(['/bin/ps', '-axo', 'command'], text=True)
    if any(str(app / 'Contents/MacOS') in line or str(app / 'Contents/Frameworks') in line
           for line in processes.splitlines()):
        raise ValueError('请先在官方 Harness 中按 Cmd+Q 完全退出，然后再次运行；不会强行结束你的任务。')
    home = Path(args.dsh_home or settings.get('dsh_home') or os.environ.get('DSH_HOME', '~/.dsh')).expanduser().resolve()
    environment = {**os.environ, 'DSH_HOME': str(home)}
    output = subprocess.check_output([str(cli), '--version'], env=environment, text=True)
    versions = re.findall(r'(?<![\w.])\d+\.\d+\.\d+(?:-[\w.-]+)?', output)
    if not versions:
        raise ValueError('无法识别官方 App 的内置 Harness 版本：' + output.strip())
    version = versions[-1]
    if require_supported and version not in SUPPORTED:
        raise ValueError('当前 Harness 为 ' + version + '；此插件仅支持 ' + ' / '.join(SUPPORTED)
                         + '。没有改动 App 或其配置。请提供这个版本号以便适配；不建议为此降级。')
    profile = home / 'profiles/desktop'
    if not (profile / 'package.json').is_file():
        raise ValueError('请先启动一次官方 App 以初始化 desktop profile，完全退出后再试。目录：' + str(profile))
    settings.update(app=str(app), dsh_home=str(home), harness_version=version)
    return cli, environment, profile


def installed_package(profile):
    path = profile / 'node_modules/dsh-acycle/package.json'
    return read_json(path) if path.is_file() else None


def assert_owned(profile, root=ROOT):
    manifest = read_json(profile / 'package.json')
    present = PACKAGE in manifest.get('dependencies', {}) or PACKAGE in manifest.get('devDependencies', {})
    metadata = installed_package(profile)
    if present or metadata:
        if not metadata or metadata.get('acycleLightAddon', {}).get('root') != str(root):
            raise ValueError('已存在另一份 dsh-acycle。为保留其配置，请先用官方插件管理器处理；本脚本未替换它。')
        return metadata
    return None


def install(args, root=ROOT):
    # Check the host and ownership before unpacking/installing or touching its profile.
    settings = configured(root) if (root / 'state/settings.json').exists() else {}
    cli, env, profile = host(args, settings, root)
    owned = assert_owned(profile, root)
    prior_patch = (profile / 'cordis.patch.yml').read_bytes() if (profile / 'cordis.patch.yml').exists() else None
    if not owned and prior_patch and any(token in prior_patch for token in (b'preset-acycle', b'acycle-native')):
        raise ValueError('用户 patch 已含 Acycle 配置；请先确认旧配置，避免覆盖新插件的本机路径。')
    settings = {**prepare(args, root), **{k: settings[k] for k in ('app', 'dsh_home', 'harness_version')}}
    write_json(root / 'state/settings.json', settings)
    package = package_bundle(settings, root)
    # Only the official package manager writes the profile, under its own lock.
    run([cli, 'plugin', '--profile', 'desktop', 'add', package], env=env, cwd=root)
    metadata = assert_owned(profile, root)
    if not metadata or metadata['version'] != PACKAGE_VERSION:
        raise ValueError('官方包管理器返回后未找到预期插件，请查看上方诊断。')
    with tarfile.open(package) as archive:
        expected_patch = archive.extractfile('package/cordis.patch.yml').read()
    if (profile / 'node_modules/dsh-acycle/cordis.patch.yml').read_bytes() != expected_patch:
        raise ValueError('已安装的本机路径与生成的插件不一致，请查看官方包管理器缓存诊断。')
    current_patch = (profile / 'cordis.patch.yml').read_bytes() if (profile / 'cordis.patch.yml').exists() else None
    if current_patch != prior_patch:
        raise ValueError('官方管理器运行期间用户 patch 发生变化；请检查。安装器没有写入该文件。')
    write_json(root / 'state/install-receipt.json', {'package': PACKAGE, 'version': PACKAGE_VERSION,
               'profile': str(profile), 'root': str(root), 'harness_version': settings['harness_version']})
    print('接入完成。重新打开官方 Harness，选择 Acycle MATLAB。')
    print('请新建会话以加载网页搜索和抓取工具；搜索鉴权沿用官方 App 设置。')
    print('要操作图形界面，请再双击 Open-Acycle.command。批处理可直接使用本机 MATLAB。')


def remove(args, root=ROOT):
    settings = read_json(root / 'state/settings.json')
    owner = Path(settings['root'])
    # Uninstall remains possible after the host has upgraded.
    cli, env, profile = host(args, settings, root, require_supported=False)
    metadata = assert_owned(profile, owner)
    if metadata:
        run([cli, 'plugin', '--profile', 'desktop', 'remove', PACKAGE], env=env, cwd=root)
        if assert_owned(profile, owner):
            raise ValueError('插件仍存在，请查看官方包管理器诊断。')
    (root / 'state/install-receipt.json').unlink(missing_ok=True)
    print('Acycle 插件已移除。计算结果、Python 环境和本目录仍保留；备份结果后可自行删除整个目录。')


def check(root=ROOT):
    settings = configured(root)
    manifest = unpack(root)
    request = json.dumps({'action': 'schemas'})
    output = run([root / 'bin/acycle-python', '-m', 'acycle_deepseek.harness_bridge'],
                 input=request, capture_output=True, text=True)
    schemas = json.loads(output.stdout)
    names = [item['function']['name'] for item in schemas]
    required = {'acycle_gui_inspect', 'acycle_analyze', 'acycle_tune', 'acycle_compare'}
    if manifest.get('transport_patch') in ('chronology-1', 'chronology-1a'):
        required.add('acycle_report_age_model')
    if len(names) != len(set(names)) or not required.issubset(names):
        raise ValueError('Unexpected bridge tool schemas: ' + str(names))
    report = {'status': 'passed', 'source_files': len(manifest['files']),
              'bridge_tools': len(names), 'native_attachment_tool_adds': 1,
              'preset_web_tools_adds': 2,
              'python': settings['python'], 'matlab_executable_exists': Path(settings['matlab']).is_file(),
              'matlab_execution_tested': False, 'model_api_tested': False}
    write_json(root / 'state/check.json', report)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    print('此检查验证文件和工具注册；并未运行 MATLAB 计算或真实模型 API。')


def open_acycle(root=ROOT):
    settings = configured(root)
    # Existing MATLAB sessions are unaffected; this starts a dedicated desktop.
    statement = "addpath('" + str(root).replace("'", "''") + "'); start_acycle;"
    (root / 'state').mkdir(exist_ok=True)
    log_path = root / 'state/matlab-launch.log'
    with log_path.open('ab') as log:
        process = subprocess.Popen([settings['matlab'], '-desktop', '-sd', str(root), '-r', statement],
                                   stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
    print('已请求启动 MATLAB（进程 ' + str(process.pid) + '）。等待 Acycle 窗口出现后再调用 GUI 工具。')
    print('若窗口未出现，请查看 ' + str(log_path))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['prepare', 'install', 'check', 'open', 'remove'])
    parser.add_argument('--matlab')
    parser.add_argument('--workspace')
    parser.add_argument('--app')
    parser.add_argument('--dsh-home')
    parser.add_argument('--interactive', action='store_true')
    args = parser.parse_args()
    try:
        if args.action == 'prepare':
            prepare(args)
        elif args.action == 'install':
            install(args)
        elif args.action == 'remove':
            remove(args)
        elif args.action == 'check':
            check()
        else:
            open_acycle()
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        print('\n未完成：' + str(error), file=sys.stderr)
        print('保留现有文件；请处理上述问题后重试。', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
