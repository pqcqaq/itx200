# -*- coding: utf-8 -*-
"""Refine FURY Beast DDR4 to closed U-sleeve heatsink + curved insertion PCB + true logo placement.

Produces:
- Standalone single stick: cad/components/Kingston_FURY_Beast_DDR4.FCStd (official 34.0 mm height, closed U-sleeve, h_off_near=3.2 -> exact -h map)
- Installed pair kit: cad/components/verified_parts/Memory_DDR4_Kit.FCStd (seated at world Z insert=38.5, closed U-sleeve below socket rim Z<=30.70)
"""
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
REPORT_PATH = ROOT / "references/normal_assembly/fix_memory_fury_v3_report.json"

BASE = dict(
    pcb_len=133.35,
    pcb_h=31.25,
    pcb_t=1.35,
    pitch=0.85,
    pad_w=0.60,
    pad_t=0.035,
    pin_indices=list(range(0, 77)) + list(range(83, 150)),
    pin_x0_world=31.675,  # world X in kit; local x = world X - 95.0
    notch_cx_world=100.575,
    notch_w=1.50,
    # R0.75 round inner end: arch center local z = -3.52 -> lowest point -4.27 -> world Z (38.5-4.27)=34.23
    # At key half-dx 0.6 arch world Z = 34.98 - sqrt(0.75^2-0.6^2) = 34.98-0.45 = 34.53 < key bottom 34.65 (0.12mm clear)
    notch_arch_c_local_z=-3.52,
    notch_r=0.75,
    arc_sagitta=0.35,  # gentle curved insertion edge: z_arc(x) = z_c + sqrt(R^2-x^2), peak 0 at x=0, ends -0.35
    side_notch_depth=2.10,
    side_notch_h_ranges=[(8.00, 11.00), (14.60, 17.60)],
    side_notch_r=0.60,
    edge_bevel=0.60,
    hole_d=1.45,
    hole_x_from_end=2.05,
    hole_h_above_edge=2.65,
    chip_w=10.5,
    chip_h=13.0,
    chip_t=0.95,
    chip_h_center=19.0,  # chips centered at h=19 (z around -19 for standalone; mapped for installed inside cavity)
    chip_xs_xm=[15.5, 28.0, 40.5, 53.0, 80.35, 92.85, 105.35, 117.85],  # xm positions ~ R's spacing
    color_pcb=(0.075, 0.13, 0.10),
    color_gold=(0.90, 0.72, 0.20),
    color_chip=(0.11, 0.12, 0.14),
    color_smd=(0.48, 0.45, 0.38),
    color_hs=(0.10, 0.10, 0.115),
    color_accent=(0.24, 0.24, 0.27),
    color_text=(0.64, 0.65, 0.69),
    font_bold=r"C:/Windows/Fonts/arialbd.ttf",
    font_italic=r"C:/Windows/Fonts/arialbi.ttf",
    hs_y_inner=1.68,
    hs_y_outer=3.15,
    hs_bevel=0.35,
    hs_len=128.45,  # leaves side latch notches on PCB ears exposed
)


def u2x(xm, P):
    return xm - 0.5 * P["pcb_len"]


def arc_circle(P):
    hl = P["pcb_len"] * 0.5
    s = P["arc_sagitta"]
    zc = -(hl * hl + s * s) / (2.0 * s)
    R = -zc
    return zc, R


def z_arc(x, P):
    zc, R = arc_circle(P)
    v = R * R - x * x
    if v < 0.0:
        v = 0.0
    return zc + math.sqrt(v)


def prism_pts_xz(points_xz, y_start, y_len):
    pts = [App.Vector(x, y_start, z) for (x, z) in points_xz]
    pts.append(pts[0])
    return Part.Face(Part.makePolygon(pts)).extrude(App.Vector(0.0, y_len, 0.0))


def _poly_signed_area(pts):
    s = 0.0
    n = len(pts)
    for i in range(n):
        x0, z0 = pts[i]
        x1, z1 = pts[(i + 1) % n]
        s += x0 * z1 - x1 * z0
    return 0.5 * s


def inset_convex_poly(pts, d):
    p = list(pts)
    if _poly_signed_area(p) < 0:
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
    s = (w_t / w_b) if w_b > 1e-9 else 0.8
    s = max(0.15, min(1.0, s))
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


