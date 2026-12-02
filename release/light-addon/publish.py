"""Publish a tested companion package without changing existing RC2 assets."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

from build import NAME, UPDATE_NAME, DEMO_NAME, DATA_NAME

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
    assert report['status'] == 'passed' and report['installer_tests_passed'] == 15
    assert len(report['official_native_executor_receipts']) == 2
    assert all(r['status'] == 'passed' and r['total_preset_tools'] == 26
               and r['public_http_fetch']
               and r['web_search_routing'] == 'controlled-provider-passed'
               and r['structured_gui_failure_and_recovery']
               for r in report['official_native_executor_receipts'])
    original = {a['name']: (a['id'], a['digest'], a['size']) for a in release['assets']}
    files = [output / (NAME + suffix) for suffix in ('.zip', '.manifest.json', '.verification.json', '.README.zh-CN.md', '.sha256')]
    files += [output / (UPDATE_NAME + '.zip'), output / (DEMO_NAME + '.zip'), output / DATA_NAME]
    assert hashlib.sha256(files[0].read_bytes()).hexdigest() == report['archive_sha256']
    for name, info in report['companion_archives'].items():
        assert hashlib.sha256((output / name).read_bytes()).hexdigest() == info['sha256']
    for path in files:
        digest = 'sha256:' + hashlib.sha256(path.read_bytes()).hexdigest()
        if path.name in original:
            assert original[path.name][1] == digest, 'Refusing to replace different existing asset: ' + path.name
        else:
            subprocess.run(['gh', 'release', 'upload', TAG, str(path), '--repo', REPO], check=True)
    marker = '<!-- acycle-light-addon-0.7.2-3-bridge-repair -->'
    current = json.loads(gh('api', f'repos/{REPO}/releases/tags/{TAG}'))
    if marker not in (current['body'] or ''):
        base = f'https://github.com/{REPO}/releases/download/{TAG}/{NAME}'
        size = files[0].stat().st_size / 1_000_000
        notes = (current['body'] or '').rstrip() + '\n\n' + marker + '\n\n'
        download = f'https://github.com/{REPO}/releases/download/{TAG}'
        notes += '## 2026-12-02 轻量接入修订 0.7.2-3：GUI 示例路径与错误处理\n\n'
        notes += f'新安装：[完整轻量 ZIP]({base}.zip)（约 {size:.1f} MB）。已有 0.7.2-1 或 0.7.2-2：[下载累积修复补丁]({download}/{UPDATE_NAME}.zip)，完全退出官方 App 后运行 `Repair.command`，选择原轻量包根目录。无需先安装上一补丁。\n\n'
        notes += f'只取数据：[Newark 试验包]({download}/{DEMO_NAME}.zip) · [原始 TXT]({download}/{DATA_NAME})。数据字节不变，附列定义、完整演示方案、提示词、来源和单独标明的历史结果参照。\n\n'
        notes += '修复 GUI 工具直接读取 runtime 中自带示例时的工作目录冲突：核验原始文件后按原字节复制进研究目录，再打开 GUI。其他外部路径仍要求附件导入。参数、路径和连接错误返回可操作的结构化诊断，保留科学计算失败的 run_id；capabilities 显示配置的研究目录和桌面连接状态。保留前一版的官方网页工具与 Newark 试验包。更新后新建 Acycle MATLAB 会话；Python、MATLAB、研究目录和已有结果继续复用。\n\n'
        notes += f'[配置指南]({base}.README.zh-CN.md) · [本轮验证]({base}.verification.json)。macOS / Python 3.13 上通过 15 项安装与桥接测试、旧两版本累积升级、受控桌面协议示例打开、两个官方工具执行器的错误与恢复测试、受控搜索路由和真实公开网页抓取。没有测试付费搜索凭据、真实 MATLAB GUI 打开或新增 MATLAB 数值结果。\n\n'
        notes += '**支持的 Harness 版本仍为 0.2.1-rc.3 / 0.2.2-rc.5；0.2.3 系列尚未适配。Ventura 13.2.1 整机验收仍未完成。** 旧包、旧校验和和 RC2 源码标签保留。\n'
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
