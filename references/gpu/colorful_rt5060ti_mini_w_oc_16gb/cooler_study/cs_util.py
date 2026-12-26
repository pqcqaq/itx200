import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import os, math
import numpy as np
from PIL import Image, ImageDraw, ImageFont

BASE = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
CS = os.path.join(BASE, "cooler_study")
FONT_PATH = r"C:\Windows\Fonts\arial.ttf"

def font(size=15):
    try:
        return ImageFont.truetype(FONT_PATH, size)
    except Exception:
        return ImageFont.load_default()

def load_rel(rel):
    if rel == "USER":
        return Image.open(os.path.join(CS, "sheets", "user_img_copy.jpg")).convert("RGB")
    return Image.open(os.path.join(BASE, rel)).convert("RGB")

def save_cs(im, subpath, quality=93):
    p = os.path.join(CS, subpath)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    im.save(p, quality=quality)
    return p

def grid_crop(rel, box, scale=3, step=10, out="tmp.png", grid=True):
    im = load_rel(rel)
    x0, y0, x1, y1 = [int(round(v)) for v in box]
    crop = im.crop((x0, y0, x1, y1))
    w, h = crop.size
    out_im = Image.new("RGB", (w * scale + 80, h * scale + 55), (245, 245, 245))
    out_im.paste(crop.resize((w * scale, h * scale), Image.Resampling.NEAREST), (70, 40))
    d = ImageDraw.Draw(out_im)
    f = font(13)
    if grid:
        for x in range((x0 // step) * step, x1 + 1, step):
            if x < x0:
                continue
            px = 70 + (x - x0) * scale
            major = (x % (step * 5) == 0)
            d.line([(px, 40), (px, 40 + h * scale)], fill=(0, 160, 255) if major else (140, 220, 255), width=1)
            d.line([(px, 30), (px, 40)], fill=(0, 0, 0), width=1)
            if major or step >= 10:
                d.text((px - 14, 6 if major else 19), str(x), fill=(0, 0, 0), font=f)
        for y in range((y0 // step) * step, y1 + 1, step):
            if y < y0:
                continue
            py = 40 + (y - y0) * scale
            major = (y % (step * 5) == 0)
            d.line([(70, py), (70 + w * scale, py)], fill=(0, 160, 255) if major else (140, 220, 255), width=1)
            d.line([(60, py), (70, py)], fill=(0, 0, 0), width=1)
            d.text((2, py - 8), str(y), fill=(0, 0, 0), font=f)
    d.rectangle((70, 40, 70 + w * scale - 1, 40 + h * scale - 1), outline=(0, 0, 0), width=2)
    save_cs(out_im, out)
    return out_im

def draw_mm_view(rel, out, x_to_mm, y_to_mm, mm_to_x, mm_to_y, x_range=(-20, 200), y_range=(-20, 150), step=10, scale=1.5, crop=None, extra=None):
    im = load_rel(rel)
    if crop is not None:
        im = im.crop(crop)
        ox, oy = crop[0], crop[1]
    else:
        ox, oy = 0, 0
    if scale != 1.0:
        im = im.resize((int(round(im.width*scale)), int(round(im.height*scale))), Image.Resampling.LANCZOS)
    d = ImageDraw.Draw(im)
    f = font(max(12, int(13*min(scale, 2))))
    def tr(x, y):
        return ((x - ox)*scale, (y - oy)*scale)
    for X in range(int(x_range[0]), int(x_range[1])+1, step):
        p0 = tr(mm_to_x(X), mm_to_y(y_range[0]))
        p1 = tr(mm_to_x(X), mm_to_y(y_range[1]))
        col = (255, 50, 50) if X % 50 == 0 else ((0, 220, 255) if X % 20 == 0 else (0, 150, 180))
        d.line([p0, p1], fill=col, width=1)
        d.text((p0[0]+2, max(2, min(p0[1], p1[1])+2)), f"{X}", fill=(255, 255, 0), font=f, stroke_width=2, stroke_fill=(0,0,0))
    for Y in range(int(y_range[0]), int(y_range[1])+1, step):
        p0 = tr(mm_to_x(x_range[0]), mm_to_y(Y))
        p1 = tr(mm_to_x(x_range[1]), mm_to_y(Y))
        col = (255, 50, 50) if Y % 50 == 0 else ((0, 220, 255) if Y % 20 == 0 else (0, 150, 180))
        d.line([p0, p1], fill=col, width=1)
        d.text((max(2, min(p0[0], p1[0])+2), p0[1]-16), f"{Y}", fill=(255, 255, 0), font=f, stroke_width=2, stroke_fill=(0,0,0))
    if extra is not None:
        extra(d, tr, f)
    save_cs(im, out)
    return im

def fit_finger_peaks(g, y_band, x_approx_pin1, pitch_px, n_list=None, win=3, max_per_px=None):
    # brightness profile averaged over y_band
    prof = g[y_band[0]:y_band[1], :].mean(axis=0)
    if n_list is None:
        n_list = list(range(0, 11)) + list(range(13, 84))
    xs_meas, ns_used = [], []
    for n in n_list:
        cx = x_approx_pin1 + n * pitch_px
        lo, hi = int(round(cx)) - win, int(round(cx)) + win + 1
        seg = prof[lo:hi]
        k = int(np.argmax(seg))
        mx = lo + k
        if 1 <= mx < len(prof)-1:
            d0, d1, d2 = prof[mx-1], prof[mx], prof[mx+1]
            den = d0 - 2*d1 + d2
            off = 0.5*(d0-d2)/den if abs(den) > 1e-6 else 0.0
            off = max(-0.5, min(0.5, off))
        else:
            off = 0.0
        xs_meas.append(mx + off)
        ns_used.append(n)
    xs_meas = np.array(xs_meas); ns_used = np.array(ns_used, dtype=float)
    A = np.vstack([ns_used, np.ones_like(ns_used)]).T
    m, b = np.linalg.lstsq(A, xs_meas, rcond=None)[0]
    for _ in range(3):
        res = xs_meas - (m*ns_used + b)
        keep = np.abs(res) < 0.35*m
        m, b = np.linalg.lstsq(A[keep], xs_meas[keep], rcond=None)[0]
    res = xs_meas - (m*ns_used + b)
    rms = float(np.sqrt(np.mean(res[keep]**2))) if False else float(np.sqrt(np.mean((xs_meas - (m*ns_used+b))**2)))
    return m, b, rms, xs_meas, ns_used

from collections import deque

def blobs(mask, min_area=10):
    H, W = mask.shape
    vis = np.zeros_like(mask, dtype=bool)
    out = []
    ys, xs = np.where(mask)
    for y0, x0 in zip(ys, xs):
        if vis[y0, x0]:
            continue
        stack = [(x0, y0)]
        vis[y0, x0] = True
        pts = []
        while stack:
            x, y = stack.pop()
            pts.append((x, y))
            for nx in (x-1, x, x+1):
                for ny in (y-1, y, y+1):
                    if 0 <= nx < W and 0 <= ny < H and mask[ny, nx] and not vis[ny, nx]:
                        vis[ny, nx] = True
                        stack.append((nx, ny))
        if len(pts) >= min_area:
            out.append(np.array(pts, dtype=float))
    return out

def homography(src, dst):
    src = np.asarray(src, dtype=float); dst = np.asarray(dst, dtype=float)
    A, b = [], []
    for (x, y), (u, v) in zip(src, dst):
        A.append([x, y, 1, 0, 0, 0, -u*x, -u*y]); b.append(u)
        A.append([0, 0, 0, x, y, 1, -v*x, -v*y]); b.append(v)
    h, _, _, _ = np.linalg.lstsq(np.array(A), np.array(b), rcond=None)
    return np.array([[h[0], h[1], h[2]], [h[3], h[4], h[5]], [h[6], h[7], 1.0]])

def apply_h(H, pts):
    pts = np.asarray(pts, dtype=float).reshape(-1, 2)
    q = (H @ np.column_stack([pts, np.ones(len(pts))]).T).T
    return q[:, :2] / q[:, 2:3]

def sim_matrix_from_pair(p1, p2, q1, q2, refl=False):
    # maps p1->q1, p2->q2 with optional y reflection before rotation/scale
    v = np.array([p2[0]-p1[0], (p2[1]-p1[1])*(-1 if refl else 1)], dtype=float)
    w = np.array([q2[0]-q1[0], q2[1]-q1[1]], dtype=float)
    z = complex(v[0], v[1]); zz = complex(w[0], w[1])
    c = zz / z
    cr, ci = c.real, c.imag
    sy = -1.0 if refl else 1.0
    # q_x = cr*dx + (-ci*sy)*dy ; q_y = ci*dx + (cr*sy)*dy
    M = np.array([[cr, -ci*sy], [ci, cr*sy]])
    t = np.array([q1[0], q1[1]]) - M @ np.array([p1[0], p1[1]])
    return M, t

def ransac_similarity(src, dst, tol=3.0, iters=3000, seed=1, refl_options=(False, True)):
    rng = np.random.default_rng(seed)
    src = np.asarray(src, dtype=float); dst = np.asarray(dst, dtype=float)
    n = len(src)
    best = None
    for it in range(iters):
        i, j = rng.choice(n, 2, replace=False)
        k, l = rng.choice(len(dst), 2, replace=False)
        for refl in refl_options:
            M, t = sim_matrix_from_pair(src[i], src[j], dst[k], dst[l], refl)
            proj = src @ M.T + t
            # greedy mutual 1-to-1 assignment by sorted distances
            pairs = []
            for a in range(n):
                for b in range(len(dst)):
                    d = np.hypot(proj[a,0]-dst[b,0], proj[a,1]-dst[b,1])
                    if d < tol:
                        pairs.append((d, a, b))
            pairs.sort()
            ua, ub = set(), set()
            matched = []
            for d, a, b in pairs:
                if a not in ua and b not in ub:
                    ua.add(a); ub.add(b); matched.append((a, b, d))
            score = sum(1.0 - 0.05*d for _, _, d in matched)
            if best is None or score > best[0]:
                best = (score, M, t, matched, refl)
    # refine iteratively with least squares similarity
    _, M, t, matched, refl = best
    for _ in range(8):
        idx_a = [m[0] for m in matched]; idx_b = [m[1] for m in matched]
        s = src[idx_a]; d = dst[idx_b]
        # s maps to d: d_x = cr*x - ci*sy*y + tx ; d_y = ci*x + cr*sy*y + ty
        sy = -1.0 if refl else 1.0
        A, b = [], []
        for (x, y), (u, v) in zip(s, d):
            A.append([x, -sy*y, 1, 0]); b.append(u)
            A.append([sy*y, x, 0, 1]); b.append(v)
        sol, _, _, _ = np.linalg.lstsq(np.array(A), np.array(b), rcond=None)
        cr, ci, tx, ty = sol
        M = np.array([[cr, -ci*sy], [ci, cr*sy]])
        t = np.array([tx, ty])
        proj = src @ M.T + t
        pairs = []
        for a in range(n):
            for b_i in range(len(dst)):
                dd = np.hypot(proj[a,0]-dst[b_i,0], proj[a,1]-dst[b_i,1])
                if dd < tol:
                    pairs.append((dd, a, b_i))
        pairs.sort()
        ua, ub = set(), set(); matched = []
        for dd, a, b_i in pairs:
            if a not in ua and b_i not in ub:
                ua.add(a); ub.add(b_i); matched.append((a, b_i, dd))
    res = [m[2] for m in matched]
    return M, t, matched, max(res) if res else 999.0
