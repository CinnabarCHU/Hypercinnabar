"""Prepare one isolated participant before the runner receives any secret."""
import hashlib, importlib.util, json, os, sys, tarfile, zipfile
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'cip-open'))
import prepare
def setup(root,case):
 assert not any(os.getenv(k) for k in ('DEEPSEEK_API_KEY','OPENAI_API_KEY'))
 root.mkdir(mode=0o700,parents=True,exist_ok=False)
 # This creates only participant data: no answer key, scoring script or generation code.
 prepare.prepare(case,root/'inputs')
 ws=root/'workspace';ws.mkdir()
 b=json.loads((root/'inputs/brief.json').read_bytes())
 for name,h in b['hashes'].items():
  data=(root/'inputs'/name).read_bytes()
  assert prepare.sha(data)==h
  (ws/name).write_bytes(data)
 archive=root/'light.zip';archive.write_bytes(prepare.fetch('light'))
 addon=root/'Acycle_Harness_Light_0.7.2-3'
 with zipfile.ZipFile(archive) as z:
  assert all((root/n).resolve().is_relative_to(addon) for n in z.namelist())
  z.extractall(root)
 # Exercise the same wheel and full pinned manifest as a fresh repaired Light install.
 sys.path.insert(0,str(HERE.parents[2]/'release/light-addon'))
 from repair_native import rebuild_payload
 wheel_hash=rebuild_payload(addon, HERE.parents[2]/'.ci-acycle')
 (root/'wheel.sha256').write_text(wheel_hash)
 spec=importlib.util.spec_from_file_location('light',addon/'setup.py')
 light=importlib.util.module_from_spec(spec);spec.loader.exec_module(light)
 light.unpack(addon);python=light.python_environment(addon)
 with tarfile.open(addon/'runtime/packages/dsh-acycle-0.7.2.tgz') as z:
  z.extractall(root/'plugin',filter='data')
 entry=root/'plugin/package/index.mjs'
 assert prepare.sha(entry.read_bytes())=='ce597b8a3e0eb8b22f06d1abc1a590f09e31a5987ad612d053c7ea8571c8ece4'
 matlab=os.environ['MATLAB_EXECUTABLE']
 light.write_json(addon/'state/settings.json',dict(root=str(addon),workspace=str(ws),matlab=matlab,python=str(python)))
 import shlex
 wrapper=root/'acycle-python'
 wrapper.write_text('#!/bin/sh\nunset NODE_OPTIONS\nexec '+shlex.join([str(python),'-I',str(addon/'addon_bridge.py')])+' "$@"\n')
 wrapper.chmod(0o700)
if __name__=='__main__':setup(Path(sys.argv[1]).resolve(),sys.argv[2])
