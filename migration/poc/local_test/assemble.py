"""Assemble a reproducible local demo around the verified GUI and plugin artifacts."""
import argparse
import csv
import hashlib
import json
import math
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
import unicodedata
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo
import zlib

ROOT = Path(__file__).resolve().parents[3]
VERSION = '0.7.2'
ACYCLE = '3.1.1'


def git(root, *args):
    return subprocess.check_output(['git', '-C', str(root), *args])


def tracked_copy(source, target, *paths):
    files = git(source, 'ls-files', '-z', '--', *paths).decode().split('\0')
    for name in filter(None, files):
        dest = target / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source / name, dest)


def build_components(destination, staging):
    python = sys.executable
    gui = destination / 'acycle'
    subprocess.run([python, ROOT/'migration/poc/build.py', '--output', gui], check=True)
    subprocess.run([python, ROOT/'migration/poc/check.py', gui], check=True)
    harness = staging / 'harness'
    subprocess.run([python, ROOT/'harness/build.py', harness], check=True)
    packages = destination / 'packages'
    packages.mkdir()
    subprocess.run([python, '-m', 'build', '--wheel', '--outdir', packages, harness], check=True)
    subprocess.run(['npm', 'pack', '--silent', '--pack-destination', packages], cwd=harness/'plugin', check=True)

    # The catalogued native entry points must resolve the unmodified master.
    # The batch menus also use the original GUIDE sources; the desktop is code-only.
    menu = destination / 'menu'
    tracked_copy(ROOT, menu, 'code', 'matlab', 'setup_migration.m', 'LICENSE',
                 'upstream/recovered', 'upstream/compatibility')
    revisions = {}
    for name in ('acycle', 'master', 'harness'):
        relative = 'upstream/' + name
        pinned = git(ROOT, 'rev-parse', 'HEAD:' + relative).decode().strip()
        if git(ROOT/relative, 'rev-parse', 'HEAD').decode().strip() != pinned:
            raise ValueError('Unexpected submodule checkout: ' + relative)
        revisions[name] = pinned
        if name != 'harness':
            tracked_copy(ROOT/relative, menu/relative, '.')
    return revisions


def png_chunk(kind, data):
    return struct.pack('>I',len(data))+kind+data+struct.pack('>I',zlib.crc32(kind+data)&0xffffffff)


def assemble(destination):
    if destination.exists():
        raise FileExistsError('Choose a new assembly directory ' + str(destination))
    destination.mkdir(parents=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as stage:
        revisions = build_components(destination, Path(stage))
    source = Path(__file__).resolve().parent
    for name in ('start_local_demo.m','local_test.py','check_harness.mjs','README.zh-CN.md'):
        shutil.copyfile(source/name,destination/name)
    study = destination/'study'
    study.mkdir()
    for name in ('series.csv','second.csv'):
        with (study/name).open('w',newline='',encoding='utf-8') as handle:
            writer=csv.writer(handle)
            for depth in range(256):
                if name=='series.csv':
                    value=math.sin(2*math.pi*depth/20)+.2*math.cos(2*math.pi*depth/5)
                else:
                    value=math.cos(2*math.pi*depth/17)
                writer.writerow([depth,format(value,'.17g')])
    width,height=128,192
    pixels=bytearray()
    for y in range(height):
        pixels.append(0)
        for x in range(width):
            pixels.append(round(125+65*math.sin(2*math.pi*(y+.12*x)/28)+25*math.cos(2*math.pi*y/9)))
    header=struct.pack('>IIBBBBB',width,height,8,0,0,0,0)
    (study/'core.png').write_bytes(b'\x89PNG\r\n\x1a\n'+png_chunk(b'IHDR',header)+
        png_chunk(b'IDAT',zlib.compress(bytes(pixels),9))+png_chunk(b'IEND',b''))
    source_commit = git(ROOT, 'rev-parse', 'HEAD').decode().strip()
    manifest = {'version':VERSION, 'acycle_version':ACYCLE, 'revisions':revisions,
        'source_commit':source_commit, 'harness_tools_version':'0.2.2-rc.5',
        'menu_root':'menu', 'native_root':'menu/upstream/master',
        'entry_point':'start_local_demo.m','test_command':'python3 local_test.py check',
        'sample_coordinate_unit':'m','sample_frequency_unit':'cycles/m'}
    (destination/'LOCAL_TEST_MANIFEST.json').write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8')
    lines=[]
    portable_names={}
    for file in sorted(destination.rglob('*')):
        relative = file.relative_to(destination).as_posix()
        normalized = unicodedata.normalize('NFD', relative).casefold()
        if normalized in portable_names:
            raise ValueError(f'Paths collide on macOS: {relative} and {portable_names[normalized]}')
        portable_names[normalized] = relative
        if file.is_file():
            lines.append(hashlib.sha256(file.read_bytes()).hexdigest()+'  '+file.relative_to(destination).as_posix())
    (destination/'SHA256SUMS.txt').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    output=destination.parent/(destination.name+'.zip')
    with ZipFile(output,'w',ZIP_DEFLATED,compresslevel=5) as z:
        for file in sorted(destination.rglob('*')):
            if file.is_file():
                name=(Path(destination.name)/file.relative_to(destination)).as_posix()
                info=ZipInfo(name,date_time=(2026,11,25,0,0,0))
                info.compress_type=ZIP_DEFLATED
                info.external_attr=0o100644<<16
                z.writestr(info,file.read_bytes())
    with ZipFile(output) as z:
        assert z.testzip() is None
    print(output)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--destination',required=True,type=Path)
    args=parser.parse_args()
    assemble(args.destination.resolve())
