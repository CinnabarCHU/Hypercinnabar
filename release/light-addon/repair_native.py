"""Rebuild the verified Light .3 transport with current bridge fixes and pinned resources."""
from pathlib import Path
import base64
import csv
import hashlib
import io
import json
import zipfile

HERE = Path(__file__).resolve().parent
SRC = HERE.parents[1] / 'harness/overlay/src/acycle_deepseek'
WHEEL = 'packages/acycle_deepseek-0.7.2-py3-none-any.whl'
ORIGINAL_WHEEL = '4f8be0d35738078ff254051feba61ee3ed73f5a4bc6649c3f473e29a368c0b82'
ORIGINAL_PAYLOAD = '7ed4998113ad4d9e0dc301c68b42c981443f450b88d2809f89cf20031110e8e4'
PREFIX = 'menu/upstream/master/'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def patched_wheel(data):
    """Only the transport changes. Keep upstream science and RECORD integrity."""
    if sha(data) != ORIGINAL_WHEEL:
        raise ValueError('Not the verified Light 0.7.2 wheel')
    out = io.BytesIO()
    rows = io.StringIO(newline='')
    writer = csv.writer(rows, lineterminator='\n')
    with zipfile.ZipFile(io.BytesIO(data)) as old, zipfile.ZipFile(out, 'w') as new:
        record = next(n for n in old.namelist() if n.endswith('.dist-info/RECORD'))
        for item in old.infolist():
            name = item.filename
            if name == record:
                continue
            body = old.read(item)
            if name in ('acycle_deepseek/native.py', 'acycle_deepseek/tools.py'):
                body = (SRC / Path(name).name).read_bytes()
            elif name in ('acycle_deepseek/matlab/acycle_native.m', 'acycle_deepseek/matlab/acycle_batch.m'):
                body = (SRC.parents[1] / 'matlab' / Path(name).name).read_bytes()
            digest = base64.urlsafe_b64encode(hashlib.sha256(body).digest()).decode().rstrip('=')
            writer.writerow([name, 'sha256=' + digest, len(body)])
            new.writestr(item, body)
        for name, source in (
            ('acycle_deepseek/chronology.py', SRC / 'chronology.py'),
            ('acycle_deepseek/matlab/acycle_chronology.m', SRC.parents[1] / 'matlab/acycle_chronology.m'),
        ):
            body = source.read_bytes()
            item = zipfile.ZipInfo(name, old.getinfo(record).date_time)
            item.compress_type = zipfile.ZIP_DEFLATED
            new.writestr(item, body)
            digest = base64.urlsafe_b64encode(hashlib.sha256(body).digest()).decode().rstrip('=')
            writer.writerow([name, 'sha256=' + digest, len(body)])
        writer.writerow([record, '', ''])
        new.writestr(old.getinfo(record), rows.getvalue().encode())
    return out.getvalue()


def required_files(wheel):
    with zipfile.ZipFile(io.BytesIO(wheel)) as z:
        catalog = json.loads(z.read('acycle_deepseek/matlab/native_catalog.json'))
    return {PREFIX + item['id']: item['sha256']
            for item in catalog['entries'] + catalog['resources']}


def verify(files, required):
    for name, digest in required.items():
        if files.get(name, {}).get('sha256') != digest:
            raise ValueError('Missing or changed native resource: ' + name)


def rebuild_payload(folder, upstream):
    """Build in a fresh staging directory; never touch an installed environment."""
    from build import entry
    payload = folder / 'payload.zip'
    if (folder / 'runtime').exists() or sha(payload.read_bytes()) != ORIGINAL_PAYLOAD:
        raise ValueError('Expected an uninstalled, original Light 0.7.2-3 payload')
    meta_path = folder / 'DISTRIBUTION.json'
    meta = json.loads(meta_path.read_bytes())
    with zipfile.ZipFile(payload) as original:
        manifest = json.loads(original.read('manifest.json'))
        files = manifest['files']
        wheel = patched_wheel(original.read('objects/' + files[WHEEL]['sha256']))
        required = required_files(wheel)
        additions = {WHEEL: wheel}
        for name, digest in required.items():
            if name not in files and name.startswith(PREFIX + 'doc/'):
                body = (upstream / name.removeprefix(PREFIX)).read_bytes()
                if sha(body) != digest:
                    raise ValueError('Pinned file does not match: ' + name)
                additions[name] = body
                manifest['omitted'].remove(name)
        objects = {sha(body): body for body in additions.values()}
        for name, body in additions.items():
            files[name] = {'sha256': sha(body), 'bytes': len(body)}
        verify(files, required)
        sizes = {v['sha256']: v['bytes'] for v in files.values()}
        manifest['expanded_bytes'] = sum(v['bytes'] for v in files.values())
        manifest['unique_bytes'] = sum(sizes.values())
        manifest['transport_patch'] = 'chronology-1a'
        target = folder / 'payload.fixed.zip'
        with zipfile.ZipFile(target, 'w') as dest:
            entry(dest, 'manifest.json', json.dumps(manifest, ensure_ascii=False, sort_keys=True).encode())
            for digest in sorted(sizes):
                data = objects[digest] if digest in objects else original.read('objects/' + digest)
                if sha(data) != digest:
                    raise ValueError('Payload checksum mismatch')
                entry(dest, 'objects/' + digest, data)
    target.replace(payload)
    meta.update(transport_patch='chronology-1a', file_count=len(files), unique_objects=len(sizes),
                expanded_bytes=manifest['expanded_bytes'], payload_sha256=sha(payload.read_bytes()))
    meta_path.write_text(json.dumps(meta, indent=2) + '\n')
    return sha(wheel)
