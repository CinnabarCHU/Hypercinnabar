"""Preflight public computational kernels outside the participant workspace."""
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile


def verify(root):
    assert 'DEEPSEEK_API_KEY' not in os.environ
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        ws = Path(tmp)
        # Like filtered_csv, this fixture includes a third column. Select columns explicitly.
        (ws / 'signal.csv').write_text(''.join(f'{i},{math.cos(i*math.pi/4):.16g},9\n' for i in range(64)))
        def call(name, args):
            request = dict(action='call', name=name, arguments=args, workspace=str(ws))
            proc = subprocess.run([str(root/'acycle-python'), '-m', 'acycle_deepseek.harness_bridge'],
                                  input=json.dumps(request), text=True, capture_output=True)
            result = json.loads(proc.stdout)
            if proc.returncode:
                # Only this fixed synthetic preflight runs here, before secrets exist.
                for log in ws.glob('.acycle/runs/*/outputs/matlab.log'):
                    for line in log.read_text(errors='replace').splitlines():
                        if 'Error in ' in line or ('acycle_native' in line and 'line ' in line):
                            print(line[:180])
                raise RuntimeError(str(result.get('error', 'bridge failed'))[:500])
            return result

        def entry(name):
            return call('acycle_catalog', {'entrypoint': name})['entry']['id']

        grid = dict(kind='input', name='series', format='matrix', columns=[1, 2])
        options = {'method': 'gaussian', 'lower_frequency': 0.08, 'upper_frequency': 0.17}
        steps = [
            dict(id='env', entrypoint=entry('acycleAmplitudeModulation'), nargout=2,
                 arguments=[grid]),
            dict(id='orbit', entrypoint=entry('calculate_orbit9'), nargout=1,
                 arguments=[dict(kind='literal', value=0.4)]),
            dict(id='band', entrypoint=entry('acycleBandpassFilter'), nargout=1,
                 arguments=[grid, dict(kind='struct', fields={
                     k: dict(kind='literal', value=v) for k,v in options.items()})]),
            dict(id='lag', entrypoint=entry('rhoAR1'), nargout=1,
                 arguments=[dict(kind='ref', step='band', fields=['filtered'])]),
        ]
        result = call('acycle_native', {'inputs': {'series': 'signal.csv'}, 'steps': steps})
        assert result['status'] == 'completed' and result['backend'] == 'local'
        p = result['provenance']
        assert p['all_source_hashes_verified'] and p['source_files'] == 337 and p['bundled_resources_verified'] == 75
        amplitude, orbit, band, lag = result['summary']['steps']
        assert 'filtered' in band['outputs'][0]['fields']
        rho = lag['outputs'][0]['value']
        assert 0.55 < rho < 0.85, rho
        matrix = amplitude['outputs'][0]['value']
        assert len(matrix) == 64 and all(t == i and abs(y - 1) < 1e-9 for i, (t, y) in enumerate(matrix))
        frequencies = orbit['outputs'][0]['value']
        assert len(frequencies) == 9 and all(len(row) == 2 and all(map(math.isfinite, row)) for row in frequencies)
        print('Verified local MATLAB: 337 sources, 75 resources, unit envelope, 9 orbital frequency pairs.')
        # Uniform sinusoid: period 8 m. Check reference reversal and endpoint extrapolation.
        def tune(period):
            return call('acycle_tune', dict(input_path='signal.csv', parameters=dict(
                depth_unit='m', period_kyr=period, anchor_age_kyr=900, anchor_phase='peak',
                extrema='peaks', endpoint_policy='trim')))['run_id']
        ids = [tune(40), tune(80)]
        pair = call('acycle_compare', dict(view='age_model', run_ids=ids, levels_m=[16,32],
                    coordinate='depth_down', relative_to='top'))
        assert pair['status']=='completed' and len(pair['summary']['models'])==2
        a, b = pair['summary']['models']
        assert math.isclose(b['duration_kyr'], 2*a['duration_kyr'])
        assert a['extrapolated_fraction']==0 and b['max_abs_minus_linear_kyr'] < 1e-8
        report = call('acycle_report_age_model', dict(run_id=ids[0], coordinate='depth_down',
                      relative_to='base', section_m=[0,63], outside='linear_extrapolate',
                      levels_m=[0,16,63], claimed_duration_kyr=320, rounding_kyr=1))
        stats=report['summary']
        assert stats['duration_kyr']==315 and stats['level_ages_kyr']==[315,235,0]
        assert not stats['claim_consistent'] and stats['models']['extended_beyond_saved']
        for record in (pair,report):
            for key in ('diagnostic_png','diagnostic_svg','age_table_csv','rate_csv','report_json'):
                assert Path(record['artifacts'][key]).stat().st_size>0
        assert json.loads(Path(report['artifacts']['report_json']).read_text())['summary']==stats
        print('Age-model comparison and report verified: 315 kyr, reverse clock, explicit extension, claim check.')

        (root/'preflight.json').write_text(json.dumps({
            'chronology': {'comparison': True, 'report_kyr': stats['duration_kyr']},
            'wheel_sha256': (root/'wheel.sha256').read_text().strip(),
            'matlab_version': p['matlab_version'], 'source_files': p['source_files'],
            'resources': p['bundled_resources_verified'], 'envelope_rows': len(matrix),
            'max_abs_envelope_error': max(abs(y-1) for x,y in matrix),
            'band_lag1': rho, 'orbit_shape': [len(frequencies), len(frequencies[0])],
        }))


if __name__ == '__main__':
    verify(Path(sys.argv[1]).resolve())
