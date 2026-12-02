"""Select the GUI connection and adapt local paths at the transport boundary."""
import hashlib
import json
import os
from pathlib import Path
import runpy
import sys
import traceback
import uuid
import zipfile

ROOT = Path(__file__).resolve().parent


class InputError(ValueError):
    def __init__(self, code, message):
        self.code = code
        super().__init__(message)


def gui_input(args, workspace, root=ROOT):
    """Freeze only verified bundled examples; all other GUI input stays sandboxed."""
    if not isinstance(args, dict) or not isinstance(args.get('input_path'), str):
        return args, None  # The original dispatcher reports malformed arguments.
    workspace = Path(workspace).resolve()
    source = Path(args['input_path']).expanduser()
    source = (source if source.is_absolute() else workspace / source).resolve()
    allowed = ({'.txt', '.csv', '.dat', '.tsv', '.mat'} if args.get('feature') == 'filter'
               else {'.png', '.jpg', '.jpeg', '.bmp', '.tif', '.tiff', '.gif'})
    if not source.is_file():
        raise InputError('ACYCLE_INPUT_NOT_FOUND', f'Input file does not exist: {source}')
    if source.suffix.lower() not in allowed:
        raise InputError('ACYCLE_INPUT_FORMAT', f'Unsupported GUI input extension: {source.suffix}')
    if source.is_relative_to(workspace):
        return {**args, 'input_path': str(source)}, None
    runtime = (root / 'runtime').resolve()
    bases = [runtime / a / 'upstream' / b / 'data/Examples'
             for a in ('acycle', 'menu') for b in ('acycle', 'master')]
    if not any(source.is_relative_to(base) for base in bases):
        raise InputError('ACYCLE_INPUT_OUTSIDE_WORKSPACE',
            f'Import this file as a conversation attachment or copy it into the configured Acycle workspace: {workspace}. '
            'Use acycle_import_attachment and its returned input_path. Do not repeat the same rejected path.')
    with zipfile.ZipFile(root / 'payload.zip') as archive:
        manifest = json.loads(archive.read('manifest.json'))
    expected = manifest['files'].get(source.relative_to(runtime).as_posix())
    data = source.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    if not expected or digest != expected['sha256'] or len(data) != expected['bytes']:
        raise InputError('ACYCLE_BUNDLED_EXAMPLE_CHANGED',
            'This bundled example differs from the release manifest. Import your edited copy as an attachment.')
    destination = workspace / 'inputs/bundled-examples' / digest / source.name
    if not destination.resolve().is_relative_to(workspace):
        raise InputError('ACYCLE_INPUT_DESTINATION', 'The example import directory must remain inside the Acycle workspace.')
    destination.parent.mkdir(parents=True, exist_ok=True)
    try:
        with destination.open('xb') as output:
            output.write(data)
    except FileExistsError:
        if destination.read_bytes() != data:
            raise InputError('ACYCLE_INPUT_DESTINATION_CHANGED',
                f'Existing imported example has changed; it was not overwritten: {destination}')
    imported = {'source_path': str(source), 'input_path': str(destination),
                'sha256': digest, 'bytes': len(data), 'byte_identical': True}
    return {**args, 'input_path': str(destination)}, imported


def dispatch_call(name, args, workspace, root=ROOT, dispatcher=None):
    if dispatcher is None:
        from acycle_deepseek.tools import dispatch as dispatcher
    imported = None
    if name == 'acycle_gui_open':
        args, imported = gui_input(args, workspace, root)
    result = dispatcher(name, args, workspace)
    if imported and isinstance(result, dict):
        result = {**result, 'imported_example': imported}
    if name == 'acycle_capabilities':
        session = Path(os.environ.get('ACYCLE_GUI_SESSION', ''))
        result = {**result, 'workspace': str(Path(workspace).resolve()),
                  'desktop_connected': session.is_absolute() and (session / 'session.json').is_file(),
                  'gui_input_policy': 'Workspace files are used directly. Verified bundled data/Examples files are copied byte-for-byte into workspace/inputs/bundled-examples. Import other external files as conversation attachments.'}
    return result


def schemas():
    from acycle_deepseek.tools import tool_schemas
    result = tool_schemas()
    for entry in result:
        if entry['function']['name'] == 'acycle_gui_open':
            entry['function']['description'] += (
                ' Verified bundled data/Examples files are imported into the configured Acycle workspace automatically. '
                'For other external paths, use acycle_import_attachment first. '
                'Check acycle_capabilities for the configured workspace and desktop_connected; '
                'a listed GUI tool alone does not mean the desktop is connected.')
    return result


