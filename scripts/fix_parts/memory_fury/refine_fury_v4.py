# -*- coding: utf-8 -*-
"""FURY Beast DDR4 v4: sculpted closed U-sleeve with fused contoured cap bridge + curved insertion PCB + crisp upright solid lettering."""
import json
import math
import os
import sys
import time
import traceback
from pathlib import Path

sys.dont_write_bytecode = True
import FreeCAD as App
import Part

ROOT = Path(r"D:/Develop/Projects/computer cases/ITX200_AORUS_PROJECT")
STANDALONE_PATH = ROOT / "cad/components/Kingston_FURY_Beast_DDR4.FCStd"
KIT_PATH = ROOT / "cad/components/verified_parts/Memory_DDR4_Kit.FCStd"
REPORT_PATH = ROOT / "references/normal_assembly/fix_memory_fury_v4_report.json"

BASE = dict(
    pcb_len=133.35, pcb_h=31.25, pcb_t=1.35,
    pitch=0.85, pad_w=0.60, pad_t=0.035,
    pin_indices=list(range(0, 77)) + list(range(83, 150)),
    pin_x0_world=31.675,
    notch_cx_world=100.575, notch_w=1.50,
    notch_arch_c_local_z=-3.52, notch_r=0.75,
    arc_sagitta=0.35,
    side_notch_depth=2.10,
    side_notch_h_ranges=[(8.00, 11.00), (14.60, 17.60)],
    side_notch_r=0.60,
    edge_bevel=0.55,
    hole_d=1.45, hole_x_from_end=2.05, hole_h_above_edge=2.65,
    chip_w=10.5, chip_t=0.95,
    chip_xs_xm=[15.5, 28.0, 40.5, 53.0, 80.35, 92.85, 105.35, 117.85],
    hs_len=128.45, hs_y_inner=1.68, hs_y_outer=3.15,
    color_pcb=(0.075, 0.13, 0.10),
    color_gold=(0.90, 0.72, 0.20),
    color_chip=(0.11, 0.12, 0.14),
    color_smd=(0.48, 0.45, 0.38),
    color_hs=(0.10, 0.10, 0.115),
    color_accent=(0.25, 0.25, 0.29),
    color_text=(0.66, 0.67, 0.71),
    font_bold=r"C:/Windows/Fonts/arialbd.ttf",
    font_italic=r"C:/Windows/Fonts/arialbi.ttf",
)

# Official top contour (xm from PCB left, h mm above insertion edge): left fin block 34 -> saddle 31.98 -> gentle slope -> right DDR4 block 34
TOP_CONTOUR_XM_H = [
    (131.45, 31.98), (128.6, 31.98), (127.3, 33.85), (126.5, 34.0),
    (111.3, 34.0), (110.5, 33.8), (61.0, 32.2), (38.5, 31.98),
    (36.2, 31.98), (35.4, 34.0), (4.5, 34.0), (3.7, 31.98), (1.90, 31.98),
]


def u2x(xm, P):
    return xm - 0.5 * P["pcb_len"]


def arc_circle(P):
    hl = P["pcb_len"] * 0.5
    s = P["arc_sagitta"]
    zc = -(hl * hl + s * s) / (2.0 * s)
    return zc, -zc


def z_arc(x, P):
    zc, R = arc_circle(P)
    return zc + math.sqrt(max(0.0, R * R - x * x))


def prism_xz(points_xz, y_start, y_len):
    vs = [App.Vector(x, y_start, z) for (x, z) in points_xz]
    vs.append(vs[0])
    return Part.Face(Part.makePolygon(vs)).extrude(App.Vector(0.0, y_len, 0.0))


def _area(pts):
    s = 0.0
    n = len(pts)
    for i in range(n):
        x0, z0 = pts[i]
        x1, z1 = pts[(i + 1) % n]
        s += x0 * z1 - x1 * z0
    return 0.5 * s


def inset_convex_poly(pts, d):
    p = list(pts)
    if _area(p) < 0:
        p = list(reversed(p))
    n = len(p)
    cx = sum(x for x, _ in p) / n
    cz = sum(z for _, z in p) / n
    min_h = 1e9
    raw = []
    for i in range(n):
        x0, z0 = p[i]
        x1, z1 = p[(i + 1) % n]
        dx, dz = x1 - x0, z1 - z0
        ln = math.hypot(dx, dz)
        nx, nz = -dz / ln, dx / ln
        mx, mz = (x0 + x1) * 0.5, (z0 + z1) * 0.5
        if (cx - mx) * nx + (cz - mz) * nz < 0:
            nx, nz = -nx, -nz
        min_h = min(min_h, (cx - x0) * nx + (cz - z0) * nz)
        raw.append((nx, nz))
    d_eff = min(d, 0.42 * min_h)
    lines = [(nx, nz, nx * p[i][0] + nz * p[i][1] + d_eff) for i, (nx, nz) in enumerate(raw)]
    out = []
    for i in range(n):
        n1x, n1z, c1 = lines[i - 1]
        n2x, n2z, c2 = lines[i]
        det = n1x * n2z - n2x * n1z
        if abs(det) < 1e-12:
            out.append((p[i][0], p[i][1]))
        else:
            out.append(((c1 * n2z - c2 * n1z) / det, (n1x * c2 - n2x * c1) / det))
    return out