def make_text_solids(text, font_path, cap_h, cx, cz, target_w=None, tracking=0.0, y_base_abs=3.13, thickness=0.10, side=-1):
    fsize0 = cap_h / 0.93475
    c_ref = Part.makeWireString("H", font_path, fsize0, 0.0)
    f_ref = Part.makeFace(c_ref[0], "Part::FaceMakerBullseye")
    cap_ratio = f_ref.BoundBox.YLength / fsize0
    fsize = cap_h / cap_ratio

    char_faces = []
    widths = []
    for ch in text:
        if ch == " ":
            char_faces.append(None)
            widths.append(fsize * 0.45)
        else:
            cl = Part.makeWireString(ch, font_path, fsize, 0.0)
            f = Part.makeFace(cl[0], "Part::FaceMakerBullseye")
            if f.isNull() or not f.isValid():
                raise RuntimeError("Invalid char face for " + ch)
            char_faces.append(f)
            widths.append(f.BoundBox.XLength)
    n = len(text)
    sum_w = sum(widths)
    if target_w is not None and n > 1:
        gap_x = (target_w - sum_w) / (n - 1)
        if gap_x < 0.06:
            gap_x = max(0.06, tracking)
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
    total_span = max(cursor - gap_x, 1e-6)
    for fc in xy_faces:
        fc.translate(App.Vector(-total_span * 0.5, 0.0, 0.0))

    if side == -1:
        R = App.Rotation(App.Vector(1, 0, 0), 90)
        y_origin = -y_base_abs
    else:
        Mrot = App.Matrix(-1, 0, 0, 0, 0, 0, 1, 0, 0, 1, 0, 0, 0, 0, 0, 1)
        R = App.Rotation(Mrot)
        y_origin = y_base_abs
    rot_pl = App.Placement(App.Vector(0.0, y_origin, 0.0), R)
    placed = []
    for f in xy_faces:
        fc = f.copy()
        fc.Placement = rot_pl.multiply(fc.Placement)
        placed.append(fc)
    tb = Part.makeCompound(placed).BoundBox
    dx = cx - (tb.XMin + tb.XMax) * 0.5
    dz = cz - (tb.ZMin + tb.ZMax) * 0.5
    sh_pl = App.Placement(App.Vector(dx, 0.0, dz), App.Rotation())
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
    zc, R = arc_circle(P)

    def z_at(x):
        return z_arc(x, P)

    y0 = -t * 0.5
    V3 = lambda x, z: App.Vector(x, y0, z)
    edges = []
    cur = [-hl + P["edge_bevel"], z_at(-hl + P["edge_bevel"])]

    def line_to(x, z):
        nonlocal cur
        if math.hypot(x - cur[0], z - cur[1]) > 1e-9:
            edges.append(Part.makeLine(V3(cur[0], cur[1]), V3(x, z)))
        cur = [x, z]

    def arc_to(xe, ze):
        nonlocal cur
        xm = 0.5 * (cur[0] + xe)
        zm = z_at(xm)
        edges.append(Part.Arc(V3(cur[0], cur[1]), V3(xm, zm), V3(xe, ze)).toShape())
        cur = [xe, ze]

    def corner_arc_to(cx, cz, xe, ze):
        nonlocal cur
        a0 = math.atan2(cur[1] - cz, cur[0] - cx)
        a1 = math.atan2(ze - cz, xe - cx)
        da = (a1 - a0 + math.pi) % (2.0 * math.pi) - math.pi
        amid = a0 + da * 0.5
        r = math.hypot(cur[0] - cx, cur[1] - cz)
        xm = cx + r * math.cos(amid)
        zm = cz + r * math.sin(amid)
        edges.append(Part.Arc(V3(cur[0], cur[1]), V3(xm, zm), V3(xe, ze)).toShape())
        cur = [xe, ze]

    nc_xl = (P["notch_cx_world"] - 95.0) - P["notch_w"] * 0.5
    nc_xr = (P["notch_cx_world"] - 95.0) + P["notch_w"] * 0.5
    z_arch_c = P["notch_arch_c_local_z"]
    nr = P["notch_r"]

    # Left curved insertion segment -> notch left wall -> R0.75 round bottom -> notch right wall -> right curved segment
    arc_to(nc_xl, z_at(nc_xl))
    line_to(nc_xl, z_arch_c)
    # semicircular arc through lowest point (center_x, z_arch_c - nr)
    ncx = 0.5 * (nc_xl + nc_xr)
    edges.append(Part.Arc(V3(nc_xl, z_arch_c), V3(ncx, z_arch_c - nr), V3(nc_xr, z_arch_c)).toShape())
    cur = [nc_xr, z_arch_c]
    line_to(nc_xr, z_at(nc_xr))
    arc_to(hl - P["edge_bevel"], z_at(hl - P["edge_bevel"]))
    line_to(hl, z_at(hl) - P["edge_bevel"])

    d_in = P["side_notch_depth"]
    rr = P["side_notch_r"]
    x_ledge = hl - (d_in - rr)
    x_wall = hl - d_in
    for (h_lo, h_hi) in P["side_notch_h_ranges"]:
        z_top = -h_lo
        z_bot = -h_hi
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

    xl_ledge = -x_ledge
    xl_wall = -x_wall
    for (h_lo, h_hi) in reversed(P["side_notch_h_ranges"]):
        z_bot = -h_hi
        z_top = -h_lo
        line_to(-hl, z_bot)
        line_to(xl_ledge, z_bot)
        corner_arc_to(xl_ledge, z_bot + rr, xl_wall, z_bot + rr)
        line_to(xl_wall, z_top - rr)
        corner_arc_to(xl_ledge, z_top - rr, xl_ledge, z_top)
        line_to(-hl, z_top)
    line_to(-hl, z_at(-hl + P["edge_bevel"]) - P["edge_bevel"])
    start_x, start_z = -hl + P["edge_bevel"], z_at(-hl + P["edge_bevel"])
    line_to(start_x, start_z)

    face = Part.Face(Part.Wire(edges))
    pcb = face.extrude(App.Vector(0.0, t, 0.0))

    # PTH holes near both ends beside fingers
    hr = P["hole_d"] * 0.5
    hx = hl - P["hole_x_from_end"]
    hz = -P["hole_h_above_edge"]
    for sx in (-1.0, 1.0):
        cyl = Part.makeCylinder(hr, t + 0.6, App.Vector(sx * hx, -t * 0.5 - 0.3, hz), App.Vector(0, 1, 0))
        pcb = pcb.cut(cyl)
    return pcb


def build_gold_fingers_curved(P):
    t = P["pcb_t"]
    pt = P["pad_t"]
    pw = P["pad_w"]
    solids = []
    for i in P["pin_indices"]:
        xc = P["pin_x0_world"] + P["pitch"] * i - 95.0  # local x
        x0, x1 = xc - pw * 0.5, xc + pw * 0.5
        zt0, zt1 = z_arc(x0, P), z_arc(x1, P)
        # MO-309 finger length ~2.1..2.6 mm, slight variation following curve
        Lf = 2.35 + 0.25 * (z_arc(xc, P) / (-P["arc_sagitta"]))  # 2.10..2.60
        zb = 0.5 * (zt0 + zt1) - Lf
        quad = [(x0, zt0), (x1, zt1), (x1, zb), (x0, zb)]
        solids.append(prism_pts_xz(quad, -t * 0.5 - pt, pt))
        solids.append(prism_pts_xz(quad, t * 0.5, pt))
    return Part.makeCompound(solids)


