"""Verify the captured model tool call against the output of the installed MATLAB backend."""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np


def verify(workspace, response_file, evidence, commit):
    fixtures = Path(__file__).resolve().parent
    source = json.loads((fixtures / 'source.json').read_text())
    call = json.loads((fixtures / 'request.json').read_text())
    result = json.loads(response_file.read_text())
    assert result['status'] == 'completed' and result['operation'] == 'interpolate_pro'
    run_id = result['run_id']
    record = json.loads((workspace / '.acycle' / 'runs' / run_id / 'result.json').read_text())
    for path in (fixtures / 'series.csv', workspace / 'series.csv'):
        assert hashlib.sha256(path.read_bytes()).hexdigest() == source['input_sha256']
    assert record['input_sha256'] == source['input_sha256']
    assert all(record['effective_parameters'][k] == v for k, v in call['arguments']['parameters'].items())
    actual = np.loadtxt(record['artifacts']['interpolated_csv'], delimiter=',')
    x = np.arange(9) / 2
    expected = np.column_stack((x, 2*x + 1))
    np.testing.assert_allclose(actual, expected, rtol=0, atol=1e-12)
    report = dict(source, source_commit=commit, captured_call=call, run_id=run_id,
                  matlab_source_matches=record['provenance']['all_used_sources_match_reference'],
                  max_abs_error=float(np.max(np.abs(actual - expected))), rows=actual.tolist())
    assert report['matlab_source_matches']
    evidence.parent.mkdir(exist_ok=True, parents=True)
    evidence.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    print(f"Verified {len(actual)} interpolation results from the registered tool, max |error| {report['max_abs_error']}")


if __name__ == '__main__':
    ws, result, report, sha = sys.argv[1:]
    verify(Path(ws), Path(result), Path(report), sha)
