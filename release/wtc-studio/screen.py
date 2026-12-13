"""Capture only the public study on this fresh runner. No microphone or webcam input."""
from pathlib import Path
import json, os, subprocess as sp, time, re, shutil, signal
from prepare import take, state, here, root
out=Path(os.environ['OUT'])
out.mkdir(parents=True,exist_ok=True)
def waitfor(path,seconds):
    for _ in range(int(seconds*4)):
        if path.is_file():return
        time.sleep(.25)
    raise TimeoutError(path.name)
def settings():
    return json.loads((root/'capture.json').read_text())
def start():
    cfg=settings()
    cmd=[cfg['bin'],'-nostats','-hide_banner','-y','-f','avfoundation','-framerate','25',
         '-capture_cursor','0','-i',str(cfg['display'])+':none','-an',
         '-vf','fps=15','-pix_fmt','yuv420p',
         '-c:v','libx264','-preset','veryfast','-crf','22','-g','45',
         '-movflags','+frag_keyframe+empty_moov+default_base_moof',str(root/'capture.mp4')]
    with (root/'encoder.log').open('wb') as log:
        return sp.Popen(cmd,stdin=sp.PIPE,stdout=sp.DEVNULL,stderr=log,start_new_session=True)
def stop(p):
    if p.poll() is None:
        try:
            p.stdin.write(b'q\n');p.stdin.flush()
        except BrokenPipeError:pass
    try:p.wait(timeout=10)
    except sp.TimeoutExpired:
        p.send_signal(signal.SIGTERM)
        p.wait(timeout=12)
    if p.returncode or not (root/'capture.mp4').is_file():
        print((root/'encoder.log').read_text(errors='ignore')[-800:])
        raise RuntimeError('Video encoding failed')
def probe():
    import imageio_ffmpeg
    root.mkdir(exist_ok=True)
    ff=imageio_ffmpeg.get_ffmpeg_exe()
    def screen(ff):
        r=sp.run([ff,'-hide_banner','-f','avfoundation','-list_devices','true','-i',''],capture_output=True,text=True,timeout=14)
        return re.search(r'\[(\d+)\]\s+Capture screen 0',r.stderr)
    m=screen(ff)
    if not m or 'libx264' not in sp.check_output([ff,'-hide_banner','-encoders'],text=True):
        env=dict(os.environ,HOMEBREW_NO_AUTO_UPDATE='1')
        if not shutil.which('ffmpeg'):sp.run(['brew','install','ffmpeg'],env=env,check=True,timeout=240)
        ff=shutil.which('ffmpeg');m=screen(ff)
    assert m,'Main screen not found in AVFoundation'
    (root/'capture.json').write_text(json.dumps(dict(bin=ff,display=m[1])))
    p=start()
    time.sleep(5)
    stop(p)
    check=sp.run([ff,'-hide_banner','-i',str(root/'capture.mp4'),'-frames:v','4','-f','null','-'],capture_output=True,text=True,check=True)
    log=(root/'encoder.log').read_text(errors='ignore')
    print(log[-1800:]);print(check.stderr[-1100:])
    expected='1280x720' if os.getenv('STUDIO_WIDTH')=='1280' else '1920x1080'
    assert expected in log and expected in check.stderr and 'Video:' in check.stderr
    (root/'capture.mp4').unlink()
if __name__=='__main__':probe()
