"""Audit boundaries for age-model reporting; numbers are tested in installed MATLAB CI."""
import hashlib
import json
from pathlib import Path

import pytest
from acycle_deepseek import tools


@pytest.fixture
def jobs(tmp_path, monkeypatch):
    monkeypatch.setenv('ACYCLE_BACKEND', 'local')
    calls = []

    def execute(request):
        calls.append(request)
        return {'status': 'completed', 'summary': {'receipt': True}}

    monkeypatch.setattr(tools, '_execute', execute)
    ids = []
    for k in (1, 2):
        rid = f'20261201T000000Z-{k:012x}'
        ids.append(rid)
        folder = tmp_path / '.acycle' / 'runs' / rid
        folder.mkdir(parents=True)
        path = folder / 'outputs' / 'age_model.csv'
        path.parent.mkdir()
        path.write_text(f'0,-5\n1,{k}\n')
        data = dict(status='completed', run_id=rid, operation='tune', input_sha256=str(k)*64,
                    effective_parameters={'endpoint_policy':'trim'},
                    artifacts={'age_model_csv': str(path)},
                    artifact_sha256={'age_model_csv': hashlib.sha256(path.read_bytes()).hexdigest()},
                    summary=dict(age_model=[[0, -5], [1, k]], period_kyr=5+k, time_unit='kyr',
                                 depth_unit='m', valid_depth_range=[0, 1], endpoint_policy='trim',
                                 observed_control_depth_range=[0, 1]))
        (folder / 'result.json').write_text(json.dumps(data))
    return tmp_path, ids, calls


def test_old_view_still_reads_and_distinct_inputs_need_confirmation(jobs):
    root, ids, calls = jobs
    assert len(tools.dispatch('acycle_compare', dict(run_ids=ids), root)['runs']) == 2
    opts = dict(run_ids=ids, view='age_model')
    with pytest.raises(ValueError, match='same_section'):
        tools.dispatch('acycle_compare', opts, root)
    assert not calls
    out = tools.dispatch('acycle_compare', dict(opts, same_section=True), root)
    assert calls[0]['parameters']['domain']=='common_controls'
    assert out['operation']=='compare_age_models' and out['run_id'] not in ids


@pytest.mark.parametrize('alter', ['file','summary'])
def test_report_refuses_drift(jobs, alter):
    root, ids, calls = jobs
    args = dict(run_id=ids[0], coordinate='height_up', relative_to='base', levels_m=[0, .25])
    assert tools.dispatch('acycle_report_age_model', args, root)['operation']=='report_age_model'
    assert calls[0]['parameters']['outside']=='error'
    job = tools._get(root, ids[0])
    if alter=='file':
        Path(job['artifacts']['age_model_csv']).write_text('0,0\n1,100\n')
    else:
        job['summary']['age_model'][0][1] = -55
        tools._write(tools._run_path(root, ids[0]) / 'result.json', job)
    with pytest.raises(ValueError, match='checksum|differ'):
        tools.dispatch('acycle_report_age_model', args, root)
    assert len(calls)==1

def test_display_rounding_works_without_a_claim(jobs, monkeypatch):
    root, ids, _ = jobs
    raw = dict(duration_kyr=9598.064, level_ages_kyr=[3453.63, 3686.19, 4152.95])
    monkeypatch.setattr(tools, '_execute', lambda _: {'status': 'completed','summary':raw})
    result = tools.dispatch('acycle_report_age_model', dict(run_id=ids[0], coordinate='height_up',
                            relative_to='base', rounding_kyr=10),root)
    s = tools._get(root, result['run_id'])['summary']
    assert s['level_ages_kyr'] == raw['level_ages_kyr'] and 'display' not in raw
    assert s['display']['level_ages_kyr']==['3450','3690','4150']
    assert s['display']['duration_kyr']=='9600'


def test_nested_reference_uses_the_same_provenance(jobs):
    root, ids, calls = jobs
    (root/'proxy.csv').write_text('0,3\n1,4\n')
    args=dict(input_path='proxy.csv',parameters={'tuning_run_id':ids[0]})
    rec=tools.dispatch('acycle_analyze',args,root)
    assert rec['tuning_reference']['run_id']==ids[0]
    assert calls[0]['parameters']['age_model']==[[0,-5],[1,1]]
    with pytest.raises(ValueError,match='Conflicting'):
        tools.dispatch('acycle_analyze', dict(args, tuning_run_id=ids[1]),root)
    assert len(calls)==1
