import sys
sys.dont_write_bytecode = True
import os
import json
import math
import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))


def render(groups, cam_dir, up, out_path, target=None, span=None, W=1100, H=850):
    z = np.array(cam_dir, dtype=float)
    z /= np.linalg.norm(z)  # direction from object toward camera
    up = np.array(up, dtype=float)
    x = np.cross(up, z)
    x /= np.linalg.norm(x)
    y = np.cross(z, x)
    y /= np.linalg.norm(y)

    all_p = []
    tris_proj = []
    for g in groups:
        vs = np.array(g["mesh"]["verts"], dtype=float)
        ts = g["mesh"]["tris"]
        if len(vs) == 0 or len(ts) == 0:
            continue
        all_p.append(vs)
        tris_proj.append((g["name"], g["color"], vs, ts))

    if target is None:
        cat = np.concatenate(all_p, axis=0)
        target = cat.mean(axis=0)
    else:
        target = np.array(target, dtype=float)

    # Project all vertices
    items = []
    all_u = []
    all_v = []
    for name, color, vs, ts in tris_proj:
        rel = vs - target
        px = rel @ x
        py = rel @ y
        pz = rel @ z
        all_u.extend(px.tolist())
        all_v.extend(py.tolist())
        items.append((name, color, vs, ts, px, py, pz))

    if span is None:
        span = max(max(all_u) - min(all_u), max(all_v) - min(all_v)) * 1.12
    scale = min(W, H) / span
    cu = (max(all_u) + min(all_u)) * 0.5
    cv = (max(all_v) + min(all_v)) * 0.5

    # Collect triangles with depth & shading
    light1 = np.array([0.3, 0.6, 0.75]); light1 /= np.linalg.norm(light1)
    light2 = np.array([-0.6, -0.3, 0.4]); light2 /= np.linalg.norm(light2)
    draw_tris = []
    for name, color, vs, ts, px, py, pz in items:
        base = np.array(color, dtype=float)
        for a, b, c in ts:
            va, vb, vc = vs[a], vs[b], vs[c]
            n = np.cross(vb - va, vc - va)
            nl = np.linalg.norm(n)
            if nl < 1e-12:
                continue
            n /= nl
            # two-sided shading (orient normal toward camera side for lighting consistency)
            nn = n if np.dot(n, z) >= 0 else -n
            diff = max(0.0, float(np.dot(nn, light1))) * 0.65 + max(0.0, float(np.dot(nn, light2))) * 0.2
            amb = 0.28 if name != "shroud_body" else 0.42
            k = min(1.25, amb + diff)
            rgb = tuple(int(min(255, max(0, c0 * k))) for c0 in base)
            # slight brightness lift for very dark plastic so details are visible
            if name == "shroud_body":
                rgb = tuple(min(255, int(v * 2.6)) for v in rgb)
            zavg = (pz[a] + pz[b] + pz[c]) / 3.0
            sx = [W * 0.5 + (px[i] - cu) * scale for i in (a, b, c)]
            sy = [H * 0.5 - (py[i] - cv) * scale for i in (a, b, c)]
            draw_tris.append((zavg, sx, sy, rgb))

    draw_tris.sort(key=lambda t: t[0])
    im = Image.new("RGB", (W, H), (235, 238, 242))
    dr = ImageDraw.Draw(im)
    for _, sx, sy, rgb in draw_tris:
        dr.polygon(list(zip(sx, sy)), fill=rgb)
    im.save(out_path)


def main():
    with open(os.path.join(HERE, "preview_mesh.json")) as f:
        groups = json.load(f)["groups"]
    gmap = {g["name"]: g for g in groups}
    c14_groups = [gmap["shroud_body"], gmap["blades"]]

    # 1. Front view from outside (+Y looking -Y): screen up = +Z, screen right = -X
    render(c14_groups, [0, 1, 0], [0, 0, 1], os.path.join(HERE, "preview_front_from_outside.png"), target=[180, 192, 73.95], span=38)
    # 2. 3/4 isometric view from outside rear (+Y, +X or -X, +Z)
    render(c14_groups, [-0.8, 1.6, 0.9], [0, 0, 1], os.path.join(HERE, "preview_iso_outside.png"), target=[180, 190, 74], span=42)
    # 3. Side/section-like oblique view from side showing pin lengths inside shroud
    render(c14_groups, [-1.0, 0.85, 0.35], [0, 0, 1], os.path.join(HERE, "preview_iso_side_pins.png"), target=[180, 190, 74], span=44)
    # 4. Context view with PSU shell, screws and Case_Frame rear panel (cutaway from +Y)
    ctx_groups = [gmap["shroud_body"], gmap["blades"], gmap["psu_screws"], gmap["case_frame"]]
    render(ctx_groups, [0.25, 1.0, 0.35], [0, 0, 1], os.path.join(HERE, "preview_context_case_rear.png"), target=[180, 197, 75], span=62)
    # 5. Context view from inside PSU (-Y side) showing P000 hole & body pass-through
    ctx_in = [gmap["shroud_body"], gmap["blades"], gmap["psu_shell"], gmap["psu_screws"]]
    render(ctx_in, [0.4, -1.0, 0.45], [0, 0, 1], os.path.join(HERE, "preview_context_inside_psu.png"), target=[180, 190, 76], span=80)
    print("rendered previews ok")


main()
