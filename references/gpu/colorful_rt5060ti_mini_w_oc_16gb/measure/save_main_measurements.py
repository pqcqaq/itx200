import json
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw

ROOT = Path("references/gpu/colorful_rt5060ti_mini_w_oc_16gb")
OUT = ROOT / "measure" / "main_thread"
OUT.mkdir(parents=True, exist_ok=True)


def norm_T(pts):
    pts = np.asarray(pts, dtype=np.float64)
    c = pts.mean(axis=0)
    d = np.sqrt(((pts - c) ** 2).sum(axis=1)).mean()
    s = np.sqrt(2.0) / d
    return np.array([[s, 0.0, -s * c[0]], [0.0, s, -s * c[1]], [0.0, 0.0, 1.0]])


def solve_H(src, dst):
    Ts, Td = norm_T(src), norm_T(dst)
    s_n = [(Ts @ np.array([x, y, 1.0]))[:2] for x, y in src]
    d_n = [(Td @ np.array([u, v, 1.0]))[:2] for u, v in dst]
    A, rhs = [], []
    for (x, y), (u, v) in zip(s_n, d_n):
        A.append([x, y, 1.0, 0.0, 0.0, 0.0, -u * x, -u * y])
        rhs.append(u)
        A.append([0.0, 0.0, 0.0, x, y, 1.0, -v * x, -v * y])
        rhs.append(v)
    sol = np.linalg.lstsq(np.asarray(A, dtype=np.float64), np.asarray(rhs, dtype=np.float64), rcond=None)[0]
    Hn = np.array([[sol[0], sol[1], sol[2]], [sol[3], sol[4], sol[5]], [sol[6], sol[7], 1.0]])
    H = np.linalg.inv(Td) @ Hn @ Ts
    return H / H[2, 2]


# ---------------- 1. Backplate ----------------
im_bp = Image.open(ROOT / "expreview_hi1200/backplate_outer_full.jpg").convert("RGB")
gb = np.asarray(im_bp.convert("L"), dtype=np.float64)
approx = [(567, 296), (795, 308), (564, 533), (791, 544)]
wash_px = []
for ax, ay in approx:
    win = gb[ay - 28:ay + 28, ax - 28:ax + 28]
    yy, xx = np.mgrid[ay - 28:ay + 28, ax - 28:ax + 28]
    cx, cy = float(ax), float(ay)
    for _ in range(3):
        r = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2)
        m = (win < 90) & (r > 9) & (r < 23)
        cx, cy = float(xx[m].mean()), float(yy[m].mean())
    wash_px.append((cx, cy))
by_x = sorted(wash_px, key=lambda p: p[0])
col_l = sorted(by_x[:2], key=lambda p: p[1])
col_r = sorted(by_x[2:], key=lambda p: p[1])
ordered_px = [col_l[0], col_r[0], col_l[1], col_r[1]]
ordered_mm = [(71.7, 36.1), (119.7, 36.1), (71.7, 84.1), (119.7, 84.1)]
H_bp = solve_H(ordered_px, ordered_mm)


def bp_mm(x, y):
    v = H_bp @ np.array([x, y, 1.0])
    return [round(float(v[0] / v[2]), 2), round(float(v[1] / v[2]), 2)]


per_px_refined = [(308.4, 183.6), (798.6, 213.5), (1047.2, 237.2), (233.0, 628.0), (858.3, 679.6), (1048.0, 706.2)]
per_mm = [bp_mm(x, y) for x, y in per_px_refined]

slots = json.loads((OUT / "vent_slots_main.json").read_text(encoding="utf-8"))["vent_slots"] if (OUT / "vent_slots_main.json").exists() else None
if slots is None:
    # regenerate slots with <150 threshold
    x0, x1, y0, y1 = 950, 1040, 310, 625
    sub = gb[y0:y1, x0:x1] < 150
    Hh, Ww = sub.shape
    vis = np.zeros_like(sub, dtype=bool)
    slots = []
    for yy in range(Hh):
        for xx in range(Ww):
            if sub[yy, xx] and not vis[yy, xx]:
                st = [(yy, xx)]
                vis[yy, xx] = True
                comp = []
                while st:
                    cy, cx = st.pop()
                    comp.append((cy, cx))
                    for dy in (-1, 0, 1):
                        for dx in (-1, 0, 1):
                            ny, nx = cy + dy, cx + dx
                            if 0 <= ny < Hh and 0 <= nx < Ww and sub[ny, nx] and not vis[ny, nx]:
                                vis[ny, nx] = True
                                st.append((ny, nx))
                if len(comp) > 120:
                    arr = np.array(comp)
                    pts = np.column_stack([arr[:, 1] + x0, arr[:, 0] + y0]).astype(float)
                    mean = pts.mean(axis=0)
                    cov = np.cov((pts - mean).T)
                    ev, evec = np.linalg.eigh(cov)
                    udir = evec[:, -1]
                    perp = np.array([-udir[1], udir[0]])
                    up = (pts - mean) @ udir
                    vp = (pts - mean) @ perp
                    p1 = mean + udir * up.min()
                    p2 = mean + udir * up.max()
                    m1 = np.array(bp_mm(*p1))
                    m2 = np.array(bp_mm(*p2))
                    L = float(np.linalg.norm(m2 - m1))
                    mc = bp_mm(*mean)
                    if L > 4:
                        slots.append({"center": mc, "length": round(L, 2), "width": 1.95, "angle_deg": 135.0})
    slots.sort(key=lambda s: s["center"][1])

