import sys
import numpy as np
from PIL import Image, ImageDraw
from pathlib import Path

WORK = Path(r"C:/Users/pqcmm/AppData/Local/Temp/pcie_riser_work")
OUT_DIR = Path(r"D:/Develop/Projects/computer cases/ITX200_AORUS_PROJECT/scripts/fix_parts/pcie_riser/previews")
OUT_DIR.mkdir(parents=True, exist_ok=True)


def normalize(v):
    v = np.asarray(v, dtype=np.float64)
    n = np.linalg.norm(v)
    return v / n if n > 1e-12 else v


def render_view(meshes, cam_dir, up_hint, out_path, size=(1100, 1000), bg=(232, 236, 243), pad=1.06, light_dir=None):
    # cam_dir: direction FROM target TO camera (so camera looks along -cam_dir)
    f = normalize(cam_dir)
    up = normalize(up_hint)
    r = normalize(np.cross(up, f))
    # screen x = r, screen y (up) = u = f x r
    u = normalize(np.cross(f, r))

    verts_list = []
    tris_list = []
    cols_list = []
    voff = 0
    for v, t, c in meshes:
        if len(t) == 0:
            continue
        verts_list.append(v.astype(np.float64))
        tris_list.append(t.astype(np.int64) + voff)
        voff += len(v)
        cols_list.append(c.astype(np.float64))
    V_all = np.vstack(verts_list)
    T_all = np.vstack(tris_list)
    C_all = np.vstack(cols_list)

    # project all vertices to camera coords
    P_x = V_all @ r
    P_y = V_all @ u
    P_z = V_all @ f  # larger = closer to camera

    tri_v = T_all  # (M, 3)
    x0 = P_x[tri_v[:, 0]]
    x1 = P_x[tri_v[:, 1]]
    x2 = P_x[tri_v[:, 2]]
    y0 = P_y[tri_v[:, 0]]
    y1 = P_y[tri_v[:, 1]]
    y2 = P_y[tri_v[:, 2]]
    zmean = (P_z[tri_v[:, 0]] + P_z[tri_v[:, 1]] + P_z[tri_v[:, 2]]) / 3.0

    # triangle normals in world
    p0 = V_all[T_all[:, 0]]
    p1 = V_all[T_all[:, 1]]
    p2 = V_all[T_all[:, 2]]
    nrm = np.cross(p1 - p0, p2 - p0)
    nl = np.linalg.norm(nrm, axis=1, keepdims=True)
    nrm = np.where(nl > 1e-12, nrm / np.maximum(nl, 1e-12), 0.0)

    # backface cull (normal facing camera has dot(nrm, f) > 0; keep also double-sided slight negative to be safe? use > -0.05)
    vis = (nrm @ f) > -0.02
    idx = np.nonzero(vis)[0]
    # sort back to front (increasing zmean -> draw far first)
    idx = idx[np.argsort(zmean[idx])]

    # lighting: key light from upper-left-front, rim from right to catch round wire flanks
    L1 = normalize(f * 0.65 + u * 0.65 - r * 0.45)
    L2 = normalize(f * 0.45 + u * 0.25 + r * 0.8)
    ndl1 = np.clip(nrm[idx] @ L1, 0.0, 1.0)
    ndl2 = np.clip(nrm[idx] @ L2, 0.0, 1.0)
    h1 = normalize(L1 + f)
    h2 = normalize(L2 + f)
    sp1 = np.clip(nrm[idx] @ h1, 0.0, 1.0) ** 55.0
    sp2 = np.clip(nrm[idx] @ h2, 0.0, 1.0) ** 35.0

    base_c = C_all[idx]
    is_dark = (base_c.mean(axis=1) < 0.25)[:, None]
    shade = 0.24 + 0.60 * ndl1 + 0.26 * ndl2
    spec_str = np.where(is_dark, 0.62, 0.36)
    spec_sum = (sp1 * 0.7 + sp2 * 0.5)[:, None] * spec_str
    rgb = base_c * shade[:, None] + spec_sum
    rgb = np.clip(rgb * 255.0, 0, 255).astype(np.uint8)

    # bounds of visible projected tris
    all_px = np.stack([x0, x1, x2], axis=1)[idx]
    all_py = np.stack([y0, y1, y2], axis=1)[idx]
    xmin, xmax = float(all_px.min()), float(all_px.max())
    ymin, ymax = float(all_py.min()), float(all_py.max())
    W, H = size
    spanx = max(xmax - xmin, 1e-3)
    spany = max(ymax - ymin, 1e-3)
    scale = min(W / (spanx * pad), H / (spany * pad))
    cx = 0.5 * (xmin + xmax)
    cy = 0.5 * (ymin + ymax)

    sx0 = (x0 - cx) * scale + W * 0.5
    sy0 = H * 0.5 - (y0 - cy) * scale
    sx1 = (x1 - cx) * scale + W * 0.5
    sy1 = H * 0.5 - (y1 - cy) * scale
    sx2 = (x2 - cx) * scale + W * 0.5
    sy2 = H * 0.5 - (y2 - cy) * scale

    img = Image.new("RGB", (W, H), bg)
    draw = ImageDraw.Draw(img)
    # Build polygon coord arrays in numpy for speed
    coords = np.stack([
        np.stack([sx0[idx], sy0[idx]], axis=1),
        np.stack([sx1[idx], sy1[idx]], axis=1),
        np.stack([sx2[idx], sy2[idx]], axis=1),
    ], axis=1)  # (M, 3, 2)

    # filter tiny degenerate on screen? draw all
    draw_poly = draw.polygon
    for k in range(len(idx)):
        c3 = coords[k]
        draw_poly([(float(c3[0, 0]), float(c3[0, 1])), (float(c3[1, 0]), float(c3[1, 1])), (float(c3[2, 0]), float(c3[2, 1]))], fill=(int(rgb[k, 0]), int(rgb[k, 1]), int(rgb[k, 2])))
    img.save(str(out_path))
    print("saved", out_path, "drawn tris", len(idx))


