"""Replay the three fixed tool arguments on MATLAB, before any paid requests."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from acycle_deepseek.tools import dispatch

if any(os.environ.get(k) for k in ("OPENAI_API_KEY", "DEEPSEEK_API_KEY")):
    raise SystemExit("Numerical preflight must not receive provider credentials")
addon=Path(sys.argv[1]).resolve()
source=addon/"runtime/menu/upstream/master"
os.environ.update(ACYCLE_ROOT=str(source),ACYCLE_BACKEND="local")
with tempfile.TemporaryDirectory(dir=os.environ["RUNNER_TEMP"]) as scratch:
    workspace=Path(scratch)/"workspace"
    workspace.mkdir()
    cal=workspace/"linear-calibration.csv"
    cal.write_bytes(b"0,0\n2,4\n4,8\n")
    newark=workspace/"Example-LateTriassicNewarkDepthRank.txt"
    shutil.copyfile(addon/"Newark_Demo"/newark.name,newark)
    def call(tool,args):
        record=dispatch(tool,args,workspace)
        return {key:record[key] for key in ("run_id","status","input_sha256")}
    interp=call("acycle_interpolate_pro",{"input_path":str(cal),"parameters":{
        "method":"linear","dt":1,"gap_policy":"interpolate","endpoint_policy":"strict_grid","coordinate_unit":"dimensionless"}})
    base=call("acycle_analyze",{"input_path":str(newark),"parameters":{
        "coordinate_unit":"input coordinate unit","detrend":"linear","mtm_nw":2,
        "nfft":16384,"evolution":False,"filter_method":"gaussian","filter_band":[.02,.04]}})
    child=call("acycle_rerun",{"run_id":base["run_id"],"parameter_patch":{"filter_band":[.02,.05]}})
    manifest=Path(scratch)/"manifest.json"
    manifest.write_text(json.dumps({"origin":"credential_free_preflight","workspace":str(workspace),
        "acycle_root":str(source),"cases":{"interpolation":interp,"newark":base,"rerun":child}}))
    target=Path(scratch)/"numerical.json"
    def q(path):
        return "'" + str(path).replace("'","''") + "'"
    cmd=f"addpath({q(Path(__file__).resolve().parent)}); verify_matlab({q(manifest)},{q(target)});"
    subprocess.run([os.environ["MATLAB_EXECUTABLE"],"-batch",cmd],check=True)
    assert json.loads(target.read_text())["status"]=="passed"
