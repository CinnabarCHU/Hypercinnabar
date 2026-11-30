"""Verify the manifest and a few queries using only Python's standard library."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
def verify(directory):
    missing=[];total=0
    for line in (directory/'SHA256SUMS').read_text().splitlines():
        expected,name=line.split('  ',1)
        member=directory/name
        total+=1
        if not member.is_file():missing.append(name);continue
        with member.open('rb') as f:
            if hashlib.file_digest(f,'sha256').hexdigest()!=expected:missing.append(name)
    if missing:raise ValueError('Missing or changed files: '+str(missing[:10]))
    def query(*args):
        cmd=[sys.executable,'-I','-S',str(directory/'api/leg138.py'),*args]
        return json.loads(subprocess.check_output(cmd,cwd=directory))['rows']
    assert query('smear','cell_id=S845.P02.R034.C04')[0]['edition_reading']=='-'
    result=query('rows','dataset=SR.C39.TABLE2.CORRECTED','site=846','limit=1')[0]
    assert result['evidence'][0]['doc_id']=='SR39'
    assert query('search','doc=IR11','q=organic carbon','limit=1')
    print(json.dumps({'matching_files':total,'sha256_failures':missing,'successful_queries':3}))
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory',type=Path,nargs='?',default=ROOT)
    verify(parser.parse_args().directory)
