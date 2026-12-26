"""Reproducibly extract the 5800X IHS marking layout from tpu_5800x_cpu-front.jpg.

Run with regular Python (numpy + Pillow). Writes ihs_marking_layout.json next to this script,
or to an optional first CLI argument path for comparison checks.
"""
import sys
sys.dont_write_bytecode = True
import json
import os
import numpy as np
from PIL import Image, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
REF_DIR = os.path.join(REPO, "references", "cpu_5800x")
FRONT_JPG = os.path.join(REF_DIR, "tpu_5800x_cpu-front.jpg")

front_pil = Image.open(FRONT_JPG).convert("RGB")
gray = np.array(front_pil).astype(float).mean(axis=2)


def poly_area(poly):
    return 0.5 * sum(poly[i][0] * poly[(i + 1) % len(poly)][1] - poly[(i + 1) % len(poly)][0] * poly[i][1] for i in range(len(poly)))


def extract_faces(box, thresh=108, up=4, blur=1.2, close_k=9, min_outer_px2=8.0, min_hole_px2=40.0, eps_px=0.85):
    x0, y0, x1, y1 = box
    crop = front_pil.crop(box).convert("L").resize(((x1 - x0) * up, (y1 - y0) * up), Image.Resampling.LANCZOS)
    if blur > 0:
        crop = crop.filter(ImageFilter.GaussianBlur(blur))
    m = np.array(crop) < thresh
    ink = Image.fromarray(m.astype(np.uint8) * 255)
    if close_k and close_k > 1:
        ink = ink.filter(ImageFilter.MaxFilter(close_k)).filter(ImageFilter.MinFilter(close_k))
    m = np.array(ink) > 127
    H, W = m.shape
    adj = {}
    ys, xs = np.where(m)
    for y, x in zip(ys, xs):
        if y == 0 or not m[y - 1, x]:
            adj.setdefault((x, y), []).append((x + 1, y))
        if x == W - 1 or not m[y, x + 1]:
            adj.setdefault((x + 1, y), []).append((x + 1, y + 1))
        if y == H - 1 or not m[y + 1, x]:
            adj.setdefault((x + 1, y + 1), []).append((x, y + 1))
        if x == 0 or not m[y, x - 1]:
            adj.setdefault((x, y + 1), []).append((x, y))
    loops = []
    for start_v in list(adj.keys()):
        while adj.get(start_v):
            loop = [start_v]
            curr = start_v
            while True:
                nbrs = adj.get(curr)
                if not nbrs:
                    break
                nxt = nbrs.pop(0)
                loop.append(nxt)
                curr = nxt
                if curr == start_v:
                    break
            if len(loop) >= 4 and loop[-1] == loop[0]:
                pts = np.array(loop[:-1], dtype=float)
                area = 0.5 * float(np.sum(pts[:, 0] * np.roll(pts[:, 1], -1) - np.roll(pts[:, 0], -1) * pts[:, 1]))
                loops.append((pts, area / (up * up)))

    def dp_open(p, eps):
        if len(p) <= 2:
            return p
        a, b_ = p[0], p[-1]
        ab = b_ - a
        L = float(np.hypot(ab[0], ab[1]))
        if L < 1e-9:
            d = np.hypot(p[:, 0] - a[0], p[:, 1] - a[1])
        else:
            d = np.abs(ab[0] * (p[:, 1] - a[1]) - ab[1] * (p[:, 0] - a[0])) / L
        idx = int(np.argmax(d))
        if d[idx] > eps:
            left = dp_open(p[:idx + 1], eps)
            right = dp_open(p[idx:], eps)
            return np.vstack([left[:-1], right])
        return np.array([a, b_])

    def simp_closed(pts, eps):
        d = np.hypot(pts[:, 0] - pts[0, 0], pts[:, 1] - pts[0, 1])
        i1 = int(np.argmax(d))
        p1 = pts[:i1 + 1]
        p2 = np.vstack([pts[i1:], pts[0:1]])
        return np.vstack([dp_open(p1, eps)[:-1], dp_open(p2, eps)[:-1]])

    items = []
    for pts, area in loops:
        if area > 0 and area < min_outer_px2:
            continue
        if area < 0 and abs(area) < min_hole_px2:
            continue
        sp = simp_closed(pts, eps_px * up)
        orig_pts = [(float(x0 + (px - 0.5) / up), float(y0 + (py - 0.5) / up)) for px, py in sp]
        items.append({"pts_px": orig_pts, "area_px": area, "sign": 1 if area > 0 else -1})

    def pip(x, y, poly):
        inside = False
        j = len(poly) - 1
        for i in range(len(poly)):
            xi, yi = poly[i]
            xj, yj = poly[j]
            if ((yi > y) != (yj > y)) and (x < (xj - xi) * (y - yi) / (yj - yi + 1e-30) + xi):
                inside = not inside
            j = i
        return inside

    outers = [l for l in items if l["sign"] > 0]
    holes = [l for l in items if l["sign"] < 0]
    faces = []
    for o in outers:
        faces.append({"outer": o["pts_px"], "holes": [], "area_px": o["area_px"]})
    for h in holes:
        pts = h["pts_px"]
        cx = sum(p[0] for p in pts) / len(pts)
        cy = sum(p[1] for p in pts) / len(pts)
        best = None
        for f_ in faces:
            if pip(cx, cy, f_["outer"]):
                if best is None or f_["area_px"] < best["area_px"]:
                    best = f_
        if best is not None:
            best["holes"].append(pts)
    return faces