def failure(error, request, root=ROOT):
    try:
        from acycle_deepseek.tools import RunError
    except ImportError:
        RunError = None
    if RunError is not None and isinstance(error, RunError):
        return error.as_result()  # Preserve the scientific run ID and diagnostics.
    code = getattr(error, 'code', 'ACYCLE_REQUEST_FAILED')
    message = str(error)
    recovery = 'Correct the reported input or configuration before retrying.'
    if 'Open Connect to Acycle Harness' in message:
        code = 'ACYCLE_GUI_NOT_CONNECTED'
        message = 'No connected Acycle desktop. Run Open-Acycle.command and wait for MATLAB/Acycle to open.'
        recovery = 'Then call acycle_capabilities or acycle_gui_inspect once to check the connection.'
    result = {'status': 'failed', 'error': message, 'code': code,
              'error_type': type(error).__name__, 'tool': request.get('name'),
              'workspace': request.get('workspace', os.environ.get('ACYCLE_WORKSPACE')),
              'recovery': recovery, 'retry_same_request': False}
    if not isinstance(error, (ValueError, OSError, RuntimeError, TypeError, KeyError)):
        try:
            diagnostic = root / 'state/diagnostics' / (uuid.uuid4().hex + '.log')
            diagnostic.parent.mkdir(parents=True, exist_ok=True)
            diagnostic.write_text(traceback.format_exc(), encoding='utf-8')
            result['diagnostic_path'] = str(diagnostic)
        except OSError:
            pass
    return result


def serve_bridge(root=ROOT):
    request = {}
    try:
        os.environ.update(environment(root))
        request = json.load(sys.stdin)
        if not isinstance(request, dict):
            request = {}
            raise ValueError('Bridge request must be a JSON object')
        if request.get('action') == 'schemas':
            result = schemas()
        elif request.get('action') == 'call':
            result = dispatch_call(request['name'], request.get('arguments', {}), request['workspace'], root)
        else:
            raise ValueError('Unknown bridge action')
        print(json.dumps(result, ensure_ascii=False, allow_nan=False), flush=True)
        return 0
    except Exception as error:
        print(json.dumps(failure(error, request, root), ensure_ascii=False, allow_nan=False), flush=True)
        return 1


def environment(root=ROOT):
    settings = json.loads((root / 'state/settings.json').read_text())
    if Path(settings['root']) != root:
        raise RuntimeError('Add-on moved. Remove its old plugin registration and configure it again.')
    workspace = Path(settings['workspace']).resolve()
    env = {'ACYCLE_WORKSPACE': str(workspace), 'ACYCLE_MENU_ROOT': str(root / 'runtime/menu'),
           'ACYCLE_ROOT': str(root / 'runtime/menu/upstream/master'),
           'MATLAB_EXECUTABLE': settings['matlab'], 'ACYCLE_BACKEND': 'local',
           # A non-existent marker keeps GUI tool schemas stable while the GUI
           # is closed. Actual calls fail immediately in the original bridge.
           'ACYCLE_GUI_SESSION': str(root / 'state/gui-not-open')}
    connection = root / 'state/connection.json'
    if connection.is_file():
        value = json.loads(connection.read_text())
        session = Path(value['guiSession'])
        if (value.get('protocol') == 1 and session.is_absolute()
                and Path(value['workspace']).resolve() == workspace
                and (session / 'session.json').is_file()):
            env['ACYCLE_GUI_SESSION'] = str(session)
    return env


if __name__ == '__main__':
    if len(sys.argv) < 3 or sys.argv[1] != '-m' or sys.argv[2] not in {
            'acycle_deepseek.harness_bridge', 'acycle_deepseek.mcp'}:
        raise SystemExit('This private launcher accepts only the Acycle bridge or MCP server.')
    if sys.argv[2] == 'acycle_deepseek.harness_bridge':
        raise SystemExit(serve_bridge())
    os.environ.update(environment())
    # MCP already has structured error handling; share the same path adapter.
    from acycle_deepseek import tools
    original_dispatch = tools.dispatch
    tools.dispatch = lambda name, args, workspace='.': dispatch_call(
        name, args, workspace, dispatcher=original_dispatch)
    module, sys.argv = sys.argv[2], sys.argv[2:]
    runpy.run_module(module, run_name='__main__')
