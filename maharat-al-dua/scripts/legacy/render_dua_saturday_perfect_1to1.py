import cv2, numpy as np, os, json, subprocess, time, gc
from PIL import Image, ImageDraw, ImageFont, ImageFilter

t0 = time.time()
W, H = 1080, 1920
FPS = 30.0
TOTAL_FRAMES = 881

SRC_VIDEO = "user_uploaded_files/ttl=63d/user_uploaded/E8AFA6B9-7E9C-44E0-BA07-76362F5B7621_PhotosSafe_دعاء يوم السبت 5⧸12⧸2026🌺🌸🌹🌷 #ادعية #دعاء_يوم_السبت #ادعية_اسلامية_ [7715396259795881237].mp4"
SRC_AUDIO = "work/dua_saturday/src_audio.m4a"
ASSET_DIR = "work/dua_saturday/extracted_v2_1080"
OUT_MP4   = "/working_dir/c_6e76e9b2fc67bd32/artifacts/file_generation/ttl=63d/output/dua_saturday_5_12_2026_perfect_1to1_elkosif_1080p.mp4"
os.makedirs(os.path.dirname(OUT_MP4), exist_ok=True)

# ---------------------------------------------------------
# 1. SURGICAL MICRO-FIX FOR SHOT 2 (tulip petal above أ) & SHOT 7 (2 tan specks)
# ---------------------------------------------------------
def fix_shot2_and_shot7():
    cap = cv2.VideoCapture(SRC_VIDEO)

    # --- Fix Shot 7 ("يارب"): strict vivid lime-gold HSV (H in 28..48, S >= 115) ---
    frs7 = []
    for fn in range(490, 511, 2):
        cap.set(cv2.CAP_PROP_POS_FRAMES, fn)
        ret, fr = cap.read()
        if ret:
            frs7.append(fr[555:725, 245:475])
    med7 = np.median(np.stack(frs7, axis=0).astype(np.float32), axis=0).astype(np.uint8)
    hsv7 = cv2.cvtColor(med7, cv2.COLOR_BGR2HSV)
    H7, S7, V7 = hsv7[:,:,0], hsv7[:,:,1], hsv7[:,:,2]
    fill7 = ((H7 >= 27) & (H7 <= 48) & (S7 >= 115) & (V7 >= 115)).astype(np.uint8)
    nl, lbl, st, _ = cv2.connectedComponentsWithStats(fill7, connectivity=8)
    clean7 = np.zeros_like(fill7)
    for i in range(1, nl):
        if st[i, cv2.CC_STAT_AREA] >= 12:
            clean7[lbl == i] = 1
    # 2x supersample
    h, w = med7.shape[:2]
    w2, h2 = w*2, h*2
    fu = cv2.GaussianBlur(cv2.resize(clean7.astype(np.float32), (w2, h2), interpolation=cv2.INTER_CUBIC), (3,3), 0.7)
    fa = np.clip((fu - 0.35)/0.30, 0.0, 1.0)
    fb = (fu >= 0.48).astype(np.uint8)
    dist = cv2.distanceTransform(1 - fb, cv2.DIST_L2, 5)
    oa = np.clip((5.0 + 0.8 - dist)/1.4, 0.0, 1.0)
    sa = cv2.warpAffine(np.clip((5.0 + 5.0 - dist)/5.5, 0.0, 1.0)*0.28, np.float32([[1,0,0],[0,1,2]]), (w2,h2), borderValue=0)
    ta = np.maximum(np.maximum(oa, sa), fa)
    med_up = np.clip(cv2.resize(med7.astype(np.float32), (w2, h2), interpolation=cv2.INTER_CUBIC) * 1.08, 0, 255)
    rgb2 = med_up * fa[:,:,None] + 6.0 * (1.0 - fa[:,:,None]) * oa[:,:,None]
    w15, h15 = int(round(w*1.5)), int(round(h*1.5))
    premul15 = cv2.resize(rgb2 * ta[:,:,None], (w15, h15), interpolation=cv2.INTER_AREA)
    a15 = np.clip(cv2.resize(ta, (w15, h15), interpolation=cv2.INTER_AREA), 0.0, 1.0)
    rgb15 = np.where(a15[:,:,None] > 1e-3, premul15 / np.maximum(a15[:,:,None], 1e-3), 0.0)
    bgra7 = np.zeros((h15, w15, 4), dtype=np.uint8)
    bgra7[:,:,:3] = np.clip(rgb15, 0, 255).astype(np.uint8)
    bgra7[:,:,3]  = np.clip(a15*255.0, 0, 255).astype(np.uint8)
    full7 = np.zeros((H, W, 4), dtype=np.uint8)
    Y0, X0 = int(round(555*1.5)), int(round(245*1.5))
    full7[Y0:Y0+h15, X0:X0+w15] = bgra7
    cv2.imwrite(f"{ASSET_DIR}/shot_07_1080.png", full7)

    # --- Fix Shot 2 ("غير أقدارنا إلى أجملها"): erase the tulip petal triangle above the hamza of أ ---
    # In 1080p, shot_02 text lives around y=890..1060; the tulip petal sticks UP above the hamza of أ
    # Let's locate the highest pixels in Shot 2 (the petal sticks above y=898 on the right half x in 650..760)
    s2 = cv2.imread(f"{ASSET_DIR}/shot_02_1080.png", cv2.IMREAD_UNCHANGED)
    # Find the exact top y of the hamza vs petal:
    # Other alifs in S2 (إلى, أجملها, أقدارنا) have their hamza/top around y=905..915.
    # Let's check exact y-range of all letters in S2!
    ys_left, _ = np.where(s2[:, :600, 3] > 128)
    y_top_normal = int(np.min(ys_left)) if len(ys_left) else 905
    # Erase any petal protrusion strictly above (y_top_normal - 6) in x in [620..820]
    cut_y = max(0, y_top_normal - 6)
    s2[:cut_y, 620:820, :] = 0
    cv2.imwrite(f"{ASSET_DIR}/shot_02_1080.png", s2)
    print(f"Fixed S2 (cut_y={cut_y}, y_top_normal={y_top_normal}) & S7 (strict lime-gold HSV)")

    # Save quick verification strip of fixed S2 & S7 on dark background
    c2 = s2[840:1090, 120:960]
    a2 = c2[:,:,3:4].astype(np.float32)/255.0
    d2 = (c2[:,:,:3].astype(np.float32)*a2 + 26.0*(1.0-a2)).astype(np.uint8)
    c7 = full7[820:1090, 340:740]
    a7 = c7[:,:,3:4].astype(np.float32)/255.0
    d7 = (c7[:,:,:3].astype(np.float32)*a7 + 26.0*(1.0-a7)).astype(np.uint8)
    d7_pad = cv2.resize(d7, (int(d7.shape[1]*250/d7.shape[0]), 250))
    d2_rs  = cv2.resize(d2, (int(d2.shape[1]*250/d2.shape[0]), 250))
    cv2.imwrite("work/dua_saturday/s2_s7_fixed_proof.png", np.hstack([d2_rs, d7_pad]))
    cap.release()

