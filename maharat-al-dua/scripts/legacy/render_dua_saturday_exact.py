import os, sys, gc, math, time, subprocess
import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H = 1080, 1920
FPS = 30
TOTAL_FRAMES = 881
SRC_VID = "/working_dir/c_6e76e9b2fc67bd32/user_uploaded_files/ttl=63d/user_uploaded/E8AFA6B9-7E9C-44E0-BA07-76362F5B7621_PhotosSafe_دعاء يوم السبت 5⧸12⧸2026🌺🌸🌹🌷 #ادعية #دعاء_يوم_السبت #ادعية_اسلامية_ [7715396259795881237].mp4"
SRC_AUDIO = "/working_dir/c_6e76e9b2fc67bd32/work/dua_saturday/src_audio.m4a"
OUT_MP4 = "/working_dir/c_6e76e9b2fc67bd32/artifacts/file_generation/ttl=63d/output/dua_saturday_5_12_2026_exact_1to1_elkosif_1080p.mp4"
os.makedirs(os.path.dirname(OUT_MP4), exist_ok=True)

# Pick clean modern Arabic font matching source body lines
CAND_FONTS = [
    "/usr/share/fonts/truetype/noto/NotoNaskhArabic-Bold.ttf",
    "/usr/share/fonts/truetype/noto/NotoSansArabic-Bold.ttf",
    "/working_dir/c_6e76e9b2fc67bd32/downloads/Al-Awwal-Bold.ttf",
]
FONT_BODY = next((p for p in CAND_FONTS if os.path.exists(p)), "/working_dir/c_6e76e9b2fc67bd32/downloads/Al-Awwal-Bold.ttf")
print("Using FONT_BODY:", FONT_BODY)

SHOTS = [
    {"clip": "downloads/sat_0366_5.mp4", "trim": 1.0,  "f0": 0,   "f1": 59,  "extract": True,  "gold": False},
    {"clip": "downloads/sat_0169_7.mp4", "trim": 2.0,  "f0": 59,  "f1": 143, "lines": ["غير أقدارنا إلى أجملها"],           "target_w": 740},
    {"clip": "downloads/sat_0376_5.mp4", "trim": 2.0,  "f0": 143, "f1": 249, "lines": ["وأكتب لنا من الخير ما يدهش", "قلوبنا"], "target_w": 870},
    {"clip": "downloads/sat_0356_4.mp4", "trim": 1.5,  "f0": 249, "f1": 337, "lines": ["ومن الرزق ما يغنينا"],             "target_w": 660},
    {"clip": "downloads/sat_0366_0.mp4", "trim": 2.0,  "f0": 337, "f1": 395, "lines": ["و من السعادة . . ."],               "target_w": 560},
    {"clip": "downloads/sat_0065_7.mp4", "trim": 8.0,  "f0": 395, "f1": 475, "lines": ["ما ينسينا كل حزن مضى"],             "target_w": 760},
    {"clip": "downloads/sat_0178_4.mp4", "trim": 1.5,  "f0": 475, "f1": 528, "extract": True,  "gold": True},
    {"clip": "downloads/sat_0376_7.mp4", "trim": 4.0,  "f0": 528, "f1": 614, "lines": ["لا تجعل شمس هذا اليوم", "تغيب"],    "target_w": 790},
    {"clip": "downloads/sat_0366_9.mp4", "trim": 1.5,  "f0": 614, "f1": 707, "lines": ["إلا وقد غفرت ذنوبنا"],              "target_w": 660},
    {"clip": "downloads/sat_0065_7.mp4", "trim": 4.2,  "f0": 707, "f1": 769, "lines": ["ويسرت أمورنا"],                     "target_w": 470},
    {"clip": "downloads/sat_0356_4.mp4", "trim": 7.5,  "f0": 769, "f1": 836, "lines": ["وفرجت همومنا"],                     "target_w": 490},
    {"clip": "downloads/sat_0169_7.mp4", "trim": 13.5, "f0": 836, "f1": 881, "lines": ["يارب العالمين"],                    "target_w": 470},
]

hud_im = Image.open("work/dua_saturday/hud_extracted.png").convert("RGBA")