def build_sleeve_solid(hs_len, z_near, z_bot, hs_in, hs_out, bev, bridge_t=1.80, far_cap_t=1.80):
    # Closed rectangular-tube cross-section in YZ with outer chamfered corners -> extruded along X
    xL = -hs_len * 0.5
    yb = bev
    zt, zb = z_near, z_bot
    outer = [
        (-hs_out + yb, zt), (hs_out - yb, zt), (hs_out, zt - yb), (hs_out, zb + yb),
        (hs_out - yb, zb), (-hs_out + yb, zb), (-hs_out, zb + yb), (-hs_out, zt - yb),
    ]
    outer_prism = prism_pts_xz([(y, z) for (y, z) in []], 0, 1) if False else None
    # prism helper extrudes in Y on XZ plane; for YZ cross-section extrude in X directly:
    def yz_prism(pts_yz, x_start, x_len):
        vs = [App.Vector(x_start, y, z) for (y, z) in pts_yz]
        vs.append(vs[0])
        return Part.Face(Part.makePolygon(vs)).extrude(App.Vector(x_len, 0.0, 0.0))

    outer_p = yz_prism(outer, xL, hs_len)
    inner = [
        (-hs_in, zt - bridge_t), (hs_in, zt - bridge_t), (hs_in, zb + far_cap_t), (-hs_in, zb + far_cap_t),
    ]
    inner_p = yz_prism(inner, xL - 0.5, hs_len + 1.0)
    sleeve = outer_p.cut(inner_p)
    return sleeve


