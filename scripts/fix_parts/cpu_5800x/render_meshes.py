import sys
sys.dont_write_bytecode = True
import os
import json
import math
import numpy as np
from PIL import Image

WORK = r"C:/Users/pqcmm/AppData/Local/Temp/cpu_5800x_work"
NPZ = os.path.join(WORK, "reopen_meshes.npz")
META = os.path.join(WORK, "verify_meshes_meta.json")

d = np.load(NPZ)
verts = d["verts"].astype(np.float64)
tris = d["tris"].astype(np.int32)
tri_cols = d["tri_colors"].astype(np.float64)

meta = json.load(open(META, encoding="utf-8")) if os.path.exists(META) else {}
ranges = meta.get("feature_mesh_ranges", {})


def make_basis(toward_cam, up_hint):
    t = np.array(toward_cam, dtype=float)
    t /= np.linalg.norm(t)
    uh = np.array(up_hint, dtype=float)
    u = uh - np.dot(uh, t) * t
    u /= np.linalg.norm(u)
    r = np.cross(u, t)
    r /= np.linalg.norm(r)
    return r, u, t


def render(name, r, u, toward_cam, W=1000, H=1000, center=(79.7, 107.7, 35.5), view_width=43.0, mask=None):
    r = np.array(r, dtype=float)
    u = np.array(u, dtype=float)
    toward_cam = np.array(toward_cam, dtype=float)
    center = np.array(center, dtype=float)
    scale = W / view_width

    p = verts - center
    px = W * 0.5 + (p @ r) * scale
    py = H * 0.5 - (p @ u) * scale
    depth = -(p @ toward_cam)

    img = np.full((H, W, 3), (32, 34, 38), dtype=np.uint8)
    zbuf = np.full((H, W), np.inf, dtype=np.float64)

    v0 = verts[tris[:, 0]]
    v1 = verts[tris[:, 1]]
    v2 = verts[tris[:, 2]]
    fn = np.cross(v1 - v0, v2 - v0)
    fn_norm = np.linalg.norm(fn, axis=1)
    fn_norm[fn_norm < 1e-12] = 1.0
    fn = fn / fn_norm[:, None]
    L = toward_cam * 0.88 + u * 0.30 - r * 0.25
    L /= np.linalg.norm(L)
    shade = np.clip((fn @ L) * 0.72 + 0.32, 0.2, 1.05)
    cols = np.clip(tri_cols * shade[:, None] * 255.0, 0, 255).astype(np.uint8)

    tidx = np.where(mask)[0] if mask is not None else np.arange(len(tris))
    drawn = 0
    for ti in tidx:
        a, b, c = tris[ti]
        x0, x1, x2 = px[a], px[b], px[c]
        y0, y1, y2 = py[a], py[b], py[c]
        z0, z1, z2 = depth[a], depth[b], depth[c]
        xmin = max(0, int(math.floor(min(x0, x1, x2))))
        xmax = min(W - 1, int(math.ceil(max(x0, x1, x2))))
        ymin = max(0, int(math.floor(min(y0, y1, y2))))
        ymax = min(H - 1, int(math.ceil(max(y0, y1, y2))))
        if xmin > xmax or ymin > ymax:
            continue
        den = (y1 - y2) * (x0 - x2) + (x2 - x1) * (y0 - y2)
        if abs(den) < 1e-9:
            continue
        xs = np.arange(xmin, xmax + 1) + 0.5
        ys = np.arange(ymin, ymax + 1) + 0.5
        gx, gy = np.meshgrid(xs, ys)
        w0 = ((y1 - y2) * (gx - x2) + (x2 - x1) * (gy - y2)) / den
        w1 = ((y2 - y0) * (gx - x2) + (x0 - x2) * (gy - y2)) / den
        w2 = 1.0 - w0 - w1
        inside = (w0 >= -1e-6) & (w1 >= -1e-6) & (w2 >= -1e-6)
        if not np.any(inside):
            continue
        zz = w0 * z0 + w1 * z1 + w2 * z2
        sub_z = zbuf[ymin:ymax + 1, xmin:xmax + 1]
        upd = inside & (zz < sub_z)
        if np.any(upd):
            sub_z[upd] = zz[upd]
            img[ymin:ymax + 1, xmin:xmax + 1][upd] = cols[ti]
            drawn += 1
    out = os.path.join(WORK, name)
    Image.fromarray(img).save(out)
    return {"path": out, "triangles_rasterized": int(drawn)}


outputs = {}
# 1. Straight orthographic view of IHS marking face from world Z < 34.6 looking toward +Z
r1, u1, t1 = make_basis((0, 0, -1), (0, -1, 0))
outputs["full_front_minusZ"] = render("render_full_front_minusZ.png", r1, u1, t1, W=1050, H=1050, center=(79.7, 107.7, 34.6), view_width=43.0)

# 2. Oblique view from below-front-left of installed CPU showing IHS bevel, gold triangle, SMD rim and substrate chamfer
r2, u2, t2 = make_basis((-0.42, -0.55, -1.0), (0, -1, 0))
outputs["oblique_ihs"] = render("render_oblique_ihs.png", r2, u2, t2, W=1150, H=1000, center=(79.7, 107.7, 35.6), view_width=47.0)

# 3. Oblique close-up from below-right showing RYZEN and 7-line block at angle
r3, u3, t3 = make_basis((0.35, -0.45, -1.0), (0, -1, 0))
outputs["oblique_ihs_right"] = render("render_oblique_ihs_right.png", r3, u3, t3, W=1100, H=1000, center=(79.7, 107.7, 34.7), view_width=41.0)

# 4. Substrate + SMD rim + gold triangles with IHS & laser hidden, from IHS side (-Z)
hide_ihs = np.ones(len(tris), dtype=bool)
for nm in ["IHS", "Laser_Marks_Inlay", "Laser_DataMatrix_Inlay"]:
    if nm in ranges:
        rr = ranges[nm]
        hide_ihs[rr["tri_start"]:rr["tri_end"]] = False
r4, u4, t4 = make_basis((-0.3, -0.3, -1.0), (0, -1, 0))
outputs["substrate_smd_gold_from_minusZ"] = render("render_substrate_smd_gold.png", r4, u4, t4, W=1050, H=1050, center=(79.7, 107.7, 36.9), view_width=42.5, mask=hide_ihs)

# 5. Back (pin-side substrate) view from world Z > 38.18 looking toward -Z
r5, u5, t5 = make_basis((0, 0, 1), (0, -1, 0))
outputs["back_side_plusZ"] = render("render_back_side_plusZ.png", r5, u5, t5, W=900, H=900, center=(79.7, 107.7, 38.15), view_width=42.5)

with open(os.path.join(WORK, "render_outputs.json"), "w", encoding="utf-8") as f:
    json.dump(outputs, f, indent=2)
print(json.dumps(outputs, indent=2))
