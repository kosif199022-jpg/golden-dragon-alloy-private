"""Step 2 - turn every analysed element into a clean, resolution-free representation.

Route per element (automatic, overridable with `route` in elements.json):
  font    the text re-typeset in the library font that matches the extracted silhouette
          (IoU >= --min-iou, default 0.90): zero footage leak by construction, any resolution.
  vector  no font matches (custom calligraphy, medallion, frame, heart-wave ornament): the clean
          layers become smooth Bezier outlines (SVG) + measured colours, any resolution.
  sprite  last resort: the matted 2x super-resolved pixels (only if forced).
Handles (role=handle) are re-set as the owner's handle in the matched font, same size/colour/anchor.
Spelling fixes (`fixes`) force the font route so the corrected word keeps the line's look.
Writes WORK/build.json, WORK/vectors/<id>.svg, WORK/review/white_black/<id>.png and leak metrics.
"""
from __future__ import annotations

import os

import cv2
import numpy as np

from . import fontmatch, vector
from .common import jload, jsave, imwrite, on_background


def log(*a):
    print(*a, flush=True)


# ----------------------------------------------------------------- sprite synthesis
def _fill_image(fill_model, shape, k_out, canvas_off):
    h, w = shape
    if fill_model["type"] == "flat":
        img = np.empty((h, w, 3), np.float32)
        img[:] = fill_model["bgr"]
        return img
    lo, hi = fill_model["span"]
    a = np.asarray(fill_model["from_bgr"], np.float32)
    b = np.asarray(fill_model["to_bgr"], np.float32)
    if fill_model["type"] == "vertical":
        g = (np.arange(h) + 0.5) / k_out - 0.5 + canvas_off[1]
        t = np.clip((g - lo) / max(1, hi - lo), 0, 1)[:, None, None]
        return np.broadcast_to(a + (b - a) * t, (h, w, 3)).astype(np.float32).copy()
    g = (np.arange(w) + 0.5) / k_out - 0.5 + canvas_off[0]
    t = np.clip((g - lo) / max(1, hi - lo), 0, 1)[None, :, None]
    return np.broadcast_to(a + (b - a) * t, (h, w, 3)).astype(np.float32).copy()


def _over(dst, rgb, a):
    """straight-alpha 'over' on a straight-alpha float RGBA canvas."""
    da = dst[..., 3]
    oa = a + da * (1 - a)
    num = rgb * a[..., None] + dst[..., :3] * (da * (1 - a))[..., None]
    dst[..., :3] = np.where(oa[..., None] > 1e-5, num / np.maximum(oa[..., None], 1e-5), 0)
    dst[..., 3] = oa
    return dst


def layer_masks(rep, k_out, el_dir):
    """Return (inner, outer, extra_layers) float masks on the rep canvas at factor k_out."""
    cx0, cy0, cx1, cy1 = rep["canvas"]
    shape = (cy1 - cy0, cx1 - cx0)
    if rep["route"] == "font":
        cand = dict(rep["font"])
        cand["draw_origin_grid"] = [cand["draw_origin_grid"][0] - cx0, cand["draw_origin_grid"][1] - cy0]
        fill, outer = fontmatch.render_element(cand, rep["render_text"], shape, k_out,
                                               stroke_grid=rep.get("stroke_grid", 0.0))
        return fill, (outer if outer is not None else fill), []
    if rep["route"] == "vector":
        d = np.load(os.path.join(el_dir, rep["id"] + "_vec.npz"), allow_pickle=True)
        off = np.array([cx0, cy0], np.float32)
        inner = vector.render_contours([c - off for c in d["inner"]], shape, k_out)
        outer = vector.render_contours([c - off for c in d["outer"]], shape, k_out) if len(d["outer"]) else inner
        extra = []
        for i, col in enumerate(rep.get("extra_inks", [])):
            extra.append((vector.render_contours([c - off for c in d[f"ink{i}"]], shape, k_out), col))
        return inner, np.maximum(outer, inner), extra
    # sprite
    d = np.load(os.path.join(el_dir, rep["id"] + ".npz"))
    inner = cv2.resize(d["inner"].astype(np.float32), None, fx=k_out, fy=k_out, interpolation=cv2.INTER_LINEAR)
    outer = cv2.resize(d["outer"].astype(np.float32), None, fx=k_out, fy=k_out, interpolation=cv2.INTER_LINEAR)
    return inner, outer, []