fix_shot2_and_shot7()

# ---------------------------------------------------------
# 2. BUILD 2x SUPERSAMPLED @elkosif HANDLE LAYER (1080x1920)
# ---------------------------------------------------------
def build_handle_layer(text="@elkosif"):
    # Render at 2x (2160x3840) then downscale to 1080x1920 for razor-sharp match to @douaa.quraan
    img2 = Image.new("RGBA", (W*2, H*2), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img2)
    font_path = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
    if not os.path.exists(font_path):
        font_path = "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"
    fnt = ImageFont.truetype(font_path, 54)  # 27px at 1080p (~18px at 720p, exact match!)
    tracking = 13  # +6.5px letter-spacing at 1080p (+4.3px at 720p, exact match!)

    # Measure total width
    chars = list(text)
    widths = [draw.textbbox((0, 0), ch, font=fnt)[2] - draw.textbbox((0, 0), ch, font=fnt)[0] for ch in chars]
    total_w = sum(widths) + tracking * (len(chars) - 1)
    x = (W*2 - total_w) // 2
    y = int(1140 * 2)  # exact y matching @douaa.quraan right above ECG heart!

    # Soft drop shadow
    sh = Image.new("RGBA", (W*2, H*2), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sh)
    cx = x
    for ch, cw in zip(chars, widths):
        sd.text((cx, y + 4), ch, font=fnt, fill=(0, 0, 0, 160), stroke_width=5, stroke_fill=(0, 0, 0, 160))
        cx += cw + tracking
    sh = sh.filter(ImageFilter.GaussianBlur(radius=5))

    # Crisp white fill + thin dark outline
    fg = Image.new("RGBA", (W*2, H*2), (0, 0, 0, 0))
    fd = ImageDraw.Draw(fg)
    cx = x
    for ch, cw in zip(chars, widths):
        fd.text((cx, y), ch, font=fnt, fill=(255, 255, 255, 255), stroke_width=4, stroke_fill=(12, 12, 12, 255))
        cx += cw + tracking

    comp = Image.alpha_composite(sh, fg)
    comp_1080 = comp.resize((W, H), Image.Resampling.LANCZOS)
    arr = np.array(comp_1080)  # RGBA
    bgra = cv2.cvtColor(arr, cv2.COLOR_RGBA2BGRA)
    return bgra

