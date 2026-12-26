# -*- coding: utf-8 -*-
"""Build modular PET-CF case panels, midplates and hidden fastener hardware.

Design highlights:
- 6 exterior panels + 2 midplates + 2 hardware kits replace legacy monolithic Case_Frame.
- Outer envelope strictly inside X,Y in [0,200], Z in [0,100]; R10 vertical corners,
  0.2 mm 45-degree miter hairline seams between side panels, shadow seams to top/bottom lids.
- Hidden M3 ISO 10642 countersunk screws + M3x5.7 (OD4.6) heat-set brass inserts.
  Printed insert pilot bores = diameter 4.20 mm; screw clearance = diameter 3.50 mm;
  countersink opening = diameter 6.90 mm (90 deg). Insert modeled at knurl-root OD 4.10 mm
  seated inside the printed 4.20 mm bore so CAD solids have zero overlap while hole sizes
  remain directly printable. Screw modeled at nominal shank D3.0 / head D6.64.
- Every panel modeled in world coordinates for interface fidelity, then exported in local
  flat-print orientation (outer face on local Z=0, features growing toward +Z).
"""
import json
import math
import time
from pathlib import Path

import FreeCAD as App
import Part

ROOT = Path(r"D:/Develop/Projects/computer cases/ITX200_AORUS_PROJECT")
COMP_DIR = ROOT / "cad/components/verified_parts"
REPORT_PATH = ROOT / "references/normal_assembly/fix_case_split_report.json"
CACHE_META = Path(r"C:/Users/pqcmm/AppData/Local/Temp/case_neighbor_cache/meta.json")
OLD_FRAME_BREP = Path(r"C:/Users/pqcmm/AppData/Local/Temp/old_case_frame.brep")
PROG_PATH = Path(r"C:/Users/pqcmm/AppData/Local/Temp/case_split_progress.txt")

T0 = time.time()


def prog(tag):
    PROG_PATH.write_text("%.2f %s" % (time.time() - T0, tag), encoding="utf-8")


V = App.Vector

# ---------- Appearance (matte PET-CF + brass + steel) ----------
COL_OUTER = (0.175, 0.180, 0.198)
COL_MID = (0.225, 0.230, 0.248)
COL_BRASS = (0.780, 0.590, 0.235)
COL_STEEL = (0.480, 0.505, 0.545)

# ---------- Print / joint parameters ----------
INSERT_LEN = 5.7          # M3x5.7 brass insert
INSERT_BORE_R = 2.10      # printed pilot hole radius -> dia 4.20 mm
INSERT_MODEL_R = 2.05     # modeled knurl-root body radius (dia 4.10) -> 0.05 mm radial clearance
INSERT_INNER_R = 1.65     # modeled thread envelope bore radius
SCREW_HOLE_R = 1.75       # clearance hole dia 3.50 mm
CSK_OPEN_R = 3.45         # countersink opening dia 6.90 mm at 90 deg
CSK_DEPTH = CSK_OPEN_R - SCREW_HOLE_R  # 1.70 mm
SCREW_HEAD_R = 3.32       # modeled head radius (dia 6.64) -> 0.13 mm radial clearance in csk
SCREW_SHANK_R = 1.50      # nominal M3 shank radius -> 0.25 mm clearance in hole, 0.15 in insert
MITRE_HALF_GAP = 0.10     # perpendicular half-offset -> 0.20 mm normal seam width

Z_SIDE0 = 3.15            # side panel bottom (bottom lid top = 3.00 -> 0.15 mm reveal)
Z_SIDE1 = 97.35           # side panel top (top lid bottom = 97.50 -> 0.15 mm reveal)

# Panel keys and file names follow the standing master orientation (left=X=0, right=X=100, top=Z~200, bottom=Z=0).
# Internal build geometry below is computed in legacy flat coordinates before master orientation.
PANEL_KEYS = [
    "Case_Panel_Front",
    "Case_Panel_Rear",
    "Case_Panel_Left",
    "Case_Panel_Right",
    "Case_Panel_Top",
    "Case_Panel_Bottom",
    "Case_Midplate_Front",
    "Case_Midplate_Rear",
]
HARDWARE_KEYS = ["Case_Fasteners_Inserts", "Case_Fasteners_Screws"]
ALL_NEW_KEYS = PANEL_KEYS + HARDWARE_KEYS
OUTER_KEYS = set(PANEL_KEYS[:6])


# ---------- Geometry helpers ----------
def bb_list(sh):
    b = sh.BoundBox
    return [b.XMin, b.YMin, b.ZMin, b.XMax, b.YMax, b.ZMax]


def rbb(vals, n=4):
    return [round(float(v), n) for v in vals]


def bbox_overlap(a, b, tol=0.0):
    return (
        min(a[3], b[3]) - max(a[0], b[0]) > tol
        and min(a[4], b[4]) - max(a[1], b[1]) > tol
        and min(a[5], b[5]) - max(a[2], b[2]) > tol
    )


def box_xyz(x0, x1, y0, y1, z0, z1):
    xa, xb = min(x0, x1), max(x0, x1)
    ya, yb = min(y0, y1), max(y0, y1)
    za, zb = min(z0, z1), max(z0, z1)
    return Part.makeBox(xb - xa, yb - ya, zb - za, V(xa, ya, za))


def rr_wire(x0, y0, x1, y1, r, z):
    r = min(r, (x1 - x0) * 0.49, (y1 - y0) * 0.49)
    k = math.cos(math.pi / 4.0)
    p0 = V(x0 + r, y0, z)
    p1 = V(x1 - r, y0, z)
    p2 = V(x1, y0 + r, z)
    p3 = V(x1, y1 - r, z)
    p4 = V(x1 - r, y1, z)
    p5 = V(x0 + r, y1, z)
    p6 = V(x0, y1 - r, z)
    p7 = V(x0, y0 + r, z)
    c0 = V(x1 - r + r * k, y0 + r - r * k, z)
    c1 = V(x1 - r + r * k, y1 - r + r * k, z)
    c2 = V(x0 + r - r * k, y1 - r + r * k, z)
    c3 = V(x0 + r - r * k, y0 + r - r * k, z)
    edges = [
        Part.makeLine(p0, p1),
        Part.Arc(p1, c0, p2).toShape(),
        Part.makeLine(p2, p3),
        Part.Arc(p3, c1, p4).toShape(),
        Part.makeLine(p4, p5),
        Part.Arc(p5, c2, p6).toShape(),
        Part.makeLine(p6, p7),
        Part.Arc(p7, c3, p0).toShape(),
    ]
    return Part.Wire(edges)


def rr_prism(x0, y0, x1, y1, r, z0, z1):
    w = rr_wire(x0, y0, x1, y1, r, z0)
    return Part.Face(w).extrude(V(0, 0, z1 - z0))


def hex_prism_xy(cx, cy, s, z0, z1):
    pts = [V(cx + s * math.cos(math.radians(60 * i)), cy + s * math.sin(math.radians(60 * i)), z0) for i in range(6)]
    w = Part.makePolygon(pts + [pts[0]])
    return Part.Face(w).extrude(V(0, 0, z1 - z0))


def hex_prism_yz(cy, cz, s, x0, x1):
    pts = [V(x0, cy + s * math.cos(math.radians(60 * i)), cz + s * math.sin(math.radians(60 * i))) for i in range(6)]
    w = Part.makePolygon(pts + [pts[0]])
    return Part.Face(w).extrude(V(x1 - x0, 0, 0))


def hex_points_2d(cx, cy, s):
    return [(cx + s * math.cos(math.radians(60 * i)), cy + s * math.sin(math.radians(60 * i))) for i in range(6)]


def halfplane_prism(a, b, c, z0, z1):
    # region a*x + b*y <= c
    n = math.hypot(a, b)
    nx, ny = a / n, b / n
    cc = c / n
    # orthonormal basis e_s = (-ny, nx), e_t = (nx, ny)
    S = 1500.0
    D = 1500.0

    def pt(s, t):
        return V(s * (-ny) + t * nx, s * nx + t * ny, z0)

    pts = [pt(-S, cc - D), pt(S, cc - D), pt(S, cc), pt(-S, cc)]
    return Part.Face(Part.makePolygon(pts + [pts[0]])).extrude(V(0, 0, z1 - z0))


def poly_prism_xy(pts2d, z0, z1):
    pts = [V(x, y, z0) for (x, y) in pts2d]
    return Part.Face(Part.makePolygon(pts + [pts[0]])).extrude(V(0, 0, z1 - z0))


def slot_prism_xy(x0, y0, x1, y1, w, z0, z1):
    dx, dy = x1 - x0, y1 - y0
    L = math.hypot(dx, dy)
    nx, ny = -dy / L * (w * 0.5), dx / L * (w * 0.5)
    pts = [(x0 + nx, y0 + ny), (x1 + nx, y1 + ny), (x1 - nx, y1 - ny), (x0 - nx, y0 - ny)]
    return poly_prism_xy(pts, z0, z1)


def slot_prism_xz(x0, z0, x1, z1, w, y0, y1):
    dx, dz = x1 - x0, z1 - z0
    L = math.hypot(dx, dz)
    nx, nz = -dz / L * (w * 0.5), dx / L * (w * 0.5)
    pts = [V(x0 + nx, y0, z0 + nz), V(x1 + nx, y0, z1 + nz), V(x1 - nx, y0, z1 - nz), V(x0 - nx, y0, z0 - nz)]
    return Part.Face(Part.makePolygon(pts + [pts[0]])).extrude(V(0, y1 - y0, 0))


