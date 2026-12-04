import cv2, numpy as np, os

src_path = "user_uploaded_files/ttl=63d/user_uploaded/E8AFA6B9-7E9C-44E0-BA07-76362F5B7621_PhotosSafe_دعاء يوم السبت 5⧸12⧸2026🌺🌸🌹🌷 #ادعية #دعاء_يوم_السبت #ادعية_اسلامية_ [7715396259795881237].mp4"
out_dir = "work/dua_saturday/extracted_v2_1080"
os.makedirs(out_dir, exist_ok=True)

cap = cv2.VideoCapture(src_path)
W, H = 720, 1280
W1080, H1080 = 1080, 1920
N = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))

# ---------------------------------------------------------
# 1. ULTRA-CLEAN 1080p STATIC HUD (Zero washout on black OR white!)
# ---------------------------------------------------------
sample_idxs = np.linspace(20, N - 20, 72, dtype=int)
hud_top_list, ecg_list = [], []
for idx in sample_idxs:
    cap.set(cv2.CAP_PROP_POS_FRAMES, int(idx))
    ret, fr = cap.read()
    if ret:
        hud_top_list.append(fr[180:530, :])
        ecg_list.append(fr[800:980, 120:600])

def extract_hud_solid(stack, thresh_iqr=20.0):
    arr = np.stack(stack, axis=0).astype(np.float32)
    med = np.median(arr, axis=0)
    p15 = np.percentile(arr, 15, axis=0)
    p85 = np.percentile(arr, 85, axis=0)
    spread = np.max(p85 - p15, axis=2)

    core = (spread < thresh_iqr).astype(np.uint8)
    # Close tiny 1px interior pinholes inside white letters (السَّبْت, 5.12.2026)
    core_closed = cv2.morphologyEx(core, cv2.MORPH_CLOSE, np.ones((3,3), np.uint8))
    # Keep only real components >= 12 px
    nl, lbl, st, _ = cv2.connectedComponentsWithStats(core_closed, connectivity=8)
    clean = np.zeros_like(core)
    for i in range(1, nl):
        if st[i, cv2.CC_STAT_AREA] >= 12:
            clean[lbl == i] = 1

    # 1px outer AA band
    dil1 = cv2.dilate(clean, np.ones((3,3), np.uint8), iterations=1)
    edge = (dil1 - clean).astype(bool)
    alpha = np.zeros(spread.shape, dtype=np.float32)
    alpha[clean == 1] = 1.0
    alpha[edge] = np.clip((52.0 - spread[edge]) / 32.0, 0.0, 1.0)

    bgra = np.zeros((med.shape[0], med.shape[1], 4), dtype=np.uint8)
    bgra[:, :, :3] = np.clip(med, 0, 255).astype(np.uint8)
    bgra[:, :, 3] = np.clip(alpha * 255.0, 0, 255).astype(np.uint8)
    return bgra

hud_top = extract_hud_solid(hud_top_list, 22.0)
ecg = extract_hud_solid(ecg_list, 22.0)
hud_720 = np.zeros((H, W, 4), dtype=np.uint8)
hud_720[180:530, :] = hud_top
hud_720[800:980, 120:600] = ecg

# Upscale HUD to 1080x1920 with premultiplied Lanczos so zero edge artifacts
def upscale_bgra_lanczos(bgra, tw, th):
    a = bgra[:, :, 3:4].astype(np.float32) / 255.0
    premul = bgra[:, :, :3].astype(np.float32) * a
    premul_up = cv2.resize(premul, (tw, th), interpolation=cv2.INTER_LANCZOS4)
    a_up = cv2.resize(a[:, :, 0], (tw, th), interpolation=cv2.INTER_LANCZOS4)
    a_up = np.clip(a_up, 0.0, 1.0)
    rgb_up = np.where(a_up[:, :, None] > 1e-3, premul_up / np.maximum(a_up[:, :, None], 1e-3), 0.0)
    out = np.zeros((th, tw, 4), dtype=np.uint8)
    out[:, :, :3] = np.clip(rgb_up, 0, 255).astype(np.uint8)
    out[:, :, 3] = np.clip(a_up * 255.0, 0, 255).astype(np.uint8)
    return out

