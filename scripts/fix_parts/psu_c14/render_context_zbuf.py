import sys
sys.dont_write_bytecode = True
import os
import json
import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))


def render_zbuf(groups, cam_dir, up, out_path, target, span, W=1200, H=950):
    z = np.array(cam_dir, dtype=float)
    z /= np.linalg.norm(z)
    up = np.array(up, dtype=float)
    x = np.cross(up, z)
    x /= np.linalg.norm(x)
    y = np.cross(z, x)
    y /= np.linalg.norm(y)

    target = np.array(target, dtype=float)
    scale = min(W, H) / span
    zbuf = np.full((H, W), -1e30, dtype=np.float64)
    img = np.full((H, W, 3), [235, 238, 242], dtype=np.uint8)

    light1 = np.array([0.3, 0.65, 0.7]); light1 /= np.linalg.norm(light1)
    light2 = np.array([-0.5, -0.4, 0.6]); light2 /= np.linalg.norm(light2)

    for g in groups:
        vs = np.array(g["mesh"]["verts"], dtype=float)
        ts = g["mesh"]["tris"]
        if len(vs) == 0 or len(ts) == 0:
            continue
        rel = vs - target
        px = W * 0.5 + (rel @ x) * scale
        py = H * 0.5 - (rel @ y) * scale
        pz = rel @ z
        base = np.array(g["color"], dtype=float)
        for a, b, c in ts:
            va, vb, vc = vs[a], vs[b], vs[c]
            n = np.cross(vb - va, vc - va)
            nl = np.linalg.norm(n)
            if nl < 1e-12:
                continue
            n /= nl
            nn = n if np.dot(n, z) >= 0 else -n
            diff = max(0.0, float(np.dot(nn, light1))) * 0.62 + max(0.0, float(np.dot(nn, light2))) * 0.22
            amb = 0.30 if g["name"] != "shroud_body" else 0.35
            k = min(1.2, amb + diff)
            rgb = base * k
            if g["name"] == "shroud_body":
                rgb = np.minimum(255, rgb * 2.4)
            rgb = tuple(int(min(255, max(0, v))) for v in rgb)

            xs = [px[a], px[b], px[c]]
            ys = [py[a], py[b], py[c]]
            zs = [pz[a], pz[b], pz[c]]
            x0 = max(0, int(np.floor(min(xs))))
            x1 = min(W - 1, int(np.ceil(max(xs))))
            y0 = max(0, int(np.floor(min(ys))))
            y1 = min(H - 1, int(np.ceil(max(ys))))
            if x1 < x0 or y1 < y0:
                continue
            den = (ys[1] - ys[2]) * (xs[0] - xs[2]) + (xs[2] - xs[1]) * (ys[0] - ys[2])
            if abs(den) < 1e-9:
                continue
            yy, xx = np.mgrid[y0:y1 + 1, x0:x1 + 1]
            xx = xx + 0.5
            yy = yy + 0.5
            w0 = ((ys[1] - ys[2]) * (xx - xs[2]) + (xs[2] - xs[1]) * (yy - ys[2])) / den
            w1 = ((ys[2] - ys[0]) * (xx - xs[2]) + (xs[0] - xs[2]) * (yy - ys[2])) / den
            w2 = 1.0 - w0 - w1
            mask = (w0 >= -1e-5) & (w1 >= -1e-5) & (w2 >= -1e-5)
            if not mask.any():
                continue
            zz = w0 * zs[0] + w1 * zs[1] + w2 * zs[2]
            sub_z = zbuf[y0:y1 + 1, x0:x1 + 1]
            upd = mask & (zz > sub_z)
            sub_z[upd] = zz[upd]
            img[y0:y1 + 1, x0:x1 + 1][upd] = rgb

    Image.fromarray(img).save(out_path)


def main():
    with open(os.path.join(HERE, "preview_mesh.json")) as f:
        groups = json.load(f)["groups"]
    gmap = {g["name"]: g for g in groups}
    # For clean context view from outside, drop psu_shell (hidden behind case frame anyway)
    ext = [gmap["shroud_body"], gmap["blades"], gmap["psu_screws"], gmap["case_frame"]]
    render_zbuf(ext, [0.0, 1.0, 0.0], [0, 0, 1], os.path.join(HERE, "ctx_outside_ortho.png"), [180, 197, 76], 52)
    render_zbuf(ext, [-0.5, 1.4, 0.55], [0, 0, 1], os.path.join(HERE, "ctx_outside_iso.png"), [180, 197, 76], 58)

    # Inside view: exclude case_frame, include psu_shell
    ins = [gmap["shroud_body"], gmap["blades"], gmap["psu_shell"], gmap["psu_screws"]]
    render_zbuf(ins, [-0.45, -1.0, 0.35], [0, 0, 1], os.path.join(HERE, "ctx_inside_iso.png"), [180, 192, 76], 64)
    print("zbuf renders ok")


main()
