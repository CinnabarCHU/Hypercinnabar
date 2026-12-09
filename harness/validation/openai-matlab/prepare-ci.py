"""Prepare a hash-pinned release and the isolated plugin without credentials."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import urllib.request
import zipfile

NAME = 'Acycle_Harness_Light_0.7.2-3'
SHA256 = 'c407bda69e35d88cf1392f9da4472f27bd9a3fa0aca2da6dcc7ae1bcb76355f2'
URL = 'https://github.com/CinnabarCHU/Hypercinnabar/releases/download/acycle-3.1.1-harness-v0.7.2-rc.2/' + NAME + '.zip'
parser = argparse.ArgumentParser()
parser.add_argument('destination', type=Path)
args = parser.parse_args()
root = args.destination.resolve()
root.mkdir(parents=True, exist_ok=False)
archive = root / (NAME + '.zip')
with urllib.request.urlopen(URL, timeout=120) as response:
    data = response.read()
assert hashlib.sha256(data).hexdigest() == SHA256, 'Release checksum mismatch'
archive.write_bytes(data)
with zipfile.ZipFile(archive) as bundle:
    for member in bundle.infolist():
        assert (root / member.filename).resolve().is_relative_to(root), 'Unsafe archive member'
    bundle.extractall(root)
addon = root / NAME
spec = importlib.util.spec_from_file_location('light_setup', addon / 'setup.py')
setup = importlib.util.module_from_spec(spec)
spec.loader.exec_module(setup)
setup.unpack(addon)
setup.python_environment(addon)
subprocess.run([sys.executable, str(Path(__file__).with_name('prepare-plugin.py')),
    '--addon', str(addon), '--output', str(root / 'plugin')], check=True)
(root / 'release-provenance.json').write_text(json.dumps({'url':URL,'sha256':SHA256}, indent=2)+'\n')
print('Verified release and isolated plugin prepared.')