def extract_callig_layer(f0, f1, is_gold=False):
    fs = np.linspace(f0 + 10, max(f0 + 11, f1 - 10), 7)
    imgs = []
    for fi in fs:
        raw = subprocess.check_output([
            "ffmpeg", "-ss", f"{fi/30.0:.3f}", "-i", SRC_VID, "-vframes", "1",
            "-vf", f"scale={W}:{H}:flags=lanczos", "-f", "rawvideo", "-pix_fmt", "rgb24", "pipe:1"
        ], stderr=subprocess.DEVNULL)
        imgs.append(np.frombuffer(raw, dtype=np.uint8).reshape(H, W, 3).astype(np.float32))
    med = np.median(np.stack(imgs, axis=0), axis=0).astype(np.uint8)
    y0, y1 = int(H * 0.385), int(H * 0.580)
    band = med[y0:y1, :, :]
    hsv = cv2.cvtColor(band, cv2.COLOR_RGB2HSV)
    gray = cv2.cvtColor(band, cv2.COLOR_RGB2GRAY)
    dark = (gray < 75).astype(np.uint8)
    near_dark = cv2.dilate(dark, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9)))
    if is_gold:
        core = ((hsv[:, :, 0] >= 18) & (hsv[:, :, 0] <= 48) & (hsv[:, :, 1] > 80) & (hsv[:, :, 2] > 120) & (near_dark > 0)).astype(np.uint8)
    else:
        core = ((gray > 195) & (hsv[:, :, 1] < 48) & (near_dark > 0)).astype(np.uint8)
    num, labels, stats, _ = cv2.connectedComponentsWithStats(core, connectivity=8)
    clean_core = np.zeros_like(core)
    for idx in range(1, num):
        x, y, bw, bh, area = stats[idx]
        if area < 20 or bw > 420 or bh > 280:
            continue
        comp = (labels == idx).astype(np.uint8)
        border = cv2.dilate(comp, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))) - comp
        if (border & dark).sum() / max(1, border.sum()) > 0.28:
            clean_core[labels == idx] = 1
    outline_mask = cv2.dilate(clean_core, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9)))
    core_a = cv2.GaussianBlur((clean_core * 255).astype(np.float32), (3, 3), 0.7) / 255.0
    out_a = cv2.GaussianBlur((outline_mask * 255).astype(np.float32), (3, 3), 0.8) / 255.0
    fill_col = np.array([216, 198, 68], dtype=np.float32) if is_gold else np.array([255, 255, 255], dtype=np.float32)
    out_col = np.array([14, 12, 10], dtype=np.float32)
    band_rgba = np.zeros((y1 - y0, W, 4), dtype=np.uint8)
    rgb = out_col[None, None, :] * (1.0 - core_a[:, :, None]) + fill_col[None, None, :] * core_a[:, :, None]
    band_rgba[:, :, :3] = np.clip(rgb, 0, 255).astype(np.uint8)
    band_rgba[:, :, 3] = np.clip(out_a * 255.0, 0, 255).astype(np.uint8)
    full = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    full.paste(Image.fromarray(band_rgba, mode="RGBA"), (0, y0))
    return full

def build_calibrated_body_layer(lines, target_w):
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sh_im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    sd = ImageDraw.Draw(sh_im)
    # Calibrate font size so the widest line hits target_w exactly (1:1 with source!)
    probe_f = ImageFont.truetype(FONT_BODY, 100)
    max_pw = max(d.textbbox((0, 0), t, font=probe_f, direction="rtl", language="ar")[2] -
                 d.textbbox((0, 0), t, font=probe_f, direction="rtl", language="ar")[0] for t in lines)
    sz = int(round(100 * target_w / max(1, max_pw)))
    sz = max(72, min(104, sz))
    font = ImageFont.truetype(FONT_BODY, sz)
    base_y = int(H * (0.495 if len(lines) == 1 else 0.458))
    for i, text in enumerate(lines):
        b = d.textbbox((0, 0), text, font=font, direction="rtl", language="ar")
        tw, th = b[2] - b[0], b[3] - b[1]
        tx = (W - tw) // 2 - b[0]
        ty = base_y + i * int(sz * 1.25) - th // 2 - b[1]
        for ox, oy in [(0, 4), (-2, 3), (2, 3), (0, 7)]:
            sd.text((tx + ox, ty + oy), text, font=font, fill=(0, 0, 0, 195), direction="rtl", language="ar")
        d.text((tx, ty), text, font=font, fill=(255, 255, 255, 255),
               stroke_width=4, stroke_fill=(14, 12, 10, 248), direction="rtl", language="ar")
    sh_im = sh_im.filter(ImageFilter.GaussianBlur(5))
    return Image.alpha_composite(sh_im, img)

line_layers = []
for sh in SHOTS:
    if sh.get("extract"):
        line_layers.append(extract_callig_layer(sh["f0"], sh["f1"], sh.get("gold", False)))
    else:
        line_layers.append(build_calibrated_body_layer(sh["lines"], sh["target_w"]))