handle_bgra = build_handle_layer("@elkosif")
hud_bgra = cv2.imread(f"{ASSET_DIR}/hud_1080.png", cv2.IMREAD_UNCHANGED)

# Pre-merge static HUD + @elkosif into one single 1080x1920 BGRA overlay (fast!)
def alpha_over_bgra(dst_bgra, src_bgra):
    sa = src_bgra[:,:,3:4].astype(np.float32) / 255.0
    da = dst_bgra[:,:,3:4].astype(np.float32) / 255.0
    out_a = sa + da * (1.0 - sa)
    out_rgb = (src_bgra[:,:,:3].astype(np.float32)*sa + dst_bgra[:,:,:3].astype(np.float32)*da*(1.0 - sa)) / np.maximum(out_a, 1e-6)
    res = np.zeros_like(dst_bgra)
    res[:,:,:3] = np.clip(out_rgb, 0, 255).astype(np.uint8)
    res[:,:,3:4] = np.clip(out_a*255.0, 0, 255).astype(np.uint8)
    return res

static_hud = alpha_over_bgra(hud_bgra, handle_bgra)
static_hud_rgb = static_hud[:,:,:3].astype(np.float32)
static_hud_a   = static_hud[:,:,3:4].astype(np.float32) / 255.0

# ---------------------------------------------------------
# 3. LOAD ALL 12 SHOT TEXT LAYERS + METADATA
# ---------------------------------------------------------
with open(f"{ASSET_DIR}/shots_meta.json") as f:
    meta_list = json.load(f)
meta_by_id = {m["shot"]: m for m in meta_list}

CLIPS = [
    {"id": 1,  "clip": "downloads/sat_0366_5.mp4", "trim": 1.0,  "f0": 0,   "f1": 59},
    {"id": 2,  "clip": "downloads/sat_0169_7.mp4", "trim": 2.0,  "f0": 59,  "f1": 143},
    {"id": 3,  "clip": "downloads/sat_0376_5.mp4", "trim": 2.0,  "f0": 143, "f1": 249},
    {"id": 4,  "clip": "downloads/sat_0356_4.mp4", "trim": 1.5,  "f0": 249, "f1": 337},
    {"id": 5,  "clip": "downloads/sat_0366_0.mp4", "trim": 2.0,  "f0": 337, "f1": 395},
    {"id": 6,  "clip": "downloads/sat_0065_7.mp4", "trim": 8.0,  "f0": 395, "f1": 475},
    {"id": 7,  "clip": "downloads/sat_0178_4.mp4", "trim": 1.5,  "f0": 475, "f1": 528},
    {"id": 8,  "clip": "downloads/sat_0376_7.mp4", "trim": 4.0,  "f0": 528, "f1": 614},
    {"id": 9,  "clip": "downloads/sat_0366_9.mp4", "trim": 1.5,  "f0": 614, "f1": 707},
    {"id": 10, "clip": "downloads/sat_0065_7.mp4", "trim": 4.2,  "f0": 707, "f1": 769},
    {"id": 11, "clip": "downloads/sat_0356_4.mp4", "trim": 7.5,  "f0": 769, "f1": 836},
    {"id": 12, "clip": "downloads/sat_0169_7.mp4", "trim": 13.5, "f0": 836, "f1": 881},
]

# Pre-crop each shot's tight non-empty text bounding box so per-frame scaling is 10x faster!
shot_layers = {}
for c in CLIPS:
    sid = c["id"]
    img = cv2.imread(f"{ASSET_DIR}/shot_{sid:02d}_1080.png", cv2.IMREAD_UNCHANGED)
    ys, xs = np.where(img[:,:,3] > 2)
    y0, y1 = max(0, int(np.min(ys)) - 6), min(H, int(np.max(ys)) + 7)
    x0, x1 = max(0, int(np.min(xs)) - 6), min(W, int(np.max(xs)) + 7)
    shot_layers[sid] = {
        "crop": img[y0:y1, x0:x1],
        "x0": x0, "y0": y0, "x1": x1, "y1": y1,
        "cx": (x0 + x1) * 0.5, "cy": (y0 + y1) * 0.5,
    }