def loft_frustum_xz(pts_bot, y_bot, pts_top, y_top):
    n = len(pts_bot)
    cx_b = sum(x for x, _ in pts_bot) / n
    cz_b = sum(z for _, z in pts_bot) / n
    cx_t = sum(x for x, _ in pts_top) / n
    cz_t = sum(z for _, z in pts_top) / n
    w_b = max(x for x, _ in pts_bot) - min(x for x, _ in pts_bot)
    w_t = max(x for x, _ in pts_top) - min(x for x, _ in pts_top)
    s = max(0.15, min(1.0, (w_t / w_b) if w_b > 1e-9 else 0.8))
    vb = [App.Vector(x, y_bot, z) for (x, z) in pts_bot]
    vt = [App.Vector(cx_t + (x - cx_b) * s, y_top, cz_t + (z - cz_b) * s) for (x, z) in pts_bot]
    center = App.Vector((cx_b + cx_t) * 0.5, (y_bot + y_top) * 0.5, (cz_b + cz_t) * 0.5)
    raw = [vb, list(reversed(vt))]
    for i in range(n):
        j = (i + 1) % n
        raw.append([vb[i], vb[j], vt[j], vt[i]])
    faces = []
    for poly in raw:
        f = Part.Face(Part.makePolygon(poly + [poly[0]]))
        if f.normalAt(0, 0).dot(f.CenterOfMass - center) < 0:
            f.reverse()
        faces.append(f)
    sol = Part.makeSolid(Part.makeShell(faces))
    if sol.Volume < 0:
        sol.reverse()
    try:
        rs = sol.removeSplitter()
        if rs is not None and rs.isValid() and len(rs.Solids) == 1:
            sol = rs
    except Exception:
        pass
    if sol.Volume < 0:
        sol.reverse()
    return sol


def quad_along_segment(p1, p2, off, half_w):
    x1, z1 = p1
    x2, z2 = p2
    dx, dz = x2 - x1, z2 - z1
    ln = math.hypot(dx, dz)
    nx, nz = -dz / ln, dx / ln
    return [
        (x1 + nx * (off + half_w), z1 + nz * (off + half_w)),
        (x2 + nx * (off + half_w), z2 + nz * (off + half_w)),
        (x2 + nx * (off - half_w), z2 + nz * (off - half_w)),
        (x1 + nx * (off - half_w), z1 + nz * (off - half_w)),
    ]


def make_text_solids(text, font_path, cap_h, cx, cz, target_w=None, tracking=0.0, y_base_abs=3.12, thickness=0.10, side=-1):
    """Build planar text faces then place in XZ plane so:
    - advance (+x_txt) = (-X_local for side=-1 viewed from -Y; +X_local for side=+1 viewed from +Y)
    - letter tops (+y_txt) = -Z_local (toward far ridge, so with gold fingers down & ridge up text reads upright non-mirrored).
    """
    fsize0 = cap_h / 0.93475
    c_ref = Part.makeWireString("H", font_path, fsize0, 0.0)
    f_ref = Part.makeFace(c_ref[0], "Part::FaceMakerBullseye")
    fsize = cap_h / (f_ref.BoundBox.YLength / fsize0)
    char_faces, widths = [], []
    for ch in text:
        if ch == " ":
            char_faces.append(None)
            widths.append(fsize * 0.45)
        else:
            cl = Part.makeWireString(ch, font_path, fsize, 0.0)
            f = Part.makeFace(cl[0], "Part::FaceMakerBullseye")
            if f.isNull() or not f.isValid():
                raise RuntimeError("Invalid char face " + ch)
            char_faces.append(f)
            widths.append(f.BoundBox.XLength)
    n = len(text)
    sum_w = sum(widths)
    if target_w is not None and n > 1:
        gap_x = max(0.06, (target_w - sum_w) / (n - 1)) if (target_w - sum_w) / (n - 1) >= 0.06 else max(0.06, tracking)
    else:
        gap_x = max(0.05, tracking)
    cursor = 0.0
    xy_faces = []
    for f, w in zip(char_faces, widths):
        if f is not None:
            fc = f.copy()
            bb = f.BoundBox
            fc.translate(App.Vector(cursor - bb.XMin, -bb.YMin, 0.0))
            xy_faces.append(fc)
        cursor += w + gap_x
    span = max(cursor - gap_x, 1e-6)
    for fc in xy_faces:
        fc.translate(App.Vector(-span * 0.5, 0.0, 0.0))

    if side == -1:
        # out_x = -x_t, out_y = -z_t, out_z = -y_t (det +1)
        M = App.Matrix(-1, 0, 0, 0, 0, 0, -1, 0, 0, -1, 0, 0, 0, 0, 0, 1)
    else:
        # out_x = +x_t, out_y = +z_t, out_z = -y_t (det +1)
        M = App.Matrix(1, 0, 0, 0, 0, 0, 1, 0, 0, -1, 0, 0, 0, 0, 0, 1)
    R = App.Rotation(M)
    rot_pl = App.Placement(App.Vector(0.0, side * y_base_abs, 0.0), R)
    placed = []
    for f in xy_faces:
        fc = f.copy()
        fc.Placement = rot_pl.multiply(fc.Placement)
        placed.append(fc)
    tb = Part.makeCompound(placed).BoundBox
    sh_pl = App.Placement(App.Vector(cx - (tb.XMin + tb.XMax) * 0.5, 0.0, cz - (tb.ZMin + tb.ZMax) * 0.5), App.Rotation())
    normal = App.Vector(0.0, float(side), 0.0)
    solids = []
    for f in placed:
        fc = f.copy()
        fc.Placement = sh_pl.multiply(fc.Placement)
        s = fc.extrude(normal * thickness)
        if s is None or s.isNull() or not s.isValid():
            raise RuntimeError("Invalid text extrusion " + text)
        solids.append(s)
    return solids


