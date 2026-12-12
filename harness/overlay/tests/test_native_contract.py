"""Regression tests for model-facing discovery, call guidance and validation."""
import json
import pytest
from acycle_deepseek import native, tools


def test_tool_example_and_discovery_resolve_to_the_same_function():
    spec = next(s['function'] for s in native.schemas() if s['function']['name'] == 'acycle_native')
    example, _ = json.JSONDecoder().raw_decode(spec['description'].split('Example: ')[1])
    native.validate_plan(example)
    info = native.discover({'entrypoint': 'acycleAmplitudeModulation'})
    assert info['entry']['id'] == example['steps'][0]['entrypoint']
    assert info['call_guide']['step']['entrypoint'] == info['entry']['id']
    assert info['runtime_validated'] is False


def test_ambiguous_name_and_nonpublic_calls_cannot_execute(monkeypatch):
    entries = [dict(name='demo', id=folder+'/demo.m', visibility='public') for folder in ('a','b')]
    monkeypatch.setattr(native, 'catalog', lambda: {'entries': entries})
    with pytest.raises(ValueError, match='a/demo.m.*b/demo.m'):
        native.discover({'entrypoint':'demo'})
    for query in ('demo', 'eval', None):
        with pytest.raises(ValueError, match='public'):
            native.validate_plan({'steps':[{'id':'a', 'entrypoint':query}]})


def test_calls_require_typed_args_and_nargout():
    step = {'id':'result', 'entrypoint':'code/package/secular_periods/calculate_orbit9.m',
            'arguments':[{'literal':0.4}], 'outputs':['orb']}
    with pytest.raises(ValueError, match='nargout'):
        native.validate_plan({'steps':[step]})
    del step['outputs']
    with pytest.raises(ValueError, match='argument 1.*kind'):
        native.validate_plan({'steps':[step]})
    step['arguments'] = [{'kind':'literal', 'value':0.4}]
    native.validate_plan({'steps':[step]})


def test_spectral_arguments_explain_how_to_recover(tmp_path):
    with pytest.raises(ValueError, match='inside parameters'):
        tools.dispatch('acycle_analyze', {'input_path':'data.csv', 'fmax':5}, tmp_path)
    with pytest.raises(ValueError, match='omit method'):
        tools._validate_parameters('analyze', {'method':'mtm'})
    with pytest.raises(ValueError, match='omit this optional'):
        tools._validate_parameters('analyze', {'coordinate_range':None})
    with pytest.raises(ValueError, match='only method'):
        tools._validate_parameters('swa', {'method':'lomb', 'pad_factor':5})

def test_bandpass_guide_uses_real_option_names_and_column_pair():
    entry = native.discover({'entrypoint':'acycleBandpassFilter.m'})
    guide = entry['call_guide']
    assert 'lower_frequency' in entry['entry']['help']
    assert 'LOWER_FREQUENCY' not in entry['entry']['help']
    plan = {'inputs':{'series':'proxy.csv'}, 'steps':[guide['step'], {
        'entrypoint':'code/seriesanalysis/getpks.m', 'id':'peaks',
        'arguments':[guide['next_argument']], 'nargout':1}]}
    native.validate_plan(plan)
    guide['next_argument']['series'] = 'invalid'
    with pytest.raises(ValueError,match='ref.series'):
        native.validate_plan(plan)
    guide['next_argument']['series'] = 'envelope'
    fields = guide['step']['arguments'][1]['fields']
    fields['LOWER_FREQUENCY'] = fields.pop('lower_frequency')
    with pytest.raises(ValueError,match='lower_frequency'):
        native.validate_plan(plan)

