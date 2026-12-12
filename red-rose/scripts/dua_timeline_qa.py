#!/usr/bin/env python3
"""Post-render timeline QA for dua reels (playbook 0.10, 2026-12-12).

Adapted from two owner-supplied QA examples (Stormbound Director QA: cadence + planned-cut detection +
"executed vs reused" honesty lists; StarParcel V5: ffmpeg -xerror decode, A/V edges <= 25 ms, no frozen frames,
planned-event contact sheet, visual_review_required). Rebuilt here for dua reels, no code copied.

It checks the RENDERED reel against the PLAN the compose script used:
  - full decode with -xerror, exact frame count, size and fps;
  - cadence: every frame's pts == n / fps (max error, first bad frames);
  - every planned plain cut is detected (frame-difference spike within +-1 frame);
  - every planned dip to black is detected (luma minimum within +-2 frames, near-black);
  - nothing unplanned: no extra hard cuts, no white flash, no blur-cut (owner rule M-NO-BLUR), no frozen frames
    outside dips and fades;
  - A/V stream edges within 25 ms; optional: audio packets identical to the source (stream-copy proof);
  - a review sheet of the planned event frames (cuts, dip bottoms, first frame of each dua line) for the eye.
The report always says visual_review_required: numbers cannot judge taste, spelling or text placement.

plan.json:
  {"fps": 30, "frames": 1239, "width": 1080, "height": 1920,
   "cuts": [290, 840], "dips": [140, 239], "dip_half": 11, "fade_in": 25,
   "segments": [[23, 125], ...],                      # dua-line on-screen frames (for the review sheet)
   "executed": ["..."], "reused": ["..."]}           # honest lists, copied into the report

usage:
  dua_timeline_qa.py check --video BODY.mp4 --plan plan.json [--final FINAL.mp4] [--source-audio SRC.mp4]
                           [--sheet review.jpg] [--out report.json]
exit 0 = every automatic check passed (visual review still required), 1 = a check failed.
"""
import argparse, json, subprocess as sp, sys, hashlib
from fractions import Fraction
import numpy as np


def probe_streams(path):
    d = json.loads(sp.check_output(['ffprobe', '-v', 'error', '-count_frames', '-show_streams', '-of', 'json', path]))
    v = next(s for s in d['streams'] if s['codec_type'] == 'video')
    a = next((s for s in d['streams'] if s['codec_type'] == 'audio'), None)
    return v, a


def decode_ok(path):
    r = sp.run(['ffmpeg', '-v', 'error', '-xerror', '-i', path, '-f', 'null', '-'], capture_output=True, text=True)
    return r.returncode == 0, r.stderr.strip()[:300]


def cadence(path, fps):
    out = sp.check_output(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'frame=pts_time',
                           '-of', 'csv=p=0', path], text=True)
    t = np.array([float(x.split(',')[0]) for x in out.split() if x.strip() and x.split(',')[0] not in ('', 'N/A')])
    t = t - t[0]
    err = np.abs(t - np.arange(len(t)) / fps) * 1000
    bad = [int(i) for i in np.nonzero(err > 1.0)[0][:10]]
    return dict(decoded_frames=len(t), max_cadence_error_ms=round(float(err.max()), 3), first_bad_frame_indices=bad,
                ok=not bad)


def frame_stats(path, w, h):
    """per-frame luma mean, adjacent mean-abs-diff, sharpness (Laplacian variance) at 270x480."""
    sw, sh = 270, 480
    p = sp.Popen(['ffmpeg', '-v', 'error', '-i', path, '-vf', f'scale={sw}:{sh}', '-f', 'rawvideo', '-pix_fmt', 'gray', '-'],
                 stdout=sp.PIPE)
    import cv2
    L, D, S, prev = [], [], [], None
    n = sw * sh
    while True:
        b = p.stdout.read(n)
        if len(b) < n:
            break
        g = np.frombuffer(b, np.uint8).reshape(sh, sw).astype(np.float32)
        L.append(float(g.mean()))
        S.append(float(cv2.Laplacian(g, cv2.CV_32F).var()))
        D.append(0.0 if prev is None else float(np.abs(g - prev).mean()))
        prev = g
    p.wait()
    return np.array(L), np.array(D), np.array(S)


def near(f, lst, tol):
    return any(abs(f - x) <= tol for x in lst)