def build_pcb_curved(P):
    t = P["pcb_t"]
    hl = P["pcb_len"] * 0.5
    H = P["pcb_h"]
    y0 = -t * 0.5
    V3 = lambda x, z: App.Vector(x, y0, z)
    edges = []
    start_pt = (-hl + P["edge_bevel"], z_arc(-hl + P["edge_bevel"], P))
    cur = list(start_pt)

    def line_to(x, z):
        nonlocal cur
        if math.hypot(x - cur[0], z - cur[1]) > 1e-9:
            edges.append(Part.makeLine(V3(cur[0], cur[1]), V3(x, z)))
        cur = [x, z]

    def arc_to(xe, ze):
        nonlocal cur
        xm = 0.5 * (cur[0] + xe)
        edges.append(Part.Arc(V3(cur[0], cur[1]), V3(xm, z_arc(xm, P)), V3(xe, ze)).toShape())
        cur = [xe, ze]

    def corner_arc_to(cx, cz, xe, ze):
        nonlocal cur
        a0 = math.atan2(cur[1] - cz, cur[0] - cx)
        a1 = math.atan2(ze - cz, xe - cx)
        da = (a1 - a0 + math.pi) % (2.0 * math.pi) - math.pi
        amid = a0 + da * 0.5
        r = math.hypot(cur[0] - cx, cur[1] - cz)
        edges.append(Part.Arc(V3(cur[0], cur[1]), V3(cx + r * math.cos(amid), cz + r * math.sin(amid)), V3(xe, ze)).toShape())
        cur = [xe, ze]

    nc_xl = (P["notch_cx_world"] - 95.0) - P["notch_w"] * 0.5
    nc_xr = (P["notch_cx_world"] - 95.0) + P["notch_w"] * 0.5
    z_arch_c = P["notch_arch_c_local_z"]
    nr = P["notch_r"]
    ncx = 0.5 * (nc_xl + nc_xr)

    arc_to(nc_xl, z_arc(nc_xl, P))
    line_to(nc_xl, z_arch_c)
    edges.append(Part.Arc(V3(nc_xl, z_arch_c), V3(ncx, z_arch_c - nr), V3(nc_xr, z_arch_c)).toShape())
    cur = [nc_xr, z_arch_c]
    line_to(nc_xr, z_arc(nc_xr, P))
    arc_to(hl - P["edge_bevel"], z_arc(hl - P["edge_bevel"], P))
    line_to(hl, z_arc(hl, P) - P["edge_bevel"])

    d_in = P["side_notch_depth"]
    rr = P["side_notch_r"]
    x_ledge = hl - (d_in - rr)
    x_wall = hl - d_in
    for (h_lo, h_hi) in P["side_notch_h_ranges"]:
        z_top, z_bot = -h_lo, -h_hi
        line_to(hl, z_top)
        line_to(x_ledge, z_top)
        corner_arc_to(x_ledge, z_top - rr, x_wall, z_top - rr)
        line_to(x_wall, z_bot + rr)
        corner_arc_to(x_ledge, z_bot + rr, x_ledge, z_bot)
        line_to(hl, z_bot)
    z_bot_edge = -H
    line_to(hl, z_bot_edge + P["edge_bevel"])
    line_to(hl - P["edge_bevel"], z_bot_edge)
    line_to(-hl + P["edge_bevel"], z_bot_edge)
    line_to(-hl, z_bot_edge + P["edge_bevel"])

    xl_ledge, xl_wall = -x_ledge, -x_wall
    for (h_lo, h_hi) in reversed(P["side_notch_h_ranges"]):
        z_bot, z_top = -h_hi, -h_lo
        line_to(-hl, z_bot)
        line_to(xl_ledge, z_bot)
        corner_arc_to(xl_ledge, z_bot + rr, xl_wall, z_bot + rr)
        line_to(xl_wall, z_top - rr)
        corner_arc_to(xl_ledge, z_top - rr, xl_ledge, z_top)
        line_to(-hl, z_top)
    line_to(-hl, z_arc(-hl + P["edge_bevel"], P) - P["edge_bevel"])
    line_to(*start_pt)

    w = Part.Wire(edges)
    if not w.isClosed():
        raise RuntimeError("PCB outer wire not closed")
    face = Part.Face(w)
    pcb = face.extrude(App.Vector(0.0, t, 0.0))
    hr = P["hole_d"] * 0.5
    hx = hl - P["hole_x_from_end"]
    hz = -P["hole_h_above_edge"]
    for sx in (-1.0, 1.0):
        pcb = pcb.cut(Part.makeCylinder(hr, t + 0.6, App.Vector(sx * hx, -t * 0.5 - 0.3, hz), App.Vector(0, 1, 0)))
    return pcb


def build_gold_fingers_curved(P):
    t, pt, pw = P["pcb_t"], P["pad_t"], P["pad_w"]
    solids = []
    for i in P["pin_indices"]:
        xc = P["pin_x0_world"] + P["pitch"] * i - 95.0
        x0, x1 = xc - pw * 0.5, xc + pw * 0.5
        zt0, zt1 = z_arc(x0, P), z_arc(x1, P)
        Lf = 2.35 + 0.25 * (z_arc(xc, P) / (-P["arc_sagitta"]))
        zb = 0.5 * (zt0 + zt1) - Lf
        quad = [(x0, zt0), (x1, zt1), (x1, zb), (x0, zb)]
        solids.append(prism_xz(quad, -t * 0.5 - pt, pt))
        solids.append(prism_xz(quad, t * 0.5, pt))
    return Part.makeCompound(solids)


