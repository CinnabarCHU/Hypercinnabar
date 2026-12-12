"""Exercise the standard Light bridge using a participant series, without a model or credentials."""
from copy import deepcopy
from pathlib import Path
import csv
import hashlib
import json
import os
import subprocess
import sys

root = Path(sys.argv[1]).resolve()
ws = root/'workspace'
assert 'DEEPSEEK_API_KEY' not in os.environ
assert hashlib.sha256((ws/'proxy.csv').read_bytes()).hexdigest() == 'ef522dab2554e52e9956844b1d00cfc4fb0776582987e8f0526130b5aa94addb'

def call(name, **args):
    req = dict(action='call', name='acycle_'+name, arguments=args, workspace=str(ws))
    p = subprocess.run([str(root/'acycle-python'), '-m', 'acycle_deepseek.harness_bridge'],
                       input=json.dumps(req), text=True, capture_output=True)
    response = json.loads(p.stdout)
    if p.returncode:
        raise RuntimeError(str(response.get('error', 'bridge failed'))[:400])
    return response

def lookup(name):
    return call('catalog', entrypoint=name)

def fn(name):
    return lookup(name)['entry']['id']

guide = lookup('acycleBandpassFilter.m')['call_guide']
env = fn('acycleAmplitudeModulation.m')
pks = fn('getpks')
steps = []
for suffix, lo, hi in [('A',1.55,2.05), ('B',2.85,3.65)]:
    step = deepcopy(guide['step'])
    step['id'] = 'bp'+suffix
    fields = step['arguments'][1]['fields']
    fields['lower_frequency']['value'] = lo
    fields['upper_frequency']['value'] = hi
    assert fields['method']['value'] == 'taner_hilbert' and fields['rolloff_exponent']['value'] == 12
    pair = dict(guide['next_argument'], step=step['id'])
    steps.extend([
        step,
        dict(id='env'+suffix, entrypoint=env, nargout=1, arguments=[dict(pair,series='filtered')]),
        dict(id='peaks'+suffix, entrypoint=pks, nargout=2, arguments=[dict(kind='ref',step='env'+suffix)]),
        dict(id='direct'+suffix, entrypoint=pks, nargout=1, arguments=[pair])])
result = call('native', inputs={'series':'proxy.csv'}, steps=steps)
assert result['status'] == 'completed' and result['backend']=='local'
assert result['provenance']['all_source_hashes_verified']
assert len(result['summary']['steps']) == 8
for suffix in 'AB':
    def read(name):
        p = Path(result['artifacts'][name + suffix + '_output_1'])
        assert p.is_file() and p.resolve().is_relative_to(ws)
        with p.open() as f:
            return [list(map(float,row)) for row in csv.reader(f)]
    peaks = read('peaks')
    direct = read('direct')
    assert peaks and direct and len(read('env')) == 1002
    assert all(len(row)==2 for row in peaks+direct)
    assert all(0<=row[0]<=10.01 and row[1]>=0 for row in peaks+direct)
    print('Verified band', suffix, 'peaks (recomputed / direct):',len(peaks),len(direct),flush=True)

tuning = call('tune', input_path=result['artifacts']['envA_output_1'],
              parameters=dict(period_kyr=40.959, anchor_phase='peak', anchor_age_kyr=0,
                              depth_unit='m', endpoint_policy='linear_extrapolate', extrema='peaks'))
s = tuning['summary']
start, end = s['time_range_kyr']
assert start < 0 and s['duration_kyr'] == end-start
print('Verified duration includes negative origin; transport test only.',flush=True)


plot = dict(fmin=0, fmax=3, logPower=True, usePeriod=False, logFrequency=False)
params = dict(fmax=3, fitMaximum=3, nw=3,nfft=5000, smoothFraction=0.2,
              models=dict(robust=True,classic=False,ftest=False,swa=True,powerLaw=False,bendingPowerLaw=False))
h = call('menu_helper',menu='menu_power',input={'operation':'PowerSpectrum'},
         input_kind='matrix',input_field='data',input_path='proxy.csv',override=dict(params=params,plt=plot))
a = call('menu_analyzer',menu='menu_power',helper_run_id=h['run_id'])
p = call('menu_plotter',menu='menu_power',analyzer_run_id=a['run_id'],target='figure',
         plt=dict(plot,figureIndex=1))
image = Path(p['artifacts']['figure_01'])
assert image.read_bytes().startswith(b'\x89PNG') and image.stat().st_size > 1000
print('Verified PowerSpectrum SWA plot from partial options:',image.stat().st_size,'bytes.')
print('Verified wheel', (root/'wheel.sha256').read_text().strip())
