"""Verify local tuning receipts; MATLAB owns all age conversions and plots."""
import csv
import hashlib
import math
from decimal import Decimal, ROUND_HALF_UP
import os
from pathlib import Path

from . import tools


def specs():
    unit = {'type': 'number'}
    shared = {
        'coordinate': {'type': 'string', 'enum': ['height_up', 'depth_down'],
                       'description': 'Which way the numerical coordinate increases.'},
        'relative_to': {'type': 'string', 'enum': ['base', 'top', 'domain_start', 'domain_end'],
                        'description': 'Zero point for positive time distances. Domain start/end are the lower/higher numerical coordinates. Base/top require coordinate.'},
        'levels_m': {'type': 'array', 'items': unit, 'minItems': 1, 'maxItems': 200,
                     'description': 'Requested positions in metres. Outside-domain levels are identified, not silently estimated.'},
        'section_m': {'type': 'array', 'items': unit, 'minItems': 2, 'maxItems': 2,
                      'description': 'Increasing physical endpoints in m. Sets the requested domain. A trimmed model may need explicit extrapolation.'},
        'outside': {'type': 'string', 'enum': ['error', 'linear_extrapolate'],
                    'description': 'Default error beyond saved coverage. Explicit linear_extrapolate extends nearest control slopes and records it.'},
    }
    compare = {
        'run_ids': {'type': 'array', 'items': {'type': 'string'}, 'minItems': 2, 'maxItems': 20},
        'view': {'type': 'string', 'enum': ['metadata', 'age_model'],
                 'description': 'Default metadata. age_model uses 2-8 completed acycle_tune runs from one section.'},
        'domain': {'type': 'string', 'enum': ['common_controls', 'common_valid', 'section'],
                   'description': 'Default common_controls (overlap of actual picks). section requires section_m.'},
        'same_section': {'type': 'boolean', 'description': 'Set true only after confirming different proxy inputs share the same registered stratigraphic axis.'},
        'baseline': {'type': 'string', 'enum': ['linear_same_span']},
        **shared,
    }
    report = {'run_id': {'type': 'string', 'description': 'One completed acycle_tune run. Never use a filter or comparison run ID.'},
              'claimed_duration_kyr': {'type': 'number', 'minimum': 0, 'description': 'Optional independent consistency check. Never rescales the model.'},
              'rounding_kyr': {'type': 'number', 'minimum': 0, 'description': 'Display increment; optional even without a claim. If a claim is given, compare within half this increment. Raw ages are not changed.'},
              **shared}
    return [
        ('acycle_compare', 'Compare run metadata or set view=age_model for MATLAB age-model comparison: common endpoints, time spans, rates, extrapolation, age differences and same-duration linear baselines. No ranking or independent verification.', compare, ['run_ids']),
        ('acycle_report_age_model', 'Use one selected tuning to report consistent final duration and floating ages in kyr, with explicit zero and coverage. Defaults to saved valid range. Returns MATLAB plots, controls, rates, JSON and CSV. Pass section_m for full endpoints and levels_m for requested ages.', report, ['run_id', 'coordinate', 'relative_to'])
    ]


def _source(root, rid):
    record = tools._get(root, rid)
    if record.get('run_id') != rid or record.get('operation') != 'tune' or record.get('status') != 'completed':
        raise ValueError(f'{rid}: expected a completed acycle_tune run')
    s = record['summary']
    path = Path(record['artifacts']['age_model_csv']).resolve()
    if not path.is_relative_to(tools._run_path(root, rid) / 'outputs') or not path.is_file():
        raise ValueError('Missing or external age-model artifact')
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if digest != record.get('artifact_sha256', {}).get('age_model_csv'):
        raise ValueError('Saved age-model artifact checksum changed')
    # writematrix rounds to text; preserve the unrounded MATLAB receipt after verification.
    with path.open(encoding='utf-8-sig', newline='') as stream:
        disk = list(csv.reader(stream))
    points = s['age_model']
    if len(disk) != len(points) or len(points) < 2 or any(
        len(row) != 2 or len(pt) != 2 or any(not math.isclose(float(x), y, rel_tol=1e-12, abs_tol=1e-12)
                                             for x, y in zip(row, pt))
        for row, pt in zip(disk, points)
    ):
        raise ValueError('Control points differ between the saved table and receipt')
    if s.get('time_unit') != 'kyr' or s.get('depth_unit') not in ('km','m','dm','cm','mm','ft'):
        raise ValueError('Unknown time or distance unit')
    origin = record.get('input_sha256')
    ref = record.get('input_lineage')
    if ref:
        parent = tools._get(root, ref['run_id'])
        if (parent.get('status') != 'completed' or origin != ref.get('sha256')
                or origin not in parent.get('artifact_sha256', {}).values()):
            raise ValueError('Unverified upstream input; compare the original registered outputs')
        origin = parent.get('input_sha256')
    return path, dict(run_id=rid, sha256=digest, source_sha256=origin,
                      points=points, unit=s['depth_unit'], period_kyr=s['period_kyr'],
                      valid=s['valid_depth_range'], observed=s['observed_control_depth_range'],
                      policy=s['endpoint_policy'])


def run(root, args, report):
    if os.environ.get('ACYCLE_BACKEND','local') != 'local':
        raise ValueError('Age model operations need the local MATLAB backend and saved local tune runs')
    ids = [args['run_id']] if report else args['run_ids']
    if not report and (not 2 <= len(ids) <= 8 or len(set(ids)) != len(ids)):
        raise ValueError('Provide 2–8 distinct tuning IDs')
    if args.get('relative_to') in ('base', 'top') and not args.get('coordinate'):
        raise ValueError('Set coordinate to height_up or depth_down before choosing base or top')
    section = args.get('section_m')
    if section and section[1] <= section[0]:
        raise ValueError('section_m must be strictly increasing')
    if not report and 'domain' in args and bool(section) != (args['domain'] == 'section'):
        raise ValueError('Use section_m only with domain=section')
    paths, refs = zip(*(_source(root, rid) for rid in ids))
    if not report and not args.get('same_section'):
        sources = {ref['source_sha256'] for ref in refs}
        if len(sources) != 1 or not all(sources):
            raise ValueError('Sources differ. Confirm a common coordinate frame before setting same_section=true.')
    params = {k: v for k, v in args.items() if k not in ('run_id','run_ids','view')}
    params.setdefault('domain', 'section' if section else ('common_valid' if report else 'common_controls'))
    params.setdefault('relative_to', 'domain_start')
    params.setdefault('outside', 'error')
    params['models'] = list(refs)
    op = 'report_age_model' if report else 'compare_age_models'
    result = tools._analyze(root, {'input_path': str(paths[0]), 'parameters': params}, op)
    # Full input matrices remain in this immutable run, not in the model's context.
    return {k: result[k] for k in ('run_id','status','operation','backend','summary',
                                    'artifacts','artifact_sha256','provenance')}

def display(summary, increment):
    """Format completed MATLAB outputs for chat. Never change the saved numeric table."""
    step = Decimal(str(increment))
    def label(x):
        count = (Decimal(str(x))/step).to_integral_value(rounding=ROUND_HALF_UP)
        return str(count * step)
    levels = summary.get('level_ages_kyr', [])
    if not isinstance(levels, list):
        levels = [levels]
    return dict(increment_kyr=increment, duration_kyr=label(summary['duration_kyr']),
                level_ages_kyr=[label(x) for x in levels])
