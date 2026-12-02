"""Build and validate the light distribution; no MATLAB/model call is claimed."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tarfile

from build import NAME, UPDATE_NAME, DEMO_NAME, DATA_NAME, build

HERE = Path(__file__).resolve().parent


def run(args, **kwargs):
    subprocess.run([str(a) for a in args], check=True, **kwargs)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    folder = build(args.source, output)
    run([sys.executable, HERE / 'test_addon.py', folder])
    run([sys.executable, '-I', folder / 'setup.py', 'prepare', '--matlab', shutil.which('true')])
    plugin = output / 'validation-plugin'
    with tarfile.open(folder / 'state/dsh-acycle-0.7.2-light.3.tgz') as archive:
        for member in archive:
            if member.isfile():
                relative = Path(member.name).relative_to('package')
                assert '..' not in relative.parts
                destination = plugin / relative
                destination.parent.mkdir(parents=True, exist_ok=True)
                destination.write_bytes(archive.extractfile(member).read())
    receipts = []
    for suffix in ('021', '022'):
        runtime = HERE / ('validation-' + suffix)
        run(['npm', 'ci', '--prefix', runtime, '--no-audit', '--no-fund'])
        receipt = output / ('NATIVE_' + suffix + '.json')
        run(['node', HERE / 'test_native.mjs', runtime, folder, plugin / 'index.mjs', receipt])
        receipts.append(json.loads(receipt.read_text()))
    manifest = json.loads((output / 'LIGHT_PACKAGE_MANIFEST.json').read_text())
    archive = output / (NAME + '.zip')
    assert hashlib.sha256(archive.read_bytes()).hexdigest() == manifest['sha256']
    run_id = os.environ.get('GITHUB_RUN_ID')
    report = {'distribution': NAME, 'status': 'passed',
              'build_commit': os.environ.get('GITHUB_SHA'),
              'ci_url': f'https://github.com/CinnabarCHU/Hypercinnabar/actions/runs/{run_id}' if run_id else None,
              'platform': platform.platform(), 'python': platform.python_version(),
              'archive_sha256': manifest['sha256'], 'source_files_checked': manifest['file_count'],
              'installer_tests_passed': 15,
              'installer_test_note': 'Install/remove tests use a simulated CLI and an isolated profile, not the official Desktop App.',
              'gui_example_roundtrip': 'Controlled desktop protocol peer; original input bytes preserved. Real MATLAB GUI not tested.',
              'official_native_executor_receipts': receipts,
              'new_matlab_execution': False, 'new_model_api_execution': False,
              'official_desktop_app_execution': False,
              'ventura_13_2_1_verified': False}
    report['newark_raw_sha256'] = hashlib.sha256((output / DATA_NAME).read_bytes()).hexdigest()
    report['companion_archives'] = {name + '.zip': {
        'bytes': (output / (name + '.zip')).stat().st_size,
        'sha256': hashlib.sha256((output / (name + '.zip')).read_bytes()).hexdigest()}
        for name in (UPDATE_NAME, DEMO_NAME)}
    (output / (NAME + '.verification.json')).write_text(json.dumps(report, indent=2) + '\n')
    shutil.copyfile(output / 'LIGHT_PACKAGE_MANIFEST.json', output / (NAME + '.manifest.json'))
    shutil.copyfile(folder / 'README.zh-CN.md', output / (NAME + '.README.zh-CN.md'))
    (output / (NAME + '.sha256')).write_text(manifest['sha256'] + '  ' + archive.name + '\n')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