hud_1080 = upscale_bgra_lanczos(hud_720, W1080, H1080)
cv2.imwrite(f"{out_dir}/hud_1080.png", hud_1080)

# ---------------------------------------------------------
# 2. ALL 12 SHOTS: 2x SUPERSAMPLED VECTOR-CLEAN EXTRACTION
# ---------------------------------------------------------
# (shot_id, start_f, end_f, plateau_s, plateau_e, y0, y1, x0, x1, mode, outline_px_1440)
SHOTS = [
    (1,  0,   59,  20,  42, 520, 745,  30, 690, "white", 4.5),
    (2,  59,  139, 82,  118, 540, 735,  30, 690, "white", 3.6),
    (3,  139, 249, 175, 215, 535, 745,  15, 705, "white", 3.6),
    (4,  249, 328, 272, 306, 540, 735,  30, 690, "white", 3.6),
    (5,  328, 395, 350, 376, 540, 735,  60, 660, "white", 3.6),
    (6,  395, 472, 418, 452, 540, 720,  30, 690, "white", 3.6),
    (7,  472, 526, 490, 510, 555, 725, 245, 475, "gold",  5.0),
    (8,  526, 614, 550, 592, 535, 745,  30, 690, "white", 3.6),
    (9,  614, 699, 642, 678, 540, 735,  30, 690, "white", 3.6),
    (10, 699, 766, 720, 748, 540, 735,  60, 660, "white", 3.6),
    (11, 766, 831, 786, 814, 540, 735,  60, 660, "white", 3.6),
    (12, 831, 881, 848, 868, 540, 735,  60, 660, "white", 3.6),
]

