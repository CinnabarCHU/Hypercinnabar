"""Select this add-on's current GUI connection, then run the unchanged bridge."""
import json
import os
from pathlib import Path
import runpy
import sys

ROOT = Path(__file__).resolve().parent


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
    os.environ.update(environment())
    module, sys.argv = sys.argv[2], sys.argv[2:]
    runpy.run_module(module, run_name='__main__')
