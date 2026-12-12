"""Packaging, relocation and ownership tests; fake CLI tests are not App UI tests."""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile
import threading
import time
import unittest
from unittest.mock import patch


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    value = importlib.util.module_from_spec(spec)
    # Fixtures replace same-sized version files within one timestamp tick.
    # Match `python setup.py` and read source instead of stale timestamp pyc.
    exec(compile(path.read_bytes(), str(path), 'exec'), value.__dict__)
    return value


FAKE_CLI = r'''
import json, os, pathlib, shutil, sys, tarfile
base = pathlib.Path(__file__).resolve().parents[4]
if sys.argv[1:] == ['--version']:
    print((base / 'test-version').read_text().strip()); raise SystemExit
assert sys.argv[1:4] == ['plugin', '--profile', 'desktop']
p = pathlib.Path(os.environ['DSH_HOME']) / 'profiles/desktop'
manifest = json.loads((p / 'package.json').read_text())
installed = p / 'node_modules/dsh-acycle'
if sys.argv[4] == 'add':
    if installed.exists(): shutil.rmtree(installed)
    installed.mkdir(parents=True)
    with tarfile.open(sys.argv[5]) as z:
        for member in z.getmembers():
            if member.isfile():
                target = installed / pathlib.PurePosixPath(member.name).relative_to('package')
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(z.extractfile(member).read())
    manifest['dependencies']['dsh-acycle'] = 'file:' + sys.argv[5]
    if 'dsh-acycle' not in manifest['dsh']['profile']['bundles']:
        manifest['dsh']['profile']['bundles'].append('dsh-acycle')
else:
    assert sys.argv[4:] == ['remove', 'dsh-acycle']
    shutil.rmtree(installed)
    manifest['dependencies'].pop('dsh-acycle')
    manifest['dsh']['profile']['bundles'].remove('dsh-acycle')
(p / 'package.json').write_text(json.dumps(manifest))
'''


class AddonTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory(prefix="Acycle 用户's space ")
        cls.root = (Path(cls.temporary.name) / "add on's folder").resolve()
        shutil.copytree(PACKAGE, cls.root, ignore=shutil.ignore_patterns('.venv', 'runtime', 'state', 'bin', 'workspace', '__pycache__'))
        cls.setup = module('light_setup', cls.root / 'setup.py')
        cls.matlab = Path(sys.executable)
        cls.arguments = argparse.Namespace(matlab=str(cls.matlab), workspace=None, app=None,
                                           dsh_home=None, interactive=False)
        cls.settings = cls.setup.prepare(cls.arguments, cls.root)
        cls.bridge = module('addon_bridge', cls.root / 'addon_bridge.py')

    @classmethod
    def tearDownClass(cls):
        cls.temporary.cleanup()

    def test_integrity_and_tools(self):
        self.setup.check(self.root)
        self.assertEqual(json.loads((self.root / 'state/check.json').read_text())['bridge_tools'], 24)

    def test_private_bundle_changes_only_metadata_and_preset(self):
        original = self.root / 'runtime/packages/dsh-acycle-0.7.2.tgz'
        private = self.root / 'state/dsh-acycle-0.7.2-light.3.tgz'
        with tarfile.open(original) as first, tarfile.open(private) as second:
            expected = {m.name: first.extractfile(m).read() for m in first if m.isfile()}
            actual = {m.name: second.extractfile(m).read() for m in second if m.isfile()}
        self.assertEqual(expected.keys(), actual.keys())
        for name in expected:
            if name not in ('package/package.json', 'package/cordis.patch.yml'):
                self.assertEqual(expected[name], actual[name], name)
        preset = json.loads(actual['package/cordis.patch.yml'])[0]['insert'][0]
        self.assertEqual(preset['config']['plugins'][0]['config']['python'], str(self.root / 'bin/acycle-python'))
        self.assertEqual(json.loads(actual['package/package.json'])['engines']['dsh'], '0.2.1-rc.3 || 0.2.2-rc.5')
        web = [p for p in preset['config']['plugins'] if p['name'] == '@deepseek-ai/dsh-tool-web']
        self.assertEqual(len(web), 1)
        self.assertEqual(web[0]['config'], {'search': True, 'fetch': True, 'searchTimeoutMs': 60000})
        self.assertTrue((Path(self.settings['workspace']) / 'Newark_Demo/Example-LateTriassicNewarkDepthRank.txt').is_file())

    def test_gui_connection_refresh_and_stale_session(self):
        connection = self.root / 'state/connection.json'
        try:
            self.assertTrue(self.bridge.environment(self.root)['ACYCLE_GUI_SESSION'].endswith('gui-not-open'))
            for name in ('session one', 'session two'):
                folder = self.root / 'state' / name
                folder.mkdir(exist_ok=True)
                (folder / 'session.json').write_text('{"protocol":1}')
                self.setup.write_json(connection, {'protocol': 1, 'workspace': self.settings['workspace'], 'guiSession': str(folder)})
                self.assertEqual(self.bridge.environment(self.root)['ACYCLE_GUI_SESSION'], str(folder))
            (folder / 'session.json').unlink()
            self.assertTrue(self.bridge.environment(self.root)['ACYCLE_GUI_SESSION'].endswith('gui-not-open'))
        finally:
            connection.unlink(missing_ok=True)

    def test_mcp_initialization(self):
        messages = [
            {'jsonrpc': '2.0', 'id': 1, 'method': 'initialize', 'params': {'protocolVersion': '2024-11-05', 'capabilities': {}, 'clientInfo': {'name': 'addon-test', 'version': '1'}}},
            {'jsonrpc': '2.0', 'id': 2, 'method': 'tools/list'}]
        result = subprocess.run([str(self.root / 'bin/acycle-python'), '-m', 'acycle_deepseek.mcp', '--workspace', self.settings['workspace']],
                                input=''.join(json.dumps(m) + '\n' for m in messages), capture_output=True, text=True, check=True)
        replies = [json.loads(line) for line in result.stdout.splitlines()]
        self.assertIn('serverInfo', replies[0]['result'])
        self.assertIn('acycle_report_age_model', {t['name'] for t in replies[1]['result']['tools']})

    def bridge_call(self, name, arguments, timeout=15):
        request = {'action': 'call', 'name': name, 'arguments': arguments,
                   'workspace': self.settings['workspace']}
        process = subprocess.run([str(self.root / 'bin/acycle-python'), '-m', 'acycle_deepseek.harness_bridge'],
            input=json.dumps(request), text=True, capture_output=True, timeout=timeout)
        self.assertNotIn('Traceback', process.stderr)
        return process, json.loads(process.stdout)

    def test_gui_bundled_example_roundtrip(self):
        """Run the real installed bridge against a controlled desktop protocol peer."""
        connection = self.root / 'state/connection.json'
        previous = connection.read_bytes() if connection.exists() else None
        source = self.root / 'runtime/menu/upstream/master/data/Examples/Example-LateTriassicNewarkDepthRank.txt'
        requests, failures = [], []
        with tempfile.TemporaryDirectory(dir=self.root / 'state') as temporary:
            session = Path(temporary)
            (session / 'session.json').write_text('{"protocol":1}')
            connection.write_text(json.dumps({'protocol': 1, 'workspace': self.settings['workspace'], 'guiSession': str(session)}))
            def reply():
                try:
                    deadline = time.monotonic() + 10
                    while time.monotonic() < deadline:
                        pending = list(session.glob('*.request.json'))
                        if pending:
                            request = pending[0]
                            body = json.loads(request.read_text())
                            requests.append(body)
                            data = {'window_id': 'controlled-window', 'revision': 1}
                            target = request.with_name(request.name.replace('.request.json', '.reply.json'))
                            stage = target.with_suffix('.tmp')
                            stage.write_text(json.dumps({'ok': True, 'json': json.dumps(data)}))
                            stage.replace(target)
                            return
                        time.sleep(.02)
                    failures.append('No GUI request arrived')
                except Exception as error:
                    failures.append(str(error))
            worker = threading.Thread(target=reply, daemon=True)
            worker.start()
            try:
                process, result = self.bridge_call('acycle_gui_open', {'feature': 'filter', 'input_path': str(source)})
                worker.join(timeout=11)
                self.assertFalse(failures)
                self.assertEqual(process.returncode, 0, result)
                destination = Path(requests[0]['arguments']['input_path'])
                self.assertTrue(destination.is_relative_to(Path(self.settings['workspace'])))
                self.assertEqual(destination.read_bytes(), source.read_bytes())
                self.assertEqual(result['imported_example']['input_path'], str(destination))
                self.assertTrue(result['imported_example']['byte_identical'])
                self.assertEqual(result['window_id'], 'controlled-window')
            finally:
                worker.join(timeout=11)
                if previous is None:
                    connection.unlink(missing_ok=True)
                else:
                    connection.write_bytes(previous)

    def test_gui_external_and_symlink_inputs_return_structured_errors(self):
        with tempfile.TemporaryDirectory(dir=self.root) as temporary:
            outside = Path(temporary) / 'external.txt'
            outside.write_text('0 1\n1 2\n')
            link = Path(self.settings['workspace']) / 'outside-link.txt'
            link.symlink_to(outside)
            try:
                for source in (outside, link):
                    process, result = self.bridge_call('acycle_gui_open', {'feature': 'filter', 'input_path': str(source)})
                    self.assertEqual(process.returncode, 1)
                    self.assertEqual(result['code'], 'ACYCLE_INPUT_OUTSIDE_WORKSPACE')
                    self.assertFalse(result['retry_same_request'])
                    self.assertIn('acycle_import_attachment', result['error'])
                process, result = self.bridge_call('acycle_capabilities', {})
                self.assertEqual(process.returncode, 0)
                self.assertEqual(result['workspace'], self.settings['workspace'])
            finally:
                link.unlink(missing_ok=True)

    def test_gui_disconnected_returns_actionable_error(self):
        source = Path(self.settings['workspace']) / 'Newark_Demo/Example-LateTriassicNewarkDepthRank.txt'
        process, result = self.bridge_call('acycle_gui_open', {'feature': 'filter', 'input_path': str(source)})
        self.assertEqual(process.returncode, 1)
        self.assertEqual(result['code'], 'ACYCLE_GUI_NOT_CONNECTED')
        self.assertIn('Open-Acycle.command', result['error'])

    def test_gui_import_preserves_modified_files_and_workspace_boundary(self):
        source = self.root / 'runtime/menu/upstream/master/data/Examples/Example-LateTriassicNewarkDepthRank.txt'
        args = {'feature': 'filter', 'input_path': str(source)}
        changed, _ = self.bridge.gui_input(args, self.settings['workspace'], self.root)
        destination = Path(changed['input_path'])
        original = source.read_bytes()
        try:
            destination.write_bytes(b'user edited result')
            with self.assertRaisesRegex(ValueError, 'not overwritten'):
                self.bridge.gui_input(args, self.settings['workspace'], self.root)
            self.assertEqual(destination.read_bytes(), b'user edited result')
            source.write_bytes(original + b'edited')
            with self.assertRaisesRegex(ValueError, 'differs from the release manifest'):
                self.bridge.gui_input(args, self.settings['workspace'], self.root)
        finally:
            source.write_bytes(original)
            destination.write_bytes(original)
        with tempfile.TemporaryDirectory(dir=self.root) as temporary:
            alternate = Path(temporary) / 'workspace'
            alternate.mkdir()
            (alternate / 'inputs').symlink_to(self.root / 'state', target_is_directory=True)
            with self.assertRaisesRegex(ValueError, 'must remain inside'):
                self.bridge.gui_input(args, alternate, self.root)

    def test_scientific_failure_keeps_run_record(self):
        code = """import json,sys
sys.path.insert(0,sys.argv[1])
import addon_bridge
from acycle_deepseek.tools import RunError
record={'status':'failed','run_id':'fixture-run','error':'scientific failure','diagnostics':['fixture diagnostic']}
print(json.dumps(addon_bridge.failure(RunError(record),{})))
"""
        process = subprocess.run([str(self.root / '.venv/bin/python'), '-I', '-c', code, str(self.root)],
                                 check=True, text=True, capture_output=True)
        result = json.loads(process.stdout)
        self.assertEqual(result['run_id'], 'fixture-run')
        self.assertEqual(result['diagnostics'], ['fixture diagnostic'])

    def fake_host(self, directory):
        app = directory / 'DeepSeek Harness.app'
        cli = app / 'Contents/Resources/runtime/cli/bin/dsh'
        cli.parent.mkdir(parents=True)
        cli.write_text('#!' + sys.executable + '\n' + FAKE_CLI)
        cli.chmod(0o755)
        (app / 'Contents/test-version').write_text('0.2.2-rc.5')
        home = directory / 'DSH home'
        profile = home / 'profiles/desktop'
        profile.mkdir(parents=True)
        before = {'dependencies': {'unrelated': '1.0.0'}, 'dsh': {'profile': {'bundles': ['@deepseek-ai/dsh-base', 'unrelated']}}, 'custom': {'keep': True}}
        (profile / 'package.json').write_text(json.dumps(before))
        (profile / 'cordis.patch.yml').write_text('# Keep this comment\n- id: unrelated\n  config: {keep: true}\n')
        args = argparse.Namespace(**vars(self.arguments))
        args.app, args.dsh_home = str(app), str(home)
        return args, app, profile, before

    def test_simulated_cli_install_repeat_remove_preserves_other_settings(self):
        with tempfile.TemporaryDirectory(dir=self.root) as folder:
            args, app, profile, before = self.fake_host(Path(folder))
            original_patch = (profile / 'cordis.patch.yml').read_bytes()
            with patch.object(self.setup.sys, 'platform', 'darwin'):
                self.setup.install(args, self.root)
                self.setup.install(args, self.root)
                current = json.loads((profile / 'package.json').read_text())
                current['custom']['edited_after_install'] = 42
                (profile / 'package.json').write_text(json.dumps(current))
                self.setup.remove(args, self.root)
                self.setup.remove(args, self.root)
            expected = {**before, 'custom': {**before['custom'], 'edited_after_install': 42}}
            self.assertEqual(json.loads((profile / 'package.json').read_text()), expected)
            self.assertEqual((profile / 'cordis.patch.yml').read_bytes(), original_patch)

    def test_unsupported_host_leaves_profile_untouched(self):
        with tempfile.TemporaryDirectory(dir=self.root) as folder:
            args, app, profile, _ = self.fake_host(Path(folder))
            (app / 'Contents/test-version').write_text('0.2.3-alpha.3')
            before = (profile / 'package.json').read_bytes()
            with patch.object(self.setup.sys, 'platform', 'darwin'), self.assertRaisesRegex(ValueError, '0.2.3-alpha.3'):
                self.setup.install(args, self.root)
            self.assertEqual((profile / 'package.json').read_bytes(), before)

    def test_existing_plugin_is_not_overwritten(self):
        with tempfile.TemporaryDirectory(dir=self.root) as folder:
            args, app, profile, before = self.fake_host(Path(folder))
            before['dependencies']['dsh-acycle'] = '0.5.1'
            (profile / 'package.json').write_text(json.dumps(before))
            with patch.object(self.setup.sys, 'platform', 'darwin'), self.assertRaisesRegex(ValueError, '另一份'):
                self.setup.install(args, self.root)
            self.assertEqual(json.loads((profile / 'package.json').read_text()), before)

    def test_unsafe_payload_paths(self):
        for name in ('../../elsewhere', '/absolute', 'dir/../escape', 'dir\\evil'):
            with self.assertRaises(ValueError):
                self.setup.relative_path(name)

    def test_update_rejects_a_locally_modified_installer(self):
        update = module('addon_updater_verify', UPDATE / 'update.py')
        update.verify(self.root, UPDATE)
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / 'setup.py').write_text('# locally modified\n')
            with self.assertRaisesRegex(ValueError, '现有 setup.py'):
                update.verify(root, UPDATE)

    def test_upgrade_from_previous_light_versions_preserves_paths(self):
        update = module('addon_updater_install', UPDATE / 'update.py')
        setup_file = self.root / 'setup.py'
        new_bytes = setup_file.read_bytes()
        bridge_file = self.root / 'addon_bridge.py'
        new_bridge = bridge_file.read_bytes()
        legacy_bridge = (Path(__file__).parent / 'fixtures/addon-bridge-light-2.py').read_bytes()
        saved_settings = dict(self.setup.configured(self.root))
        real_run = subprocess.run
        try:
          for version in (1, 2):
            legacy_bytes = (Path(__file__).parent / f'fixtures/setup-light-{version}.py').read_bytes()
            (self.root / 'state/setup.before-repair-3.py').unlink(missing_ok=True)
            (self.root / 'state/addon_bridge.before-repair-3.py').unlink(missing_ok=True)
            with tempfile.TemporaryDirectory(dir=self.root) as folder:
                args, app, profile, _ = self.fake_host(Path(folder))
                setup_file.write_bytes(legacy_bytes)
                bridge_file.write_bytes(legacy_bridge)
                legacy = module('legacy_setup', setup_file)
                with patch.object(self.setup.sys, 'platform', 'darwin'):
                    legacy.install(args, self.root)
                    self.assertEqual(legacy.installed_package(profile)['version'], f'0.7.2-light.{version}')

                    def dispatch(argv, *positional, **keyword):
                        # Keep the fixture's macOS platform in-process; the real
                        # official-command boundary is exercised by the fake CLI.
                        if len(argv) > 3 and str(argv[2]) == str(setup_file):
                            upgraded = module('upgraded_setup', setup_file)
                            upgraded.install(args, self.root)
                            return subprocess.CompletedProcess(argv, 0)
                        return real_run(argv, *positional, **keyword)

                    with patch.object(subprocess, 'run', side_effect=dispatch):
                        update.update(self.root, args, UPDATE)
                self.assertEqual(self.setup.installed_package(profile)['version'], '0.7.2-light.3')
                settings = self.setup.configured(self.root)
                for key in ('root', 'matlab', 'workspace', 'python'):
                    self.assertEqual(settings[key], saved_settings[key])
                self.assertEqual((self.root / 'state/setup.before-repair-3.py').read_bytes(), legacy_bytes)
                self.assertEqual((self.root / 'state/addon_bridge.before-repair-3.py').read_bytes(), legacy_bridge)
                self.assertEqual(setup_file.read_bytes(), new_bytes)
                self.assertEqual(bridge_file.read_bytes(), new_bridge)
        finally:
            setup_file.write_bytes(new_bytes)
            bridge_file.write_bytes(new_bridge)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('package', type=Path)
    args = parser.parse_args()
    PACKAGE = args.package.resolve()
    UPDATE = PACKAGE.parent / 'Acycle_Harness_Repair_0.7.2-3'
    unittest.main(argv=[sys.argv[0]], verbosity=2)