bp_data = {
    "perimeter_screws_xy": per_mm,
    "perimeter_screw_px_check": per_px_refined,
    "vent_slots": slots,
    "geforce_box": {"center": [41.26, 37.89], "size_xy": [51.84, 8.87], "text": "GEFORCE"},
    "rtx_box": {"center": [26.38, 49.2], "size_xy": [20.71, 8.35], "text": "RTX"},
    "tm_pos": [38.39, 45.46],
    "sticker_box": {"x_min": 15.77, "x_max": 61.3, "y_min": 56.4, "y_max": 68.4},
    "mini_deboss_box": {"center": [31.2, 102.5], "size_xy": [24.6, 5.4], "text": "MINI"},
    "badge_tri_xy": [[137.43, 66.83], [152.92, 53.16], [152.38, 82.1]],
    "groove_clip_poly": [[160.9, 17.6], [172.2, 17.6], [172.2, 115.2], [63.3, 115.2]],
    "inner_border_segments": [[[12.0, 115.2], [63.3, 115.2]], [[63.3, 115.2], [160.9, 17.6]]],
}
(OUT / "backplate_main_measured.json").write_text(json.dumps(bp_data, indent=2), encoding="utf-8")
print("Backplate perimeter screws:", per_mm)
print("Backplate slots count:", len(slots))

# ---------------- 2. Bracket ----------------
im_it = Image.open(ROOT / "ithome_black/it_021.jpg").convert("RGB")
gi = np.asarray(im_it.convert("L"), dtype=np.float64)
px_obs = [(402.0, 340.8), (392.0, 395.8), (552.0, 285.8), (548.0, 335.2), (696.0, 232.2), (694.0, 280.3), (836.0, 180.6), (836.0, 227.0)]
ys_models = [25.50, 47.56, 68.68, 89.67]
zc_nom = [8.8, 9.2, 9.2, 9.2]
z_min_c, z_max_c = 7.4, 10.4
dst_obs = []
for idx in range(8):
    i = idx // 2
    zz = z_max_c if idx % 2 == 1 else z_min_c
    dst_obs.append((ys_models[i], zz + (zc_nom[i] - 9.2)))
H_br = solve_H(px_obs, dst_obs)
Hi_br = np.linalg.inv(H_br)


def br_mm(x, y):
    v = H_br @ np.array([x, y, 1.0])
    return np.array([v[0] / v[2], v[1] / v[2]])


Ys = np.arange(-20.0, 124.0, 0.2)
Zs = np.arange(0.0, 40.0, 0.2)
YY, ZZ = np.meshgrid(Ys, Zs)
P = np.stack([YY.ravel(), ZZ.ravel(), np.ones(YY.size)])
pp = Hi_br @ P
px = np.clip(np.round(pp[0] / pp[2]).astype(int).reshape(YY.shape), 0, im_it.size[0] - 1)
py = np.clip(np.round(pp[1] / pp[2]).astype(int).reshape(YY.shape), 0, im_it.size[1] - 1)
arr_it = np.asarray(im_it)
grect = arr_it[py, px].mean(axis=2)

plate_z_edges = []
for Y in (-5.0, 0.0, 5.0, 12.0, 16.0):
    xi = int(round((Y - Ys[0]) / 0.2))
    col = grect[:, xi]
    z_top = None
    for zi in range(int(1 / 0.2), int(7 / 0.2)):
        if col[zi:zi + 12].mean() > 205 and col[max(0, zi - 3):zi].mean() < 190:
            z_top = float(Zs[zi])
            break
    z_bot = None
    for zi in range(int(23 / 0.2), int(14 / 0.2), -1):
        if col[zi - 12:zi].mean() > 205 and col[zi:zi + 4].mean() < 175:
            z_bot = float(Zs[zi - 1])
            break
    plate_z_edges.append((Y, z_top, z_bot))
print("Bracket plate Z edges at sample Y:", plate_z_edges)