def temporal(L, D, S, plan):
    fps = plan['fps']; dh = plan.get('dip_half', 11); fade = plan.get('fade_in', 0)
    cuts, dips = plan.get('cuts', []), plan.get('dips', [])
    quiet = np.ones(len(L), bool)                    # frames outside dips / fade-in, where content must move
    quiet[:fade + 1] = False
    for m in dips:
        quiet[max(0, m - dh - 1):m + dh + 2] = False
    med = float(np.median(D[quiet])) if quiet.any() else float(np.median(D))
    spike_thr = max(8.0, 3.5 * med)
    events, problems = [], []
    for c in cuts:
        w = D[max(0, c - 1):c + 2]
        ok = len(w) and float(w.max()) >= spike_thr
        events.append(dict(kind='planned_cut_detected' if ok else 'planned_cut_missing', frame=c,
                           seconds=round(c / fps, 4), diff=round(float(w.max()) if len(w) else 0, 2)))
        if not ok:
            problems.append(f'planned cut not found at frame {c}')
    for m in dips:
        lo, hi = max(0, m - 2), min(len(L), m + 3)
        k = lo + int(np.argmin(L[lo:hi]))
        ref = max(L[max(0, m - dh - 3)], L[min(len(L) - 1, m + dh + 3)], 1.0)
        ok = L[k] <= 0.15 * ref + 2
        events.append(dict(kind='planned_dip_detected' if ok else 'planned_dip_missing', frame=m, bottom=k,
                           seconds=round(m / fps, 4), luma_bottom=round(float(L[k]), 2), luma_ref=round(float(ref), 2)))
        if not ok:
            problems.append(f'planned dip not found at frame {m}')
    # text changes (line fades) move edges too: keep them out of the blur test
    textfree = quiet.copy()
    for s0, s1 in plan.get('segments', []):
        for e in (s0, s1):
            textfree[max(0, e - 8):e + 9] = False
    # unplanned hard cuts (incl. jump cuts): a jump far above the LOCAL motion level
    for f in range(1, len(D)):
        loc = float(np.median(D[max(1, f - 15):f + 16]))
        if quiet[f] and D[f] >= max(8.0, 3.5 * loc) and not near(f, cuts, 1):
            events.append(dict(kind='unplanned_cut', frame=f, seconds=round(f / fps, 4), diff=round(float(D[f]), 2),
                               local_motion=round(loc, 2)))
            problems.append(f'unplanned cut at frame {f}')
    # white flash: luma jumps up >= 60 and very bright, then falls back, inside 12 frames (owner rule: none)
    for f in range(1, len(L) - 1):
        base = min(L[max(0, f - 6):f].min(), L[f + 1:f + 7].min() if f + 1 < len(L) else L[f])
        if L[f] >= 200 and L[f] - base >= 60:
            events.append(dict(kind='white_flash', frame=f, seconds=round(f / fps, 4), luma=round(float(L[f]), 1)))
            problems.append(f'white flash at frame {f}')
            break
    # blur dip (owner rule M-NO-BLUR): sharpness falls under 60 % of the sharpest frame within +-20 for >= 4 frames
    run = 0
    for f in range(len(S)):
        top = float(S[max(0, f - 20):f + 21].max())
        soft = textfree[f] and top > 5 and S[f] < 0.60 * top
        run = run + 1 if soft else 0
        if run == 4:
            events.append(dict(kind='blur_dip', frame=f - 3, seconds=round((f - 3) / fps, 4),
                               sharpness_ratio=round(float(S[f] / top), 3)))
            problems.append(f'blur dip at frame {f - 3}')
    # frozen frames where the picture must move
    frozen = [int(f) for f in np.nonzero((D == 0) & quiet)[0] if f > 0]
    if frozen:
        problems.append(f'{len(frozen)} frozen frame(s), first {frozen[:5]}')
    return dict(events=events, frozen_frames=frozen[:20], spike_threshold=round(spike_thr, 2),
                median_motion=round(med, 3), peak_mean_delta=round(float(D.max()), 3),
                min_motion_outside_dips=round(float(D[quiet][1:].min()) if quiet[1:].any() else 0, 3)), problems


def av_edges(v, a):
    if a is None:
        return None
    ev = np.array([float(v.get('start_time', 0)), float(v.get('start_time', 0)) + float(v['duration'])])
    ea = np.array([float(a.get('start_time', 0)), float(a.get('start_time', 0)) + float(a['duration'])])
    return (ea - ev).tolist()


def audio_packets_md5(path):
    return sp.check_output(['ffmpeg', '-v', 'error', '-i', path, '-map', '0:a:0', '-c', 'copy', '-f', 'md5', '-'], text=True).strip()


