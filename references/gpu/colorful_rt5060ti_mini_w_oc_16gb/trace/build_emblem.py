import sys
import json
import math
import numpy as np
from PIL import Image, ImageDraw

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

BASE = "references/gpu/colorful_rt5060ti_mini_w_oc_16gb"
OUT = f"{BASE}/trace"
SRC_REL = "expreview_hi1200/fan_front_logo_closeup.jpg"

im = Image.open(f"{BASE}/{SRC_REL}").convert("RGB")
g = np.asarray(im.convert("L"), dtype=float)

# Recompute identical ellipse rectification mapping (rect px -> original image px)
cx0, cy0 = 604.0, 372.0
ys, xs = np.where(g < 95)
r = np.hypot(xs - cx0, ys - cy0)
sel = (r > 130) & (r < 178)
px, py = xs[sel].astype(float), ys[sel].astype(float)
Dmat = np.column_stack([px * px, px * py, py * py, px, py])
coef, *_ = np.linalg.lstsq(Dmat, np.ones_like(px), rcond=None)
A, B, C, D, E = coef
F = -1.0
M = np.array([[2 * A, B], [B, 2 * C]])
center = np.linalg.solve(M, np.array([-D, -E]))
cx, cy = float(center[0]), float(center[1])
Fc = A * cx * cx + B * cx * cy + C * cy * cy + D * cx + E * cy + F
Q = np.array([[A, B / 2], [B / 2, C]]) / (-Fc)
evals, evecs = np.linalg.eigh(Q)
if np.linalg.det(evecs) < 0:
    evecs[:, 0] *= -1
S_rect = 120.0
L = S_rect * np.diag(np.sqrt(evals)) @ evecs.T  # rect_delta = L @ (in_delta)

# Rectified coordinates of emblem strokes (X right, Y down in 400x400 rect image)
polys_rect = [
    # 0: top-left slanted bar (above top blade)
    [(203, 143), (257, 107), (263, 111), (208, 148)],
    # 1: top long blade pointing right
    [(146, 169), (231, 143.5), (264, 150.5), (180, 178.5), (151, 178)],
    # 2: upper-left slanted narrow quad
    [(143, 172.5), (150, 175), (142, 200), (134.5, 198.5)],
    # 3: upper-middle small quad
    [(152, 180), (174, 185), (164, 192), (146, 198)],
    # 4: lower-left tapering sliver
    [(133.5, 204), (141.5, 202), (148.5, 249), (144.5, 249)],
    # 5: big left-bottom quad
    [(147, 200), (172, 195), (169, 236), (165, 241), (153, 249.5)],
    # 6: left-bottom '<' chevron (triangular bent polyline)
    [(128.5, 196.5), (102.5, 215.0), (139.0, 245.0), (143.0, 240.0), (108.5, 218.0), (131.5, 200.5)],
    # 7: second right-pointing blade
    [(201, 187.5), (257, 162), (267, 162), (268, 167), (238, 191), (199, 190)],
    # 8: middle-right quad above diagonal bars
    [(200, 193), (237, 192), (237, 200.7), (200, 223.5)],
    # 9: main long diagonal bar
    [(162, 249.2), (242, 199), (242, 209.5), (162, 259.7)],
    # 10: lower thin parallel diagonal strip
    [(177, 254.2), (231, 220.7), (231, 225.5), (177, 259.0)],
    # 11: bottom separate slanted slash bar
    [(165, 263), (173, 263), (228, 305), (219, 305)],
]

# Inner thin broken ring in rect coords
ring_cx_rect, ring_cy_rect = 198.6, 197.5
ring_r_in_rect, ring_r_out_rect = 94.8, 98.8
# Outer sticker rim full ring in rect coords
outer_cx_rect, outer_cy_rect = 199.81, 199.89
outer_r_in_rect, outer_r_out_rect = 117.8, 122.2

all_pts = np.array([p for poly in polys_rect for p in poly], dtype=float)
xmin, ymin = all_pts[:, 0].min(), all_pts[:, 1].min()
xmax, ymax = all_pts[:, 0].max(), all_pts[:, 1].max()
cx_m = 0.5 * (xmin + xmax)
cy_m = 0.5 * (ymin + ymax)
scale = 20.0 / (xmax - xmin)  # units per rect px (isotropic!)


def to_norm(pt):
    x = (pt[0] - cx_m) * scale
    y = -(pt[1] - cy_m) * scale  # flip image Y down to math Y up
    return [round(float(x), 3), round(float(y), 3)]


def ccw(poly):
    area = 0.0
    n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        area += x1 * y2 - x2 * y1
    return poly if area > 0 else poly[::-1]


norm_polys = [ccw([to_norm(p) for p in poly]) for poly in polys_rect]

rings_norm = [
    {
        "cx": round((ring_cx_rect - cx_m) * scale, 3),
        "cy": round(-(ring_cy_rect - cy_m) * scale, 3),
        "r_out": round(ring_r_out_rect * scale, 3),
        "r_in": round(ring_r_in_rect * scale, 3),
        "start_deg": 68.3,
        "end_deg": 181.2,
        "label": "inner_thin_ring_arc_left_top",
    },
    {
        "cx": round((ring_cx_rect - cx_m) * scale, 3),
        "cy": round(-(ring_cy_rect - cy_m) * scale, 3),
        "r_out": round(ring_r_out_rect * scale, 3),
        "r_in": round(ring_r_in_rect * scale, 3),
        "start_deg": 194.2,
        "end_deg": 414.5,
        "label": "inner_thin_ring_arc_bottom_right",
    },
    {
        "cx": round((outer_cx_rect - cx_m) * scale, 3),
        "cy": round(-(outer_cy_rect - cy_m) * scale, 3),
        "r_out": round(outer_r_out_rect * scale, 3),
        "r_in": round(outer_r_in_rect * scale, 3),
        "start_deg": 0.0,
        "end_deg": 360.0,
        "label": "outer_sticker_rim_closed_ring",
    },
]

