"""Check every conductivity value and depth against tokens on the declared original line."""
import argparse,csv,json,hashlib
from pathlib import Path
HERE=Path(__file__).resolve().parent
def verify(root):
    with (HERE/'thermal_conductivity.csv').open() as f: rows=list(csv.DictReader(f))
    report=[]
    for a in json.loads((HERE/'axes.json').read_text()):
        native=a['source_table'];data=(root/native.split('TABLES/')[1]).read_bytes()
        if hashlib.sha256(data).hexdigest()!=a['table_sha256']: raise ValueError(f'Source hash differs: {native}')
        lines=data.decode('latin1').splitlines();table_rows=[r for r in rows if r['source_path']==native]
        for r in table_rows:
            tokens=lines[int(r['source_line'])-1].split()
            assert tokens[-1]==r['thermal_conductivity'],(native,r['source_line'],tokens)
            assert r['depth_mbsf'] in tokens[:-1],(native,r['source_line'],tokens)
        report.append({'site':a['site'],'native_source':native,'sha256':a['table_sha256'],'matched_records':len(table_rows)})
    with (HERE/'native_verification.csv').open('w') as f:
        w=csv.DictWriter(f,report[0],lineterminator='\n');w.writeheader();w.writerows(report)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('TABLES',type=Path);verify(p.parse_args().TABLES)
