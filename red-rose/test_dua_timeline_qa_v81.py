"""Playbook 0.10: post-render timeline QA catches planned events and forbidden ones (white flash, blur dip)."""
import os, sys, json, subprocess, tempfile
import numpy as np, cv2
HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, 'scripts', 'dua_timeline_qa.py')
W, H, N, FPS = 216, 384, 90, 30


def _video(path, flash=None, blur=None):
    rng = np.random.default_rng(7)
    a = (rng.random((H * 2, W * 2)) * 255).astype(np.uint8)
    b = (rng.random((H * 2, W * 2)) * 255).astype(np.uint8)
    yy = np.linspace(0, 1, H * 2)[:, None]
    a = np.clip(cv2.GaussianBlur(a, (0, 0), 1.5) * 0.5 + 150 * yy, 0, 255).astype(np.uint8)          # scene A: bright below
    b = np.clip(cv2.GaussianBlur(b, (0, 0), 1.5) * 0.5 + 150 * (1 - yy), 0, 255).astype(np.uint8)    # scene B: bright above
    p = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'gray', '-s', f'{W}x{H}', '-r', str(FPS),
                          '-i', '-', '-c:v', 'libx264', '-crf', '12', '-pix_fmt', 'yuv420p', path], stdin=subprocess.PIPE)
    for f in range(N):
        src = a if f < 30 else b                       # planned plain cut at 30
        fr = src[f:f + H, f:f + W].copy()   # 1 px drift a frame so nothing freezes
        g = 1.0
        if abs(f - 60) <= 6:                          # planned dip to black at 60
            g = abs(f - 60) / 6
        fr = (fr.astype(np.float32) * g)
        if flash and flash <= f < flash + 3:
            fr = np.full_like(fr, 250)
        if blur and blur <= f < blur + 6:
            fr = cv2.GaussianBlur(fr, (0, 0), 6)
        p.stdin.write(np.clip(fr, 0, 255).astype(np.uint8).tobytes())
    p.stdin.close(); p.wait()


def _run(**kw):
    d = tempfile.mkdtemp(); v = os.path.join(d, 'v.mp4'); _video(v, **kw)
    plan = os.path.join(d, 'plan.json')
    json.dump(dict(fps=FPS, frames=N, width=W, height=H, cuts=[30], dips=[60], dip_half=6, fade_in=0), open(plan, 'w'))
    r = subprocess.run([sys.executable, TOOL, 'check', '--video', v, '--plan', plan, '--out', os.path.join(d, 'r.json')],
                       capture_output=True, text=True)
    return r.returncode, json.load(open(os.path.join(d, 'r.json')))


def test_clean_timeline_passes():
    code, r = _run()
    kinds = [e['kind'] for e in r['temporal']['events']]
    assert code == 0, r['problems']
    assert 'planned_cut_detected' in kinds and 'planned_dip_detected' in kinds
    assert r['visual_review_required'] is True and r['cadence']['ok']


def test_white_flash_fails():
    code, r = _run(flash=15)
    assert code == 1 and any('white flash' in p for p in r['problems'])


def test_blur_dip_fails():
    code, r = _run(blur=40)
    assert code == 1 and any('blur' in p for p in r['problems'])