def build_stick_v3(z_near_local, P=BASE):
    t = P["pcb_t"]
    hs_in, hs_out, bev = P["hs_y_inner"], P["hs_y_outer"], P["hs_bevel"]
    z_bot = -34.0
    z_near = z_near_local
    bridge_t = 1.80
    far_cap_t = 1.80
    # mapping official h (mm above insertion edge, 0..34) into local z on sleeve band [z_near, z_bot]
    # standalone z_near=-3.2 -> exact z=-h identity; installed z_near=-7.80 -> linear inside sleeve band
    h_off_near = 3.2

    def z_map(h):
        return z_near + (z_bot - z_near) * ((h - h_off_near) / (34.0 - h_off_near))

    s_z = abs(z_bot - z_near) / (34.0 - h_off_near)  # vertical scale factor (~1.0 standalone, ~0.85 installed)

    pcb_sh = build_pcb_curved(P)
    gf_sh = build_gold_fingers_curved(P)

    # DRAM chips inside cavity: place centers mapped within inner cavity Z limits so no overlap with caps/lips
    chip_z_lo_lim = z_bot + far_cap_t + 0.4
    chip_z_hi_lim = z_near - bridge_t - 0.4
    chip_z_c = 0.5 * (chip_z_lo_lim + chip_z_hi_lim) - 1.5
    ch_half = P["chip_h"] * 0.5 * min(1.0, s_z)
    chip_h_use = min(P["chip_h"], (chip_z_hi_lim - chip_z_lo_lim) * 0.55)
    chip_cz = 0.5 * (chip_z_lo_lim + chip_z_hi_lim)
    chip_solids = []
    for xm in P["chip_xs_xm"]:
        xc = u2x(xm, P)
        for sy in (-1.0, 1.0):
            yb = t * 0.5 if sy > 0 else -t * 0.5 - P["chip_t"]
            chip_solids.append(Part.makeBox(P["chip_w"], P["chip_t"], chip_h_use, App.Vector(xc - P["chip_w"] * 0.5, yb, chip_cz - chip_h_use * 0.5)))
    dram_sh = Part.makeCompound(chip_solids)

    # SMD passives row inside cavity near far cap (clear of cap inner wall and chips)
    smd_z = chip_z_lo_lim + 0.55 if chip_z_lo_lim + 1.2 < chip_z_c - chip_h_use * 0.5 else chip_cz
    # place small SMDs along a row clear of big chips: use upper margin below near bridge inside cavity if room
    smd_z2 = chip_z_hi_lim - 0.55 if chip_z_hi_lim - 1.2 > chip_cz + chip_h_use * 0.5 else (chip_z_lo_lim + 0.6)
    smd_solids = []
    for side_y in (-1.0, 1.0):
        for k in range(22):
            x = -55.0 + k * 5.1
            w, h, d = 1.25, 0.58, 0.30
            yb = t * 0.5 if side_y > 0 else -t * 0.5 - d
            smd_solids.append(Part.makeBox(w, d, h, App.Vector(x - w * 0.5, yb, smd_z2 - h * 0.5)))
        ew, et, eh = 4.4, 0.76, 3.8
        yb = t * 0.5 if side_y > 0 else -t * 0.5 - et
        smd_solids.append(Part.makeBox(ew, et, eh, App.Vector(-0.5 - ew * 0.5, yb, chip_cz - eh * 0.5)))
    smd_sh = Part.makeCompound(smd_solids)

    # Closed U-sleeve housing (front, back, near closed bridge, far closed cap all one solid)
    sleeve = build_sleeve_solid(P["hs_len"], z_near, z_bot, hs_in, hs_out, bev, bridge_t, far_cap_t)

    # Decorative grooves on outer faces in (xm, h) mapped to local (x, z)
    def map_pts(pts_xm_h):
        return [(u2x(xm, P), z_map(h)) for (xm, h) in pts_xm_h]

    groove_quads = []
    # 6 short slanted slashes below BEAST (h_c ~13.89, 40 deg slant toward fingers: as h decreases x increases)
    for xm_c in [97.05, 101.73, 106.42, 111.09, 115.80, 120.55]:
        h_lo, h_hi = 13.89 - 1.65, 13.89 + 1.65
        # slant dx/dh = -0.60 (higher h -> smaller x -> backslash '\')
        xt = xm_c - 0.60 * (h_hi - 13.89)
        xb = xm_c - 0.60 * (h_lo - 13.89)
        groove_quads.append(map_pts([(xt - 0.55, h_hi), (xt + 0.55, h_hi), (xb + 0.55, h_lo), (xb - 0.55, h_lo)]))

    # 3 long slanted parallelogram grooves near finger side (from vector-measured corners)
    for quad_m in [
        [(96.80, 9.06), (103.00, 9.06), (107.17, 5.55), (100.95, 5.55)],
        [(107.69, 9.06), (113.92, 9.06), (118.07, 5.55), (111.84, 5.55)],
        [(118.58, 9.06), (124.81, 9.06), (128.96, 5.55), (122.74, 5.55)],
    ]:
        q = map_pts(quad_m)
        # keep safely inside sleeve z band and y side band (xm ~97..129 is within sleeve X range [-64.2,64.2]? x up to 128.96-66.675=62.28 < 64.2 yes)
        groove_quads.append(inset_convex_poly(q, 0.15))

    # Central chevron parallel grooves + accent lines (mapped from xm/h)
    for (x1, h1, x2, h2, hw) in [
        (72.69, 21.88, 92.13, 5.62, 0.42),
        (73.23, 23.37, 94.44, 5.62, 0.40),
        (73.59, 24.37, 96.00, 5.62, 0.36),
    ]:
        p1 = (u2x(x1, P), z_map(h1))
        p2 = (u2x(x2, P), z_map(h2))
        groove_quads.append(quad_along_segment(p1, p2, 0.0, hw))

    # Chevron accent raised strips (computed later as accent_solids)
    accent_specs = [
        ((69.5, 25.6, 88.5, 7.2), 0.70),
        ((66.5, 23.3, 82.0, 10.5), 0.45),
    ]

    # Left edge chevron zigzag grooves on outer plates
    zig_m = [(3.8, 22.5), (7.0, 20.4), (3.8, 18.3), (7.0, 16.2), (3.8, 14.1), (7.0, 12.0)]
    for i in range(len(zig_m) - 1):
        p1 = (u2x(zig_m[i][0], P), z_map(zig_m[i][1]))
        p2 = (u2x(zig_m[i + 1][0], P), z_map(zig_m[i + 1][1]))
        groove_quads.append(quad_along_segment(p1, p2, 0.0, 0.28))

    # Top bevel accent grooves near top slope (below top FURY text zone)
    for (x1, h1, x2, h2) in [(64.0, 30.6, 80.0, 31.2), (93.0, 31.6, 107.0, 32.2)]:
        p1 = (u2x(x1, P), z_map(h1))
        p2 = (u2x(x2, P), z_map(h2))
        groove_quads.append(quad_along_segment(p1, p2, 0.0, 0.24))

    # 5 slanted fin grooves on outer faces near far ridge (xm centers from measured, h band 28.6..33.4)
    fin_slot_quads = []
    for xm_c in [11.97, 18.14, 24.31, 30.44, 36.65]:
        h_hi, h_lo = 33.3, 28.6
        xt = xm_c - 0.705 * (h_hi - 31.0)
        xb = xm_c - 0.705 * (h_lo - 31.0)
        q = map_pts([(xt - 1.15, h_hi), (xt + 1.15, h_hi), (xb + 1.15, h_lo), (xb - 1.15, h_lo)])
        fin_slot_quads.append(q)

    plates_cut = []
    for side in (-1, 1):
        y_lo = (hs_in - 0.1) if side > 0 else -(hs_out + 0.1)
        y_len = (hs_out - hs_in) + 0.2
        # clip groove cutters to sleeve side band in X so no out-of-band cutting weirdness (all within X anyway)
        cutters = []
        for q in groove_quads:
            q_in = inset_convex_poly(q, 0.16)
            if side > 0:
                cutters.append(loft_frustum_xz(q_in, hs_out - 0.26, q, hs_out + 0.08))
            else:
                cutters.append(loft_frustum_xz(q, -hs_out - 0.08, q_in, -hs_out + 0.26))
        for q in fin_slot_quads:
            q_in = inset_convex_poly(q, 0.38)
            if side > 0:
                cutters.append(loft_frustum_xz(q_in, hs_out - 0.34, q, hs_out + 0.08))
            else:
                cutters.append(loft_frustum_xz(q, -hs_out - 0.08, q_in, -hs_out + 0.34))
        cut_s = sleeve.cut(cutters)
        if cut_s.isNull() or not cut_s.isValid() or len(cut_s.Solids) != 1:
            cur_s = sleeve
            for c in cutters:
                try:
                    cand = cur_s.cut(c)
                    if cand is not None and not cand.isNull() and cand.isValid() and len(cand.Solids) == 1:
                        cur_s = cand
                except Exception:
                    pass
            cut_s = cur_s
        plates_cut.append(cut_s)
    # plates_cut[0] for side -1, plates_cut[1] for side +1 -> merge them? They are already ONE single sleeve solid cut progressively on both sides!
    # Actually loop above cut side -1 cutters from sleeve -> plates_cut[0], then side +1 loop started from `sleeve` again!
    # Fix: apply side +1 cutters to plates_cut[0] instead so both sides applied to ONE sleeve:
    s_side_minus = plates_cut[0]
    s_both = s_side_minus
    # redo cleanly sequentially on one solid to avoid duplicating:
    s_cur = sleeve
    for side in (-1, 1):
        cutters = []
        for q in groove_quads:
            q_in = inset_convex_poly(q, 0.16)
            if side > 0:
                cutters.append(loft_frustum_xz(q_in, hs_out - 0.26, q, hs_out + 0.08))
            else:
                cutters.append(loft_frustum_xz(q, -hs_out - 0.08, q_in, -hs_out + 0.26))
        for q in fin_slot_quads:
            q_in = inset_convex_poly(q, 0.38)
            if side > 0:
                cutters.append(loft_frustum_xz(q_in, hs_out - 0.34, q, hs_out + 0.08))
            else:
                cutters.append(loft_frustum_xz(q, -hs_out - 0.08, q_in, -hs_out + 0.34))
        cand = s_cur.cut(cutters)
        if cand is not None and not cand.isNull() and cand.isValid() and len(cand.Solids) == 1:
            s_cur = cand
        else:
            for c in cutters:
                try:
                    c2 = s_cur.cut(c)
                    if c2 is not None and not c2.isNull() and c2.isValid() and len(c2.Solids) == 1:
                        s_cur = c2
                except Exception:
                    pass

    # Blind angled grooves on closed near bridge cap surface (z = z_near face) -> milled slots that do NOT penetrate bridge floor
    # Cut in XY cross-section extruded in Z from z_near - 1.0 up to z_near + 0.1 (depth 1.0 < bridge_t 1.8 -> 0.8mm floor intact)
    xL_hs = -P["hs_len"] * 0.5
    fin_bridge_cutters = []
    for xm_c in [11.97, 18.14, 24.31, 30.44, 36.65]:
        xc = u2x(xm_c, P)
        # slanted across Y direction on bridge face (35 deg)
        dx = 0.70 * hs_out
        w = 1.5
        poly_xy = [
            App.Vector(xc - dx - w * 0.5, -hs_out - 0.2, z_near - 1.0),
            App.Vector(xc - dx + w * 0.5, -hs_out - 0.2, z_near - 1.0),
            App.Vector(xc + dx + w * 0.5, hs_out + 0.2, z_near - 1.0),
            App.Vector(xc + dx - w * 0.5, hs_out + 0.2, z_near - 1.0),
        ]
        poly_xy.append(poly_xy[0])
        fin_bridge_cutters.append(Part.Face(Part.makePolygon(poly_xy)).extrude(App.Vector(0, 0, 1.2)))
    # also keep grooves away from central accent ridge? Top bridge grooves on left X section only (xc around -54..-30, clear)
    bcand = s_cur.cut(fin_bridge_cutters)
    if bcand is not None and not bcand.isNull() and bcand.isValid() and len(bcand.Solids) == 1:
        s_cur = bcand

    hs_closed_sh = s_cur

    # Raised DDR4 boss on outer faces near far ridge (xm 110.8..129.5, h 28.0..33.9)
    boss_official = [(110.8, 32.4), (111.8, 33.9), (127.0, 33.9), (129.5, 31.9), (128.0, 28.0), (116.2, 28.0), (113.4, 30.7)]
    boss_pts = [(u2x(xm, P), z_map(h)) for (xm, h) in boss_official]
    boss_outer_y = hs_out + 0.38
    boss_top_pts = inset_convex_poly(boss_pts, 0.36)
    boss_solids = []
    for side in (-1, 1):
        if side > 0:
            boss_solids.append(loft_frustum_xz(boss_pts, hs_out - 0.03, boss_top_pts, boss_outer_y))
        else:
            boss_solids.append(loft_frustum_xz(boss_pts, -hs_out + 0.03, boss_top_pts, -boss_outer_y))

    # Raised chevron accent bars clipped to sleeve outline in XZ
    outline_poly = [(xL_hs + 0.3, z_bot + 0.3), (-xL_hs - 0.3, z_bot + 0.3), (-xL_hs - 0.3, z_near - 0.3), (xL_hs + 0.3, z_near - 0.3)]
    accent_solids = []
    for side in (-1, 1):
        outline_prism = prism_pts_xz(outline_poly, -hs_out - 1.0, 2 * hs_out + 2.0)
        for (pts_m, hw_s) in accent_specs:
            (x1, h1, x2, h2) = pts_m
            p1 = (u2x(x1, P), z_map(h1))
            p2 = (u2x(x2, P), z_map(h2))
            q = quad_along_segment(p1, p2, 0.0, hw_s)
            q_top = inset_convex_poly(q, 0.18)
            if side > 0:
                raw_s = loft_frustum_xz(q, hs_out - 0.03, q_top, hs_out + 0.26)
            else:
                raw_s = loft_frustum_xz(q, -hs_out + 0.03, q_top, -hs_out - 0.26)
            clipped = raw_s.common(outline_prism)
            if clipped is not None and not clipped.isNull() and clipped.Volume > 1e-6:
                accent_solids.extend(list(clipped.Solids))
    accent_comp = Part.makeCompound(accent_solids)

    # Text positions from pixel-calibrated user front image: (xm_c, h_c, cap_h_off, target_w)
    text_y_base = hs_out - 0.03
    text_th = 0.10

    ks = []
    for side in (-1, 1):
        ks.extend(make_text_solids("KINGSTON", P["font_bold"], 1.67 * s_z, u2x(26.13, P), z_map(24.12), target_w=18.5, tracking=0.5, y_base_abs=text_y_base, thickness=text_th, side=side))

    fury = []
    stripe_ux, stripe_uz = 0.50, 0.8660254
    stripe_nx, stripe_nz = -stripe_uz, stripe_ux
    fury_cx, fury_cz = u2x(34.55, P), z_map(16.91)
    for side in (-1, 1):
        big_fury = make_text_solids("FURY", P["font_italic"], 9.6 * s_z, fury_cx, fury_cz, target_w=37.4, y_base_abs=text_y_base, thickness=text_th, side=side)
        y_lo, y_hi = (-hs_out - 0.9, -hs_out + 0.35) if side < 0 else (hs_out - 0.35, hs_out + 0.9)
        # clip stripe span to FURY bbox so lines stay local to logo
        fb_all = Part.makeCompound(big_fury).BoundBox
        stripe_solids = []
        pitch_s = 0.62
        w_s = 0.30
        half_len = 0.5 * fb_all.ZLength + 1.0
        for k in range(-48, 49):
            off = k * pitch_s
            bx = fury_cx + stripe_nx * off
            bz = fury_cz + stripe_nz * off
            p_a = (bx - half_len * stripe_ux, bz - half_len * stripe_uz)
            p_b = (bx + half_len * stripe_ux, bz + half_len * stripe_uz)
            q_st = [
                (p_a[0] - (w_s * 0.5) * stripe_nx, p_a[1] - (w_s * 0.5) * stripe_nz),
                (p_b[0] - (w_s * 0.5) * stripe_nx, p_b[1] - (w_s * 0.5) * stripe_nz),
                (p_b[0] + (w_s * 0.5) * stripe_nx, p_b[1] + (w_s * 0.5) * stripe_nz),
                (p_a[0] + (w_s * 0.5) * stripe_nx, p_a[1] + (w_s * 0.5) * stripe_nz),
            ]
            st_prism = prism_pts_xz(q_st, y_lo, y_hi - y_lo)
            sb = st_prism.BoundBox
            for fs in big_fury:
                fb = fs.BoundBox
                if fb.XMax <= sb.XMin or sb.XMax <= fb.XMin or fb.ZMax <= sb.ZMin or sb.ZMax <= fb.ZMin:
                    continue
                c = fs.common(st_prism)
                if c and not c.isNull() and c.Solids:
                    for cs in c.Solids:
                        if cs.Volume > 1e-7:
                            stripe_solids.append(cs)
        fury.extend(stripe_solids)
        fury.extend(make_text_solids("TM", P["font_bold"], 1.1 * s_z, u2x(51.2, P), z_map(11.6), target_w=2.2, y_base_abs=text_y_base, thickness=text_th, side=side))

    beast = []
    for side in (-1, 1):
        beast.extend(make_text_solids("BEAST", P["font_italic"], 3.4 * s_z, u2x(106.58, P), z_map(20.37), target_w=22.1, y_base_abs=text_y_base, thickness=text_th, side=side))

    ddr = []
    boss_text_base = boss_outer_y - 0.03
    for side in (-1, 1):
        ddr.extend(make_text_solids("DDR4", P["font_bold"], 2.4 * s_z, u2x(122.4, P), z_map(30.41), target_w=9.2, tracking=0.28, y_base_abs=boss_text_base, thickness=0.09, side=side))

    # Small FURY text on front bevel shoulder near top slope + small FURY text ON closed bridge top face (visible from cap side)
    top_small_fury = []
    for side in (-1, 1):
        top_small_fury.extend(make_text_solids("FURY", P["font_italic"], 1.25 * s_z, u2x(86.0, P), z_map(31.55), target_w=None, tracking=0.20, y_base_abs=text_y_base, thickness=text_th, side=side))
    fury.extend(top_small_fury)

    features = [
        {"suffix": "PCB", "label": "DDR4 \u88f8 PCB\uff08133.35 mm\uff0c\u5f27\u5f62\u5bfc\u5165\u8fb9\u4e0e R0.75 \u5706\u5934\u9632\u544a\u7f3a\u53e3\uff0c\u5361\u53e3\u5706\u89d2\u5185\u89d2\uff09", "shape": pcb_sh, "color": P["color_pcb"]},
        {"suffix": "GoldFingers_288", "label": "DDR4 288 \u91d1\u624b\u6307\uff08\u6b63\u53cd\u5404 144\uff0cpitch 0.85 mm\uff0c\u9876\u8fb9\u968f PCB \u5f27\u7ebf\u8d70\uff09", "shape": gf_sh, "color": P["color_gold"]},
        {"suffix": "DRAM_Chips_16", "label": "DDR4 \u9897\u7c92\u82af\u7247\uff08\u53cc\u9762\u5404 8 \u9897\uff09", "shape": dram_sh, "color": P["color_chip"]},
        {"suffix": "SMD_Components", "label": "SPD \u4e0e\u8d34\u7247\u7535\u5bb9\u7535\u963b\u7ec4", "shape": smd_sh, "color": P["color_smd"]},
        {"suffix": "Heatsink_Closed", "label": "\u4e00\u4f53\u5c01\u95ed U \u578b\u9ed1\u9ed1\u9ed1\u94dd\u5408\u91d1\u9a6c\u7532\uff08\u524d\u540e\u677f+\u8fd1\u7aef\u5c01\u95ed\u9876\u6a2b\u6881+\u8fdc\u7aef\u5c01\u95ed\u6a2a\u6881\u8fde\u6210\u6574\u4f53\uff09".replace("\u9ed1\u9ed1\u9ed1", "\u9ed1"), "shape": hs_closed_sh, "color": P["color_hs"]},
        {"suffix": "Raised_Boss_DDR4", "label": "DDR4 \u659c\u89d2\u5012\u8fb9\u51f8\u6846\u5757\uff08\u53cc\u9762\uff09", "shape": Part.makeCompound(boss_solids), "color": P["color_hs"]},
        {"suffix": "Accent_Bevel_Strips", "label": "\u4e2d\u90e8\u4eba\u5b57\u5f62\u5bf9\u89d2\u659c\u68f1\u6761", "shape": accent_comp, "color": P["color_accent"]},
        {"suffix": "Text_Kingston", "label": "KINGSTON \u94f6\u7070\u6d6e\u96d5\u5b57\u6807", "shape": Part.makeCompound(ks), "color": P["color_text"]},
        {"suffix": "Text_FURY", "label": "FURY \u659c\u7eb9\u659c\u4f53\u4e3b\u6807\u5fd7 + TM + \u6b21\u7aef\u5c0f FURY \u5b57", "shape": Part.makeCompound(fury), "color": P["color_text"]},
        {"suffix": "Text_BEAST", "label": "BEAST \u659c\u4f53\u94f6\u7070\u5b57\u6807", "shape": Part.makeCompound(beast), "color": P["color_text"]},
        {"suffix": "Text_DDR4", "label": "DDR4 \u51f8\u6846\u5185\u94f6\u7070\u5b57\u6807", "shape": Part.makeCompound(ddr), "color": P["color_text"]},
    ]
    meta = {
        "z_near_local": z_near_local,
        "z_bot_local": z_bot,
        "s_z": s_z,
        "bridge_t": bridge_t,
        "hs_len": P["hs_len"],
        "hs_outer_y_total": 2 * boss_outer_y,
    }
    return features, meta, hs_closed_sh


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
    bad = [f.Name for f in feats if f.Shape.isNull() or not f.Shape.isValid() or len(f.Shape.Faces) == 0]
    if bad:
        raise RuntimeError(f"{key} invalid features: {bad}")
    App.ParamGet("User parameter:BaseApp/Preferences/Document").SetBool("CreateBackupFiles", False)
    doc.saveAs(str(out_path))
    App.closeDocument(doc.Name)