def cover_crop_1080(frame, zoom=1.0):
    fh, fw = frame.shape[:2]
    scale = max(W / fw, H / fh) * zoom
    nw, nh = int(round(fw * scale)), int(round(fh * scale))
    rs = cv2.resize(frame, (nw, nh), interpolation=cv2.INTER_LINEAR)
    x0 = (nw - W) // 2
    y0 = (nh - H) // 2
    return rs[y0:y0+H, x0:x0+W]

def read_clip_frames(path, trim_sec, count, extra_tail=6):
    cap = cv2.VideoCapture(path)
    cfps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    cn = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    start_f = int(trim_sec * cfps)
    if start_f >= cn - 10:
        start_f = 0
    cap.set(cv2.CAP_PROP_POS_FRAMES, start_f)
    raw = []
    need = count + extra_tail
    while len(raw) < need:
        ret, fr = cap.read()
        if not ret:
            cap.set(cv2.CAP_PROP_POS_FRAMES, start_f)
            ret, fr = cap.read()
            if not ret:
                break
        raw.append(fr)
    cap.release()
    # Resample smoothly if clip fps != 30
    out = []
    for i in range(need):
        idx = min(len(raw) - 1, int(round(i * (cfps / FPS))))
        t = i / max(1, count - 1)
        z = 1.00 + 0.04 * min(1.0, t)
        out.append(cover_crop_1080(raw[idx], zoom=z))
    del raw
    return out

def composite_scaled_text(bg_bgr, layer_info, scale, alpha):
    if alpha <= 0.005:
        return bg_bgr
    crop = layer_info["crop"]
    ch, cw = crop.shape[:2]
    if abs(scale - 1.0) < 0.002:
        x0, y0 = layer_info["x0"], layer_info["y0"]
        x1, y1 = layer_info["x1"], layer_info["y1"]
        sc_crop = crop
    else:
        nw = max(4, int(round(cw * scale)))
        nh = max(4, int(round(ch * scale)))
        # Premultiplied resize for artifact-free edges
        ca = crop[:,:,3:4].astype(np.float32) / 255.0
        pm = cv2.resize(crop[:,:,:3].astype(np.float32) * ca, (nw, nh), interpolation=cv2.INTER_LINEAR)
        na = np.clip(cv2.resize(ca[:,:,0], (nw, nh), interpolation=cv2.INTER_LINEAR), 0.0, 1.0)
        nrgb = np.where(na[:,:,None] > 1e-3, pm / np.maximum(na[:,:,None], 1e-3), 0.0)
        sc_crop = np.zeros((nh, nw, 4), dtype=np.uint8)
        sc_crop[:,:,:3] = np.clip(nrgb, 0, 255).astype(np.uint8)
        sc_crop[:,:,3]  = np.clip(na * 255.0, 0, 255).astype(np.uint8)
        x0 = int(round(layer_info["cx"] - nw * 0.5))
        y0 = int(round(layer_info["cy"] - nh * 0.5))
        x1 = x0 + nw
        y1 = y0 + nh

    # Clip to canvas
    dx0, dy0 = max(0, x0), max(0, y0)
    dx1, dy1 = min(W, x1), min(H, y1)
    if dx1 <= dx0 or dy1 <= dy0:
        return bg_bgr
    sx0, sy0 = dx0 - x0, dy0 - y0
    sx1, sy1 = sx0 + (dx1 - dx0), sy0 + (dy1 - dy0)

    sub = sc_crop[sy0:sy1, sx0:sx1]
    a = (sub[:,:,3:4].astype(np.float32) / 255.0) * alpha
    roi = bg_bgr[dy0:dy1, dx0:dx1].astype(np.float32)
    bg_bgr[dy0:dy1, dx0:dx1] = np.clip(sub[:,:,:3].astype(np.float32) * a + roi * (1.0 - a), 0, 255).astype(np.uint8)
    return bg_bgr

def ease_out_cubic(t):
    t = max(0.0, min(1.0, t))
    return 1.0 - (1.0 - t) ** 3

def ease_in_cubic(t):
    t = max(0.0, min(1.0, t))
    return t ** 3

# ---------------------------------------------------------
# 4. STREAM-RENDER ALL 881 FRAMES INTO FFMPEG (H.264 CRF 16 + UNTOUCHED AUDIO)
# ---------------------------------------------------------
ffmpeg_cmd = [
    "ffmpeg", "-y",
    "-f", "rawvideo", "-vcodec", "rawvideo",
    "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS),
    "-i", "-",
    "-i", SRC_AUDIO,
    "-map", "0:v:0", "-map", "1:a:0",
    "-c:v", "libx264", "-preset", "medium", "-crf", "16",
    "-pix_fmt", "yuv420p", "-movflags", "+faststart",
    "-c:a", "copy", "-shortest",
    OUT_MP4
]
proc = subprocess.Popen(ffmpeg_cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)