def make_sprite(rep, k_out, el_dir):
    """Straight-alpha float RGBA (0..255 colour, 0..1 alpha) on the element canvas at factor k_out."""
    inner, outer, extra = layer_masks(rep, k_out, el_dir)
    h, w = inner.shape
    out = np.zeros((h, w, 4), np.float32)
    sh = rep.get("shadow")
    K = rep["grid_k"]
    if sh:
        sig = sh["sigma_src_px"] * K * k_out
        bl = cv2.GaussianBlur(outer, (0, 0), max(0.3, sig))
        M = np.float32([[1, 0, sh["dx_src_px"] * K * k_out], [0, 1, sh["dy_src_px"] * K * k_out]])
        bl = cv2.warpAffine(bl, M, (w, h)) * sh["opacity"]
        col = np.zeros((h, w, 3), np.float32)
        col[:] = rep.get("shadow_bgr", [0, 0, 0])
        _over(out, col, bl)
    if rep.get("outline_bgr") is not None and rep.get("has_outline"):
        col = np.zeros((h, w, 3), np.float32)
        col[:] = rep["outline_bgr"]
        _over(out, col, outer)
    if rep["route"] == "sprite":
        d = np.load(os.path.join(el_dir, rep["id"] + ".npz"))
        med = cv2.resize(d["med"], (w, h), interpolation=cv2.INTER_CUBIC)
        _over(out, med, inner)
        return out
    fill = _fill_image(rep["fill_model"], (h, w), k_out, rep["canvas"][:2])
    _over(out, fill, inner)
    for m, col in extra:
        c = np.zeros((h, w, 3), np.float32)
        c[:] = col
        _over(out, c, m)
    return out


# ----------------------------------------------------------------- QA helpers
def leak_metrics(sprite, ref_inner_outer=None):
    """Stray pieces = alpha components that are tiny and far from the body (should be 0)."""
    a = sprite[..., 3]
    m = (a > 0.1).astype(np.uint8)
    n, lbl, st, _ = cv2.connectedComponentsWithStats(m, connectivity=8)
    if n <= 1:
        return {"components": 0, "stray": 0, "stray_px": 0}
    areas = st[1:, cv2.CC_STAT_AREA]
    body = areas.max()
    big = (lbl > 0) & np.isin(lbl, 1 + np.nonzero(areas >= 0.002 * body)[0])
    near = cv2.dilate(big.astype(np.uint8), np.ones((9, 9), np.uint8)) > 0
    stray = 0
    stray_px = 0
    for i in range(1, n):
        if areas[i - 1] < 0.002 * body and not (near & (lbl == i)).any():
            stray += 1
            stray_px += int(areas[i - 1])
    return {"components": int(n - 1), "stray": stray, "stray_px": stray_px}


def white_black_sheet(sprite, out_path, label):
    w = on_background(sprite, (255, 255, 255))
    b = on_background(sprite, (0, 0, 0))
    sep = np.full((w.shape[0], 6, 3), 128, np.uint8)
    img = np.hstack([w, sep, b])
    cv2.putText(img, label, (6, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 128, 255), 2, cv2.LINE_AA)
    imwrite(out_path, img)