def runs_in_rows(y0, y1, x0=415, x1=695, thr=105):
    strip = gray[y0:y1, x0:x1] < thr
    colhas = strip.sum(axis=0) > 0
    runs = []
    in_r = False
    for x in range(len(colhas) + 1):
        v = colhas[x] if x < len(colhas) else False
        if v and not in_r:
            s = x
            in_r = True
        elif not v and in_r:
            runs.append((s + x0, x - 1 + x0))
            in_r = False
    return runs


ryzen_specs = {
    "R": (264, 270, 348, 364),
    "Y": (349, 270, 429, 364),
    "Z_top": (434, 270, 515, 297),
    "Z_body": (434, 300, 515, 364),
    "E_top": (522, 270, 602, 297),
    "E_body": (522, 300, 602, 364),
    "N": (609, 270, 692, 364),
}
ryzen_clean = {}
for name, box in ryzen_specs.items():
    ryzen_clean[name] = extract_faces(box, thresh=110, blur=1.2, close_k=11, min_outer_px2=100.0, min_hole_px2=500.0, eps_px=0.85)

amd_small = extract_faces((265, 220, 347, 252), thresh=110, blur=0.7, close_k=5, min_outer_px2=30.0, min_hole_px2=12.0, eps_px=0.6)
amd_arrow = extract_faces((353, 219, 390, 254), thresh=110, blur=0.9, close_k=5, min_outer_px2=30.0, min_hole_px2=40.0, eps_px=0.65)
circle_mark = extract_faces((221, 580, 272, 623), thresh=115, blur=0.8, close_k=5, min_outer_px2=15.0, min_hole_px2=12.0, eps_px=0.75)

# DataMatrix 20x20 module grid (verified by L border + clock track + bimodal contrast)
def eval_qr(nmod, x0, y0, x1, y1):
    px_p = (x1 - x0) / nmod
    py_p = (y1 - y0) / nmod
    vals = np.zeros((nmod, nmod), dtype=int)
    margins = []
    for r in range(nmod):
        for c in range(nmod):
            ix = int(round(x0 + (c + 0.5) * px_p))
            iy = int(round(y0 + (r + 0.5) * py_p))
            v = gray[iy - 1:iy + 2, ix - 1:ix + 2].mean()
            vals[r, c] = 1 if v < 120 else 0
            margins.append(abs(v - 120))
    sep = float(np.mean(margins))
    alt = np.array([i % 2 for i in range(nmod)])
    l = float(vals[:, 0].mean())
    b = float(vals[-1, :].mean())
    ta = max(float(np.mean(vals[0, :] == alt)), float(np.mean(vals[0, :] == (1 - alt))))
    ra = max(float(np.mean(vals[:, -1] == alt)), float(np.mean(vals[:, -1] == (1 - alt))))
    score = sep + 15 * (l + b) + 10 * (ta + ra)
    return score, sep, vals.tolist(), [l, b, ta, ra]

best_qr = None
for nmod in range(14, 34, 2):
    for dx0 in np.arange(-2.0, 2.01, 1.0):
        for dy0 in np.arange(-2.0, 2.01, 1.0):
            for dw in np.arange(-2.0, 2.01, 1.0):
                box = (267 + dx0, 463 + dy0, 369 + dx0 + dw, 565 + dy0 + dw)
                sc, sep, grid, scs = eval_qr(nmod, *box)
                if best_qr is None or sc > best_qr[0]:
                    best_qr = (sc, nmod, box, grid, scs, sep)
_, nmod, qbox, qgrid, qscs, qsep = best_qr
assert nmod == 20, "Expected 20x20 DataMatrix for this reference photo"