data = {
    "units": "normalized_overall_width_20_units",
    "unit_scale_note": "multiply by desired overall width in mm / 20.0",
    "polygons": norm_polys,
    "rings": rings_norm,
    "source_image": SRC_REL,
    "notes": (
        "Origin (0,0) is the bounding-box center of the 12 solid emblem stroke polygons; "
        "overall polygon width spans exactly X in [-10, +10] (20 units). "
        "Y is scaled isotropically with X and points up (math Y up); angles are in math convention "
        "(0 deg = +X, 90 deg = +Y, CCW positive). Each ring spans CCW from start_deg to end_deg "
        "(end_deg=414.5 means 54.5 deg + 360 deg, directly usable as FreeCAD angle2). "
        "Rings 1 and 2 (labels inner_thin_ring_arc_*) are the two open arc segments of ONE thin decorative ring "
        "(r_in=11.456, r_out=11.94, centerline r_mid=11.698 in these normalized units; two gaps of 13.8 deg at [54.5, 68.3] deg and "
        "13.0 deg at [181.2, 194.2] deg). Ring 3 is the closed outer rim/groove circle of the round hub sticker "
        "(kept for reference; omit if only inner emblem ring is wanted). "
        "All polygons are simple, non-self-intersecting, CCW in math XY, with 4-6 vertices, ready for Part.Face extrusion."
    ),
}

with open(f"{OUT}/igame_emblem_polys.json", "w", encoding="utf-8") as f:
    json.dump(data, f, ensure_ascii=False, indent=2)

print(f"polys={len(norm_polys)} rings={len(rings_norm)} scale(units/rectpx)={scale:.5f}")
print(f"X norm range: {min(p[0] for poly in norm_polys for p in poly):.2f}..{max(p[0] for poly in norm_polys for p in poly):.2f}")
for i, poly in enumerate(norm_polys):
    xs_p = [p[0] for p in poly]; ys_p = [p[1] for p in poly]
    print(f"  poly {i}: n={len(poly)} X[{min(xs_p):.2f},{max(xs_p):.2f}] Y[{min(ys_p):.2f},{max(ys_p):.2f}]")

# Overlay on ORIGINAL image local crop: map rect coords -> original image coords
# rect (xr, yr): in = L^{-1} @ (rect - (200,200)) + (cx, cy)
Linv = np.linalg.inv(L)


def rect_to_orig(xr, yr):
    d = Linv @ np.array([xr - 200.0, yr - 200.0])
    return (float(cx + d[0]), float(cy + d[1]))


def ring_sector_poly(rng, n=160):
    a1 = math.radians(rng["start_deg"])
    a2 = math.radians(rng["end_deg"])
    pts_out = []
    # convert normalized ring coords back to rect coords to sample, then to orig
    # norm x = (xr - cx_m)*scale => xr = norm_x/scale + cx_m ; yr = -norm_y/scale + cy_m
    for r in [rng["r_out"], rng["r_in"]]:
        pass
    angs = np.linspace(a1, a2, n)
    outer_pts = []
    inner_pts = []
    for th in angs:
        xno = rng["cx"] + rng["r_out"] * math.cos(th)
        yno = rng["cy"] + rng["r_out"] * math.sin(th)
        xni = rng["cx"] + rng["r_in"] * math.cos(th)
        yni = rng["cy"] + rng["r_in"] * math.sin(th)
        outer_pts.append(rect_to_orig(xno / scale + cx_m, -yno / scale + cy_m))
        inner_pts.append(rect_to_orig(xni / scale + cx_m, -yni / scale + cy_m))
    return outer_pts, inner_pts


# Draw high-res overlay: crop original around sticker (x 440..770, y 225..550), scale 4x
ox0, oy0, ox1, oy1 = 440, 225, 770, 550
z = 4
crop = im.crop((ox0, oy0, ox1, oy1)).resize(((ox1 - ox0) * z, (oy1 - oy0) * z), Image.Resampling.LANCZOS).convert("RGBA")

ov = Image.new("RGBA", crop.size, (0, 0, 0, 0))
od = ImageDraw.Draw(ov)
for poly in polys_rect:
    orig_pts = [rect_to_orig(x, y) for x, y in poly]
    pp = [((x - ox0) * z, (y - oy0) * z) for x, y in orig_pts]
    od.polygon(pp, fill=(255, 0, 0, 95), outline=(255, 0, 0, 255), width=3)

for idx, rng in enumerate(rings_norm):
    outer_pts, inner_pts = ring_sector_poly(rng, n=200)
    col = (0, 170, 0, 210) if idx < 2 else (0, 110, 255, 200)
    o_pp = [((x - ox0) * z, (y - oy0) * z) for x, y in outer_pts]
    i_pp = [((x - ox0) * z, (y - oy0) * z) for x, y in inner_pts]
    od.line(o_pp, fill=col, width=3)
    od.line(i_pp, fill=col, width=3)
    od.line([o_pp[0], i_pp[0]], fill=col, width=3)
    od.line([o_pp[-1], i_pp[-1]], fill=col, width=3)

comp = Image.alpha_composite(crop, ov).convert("RGB")
comp.save(f"{OUT}/igame_emblem_overlay.png")

# Also build side-by-side comparison (original crop left, overlay right) at same scale
side = Image.new("RGB", (comp.width * 2 + 30, comp.height), (255, 255, 255))
side.paste(crop.convert("RGB"), (0, 0))
side.paste(comp, (comp.width + 30, 0))
side.save(f"{OUT}/igame_emblem_overlay_sidebyside.png")
print("saved overlays")