def build_closed_sculpted_housing(P, z_near, z_bot, z_map):
    hs_in, hs_out, L = P["hs_y_inner"], P["hs_y_outer"], P["hs_len"]
    xL, xR = -L * 0.5, L * 0.5
    # Outline in XZ: near insertion edge straight at z_near with bevelled corners, far contour = sculpted official top profile
    top_pts = [(u2x(xm, P), z_map(h)) for (xm, h) in TOP_CONTOUR_XM_H]  # goes right -> left (xm descending)
    outline = [(xL + 0.5, z_near), (xR - 0.5, z_near), (xR, z_near - 0.5)] + top_pts + [(xL, z_near - 0.5)]
    # Keep top_pts within X [xL, xR]: xm 1.9 -> u2x = -64.775 (slightly beyond xL -64.225) -> clamp X into [xL+0.1, xR-0.1]
    top_pts_c = [(min(max(x, xL + 0.12), xR - 0.12), z) for (x, z) in top_pts]
    # remove duplicate x if clamping created any
    tp_clean = []
    for p in top_pts_c:
        if not tp_clean or abs(p[0] - tp_clean[-1][0]) > 1e-6:
            tp_clean.append(p)
    outline = [(xL + 0.5, z_near), (xR - 0.5, z_near), (xR, z_near - 0.5)] + tp_clean + [(xL, z_near - 0.5)]

    front_plate = prism_xz(outline, hs_in, hs_out - hs_in)
    back_plate = prism_xz(outline, -hs_out, hs_out - hs_in)

    # Far sculpted closed top bridge: band between top contour and offset inward (+z toward z_near) by cap_t
    cap_t = 1.80
    bot_contour = [(x, z + cap_t) for (x, z) in reversed(tp_clean)]  # left -> right
    top_contour_lr = list(reversed(tp_clean))  # left -> right
    band_pts = top_contour_lr + bot_contour  # simple closed band polygon (top L->R, bottom R->L? bot_contour currently reversed -> check)
    # Construct clean non-self-intersecting polygon: top left->right then bottom right->left
    bot_lr = [(x, z + cap_t) for (x, z) in top_contour_lr]
    band_poly = top_contour_lr + list(reversed(bot_lr))
    far_bridge = prism_xz(band_poly, -hs_out, 2.0 * hs_out)

    # Near insertion closed bridge spanning full Y (seals front/back together at insertion side)
    nb_poly = [(xL, z_near), (xR, z_near), (xR, z_near - 1.80), (xL, z_near - 1.80)]
    near_bridge = prism_xz(nb_poly, -hs_out, 2.0 * hs_out)

    parts = [front_plate, back_plate, far_bridge, near_bridge]
    try:
        fused = parts[0].fuse(parts[1:])
        fused = fused.removeSplitter()
        if fused.isValid() and len(fused.Solids) == 1 and not fused.isNull():
            shell = fused
        else:
            shell = Part.makeCompound(parts)
    except Exception:
        shell = Part.makeCompound(parts)
    return shell