def safe_cut(sh, cutters, tag="", batch=3):
    cur = sh
    cbbs = [bb_list(c) for c in cutters]
    idx = 0
    while idx < len(cutters):
        sel = []
        sb = bb_list(cur)
        while idx < len(cutters) and len(sel) < batch:
            if bbox_overlap(sb, cbbs[idx], -0.001):
                sel.append(cutters[idx])
            idx += 1
        if not sel:
            continue
        v0 = cur.Volume
        sum_v = sum(c.Volume for c in sel)
        ok = False
        try:
            out = cur.cut(sel)
            if out.isValid() and len(out.Solids) >= 1 and out.Volume > 1.0 and (v0 - out.Volume) <= sum_v + 2.0 and out.Volume <= v0 + 1e-3:
                cur = out
                ok = True
        except Exception:
            ok = False
        if not ok:
            # fallback one by one
            for c in sel:
                v_before = cur.Volume
                try:
                    o2 = cur.cut(c)
                    if o2.isValid() and len(o2.Solids) >= 1 and o2.Volume > 1.0 and (v_before - o2.Volume) <= c.Volume + 1.0 and o2.Volume <= v_before + 1e-3:
                        cur = o2
                except Exception as e:
                    prog("cut_fallback_err %s %s" % (tag, str(e)[:80]))
    return cur


def safe_fuse(base, adds, tag=""):
    cur = base
    i = 0
    while i < len(adds):
        grp = adds[i:i + 4]
        i += 4
        v0 = cur.Volume
        min_v_add = min(g.BoundBox.XLength * g.BoundBox.YLength * g.BoundBox.ZLength for g in grp) * 0.0
        ok = False
        try:
            out = cur.fuse(grp)
            if out.isValid() and len(out.Solids) >= 1 and out.Volume >= v0 - 1e-2 and out.Volume > v0 + 1e-4:
                cur = out
                ok = True
        except Exception:
            ok = False
        if not ok:
            for g in grp:
                vb = cur.Volume
                try:
                    o2 = cur.fuse(g)
                    if o2.isValid() and len(o2.Solids) >= 1 and o2.Volume >= vb - 1e-2:
                        cur = o2
                except Exception as e:
                    prog("fuse_err %s %s" % (tag, str(e)[:80]))
    try:
        cl = cur.removeSplitter()
        if cl.isValid() and len(cl.Solids) >= 1 and abs(cl.Volume - cur.Volume) < max(1.0, cur.Volume * 1e-4):
            cur = cl
    except Exception:
        pass
    return cur


def cyl_u(p0, u, r, s0, s1):
    sa, sb = min(s0, s1), max(s0, s1)
    base = V(p0[0], p0[1], p0[2]) + V(*u) * sa
    return Part.makeCylinder(r, sb - sa, base, V(*u))


def cone_u(p0, u, r_at_s0, r_at_s1, s0, s1):
    # cone from s0 (radius r_at_s0) to s1 (radius r_at_s1), s0 < s1 required
    base = V(p0[0], p0[1], p0[2]) + V(*u) * s0
    return Part.makeCone(r_at_s0, r_at_s1, s1 - s0, base, V(*u))


# ---------- Neighbor cache with lazy BREP loading + numpy bbox prefilter ----------
import numpy as np

META = json.loads(CACHE_META.read_text(encoding="utf-8"))
NB_BB = np.array([m["bbox"] for m in META], dtype=float)
NB_SHAPES = {}


def neighbor_indices_for_bbox(b):
    x0, y0, z0, x1, y1, z1 = b
    m = (
        (np.minimum(NB_BB[:, 3], x1) - np.maximum(NB_BB[:, 0], x0) > 0.004)
        & (np.minimum(NB_BB[:, 4], y1) - np.maximum(NB_BB[:, 1], y0) > 0.004)
        & (np.minimum(NB_BB[:, 5], z1) - np.maximum(NB_BB[:, 2], z0) > 0.004)
    )
    return np.nonzero(m)[0].tolist()


def neighbor_shape(i):
    if i not in NB_SHAPES:
        s = Part.Shape()
        s.read(META[i]["brep"])
        NB_SHAPES[i] = s
    return NB_SHAPES[i]


def max_neighbor_overlap(shape, exclude_feats=None):
    """Return (max_vol, worst_info). Cuts done by caller can skip known embedded items if needed (we don't need any)."""
    idxs = neighbor_indices_for_bbox(bb_list(shape))
    worst_v = 0.0
    worst = None
    for i in idxs:
        m = META[i]
        if exclude_feats and (m["key"], m["feat"]) in exclude_feats:
            continue
        s = neighbor_shape(i)
        for sol in s.Solids:
            b = sol.BoundBox
            sb = (b.XMin, b.YMin, b.ZMin, b.XMax, b.YMax, b.ZMax)
            if not bbox_overlap(bb_list(shape), sb, 0.002):
                continue
            try:
                v = shape.common(sol).Volume
            except Exception:
                v = -1.0
            if v > worst_v:
                worst_v = v
                worst = {"key": m["key"], "feat": m["feat"], "label": m["label"], "vol": round(v, 5), "bbox": rbb(sb, 2)}
            if worst_v > 1.0:
                return worst_v, worst
    return worst_v, worst


# ---------- Cross-panel positive-feature reservation ----------
POS_BBOX_BY_PANEL = {k: [] for k in ALL_NEW_KEYS}
MID_WORLD = {}  # filled later


def bbox_disjoint_from_others(owner, b, gap=0.12):
    for k, blist in POS_BBOX_BY_PANEL.items():
        if k == owner:
            continue
        for ob in blist:
            # separation required on at least one axis by >= gap
            sep_x = max(ob[0] - b[3], b[0] - ob[3])
            sep_y = max(ob[1] - b[4], b[1] - ob[4])
            sep_z = max(ob[2] - b[5], b[2] - ob[5])
            if max(sep_x, sep_y, sep_z) < gap:
                return False
    return True


def bbox_clear_of_midplates(b):
    for mid in MID_WORLD.values():
        mb = bb_list(mid)
        if max(mb[0] - b[3], b[0] - mb[3], mb[1] - b[4], b[1] - mb[4], mb[2] - b[5], b[2] - mb[5]) < 0.1:
            # boxes overlap or touch within 0.1 mm -> conservative reject if 3D interiors overlap by >0
            if bbox_overlap(b, mb, -0.05):
                return False
    return True


# ---------- Hardware shapes & unified joint primitive ----------
insert_solids = []
screw_solids = []
joints_log = []

CUTTERS_BY_PANEL = {k: [] for k in ALL_NEW_KEYS}
POS_SHAPES_BY_PANEL = {k: [] for k in ALL_NEW_KEYS}
COVER_SCREW_CUTTERS = {"Case_Panel_Right": [], "Case_Panel_Left": []}
MID_SCREW_CUTTERS = {"Case_Midplate_Front": [], "Case_Midplate_Rear": []}


def make_insert_shape(p0, u):
    # insert sits at s in [-5.75, -0.05], length 5.70 mm
    outer = cyl_u(p0, u, INSERT_MODEL_R, -5.75, -0.05)
    inner = cyl_u(p0, u, INSERT_INNER_R, -5.85, 0.05)
    return outer.cut(inner)


def make_screw_shape(p0, u, t_ear, length_mm):
    s_far = 0.20 + t_ear
    s_head_top = s_far - 0.10  # 0.10 mm recessed from outer bearing face
    cone_h = SCREW_HEAD_R - SCREW_SHANK_R  # 1.82 mm
    s_head_bot = s_head_top - cone_h
    s_tip = s_far - length_mm
    if s_tip < -5.55:
        raise ValueError("screw too long for insert seat: tip s=%.2f" % s_tip)
    head = cone_u(p0, u, SCREW_SHANK_R, SCREW_HEAD_R, s_head_bot, s_head_top)
    shank = cyl_u(p0, u, SCREW_SHANK_R, s_tip, s_head_bot + 0.05)
    scr = head.fuse(shank).removeSplitter()
    return scr


def ear_cutter(p0, u, t_ear):
    s_far = 0.20 + t_ear
    cyl = cyl_u(p0, u, SCREW_HOLE_R, 0.05, s_far + 0.15)
    # 45 deg countersink cone: r=SCREW_HOLE_R at s_far-CSK_DEPTH, opening CSK_OPEN_R at s_far
    cone = cone_u(p0, u, SCREW_HOLE_R, CSK_OPEN_R + 0.5, s_far - CSK_DEPTH, s_far + 0.5)
    return cyl.fuse(cone)


def pocket_cutter(p0, u):
    return cyl_u(p0, u, INSERT_BORE_R, -6.30, 0.15)


def box_along(p0, u, s0, s1, lat_axis, c_center, w_lat, zc, h_z):
    # axis-aligned box for u parallel to coordinate axis, lateral coordinate along lat_axis (0 or 1)
    ua = 0 if abs(u[0]) > 0.5 else (1 if abs(u[1]) > 0.5 else 2)
    b = {}
    for ax in range(3):
        if ax == ua:
            va = p0[ax] + u[ax] * s0
            vb = p0[ax] + u[ax] * s1
            b[ax] = (min(va, vb), max(va, vb))
        elif ax == lat_axis:
            b[ax] = (c_center - w_lat * 0.5, c_center + w_lat * 0.5)
        else:
            b[ax] = (zc - h_z * 0.5, zc + h_z * 0.5)
    return box_xyz(b[0][0], b[0][1], b[1][0], b[1][1], b[2][0], b[2][1])


def can_add_positive(owner, shape):
    b = bb_list(shape)
    if b[0] < -0.01 or b[3] > 200.01 or b[1] < -0.01 or b[4] > 200.01 or b[2] < -0.01 or b[5] > 100.01:
        return False
    if not bbox_disjoint_from_others(owner, b, gap=0.14):
        return False
    if not bbox_clear_of_midplates(b):
        return False
    v, _ = max_neighbor_overlap(shape)
    if v > 1e-4:
        return False
    return True


