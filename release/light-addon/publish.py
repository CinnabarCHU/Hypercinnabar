"""Publish a tested companion package without changing existing RC2 assets."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

from build import NAME

REPO = 'CinnabarCHU/Hypercinnabar'
TAG = 'acycle-3.1.1-harness-v0.7.2-rc.2'
PIN = 'ea52d064b83b3438d40a7647a25395472ec8861c'


def gh(*args):
    return subprocess.check_output(['gh', *args], text=True)


def main(output):
    release = json.loads(gh('api', f'repos/{REPO}/releases/tags/{TAG}'))
    assert not release['draft'] and release['prerelease'] and release['target_commitish'] == PIN
    obj = json.loads(gh('api', f'repos/{REPO}/git/ref/tags/{TAG}'))['object']
    if obj['type'] == 'tag':
        obj = json.loads(gh('api', f'repos/{REPO}/git/tags/{obj["sha"]}'))['object']
    assert obj['type'] == 'commit' and obj['sha'] == PIN
    report = json.loads((output / (NAME + '.verification.json')).read_text())
    assert report['status'] == 'passed' and report['installer_tests_passed'] == 8
    assert len(report['official_native_executor_receipts']) == 2
    original = {a['name']: (a['id'], a['digest'], a['size']) for a in release['assets']}
    files = [output / (NAME + suffix) for suffix in ('.zip', '.manifest.json', '.verification.json', '.README.zh-CN.md', '.sha256')]
    assert hashlib.sha256(files[0].read_bytes()).hexdigest() == report['archive_sha256']
    for path in files:
        digest = 'sha256:' + hashlib.sha256(path.read_bytes()).hexdigest()
        if path.name in original:
            assert original[path.name][1] == digest, 'Refusing to replace different existing asset: ' + path.name
        else:
            subprocess.run(['gh', 'release', 'upload', TAG, str(path), '--repo', REPO], check=True)
    marker = '<!-- acycle-light-addon-0.7.2-1 -->'
    current = json.loads(gh('api', f'repos/{REPO}/releases/tags/{TAG}'))
    if marker not in (current['body'] or ''):
        base = f'https://github.com/{REPO}/releases/download/{TAG}/{NAME}'
        size = files[0].stat().st_size / 1_000_000
        notes = (current['body'] or '').rstrip() + '\n\n' + marker + '\n\n'
        notes += '## 2026-12-02 轻量接入包（本机 Python）\n\n'
        notes += f'[下载轻量 ZIP]({base}.zip)（约 {size:.1f} MB） · [Python 配置与卸载指南]({base}.README.zh-CN.md) · [本轮验证]({base}.verification.json)\n\n'
        notes += '复用已安装的官方 DeepSeek Harness.app、本机 Python 3.11+（建议 3.12/3.13）和有许可的 MATLAB。解压到固定目录，完全退出官方 App 后双击 `Install.command`；`Open-Acycle.command` 启动 Acycle，`Remove.command` 解除插件接入。Python 包在包内虚拟环境离线安装，不需要自行安装 Node/npm。全部计算代码和天文解数据保留，删除大型手册，并在压缩包中合并重复文件。\n\n'
        notes += '**支持的 Harness 版本仍为 0.2.1-rc.3 / 0.2.2-rc.5；0.2.3 系列尚未适配，不会自动绕过版本检查。** macOS 安装脚本测试使用隔离模拟 profile，原生插件在两个固定官方工具运行时中验证；本轮未运行官方 App UI、MATLAB 数值计算或真实模型 API，未宣称 Ventura 13.2.1 实机验证。原 RC2 数值验收记录继续单独保留。\n'
        path = output / 'release-notes.md'
        path.write_text(notes)
        subprocess.run(['gh', 'release', 'edit', TAG, '--repo', REPO, '--notes-file', str(path)], check=True)
    final = json.loads(gh('api', f'repos/{REPO}/releases/tags/{TAG}'))
    assets = {a['name']: a for a in final['assets']}
    for name, identity in original.items():
        assert (assets[name]['id'], assets[name]['digest'], assets[name]['size']) == identity
    for path in files:
        assert assets[path.name]['digest'] == 'sha256:' + hashlib.sha256(path.read_bytes()).hexdigest()
    print('Published light add-on; original release assets and source tag preserved.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('output', type=Path)
    main(parser.parse_args().output)