def decode_clip_frames(path, start_s, count):
    cmd = [
        "ffmpeg", "-ss", f"{start_s:.3f}", "-i", path,
        "-frames:v", str(count),
        "-vf", f"fps={FPS},scale={W}:{H}:flags=lanczos:force_original_aspect_ratio=increase,crop={W}:{H}",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "pipe:1"
    ]
    raw = subprocess.check_output(cmd, stderr=subprocess.DEVNULL)
    fb = W * H * 3
    n = len(raw) // fb
    arr = np.frombuffer(raw[:n * fb], dtype=np.uint8).reshape(n, H, W, 3)
    if n < count:
        arr = np.concatenate([arr, np.repeat(arr[-1:], count - n, axis=0)], axis=0)
    return arr

def zoom_frame(arr, scale):
    if abs(scale - 1.0) < 1e-4:
        return Image.fromarray(arr)
    cw, ch = int(round(W / scale)), int(round(H / scale))
    x0, y0 = (W - cw) // 2, (H - ch) // 2
    return Image.fromarray(arr[y0:y0+ch, x0:x0+cw]).resize((W, H), Image.Resampling.LANCZOS)

t0 = time.time()
cmd = [
    "ffmpeg", "-y",
    "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
    "-i", "pipe:0",
    "-i", SRC_AUDIO,
    "-map", "0:v:0", "-map", "1:a:0",
    "-c:v", "libx264", "-preset", "slow", "-crf", "16", "-pix_fmt", "yuv420p",
    "-c:a", "copy",
    "-movflags", "+faststart",
    "-frames:v", str(TOTAL_FRAMES),
    OUT_MP4
]
proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)

qa_idxs = [30, 200, 500, 660]
out_qa = {}

for si, sh in enumerate(SHOTS):
    sdur = sh["f1"] - sh["f0"]
    cur_arr = decode_clip_frames(sh["clip"], sh["trim"], sdur)
    nxt_first = decode_clip_frames(SHOTS[si + 1]["clip"], SHOTS[si + 1]["trim"], 1)[0] if si + 1 < len(SHOTS) else None

    for lf in range(sdur):
        f = sh["f0"] + lf
        rem = sdur - lf
        z = 1.00 + 0.03 * (lf / max(1, sdur))
        base_pil = zoom_frame(cur_arr[lf], z)

        if rem <= 7 and nxt_first is not None:
            u = (7 - rem) / 7.0
            e = u * u * (3.0 - 2.0 * u)
            fa = zoom_frame(cur_arr[lf], z + 0.06 * e).filter(ImageFilter.GaussianBlur(radius=4.0 * math.sin(e * math.pi)))
            fb = zoom_frame(nxt_first, 1.06 - 0.06 * e).filter(ImageFilter.GaussianBlur(radius=4.0 * math.sin(e * math.pi)))
            base_pil = Image.blend(fa, fb, e)

        comp = base_pil.convert("RGBA")
        comp = Image.alpha_composite(comp, hud_im)

        fade_in = min(1.0, (lf + 1) / 8.0)
        fade_out = min(1.0, rem / 6.0) if si < len(SHOTS) - 1 else 1.0
        a_mul = fade_in * fade_out
        ll = line_layers[si]
        if a_mul < 0.999:
            ll = ll.copy()
            ll.putalpha(ll.split()[3].point(lambda p: int(p * a_mul)))
        comp.alpha_composite(ll)

        rgb = comp.convert("RGB")
        proc.stdin.write(rgb.tobytes())
        if f in qa_idxs:
            out_qa[f] = rgb.copy()

    del cur_arr
    gc.collect()

proc.stdin.close()
stderr = proc.stderr.read().decode("utf-8", errors="ignore")
rc = proc.wait()
print(f"RENDER_DONE rc={rc} elapsed={time.time()-t0:.1f}s")
if rc != 0:
    print(stderr[-1200:])
    sys.exit(rc)

tw, th = 270, 480
sbs = Image.new("RGB", (tw * 4, th * 2), (10, 10, 10))
for i, fi in enumerate(qa_idxs):
    t = fi / FPS
    raw_src = subprocess.check_output([
        "ffmpeg", "-ss", f"{t:.3f}", "-i", SRC_VID, "-vframes", "1",
        "-vf", f"scale={tw}:{th}", "-f", "rawvideo", "-pix_fmt", "rgb24", "pipe:1"
    ], stderr=subprocess.DEVNULL)
    im_s = Image.frombytes("RGB", (tw, th), raw_src)
    im_o = out_qa[fi].resize((tw, th), Image.Resampling.LANCZOS)
    col = (i % 2) * 2
    row = i // 2
    sbs.paste(im_s, (col * tw, row * th))
    sbs.paste(im_o, ((col + 1) * tw, row * th))
sbs.save("work/dua_saturday/qa_exact_1to1_sbs.png")
print("QA_EXACT_1TO1_SAVED")
