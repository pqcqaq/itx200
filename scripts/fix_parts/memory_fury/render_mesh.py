# -*- coding: utf-8 -*-
"""Render exported mesh JSON to shaded PNG views using numpy z-buffer (system python)."""
import json
import os
import sys
sys.dont_write_bytecode = True
import numpy as np
from PIL import Image, ImageDraw

TMP = os.environ.get("TEMP", r"C:/Users/pqcmm/AppData/Local/Temp")
MESH_JSON = os.path.join(TMP, "mem_fury_mesh.json")


def look_at(cam_dir, up=(0, 0, 1)):
    # cam_dir: direction FROM camera TO target
    f = np.array(cam_dir, dtype=np.float64)
    f /= np.linalg.norm(f)
    u = np.array(up, dtype=np.float64)
    r = np.cross(f, u)
    r /= np.linalg.norm(r)
    u2 = np.cross(r, f)
    return r, u2, f


def render(features, view_name, cam_dir, up, width=2000, height=800, scale=None, margin=60, bg=(245, 246, 248)):
    r, u, f = look_at(cam_dir, up)
    # collect projected triangles and world normals
    all_pts = []
    tri_list = []
    col_list = []
    for feat in features:
        verts = np.array(feat["verts"], dtype=np.float64).reshape(-1, 3)
        tris = np.array(feat["tris"], dtype=np.int32).reshape(-1, 3)
        base_col = np.array(feat["color"], dtype=np.float64)
        # project
        px = verts @ r
        py = verts @ u
        pz = verts @ f  # larger = further away from camera
        proj = np.stack([px, py, pz], axis=1)
        all_pts.append(proj)
        tverts = proj[tris]  # (N,3,3)
        tri_list.append(tverts)
        # world-space normal for lighting (compute from original verts)
        wv = verts[tris]
        n = np.cross(wv[:, 1] - wv[:, 0], wv[:, 2] - wv[:, 0])
        nl = np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
        n = n / nl
        # lighting: key light from upper-left-front relative to camera, plus ambient
        light_dir = -f * 0.75 + u * 0.55 - r * 0.35
        light_dir /= np.linalg.norm(light_dir)
        ndotl = np.abs(n @ light_dir)
        # metallic specular highlight from half vector
        view_dir = -f
        half_v = light_dir + view_dir
        half_v /= np.linalg.norm(half_v)
        spec = np.clip(n @ half_v, 0, 1) ** 24 * 0.28
        shade = 0.38 + 0.68 * ndotl
        cols = np.clip(base_col[None, :] * shade[:, None] + spec[:, None], 0.0, 1.0)
        col_list.append((cols * 255).astype(np.uint8))

    P = np.concatenate(all_pts, axis=0)
    T = np.concatenate(tri_list, axis=0)
    C = np.concatenate(col_list, axis=0)

    xmin, ymin = P[:, 0].min(), P[:, 1].min()
    xmax, ymax = P[:, 0].max(), P[:, 1].max()
    spanx, spany = xmax - xmin, ymax - ymin
    s = min((width - 2 * margin) / spanx, (height - 2 * margin) / spany) if scale is None else scale

    sx = (T[:, :, 0] - (xmin + xmax) * 0.5) * s + width * 0.5
    sy = height * 0.5 - (T[:, :, 1] - (ymin + ymax) * 0.5) * s
    sz = T[:, :, 2]

    zbuf = np.full((height, width), np.inf, dtype=np.float64)
    img = np.empty((height, width, 3), dtype=np.uint8)
    img[:] = np.array(bg, dtype=np.uint8)

    # Painter order pre-sort helps skip nothing in zbuffer but irrelevant; pure zbuffer loop
    for i in range(len(T)):
        x0, x1, x2 = sx[i, 0], sx[i, 1], sx[i, 2]
        y0, y1, y2 = sy[i, 0], sy[i, 1], sy[i, 2]
        z0, z1, z2 = sz[i, 0], sz[i, 1], sz[i, 2]
        ix0 = max(int(np.floor(min(x0, x1, x2))), 0)
        ix1 = min(int(np.ceil(max(x0, x1, x2))), width - 1)
        iy0 = max(int(np.floor(min(y0, y1, y2))), 0)
        iy1 = min(int(np.ceil(max(y0, y1, y2))), height - 1)
        if ix1 < ix0 or iy1 < iy0:
            continue
        denom = (y1 - y2) * (x0 - x2) + (x2 - x1) * (y0 - y2)
        if abs(denom) < 1e-9:
            continue
        xs = np.arange(ix0, ix1 + 1) + 0.5
        ys = np.arange(iy0, iy1 + 1) + 0.5
        gx, gy = np.meshgrid(xs, ys)
        w0 = ((y1 - y2) * (gx - x2) + (x2 - x1) * (gy - y2)) / denom
        w1 = ((y2 - y0) * (gx - x2) + (x0 - x2) * (gy - y2)) / denom
        w2 = 1.0 - w0 - w1
        mask = (w0 >= -1e-6) & (w1 >= -1e-6) & (w2 >= -1e-6)
        if not mask.any():
            continue
        zz = w0 * z0 + w1 * z1 + w2 * z2
        sub_z = zbuf[iy0:iy1 + 1, ix0:ix1 + 1]
        upd = mask & (zz < sub_z)
        sub_z[upd] = zz[upd]
        sub_img = img[iy0:iy1 + 1, ix0:ix1 + 1]
        sub_img[upd] = C[i]

    im = Image.fromarray(img)
    dr = ImageDraw.Draw(im)
    dr.text((16, 12), f"{view_name}  (width {spanx:.2f} mm x height {spany:.2f} mm)", fill=(30, 30, 30))
    out = os.path.join(TMP, f"mem_fury_preview_{view_name}.png")
    im.save(out)
    print("saved", out)


def main():
    data = json.load(open(MESH_JSON, encoding="utf-8"))
    feats = data["features"]
    # 1. Front view: camera on -Y looking +Y, up +Z -> screen right +X
    render(feats, "front", cam_dir=(0, 1, 0), up=(0, 0, 1), width=2200, height=700)
    # 2. Perspective-like oblique: camera at (-0.55, -1.0, +0.75) relative direction -> looking (+0.55, +1.0, -0.75)
    render(feats, "persp", cam_dir=(0.55, 1.0, -0.85), up=(0, 0, 1), width=2200, height=1050)
    # 3. Back view: camera at +Y looking -Y, up +Z -> screen right -X
    render(feats, "back", cam_dir=(0, -1, 0), up=(0, 0, 1), width=2200, height=700)


if __name__ == "__main__":
    main()