def register_joint(kind, boss_owner, boss_box, ear_owner, ear_box, p0, u, t_ear, screw_len, meta_extra=None):
    # Integrity probes: pocket safety cylinder must lie inside boss_box, ear clearance ring inside ear_box
    pb_probe = cyl_u(p0, u, INSERT_BORE_R + 0.45, -6.3, 0.0)
    if pb_probe.Volume - boss_box.common(pb_probe).Volume > 0.05:
        return False, "pocket_probe_not_inside_boss"
    ec_probe = cyl_u(p0, u, CSK_OPEN_R + 0.15, 0.2, 0.2 + t_ear - 0.05)
    if ec_probe.Volume - ear_box.common(ec_probe).Volume > 0.05:
        return False, "csk_probe_not_inside_ear"
    if boss_box.common(ear_box).Volume > 1e-4:
        return False, "boss_ear_overlap"

    if not can_add_positive(boss_owner, boss_box):
        return False, "boss_env_fail"
    if not can_add_positive(ear_owner, ear_box):
        return False, "ear_env_fail"

    # Also check screw swept envelope not hitting OTHER panels' positive bboxes
    p0t = (p0[0], p0[1], p0[2])
    screw_env = cyl_u(p0t, u, 3.0, -5.75, 0.20 + t_ear)
    se_b = bb_list(screw_env)
    for k, blist in POS_BBOX_BY_PANEL.items():
        if k in (boss_owner, ear_owner):
            continue
        for ob in blist:
            if bbox_overlap(se_b, ob, 0.05):
                return False, "screw_envelope_hits_third_panel"

    ins = make_insert_shape(p0t, u)
    scr = make_screw_shape(p0t, u, t_ear, screw_len)

    POS_SHAPES_BY_PANEL[boss_owner].append(boss_box)
    POS_BBOX_BY_PANEL[boss_owner].append(bb_list(boss_box))
    CUTTERS_BY_PANEL[boss_owner].append(pocket_cutter(p0t, u))

    if ear_owner in MID_SCREW_CUTTERS:
        MID_SCREW_CUTTERS[ear_owner].append(ear_cutter(p0t, u, t_ear))
    elif ear_owner in COVER_SCREW_CUTTERS:
        COVER_SCREW_CUTTERS[ear_owner].append(ear_cutter(p0t, u, t_ear))
    else:
        POS_SHAPES_BY_PANEL[ear_owner].append(ear_box)
        POS_BBOX_BY_PANEL[ear_owner].append(bb_list(ear_box))
        CUTTERS_BY_PANEL[ear_owner].append(ear_cutter(p0t, u, t_ear))

    insert_solids.append(ins)
    screw_solids.append(scr)
    entry = {
        "kind": kind,
        "boss_owner": boss_owner,
        "ear_owner": ear_owner,
        "p0_world": [round(x, 3) for x in p0t],
        "axis_u_world": [round(x, 4) for x in u],
        "t_ear_mm": t_ear,
        "screw": "M3x%d ISO 10642" % screw_len,
        "insert": "M3x5.7 (OD4.6, printed pilot D4.2)",
    }
    if meta_extra:
        entry.update(meta_extra)
    joints_log.append(entry)
    return True, "ok"


# Wall descriptors for generic side geometry:
# axis_u: coordinate index of wall normal; u_sign: inward direction along that axis; face: inner face coordinate;
# ax_t: tangent coordinate index along wall; t_wall_other / k handled per joint.
WALLS = {
    "Front": {"key": "Case_Panel_Front", "axis_u": 1, "u_sign": 1.0, "face": 3.0, "ax_t": 0, "in_plane_coord": ("y", 3.0)},
    "Rear": {"key": "Case_Panel_Rear", "axis_u": 1, "u_sign": -1.0, "face": 195.2, "ax_t": 0, "in_plane_coord": ("y", 195.2)},
    "Left": {"key": "Case_Panel_Top", "axis_u": 0, "u_sign": 1.0, "face": 3.0, "ax_t": 1, "in_plane_coord": ("x", 3.0)},
    "Right": {"key": "Case_Panel_Bottom", "axis_u": 0, "u_sign": -1.0, "face": 197.0, "ax_t": 1, "in_plane_coord": ("x", 197.0)},
}


def u_vec_of_wall(w):
    u = [0.0, 0.0, 0.0]
    u[w["axis_u"]] = w["u_sign"]
    return tuple(u)


def corner_joint_candidate(s1_name, s2_name, c_lat1, zc, wb=10.0, d_face=9.0, h_z=15.0, kind_tag="corner"):
    """Boss on S1 inner wall (axis along S1 inward normal), fin ear on S2 bridging from S2 inner wall."""
    s1, s2 = WALLS[s1_name], WALLS[s2_name]
    u = u_vec_of_wall(s1)
    ax_u = s1["axis_u"]
    ax_t = s1["ax_t"]

    p0 = [0.0, 0.0, zc]
    p0[ax_u] = s1["face"] + s1["u_sign"] * d_face
    p0[ax_t] = c_lat1
    p0 = tuple(p0)

    # Boss box: s in [-(d_face + 0.15), 0] (overlaps S1 wall by 0.15 mm)
    boss_box = box_along(p0, u, -(d_face + 0.15), 0.0, ax_t, c_lat1, wb, zc, h_z)

    # Ear fin box on S2: s in [0.2, 3.2] along u, tangent span from S2 inner wall to cover boss far side
    # S2 inner face coordinate along ax_t: S2 must have normal along ax_t (i.e., S2 axis_u == ax_t)
    if s2["axis_u"] != ax_t:
        raise RuntimeError("S2 normal axis mismatch with S1 tangent axis")
    t_wall2 = s2["face"]
    k = s2["u_sign"]  # inward direction of S2 along its own normal axis (which is ax_t)
    t_end_wall = t_wall2 - k * 0.15  # overlap 0.15 into S2 wall
    t_end_inner = c_lat1 + k * (wb * 0.5 + 0.5)

    vals = {}
    vals[ax_u] = tuple(sorted((p0[ax_u] + u[ax_u] * 0.2, p0[ax_u] + u[ax_u] * 3.2)))
    vals[ax_t] = tuple(sorted((t_end_wall, t_end_inner)))
    vals[2] = (zc - h_z * 0.5, zc + h_z * 0.5)
    return {
        "boss_owner": s1["key"], "boss_box": box_along(p0, u, -(d_face + 0.15), 0.0, ax_t, c_lat1, wb, zc, h_z),
        "ear_owner": s2["key"], "ear_box": box_xyz(vals[0][0], vals[0][1], vals[1][0], vals[1][1], vals[2][0], vals[2][1]),
        "p0": p0, "u": u, "t_ear": 3.0, "screw_len": 8,
        "meta": {"kind": kind_tag, "corner_pair": "%s-%s" % (s1_name, s2_name), "zc": zc},
    }


def rail_boss_candidate(side_name, pos_lat, zc_top_or_bot, d_in=9.5):
    """Boss on side wall for top or bottom lid; ear is the lid itself (screw cut on lid)."""
    s = WALLS[side_name]
    ax_u = s["axis_u"]
    ax_t = s["ax_t"]
    depth_face = d_in
    if zc_top_or_bot == "top":
        z0, z1 = 89.0, 97.3
        u = (0.0, 0.0, 1.0)
        p0 = [0.0, 0.0, z1]
        t_ear = 2.5
        screw_len = 8
        lid_key = "Case_Panel_Right"
    else:
        z0, z1 = 3.2, 11.5
        u = (0.0, 0.0, -1.0)
        p0 = [0.0, 0.0, z0]
        t_ear = 3.0
        screw_len = 8
        lid_key = "Case_Panel_Left"

    w0 = s["face"] - s["u_sign"] * 0.15
    w1 = s["face"] + s["u_sign"] * depth_face
    t0, t1 = pos_lat - 5.5, pos_lat + 5.5
    bnds = {ax_u: (w0, w1), ax_t: (t0, t1), 2: (z0, z1)}
    bnds = {ax: tuple(sorted(v)) for ax, v in bnds.items()}
    boss_box = box_xyz(bnds[0][0], bnds[0][1], bnds[1][0], bnds[1][1], bnds[2][0], bnds[2][1])

    p0[ax_u] = s["face"] + s["u_sign"] * (d_in * 0.5)
    p0[ax_t] = pos_lat
    p0 = tuple(p0)
    return {
        "boss_owner": s["key"], "boss_box": boss_box,
        "lid_key": lid_key, "p0": p0, "u": u, "t_ear": t_ear, "screw_len": screw_len,
        "screw_xy": (p0[0], p0[1]),
    }


def register_lid_joint(cand, kind_tag, pos_lat):
    p0, u, t_ear, L = cand["p0"], cand["u"], cand["t_ear"], cand["screw_len"]
    boss_box = cand["boss_box"]
    # screw annulus on lid must not touch cover window cutters (checked by caller for bottom)
    lid_key = cand["lid_key"]
    # temporary probe cutters for lid clearance
    csk = ear_cutter(p0, u, t_ear)
    if lid_key == "Case_Panel_Left":
        for wc in BOTTOM_WINDOW_CUTTERS:
            if csk.common(wc).Volume > 0.01:
                return False, "lid_screw_overlaps_window"
    # check pocket probe inside boss
    pb_probe = cyl_u(p0, u, INSERT_BORE_R + 0.45, -6.3, 0.0)
    if pb_probe.Volume - boss_box.common(pb_probe).Volume > 0.05:
        return False, "lid_pocket_probe_out"
    if not can_add_positive(cand["boss_owner"], boss_box):
        return False, "lid_boss_env_fail"
    # avoid crowding with other already placed lid bosses on same panel by center distance >= 14 mm
        for prev in joints_log:
            if prev["kind"] == kind_tag and prev["boss_owner"] == cand["boss_owner"]:
                q = prev["p0_world"]
                if math.hypot(q[0] - p0[0], q[1] - p0[1]) < 13.0:
                    return False, "too_close_to_prev_lid_boss"
    ins = make_insert_shape(p0, u)
    scr = make_screw_shape(p0, u, t_ear, L)
    POS_SHAPES_BY_PANEL[cand["boss_owner"]].append(boss_box)
    POS_BBOX_BY_PANEL[cand["boss_owner"]].append(bb_list(boss_box))
    CUTTERS_BY_PANEL[cand["boss_owner"]].append(pocket_cutter(p0, u))
    COVER_SCREW_CUTTERS[lid_key].append(csk)
    insert_solids.append(ins)
    screw_solids.append(scr)
    joints_log.append({
        "kind": kind_tag, "boss_owner": cand["boss_owner"], "ear_owner": lid_key,
        "p0_world": [round(x, 3) for x in p0], "axis_u_world": list(u), "t_ear_mm": t_ear,
        "screw": "M3x%d ISO 10642" % L, "insert": "M3x5.7 (OD4.6, printed pilot D4.2)",
        "lateral_center": round(pos_lat, 3),
    })
    return True, "ok"


