from pathlib import Path
import os,sys,subprocess as sp,time,signal,json,runpy,traceback
from prepare import take, state, here, root
out=Path(os.environ['OUT'])
out.mkdir(parents=True,exist_ok=True)
def waitfor(path,seconds):
    for _ in range(int(seconds*4)):
        if path.is_file():return
        time.sleep(.25)
    raise TimeoutError(path.name)
def check(d):
    if (d/'state/STOP').exists():raise RuntimeError('stopped')
def start():
    return sp.Popen(['/usr/sbin/screencapture','-x','-D','1','-V','1020',str(root/'take.mov')],stdin=sp.DEVNULL,start_new_session=True)
def stop(p):
    if p.poll() is None:p.send_signal(signal.SIGINT)
    p.wait(timeout=28)
    if not (root/'take.mov').is_file():raise RuntimeError('recording failed')
def sample():
    waitfor(state/'desktop.json',320)
    time.sleep(2)
    p=start()
    try:
        time.sleep(2)
        runpy.run_path(str(here/'preview.py'))['preview'](take,dict(python=sys.executable),check)
        time.sleep(3)
    finally:stop(p)
def execute(action):
    try:
        action()
        (state/'passed').touch()
    except Exception as e:
        print('Recording interrupted:',str(e)[:280],flush=True)
        raise
    finally:(state/'finished').touch()
if __name__=='__main__':execute(sample)