def main():
    rz = np.load(str(WORK / "riser_mesh.npz"))
    riser_mesh = (rz["v"], rz["t"], rz["c"])
    ctx = np.load(str(WORK / "ctx_mesh.npz"))
    ctx_mesh = (ctx["v"], ctx["t"], ctx["c"])

    # 1. Riser alone: view from front-left-top (-X, -Y?, +Z). Let's define view from -X side to see LOTES logo & silver bar & silkscreen
    # In world: LOTES logo on -X face (X~32.85); slot cavity opens +X; strands span Y 82..135.
    # Camera from (-0.55, -0.55, 0.63) looking toward +X,+Y,-Z? Let's render 4 angles.
    def crop_mesh(m, xmin, xmax, ymin, ymax, zmin, zmax):
        v, t, c = m
        p0 = v[t[:, 0]]
        keep = (p0[:, 0] > xmin) & (p0[:, 0] < xmax) & (p0[:, 1] > ymin) & (p0[:, 1] < ymax) & (p0[:, 2] > zmin) & (p0[:, 2] < zmax)
        return (v, t[keep], c[keep])

    rz_lotes = crop_mesh(riser_mesh, 15, 55, 50, 185, 50, 70)
    rz_male = crop_mesh(riser_mesh, 175, 199, 55, 162, 20, 50)

    render_view([riser_mesh], (-0.55, -0.55, 0.62), (0, 0, 1), OUT_DIR / "v1_iso_negX.png", size=(1000, 1100))
    render_view([riser_mesh], (-0.85, 0.25, 0.45), (0, 0, 1), OUT_DIR / "v2_negX_side.png", size=(1000, 1100))
    render_view([riser_mesh], (0.55, -0.55, 0.63), (0, 0, 1), OUT_DIR / "v3_iso_posX.png", size=(1000, 1100))
    render_view([rz_lotes], (-0.72, 0.25, 0.64), (0, 0, 1), OUT_DIR / "v4_lotes_close.png", size=(1300, 900), pad=1.04)
    render_view([riser_mesh, ctx_mesh], (-0.75, -0.45, 0.48), (0, 0, 1), OUT_DIR / "v5_context_negX.png", size=(1100, 1000))
    render_view([riser_mesh, ctx_mesh], (0.7, -0.5, 0.52), (0, 0, 1), OUT_DIR / "v6_context_posX.png", size=(1100, 1000))
    render_view([rz_male], (0.65, -0.55, 0.52), (0, 0, 1), OUT_DIR / "v7_male_close.png", size=(1200, 900), pad=1.04)


if __name__ == "__main__":
    main()