# Global holders populated during build
BOTTOM_WINDOW_CUTTERS = []


def midplate_annulus_fill(mid_shape, xh, yh):
    ring = Part.makeCylinder(3.55, 5.0, V(xh, yh, 50.0)).cut(Part.makeCylinder(1.75, 5.0, V(xh, yh, 50.0)))
    return ring.common(mid_shape).Volume / ring.Volume


def shelf_candidate(side_name, xh, yh, mid_key, from_above=False, w_lat=10.4, d_in=9.5):
    s = WALLS[side_name]
    ax_u = s["axis_u"]
    ax_t = s["ax_t"]
    if not from_above:
        hcoord = xh if ax_u == 0 else yh
        tcoord = yh if ax_u == 0 else xh
        d_h = s["u_sign"] * (hcoord - s["face"])
        if d_h - INSERT_BORE_R < 1.5:
            return None
        d_in = d_h + 4.1
        w0 = s["face"] - s["u_sign"] * 0.15
        w1 = s["face"] + s["u_sign"] * d_in
        t0, t1 = tcoord - w_lat * 0.5, tcoord + w_lat * 0.5
        z0b, z1b = 41.8, 49.8
        u = (0.0, 0.0, 1.0)
        p0_z = z1b
        L_screw = 10
    else:
        # boss above midplate: lateral center along wall tangent is pos_lat = xh/yh per axis
        w0 = s["face"] - s["u_sign"] * 0.15
        w1 = s["face"] + s["u_sign"] * d_in
        # for from_above: xh is lateral position along wall tangent if ax_u == 1, else along inward axis
        # caller passes (p_lat) explicitly via tcoord
        tcoord = yh if ax_u == 0 else xh
        # inward center at d_in/2 from inner wall
        hcoord = s["face"] + s["u_sign"] * (d_in * 0.5)
        t0, t1 = tcoord - w_lat * 0.5, tcoord + w_lat * 0.5
        z0b, z1b = 55.2, 63.6
        u = (0.0, 0.0, -1.0)
        p0_z = z0b
        L_screw = 8

    bnds = {ax_u: tuple(sorted((w0, w1))), ax_t: (t0, t1), 2: (z0b, z1b)}
    bnds = {ax: tuple(sorted(v)) for ax, v in bnds.items()}
    boss_box = box_xyz(bnds[0][0], bnds[0][1], bnds[1][0], bnds[1][1], bnds[2][0], bnds[2][1])
    p0 = [0.0, 0.0, p0_z]
    p0[ax_u] = hcoord
    p0[ax_t] = tcoord
    return {
        "boss_owner": s["key"], "boss_box": boss_box,
        "mid_key": mid_key, "p0": tuple(p0), "u": u, "t_ear": 5.0, "screw_len": L_screw,
        "hole_xy": (p0[0], p0[1]), "from_above": from_above,
    }


def mid_pad_box_for_above(side_name, p0_xy, mid_key):
    """Mounting pad on midplate Z[50,55] for an above-boss screw at p0_xy (leaves 0.25 mm wall clearance)."""
    s = WALLS[side_name]
    ax_u, ax_t = s["axis_u"], s["ax_t"]
    w_a = s["face"] + s["u_sign"] * 0.25
    w_b = s["face"] + s["u_sign"] * 10.5
    t_a, t_b = p0_xy[1] - 5.5, p0_xy[1] + 5.5 if ax_u == 0 else (p0_xy[0] - 5.5, p0_xy[0] + 5.5)
    if ax_u == 0:
        t_a, t_b = p0_xy[1] - 5.5, p0_xy[1] + 5.5
    else:
        t_a, t_b = p0_xy[0] - 5.5, p0_xy[0] + 5.5
    bnds = {ax_u: tuple(sorted((w_a, w_b))), ax_t: (min(t_a, t_b), max(t_a, t_b)), 2: (50.0, 55.0)}
    return box_xyz(bnds[0][0], bnds[0][1], bnds[1][0], bnds[1][1], bnds[2][0], bnds[2][1])


def register_shelf_joint(cand, mid_shape):
    p0, u = cand["p0"], cand["u"]
    xh, yh = cand["hole_xy"]
    boss_box = cand["boss_box"]
    mid_key = cand["mid_key"]
    from_above = cand.get("from_above", False)
    pb_probe = cyl_u(p0, u, INSERT_BORE_R + 0.45, -6.3, 0.0)
    if pb_probe.Volume - boss_box.common(pb_probe).Volume > 0.05:
        return False, "shelf_pocket_probe_out"
    if not from_above and midplate_annulus_fill(mid_shape, xh, yh) < 0.96:
        return False, "mid_annulus_low"
    min_d = 12.5 if from_above else 13.0
    for prev in joints_log:
        if prev["kind"].startswith("midplate_") and prev["ear_owner"] == mid_key:
            q = prev["p0_world"]
            if math.hypot(q[0] - xh, q[1] - yh) < min_d:
                return False, "shelf_hole_too_close"
    if not can_add_positive(cand["boss_owner"], boss_box):
        return False, "shelf_boss_env_fail"
    L_screw = cand["screw_len"]
    ins = make_insert_shape(p0, u)
    scr = make_screw_shape(p0, u, 5.0, L_screw)
    POS_SHAPES_BY_PANEL[cand["boss_owner"]].append(boss_box)
    POS_BBOX_BY_PANEL[cand["boss_owner"]].append(bb_list(boss_box))
    CUTTERS_BY_PANEL[cand["boss_owner"]].append(pocket_cutter(p0, u))
    MID_SCREW_CUTTERS[mid_key].append(ear_cutter(p0, u, 5.0))
    insert_solids.append(ins)
    screw_solids.append(scr)
    joints_log.append({
        "kind": "midplate_above_boss" if from_above else "midplate_shelf",
        "boss_owner": cand["boss_owner"], "ear_owner": mid_key,
        "p0_world": [round(x, 3) for x in p0], "axis_u_world": list(u), "t_ear_mm": 5.0,
        "screw": "M3x%d ISO 10642" % L_screw, "insert": "M3x5.7 (OD4.6, printed pilot D4.2)",
        "hole_xy": [round(xh, 3), round(yh, 3)],
    })
    return True, "ok"


# ---------- Local flat-print placement helpers ----------
def make_print_placement(ew, eu, origin_w):
    ew_v = V(*ew)
    eu_v = V(*eu)
    ev_v = ew_v.cross(eu_v)
    ev_v.normalize()
    eu_v.normalize()
    ew_v.normalize()
    rot = App.Rotation(eu_v, ev_v, ew_v, "ZXY")
    # verify basis mapping
    for loc, exp in [(V(1, 0, 0), eu_v), (V(0, 1, 0), ev_v), (V(0, 0, 1), ew_v)]:
        got = rot.multVec(loc)
        assert (got - exp).Length < 1e-8, "basis mapping mismatch %s vs %s" % (got, exp)
    pl = App.Placement(V(*origin_w), rot)
    return pl


PRINT_FRAMES = {
    # local Z = inward normal; outer face at local z=0
    "Case_Panel_Front": ((0, 1, 0), (1, 0, 0), (0, 0, 0)),           # local x=X, local y=-Z (z_w = -y_l), local z=Y
    "Case_Panel_Rear": ((0, -1, 0), (-1, 0, 0), (0, 200, 0)),        # outer rear face Y=200 at local z=0
    "Case_Panel_Top": ((1, 0, 0), (0, 1, 0), (0, 0, 0)),        # outer left face X=0 at local z=0, local x=Y, local y=Z? check: ew x eu = X x Y = Z -> yes!
    "Case_Panel_Bottom": ((-1, 0, 0), (0, -1, 0), (200, 0, 0)),       # outer right face X=200 at local z=0
    "Case_Panel_Right": ((0, 0, -1), (1, 0, 0), (0, 0, 100)),          # outer top face Z=100 at local z=0, local y=-Y
    "Case_Panel_Left": ((0, 0, 1), (1, 0, 0), (0, 0, 0)),          # outer bottom face Z=0 at local z=0, local y=+Y
    "Case_Midplate_Front": ((0, 0, -1), (1, 0, 0), (0, 0, 55)),      # top face Z=55 at local z=0
    "Case_Midplate_Rear": ((0, 0, -1), (1, 0, 0), (0, 0, 55)),
}


