"""Install the portable scientific catalog from the pinned open Leg 138 edition.

Usage: python api/prepare_edition.py --upstream /path/to/Leg138
The extracted edition is self-contained once built. Its optional rebuild
imports only files present in this distribution.
"""
import argparse
import json
import shutil
import runpy
import subprocess
import sys
from pathlib import Path
import sqlite3
ROOT=Path(__file__).resolve().parents[1]
REVISION='16c20bbcba8068627cf9379e6f4e7120c285c84b'

def main(source, dest):
    needed=(ROOT/'api/edition_files.txt').read_text().splitlines()
    for rel in needed:
        src=source/rel
        if src.is_file():
            dst=dest/rel;dst.parent.mkdir(parents=True,exist_ok=True)
            if src.resolve()!=dst.resolve():shutil.copyfile(src,dst)
        elif not (dest/rel).is_file():
            raise FileNotFoundError(rel)
    target=ROOT/'data/science.sqlite'
    subprocess.run([sys.executable,str(dest/'tools/build_catalog.py'),'--root',str(dest),'--edited',str(dest),'--out',str(target)],check=True)
    target.chmod(0o644)
    with sqlite3.connect(target) as db:
        print('Registered scientific datasets:',db.execute('SELECT count(*) FROM datasets').fetchone()[0])
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--upstream',type=Path,required=True);p.add_argument('--edition',type=Path,default=ROOT/'data/edition');a=p.parse_args();main(a.upstream,a.edition)