XFER = 6  # smooth 6-frame cross-dissolve between clips
prev_tail = None

for idx, c in enumerate(CLIPS):
    sid = c["id"]
    f0, f1 = c["f0"], c["f1"]
    dur = f1 - f0
    frames = read_clip_frames(c["clip"], c["trim"], dur, extra_tail=XFER)

    for lf in range(dur):
        gf = f0 + lf
        bg = frames[lf].copy()

        # Cross-dissolve from previous clip's tail
        if prev_tail is not None and lf < XFER:
            w_new = (lf + 1) / float(XFER + 1)
            bg = cv2.addWeighted(bg, w_new, prev_tail[lf], 1.0 - w_new, 0.0)

        # Gentle darkening vignette (~6%) for crisp white text pop while keeping footage bright
        bg_f = bg.astype(np.float32) * 0.94

        # Shot 1 fade-in from pure black (f=0..14), matching original!
        if gf < 14:
            fade_in_bg = ease_out_cubic(gf / 14.0)
            bg_f *= fade_in_bg
            hud_mult = ease_out_cubic(gf / 12.0)
        else:
            hud_mult = 1.0

        # Composite Static HUD + @elkosif
        ha = static_hud_a * hud_mult
        comp = np.clip(static_hud_rgb * ha + bg_f * (1.0 - ha), 0, 255).astype(np.uint8)

        # Exact CapCut Zoom-In / Hold / Zoom-Out + Fade curve for Shot Text!
        in_len  = 13 if dur >= 50 else 10
        out_len = 11 if dur >= 50 else 8
        if lf < in_len:
            p = ease_out_cubic(lf / float(in_len))
            scale = 0.74 + 0.26 * p
            alpha = p
        elif lf >= dur - out_len and sid < 12:
            p = ease_in_cubic((lf - (dur - out_len)) / float(out_len))
            scale = 1.00 - 0.26 * p
            alpha = 1.0 - p
        else:
            scale = 1.00
            alpha = 1.00

        comp = composite_scaled_text(comp, shot_layers[sid], scale, alpha)
        proc.stdin.write(comp.tobytes())

    prev_tail = frames[dur:dur+XFER]
    del frames
    gc.collect()
    print(f"Rendered Shot {sid:02d}/12 (frames {f0}..{f1-1}) elapsed={time.time()-t0:.1f}s")

proc.stdin.close()
stderr_out = proc.stderr.read().decode("utf-8", errors="ignore")
rc = proc.wait()
print(f"RENDER_DONE rc={rc} total_time={time.time()-t0:.1f}s")
if rc != 0:
    print(stderr_out[-1500:])
    raise SystemExit(rc)

# ---------------------------------------------------------
# 5. FFPROBE + 6-SHOT SIDE-BY-SIDE QA SHEET (ORIG vs NEW)
# ---------------------------------------------------------
probe = subprocess.check_output([
    "ffprobe", "-v", "error", "-show_entries",
    "format=duration,size:stream=codec_name,width,height,nb_frames,r_frame_rate",
    "-of", "json", OUT_MP4
]).decode()
print("FFPROBE:", probe)

cap_o = cv2.VideoCapture(SRC_VIDEO)
cap_n = cv2.VideoCapture(OUT_MP4)
qa_frames = [28, 100, 195, 499, 660, 856]  # Shots 1, 2, 3, 7, 9, 12
pairs = []
for fn in qa_frames:
    cap_o.set(cv2.CAP_PROP_POS_FRAMES, fn)
    cap_n.set(cv2.CAP_PROP_POS_FRAMES, fn)
    _, fo = cap_o.read()
    _, fn_img = cap_n.read()
    fo_rs = cv2.resize(fo, (360, 640))
    fn_rs = cv2.resize(fn_img, (360, 640))
    cv2.putText(fo_rs, f"ORIG f={fn}", (10, 32), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0,255,0), 2)
    cv2.putText(fn_rs, f"NEW 1:1 f={fn}", (10, 32), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0,255,255), 2)
    pairs.append(np.hstack([fo_rs, fn_rs]))
cap_o.release(); cap_n.release()

# 3x2 grid (2 pairs per row x 3 rows)
grid = np.vstack([
    np.hstack([pairs[0], pairs[1]]),
    np.hstack([pairs[2], pairs[3]]),
    np.hstack([pairs[4], pairs[5]]),
])
cv2.imwrite("work/dua_saturday/qa_perfect_1to1_sbs.png", grid)
print("Saved work/dua_saturday/qa_perfect_1to1_sbs.png")
