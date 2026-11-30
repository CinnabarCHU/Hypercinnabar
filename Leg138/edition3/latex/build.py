#!/usr/bin/env python3
"""Build the complete publication offline from editable XeLaTeX and registered art."""
import argparse
import csv
import hashlib
import mmap
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
JOB = 'ODP138_Modern'


def canonicalize_id(path):
    """xdvipdfmx includes the output path in the trailer ID. Use content identity."""
    with path.open('r+b') as source, mmap.mmap(source.fileno(), 0) as data:
        tail = data[-1024:]
        xref = int(re.search(rb'startxref\s+(\d+)\s+%%EOF\s*$', tail).group(1))
        field = re.search(rb'/ID\s*\[\s*<([0-9A-Fa-f]{32})>\s*<([0-9A-Fa-f]{32})>', data[xref:xref+1024])
        if field is None:
            raise ValueError('Could not identify the fixed-length xdvipdfmx trailer ID')
        locations = [(xref+field.start(i), xref+field.end(i)) for i in (1,2)]
        for lo, hi in locations:
            data[lo:hi] = b'0' * 32
        digest = hashlib.sha256(data).hexdigest()[:32].encode('ascii')
        for lo, hi in locations:
            data[lo:hi] = digest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=Path(JOB+'.pdf'))
    parser.add_argument('--work-dir', type=Path, help='Retain XeLaTeX .log and .aux here')
    args = parser.parse_args()
    for row in csv.DictReader((HERE/'asset_dependencies.csv').open()):
        path = HERE.parent/row['path']
        if hashlib.sha256(path.read_bytes()).hexdigest() != row['sha256']:
            raise ValueError('Missing or changed figure asset: '+row['path'])
    if not shutil.which('xelatex'):
        parser.error('Install XeLaTeX with graphicx, xcolor and xdvipdfmx.')
    env = os.environ.copy()
    env.update(SOURCE_DATE_EPOCH='946684800', FORCE_SOURCE_DATE='1', TZ='UTC')
    output = args.output.resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='odp138-xelatex-') as scratch:
        work = (args.work_dir or Path(scratch)).resolve()
        work.mkdir(parents=True, exist_ok=True)
        opts = ['xelatex','-no-shell-escape','-interaction=nonstopmode','-halt-on-error',
                '-jobname='+JOB,'-output-directory='+str(work),'main.tex']
        with (work/'compile-output.txt').open('w') as log:
            run = subprocess.run(opts, env=env, cwd=HERE, stdout=log, stderr=subprocess.STDOUT)
        if run.returncode:
            print((work/'compile-output.txt').read_text(errors='replace')[-5000:])
            raise SystemExit(run.returncode)
        result = work/(JOB+'.pdf')
        canonicalize_id(result)
        if result != output:
            shutil.copyfile(result,output)
        print(output,hashlib.sha256(output.read_bytes()).hexdigest())


if __name__ == '__main__':
    main()
