"""Repair GUI example input and bridge errors, retaining web tools and Newark data."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys

HERE = Path(__file__).resolve().parent


def load(path):
    spec = importlib.util.spec_from_file_location('acycle_light_setup', path)
    value = importlib.util.module_from_spec(spec)
    exec(compile(path.read_bytes(), str(path), 'exec'), value.__dict__)
    return value


def verify(root, patch_root=HERE):
    manifest = json.loads((patch_root / 'UPDATE.json').read_text())
    old = (root / 'setup.py').read_bytes()
    new = (patch_root / 'payload/setup.py').read_bytes()
    sha = lambda data: hashlib.sha256(data).hexdigest()
    if sha(old) not in manifest['accepted_setup_sha256']:
        raise ValueError('现有 setup.py 不是已验证的版本，保留它不作覆盖。')
    if sha(new) != manifest['new_setup_sha256']:
        raise ValueError('补丁校验失败，请重新下载。')
    bridge = (root / 'addon_bridge.py').read_bytes()
    new_bridge = (patch_root / 'payload/addon_bridge.py').read_bytes()
    if sha(bridge) not in manifest['accepted_bridge_sha256']:
        raise ValueError('现有 addon_bridge.py 被修改，保留它不作覆盖。')
    if sha(new_bridge) != manifest['new_bridge_sha256']:
        raise ValueError('桥接补丁校验失败，请重新下载。')
    return old, new


def update(root, args, patch_root=HERE):
    old, new = verify(root, patch_root)
    current = load(root / 'setup.py')
    settings = current.configured(root)
    # Check the real host and ownership before changing local setup or data.
    current.host(args, settings, root)
    profile = Path(settings['dsh_home']) / 'profiles/desktop'
    if not current.assert_owned(profile, root):
        raise ValueError('未找到这份轻量包已安装的 Acycle 插件，请先运行 Install.command。')
    destinations = [(p, root / 'Newark_Demo' / p.relative_to(patch_root / 'Newark_Demo'))
                    for p in (patch_root / 'Newark_Demo').rglob('*') if p.is_file()]
    for source, destination in destinations:
        if destination.exists() and destination.read_bytes() != source.read_bytes():
            raise ValueError('已有不同的 Newark 文件，保留不覆盖：' + str(destination))
    backup = root / 'state/setup.before-repair-3.py'
    if not backup.exists():
        backup.write_bytes(old)
    bridge_backup = root / 'state/addon_bridge.before-repair-3.py'
    if not bridge_backup.exists():
        bridge_backup.write_bytes((root / 'addon_bridge.py').read_bytes())
    for source, destination in destinations:
        destination.parent.mkdir(parents=True, exist_ok=True)
        if not destination.exists():
            shutil.copyfile(source, destination)
    temporary = root / 'state/setup.web.tmp'
    temporary.write_bytes(new)
    temporary.replace(root / 'setup.py')
    bridge_temporary = root / 'state/addon_bridge.repair.tmp'
    bridge_temporary.write_bytes((patch_root / 'payload/addon_bridge.py').read_bytes())
    bridge_temporary.replace(root / 'addon_bridge.py')
    # Reuse the original app/Python/MATLAB/workspace choices and official installer.
    command = [settings['python'], '-I', str(root / 'setup.py'), 'install',
               '--app', settings['app'], '--dsh-home', settings['dsh_home'],
               '--matlab', settings['matlab'], '--workspace', settings['workspace']]
    subprocess.run(command, check=True)
    print('更新完成：重新打开官方 Harness，新建 Acycle MATLAB 会话。')
    print('Newark 数据位于 ' + str(Path(settings['workspace']) / 'Newark_Demo'))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    parser.add_argument('--app')
    parser.add_argument('--dsh-home')
    parser.add_argument('--interactive', action='store_true')
    args = parser.parse_args()
    try:
        update(args.directory.expanduser().resolve(), args)
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        print('更新未完成：' + str(error), file=sys.stderr)
        print('未删除原数据。若官方安装步骤失败，处理报错后可重跑补丁或原目录的 Install.command。', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