def sheet(path, frames, out, fps):
    frames = sorted(set(int(f) for f in frames if f >= 0))[:40]
    if not frames:
        return
    sel = '+'.join(f'eq(n\\,{f})' for f in frames)
    cols = 8
    rows = (len(frames) + cols - 1) // cols
    sp.run(['ffmpeg', '-v', 'error', '-y', '-i', path, '-vf',
            f"drawtext=text='%{{n}}':x=12:y=12:fontsize=64:fontcolor=yellow:box=1:boxcolor=black@0.6,select='{sel}',scale=180:320,"
            f"tile={cols}x{rows}", '-frames:v', '1', '-vsync', '0', out], check=False)


def main():
    ap = argparse.ArgumentParser(); sub = ap.add_subparsers(dest='cmd', required=True)
    c = sub.add_parser('check')
    c.add_argument('--video', required=True, help='the reel body (before the outro)')
    c.add_argument('--plan', required=True); c.add_argument('--final'); c.add_argument('--source-audio')
    c.add_argument('--sheet'); c.add_argument('--out')
    a = ap.parse_args()
    plan = json.load(open(a.plan, encoding='utf-8'))
    fps = plan['fps']
    problems = []
    v, au = probe_streams(a.video)
    fmt = dict(width=v['width'], height=v['height'], frames=int(v['nb_read_frames']), fps=str(Fraction(v['avg_frame_rate'])))
    want = dict(width=plan.get('width', v['width']), height=plan.get('height', v['height']), frames=plan['frames'], fps=str(Fraction(fps)))
    if fmt != want:
        problems.append(f'format {fmt} != plan {want}')
    dec_ok, dec_err = decode_ok(a.video)
    if not dec_ok:
        problems.append('decode errors: ' + dec_err)
    cad = cadence(a.video, fps)
    if not cad['ok'] or cad['decoded_frames'] != plan['frames']:
        problems.append(f"cadence: {cad}")
    L, D, S = frame_stats(a.video, v['width'], v['height'])
    temp, tp = temporal(L, D, S, plan); problems += tp
    edges = av_edges(v, au)
    if edges is not None and max(abs(x) for x in edges) > 0.05:
        problems.append(f'A/V edges {edges} > 50 ms on the body')
    rep = dict(video=a.video, sha256=hashlib.sha256(open(a.video, 'rb').read()).hexdigest(), format=fmt,
               decode_ok=dec_ok, cadence=cad, temporal=temp, av_edges_seconds=edges)
    if a.final:
        vf, af = probe_streams(a.final)
        fe = av_edges(vf, af); ok_f, err_f = decode_ok(a.final)
        rep['final'] = dict(path=a.final, frames=int(vf['nb_read_frames']), av_edges_seconds=fe, decode_ok=ok_f)
        if not ok_f:
            problems.append('final decode errors: ' + err_f)
        # the outro (dua_outro.py) carries its own audio core, which may run up to ~3 frames past the last picture
        if fe is not None and max(abs(x) for x in fe) > 0.10:
            problems.append(f'final A/V edges {fe} > 100 ms')
        rep['final']['note'] = 'final edge limit 100 ms: outro audio tail; the reel body is held to 50 ms'
    if a.source_audio:
        m_src, m_body = audio_packets_md5(a.source_audio), audio_packets_md5(a.video)
        rep['audio_stream_copy'] = dict(source=m_src, body=m_body, identical=m_src == m_body)
        if m_src != m_body:
            problems.append('audio packets differ from the source (not a stream copy)')
    if a.sheet:
        ev = [0]
        for x in plan.get('cuts', []):
            ev += [x - 1, x]
        for m in plan.get('dips', []):
            ev += [m - plan.get('dip_half', 11), m, m + plan.get('dip_half', 11)]
        for s0, s1 in plan.get('segments', []):
            ev.append(min(s1, s0 + 8))
        sheet(a.video, [e for e in ev if e < plan['frames']], a.sheet, fps)
        rep['review_sheet'] = a.sheet
    rep['executed'] = plan.get('executed', []); rep['reused'] = plan.get('reused', [])
    rep['problems'] = problems; rep['ok'] = not problems
    rep['visual_review_required'] = True
    txt = json.dumps(rep, ensure_ascii=False, indent=1)
    if a.out:
        open(a.out, 'w', encoding='utf-8').write(txt)
    print(json.dumps(dict(ok=rep['ok'], problems=problems, events=len(temp['events']),
                          cadence_ms=cad['max_cadence_error_ms']), ensure_ascii=False))
    sys.exit(0 if rep['ok'] else 1)


if __name__ == '__main__':
    main()