qr = {"nmod": nmod, "box_px": list(qbox), "grid": qgrid, "scores": qscs, "sep": qsep}

lines_y = [(460, 477), (483, 501), (507, 524), (530, 548), (553, 571), (577, 594), (600, 618)]
baseline_py = [475.5, 499.5, 522.5, 546.5, 569.5, 592.5, 616.5]
opn_texts = [
    "100-000000063",
    "BG 2036SUS",
    "9JD8602U00148",
    "DIFFUSED IN USA",
    "DIFFUSED IN TAIWAN",
    "MADE IN CHINA",
    "© 2020 AMD",
]

PX_X0, PX_X1 = 144.0, 814.5
PX_Y0, PX_Y1 = 22.0, 691.5
S = 40.0 / (PX_X1 - PX_X0)
CX_PX = 0.5 * (PX_X0 + PX_X1)
CY_PX = 0.5 * (PX_Y0 + PX_Y1)


def px_to_local(px, py):
    return ((px - CX_PX) * S, (py - CY_PX) * S)


def conv_faces_px_to_local(faces):
    out = []
    for f in faces:
        outer = [[px_to_local(px, py)[0], px_to_local(px, py)[1]] for px, py in f["outer"]]
        holes = [[[px_to_local(px, py)[0], px_to_local(px, py)[1]] for px, py in h] for h in f["holes"]]
        out.append({"outer": outer, "holes": holes})
    return out


opn_chars = []
for li, (txt, (y0, y1), bpy) in enumerate(zip(opn_texts, lines_y, baseline_py)):
    rr = runs_in_rows(y0, y1)
    nonspace = [c for c in txt if c != " "]
    assert len(nonspace) == len(rr), (li, txt, len(nonspace), len(rr))
    for (a, b), ch in zip(rr, nonspace):
        opn_chars.append({"ch": ch, "x_mm": px_to_local(0.5 * (a + b), 0)[0], "baseline_y_mm": px_to_local(0, bpy)[1], "line": li + 1})

subd = gray[590:625, 300:345] < 110
dyy, dxx = np.where(subd)
dm_rects = []
px_pitch = (qbox[2] - qbox[0]) / nmod
for r in range(nmod):
    c = 0
    while c < nmod:
        if qgrid[r][c]:
            c0 = c
            while c < nmod and qgrid[r][c]:
                c += 1
            xa = qbox[0] + c0 * px_pitch
            xb = qbox[0] + c * px_pitch
            ya = qbox[1] + r * px_pitch
            yb = ya + px_pitch
            x0m, y0m = px_to_local(xa, ya)
            x1m, y1m = px_to_local(xb, yb)
            dm_rects.append([x0m, y0m, x1m, y1m])
        else:
            c += 1

layout = {
    "source_image": "references/cpu_5800x/tpu_5800x_cpu-front.jpg",
    "substrate_px_box": [PX_X0, PX_Y0, PX_X1, PX_Y1],
    "scale_mm_per_px": S,
    "center_px": [CX_PX, CY_PX],
    "ryzen_faces": {k: conv_faces_px_to_local(v) for k, v in ryzen_clean.items()},
    "amd_small_faces": conv_faces_px_to_local(amd_small),
    "amd_arrow_faces": conv_faces_px_to_local(amd_arrow),
    "circle_mark_faces": conv_faces_px_to_local(circle_mark),
    "opn_chars": opn_chars,
    "opn_font": "C:/Windows/Fonts/consola.ttf",
    "opn_size_mm": 1.0,
    "model_line": {
        "text": "AMD Ryzen 7 5800X",
        "font": "C:/Windows/Fonts/arialbi.ttf",
        "target_cap_height_mm": 1.4616,
        "target_left_x_mm": px_to_local(233.0, 0)[0],
        "target_right_x_mm": px_to_local(580.0, 0)[0],
        "target_baseline_y_mm": px_to_local(0, 116.5)[1],
    },
    "d_letter": {
        "text": "D",
        "font": "C:/Windows/Fonts/arial.ttf",
        "cx_mm": px_to_local((dxx.min() + dxx.max()) / 2.0 + 300.0, 0)[0],
        "baseline_y_mm": px_to_local(0, float(dyy.max() + 590) + 0.5)[1],
        "size_mm": 0.89,
    },
    "datamatrix": qr,
    "dm_row_runs_local_xy": dm_rects,
}

out_path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "ihs_marking_layout.json")
with open(out_path, "w", encoding="utf-8") as f:
    json.dump(layout, f, indent=1)
print("wrote", out_path)