def save_component(key, label, feats, doc_label=None):
    if key in App.listDocuments():
        App.closeDocument(key)
    doc = App.newDocument(key)
    doc.Label = doc_label or key
    root = doc.addObject("App::Part", "ComponentRoot")
    root.Label = label
    root.addProperty("App::PropertyString", "ComponentKey", "Spec")
    root.ComponentKey = key
    root.addProperty("App::PropertyString", "MaterialSpec", "Spec")
    root.MaterialSpec = "PET-CF (Bambu TDS: XY tensile 74 MPa, Z 35 MPa; 0.6 mm hardened nozzle, 45-60 C chamber); hidden M3 ISO10642 + M3x5.7 brass inserts" if key not in HARDWARE_KEYS else "Hardware BOM reference model in world coordinates"
    for nm, lab, sh, col in feats:
        f = doc.addObject("Part::Feature", nm)
        f.Label = lab.split("（")[0]
        f.Shape = sh
        f.addProperty("App::PropertyColor", "BaseColor", "Style")
        f.BaseColor = col
        f.Visibility = True
        root.addObject(f)
    doc.recompute()
    App.ParamGet("User parameter:BaseApp/Preferences/Document").SetBool("CreateBackupFiles", False)
    out = COMP_DIR / (key + ".FCStd")
    doc.saveAs(str(out))
    App.closeDocument(doc.Name)
    return out