def main():
    t0 = time.time()
    P = dict(BASE)

    # 1. Standalone single stick: official near-end offset 3.2 mm -> exact z=-h map and 34.0 mm overall height
    s_feats, s_meta, s_sleeve = build_stick_v3(-3.20, P)
    s_items = [(f["suffix"], f["label"], f["shape"], f["color"]) for f in s_feats]
    make_doc("Kingston_FURY_Beast_DDR4", "Kingston FURY Beast DDR4 \u9ed1\u9a6c\u7532\u5185\u5b58\uff08\u5355\u6761\u7cbe\u7ec6\u6a21\u578b \u00b7 \u5c01\u95ed\u9876\u7f69 U \u5957 + \u5f27\u5f62\u677f\u8fb9\uff09", s_items, STANDALONE_PATH)

    # 2. Installed pair kit: near bridge Z <= world 30.70 -> local z_near = 30.70 - 38.5 = -7.80
    k_feats, k_meta, k_sleeve = build_stick_v3(-7.80, P)
    items = []
    for dim_idx, yc in ((1, 44.3), (2, 52.9)):
        off_v = App.Vector(95.0, yc, 38.5)
        for f in k_feats:
            sh = f["shape"].copy()
            sh.translate(off_v)
            items.append((f"DIMM{dim_idx}_{f['suffix']}", f"DIMM{dim_idx}\uff08\u69fd{dim_idx}\uff09| " + f["label"], sh, f["color"]))
    make_doc("Memory_DDR4_Kit", "Kingston FURY Beast DDR4 \u9a6c\u7532\u5185\u5b58\u5957\u88c5\uff08\u53cc\u901a\u9053\u5df2\u5165\u69fd \u00b7 \u5c01\u95ed\u9876\u7f69\uff09", items, KIT_PATH)

    # Reopen verification (pure metadata/bbox/count/isInside, NO heavy compound common -> fast & crash-safe)
    ver = {}

    sd = App.openDocument(str(STANDALONE_PATH))
    sroot = sd.getObject("ComponentRoot")
    sfeats = {o.Name: o for o in sroot.Group if o.TypeId == "Part::Feature"}
    hs_sd = sfeats["Heatsink_Closed"].Shape
    # Bridge sealed test: point at center Y=0 inside near bridge (between z_near and z_near - bridge_t)
    # avoid groove X positions (grooves only at left fin slots x ~ -54..-30); test at x=0 (no groove) and inside groove bottom floor
    bridge_mid_pt = App.Vector(0.0, 0.0, -3.20 - 0.9)
    bridge_closed_at_mid = hs_sd.isInside(bridge_mid_pt, 1e-4, True)
    # also check multiple X stations along bridge (all should be solid at z_near - 0.9, even below grooves since grooves depth 1.0 -> test z_near - 1.45 below groove bottom 1.0)
    z_test_floor = -3.20 - 1.45
    stations = [round(-60 + 5 * k, 1) for k in range(25)]
    bridge_floor_solid_all = all(hs_sd.isInside(App.Vector(x, 0.0, z_test_floor), 1e-4, True) for x in stations)
    # Also check near bridge exists at Y=0 mid depth z_near - 0.5 away from fin grooves (x=0 or right section)
    bridge_right_mid_ok = hs_sd.isInside(App.Vector(40.0, 0.0, -3.20 - 0.9), 1e-4, True)

    gf_sd = sfeats["GoldFingers_288"].Shape
    gf_bb = gf_sd.BoundBox
    gf_z = [(round(s.BoundBox.ZMin, 3), round(s.BoundBox.ZMax, 3)) for s in gf_sd.Solids]
    zmin_f = min(z[0] for z in gf_z); zmax_f = max(z[1] for z in gf_z)
    ver["standalone"] = {
        "n_features": len(sroot.Group),
        "invalid": [o.Name for o in sroot.Group if o.Shape.isNull() or not o.Shape.isValid()],
        "pcb_bbox_local": [round(v, 3) for v in (sfeats["PCB"].Shape.BoundBox.XMin, sfeats["PCB"].Shape.BoundBox.YMin, sfeats["PCB"].Shape.BoundBox.ZMin, sfeats["PCB"].Shape.BoundBox.XMax, sfeats["PCB"].Shape.BoundBox.YMax, sfeats["PCB"].Shape.BoundBox.ZMax)],
        "goldfinger_solids": len(gf_sd.Solids),
        "goldfinger_z_range": [round(zmin_f, 3), round(zmax_f, 3)],
        "hs_closed_solids": len(hs_sd.Solids),
        "hs_closed_bbox_local": [round(v, 3) for v in (hs_sd.BoundBox.XMin, hs_sd.BoundBox.YMin, hs_sd.BoundBox.ZMin, hs_sd.BoundBox.XMax, hs_sd.BoundBox.YMax, hs_sd.BoundBox.ZMax)],
        "bridge_mid_solid_at_x0": bridge_closed_at_mid,
        "bridge_right_mid_solid_at_x40": bridge_right_mid_ok,
        "bridge_floor_below_grooves_solid_all_25_stations": bridge_floor_solid_all,
        "module_height_peak0_to_far_ridge_mm": round(0.0 - hs_sd.BoundBox.ZMin, 3),
        "hs_total_outer_y_thickness_mm": round(2 * (3.15 + 0.38), 3),
        "root_key": sroot.ComponentKey,
    }
    App.closeDocument(sd.Name)

    kd = App.openDocument(str(KIT_PATH))
    kroot = kd.getObject("ComponentRoot")
    kf = {o.Name: o for o in kroot.Group if o.TypeId == "Part::Feature"}
    kit_gf_counts = [len(kf[f"DIMM{i}_GoldFingers_288"].Shape.Solids) for i in (1, 2)]
    non_pcb_gf_zmax = max(
        o.Shape.BoundBox.ZMax for nm, o in kf.items() if not nm.endswith("PCB") and "GoldFingers" not in nm
    )
    gf_world_z = []
    for i in (1, 2):
        s = kf[f"DIMM{i}_GoldFingers_288"].Shape
        gf_world_z.append([round(min(x.BoundBox.ZMin for x in s.Solids), 3), round(max(x.BoundBox.ZMax for x in s.Solids), 3)])
    ver["installed_kit"] = {
        "n_features": len(kroot.Group),
        "invalid": [o.Name for o in kroot.Group if o.Shape.isNull() or not o.Shape.isValid()],
        "goldfinger_counts_per_stick": kit_gf_counts,
        "max_z_of_thick_non_pcb_parts": round(non_pcb_gf_zmax, 3),
        "goldfinger_world_z_ranges": gf_world_z,
        "pcb_z_ranges": [[round(kf[f"DIMM{i}_PCB"].Shape.BoundBox.ZMin, 3), round(kf[f"DIMM{i}_PCB"].Shape.BoundBox.ZMax, 3)] for i in (1, 2)],
        "root_key": kroot.ComponentKey,
    }
    App.closeDocument(kd.Name)

    # Fast targeted exact check: new installed PCB single solid vs 2 motherboard key block boxes (world)
    # key block world boxes from motherboard contract X [99.975,101.175], Z [34.65,40.8], Y [43.0,45.6] / [51.6,54.2]
    key_boxes = [
        Part.makeBox(1.20, 2.60, 6.15, App.Vector(99.975, 43.0, 34.65)),
        Part.makeBox(1.20, 2.60, 6.15, App.Vector(99.975, 51.6, 34.65)),
    ]
    kd2 = App.openDocument(str(KIT_PATH))
    kroot2 = kd2.getObject("ComponentRoot")
    pcb_hits = []
    for o in kroot2.Group:
        if o.Name.endswith("_PCB"):
            for kb in key_boxes:
                c = o.Shape.common(kb)
                if c and not c.isNull() and c.Solids:
                    v = sum(s.Volume for s in c.Solids)
                    if v > 1e-5:
                        pcb_hits.append(round(v, 5))
    App.closeDocument(kd2.Name)
    ver["pcb_vs_motherboard_key_blocks_overlap_mm3"] = pcb_hits

    passed = (
        not ver["standalone"]["invalid"]
        and ver["standalone"]["goldfinger_solids"] == 288
        and ver["standalone"]["hs_closed_solids"] == 1
        and ver["standalone"]["bridge_floor_below_grooves_solid_all_25_stations"]
        and ver["standalone"]["bridge_right_mid_solid_at_x40"]
        and ver["standalone"]["module_height_peak0_to_far_ridge_mm"] > 33.9
        and not ver["installed_kit"]["invalid"]
        and ver["installed_kit"]["goldfinger_counts_per_stick"] == [288, 288]
        and ver["installed_kit"]["max_z_of_thick_non_pcb_parts"] <= 30.7001
        and not pcb_hits
    )
    rep = {"passed": passed, "seconds": round(time.time() - t0, 1), "verification": ver, "standalone_meta": s_meta, "kit_meta": k_meta}
    REPORT_PATH.write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")
    print("FURY V3 BUILD:", json.dumps({"passed": passed, "seconds": rep["seconds"], "kit": ver["installed_kit"], "sa_height": ver["standalone"]["module_height_peak0_to_far_ridge_mm"], "sa_bridge_ok": ver["standalone"]["bridge_floor_below_grooves_solid_all_25_stations"]}, ensure_ascii=True), flush=True)
    if not passed:
        raise RuntimeError("Verification failed, see report")


try:
    main()
    sys.stdout.flush()
    os._exit(0)
except Exception:
    tb = traceback.format_exc()
    REPORT_PATH.write_text(json.dumps({"passed": False, "error": tb}, ensure_ascii=True, indent=2), encoding="utf-8")
    sys.stderr.write(tb + "\n")
    sys.stderr.flush()
    os._exit(1)
