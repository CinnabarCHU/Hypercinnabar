"""Repack the verified RC2 kit without manuals or duplicate payload bytes."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import zipfile

SOURCE_SHA = 'dcf506d3f4f327f82ecaaac59bd39a43d24e0f29fe60570eb9e5f1e2acfc1a66'
NAME = 'Acycle_Harness_Light_0.7.2-3'
DEMO_NAME = 'Newark_Demo_for_Acycle_0.7.2'
UPDATE_NAME = 'Acycle_Harness_Repair_0.7.2-3'
DATA_NAME = 'Example-LateTriassicNewarkDepthRank.txt'
HERE = Path(__file__).resolve().parent


def digest(data):
    return hashlib.sha256(data).hexdigest()


def entry(archive, name, data, executable=False):
    info = zipfile.ZipInfo(name, (2026, 12, 2, 0, 0, 0))
    info.compress_type = zipfile.ZIP_DEFLATED
    info.external_attr = (0o100755 if executable else 0o100644) << 16
    archive.writestr(info, data, compresslevel=9)


def build(source, output):
    from repair_native import WHEEL, patched_wheel, required_files, verify
    assert digest(source.read_bytes()) == SOURCE_SHA, 'Unexpected source release archive'
    folder = output / NAME
    if folder.exists():
        shutil.rmtree(folder)
    folder.mkdir(parents=True)
    objects, files, omitted = {}, {}, []
    with zipfile.ZipFile(source) as original:
        assert original.testzip() is None
        wheel = patched_wheel(original.read('Acycle_3.1.1_Harness_0.7.2/' + WHEEL))
        required = required_files(wheel)
        for item in original.infolist():
            if item.is_dir():
                continue
            relative = item.filename.split('/', 1)[1]
            # Native transport verifies the entire inventory, including some doc/ files.
            if ('/doc/' in relative and relative not in required) or relative == 'SHA256SUMS.txt':
                omitted.append(relative)
                continue
            data = wheel if relative == WHEEL else original.read(item)
            sha = digest(data)
            files[relative] = {'sha256': sha, 'bytes': len(data)}
            objects[sha] = data
    verify(files, required)
    manifest = {'format': 1, 'transport_patch': 'chronology-1a', 'distribution': NAME, 'source_sha256': SOURCE_SHA,
                'source_commit': 'ea52d064b83b3438d40a7647a25395472ec8861c',
                'files': files, 'omitted': omitted,
                'expanded_bytes': sum(f['bytes'] for f in files.values()),
                'unique_bytes': sum(map(len, objects.values()))}
    payload = folder / 'payload.zip'
    with zipfile.ZipFile(payload, 'w') as archive:
        entry(archive, 'manifest.json', json.dumps(manifest, ensure_ascii=False, sort_keys=True).encode())
        for sha, data in sorted(objects.items()):
            entry(archive, 'objects/' + sha, data)
    for item in (HERE / 'files').iterdir():
        if item.is_file():
            shutil.copyfile(item, folder / item.name)
    with zipfile.ZipFile(source) as original:
        (folder / 'LICENSE').write_bytes(original.read('Acycle_3.1.1_Harness_0.7.2/acycle/LICENSE'))
        newark = original.read('Acycle_3.1.1_Harness_0.7.2/menu/upstream/master/data/Examples/' + DATA_NAME)
    assert digest(newark) == '1cd82c19c0de98a8c4d6f09d3af1fdb3ff2e07fe93c3ee241102dd75e4b65ac2'
    demo = folder / 'Newark_Demo'
    shutil.copytree(HERE / 'newark', demo)
    (demo / DATA_NAME).write_bytes(newark)
    (demo / 'LICENSE').write_bytes((folder / 'LICENSE').read_bytes())
    (demo / 'SHA256SUMS').write_text(digest(newark) + '  ' + DATA_NAME + '\n')
    (output / DATA_NAME).write_bytes(newark)
    with zipfile.ZipFile(output / (DEMO_NAME + '.zip'), 'w') as archive:
        for item in sorted(demo.rglob('*')):
            if item.is_file():
                entry(archive, DEMO_NAME + '/' + item.relative_to(demo).as_posix(), item.read_bytes())
    update = output / UPDATE_NAME
    if update.exists():
        shutil.rmtree(update)
    shutil.copytree(HERE / 'update', update, ignore=shutil.ignore_patterns('__pycache__'))
    (update / 'payload').mkdir(exist_ok=True)
    shutil.copyfile(folder / 'setup.py', update / 'payload/setup.py')
    shutil.copyfile(folder / 'addon_bridge.py', update / 'payload/addon_bridge.py')
    shutil.copytree(demo, update / 'Newark_Demo')
    update_manifest = {'format': 2, 'target_version': '0.7.2-light.3',
        'accepted_setup_sha256': ['d76c37e67c8edcecf984a96480edfbf8e7efab886a4b45e090ef2a92f894e7f3',
                                  '766ef8919c339233f7472917cca0e62b526e57878314264c67be06845fef6b0f',
                                  digest((folder / 'setup.py').read_bytes())],
        'new_setup_sha256': digest((folder / 'setup.py').read_bytes()),
        'accepted_bridge_sha256': ['61dd125087333e4bbecae847b5b87fe2e268a17a21db65288db3097e8c4f9869',
                                   digest((folder / 'addon_bridge.py').read_bytes())],
        'new_bridge_sha256': digest((folder / 'addon_bridge.py').read_bytes())}
    (update / 'UPDATE.json').write_text(json.dumps(update_manifest, indent=2) + '\n')
    with zipfile.ZipFile(output / (UPDATE_NAME + '.zip'), 'w') as archive:
        for item in sorted(update.rglob('*')):
            if item.is_file():
                entry(archive, UPDATE_NAME + '/' + item.relative_to(update).as_posix(), item.read_bytes(), item.suffix == '.command')
    for name, command in [('Install', 'install'), ('Open-Acycle', 'open'),
                          ('Check', 'check'), ('Remove', 'remove')]:
        body = (folder / 'launcher.sh').read_text().replace('@ACTION@', command)
        (folder / (name + '.command')).write_text(body)
        (folder / (name + '.command')).chmod(0o755)
    (folder / 'launcher.sh').unlink()
    info = {'distribution': NAME, 'transport_patch': 'chronology-1a', 'payload_sha256': digest(payload.read_bytes()),
            'source_sha256': SOURCE_SHA, 'file_count': len(files),
            'unique_objects': len(objects), 'expanded_bytes': manifest['expanded_bytes'],
            'supported_harness': ['0.2.1-rc.3', '0.2.2-rc.5'],
            'python_minimum': '3.11', 'python_recommended': '3.12 or 3.13',
            'matlab_required': True, 'bundled_python': False, 'bundled_host': False}
    (folder / 'DISTRIBUTION.json').write_text(json.dumps(info, indent=2) + '\n')
    output_zip = output / (NAME + '.zip')
    with zipfile.ZipFile(output_zip, 'w') as archive:
        for item in sorted(folder.rglob('*')):
            if item.is_file():
                entry(archive, NAME + '/' + item.relative_to(folder).as_posix(), item.read_bytes(), item.suffix == '.command')
    report = {**info, 'archive': output_zip.name, 'bytes': output_zip.stat().st_size,
              'sha256': digest(output_zip.read_bytes()),
              'omitted': omitted, 'retained_files_byte_identical': False, 'updated_files': [WHEEL]}
    (output / 'LIGHT_PACKAGE_MANIFEST.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps({k:v for k,v in report.items() if k != 'omitted'}, indent=2))
    return folder


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    build(args.source, args.output)