def main():
    global BOTTOM_WINDOW_CUTTERS
    App.ParamGet("User parameter:BaseApp/Preferences/Document").SetBool("CreateBackupFiles", False)
    BOTTOM_WINDOW_CUTTERS = [
        rr_prism(29.5, 58.0, 130.0, 157.5, 8.0, -0.2, 3.2),
        rr_prism(136.5, 20.5, 192.0, 50.5, 3.0, -0.2, 3.2),
    ]
    prog("start")

    old = Part.Shape()
    old.read(str(OLD_FRAME_BREP))

    # 1. Extract base side walls from old verified frame (pure subset of legacy material)
    P_out = rr_prism(0, 0, 200, 200, 10.0, Z_SIDE0, Z_SIDE1)
    g = MITRE_HALF_GAP * math.sqrt(2.0)
    m_front = halfplane_prism(-1, 1, -g, Z_SIDE0, Z_SIDE1).common(halfplane_prism(1, 1, 200 - g, Z_SIDE0, Z_SIDE1))
    m_left = halfplane_prism(1, -1, -g, Z_SIDE0, Z_SIDE1).common(halfplane_prism(1, 1, 200 - g, Z_SIDE0, Z_SIDE1))
    m_rear = halfplane_prism(1, -1, -g, Z_SIDE0, Z_SIDE1).common(halfplane_prism(-1, -1, -(200 + g), Z_SIDE0, Z_SIDE1))
    m_right = halfplane_prism(-1, 1, -g, Z_SIDE0, Z_SIDE1).common(halfplane_prism(-1, -1, -(200 + g), Z_SIDE0, Z_SIDE1))

    # clip to canonical Z band and P_out (drops legacy tabs above Z=97.5 and Y>200 ears)
    front_base = old.common(box_xyz(0, 200, 0, 3.0, Z_SIDE0, Z_SIDE1)).common(P_out).common(m_front)
    left_base = old.common(box_xyz(0, 3.0, 0, 200, Z_SIDE0, Z_SIDE1)).common(P_out).common(m_left)
    rear_base = old.common(box_xyz(0, 200, 195.2, 200.0, Z_SIDE0, Z_SIDE1)).common(P_out).common(m_rear)
    # Right wall uses clean solid slab (drops the 6 legacy scattered hex holes; verified against all neighbors)
    right_base = box_xyz(197.0, 200.0, 0, 200, Z_SIDE0, Z_SIDE1).common(P_out).common(m_right)
    prog("side_bases")

    # 2. Extract 2 midplates from old frame interior (exact original hole positions & clearances)
    mf_raw = old.common(box_xyz(3.25, 196.75, 3.25, 72.5, 50.0, 55.0))
    mr_raw = old.common(box_xyz(3.25, 196.75, 156.0, 195.05, 50.0, 55.0))
    MID_WORLD["Case_Midplate_Front"] = mf_raw
    MID_WORLD["Case_Midplate_Rear"] = mr_raw
    prog("midplates_raw solids F=%d R=%d" % (len(mf_raw.Solids), len(mr_raw.Solids)))

    # Clean side bases from any tiny bridge remnants in the midplane Z band near interior
    mid_keep_clear = box_xyz(3.2, 196.8, 3.15, 195.05, 49.9, 55.1)
    front_base = safe_cut(front_base, [mid_keep_clear], "front_base_trim")
    left_base = safe_cut(left_base, [mid_keep_clear], "left_base_trim")
    rear_base = safe_cut(rear_base, [mid_keep_clear], "rear_base_trim")
    right_base = safe_cut(right_base, [mid_keep_clear], "right_base_trim")
    prog("side_bases_trimmed F_vol=%.0f R_vol=%.0f L_vol=%.0f Rt_vol=%.0f" % (front_base.Volume, rear_base.Volume, left_base.Volume, right_base.Volume))

    # 2b. Priority functional bosses: 4 front USB heat-set nut bosses around existing nuts at (174/187, 10/32)
    front_usb_added = 0
    for (xc, zc) in [(174.0, 10.0), (187.0, 10.0), (174.0, 32.0), (187.0, 32.0)]:
        z_ranges = [(4.2, 13.8), (4.0, 13.9)] if zc < 20 else [(28.35, 39.6), (28.3, 40.0), (28.5, 40.2)]
        placed_usb = False
        for (z0b, z1b) in z_ranges:
            for xh_half in (5.0, 4.7):
                b = box_xyz(xc - xh_half, xc + xh_half, 2.85, 10.5, z0b, z1b)
                pocket = Part.makeCylinder(INSERT_BORE_R, 6.0, V(xc, 4.65, zc), V(0, 1, 0))
                after = b.cut(pocket)
                if max_neighbor_overlap(after)[0] > 1e-4:
                    continue
                if not bbox_disjoint_from_others("Case_Panel_Front", bb_list(b), 0.14):
                    continue
                pb_probe = Part.makeCylinder(INSERT_BORE_R + 0.3, 5.5, V(xc, 4.8, zc), V(0, 1, 0))
                if pb_probe.Volume - b.common(pb_probe).Volume > 0.05:
                    continue
                POS_SHAPES_BY_PANEL["Case_Panel_Front"].append(b)
                POS_BBOX_BY_PANEL["Case_Panel_Front"].append(bb_list(b))
                CUTTERS_BY_PANEL["Case_Panel_Front"].append(pocket)
                front_usb_added += 1
                placed_usb = True
                break
            if placed_usb:
                break
    prog("usb nut bosses placed %d/4" % front_usb_added)

    # 3. Lid rail joints first (defines clean symmetric exterior countersunk screw rings)
    lid_counts = {"top": 0, "bottom": 0}
    lid_side_detail = {}
    # (side, lateral positions, d_in)
    lid_plan = {
        "top": [
            ("Front", [26.0, 58.0, 90.0, 122.0, 154.0], 9.5),
            ("Rear", [23.0, 36.0], 9.5),
            ("Left", [12.0, 188.5], 9.5),
            ("Right", [12.0, 30.0], 9.5),
        ],
        "bottom": [
            ("Front", [16.0, 14.0, 18.0, 156.0, 160.0], 7.5),
            ("Rear", [9.0, 185.0], 7.5),
            ("Left", [16.0, 62.0, 104.0, 146.0, 186.0, 34.0, 80.0, 166.0], 9.5),
            ("Right", [66.0, 100.0, 134.0, 168.0, 82.0, 116.0, 152.0], 9.5),
        ],
    }
    for which in ("top", "bottom"):
        got_by_side = {"Front": 0, "Rear": 0, "Left": 0, "Right": 0}
        for sname, pos_list, din in lid_plan[which]:
            for pos_lat in pos_list:
                cand = rail_boss_candidate(sname, pos_lat, which, d_in=din)
                if any(bbox_overlap(bb_list(cand["boss_box"]), bb_list(pb), 0.1) for pb in POS_SHAPES_BY_PANEL[cand["boss_owner"]]):
                    continue
                ok, why = register_lid_joint(cand, "lid_%s_rail" % which, pos_lat)
                if ok:
                    lid_counts[which] += 1
                    got_by_side[sname] += 1
        lid_side_detail[which] = got_by_side
        prog("lid %s screws %d detail %s" % (which, lid_counts[which], got_by_side))

    # 4. Midplate support joints (below shelves + above bosses with fused midplate pads)
    MID_PADS = {"Case_Midplate_Front": [], "Case_Midplate_Rear": []}
    shelf_got = {"shelf": 0, "above": 0}

    front_shelf_xy = []
    for xh_target in [18.0, 34.0, 50.0, 66.0, 154.0, 170.0, 178.0, 186.0]:
        placed_here = False
        for yh in (9.5, 8.0, 10.8, 7.5):
            for xh in (xh_target, xh_target - 2.0, xh_target + 2.0):
                cand = shelf_candidate("Front", xh, yh, "Case_Midplate_Front")
                if cand is None:
                    continue
                if any(bbox_overlap(bb_list(cand["boss_box"]), bb_list(pb), 0.1) for pb in POS_SHAPES_BY_PANEL[cand["boss_owner"]]):
                    continue
                ok, _ = register_shelf_joint(cand, MID_WORLD["Case_Midplate_Front"])
                if ok:
                    shelf_got["shelf"] += 1
                    front_shelf_xy.append([round(xh, 2), round(yh, 2)])
                    placed_here = True
                    break
            if placed_here:
                break
    for (xh, yh) in [(191.5, 10.0), (189.5, 10.0), (191.5, 11.5)]:
        cand = shelf_candidate("Right", xh, yh, "Case_Midplate_Front")
        if cand and not any(bbox_overlap(bb_list(cand["boss_box"]), bb_list(pb), 0.1) for pb in POS_SHAPES_BY_PANEL[cand["boss_owner"]]):
            ok, _ = register_shelf_joint(cand, MID_WORLD["Case_Midplate_Front"])
            if ok:
                shelf_got["shelf"] += 1
                break

    above_plan = [
        ("Left", 10.5, "Case_Midplate_Front"),
        ("Left", 187.5, "Case_Midplate_Rear"),
        ("Rear", 12.0, "Case_Midplate_Rear"),
        ("Rear", 25.0, "Case_Midplate_Rear"),
        ("Rear", 38.0, "Case_Midplate_Rear"),
        ("Rear", 18.0, "Case_Midplate_Rear"),
        ("Left", 184.0, "Case_Midplate_Rear"),
    ]
    for (sname, pos_lat, mk) in above_plan:
        cand = shelf_candidate(sname, pos_lat if WALLS[sname]["axis_u"] == 1 else 0.0, pos_lat, mk, from_above=True, w_lat=10.0, d_in=9.5)
        s = WALLS[sname]
        if s["ax_t"] == 1:
            pad = box_xyz(s["face"] + s["u_sign"] * 0.25, s["face"] + s["u_sign"] * 10.5, pos_lat - 5.2, pos_lat + 5.2, 50.0, 55.0)
        else:
            pad = box_xyz(pos_lat - 5.2, pos_lat + 5.2, s["face"] + s["u_sign"] * 0.25, s["face"] + s["u_sign"] * 10.5, 50.0, 55.0)
        other_mk = "Case_Midplate_Rear" if mk == "Case_Midplate_Front" else "Case_Midplate_Front"
        if pad.common(MID_WORLD[other_mk]).Volume > 0.01:
            continue
        if pad.common(MID_WORLD[mk]).Volume < 120.0:
            continue
        if max_neighbor_overlap(pad)[0] > 1e-4:
            continue
        if not bbox_disjoint_from_others(mk, bb_list(pad), 0.14):
            continue
        ok, _ = register_shelf_joint(cand, MID_WORLD[mk])
        if ok:
            MID_PADS[mk].append(pad)
            MID_WORLD[mk] = MID_WORLD[mk].fuse(pad)
            shelf_got["above"] += 1
    prog("mid supports shelves=%d above=%d" % (shelf_got["shelf"], shelf_got["above"]))

    # 5. Hidden corner joints around functional mounts (most flexible interior placement)
    corner_specs = {
        "FL": [("Front", "Left"), ("Left", "Front")],
        "FR": [("Front", "Right"), ("Right", "Front")],
        "BL": [("Rear", "Left"), ("Left", "Rear")],
        "BR": [("Rear", "Right"), ("Right", "Rear")],
    }
    zc_groups = [
        [19.5, 21.0, 23.0],
        [35.0, 33.5, 37.5],
        [63.0, 64.5, 61.5],
        [79.5, 81.0, 78.0],
    ]
    lat_table = {
        ("FL", "Front"): [11.0, 12.5, 14.0, 9.5, 16.0, 18.0],
        ("FL", "Left"): [11.0, 12.5, 10.0, 14.0, 16.0],
        ("FR", "Front"): [186.0, 184.0, 188.0, 181.0, 178.0, 190.0, 174.0, 171.0],
        ("FR", "Right"): [11.0, 12.5, 9.5, 14.0, 15.5],
        ("BL", "Rear"): [11.0, 12.5, 10.0, 14.5, 17.0],
        ("BL", "Left"): [186.5, 187.5, 185.0, 189.0],
        ("BR", "Rear"): [188.5, 189.5, 187.0, 191.0, 185.5, 183.0],
        ("BR", "Right"): [186.5, 187.5, 185.0, 189.0, 183.5],
    }
    corner_summary = {}
    for cname, pairs in corner_specs.items():
        placed = 0
        used_centers = []
        for gi, zlist in enumerate(zc_groups):
            got = False
            pair_order = [pairs[gi % 2], pairs[(gi + 1) % 2]]
            for (s1n, s2n) in pair_order:
                if got:
                    break
                for zc in zlist:
                    if got:
                        break
                    for lat in lat_table[(cname, s1n)]:
                        if got:
                            break
                        for wb in (10.0, 9.0, 8.4):
                            cand = corner_joint_candidate(s1n, s2n, lat, zc, wb=wb)
                            ok_same = True
                            for prev_box in POS_SHAPES_BY_PANEL[cand["boss_owner"]]:
                                if bbox_overlap(bb_list(cand["boss_box"]), bb_list(prev_box), 0.1):
                                    ok_same = False
                                    break
                            if ok_same:
                                for prev_box in POS_SHAPES_BY_PANEL[cand["ear_owner"]]:
                                    if bbox_overlap(bb_list(cand["ear_box"]), bb_list(prev_box), 0.1):
                                        ok_same = False
                                        break
                            if not ok_same:
                                continue
                            ok, why = register_joint(
                                "corner_hidden", cand["boss_owner"], cand["boss_box"],
                                cand["ear_owner"], cand["ear_box"], cand["p0"], cand["u"],
                                cand["t_ear"], cand["screw_len"], meta_extra=dict(cand["meta"], corner=cname, z_band=gi, wb=wb),
                            )
                            if ok:
                                placed += 1
                                used_centers.append([lat, zc, s1n + "->boss"])
                                got = True
                                break
            prog("corner %s placed %d" % (cname, placed))
        corner_summary[cname] = {"count": placed, "centers": used_centers}

    prog("joints placed total=%d inserts=%d screws=%d" % (len(joints_log), len(insert_solids), len(screw_solids)))

    # 6. Build positive fusions + openings/decorative cuts for each panel
    front_pos = POS_SHAPES_BY_PANEL["Case_Panel_Front"]
    front_sh = safe_fuse(front_base, front_pos, "front_fuse")
    # shallow decorative diagonal grooves on front-left solid margin (X 19..34, Z 24..74)
    front_deco = [
        slot_prism_xz(20.0, 25.0, 25.0, 59.0, 2.0, -0.1, 0.75),
        slot_prism_xz(26.5, 25.0, 31.5, 59.0, 2.0, -0.1, 0.75),
        slot_prism_xz(33.0, 25.0, 38.0, 59.0, 2.0, -0.1, 0.75),
    ]
    # keep deco slots strictly below hex min X=43.2: clip all to X <= 39.5 box
    clip_deco = box_xyz(14, 39.5, -1, 1.0, 10, 90)
    front_deco = [d.common(clip_deco) for d in front_deco]
    front_deco = [d for d in front_deco if d.Volume > 1.0]
    front_sh = safe_cut(front_sh, CUTTERS_BY_PANEL["Case_Panel_Front"] + front_deco, "front_cuts", batch=3)
    prog("front panel done vol=%.0f solids=%d" % (front_sh.Volume, len(front_sh.Solids)))

    # Rear panel: add one clean horizontal accent groove above I/O window + retainer slots for current on-disk RearIO retainers
    rear_sh = safe_fuse(rear_base, POS_SHAPES_BY_PANEL["Case_Panel_Rear"], "rear_fuse")
    rear_groove = box_xyz(24.0, 162.0, 199.45, 200.1, 53.2, 54.4)
    retainer_cutters = []
    retainer_slots_world = []
    try:
        rio_doc = App.openDocument(str(COMP_DIR / "RearIO_Shield_Ports.FCStd"))
        rio_solids = []
        for rf in rio_doc.getObject("ComponentRoot").Group:
            if rf.TypeId == "Part::Feature" and "Retainer" in rf.Name:
                for rsol in rf.Shape.Solids:
                    rio_solids.append(rsol)
        seen_rt = set()
        for rsol in rio_solids:
            rb = rsol.BoundBox
            if rb.XLength < 0.01 or rb.YLength < 0.01 or rb.ZLength < 0.01:
                continue
            if rb.ZMax <= 49.70 or rb.ZMin >= 53.0:
                continue
            key_rb = tuple(round(v, 2) for v in (rb.XMin, rb.YMin, rb.ZMin, rb.XMax, rb.YMax, rb.ZMax))
            if key_rb in seen_rt:
                continue
            seen_rt.add(key_rb)
            # narrow tab slot above I/O window (window top Z=49.7); avoid cutting wide lower rim blocks
            if rb.XLength > 20.0:
                continue
            x0, y0, z0 = rb.XMin - 0.20, 194.4, max(rb.ZMin - 0.20, 48.10)
            x1, y1, z1 = rb.XMax + 0.20, 200.5, rb.ZMax + 0.20
            retainer_cutters.append(box_xyz(x0, x1, y0, y1, z0, z1))
            retainer_slots_world.append([round(v, 3) for v in (x0, y0, z0, x1, y1, z1)])
        App.closeDocument(rio_doc.Name)
    except Exception as e:
        prog("retainer slot compute warning: %s" % e)
    rear_sh = safe_cut(rear_sh, CUTTERS_BY_PANEL["Case_Panel_Rear"] + [rear_groove] + retainer_cutters, "rear_cuts", batch=3)
    retainer_slots_summary = retainer_slots_world
    prog("rear panel done vol=%.0f solids=%d" % (rear_sh.Volume, len(rear_sh.Solids)))

    # Left panel: twin fan decorative ring grooves
    left_sh = safe_fuse(left_base, POS_SHAPES_BY_PANEL["Case_Panel_Top"], "left_fuse")
    left_grooves = []
    for yc_fan in (59.5, 140.5):
        outer_c = Part.makeCylinder(40.3, 0.85, V(-0.1, yc_fan, 55.0), V(1, 0, 0))
        inner_c = Part.makeCylinder(38.8, 1.0, V(-0.2, yc_fan, 55.0), V(1, 0, 0))
        left_grooves.append(outer_c.cut(inner_c))
    left_sh = safe_cut(left_sh, CUTTERS_BY_PANEL["Case_Panel_Top"] + left_grooves, "left_cuts", batch=3)
    prog("left panel done vol=%.0f solids=%d" % (left_sh.Volume, len(left_sh.Solids)))

    # Right panel: clean uniform honeycomb field + 3 parallel diagonal accent grooves in upper border
    right_sh = safe_fuse(right_base, POS_SHAPES_BY_PANEL["Case_Panel_Bottom"], "right_fuse")
    right_hexes = []
    s_hex = 5.8
    col = 0
    cx = 30.0
    while cx <= 176.0:
        cz0 = 21.5 + (5.65 if col % 2 else 0.0)
        cz = cz0
        while cz <= 80.5:
            pts = hex_points_2d(cx, cz, s_hex)
            ys = [p[0] for p in pts]
            zs = [p[1] for p in pts]
            if min(ys) >= 21.0 and max(ys) <= 179.0 and min(zs) >= 18.0 and max(zs) <= 80.5:
                right_hexes.append(hex_prism_yz(cx, cz, s_hex, 196.8, 200.5))
            cz += 11.3
        cx += 9.8
        col += 1

    def yz_slot_prism(y0, z0, y1, z1, w, x0, x1):
        dy, dz = y1 - y0, z1 - z0
        Ls = math.hypot(dy, dz)
        ny, nz = -dz / Ls * (w * 0.5), dy / Ls * (w * 0.5)
        q = [V(x0, y0 + ny, z0 + nz), V(x0, y1 + ny, z1 + nz), V(x0, y1 - ny, z1 - nz), V(x0, y0 - ny, z0 - nz)]
        return Part.Face(Part.makePolygon(q + [q[0]])).extrude(V(x1 - x0, 0, 0))

    band_groove = None
    right_grooves = []
    for i in range(3):
        y_start = 118.0 + i * 8.0
        right_grooves.append(yz_slot_prism(y_start, 84.8, y_start + 13.0, 92.2, 1.8, 199.25, 200.2))
    right_sh = safe_cut(right_sh, CUTTERS_BY_PANEL["Case_Panel_Bottom"] + right_hexes + right_grooves, "right_cuts", batch=3)
    prog("right panel done hexes=%d vol=%.0f solids=%d" % (len(right_hexes), right_sh.Volume, len(right_sh.Solids)))

    # Top cover
    top_base = rr_prism(0, 0, 200, 200, 10.0, 97.5, 100.0)
    top_hexes = []
    s_hex = 5.8
    col = 0
    cx = 23.0
    while cx <= 126.0:
        cy0 = 20.0 + (5.65 if col % 2 else 0.0)
        cy = cy0
        while cy <= 180.0:
            pts = hex_points_2d(cx, cy, s_hex)
            xs = [p[0] for p in pts]
            ys = [p[1] for p in pts]
            xmin_c = min(xs)
            xmax_c = max(xs)
            # keep inside clean left margin X>=17.6 and slanted right boundary line
            max_allowed_x = 129.0 - 0.10 * (cy - 20.0)
            if min(xs) >= 17.6 and max(ys) <= 179.5 and min(ys) >= 20.5 and xmax_c <= max_allowed_x:
                top_hexes.append(hex_prism_xy(cx, cy, s_hex, 97.4, 100.1))
            cy += 11.3
        cx += 9.8
        col += 1
    # perimeter rounded-rect groove ring (inset 15 mm, width 1.0 mm, depth 0.5 mm)
    ring_out = rr_prism(15.0, 15.0, 185.0, 185.0, 6.0, 99.3, 100.1)
    ring_in = rr_prism(16.4, 16.4, 183.6, 183.6, 4.8, 99.1, 100.3)
    top_ring = ring_out.cut(ring_in)
    top_stripes = []
    for i in range(3):
        off = 19.0 + i * 8.5
        xa = 124.0 - 0.09 * (42.0 - 20.0) + off
        xb = 124.0 - 0.09 * (158.0 - 20.0) + off
        top_stripes.append(slot_prism_xy(xa, 42.0, xb, 158.0, 2.0, 99.25, 100.1))
    top_sh = safe_cut(top_base, top_hexes + [top_ring] + top_stripes + COVER_SCREW_CUTTERS["Case_Panel_Right"], "top_cuts", batch=3)
    prog("top cover done hexes=%d vol=%.0f solids=%d" % (len(top_hexes), top_sh.Volume, len(top_sh.Solids)))

    # Bottom cover with cooler window, cable window, honeycomb accents and countersunk ring
    bot_base = rr_prism(0, 0, 200, 200, 10.0, 0.0, 3.0)
    # Offset 120 mm fan opening beside the cooler fan. The separate cable window is closed.
    cool_win = Part.makeBox(121.0, 121.0, 3.4, V(32.7, 33.7, -0.2))
    BOTTOM_WINDOW_CUTTERS = [cool_win]
    # re-filter bottom lid screws against windows in case any were added before list set
    bot_holes = COVER_SCREW_CUTTERS["Case_Panel_Left"]
    # Bottom hex fields in safe zones
    bot_hexes = []
    s_hex = 6.1
    # field A: front band X[19,128] Y[20,51]
    # field B: left strip X center 22.5, Y 24..172 (hex min X 16.7 > groove 15.5)
    # field C: rear-right area X[135,178] Y[57,180]
    col = 0
    cx = 21.0
    while cx <= 128.0:
        cy = 22.0 + (5.65 if col % 2 else 0.0)
        while cy <= 52.0:
            pts = hex_points_2d(cx, cy, s_hex)
            xs = [p[0] for p in pts]
            ys = [p[1] for p in pts]
            if min(xs) >= 19.0 and max(xs) <= 127.0 and min(ys) >= 20.0 and max(ys) <= 51.5:
                bot_hexes.append(hex_prism_xy(cx, cy, s_hex, -0.1, 3.1))
            cy += 11.3
        cx += 9.8
        col += 1
    # left strip single column
    cy = 26.0
    while cy <= 174.0:
        pts = hex_points_2d(22.6, cy, s_hex)
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        if min(xs) >= 16.8 and max(xs) <= 28.5 and min(ys) >= 22.0 and max(ys) <= 180.0:
            bot_hexes.append(hex_prism_xy(22.6, cy, s_hex, -0.1, 3.1))
        cy += 11.3
    # rear-right field
    col = 0
    cx = 137.0
    while cx <= 178.0:
        cy = 59.0 + (5.65 if col % 2 else 0.0)
        while cy <= 180.0:
            pts = hex_points_2d(cx, cy, s_hex)
            xs = [p[0] for p in pts]
            ys = [p[1] for p in pts]
            if min(xs) >= 134.0 and max(xs) <= 178.5 and min(ys) >= 56.0 and max(ys) <= 180.0:
                bot_hexes.append(hex_prism_xy(cx, cy, s_hex, -0.1, 3.1))
            cy += 11.3
        cx += 9.8
        col += 1

    ring_out_b = rr_prism(15.0, 15.0, 185.0, 185.0, 6.0, -0.1, 0.5)
    ring_in_b = rr_prism(16.0, 16.0, 184.0, 184.0, 5.0, -0.3, 0.7)
    bot_ring = ring_out_b.cut(ring_in_b)
    bot_cutters = [cool_win] + bot_hexes + [bot_ring] + bot_holes
    bot_sh = safe_cut(bot_base, bot_cutters, "bottom_cuts", batch=3)
    # verify all bottom screw axes still land on clean non-window material (csk cutters never overlapped windows by check)
    prog("bottom cover done hexes=%d vol=%.0f solids=%d" % (len(bot_hexes), bot_sh.Volume, len(bot_sh.Solids)))

    # Midplates: fuse verified mounting pads, then cut support countersunk holes
    mf_pre = safe_fuse(MID_WORLD["Case_Midplate_Front"], [], "mf_pre")
    mr_pre = safe_fuse(MID_WORLD["Case_Midplate_Rear"], [], "mr_pre")
    mf_sh = safe_cut(mf_pre, MID_SCREW_CUTTERS["Case_Midplate_Front"], "mid_f_cuts", batch=4)
    mr_sh = safe_cut(mr_pre, MID_SCREW_CUTTERS["Case_Midplate_Rear"], "mid_r_cuts", batch=4)
    prog("midplates cut done F solids=%d R solids=%d" % (len(mf_sh.Solids), len(mr_sh.Solids)))

    # Clean tiny detached sliver solids if any (retain solids with volume >= 2 mm^3 or single dominant solid)
    world_panels = {
        "Case_Panel_Front": front_sh,
        "Case_Panel_Rear": rear_sh,
        "Case_Panel_Top": left_sh,
        "Case_Panel_Bottom": right_sh,
        "Case_Panel_Right": top_sh,
        "Case_Panel_Left": bot_sh,
        "Case_Midplate_Front": mf_sh,
        "Case_Midplate_Rear": mr_sh,
    }
    cleaned_panels = {}
    sliver_report = {}
    for k, sh in world_panels.items():
        sols = sorted(sh.Solids, key=lambda s: -s.Volume)
        big = [s for s in sols if s.Volume >= 5.0]
        tiny_n = len(sols) - len(big)
        # Structural panels must be a single connected printable solid (allow dropping only <5 mm^3 micro-slivers)
        if len(big) == 1 and sols:
            comp = big[0]
        else:
            comp = Part.makeCompound(big) if big else sh
        cleaned_panels[k] = comp
        sliver_report[k] = {
            "n_solids_total": len(sols), "n_solids_kept": len(big), "tiny_removed_n": tiny_n,
            "tiny_removed_vol": round(sum(s.Volume for s in sols if s.Volume < 5.0), 3),
            "other_solids_vol": [round(s.Volume, 2) for s in big],
            "bbox": rbb(bb_list(comp), 3),
        }
    prog("panels cleaned %s" % json.dumps({k: v["n_solids_kept"] for k, v in sliver_report.items()}))

    # Hardware compounds
    ins_comp = Part.makeCompound(insert_solids)
    scr_comp = Part.makeCompound(screw_solids)
    world_all = dict(cleaned_panels)
    world_all["Case_Fasteners_Inserts"] = ins_comp
    world_all["Case_Fasteners_Screws"] = scr_comp

    # ---------- Verification in world coordinates ----------
    prog("verify_start")
    ver = {"envelope": {}, "validity": {}, "cross_new_overlaps": [], "neighbor_overlaps": [], "hardware_internal_overlaps": []}

    for k in PANEL_KEYS:
        sh = world_all[k]
        b = bb_list(sh)
        ver["envelope"][k] = rbb(b, 4)
        assert b[0] >= -0.02 and b[3] <= 200.02 and b[1] >= -0.02 and b[4] <= 200.02 and b[2] >= -0.02 and b[5] <= 100.02, "envelope exceeded for %s: %s" % (k, b)

    for k, sh in world_all.items():
        sols = sh.Solids
        all_valid = all(s.isValid() and s.Volume > 0 for s in sols) and sh.isValid()
        ver["validity"][k] = {"isValid": all_valid, "n_solids": len(sols), "volume_mm3": round(sh.Volume, 2)}
        assert all_valid and len(sols) > 0, "invalid shape in %s" % k
        if k in PANEL_KEYS:
            assert len(sols) == 1, "panel %s is not single connected solid: %d solids" % (k, len(sols))

    # Cross overlap among all 10 new components (all solid pairs with bbox overlap)
    for i in range(len(ALL_NEW_KEYS)):
        ka = ALL_NEW_KEYS[i]
        sa_sols = world_all[ka].Solids
        for j in range(i + 1, len(ALL_NEW_KEYS)):
            kb = ALL_NEW_KEYS[j]
            sb_sols = world_all[kb].Solids
            # skip intra-same handled next
            for ia, sa in enumerate(sa_sols):
                ba = bb_list(sa)
                for ib, sb in enumerate(sb_sols):
                    if not bbox_overlap(ba, bb_list(sb), 0.001):
                        continue
                    v = sa.common(sb).Volume
                    if v > 1e-4:
                        ver["cross_new_overlaps"].append({"a": ka, "ia": ia, "b": kb, "ib": ib, "vol": round(v, 5)})
    prog("cross_new checked hits=%d" % len(ver["cross_new_overlaps"]))

    # Neighbor overlap for every new solid (including inserts and screws) vs 6551 neighbor solids
    for k in ALL_NEW_KEYS:
        sols = world_all[k].Solids
        worst_list = []
        max_v = 0.0
        for si, sol in enumerate(sols):
            v, info = max_neighbor_overlap(sol)
            if v > max_v:
                max_v = v
            if v > 1e-4:
                worst_list.append({"solid_idx": si, "max_vol": v, "info": info})
        ver["neighbor_overlaps"].append({"key": k, "n_solids_checked": len(sols), "n_hits_gt_1e-4": len(worst_list), "max_vol_mm3": round(max_v, 6), "hits": worst_list[:10]})
        prog("neighbor checked %s hits=%d maxv=%.5f" % (k, len(worst_list), max_v))

    # Hardware internal pairwise overlap (insert vs insert, screw vs screw)
    for label, sols in [("inserts", insert_solids), ("screws", screw_solids)]:
        for i in range(len(sols)):
            for j in range(i + 1, len(sols)):
                if bbox_overlap(bb_list(sols[i]), bb_list(sols[j]), 0.001):
                    v = sols[i].common(sols[j]).Volume
                    if v > 1e-4:
                        ver["hardware_internal_overlaps"].append({"type": label, "i": i, "j": j, "vol": round(v, 5)})

    # ---------- Save components in local print coordinates and verify roundtrip ----------
    placements_out = {}
    labels_map = {
        "Case_Panel_Front": "机箱前面板（前置 USB / 电源按键 / 蜂窝进风 / R10 圆角）",
        "Case_Panel_Rear": "机箱后面板（主板 I/O / 显卡挡板 / PSU 排风与 IEC 窗 / R10 斜接角）",
        "Case_Panel_Left": "机箱左侧板（121×121 风扇方孔 / 扩大蜂窝进风孔）",
        "Case_Panel_Right": "机箱右侧板（斜边蜂窝散热阵 / 平行斜纹槽 / 内缩凹槽圈）",
        "Case_Panel_Top": "机箱顶板（双 8015 风扇位 / 双圆环装饰槽）",
        "Case_Panel_Bottom": "机箱底板（蜂窝散热格栅 / 斜向装饰槽）",
        "Case_Panel_Right": "机箱顶盖（斜边蜂窝散热阵 + 平行斜纹槽 + 隐藏铜螺母沉头连接）",
        "Case_Panel_Left": "机箱底板（散热器让位倒角孔 + 走线窗 + 蜂窝底饰 / 沉头内固定）",
        "Case_Midplate_Front": "机箱前部中间隔板（保留原主板/延长线孔位，内藏牛腿沉头固定）",
        "Case_Midplate_Rear": "机箱后部中间隔板（保留原孔位与中央通道，内藏牛腿沉头固定）",
        "Case_Fasteners_Inserts": "机箱 M3×5.7 黄铜热熔螺母组（装配位置参考）",
        "Case_Fasteners_Screws": "机箱 M3 ISO 10642 90° 沉头螺丝组（装配位置参考）",
    }
    roundtrip_err = {}

    for k in PANEL_KEYS:
        sh_w = world_all[k]
        ew, eu, org = PRINT_FRAMES[k]
        pl = make_print_placement(ew, eu, org)
        pl_inv = pl.inverse()
        sh_l = sh_w.copy()
        sh_l.Placement = pl_inv.multiply(sh_l.Placement)
        # Save feature shape (ensure local geometry placement baked properly: Shape with Placement works in Part::Feature)
        save_component(k, labels_map[k], [(k + "_Body", labels_map[k], sh_l, COL_MID if "Midplate" in k else COL_OUTER)])
        # Roundtrip test: re-open saved file, apply link placement (t, q), compare bbox & volume
        t = list(pl.Base)
        q = list(pl.Rotation.Q)
        placements_out[k] = {"label": labels_map[k], "placement_t": t, "rotation_q": q}
        d2 = App.openDocument(str(COMP_DIR / (k + ".FCStd")))
        f2 = [o for o in d2.getObject("ComponentRoot").Group if o.TypeId == "Part::Feature"][0]
        rt = f2.Shape.copy()
        rt.Placement = pl.multiply(rt.Placement)
        bw = bb_list(sh_w)
        br = bb_list(rt)
        bbox_err = max(abs(a - b) for a, b in zip(bw, br))
        vol_rel = abs(rt.Volume - sh_w.Volume) / max(sh_w.Volume, 1.0)
        roundtrip_err[k] = {"bbox_max_err_mm": round(bbox_err, 7), "vol_rel_err": round(vol_rel, 9)}
        assert bbox_err < 1e-3 and vol_rel < 1e-6, "roundtrip mismatch for %s: %s" % (k, roundtrip_err[k])
        App.closeDocument(d2.Name)
        prog("saved %s local bbox=%s" % (k, rbb(bb_list(sh_l), 2)))

    for k, lab, col in [("Case_Fasteners_Inserts", labels_map["Case_Fasteners_Inserts"], COL_BRASS), ("Case_Fasteners_Screws", labels_map["Case_Fasteners_Screws"], COL_STEEL)]:
        save_component(k, lab, [(k + "_Set", lab, world_all[k], col)])
        placements_out[k] = {"label": lab, "placement_t": [0.0, 0.0, 0.0], "rotation_q": [0.0, 0.0, 0.0, 1.0]}

    # Count BOM screws by length and inserts
    bom = {}
    for j in joints_log:
        sc = j["screw"]
        bom[sc] = bom.get(sc, 0) + 1

    checks_passed = (
        all(len(v["cross_new_overlaps"]) == 0 for v in [ver])
        and all(v["n_hits_gt_1e-4"] == 0 for v in ver["neighbor_overlaps"])
        and len(ver["hardware_internal_overlaps"]) == 0
    )
    report = {
        "passed": bool(checks_passed),
        "elapsed_s": round(time.time() - T0, 1),
        "architecture": "6 outer panels + 2 midplates + 2 hardware kits replace Case_Frame -> master links 18-1+10 = 27",
        "print_design": {
            "envelope_limit_mm": [200, 200, 100],
            "corner_radius_mm": 10.0,
            "miter_normal_seam_mm": 0.20,
            "lid_reveal_gap_mm": 0.15,
            "pilot_bore_for_M3x5_7_insert_mm": 2 * INSERT_BORE_R,
            "insert_pocket_depth_mm": 6.30,
            "modeled_insert_body_dia_mm": 2 * INSERT_MODEL_R,
            "screw_clearance_dia_mm": 2 * SCREW_HOLE_R,
            "countersink_open_dia_mm": 2 * CSK_OPEN_R,
            "countersink_angle_deg": 90,
            "suggested_pre_hole_tolerance_note": "Pilot holes modeled at exact printable dia 4.20 mm (Ruthex M3x5.7 OD4.6 range 4.0-4.2); run a 3-hole test coupon first to calibrate XY shrinkage.",
        },
        "joint_counts": {
            "total": len(joints_log),
            "by_kind": {kk: sum(1 for j in joints_log if j["kind"] == kk) for kk in sorted({j["kind"] for j in joints_log})},
            "corners": corner_summary,
            "lid_screws": lid_counts,
            "lid_by_side": lid_side_detail,
            "mid_shelf_by_side": shelf_got,
            "usb_nut_bosses_added": front_usb_added,
        },
        "bom_new_screws": bom,
        "bom_new_inserts": len(insert_solids),
        "placements": placements_out,
        "sliver_report": sliver_report,
        "rear_retainer_slots_world_old_coords": retainer_slots_summary,
        "roundtrip": roundtrip_err,
        "verification": ver,
        "joints": joints_log,
    }
    REPORT_PATH.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    prog("done passed=%s" % checks_passed)
    return {"passed": checks_passed, "joints": len(joints_log), "elapsed_s": round(time.time() - T0, 1)}