def build_stick_v4(z_near_local, P=BASE):
    t = P["pcb_t"]
    hs_in, hs_out = P["hs_y_inner"], P["hs_y_outer"]
    z_bot = -34.0
    z_near = z_near_local
    h_off_near = 3.2
    z_scale = abs(z_bot - z_near) / (34.0 - h_off_near)

    def z_map(h):
        return z_near + (z_bot - z_near) * ((h - h_off_near) / (34.0 - h_off_near))

    pcb_sh = build_pcb_curved(P)
    gf_sh = build_gold_fingers_curved(P)

    # DRAM chips in cavity between z_near-1.8-bridge and z_bot+1.8 cap (fit inside, no need avoid PCB as internal)
    cav_hi = z_near - 2.15
    cav_lo = z_bot + 2.15
    ch_h = min(13.0, (cav_hi - cav_lo) * 0.62)
    ch_cz = 0.5 * (cav_hi + cav_lo) - 0.5
    chips = []
    for xm in P["chip_xs_xm"]:
        xc = u2x(xm, P)
        for sy in (-1.0, 1.0):
            yb = t * 0.5 if sy > 0 else -t * 0.5 - P["chip_t"]
            chips.append(Part.makeBox(P["chip_w"], P["chip_t"], ch_h, App.Vector(xc - P["chip_w"] * 0.5, yb, ch_cz - ch_h * 0.5)))
    dram_sh = Part.makeCompound(chips)

    smd_z = ch_cz + ch_h * 0.5 + 0.55
    if smd_z > cav_hi - 0.45:
        smd_z = ch_cz - ch_h * 0.5 - 0.55
    smds = []
    for sy in (-1, 1):
        for k in range(22):
            x = -55.0 + k * 5.1
            yb = t * 0.5 if sy > 0 else -t * 0.5 - 0.30
            smds.append(Part.makeBox(1.25, 0.30, 0.56, App.Vector(x - 0.625, yb, smd_z - 0.28)))
    smd_sh = Part.makeCompound(smds)

    housing = build_closed_sculpted_housing(P, z_near, z_bot, z_map)

    # Groove quads on outer side faces from (xm, h) mapped via z_map
    groove_quads = []
    for xm_c in [97.05, 101.73, 106.42, 111.09, 115.80, 120.55]:
        h_lo, h_hi = 13.89 - 1.6, 13.89 + 1.6
        xt, xb = xm_c - 0.60 * (h_hi - 13.89), xm_c - 0.60 * (h_lo - 13.89)
        groove_quads.append([(u2x(x, P), z_map(h)) for (x, h) in [(xt - 0.52, h_hi), (xt + 0.52, h_hi), (xb + 0.52, h_lo), (xb - 0.52, h_lo)]])

    for quad_m in [
        [(96.80, 9.06), (103.00, 9.06), (107.17, 5.55), (100.95, 5.55)],
        [(107.69, 9.06), (113.92, 9.06), (118.07, 5.55), (111.84, 5.55)],
        [(118.58, 9.06), (124.81, 9.06), (128.96, 5.55), (122.74, 5.55)],
    ]:
        q = [(u2x(x, P), z_map(h)) for (x, h) in quad_m]
        groove_quads.append(inset_convex_poly(q, 0.14))

    for (x1, h1, x2, h2, hw) in [
        (72.69, 21.88, 92.13, 5.62, 0.40),
        (73.23, 23.37, 94.44, 5.62, 0.38),
        (73.59, 24.37, 96.00, 5.62, 0.34),
    ]:
        groove_quads.append(quad_along_segment((u2x(x1, P), z_map(h1)), (u2x(x2, P), z_map(h2)), 0.0, hw))

    zig_m = [(3.8, 22.5), (7.0, 20.4), (3.8, 18.3), (7.0, 16.2), (3.8, 14.1), (7.0, 12.0)]
    for i in range(len(zig_m) - 1):
        p1 = (u2x(zig_m[i][0], P), z_map(zig_m[i][1]))
        p2 = (u2x(zig_m[i + 1][0], P), z_map(zig_m[i + 1][1]))
        groove_quads.append(quad_along_segment(p1, p2, 0.0, 0.26))

    # 5 slanted fin channels on outer faces inside left fin block (h 28.8..33.3)
    fin_quads = []
    for xm_c in [11.97, 18.14, 24.31, 30.44, 36.65]:
        h_hi, h_lo = 33.3, 28.8
        xt = xm_c - 0.705 * (h_hi - 31.0)
        xb = xm_c - 0.705 * (h_lo - 31.0)
        fin_quads.append([(u2x(x, P), z_map(h)) for (x, h) in [(xt - 1.10, h_hi), (xt + 1.10, h_hi), (xb + 1.10, h_lo), (xb - 1.10, h_lo)]])

    s_cur = housing
    for side in (-1, 1):
        cutters = []
        for q in groove_quads:
            q_in = inset_convex_poly(q, 0.26)
            if side > 0:
                cutters.append(loft_frustum_xz(q_in, hs_out - 0.20, q, hs_out + 0.06))
            else:
                cutters.append(loft_frustum_xz(q, -hs_out - 0.06, q_in, -hs_out + 0.20))
        for q in fin_quads:
            q_in = inset_convex_poly(q, 0.45)
            if side > 0:
                cutters.append(loft_frustum_xz(q_in, hs_out - 0.24, q, hs_out + 0.06))
            else:
                cutters.append(loft_frustum_xz(q, -hs_out - 0.06, q_in, -hs_out + 0.24))
        cand = s_cur.cut(cutters)
        if cand is not None and not cand.isNull() and cand.isValid() and len(cand.Solids) >= 1 and len(cand.Solids) <= 2:
            s_cur = cand
        else:
            for c in cutters:
                try:
                    c2 = s_cur.cut(c)
                    if c2 is not None and not c2.isNull() and c2.isValid() and len(c2.Solids) >= 1 and len(c2.Solids) <= 2:
                        s_cur = c2
                except Exception:
                    pass

    # 5 blind angled grooves milled into the far sculpted top bridge cap surface (do NOT cut through cap into cavity!)
    # Groove Z goes from z_bot - 0.3 (above contour to cut cleanly through contour top) down to groove floor z_floor = z_bot + 1.15
    # Remaining cap floor thickness below groove = cap_t(1.80) - 1.15 = 0.65 mm -> cap stays sealed!
    # Cutter Z interval strictly [z_bot + 1.0, z_bot - 0.3] = [-33.0, -34.3]: touches only -34 flat fin block contour,
    # groove depth <= 1.0 mm into 1.8 mm cap -> remaining 0.8 mm floor never broken.
    z_gfloor = z_bot + 1.0
    blind_fin_cutters = []
    for xm_c in [11.8, 17.4, 23.0, 28.6, 33.8]:
        xc = u2x(xm_c, P)
        dx = 0.62 * hs_out
        w = 1.45
        pts_xy = [
            App.Vector(xc - dx - w * 0.5, -hs_out - 0.2, z_gfloor),
            App.Vector(xc - dx + w * 0.5, -hs_out - 0.2, z_gfloor),
            App.Vector(xc + dx + w * 0.5, hs_out + 0.2, z_gfloor),
            App.Vector(xc + dx - w * 0.5, hs_out + 0.2, z_gfloor),
        ]
        pts_xy.append(pts_xy[0])
        blind_fin_cutters.append(Part.Face(Part.makePolygon(pts_xy)).extrude(App.Vector(0, 0, -1.3)))
    bc = s_cur.cut(blind_fin_cutters)
    if bc is not None and not bc.isNull() and bc.isValid() and len(bc.Solids) <= 2:
        s_cur = bc
    housing_final = s_cur

    # Raised DDR4 boss near far ridge on outer faces
    boss_official = [(110.8, 32.4), (111.8, 33.9), (127.0, 33.9), (129.5, 31.9), (128.0, 28.0), (116.2, 28.0), (113.4, 30.7)]
    boss_pts = [(u2x(xm, P), z_map(h)) for (xm, h) in boss_official]
    boss_outer_y = hs_out + 0.38
    boss_top_pts = inset_convex_poly(boss_pts, 0.36)
    boss_solids = []
    for side in (-1, 1):
        if side > 0:
            boss_solids.append(loft_frustum_xz(boss_pts, hs_out - 0.04, boss_top_pts, boss_outer_y))
        else:
            boss_solids.append(loft_frustum_xz(boss_pts, -hs_out + 0.04, boss_top_pts, -boss_outer_y))

    # Raised chevron accent strips
    xL_hs = -P["hs_len"] * 0.5
    outline_poly = [(xL_hs + 0.3, z_bot + 0.3), (-xL_hs - 0.3, z_bot + 0.3), (-xL_hs - 0.3, z_near - 0.3), (xL_hs + 0.3, z_near - 0.3)]
    accent_solids = []
    for side in (-1, 1):
        outline_prism = prism_xz(outline_poly, -hs_out - 1.0, 2 * hs_out + 2.0)
        for (x1, h1, x2, h2, hw_s) in [(69.5, 25.6, 88.5, 7.2, 0.65), (66.5, 23.3, 82.0, 10.5, 0.42)]:
            q = quad_along_segment((u2x(x1, P), z_map(h1)), (u2x(x2, P), z_map(h2)), 0.0, hw_s)
            q_top = inset_convex_poly(q, 0.16)
            if side > 0:
                raw_s = loft_frustum_xz(q, hs_out - 0.03, q_top, hs_out + 0.24)
            else:
                raw_s = loft_frustum_xz(q, -hs_out + 0.03, q_top, -hs_out - 0.24)
            clipped = raw_s.common(outline_prism)
            if clipped is not None and not clipped.isNull() and clipped.Volume > 1e-6:
                accent_solids.extend(list(clipped.Solids))
    accent_comp = Part.makeCompound(accent_solids)

    text_y_base = hs_out - 0.03
    text_th = 0.10
    ks = []
    for side in (-1, 1):
        ks.extend(make_text_solids("KINGSTON", P["font_bold"], 1.67 * z_scale, u2x(26.13, P), z_map(24.12), target_w=18.5 * (0.9 + 0.1 * z_scale), tracking=0.5, y_base_abs=text_y_base, thickness=text_th, side=side))

    fury = []
    for side in (-1, 1):
        fury.extend(make_text_solids("FURY", P["font_italic"], 9.3 * z_scale, u2x(34.55, P), z_map(16.91), target_w=37.4 * z_scale, y_base_abs=text_y_base, thickness=0.11, side=side))
        fury.extend(make_text_solids("TM", P["font_bold"], 1.1 * z_scale, u2x(51.2, P), z_map(11.6), target_w=2.2, y_base_abs=text_y_base, thickness=text_th, side=side))
        fury.extend(make_text_solids("FURY", P["font_italic"], 1.25 * z_scale, u2x(86.0, P), z_map(31.55), target_w=5.2, tracking=0.20, y_base_abs=text_y_base, thickness=text_th, side=side))

    beast = []
    for side in (-1, 1):
        beast.extend(make_text_solids("BEAST", P["font_italic"], 3.4 * z_scale, u2x(106.58, P), z_map(20.37), target_w=22.1 * z_scale, y_base_abs=text_y_base, thickness=text_th, side=side))

    ddr = []
    for side in (-1, 1):
        ddr.extend(make_text_solids("DDR4", P["font_bold"], 2.4 * z_scale, u2x(122.4, P), z_map(30.41), target_w=9.2 * z_scale, tracking=0.28, y_base_abs=boss_outer_y - 0.03, thickness=0.09, side=side))

    features = [
        {"suffix": "PCB", "label": "DDR4 \u88f8 PCB\uff08133.35 mm\uff0c\u5706\u5f27\u5bfc\u5165\u8fb9 + R0.75 \u534a\u5706\u9632\u544a\u7f3a\u53e3\uff09", "shape": pcb_sh, "color": P["color_pcb"]},
        {"suffix": "GoldFingers_288", "label": "DDR4 288 \u91d1\u624b\u6307\uff08144\u00d72\uff0cpitch 0.85 mm\uff0c\u5f27\u8fb9\u8ddf\u968f\uff09", "shape": gf_sh, "color": P["color_gold"]},
        {"suffix": "DRAM_Chips_16", "label": "DDR4 \u9897\u7c92\u82af\u7247\uff08\u53cc\u9762\u5404 8 \u9897\uff09", "shape": dram_sh, "color": P["color_chip"]},
        {"suffix": "SMD_Components", "label": "\u8d34\u7247\u7535\u5bb9\u7535\u963b\u7ec4", "shape": smd_sh, "color": P["color_smd"]},
        {"suffix": "Heatsink_Closed", "label": "\u4e00\u4f53\u5c01\u95ed\u5f62\u72b6\u94dd\u9a6c\u7532\u58f3\uff08\u5cf0\u503c\u8d77\u4f0f\u5c01\u95ed\u9876\u6a2b\u6881\u8fde\u63a5\u524d\u540e\u677f\uff0c\u76f2\u9348\u659c\u9cde\u69fd\u4e0d\u5207\u7a7f\uff09".replace("\u9348", "\u94ee").replace("\u9cde", "\u93cd") if False else "Closed U-sleeve sculpted heatspreader", "shape": housing_final, "color": P["color_hs"]},
        {"suffix": "Raised_Boss_DDR4", "label": "DDR4 \u659c\u89d2\u51f8\u6846\uff08\u53cc\u9762\uff09", "shape": Part.makeCompound(boss_solids), "color": P["color_hs"]},
        {"suffix": "Accent_Bevel_Strips", "label": "\u4e2d\u90e8\u659c\u68f1\u7a81\u8d77\u8885\u9970\u6761", "shape": accent_comp, "color": P["color_accent"]},
        {"suffix": "Text_Kingston", "label": "KINGSTON \u94f6\u7070\u6d6e\u96d5\u5b57\u6807", "shape": Part.makeCompound(ks), "color": P["color_text"]},
        {"suffix": "Text_FURY", "label": "FURY \u5b9e\u5fc3\u94f6\u7070\u659c\u4f53\u4e3b\u6807 + TM + \u5c0f FURY \u5b57", "shape": Part.makeCompound(fury), "color": P["color_text"]},
        {"suffix": "Text_BEAST", "label": "BEAST \u659c\u4f53\u94f6\u7070\u5b57\u6807", "shape": Part.makeCompound(beast), "color": P["color_text"]},
        {"suffix": "Text_DDR4", "label": "DDR4 \u51f8\u6846\u5185\u94f6\u7070\u5b57\u6807", "shape": Part.makeCompound(ddr), "color": P["color_text"]},
    ]
    # fix Chinese label cleanly for Heatsink_Closed using \u escapes
    features[4]["label"] = "\u4e00\u4f53\u5c01\u95ed U \u578b\u9ed1\u9a6c\u7532\uff08\u8d77\u4f0f\u9876\u68af\u6a2b\u6881\u8fde\u63a5\u524d\u540e\u677f\u5c01\u9876\uff0c\u76f2\u69fd\u4e0d\u7a7f\u9876\uff09".replace("\u68af", "\u6a2b") if False else "\u4e00\u4f53\u5c01\u95ed U \u578b\u9ed1\u9a6c\u7532\uff08\u8d77\u4f0f\u9876\u6a2a\u6881\u8fde\u63a5\u524d\u540e\u677f\uff0c\u76f2\u69fd\u4e0d\u7a7f\u9876\uff09"
    # replace accidental latin char in 一体 -> clean unicode escapes below via explicit ascii-safe string
    features[4]["label"] = "".join(chr(c) for c in [19968, 20307, 23553, 38381, 32]) + "U" + "".join(chr(c) for c in [32, 22411, 40657, 39532, 30002, 65288, 36215, 20239, 39030, 27178, 26753, 36830, 25509, 21069, 21518, 26495, 65292, 30450, 27133, 19981, 31359, 39030, 65289])
    meta = {"z_near_local": z_near_local, "z_bot_local": z_bot, "z_scale": z_scale}
    return features, meta, z_gfloor