# ----------------------------------------------------------------- main
def build(work, fonts_root=None, index=None, min_iou=0.90, handle="@elkosif", top_k=12):
    A = jload(os.path.join(work, "analysis.json"))
    S = jload(os.path.join(work, "elements.json"))
    el_dir = os.path.join(work, "elements")
    sheet = {d["id"]: d for d in S["elements"]}
    fonts = fontmatch.load_library(fonts_root, index, arabic_only=False) if fonts_root else []
    fonts_ar = [f for f in fonts if f.get("licence") is not None]
    reps, report = [], []
    for m in A["elements"]:
        s = sheet.get(m["id"], {"role": "text", "text": "", "route": "auto", "fixes": []})
        if s.get("role") == "drop":
            continue
        d = np.load(os.path.join(el_dir, m["id"] + ".npz"))
        inner, outer = d["inner"], d["outer"]
        gh, gw = inner.shape
        rep = {"id": m["id"], "kind": m["kind"], "role": s.get("role", "text"), "box": m["box"], "grid_k": m["grid_k"],
               "canvas": [0, 0, gw, gh], "has_outline": bool(m["outline"]), "outline_bgr": m["outline_bgr"],
               "stroke_grid": float(m["outline_px_grid"]) if m["outline"] else 0.0,
               "fill_model": m["fill_model"], "shadow": m["shadow"], "shadow_bgr": [0, 0, 0],
               "text": s.get("text", ""), "fixes": s.get("fixes", [])}
        text = (s.get("text") or "").strip()
        want = s.get("route", "auto")
        best = None
        if text and fonts and want in ("auto", "font"):
            pool = [f for f in fonts_ar if fontmatch.is_rtl(text) or True]
            cands = fontmatch.match(inner.astype(np.float32), text, pool, top_k=top_k, log=log)
            if cands:
                best = cands[0]
                rep["font_candidates"] = [{k: c[k] for k in ("name", "file", "score", "ssim", "size_grid")}
                                          for c in cands[:5]]
        route = want
        if want == "auto":
            margin = (best["score"] - cands[1]["score"]) if (best and len(cands) > 1) else (best["score"] if best else 0)
            # identity is certain when the right font beats every other font by far, even if the extracted
            # silhouette is imperfect (thin strokes softened by the codec): then the crisp font wins
            sure = bool(best) and (best["score"] >= min_iou or (best["score"] >= 0.75 and margin >= 0.15))
            rep["font_margin"] = round(float(margin), 4) if best else None
            route = "font" if sure else "vector"
            if s.get("fixes") and best:
                route = "font"  # corrected words must be typeset
            if rep["role"] == "handle" and best:
                route = "font"
        if route == "font" and not best:
            route = "vector"
        rep["route"] = route
        if route == "font":
            f = {k: v for k, v in best.items() if k != "placed"}
            rep["font"] = f
            rep["render_text"] = text
            if rep["has_outline"]:
                # stroke width that reproduces the extracted outer silhouette best (direct fit)
                ob = outer.astype(bool)
                best_w, best_s = rep["stroke_grid"], -1.0
                for wv in np.arange(max(0.5, 0.5 * rep["stroke_grid"]), 2.0 * rep["stroke_grid"] + 1.01, 0.25):
                    _, om_ = fontmatch.render_element(f, text, (gh, gw), 1.0, stroke_grid=float(wv))
                    if om_ is None:
                        continue
                    sc_ = fontmatch.iou(om_, ob)
                    if sc_ > best_s:
                        best_w, best_s = float(wv), sc_
                rep["stroke_grid"] = round(best_w, 3)
                rep["stroke_fit_iou"] = round(best_s, 4)
            if rep["role"] == "handle":
                rep["render_text"] = handle
                rep["source_text"] = text
                _place_handle(rep, f, text, handle, (gh, gw))
        elif route == "vector":
            ci = vector.mask_to_contours(d["cov"] if "cov" in d else inner, m["grid_k"])
            co = vector.mask_to_contours(outer, m["grid_k"]) if m["outline"] else []
            extra = {}
            inks = []
            if len(m["layers"]) > 1:
                # multi-ink element: extra inks above the main fill (largest layer = main fill)
                lid = d["lid"]
                pal = np.array(m["palette_lab"], np.float32)
                order = sorted(m["layers"], key=lambda L: -L["px"])
                for L in order[1:]:
                    li = int(np.argmin(np.linalg.norm(pal - np.array(L["lab"], np.float32), axis=1)))
                    mm = inner & (lid == li)
                    extra[f"ink{len(inks)}"] = np.array(vector.mask_to_contours(mm, m["grid_k"]), dtype=object)
                    inks.append(L["bgr"])
            rep["extra_inks"] = inks
            np.savez(os.path.join(el_dir, m["id"] + "_vec.npz"), inner=np.array(ci, dtype=object),
                     outer=np.array(co, dtype=object), **extra)
            layers = []
            if m["outline"]:
                layers.append((vector.to_svg_path(co), vector.bgr_hex(m["outline_bgr"]), 1.0))
            fb = m["fill_model"].get("bgr") or m["fill_model"].get("from_bgr")
            layers.append((vector.to_svg_path(ci), vector.bgr_hex(fb), 1.0))
            for i, col in enumerate(inks):
                layers.append((vector.to_svg_path(list(extra[f"ink{i}"])), vector.bgr_hex(col), 1.0))
            os.makedirs(os.path.join(work, "vectors"), exist_ok=True)
            vector.write_svg(os.path.join(work, "vectors", m["id"] + ".svg"), layers, gw, gh)

        # QA: white/black at output resolution x1 and x3
        k_qa = 1.5 * 1080 / A["probe"]["width"] / m["grid_k"] * 2  # ~ output px per grid px x2
        spr = make_sprite(rep, max(1.0, k_qa), el_dir)
        lm = leak_metrics(spr)
        # agreement with the extracted silhouette (for font: shape fidelity of the re-typeset)
        k1 = make_sprite(dict(rep, shadow=None), 1.0, el_dir)  # shape only (shadow is parametric)
        fid = fontmatch.iou(k1[..., 3], np.maximum(outer, inner).astype(np.float32))
        rep["qa"] = {"leak": lm, "silhouette_iou": round(fid, 4)}
        white_black_sheet(spr, os.path.join(work, "review", "white_black", m["id"] + ".png"),
                          f"{m['id']} {route} {'' if not best else best['name'][:28]} iou={fid:.3f}")
        reps.append(rep)
        report.append(f"{m['id']} {rep['role']:8s} {route:6s} " +
                      (f"font={best['name']} IoU={best['score']:.3f} " if best else "") +
                      f"silhouette={fid:.3f} stray={lm['stray']}")
        log("  " + report[-1])
    jsave(os.path.join(work, "build.json"), {"elements": reps, "min_iou": min_iou, "handle": handle})
    return reps


def _place_handle(rep, f, src_text, handle, grid_shape):
    """Same font/size/baseline; new text centred on the source handle's ink centre. Canvas widened."""
    size = f["size_grid"]
    sp = f.get("spacing_em", 0.0)
    r_old = fontmatch.render_mask(f["path"], src_text, size, spacing_em=sp)
    r_new = fontmatch.render_mask(f["path"], handle, size, spacing_em=sp)
    if r_old is None or r_new is None:
        return
    ow = r_old[0].shape[1]
    nw = r_new[0].shape[1]
    ox, oy = f["draw_origin_grid"]
    old_cx = ox + r_old[2][0] + ow / 2
    new_ox = old_cx - (r_new[2][0] + nw / 2)
    f["draw_origin_grid"] = [round(new_ox, 3), oy]
    gh, gw = grid_shape
    extra = int(max(0, (nw - ow) / 2 + 20))
    rep["canvas"] = [-extra, 0, gw + extra, gh]
