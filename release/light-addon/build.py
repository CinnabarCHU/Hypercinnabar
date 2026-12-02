"""Repack the verified RC2 kit without manuals or duplicate payload bytes."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import zipfile

SOURCE_SHA = 'dcf506d3f4f327f82ecaaac59bd39a43d24e0f29fe60570eb9e5f1e2acfc1a66'
NAME = 'Acycle_Harness_Light_0.7.2-1'
HERE = Path(__file__).resolve().parent


def digest(data):
    return hashlib.sha256(data).hexdigest()


def entry(archive, name, data, executable=False):
    info = zipfile.ZipInfo(name, (2026, 12, 2, 0, 0, 0))
    info.compress_type = zipfile.ZIP_DEFLATED
    info.external_attr = (0o100755 if executable else 0o100644) << 16
    archive.writestr(info, data, compresslevel=9)


def build(source, output):
    assert digest(source.read_bytes()) == SOURCE_SHA, 'Unexpected source release archive'
    folder = output / NAME
    if folder.exists():
        shutil.rmtree(folder)
    folder.mkdir(parents=True)
    objects, files, omitted = {}, {}, []
    with zipfile.ZipFile(source) as original:
        assert original.testzip() is None
        for item in original.infolist():
            if item.is_dir():
                continue
            relative = item.filename.split('/', 1)[1]
            # Manuals are reference documents, not runtime data. Keep every
            # other file byte-identical, including all four orbital-data trees.
            if '/doc/' in relative or relative == 'SHA256SUMS.txt':
                omitted.append(relative)
                continue
            data = original.read(item)
            sha = digest(data)
            files[relative] = {'sha256': sha, 'bytes': len(data)}
            objects[sha] = data
    manifest = {'format': 1, 'distribution': NAME, 'source_sha256': SOURCE_SHA,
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
    for name, command in [('Install', 'install'), ('Open-Acycle', 'open'),
                          ('Check', 'check'), ('Remove', 'remove')]:
        body = (folder / 'launcher.sh').read_text().replace('@ACTION@', command)
        (folder / (name + '.command')).write_text(body)
        (folder / (name + '.command')).chmod(0o755)
    (folder / 'launcher.sh').unlink()
    info = {'distribution': NAME, 'payload_sha256': digest(payload.read_bytes()),
            'source_sha256': SOURCE_SHA, 'file_count': len(files),
            'unique_objects': len(objects), 'expanded_bytes': manifest['expanded_bytes'],
            'supported_harness': ['0.2.1-rc.3', '0.2.2-rc.5'],
            'python_minimum': '3.11', 'python_recommended': '3.12 or 3.13',
            'matlab_required': True, 'bundled_python': False, 'bundled_host': False}
    (folder / 'DISTRIBUTION.json').write_text(json.dumps(info, indent=2) + '\n')
    output_zip = output / (NAME + '.zip')
    with zipfile.ZipFile(output_zip, 'w') as archive:
        for item in sorted(folder.iterdir()):
            entry(archive, NAME + '/' + item.name, item.read_bytes(), item.suffix == '.command')
    report = {**info, 'archive': output_zip.name, 'bytes': output_zip.stat().st_size,
              'sha256': digest(output_zip.read_bytes()),
              'omitted': omitted, 'retained_files_byte_identical': True}
    (output / 'LIGHT_PACKAGE_MANIFEST.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps({k:v for k,v in report.items() if k != 'omitted'}, indent=2))
    return folder


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    build(args.source, args.output)