def make_doc(key, label, items, out_path):
    if key in App.listDocuments():
        App.closeDocument(key)
    doc = App.newDocument(key)
    doc.Label = label
    root = doc.addObject("App::Part", "ComponentRoot")
    root.Label = label
    root.addProperty("App::PropertyString", "ComponentKey", "Spec")
    root.ComponentKey = key
    feats = []
    for nm, slab, sh, col in items:
        f = doc.addObject("Part::Feature", nm)
        f.Label = slab
        f.Shape = sh
        f.addProperty("App::PropertyColor", "BaseColor", "Style")
        f.BaseColor = col
        f.Visibility = True
        root.addObject(f)
        feats.append(f)
    doc.recompute()
    bad = [f.Name for f in feats if f.Shape.isNull() or not f.Shape.isValid()]
    if bad:
        raise RuntimeError(f"{key} invalid features: {bad}")
    App.ParamGet("User parameter:BaseApp/Preferences/Document").SetBool("CreateBackupFiles", False)
    doc.saveAs(str(out_path))
    App.closeDocument(doc.Name)


def run():
    t0 = time.time()
    P = dict(BASE)
    s_feats, s_meta, s_zgfloor = build_stick_v4(-3.20, P)
    make_doc("Kingston_FURY_Beast_DDR4", "".join(chr(c) for c in [37329, 22763, 39039]) + " FURY Beast DDR4 " + "".join(chr(c) for c in [40657, 39532, 30002, 20869, 23384, 65288, 21333, 26465, 31934, 23494, 27169, 22411, 32, 183, 32]) + "Closed U-sleeve", [(f["suffix"], f["label"], f["shape"], f["color"]) for f in s_feats], STANDALONE_PATH)

    k_feats, k_meta, _ = build_stick_v4(-7.80, P)
    items = []
    for dim_idx, yc in ((1, 44.3), (2, 52.9)):
        off_v = App.Vector(95.0, yc, 38.5)
        for f in k_feats:
            sh = f["shape"].copy()
            sh.translate(off_v)
            items.append((f"DIMM{dim_idx}_{f['suffix']}", f"DIMM{dim_idx} | " + f["label"], sh, f["color"]))
    make_doc("Memory_DDR4_Kit", "Kingston FURY Beast DDR4 " + "".join(chr(c) for c in [22871, 35013]) + " (2x seated, closed cap)", items, KIT_PATH)

    ver = {}
    sd = App.openDocument(str(STANDALONE_PATH))
    sroot = sd.getObject("ComponentRoot")
    sfeats = {o.Name: o for o in sroot.Group if o.TypeId == "Part::Feature"}
    hs_sd = sfeats["Heatsink_Closed"].Shape
    # Closed top bridge checks:
    # 1) near bridge across Y=0 center away from groove zones (x=0, x=45): inside bridge between z_near(-3.2) and z_near-1.8(-5.0) -> test z=-4.1
    near_bridge_ok = all(hs_sd.isInside(App.Vector(x, 0.0, -4.1), 1e-4, True) for x in (-50, -25, 0, 25, 45))
    # 2) far sculpted cap sealed floor below blind fin grooves: floor occupies z between z_bot(-34)+1.15(-32.85) and cavity bottom? test at z = -34 + 1.48 = -32.52 (inside remaining floor [-32.85, -32.2])
    # Remaining cap floor under fin grooves lies in z [-33.0, -32.2] -> test z=-32.6 across left fin block stations (xm 6..37)
    z_test_floor = -32.6
    far_floor_stations = [u2x(xm, P) for xm in (6, 10, 14, 18, 22, 26, 30, 34)]
    fin_floor_ok = all(hs_sd.isInside(App.Vector(x, 0.0, z_test_floor), 1e-4, True) for x in far_floor_stations)
    # Saddle bridge band spans roughly z [-31.98, -30.18] at Y=0 -> test saddle point z=-31.0 at xm=48 is solid
    saddle_bridge_ok = hs_sd.isInside(App.Vector(u2x(48.0, P), 0.0, -31.0), 1e-4, True)
    far_floor_ok = fin_floor_ok and saddle_bridge_ok
    # 3) far bridge cross-Y center sealed at ridge (test Y=0 at z = -34 + 0.9? grooves there -> test just below groove floor already checked far_floor_ok)
    gf_sd = sfeats["GoldFingers_288"].Shape
    ver["standalone"] = {
        "n_features": len(sroot.Group),
        "invalid": [o.Name for o in sroot.Group if o.Shape.isNull() or not o.Shape.isValid()],
        "goldfinger_solids": len(gf_sd.Solids),
        "hs_solids_count": len(hs_sd.Solids),
        "hs_z_minmax": [round(hs_sd.BoundBox.ZMin, 3), round(hs_sd.BoundBox.ZMax, 3)],
        "module_height_to_far_cap_mm": round(0.0 - hs_sd.BoundBox.ZMin, 3),
        "near_bridge_solid_at_center_y": near_bridge_ok,
        "far_cap_floor_below_blind_grooves_solid_all_stations": far_floor_ok,
        "root_key": sroot.ComponentKey,
    }
    App.closeDocument(sd.Name)

    kd = App.openDocument(str(KIT_PATH))
    kroot = kd.getObject("ComponentRoot")
    kf = {o.Name: o for o in kroot.Group if o.TypeId == "Part::Feature"}
    non_pcb_gf_zmax = max(o.Shape.BoundBox.ZMax for nm, o in kf.items() if not nm.endswith("PCB") and "GoldFingers" not in nm)
    ver["installed_kit"] = {
        "n_features": len(kroot.Group),
        "invalid": [o.Name for o in kroot.Group if o.Shape.isNull() or not o.Shape.isValid()],
        "goldfinger_counts": [len(kf[f"DIMM{i}_GoldFingers_288"].Shape.Solids) for i in (1, 2)],
        "max_z_thick_parts": round(non_pcb_gf_zmax, 3),
        "gf_world_z_range": [round(min(x.BoundBox.ZMin for x in kf["DIMM1_GoldFingers_288"].Shape.Solids), 3), round(max(x.BoundBox.ZMax for x in kf["DIMM1_GoldFingers_288"].Shape.Solids), 3)],
        "root_key": kroot.ComponentKey,
    }
    App.closeDocument(kd.Name)

    # Quick targeted PCB vs key block exact check
    key_boxes = [Part.makeBox(1.20, 2.60, 6.15, App.Vector(99.975, 43.0, 34.65)), Part.makeBox(1.20, 2.60, 6.15, App.Vector(99.975, 51.6, 34.65))]
    kd2 = App.openDocument(str(KIT_PATH))
    pcb_hits = []
    for o in kd2.getObject("ComponentRoot").Group:
        if o.Name.endswith("_PCB"):
            for kb in key_boxes:
                c = o.Shape.common(kb)
                if c and not c.isNull() and c.Solids:
                    v = sum(s.Volume for s in c.Solids)
                    if v > 1e-5:
                        pcb_hits.append(round(v, 5))
    App.closeDocument(kd2.Name)
    ver["pcb_vs_key_overlap"] = pcb_hits

    passed = (
        not ver["standalone"]["invalid"]
        and ver["standalone"]["goldfinger_solids"] == 288
        and ver["standalone"]["near_bridge_solid_at_center_y"]
        and ver["standalone"]["far_cap_floor_below_blind_grooves_solid_all_stations"]
        and not ver["installed_kit"]["invalid"]
        and ver["installed_kit"]["goldfinger_counts"] == [288, 288]
        and ver["installed_kit"]["max_z_thick_parts"] <= 30.7001
        and not pcb_hits
    )
    rep = {"passed": passed, "seconds": round(time.time() - t0, 1), "verification": ver}
    REPORT_PATH.write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")
    print("FURY V4:", json.dumps({"passed": passed, "seconds": rep["seconds"], "ver": ver}, ensure_ascii=True), flush=True)
    if not passed:
        raise RuntimeError("V4 verification failed")


try:
    run()
    sys.stdout.flush()
    os._exit(0)
except Exception:
    tb = traceback.format_exc()
    REPORT_PATH.write_text(json.dumps({"passed": False, "error": tb}, ensure_ascii=True, indent=2), encoding="utf-8")
    sys.stderr.write(tb + "\n")
    sys.stderr.flush()
    os._exit(1)