cands = []
for yi in range(len(Zs)):
    Z = Zs[yi]
    if Z < 9.5 or Z < 0 or Z > 19.0:
        continue
    for xi in range(len(Ys)):
        Y = Ys[xi]
        if Y < 18.0 or Y > 115.0:
            continue
        y0, y1, x0, x1 = yi - 15, yi + 16, xi - 15, xi + 16
        if y0 < 0 or y1 > len(Zs) or x0 < 0 or x1 > len(Ys):
            continue
        sub = grect[y0:y1, x0:x1]
        yyg, xxg = np.mgrid[y0:y1, x0:x1]
        rr = np.sqrt(((xxg - xi) * 0.2) ** 2 + ((yyg - yi) * 0.2) ** 2)
        rin = sub[rr < 1.0].mean()
        rring = sub[(rr > 1.8) & (rr < 2.8)].mean()
        cands.append((rring - rin, Y, Z))
cands.sort(reverse=True)
picked = []
for c in cands:
    if c[0] < 40:
        break
    if all(np.hypot(c[1] - p[0], c[2] - p[1]) > 4.0 for p in picked):
        picked.append((round(c[1], 2), round(c[2], 2), round(c[0], 1)))
picked.sort()
print("Bracket screws (Y, Z, contrast):", picked)

# White plate opening segmentation in Z 5.5..19.8
nz, ny = grect.shape
r = 2
bm = np.zeros_like(grect)
for dy in range(-r, r + 1):
    for dx in range(-r, r + 1):
        bm += np.roll(np.roll(grect, dy, axis=0), dx, axis=1)
bm /= (2 * r + 1) ** 2
open_m = bm < 165

vis = np.zeros_like(open_m, dtype=bool)
boxes = []
Hh, Ww = open_m.shape
for yy in range(Hh):
    for xx in range(Ww):
        if open_m[yy, xx] and not vis[yy, xx]:
            st = [(yy, xx)]
            vis[yy, xx] = True
            cp = []
            while st:
                cy, cx = st.pop()
                cp.append((cy, cx))
                for ddy in (-1, 0, 1):
                    for ddx in (-1, 0, 1):
                        ny_, nx_ = cy + ddy, cx + ddx
                        if 0 <= ny_ < Hh and 0 <= nx_ < Ww and open_m[ny_, nx_] and not vis[ny_, nx_]:
                            vis[ny_, nx_] = True
                            st.append((ny_, nx_))
            if len(cp) < 60:
                continue
            a = np.array(cp)
            zv = Zs[a[:, 0]]
            yv = Ys[a[:, 1]]
            y0, y1, z0, z1 = float(yv.min()), float(yv.max()), float(zv.min()), float(zv.max())
            if (y1 - y0) < 2.5 and (z1 - z0) < 2.5:
                continue
            boxes.append({"yc": round(0.5 * (y0 + y1), 2), "zc": round(0.5 * (z0 + z1), 2), "w": round(y1 - y0, 2), "h": round(z1 - z0, 2), "z0": round(z0, 2), "z1": round(z1, 2), "y0": round(y0, 2), "y1": round(y1, 2), "area": round(len(cp) * 0.04, 1)})

ports_b = sorted([b for b in boxes if b["z1"] < 11.0 and b["w"] > 6.0], key=lambda b: b["yc"])
vents_b = sorted([b for b in boxes if b["z0"] > 10.0 and b["z1"] < 20.5 and b["y0"] > 14.0 and b["area"] > 3.0], key=lambda b: b["yc"])
print("Port bracket holes:", ports_b)
print("Vent openings:", vents_b)

ov = im_it.copy()
d = ImageDraw.Draw(ov)


def px_pt(Y, Z):
    v = H_br @ np.array([Y, Z, 1.0])
    return (float(v[0] / v[2]), float(v[1] / v[2]))


for b in ports_b:
    pts = [px_pt(b["yc"] + sy * b["w"] / 2, b["zc"] + sz * b["h"] / 2) for sy, sz in [(-1, -1), (1, -1), (1, 1), (-1, 1)]]
    d.polygon(pts, outline=(255, 0, 0), width=2)
for b in vents_b:
    pts = [px_pt(b["yc"] + sy * b["w"] / 2, b["zc"] + sz * b["h"] / 2) for sy, sz in [(-1, -1), (1, -1), (1, 1), (-1, 1)]]
    d.polygon(pts, outline=(0, 210, 0), width=2)
for Y, Z, _ in picked:
    cx, cy = px_pt(Y, Z)
    d.ellipse([cx - 9, cy - 9, cx + 9, cy + 9], outline=(0, 170, 255), width=2)
ov.save(OUT / "it21_mapped_boxes_overlay.jpg", quality=90)

br_data = {
    "plate_z_edges": plate_z_edges,
    "screws_yz": [[p[0], p[1]] for p in picked],
    "ports_bracket_holes": ports_b,
    "vent_boxes": vents_b,
    "cutout_z_band": [z_min_c, z_max_c],
}
(OUT / "bracket_main_measured.json").write_text(json.dumps(br_data, indent=2), encoding="utf-8")
np.save(OUT / "H_bracket_clean2.npy", H_br)
np.save(OUT / "H_bp_pcb_anchored.npy", H_bp)
print("Saved all to", OUT)