def extract_supersampled_shot(frames_bgr, mode="white", outline_px_1440=3.6):
    arr = np.stack(frames_bgr, axis=0).astype(np.float32)
    med = np.median(arr, axis=0).astype(np.uint8)
    h, w = med.shape[:2]

    hsv = cv2.cvtColor(med, cv2.COLOR_BGR2HSV)
    H_ch, S_ch, V_ch = hsv[:,:,0], hsv[:,:,1], hsv[:,:,2]
    B, G, R = med[:,:,0].astype(np.int16), med[:,:,1].astype(np.int16), med[:,:,2].astype(np.int16)

    dark = (V_ch < 85).astype(np.uint8)
    if mode == "white":
        fill_cand = ((V_ch > 168) & (S_ch < 56) & (np.abs(R - G) < 35) & (np.abs(G - B) < 35)).astype(np.uint8)
        wall = cv2.dilate(dark, np.ones((3,3), np.uint8), iterations=1)
        ff = np.pad(wall, 2, mode='constant', constant_values=0).copy()
        mask_ff = np.zeros((ff.shape[0]+2, ff.shape[1]+2), np.uint8)
        cv2.floodFill(ff, mask_ff, (0, 0), 2)
        enclosed = (ff[2:-2, 2:-2] == 0).astype(np.uint8)
        true_fill = (fill_cand & enclosed).astype(np.uint8)

        # Recover any letter component with tiny 1px outline gap
        rem = (fill_cand & (1 - true_fill)).astype(np.uint8)
        nl, lbl, st, _ = cv2.connectedComponentsWithStats(rem, connectivity=8)
        dark_dil2 = cv2.dilate(dark, np.ones((5,5), np.uint8), iterations=1)
        for i in range(1, nl):
            area = st[i, cv2.CC_STAT_AREA]
            if 6 <= area <= 1800:
                comp = (lbl == i).astype(np.uint8)
                border = cv2.dilate(comp, np.ones((3,3), np.uint8), iterations=1) - comp
                bc = np.sum(border)
                if bc > 0 and (np.sum(border & dark_dil2) / float(bc)) >= 0.72:
                    true_fill[lbl == i] = 1
    else:
        # Gold "يارب": high saturation olive-yellow inside bounding box
        fill_cand = ((H_ch >= 20) & (H_ch <= 48) & (S_ch >= 75) & (V_ch >= 115)).astype(np.uint8)
        dark_dil3 = cv2.dilate(dark, np.ones((7,7), np.uint8), iterations=1)
        nl, lbl, st, _ = cv2.connectedComponentsWithStats(fill_cand, connectivity=8)
        true_fill = np.zeros_like(fill_cand)
        for i in range(1, nl):
            if st[i, cv2.CC_STAT_AREA] >= 12:
                comp = (lbl == i).astype(np.uint8)
                if np.sum(comp & dark_dil3) > 0:
                    true_fill[lbl == i] = 1

    # Remove tiny noise specks (< 6 px)
    nl, lbl, st, _ = cv2.connectedComponentsWithStats(true_fill, connectivity=8)
    clean_fill = np.zeros_like(true_fill)
    for i in range(1, nl):
        if st[i, cv2.CC_STAT_AREA] >= 6:
            clean_fill[lbl == i] = 1

    # --- 2x SUPERSAMPLED VECTOR-SMOOTH RECONSTRUCTION (at 1440p equivalent) ---
    w2, h2 = w * 2, h * 2
    # Smoothly upscale the binary fill mask using cubic + gentle blur -> subpixel anti-aliased glyph boundary!
    fill_up = cv2.resize(clean_fill.astype(np.float32), (w2, h2), interpolation=cv2.INTER_CUBIC)
    fill_up = cv2.GaussianBlur(fill_up, (3, 3), 0.7)
    # Crisp vector-like fill alpha (0..1)
    fill_a = np.clip((fill_up - 0.35) / 0.30, 0.0, 1.0)
    fill_bin = (fill_up >= 0.48).astype(np.uint8)

    # Uniform distance-transform crisp black outline around fill_bin!
    # Zero background specks can ever attach to the outline!
    dist_out = cv2.distanceTransform(1 - fill_bin, cv2.DIST_L2, 5)
    # Smooth AA on outer edge of outline
    out_r = outline_px_1440
    outline_a = np.clip((out_r + 0.8 - dist_out) / 1.4, 0.0, 1.0)

    # Subtle soft drop shadow (matching CapCut's soft shadow under black outline)
    shadow_a = np.clip((out_r + 5.0 - dist_out) / 5.5, 0.0, 1.0) * 0.28
    # Shift shadow slightly down by 2px at 1440p
    M_sh = np.float32([[1, 0, 0], [0, 1, 2]])
    shadow_a = cv2.warpAffine(shadow_a, M_sh, (w2, h2), borderValue=0)

    # Total alpha = union of outline_a and shadow_a (max)
    total_a = np.maximum(outline_a, shadow_a)
    total_a = np.maximum(total_a, fill_a)

    # Color at 2x: pure solid white (or gold) inside fill_a, pure black (#050505) on outline & shadow!
    if mode == "white":
        fill_rgb = np.full((h2, w2, 3), 255.0, dtype=np.float32)
    else:
        med_up = cv2.resize(med.astype(np.float32), (w2, h2), interpolation=cv2.INTER_CUBIC)
        # Boost slightly to match crisp original olive-gold
        fill_rgb = np.clip(med_up * 1.08, 0, 255)

    # Premultiplied composite of fill over black outline/shadow
    rgb2 = fill_rgb * fill_a[:, :, None] + 6.0 * (1.0 - fill_a[:, :, None]) * outline_a[:, :, None]

    # Pack to BGRA at 2x then downscale cleanly to 1.5x (1080p) via INTER_AREA!
    w15, h15 = int(round(w * 1.5)), int(round(h * 1.5))
    premul2 = rgb2 * total_a[:, :, None]
    premul15 = cv2.resize(premul2, (w15, h15), interpolation=cv2.INTER_AREA)
    a15 = cv2.resize(total_a, (w15, h15), interpolation=cv2.INTER_AREA)
    a15 = np.clip(a15, 0.0, 1.0)
    rgb15 = np.where(a15[:, :, None] > 1e-3, premul15 / np.maximum(a15[:, :, None], 1e-3), 0.0)

    bgra15 = np.zeros((h15, w15, 4), dtype=np.uint8)
    bgra15[:, :, :3] = np.clip(rgb15, 0, 255).astype(np.uint8)
    bgra15[:, :, 3] = np.clip(a15 * 255.0, 0, 255).astype(np.uint8)
    return bgra15, med

# Extract all 12 shots into 1080x1920 transparent PNGs + record bounding boxes (for exact zoom pivot!)
meta = []
white_cells = []
for sid, sf, ef, ps, pe, y0, y1, x0, x1, mode, out_r in SHOTS:
    frs = []
    step = max(1, (pe - ps) // 16)
    for fn in range(ps, pe + 1, step):
        cap.set(cv2.CAP_PROP_POS_FRAMES, fn)
        ret, fr = cap.read()
        if ret:
            frs.append(fr[y0:y1, x0:x1])
    bgra15, med = extract_supersampled_shot(frs, mode=mode, outline_px_1440=out_r)

    full1080 = np.zeros((H1080, W1080, 4), dtype=np.uint8)
    Y0, X0 = int(round(y0 * 1.5)), int(round(x0 * 1.5))
    bh, bw = bgra15.shape[:2]
    full1080[Y0:Y0+bh, X0:X0+bw] = bgra15
    cv2.imwrite(f"{out_dir}/shot_{sid:02d}_1080.png", full1080)

    # Compute exact text centroid in 1080p for zoom pivot
    ys, xs = np.where(full1080[:, :, 3] > 128)
    cx = float(np.mean(xs)) if len(xs) else 540.0
    cy = float(np.mean(ys)) if len(ys) else 960.0
    meta.append({
        "shot": sid, "start": sf, "end": ef,
        "cx": round(cx, 1), "cy": round(cy, 1),
        "px": int(len(xs))
    })

    # Proof cell: ON PURE WHITE (left) and ON PURE DARK #1A1A1A (right)
    a = bgra15[:, :, 3:4].astype(np.float32) / 255.0
    on_w = (bgra15[:, :, :3].astype(np.float32) * a + 255.0 * (1.0 - a)).astype(np.uint8)
    on_d = (bgra15[:, :, :3].astype(np.float32) * a + 26.0 * (1.0 - a)).astype(np.uint8)
    tw = 500
    th = int(bh * tw / bw)
    w_rs = cv2.resize(on_w, (tw, th))
    d_rs = cv2.resize(on_d, (tw, th))
    cv2.putText(w_rs, f"S{sid} WHITE", (8, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (0,100,255), 2)
    cv2.putText(d_rs, f"S{sid} DARK", (8, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (0,255,120), 2)
    pair = cv2.copyMakeBorder(np.hstack([w_rs, d_rs]), 2, 2, 2, 2, cv2.BORDER_CONSTANT, value=(150,150,150))
    white_cells.append(pair)

import json
with open(f"{out_dir}/shots_meta.json", "w") as f:
    json.dump(meta, f, indent=2)

# Save HUD on white & dark side by side + 12 shots proof
ha = hud_1080[:, :, 3:4].astype(np.float32) / 255.0
hud_w = (hud_1080[:, :, :3].astype(np.float32) * ha + 255.0 * (1.0 - ha)).astype(np.uint8)
hud_d = (hud_1080[:, :, :3].astype(np.float32) * ha + 26.0 * (1.0 - ha)).astype(np.uint8)
hud_sbs = np.hstack([cv2.resize(hud_w, (360, 640)), cv2.resize(hud_d, (360, 640))])
cv2.imwrite(f"{out_dir}/hud_white_dark_proof.png", hud_sbs)

# Normalize row widths to 1004 before vstacking
norm_cells = [cv2.resize(c, (1004, c.shape[0])) for c in white_cells]
cv2.imwrite(f"{out_dir}/shots_1_6_v2_proof.png", np.vstack(norm_cells[:6]))
cv2.imwrite(f"{out_dir}/shots_7_12_v2_proof.png", np.vstack(norm_cells[6:]))
cap.release()
print("V2 SUPERSAMPLED 1080p EXTRACTION COMPLETE!")
for m in meta:
    print(" ", m)
