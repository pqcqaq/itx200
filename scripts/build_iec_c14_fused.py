# -*- coding: utf-8 -*-
"""Build high-fidelity fused IEC C14 appliance inlet (HCTL/LECI DB-14-F1 class) native FreeCAD component.

Primary dimensional authority: user-supplied four-view drawing references/iec_c14_fused/user_drawing.png
(printed nominal dimensions; subpixel calibrated feature positions).
Supplementary sources: official HCTL DB-14-F1 vector datasheet PDF (pure vector outlines) and LCSC high-res photos.

Coordinate convention (mm):
  X: rightward in user front view FV (symmetry axis X=0).
  Z: upward in user front view FV, flange bottom Z=0, flange top Z=33.00.
  Y: depth toward rear blades (+Y = rear); flange back face Y=0.
  Derived planes: bezel/drawer front face Y=-5.00, flange front Y=-3.00, cavity floor Y=11.50,
  housing rear pocket floor Y=15.50 (20.5 from bezel front), rear rim top Y=17.00,
  rear blade tip plane Y=25.50 (10.0 beyond housing rear).

Usage in FreeCAD GUI Python console:
  p = r"<repo>/scripts/build_iec_c14_fused.py"
  exec(compile(open(p, "rb").read(), p, "exec"), {"__file__": p, "IEC14_MODE": "all"})

IEC14_MODE: "all" (build + render) | "build" | "render"
"""

import json
import math
import os
import time
from pathlib import Path

import FreeCAD as App
import Part

ROOT = Path(__file__).resolve().parents[1]
OUT_FCSTD = ROOT / "cad" / "components" / "IEC_C14_Fused_DB14F1.FCStd"
REF_DIR = ROOT / "references" / "iec_c14_fused"
VALIDATION_JSON = REF_DIR / "validation.json"
MANIFEST_JSON = REF_DIR / "component_manifest.json"
PREVIEW_DIR = ROOT / "previews" / "iec_c14_fused"

DOC_NAME = "IEC_C14_Fused_DB14F1"
COMPONENT_KEY = "IEC_C14_Fused_DB14F1"

FONT_REG = r"C:/Windows/Fonts/arial.ttf"
FONT_BOLD = r"C:/Windows/Fonts/arialbd.ttf"
if not Path(FONT_BOLD).exists():
    FONT_BOLD = FONT_REG

PALETTE = {
    "PBT_BLACK": (0.115, 0.12, 0.135),
    "PA66_BLACK": (0.095, 0.10, 0.115),
    "NICKEL_PIN": (0.86, 0.88, 0.91),
    "TIN_TERM": (0.86, 0.88, 0.91),
    "TIN_STRAP": (0.88, 0.90, 0.92),
    "TIN_CLIP": (0.80, 0.82, 0.85),
    "TIN_CAP": (0.87, 0.89, 0.92),
    "RIVET_TIN": (0.86, 0.88, 0.91),
    "RIVET_GOLD": (0.86, 0.64, 0.20),
    "GLASS_FUSE": (0.72, 0.84, 0.88),
    "SLEEVE_NYLON": (0.84, 0.88, 0.90),
    "WIRE_RED": (0.82, 0.09, 0.09),
    "WIRE_BLUE": (0.08, 0.26, 0.84),
    "WIRE_BLACK": (0.10, 0.10, 0.12),
}

GROUP_DEFS = {
    "Housing": ("Grp_Housing_Base", "基座外壳（PBT 黑色，含法兰/前框/腔体/尾部隔筋）"),
    "FrontPins": ("Grp_Front_Pins_Ni", "C14 前公插销（黄铜镀镍：PE 长销×1、L/N 短销×2）"),
    "FuseDrawer": ("Grp_Fuse_Drawer", "保险丝抽屉组件 DB-14-FG（可整体沿 -Y 拉出，默认闭合）"),
    "RearTerm": ("Grp_Rear_Terminals_Tin", "后部端子插片 DB-14-D（黄铜镀锡×3，4.8×0.8 带水滴孔）"),
    "Strap": ("Grp_Link_Strap_Tin", "连接片铜排 DB-14-FP（黄铜镀锡×1）"),
    "Rivets": ("Grp_Rivets", "端子/保险管铆钉（镀锡铆帽与金色十字压点×5）"),
    "Wires": ("Grp_Wire_Harness_Optional", "可选外接线束组（默认隐藏，对应商品带线款）"),
}

# Verified key dimensions
Y_BEZEL_FRONT = -5.00
Y_FLANGE_FRONT = -3.00
Y_FLANGE_BACK = 0.00
Y_CAV_FLOOR = 11.50
Y_BODY_REAR_FLOOR = 15.50
Y_REAR_RIM_TOP = 17.00
Y_BLADE_TIP = 25.50

FLANGE_W = 44.20
FLANGE_H = 33.00
HOLE_DX = 36.00
HOLE_D = 3.50
CSK_D = 6.00
CSK_DEPTH = 1.25

PIN_SHORT_XZ = [(-7.00, 19.85), (7.00, 19.85)]
PIN_PE_XZ = (0.00, 23.85)
PIN_LEN_SHORT = 12.0
PIN_LEN_PE = 15.0

# Rear blades: (center X, center Z) verified via FV/BL/SV + HCTL BL + secA + calibrated rear photo PnP
REAR_BLADES = [
    ("A_PE", 0.00, 26.90),
    ("B", 7.00, 16.80),
    ("C", 8.50, 4.28),
]

# Rear internal cross rivet positions in 3D (X, Z) (from rear_int Xv,Z with X=-Xv, verified on photo img_10)
RIVETS_XZ = [
    ("C4_PE", 0.00, 23.85),
    ("C2_N", 7.00, 19.85),
    ("C0_Fuse", 8.50, 7.16),
    ("C3_StrapTop", -6.97, 19.85),
    ("C1_StrapBot", -8.50, 7.19),
]

# Link strap 3D polygon in (X, Z), CCW, from rear_int Xv,Z mapped by X=-Xv
STRAP_POLY_XZ = None  # assigned below after helper definition


def V(x, y, z):
    return App.Vector(float(x), float(y), float(z))


def opt_bb(shape):
    try:
        return shape.optimalBoundingBox(False, False)
    except Exception:
        try:
            return shape.optimalBoundingBox(False)
        except Exception:
            return shape.BoundBox


def ensure_ccw(pts):
    area = 0.0
    n = len(pts)
    for i in range(n):
        x1, z1 = pts[i]
        x2, z2 = pts[(i + 1) % n]
        area += x1 * z2 - x2 * z1
    pts = [(float(x), float(z)) for x, z in pts]
    if area < 0:
        pts.reverse()
    return pts


def ensure_pos(shape):
    try:
        if shape.Volume < 0:
            shape.reverse()
    except Exception:
        pass
    return shape


def offset_poly_xz(pts, d):
    pts = ensure_ccw(pts)
    n = len(pts)
    edges = []
    for i in range(n):
        x0, z0 = pts[i]
        x1, z1 = pts[(i + 1) % n]
        dx, dz = x1 - x0, z1 - z0
        L = math.hypot(dx, dz)
        nx, nz = dz / L, -dx / L  # outward normal for CCW polygon
        ox, oz = x0 + nx * d, z0 + nz * d
        edges.append((nx, nz, nx * ox + nz * oz, ox, oz))
    out = []
    for i in range(n):
        p_prev = edges[(i - 1) % n]
        p_cur = edges[i]
        a1, b1, c1 = p_prev[0], p_prev[1], p_prev[2]
        a2, b2, c2 = p_cur[0], p_cur[1], p_cur[2]
        det = a1 * b2 - a2 * b1
        if abs(det) < 1e-9:
            out.append((p_cur[3], p_cur[4]))
        else:
            x = (c1 * b2 - c2 * b1) / det
            z = (a1 * c2 - a2 * c1) / det
            out.append((x, z))
    return out


def wire_poly_xz(pts_xz, y):
    pts = [(float(x), float(z)) for x, z in pts_xz]
    edges = []
    n = len(pts)
    for i in range(n):
        x0, z0 = pts[i]
        x1, z1 = pts[(i + 1) % n]
        edges.append(Part.makeLine(V(x0, y, z0), V(x1, y, z1)))
    return Part.Wire(edges)


def wire_rounded_xz(pts_xz, radii, y):
    pts = ensure_ccw(pts_xz)
    n = len(pts)
    if isinstance(radii, (int, float)):
        rads = [float(radii)] * n
    else:
        rads = [float(r) for r in radii]
    # compute half angle and unit edge vectors
    info = []
    for i in range(n):
        P = pts[i]
        Pp = pts[(i - 1) % n]
        Pn = pts[(i + 1) % n]
        e1x, e1z = Pp[0] - P[0], Pp[1] - P[1]
        e2x, e2z = Pn[0] - P[0], Pn[1] - P[1]
        L1 = math.hypot(e1x, e1z)
        L2 = math.hypot(e2x, e2z)
        u1x, u1z = e1x / L1, e1z / L1
        u2x, u2z = e2x / L2, e2z / L2
        cos_t = max(-1.0, min(1.0, u1x * u2x + u1z * u2z))
        theta = math.acos(cos_t)
        half = max(1e-4, 0.5 * theta)
        L_edge_prev = math.hypot(P[0] - Pp[0], P[1] - Pp[1])
        L_edge_next = math.hypot(Pn[0] - P[0], Pn[1] - P[1])
        info.append({"P": P, "u1": (u1x, u1z), "u2": (u2x, u2z), "half": half, "Lp": L_edge_prev, "Ln": L_edge_next})

    ds = []
    for i in range(n):
        h = info[i]["half"]
        r = rads[i]
        d = r / math.tan(h) if r > 1e-6 else 0.0
        ds.append(d)
    # relax adjacent tangent lengths so they never overlap on shared edge
    for _ in range(5):
        for i in range(n):
            j = (i + 1) % n
            Lij = math.hypot(pts[j][0] - pts[i][0], pts[j][1] - pts[i][1])
            tot = ds[i] + ds[j]
            lim = Lij - 0.04
            if tot > lim and tot > 1e-9:
                f = max(0.05, lim / tot)
                ds[i] *= f
                ds[j] *= f
                rads[i] *= f
                rads[j] *= f

    T1, T2, M = [], [], []
    for i in range(n):
        P = info[i]["P"]
        u1x, u1z = info[i]["u1"]
        u2x, u2z = info[i]["u2"]
        h = info[i]["half"]
        r = rads[i]
        d = ds[i]
        t1 = (P[0] + u1x * d, P[1] + u1z * d)
        t2 = (P[0] + u2x * d, P[1] + u2z * d)
        T1.append(t1)
        T2.append(t2)
        if r > 1e-6 and d > 1e-6:
            bx, bz = u1x + u2x, u1z + u2z
            bl = math.hypot(bx, bz)
            cx = P[0] + bx / bl * (r / math.sin(h))
            cz = P[1] + bz / bl * (r / math.sin(h))
            mx, mz = (t1[0] - cx) + (t2[0] - cx), (t1[1] - cz) + (t2[1] - cz)
            ml = math.hypot(mx, mz)
            M.append((cx + mx / ml * r, cz + mz / ml * r))
        else:
            M.append(P)

    edges = []
    for i in range(n):
        a = T2[(i - 1) % n]
        b = T1[i]
        if math.hypot(b[0] - a[0], b[1] - a[1]) > 1e-5:
            edges.append(Part.makeLine(V(a[0], y, a[1]), V(b[0], y, b[1])))
        if math.hypot(T2[i][0] - T1[i][0], T2[i][1] - T1[i][1]) > 1e-5:
            edges.append(Part.Arc(V(T1[i][0], y, T1[i][1]), V(M[i][0], y, M[i][1]), V(T2[i][0], y, T2[i][1])).toShape())
    w = Part.Wire(edges)
    if not w.isClosed():
        w = Part.Wire(Part.__sortEdges__(edges) if hasattr(Part, "__sortEdges__") else edges)
    return w


def rect_pts_xz(x0, x1, z0, z1):
    return [(x0, z0), (x1, z0), (x1, z1), (x0, z1)]


def wire_rect_xz(x0, x1, z0, z1, y, r=0.0):
    pts = rect_pts_xz(x0, x1, z0, z1)
    if r > 1e-6:
        return wire_rounded_xz(pts, r, y)
    return wire_poly_xz(pts, y)


def extrude_xz_y(wire, y0, y1):
    f = Part.Face(wire) if isinstance(wire, Part.Wire) else wire
    if abs(y0 - f.BoundBox.YMin) > 0.2 and abs(y0 - wire.BoundBox.YMin) > 0.2:
        pass
    dy = y1 - y0
    sh = f.extrude(V(0, dy, 0))
    if abs(sh.Volume) < 1e-9:
        raise ValueError("Zero volume extrusion")
    # translate if wire y differs from y0
    wy = wire.BoundBox.YMin
    if abs(wy - y0) > 1e-7:
        sh.translate(V(0, y0 - wy, 0))
    return ensure_pos(sh)


def extrude_poly_y(pts_xz, y0, y1):
    w = wire_poly_xz(pts_xz, y0)
    return extrude_xz_y(w, y0, y1)


def box_xyz(x0, x1, y0, y1, z0, z1):
    x0, x1 = min(x0, x1), max(x0, x1)
    y0, y1 = min(y0, y1), max(y0, y1)
    z0, z1 = min(z0, z1), max(z0, z1)
    return Part.makeBox(x1 - x0, y1 - y0, z1 - z0, V(x0, y0, z0))


def octagon_pts_xz():
    # 27.00 wide (X +-13.5), 31.00 high (Z 1..32), vertices measured from HCTL rear_int / secA vector
    return [(-13.5, 3.5), (-11.0, 1.0), (11.0, 1.0), (13.5, 3.5), (13.5, 25.2), (6.7, 32.0), (-6.7, 32.0), (-13.5, 25.2)]


def shield_pts_xz():
    # 24.00 wide, 16.00 high Z 14..30, 45 deg top chamfer legs 5.0 (side walls to Z=25, top flat X +-7), bottom R2.0
    return [(-10.0, 14.0), (10.0, 14.0), (12.0, 16.0), (12.0, 25.0), (7.0, 30.0), (-7.0, 30.0), (-12.0, 25.0), (-12.0, 16.0)]


def make_pin_shape(xc, zc, length, y_root=Y_CAV_FLOOR, w=2.0, h=4.0, chamfer_len=1.5, tip_w=1.0, tip_h=2.3):
    y_tip = y_root - length
    y_ch = y_tip + chamfer_len
    body = box_xyz(xc - w / 2.0, xc + w / 2.0, y_ch, y_root, zc - h / 2.0, zc + h / 2.0)
    w1 = wire_rect_xz(xc - w / 2.0, xc + w / 2.0, zc - h / 2.0, zc + h / 2.0, y_ch, 0.0)
    w2 = wire_rect_xz(xc - tip_w / 2.0, xc + tip_w / 2.0, zc - tip_h / 2.0, zc + tip_h / 2.0, y_tip, 0.0)
    tip = Part.makeLoft([w1, w2], True, True)
    sh = body.fuse(tip)
    sh = sh.removeSplitter() if sh.isValid() else sh
    return ensure_pos(sh)


def teardrop_wire_xy(xc, y_head, r=1.28, tip_len=2.1, z=0.0):
    # Exact tangent teardrop in XY plane: round head toward -Y, tangent lines to tip at +Y
    yt = (r * r) / tip_len
    xt = math.sqrt(max(1e-9, r * r - yt * yt))
    tr = V(xc + xt, y_head + yt, z)
    tl = V(xc - xt, y_head + yt, z)
    pm = V(xc, y_head - r, z)
    tip = V(xc, y_head + tip_len, z)
    e_arc = Part.Arc(tr, pm, tl).toShape()
    e_l1 = Part.makeLine(tl, tip)
    e_l2 = Part.makeLine(tip, tr)
    return Part.Wire([e_arc, e_l1, e_l2])


def make_rear_terminal(xc, zc, y_foot0=15.55, y_foot1=16.35, foot_x_half=2.2, foot_z0=21.8, foot_z1=26.8,
                       y_blade0=15.9, y_straight_end=24.4, y_tip=Y_BLADE_TIP, blade_w=4.8, blade_t=0.8, tip_w=3.0):
    foot = box_xyz(xc - foot_x_half, xc + foot_x_half, y_foot0, y_foot1, foot_z0, foot_z1)
    # blade plan profile in XY at z = zc - t/2, extruded along Z by t
    bw = blade_w / 2.0
    tw = tip_w / 2.0
    prof = [
        (xc - bw, y_blade0), (xc + bw, y_blade0), (xc + bw, y_straight_end),
        (xc + tw, y_tip), (xc - tw, y_tip), (xc - bw, y_straight_end),
    ]
    z0 = zc - blade_t / 2.0
    edges = []
    for i in range(len(prof)):
        x0, y0 = prof[i]
        x1, y1 = prof[(i + 1) % len(prof)]
        edges.append(Part.makeLine(V(x0, y0, z0), V(x1, y1, z0)))
    wf = Part.Face(Part.Wire(edges))
    blade = ensure_pos(wf.extrude(V(0, 0, blade_t)))
    term = ensure_pos(foot.fuse(blade).removeSplitter())
    hole_w = teardrop_wire_xy(xc, 22.38, r=1.32, tip_len=1.84, z=z0 - 0.5)
    hole_sh = Part.Face(hole_w).extrude(V(0, 0, blade_t + 1.0))
    hole_sh = ensure_pos(hole_sh)
    term = term.cut(hole_sh)
    term = term.removeSplitter() if term.isValid() else term
    return ensure_pos(term)


def make_rivet(xc, zc, y_base, r=1.05, h=0.55, cross_w=0.32, cross_depth=0.30):
    head = Part.makeCylinder(r, h, V(xc, y_base, zc), V(0, 1, 0))
    # cross slot cut from top (y_base + h) downward by cross_depth
    y_top = y_base + h
    slot_h = cross_depth + 0.15
    b1 = box_xyz(xc - cross_w / 2.0, xc + cross_w / 2.0, y_top - cross_depth, y_top + 0.15, zc - r - 0.2, zc + r + 0.2)
    b2 = box_xyz(xc - r - 0.2, xc + r + 0.2, y_top - cross_depth, y_top + 0.15, zc - cross_w / 2.0, zc + cross_w / 2.0)
    sh = head.cut(b1.fuse(b2))
    sh = sh.removeSplitter() if sh.isValid() else sh
    sh = ensure_pos(sh)
    cols = []
    slot_y_min = y_top - cross_depth
    for f in sh.Faces:
        bb = opt_bb(f)
        is_slot_bottom = (bb.YLength < 0.02 and abs(bb.YMin - slot_y_min) < 0.03)
        is_slot_wall = (bb.YMin > slot_y_min - 0.03 and bb.YMax > y_top - 0.03 and bb.YLength > cross_depth * 0.5
                        and (bb.XLength < 0.06 or bb.ZLength < 0.06) and bb.XLength < 2.0 and bb.ZLength < 2.0)
        if is_slot_bottom or is_slot_wall:
            cols.append(PALETTE["RIVET_GOLD"])
        else:
            cols.append(PALETTE["RIVET_TIN"])
    return sh, cols


def make_text_solid(text, size, thickness, center_xyz, ux, uy, font=FONT_REG):
    outlines = Part.makeWireString(text, font, size, 0)
    solids = []
    for loops in outlines:
        if not loops:
            continue
        try:
            f = Part.makeFace(loops, "Part::FaceMakerBullseye")
            ex = f.extrude(V(0, 0, thickness))
            if ex.isValid() and abs(ex.Volume) > 1e-7:
                solids.append(ensure_pos(ex))
        except Exception:
            continue
    if not solids:
        return None
    solid = Part.makeCompound(solids)
    bb = solid.BoundBox
    solid.translate(V(-bb.Center.x, -bb.Center.y, -bb.ZMin))
    uz = ux.cross(uy)
    rot = App.Rotation(ux, uy, uz, "ZXY")
    solid.Placement = App.Placement(V(center_xyz[0], center_xyz[1], center_xyz[2]), rot).multiply(solid.Placement)
    return solid


def front_text_cut_tool(text, cap_height, center_x, center_z, y_face, cut_depth, font=FONT_REG, target_width_mm=None):
    # Build once at size 10 to measure cap height, then exact size. Letters face -Y: ux=+X, uy=+Z -> uz = ux cross uy = -Y.
    probe = make_text_solid(text, 10.0, 1.0, (0, 0, 0), V(1, 0, 0), V(0, 0, 1), font=font)
    if probe is None:
        raise RuntimeError("Text probe failed for " + text)
    cap10 = probe.BoundBox.ZLength
    size = 10.0 * cap_height / cap10
    # Local z from 0 to depth+0.2 maps along uz=-Y; local z=0 plane placed at y_face + cut_depth
    # so tool spans y in [y_face + cut_depth - (depth+0.2), y_face + cut_depth] = [y_face - 0.2, y_face + cut_depth]
    depth_extrude = cut_depth + 0.25
    tool = make_text_solid(text, size, depth_extrude, (center_x, y_face + cut_depth, center_z), V(1, 0, 0), V(0, 0, 1), font=font)
    if tool is not None and target_width_mm:
        bb = tool.BoundBox
        sx = target_width_mm / bb.XLength
        m = App.Matrix()
        m.A11 = sx
        m.A22 = 1.0
        m.A33 = 1.0
        tool = tool.transformGeometry(m)
        bb2 = tool.BoundBox
        tool.translate(V(center_x - bb2.Center.x, 0.0, 0.0))
    return tool


def rear_text_cut_tool(text, cap_height, center_x, center_z, y_face, cut_depth, font=FONT_REG):
    # Rear face viewed from +Y looking -Y: viewer right = -X, up = +Z -> ux = -X, uy = +Z -> uz = ux cross uy = (-X)x(+Z) = +Y.
    probe = make_text_solid(text, 10.0, 1.0, (0, 0, 0), V(-1, 0, 0), V(0, 0, 1), font=font)
    if probe is None:
        raise RuntimeError("Rear text probe failed")
    cap10 = probe.BoundBox.ZLength
    size = 10.0 * cap_height / cap10
    depth_extrude = cut_depth + 0.25
    # uz=+Y so local z=0 plane at y_face - cut_depth extrudes toward +Y to y_face + 0.25 (cutting inward from y_face)
    tool = make_text_solid(text, size, depth_extrude, (center_x, y_face - cut_depth, center_z), V(-1, 0, 0), V(0, 0, 1), font=font)
    return tool


STRAP_POLY_XZ = ensure_ccw([
    (-3.798, 20.738), (-10.201, 20.738), (-10.201, 3.764), (-9.198, 2.761),
    (-6.191, 2.761), (-5.211, 3.764), (-5.211, 16.546), (-3.798, 16.546),
])

# Pocket polygons in (X, Z) (3D front-view X; rear_int Xv mapped via X=-Xv, sized to give plastic clearance around metal)
POCKET_A_XZ = [(-2.3, 21.5), (2.3, 21.5), (2.85, 23.0), (2.85, 27.8), (-2.85, 27.8), (-2.85, 23.0)]
POCKET_B_XZ = [(3.7, 16.48), (10.4, 16.48), (10.4, 21.0), (8.9, 22.54), (5.1, 22.54), (3.7, 21.0)]
POCKET_C_XZ = [(5.29, 3.79), (11.7, 3.79), (11.7, 8.09), (10.42, 9.89), (6.59, 9.89), (5.29, 8.09)]
STRAP_POCKET_XZ = offset_poly_xz(STRAP_POLY_XZ, 0.40)



def face_normal_safe(f):
    try:
        u0, u1, v0, v1 = f.ParameterRange
        n = f.normalAt(0.5 * (u0 + u1), 0.5 * (v0 + v1))
        if n.Length > 1e-6:
            return n
    except Exception:
        pass
    return V(0, 1, 0)


def color_base_faces(shape):
    c_outer = (0.145, 0.15, 0.165)
    c_bezel_hi = (0.175, 0.18, 0.198)
    c_flange = (0.135, 0.14, 0.155)
    c_bevel = (0.20, 0.205, 0.22)
    c_cav_wall = (0.072, 0.077, 0.088)
    c_cav_floor = (0.058, 0.062, 0.072)
    c_collar_face = (0.20, 0.205, 0.225)
    c_collar_outer = (0.135, 0.14, 0.155)
    c_collar_inner = (0.095, 0.10, 0.115)
    c_urib = (0.17, 0.175, 0.19)
    c_rear_floor = (0.095, 0.10, 0.115)
    c_rear_rim = (0.16, 0.165, 0.18)

    YC_F = Y_CAV_FLOOR - 2.5  # 9.0 collar front plane
    cav_poly = ensure_ccw([(-12.0, 14.0), (12.0, 14.0), (12.0, 25.0), (7.0, 30.0), (-7.0, 30.0), (-12.0, 25.0)])
    pin_centers = [(-7.0, 19.85), (7.0, 19.85), (0.0, 23.85)]

    def pt_in_poly(x, z, poly):
        inside = False
        n = len(poly)
        for i in range(n):
            x1, z1 = poly[i]
            x2, z2 = poly[(i + 1) % n]
            if ((z1 > z) != (z2 > z)) and (x < (x2 - x1) * (z - z1) / (z2 - z1 + 1e-15) + x1):
                inside = not inside
        return inside

    cols = []
    for f in shape.Faces:
        bb = opt_bb(f)
        cx, cy, cz = bb.Center.x, bb.Center.y, bb.Center.z
        col = c_outer
        if cy > 15.45:
            if abs(cy - Y_BODY_REAR_FLOOR) < 0.06 and bb.YLength < 0.05:
                col = c_rear_floor
            elif cy > 16.9:
                col = c_rear_rim
            else:
                col = c_outer
        elif abs(cy - Y_CAV_FLOOR) < 0.05 and bb.YLength < 0.05 and cz > 13.9 and pt_in_poly(cx, cz, cav_poly):
            col = c_cav_floor
        elif YC_F - 0.05 <= cy <= Y_CAV_FLOOR + 0.02 and cz > 14.0 and (abs(cx) < 10.0 and cz < 28.0 or pt_in_poly(cx, cz, cav_poly)):
            # Collar region (Y in [9.0, 11.5]) or cavity interior region
            # Determine collar association
            in_collar_ring_front = False
            in_collar_bore = False
            in_collar_side = False
            if abs(cy - YC_F) < 0.04 and bb.YLength < 0.05:
                for sx, sz in pin_centers:
                    if abs(cx - sx) <= 2.52 and abs(cz - sz) <= 3.02:
                        in_collar_ring_front = True
                        break
            if not in_collar_ring_front and YC_F - 0.05 <= cy < Y_CAV_FLOOR - 0.02:
                for sx, sz in pin_centers:
                    if abs(cx - sx) < 1.25 and abs(cz - sz) < 2.25:
                        in_collar_bore = True
                        break
                    if abs(cx - sx) <= 2.52 and abs(cz - sz) <= 3.02 and (abs(cx - sx) > 1.15 or abs(cz - sz) > 2.15):
                        # vertical side faces of collar have small Z or X span; check normal orientation via bbox thinness
                        if bb.XLength < 0.05 or bb.ZLength < 0.05:
                            in_collar_side = True
                        break
            near_urib = (abs(abs(cx) - 6.0) < 1.02 and 26.9 <= cz <= 30.05 and abs(cz - 30.0) > 0.03)
            if in_collar_ring_front:
                col = c_collar_face
            elif in_collar_bore:
                col = c_collar_inner
            elif in_collar_side:
                col = c_collar_outer
            elif near_urib:
                col = c_urib
            elif cz > 14.0 and pt_in_poly(cx, cz, cav_poly):
                col = c_cav_wall
            else:
                col = c_outer
        elif abs(cy - Y_BEZEL_FRONT) < 0.02 and bb.YLength < 0.05:
            if abs(cx) <= 2.05 and 12.8 <= cz <= 15.65:
                col = (0.19, 0.195, 0.21)  # center tab front face
            elif abs(abs(cx) - 6.0) <= 1.02 and 26.9 <= cz <= 30.0:
                col = c_urib  # U rib front tip face at mouth
            else:
                col = (0.15, 0.155, 0.17)
        elif abs(cy - (-4.5)) < 0.02 and bb.YLength < 0.05:
            col = c_bezel_hi
        elif abs(cy - Y_FLANGE_FRONT) < 0.02 and bb.YLength < 0.05:
            col = c_flange
        elif -3.02 < cy < -2.35 and bb.YLength > 0.2 and bb.YLength < 0.8:
            n = face_normal_safe(f)
            if 0.3 < abs(n.y) < 0.98:
                col = c_bevel
        cols.append(tuple(col))
    return cols


def color_drawer_faces(shape):
    c_body = (0.12, 0.125, 0.14)
    c_front = (0.135, 0.14, 0.158)
    c_groove = (0.27, 0.27, 0.30)
    c_text = (0.33, 0.33, 0.36)
    cols = []
    for f in shape.Faces:
        bb = opt_bb(f)
        cx, cy, cz = bb.Center.x, bb.Center.y, bb.Center.z
        col = c_body
        if abs(cy - Y_BEZEL_FRONT) < 0.015 and bb.YLength < 0.04:
            col = c_front
        elif cy < -4.85 and cy > -4.995:
            if 3.75 < cz < 5.58 and abs(cx) < 10.65:
                col = c_text
            else:
                col = c_groove
        cols.append(tuple(col))
    return cols


class ComponentBuilder:
    def __init__(self, doc):
        self.doc = doc
        self.groups = {}
        self.leaves = []
        self.manifest_items = []
        root = doc.addObject("App::Part", "ComponentRoot")
        root.Label = "IEC C14 带保险丝品字插座 DB-14-F1（精确建模）"
        self.root = root
        for k, val in {
            "ComponentKey": COMPONENT_KEY,
            "ManufacturerReference": "HCTL / LECI DB-14-F1 (及讯华微等同款全铜品字带保险插座)",
            "ModelSeries": "DB-14-F1 (IEC 60320 C14 fused appliance inlet)",
            "PrimarySourceDrawing": "references/iec_c14_fused/user_drawing.png (printed nominal dimensions govern)",
            "SecondarySources": "references/iec_c14_fused/official/HCTL_DB-14-F1_datasheet.pdf; photos/LCSC_DB14F1_*.jpg",
            "CoordinateConvention": "mm; X right in front view, Z up from flange bottom (0..33.00), Y depth toward rear blades from flange back (Y=0; bezel front Y=-5, housing rear floor Y=15.5, blade tips Y=25.5).",
            "PanelCutout": "Panel cut-out: 27.50 x 31.50 mm R2.00, 2 x Ø3.50 through holes on 36.00 mm spacing at Z=16.50 (NOT body size 27.0 x 31.0).",
            "Rating": "10A 250VAC (IEC/VDE/3C), fuse 250VAC 6.3A 2.5W (5x20 mm); UL rating 10A 125VAC per HCTL datasheet.",
            "OptionalWireHarness": "Grp_Wire_Harness_Optional is hidden by default (bare dimensioned socket). Unhide to show spade receptacles + sleeves + red/blue/black leads.",
            "FuseDrawerOperation": "Translate Grp_Fuse_Drawer along -Y (e.g. Placement.Base.y -= 16 mm) to pull out drawer with fuse; restore to 0 to close.",
        }.items():
            root.addProperty("App::PropertyString", k, "Metadata")
            setattr(root, k, val)

        for gkey, (iname, ilabel) in GROUP_DEFS.items():
            gp = doc.addObject("App::Part", iname)
            gp.Label = ilabel
            root.addObject(gp)
            is_vis = (gkey != "Wires")
            gp.ViewObject.Visibility = is_vis
            gp.Visibility = is_vis
            self.groups[gkey] = gp

    def add_feature(self, obj_name, label, shape, group_key, uniform_color=None, face_colors=None,
                    visible=True, transparency=0, notes=""):
        if shape is None or shape.isNull():
            raise ValueError("Null shape for " + obj_name)
        nfaces = len(shape.Faces)
        if nfaces == 0:
            raise ValueError("No faces in " + obj_name)
        obj = self.doc.addObject("Part::Feature", obj_name)
        obj.Label = label
        obj.Shape = shape
        gp = self.groups[group_key]
        gp.addObject(obj)
        obj.ViewObject.DisplayMode = "Flat Lines"
        try:
            obj.ViewObject.Deviation = 0.05
            obj.ViewObject.AngularDeflection = 10.0
        except Exception:
            pass
        obj.ViewObject.LineColor = (0.30, 0.30, 0.33) if group_key in ("Housing", "FuseDrawer") else (0.38, 0.38, 0.40)
        obj.ViewObject.LineWidth = 1.0

        if face_colors is not None and len(face_colors) == nfaces:
            cols = [tuple(c[:3]) for c in face_colors]
        else:
            base_c = uniform_color or PALETTE["PBT_BLACK"]
            cols = [tuple(base_c)] * nfaces
        obj.ViewObject.ShapeColor = tuple(cols[0])
        obj.ViewObject.DiffuseColor = cols
        if transparency:
            obj.ViewObject.Transparency = int(transparency)
        vis = bool(visible and group_key != "Wires")
        obj.ViewObject.Visibility = vis
        obj.Visibility = vis

        self.leaves.append(obj)
        bb = opt_bb(shape)
        uniq_cols = []
        for c in cols:
            rc = tuple(round(x, 3) for x in c)
            if rc not in uniq_cols:
                uniq_cols.append(rc)
        self.manifest_items.append({
            "name": obj.Name,
            "label": obj.Label,
            "group": gp.Name,
            "solids": len(shape.Solids),
            "faces": nfaces,
            "is_valid": bool(shape.isValid()),
            "solids_volume_mm3": round(sum(s.Volume for s in shape.Solids), 3),
            "bbox_optimal_mm": [round(v, 4) for v in (bb.XMin, bb.YMin, bb.ZMin, bb.XMax, bb.YMax, bb.ZMax)],
            "visible": vis,
            "transparency": int(transparency),
            "colors_rgb": uniq_cols[:8],
            "notes": notes,
        })
        return obj


def build_base_shape():
    # 1. Flange outer rounded hexagon with exact 44.20 x 33.00 envelope after R1.8 side-tip fillets
    # Virtual sharp hex: tips (+-Xv, 16.5), top/bot flat endpoints (+-Xtop, 33 / 0) with slope matching user FV dX/dZ ~ 0.5208
    slope = 0.5208
    # Choose top virtual x at Z=33 from slope relation X_tip_v - X_top_v = 16.5*slope -> X_top_v = X_v - 8.593
    # Solve X_v iteratively so filleted rightmost point Xmax = 22.10 at R_tip = 1.8
    R_tip = 1.8
    X_target_half = FLANGE_W / 2.0
    X_v = X_target_half + 0.25
    for _ in range(12):
        X_top_v = X_v - 16.5 * slope
        # compute rightmost arc point directly with a trial wire to solve exact offset
        pts = [(0.0, 0.0), (X_top_v, 33.0), (X_v, 16.5), (X_top_v, 0.0)]
        # right tip is index 2 in [( -X_top,0),(X_top,0),(X_v,16.5),(X_top,33),(-X_top,33),(-X_v,16.5)]
        hx = [( -X_top_v, 0.0), (X_top_v, 0.0), (X_v, 16.5), (X_top_v, 33.0), (-X_top_v, 33.0), (-X_v, 16.5)]
        hx = ensure_ccw(hx)
        # compute tip interior angle from vectors
        P = (X_v, 16.5)
        u1 = (X_top_v - X_v, 16.5)
        u2 = (X_top_v - X_v, -16.5)
        l1 = math.hypot(*u1)
        cos_t = (u1[0] * u2[0] + u1[1] * u2[1]) / (l1 * l1)
        theta = math.acos(max(-1.0, min(1.0, cos_t)))
        half = 0.5 * theta
        Cx = X_v - (R_tip / math.sin(half))
        Xmax = Cx + R_tip
        X_v += (X_target_half - Xmax)

    X_top_v = X_v - 16.5 * slope
    outer_hex = ensure_ccw([(-X_top_v, 0.0), (X_top_v, 0.0), (X_v, 16.5), (X_top_v, 33.0), (-X_top_v, 33.0), (-X_v, 16.5)])
    w_outer = wire_rounded_xz(outer_hex, [2.0, 2.0, R_tip, 2.0, 2.0, R_tip], -2.40)
    flange_plate = extrude_xz_y(w_outer, -2.40, 0.00)

    # Front bevel loft to inner hex (filleted half-width target 21.00, Z top/bot 32.0 / 1.0)
    inner_half = 21.00
    # inner virtual tip & top scaled proportionally about center (0,16.5)
    scale_x = inner_half / X_target_half
    inner_top_v = X_top_v * scale_x
    inner_v = X_v * scale_x
    inner_hex_raw = [(-inner_top_v, 1.0), (inner_top_v, 1.0), (inner_v, 16.5), (inner_top_v, 32.0), (-inner_top_v, 32.0), (-inner_v, 16.5)]
    inner_hex_raw = ensure_ccw(inner_hex_raw)
    # adjust inner virtual tip x slightly so filleted tip lands at -/+21.00: approximate by small offset compensation from outer ratio
    inner_v_adj = inner_v + (X_v - inner_v) * 0.0
    w_inner = wire_rounded_xz(inner_hex_raw, 1.7, -3.00)
    # measure inner wire max X and correct once to exact inner_half = 21.00
    bb_i = Part.Face(w_inner).optimalBoundingBox()
    dx_err = inner_half - bb_i.XMax
    inner_hex_raw2 = []
    for x, z in inner_hex_raw:
        inner_hex_raw2.append((x + (dx_err if x > 0 else (-dx_err if x < -5 else 0.0)), z))
    w_inner = wire_rounded_xz(inner_hex_raw2, 1.7, -3.00)
    bevel = Part.makeLoft([w_inner, w_outer], True, True)
    bevel = ensure_pos(bevel)
    flange = ensure_pos(bevel.fuse(flange_plate))

    # 2. Front bezel two steps (outer 28.5 x 31 R2.5 Z1..32 Y-4.5..-3; inner 27.5 x 30 R2.0 Z1.5..31.5 Y-5..-4.5)
    bz1_w = wire_rounded_xz(rect_pts_xz(-14.25, 14.25, 1.0, 32.0), 2.5, -4.50)
    bz1 = extrude_xz_y(bz1_w, -4.50, -3.00)
    bz2_w = wire_rounded_xz(rect_pts_xz(-13.75, 13.75, 1.5, 31.5), 2.0, -5.00)
    bz2 = extrude_xz_y(bz2_w, -5.00, -4.50)

    # 3. Rear octagon body (27 x 31) from Y=-0.2 to Y=17.00 (rear rim plane)
    oct_w = wire_poly_xz(octagon_pts_xz(), -0.20)
    body = extrude_xz_y(oct_w, -0.20, Y_REAR_RIM_TOP)

    base = flange.fuse([bz1, bz2, body]).removeSplitter()
    base = ensure_pos(base)

    # 4. Cut C14 shield cavity from Y=-5.5 to Y_floor=11.5
    cav_wire = wire_rounded_xz(shield_pts_xz(), [0.0] * 8, -6.0) if False else wire_poly_xz(shield_pts_xz(), -6.0)
    # Add bottom R2.0 fillets properly: build shield with exact rounded bottom corners only via radii per vertex
    # Vertices for rounded function: sharp vertices (-12,14),(12,14),(12,25),(7,30),(-7,30),(-12,25) with bottom radii R2.0 and others 0
    cav_pts = [(-12.0, 14.0), (12.0, 14.0), (12.0, 25.0), (7.0, 30.0), (-7.0, 30.0), (-12.0, 25.0)]
    cav_w = wire_rounded_xz(cav_pts, [2.0, 2.0, 0.0, 0.0, 0.0, 0.0], -6.0)
    cav_cut = extrude_xz_y(cav_w, -6.0, Y_CAV_FLOOR)
    base = base.cut(cav_cut)

    # 5. Add three shallow 5x6 R0.5 root collars on cavity floor (height 2.5 mm, Y 9.0..11.5, leaving pin shafts bare and exposed),
    # plus 2 U ceiling ribs and center tab. Pins are NOT enclosed by full-depth sleeves.
    Y_COLLAR_FRONT = Y_CAV_FLOOR - 2.5  # Y = 9.0
    sleeve_adds = []
    bore_cuts = []
    for xc, zc in [(PIN_SHORT_XZ[0][0], PIN_SHORT_XZ[0][1]), (PIN_SHORT_XZ[1][0], PIN_SHORT_XZ[1][1]), PIN_PE_XZ]:
        sw = wire_rounded_xz(rect_pts_xz(xc - 2.5, xc + 2.5, zc - 3.0, zc + 3.0), 0.5, Y_COLLAR_FRONT)
        sl = extrude_xz_y(sw, Y_COLLAR_FRONT, Y_CAV_FLOOR + 0.35)
        sleeve_adds.append(sl)
        # Bore cut only through the collar thickness (from Y=8.5 in open air to Y_floor=11.5); never touches pins or cuts deep tunnels
        bw = wire_rounded_xz(rect_pts_xz(xc - 1.2, xc + 1.2, zc - 2.2, zc + 2.2), 0.3, Y_COLLAR_FRONT - 0.5)
        bc = extrude_xz_y(bw, Y_COLLAR_FRONT - 0.5, Y_CAV_FLOOR)
        bore_cuts.append(bc)

    # Two U ceiling ribs: width 2.0 centered X=+-6.0, bottom semicircle R1.0 center Z=28.0 -> bottom at 27.0, top overlaps ceiling Z=30 to 30.35
    for xu in (-6.0, 6.0):
        # build in XZ at Y=-5.0: polygon with bottom semicircle via explicit arc
        p_tl = (xu - 1.0, 30.35)
        p_tr = (xu + 1.0, 30.35)
        p_bl = (xu - 1.0, 28.0)
        p_br = (xu + 1.0, 28.0)
        p_bm = (xu, 27.0)
        yy = Y_BEZEL_FRONT
        e1 = Part.makeLine(V(p_tl[0], yy, p_tl[1]), V(p_bl[0], yy, p_bl[1]))
        ea = Part.Arc(V(p_bl[0], yy, p_bl[1]), V(p_bm[0], yy, p_bm[1]), V(p_br[0], yy, p_br[1])).toShape()
        e2 = Part.makeLine(V(p_br[0], yy, p_br[1]), V(p_tr[0], yy, p_tr[1]))
        e3 = Part.makeLine(V(p_tr[0], yy, p_tr[1]), V(p_tl[0], yy, p_tl[1]))
        wu = Part.Wire([e1, ea, e2, e3])
        urib = extrude_xz_y(wu, Y_BEZEL_FRONT, Y_CAV_FLOOR + 0.35)
        sleeve_adds.append(urib)

    # Center rectangular tab X in [-2, +2], Z in [12.9, 15.6], fused to divider wall
    tab = box_xyz(-2.0, 2.0, Y_BEZEL_FRONT, 2.0, 12.9, 15.6)
    sleeve_adds.append(tab)

    base = base.fuse(sleeve_adds).removeSplitter()
    for bc in bore_cuts:
        base = base.cut(bc)
    base = base.removeSplitter()

    # 6. Fuse drawer pocket cut: X +-12.30, Z 3.03..11.73, from Y=-6.0 to Y=12.5
    drawer_pocket = box_xyz(-12.30, 12.30, -6.0, 12.5, 3.03, 11.73)
    base = base.cut(drawer_pocket)

    # 7. Mounting holes 2-Ø3.5 on 36.0 at Z=16.5 with front Ø6.0 x 1.25 45deg countersinks on flange front face Y=-3.0
    for xh in (-18.0, 18.0):
        thru = Part.makeCylinder(HOLE_D / 2.0, 6.0, V(xh, -4.0, 16.5), V(0, 1, 0))
        csk = Part.makeCone(CSK_D / 2.0, HOLE_D / 2.0, CSK_DEPTH, V(xh, Y_FLANGE_FRONT, 16.5), V(0, 1, 0))
        csk_ext = Part.makeCylinder(CSK_D / 2.0, 0.3, V(xh, Y_FLANGE_FRONT - 0.3, 16.5), V(0, 1, 0))
        # Keep cone diameter exact at Y=-3.0: cone starts at Y=-3.0 so don't extend R3 cylinder over cone; cut cone then thru
        base = base.cut(thru)
        base = base.cut(csk)

    # 8. Rear pockets cut from Y=15.5 to Y=19.0 (floors at Y=15.5, rim top at Y=17.0)
    for poly in (POCKET_A_XZ, POCKET_B_XZ, POCKET_C_XZ, STRAP_POCKET_XZ):
        pc = extrude_poly_y(poly, Y_BODY_REAR_FLOOR, 19.0)
        base = base.cut(pc)

    # Blade exit clearance slots in pocket divider walls (guarantee no plastic contact on blades)
    for _, xc, zc in REAR_BLADES:
        # slot slightly larger than blade 4.8 x 0.8 -> 5.2 x 1.2
        sc = box_xyz(xc - 2.6, xc + 2.6, Y_BODY_REAR_FLOOR - 0.05, 19.0, zc - 0.6, zc + 0.6)
        # do NOT cut below floor Y=15.5 -> start at 15.5 exact (only removes wall above floor)
        sc = box_xyz(xc - 2.6, xc + 2.6, Y_BODY_REAR_FLOOR, 19.0, zc - 0.6, zc + 0.6)
        base = base.cut(sc)

    # Round Ø5.0 hole at (X=0, Z=7.20): blind hole from rear face Y=17.0 down to Y=13.0
    rhole = Part.makeCylinder(2.5, 5.5, V(0.0, 13.0, 7.20), V(0, 1, 0))
    base = base.cut(rhole)

    # Engraved rear rim markings on Y=17.0 rim face (cut inward toward -Y by 0.12 mm)
    for txt, cx, cz, caph in [("L", -12.05, 16.9, 2.4), ("N", 11.9, 16.5, 2.4), ("W", 11.9, 19.3, 1.8), ("N", 11.9, 12.0, 2.2)]:
        try:
            t = rear_text_cut_tool(txt, caph, cx, cz, Y_REAR_RIM_TOP, 0.12, font=FONT_BOLD)
            if t is not None:
                base = base.cut(t)
        except Exception as e:
            print("rear text engrave skipped", txt, e)

    if base.isValid():
        rs = base.removeSplitter()
        if rs.isValid():
            base = rs
    return ensure_pos(base)


def build_drawer_body():
    # Outer box X +-12.25, Z 3.08..11.68, Y -5.0..12.2
    outer = box_xyz(-12.25, 12.25, Y_BEZEL_FRONT, 12.2, 3.08, 11.68)
    # Hollow open-top fuse tray: inner X +-11.25, floor Z=4.60, up to above top (11.9), Y -3.2..11.2
    inner = box_xyz(-11.25, 11.25, -3.2, 11.2, 4.60, 12.0)
    body = outer.cut(inner)

    # Front decorative frame grooves (engraved 0.14 mm into Y=-5.0 face): 2 rounded square rings + center bar ring + fine outer rim groove
    def ring_cut_tool(x0, x1, z0, z1, r_out, r_in, wall=0.22):
        y_start = Y_BEZEL_FRONT - 0.15
        ow = wire_rounded_xz(rect_pts_xz(x0, x1, z0, z1), r_out, y_start)
        iw = wire_rounded_xz(rect_pts_xz(x0 + wall, x1 - wall, z0 + wall, z1 - wall), max(0.1, r_in), y_start)
        of = Part.Face(ow)
        inf = Part.Face(iw)
        rf = of.cut(inf)
        if not rf.Faces:
            return None
        sh = rf.extrude(V(0, 0.15 + 0.14, 0))
        return ensure_pos(sh)

    grooves = []
    for args in [
        (-8.45, -4.55, 6.25, 10.95, 0.55, 0.40),
        (4.55, 8.45, 6.25, 10.95, 0.55, 0.40),
        (-4.55, 4.55, 7.20, 10.00, 0.25, 0.12),
    ]:
        g = ring_cut_tool(*args)
        if g is not None:
            grooves.append(g)
    # fine perimeter groove line inset 0.20 mm inside cover edge
    g_rim = ring_cut_tool(-12.04, 12.04, 3.28, 11.48, 0.3, 0.2, wall=0.18)
    if g_rim is not None:
        grooves.append(g_rim)

    if grooves:
        base_g = grooves[0]
        for g in grooves[1:]:
            base_g = base_g.fuse(g)
        body = body.cut(base_g)

    # Engraved text USE ONLY WITH 250V FUSE on front face Y=-5.0: cap height 1.39 mm, center Z=4.66, depth 0.12
    tt = front_text_cut_tool("USE ONLY WITH 250V FUSE", 1.39, 0.0, 4.66, Y_BEZEL_FRONT, 0.14, font=FONT_REG, target_width_mm=20.6)
    if tt is not None:
        body = body.cut(tt)
    body = body.removeSplitter() if body.isValid() else body
    return ensure_pos(body)


def build_fuse_and_caps_and_clips():
    zc = 7.12
    yc = 7.2
    # Glass tube X in [-6.6, +6.6], R=2.45 (fused solid glass cylinder; caps touch at X=+-6.6 faces -> total 20.0 mm length)
    glass = Part.makeCylinder(2.45, 13.2, V(-6.6, yc, zc), V(1, 0, 0))
    # End caps: solid cylinders length 3.4 with 0.25 outer bevel via revolve profile -> single solid each
    def cap_solid(x_start, sign):
        xi = sign * 6.6
        xo = sign * 10.0
        xb = sign * (10.0 - 0.25)
        r_out = 2.50
        r_tip = 2.22
        prof = [(xi, zc), (xi, zc + r_out), (xb, zc + r_out), (xo, zc + r_tip), (xo, zc)]
        poly = [V(x, yc, z) for x, z in prof]
        w = Part.Wire([Part.makeLine(poly[i], poly[(i + 1) % len(poly)]) for i in range(len(poly))])
        f = Part.Face(w)
        rev = f.revolve(V(0, yc, zc), V(1, 0, 0), 360.0)
        return ensure_pos(rev.removeSplitter() if rev.isValid() else rev)

    cap_l = cap_solid(-6.6, -1)
    cap_r = cap_solid(6.6, 1)

    # Two spring C-clips around end caps with R_in=2.58 > R_cap=2.50 (0.08 radial clearance), wrap +-112 deg from +Z
    clips = []
    for xmid in (-8.3, 8.3):
        rin, rout = 2.58, 3.15
        a0, a1 = -112.0, 112.0  # angle measured from +Z toward +Y/-Y: point = (y = yc + R*sin(a), z = zc + R*cos(a))
        nseg = 24
        outer_pts = []
        inner_pts = []
        for i in range(nseg + 1):
            a = math.radians(a0 + (a1 - a0) * i / nseg)
            outer_pts.append((xmid, yc + rout * math.sin(a), zc + rout * math.cos(a)))
            inner_pts.append((xmid, yc + rin * math.sin(a), zc + rin * math.cos(a)))
        # build smooth polyline face with many small chords (valid solid, simple) - or exact arc edges using Arc through 3 pts:
        p_o0 = outer_pts[0]
        p_om = outer_pts[nseg // 2]
        p_o1 = outer_pts[-1]
        p_i1 = inner_pts[-1]
        p_im = inner_pts[nseg // 2]
        p_i0 = inner_pts[0]
        xx = xmid - 1.3
        def to_x(pt): return V(xx, pt[1], pt[2])
        e1 = Part.Arc(to_x(p_o0), to_x(p_om), to_x(p_o1)).toShape()
        e2 = Part.makeLine(to_x(p_o1), to_x(p_i1))
        e3 = Part.Arc(to_x(p_i1), to_x(p_im), to_x(p_i0)).toShape()
        e4 = Part.makeLine(to_x(p_i0), to_x(p_o0))
        wf = Part.Face(Part.Wire([e1, e2, e3, e4]))
        clip = ensure_pos(wf.extrude(V(2.6, 0, 0)))
        clips.append(clip)
    return glass, cap_l, cap_r, clips[0], clips[1]


def build_wire_harness_parts():
    # 3 receptacles + sleeves + wires on the 3 rear blades (all non-overlapping with blades and each other)
    parts = []
    configs = [
        ("A_PE", 0.00, 26.90, PALETTE["WIRE_RED"]),
        ("B_N", 7.00, 16.80, PALETTE["WIRE_BLUE"]),
        ("C_F", 8.50, 4.28, PALETTE["WIRE_BLACK"]),
    ]
    for tag, xc, zc, wcol in configs:
        # Female spade body box 5.8 wide X, 3.2 tall Z, Y 22.0..30.0; slot 5.1 x 1.2 from Y=21.5 to Y=27.8 (blade tip 25.5 sits inside with clearance)
        box = box_xyz(xc - 2.9, xc + 2.9, 22.0, 30.0, zc - 1.6, zc + 1.6)
        # Crimp box 5.6 x 3.6 (half 2.8, 1.8) Y 29.8..34.5 fused to body
        crimp = box_xyz(xc - 2.8, xc + 2.8, 29.8, 34.5, zc - 1.8, zc + 1.8)
        metal = box.fuse(crimp).removeSplitter()
        blade_slot = box_xyz(xc - 2.55, xc + 2.55, 21.5, 27.8, zc - 0.62, zc + 0.62)
        wire_hole = Part.makeCylinder(1.58, 3.2, V(xc, 31.6, zc), V(0, 1, 0))  # Y 31.6..34.8
        metal = metal.cut(blade_slot).cut(wire_hole)
        metal = metal.removeSplitter() if metal.isValid() else metal
        parts.append(("Receptacle_Terminal_" + tag, "母插簧压接端子 " + tag, ensure_pos(metal), "metal", PALETTE["TIN_TERM"], 0))

        # Outer protective nylon sleeve: rounded rect tube X half 3.65 / Z half 2.6 outer (7.3 x 5.2), inner X half 3.12 / Z half 2.02 bore from Y=25.2..35.4
        ow = wire_rounded_xz(rect_pts_xz(xc - 3.65, xc + 3.65, zc - 2.6, zc + 2.6), 1.2, 25.0)
        iw = wire_rounded_xz(rect_pts_xz(xc - 3.12, xc + 3.12, zc - 2.02, zc + 2.02), 0.5, 25.0)
        of = Part.Face(ow)
        inf = Part.Face(iw)
        rf = of.cut(inf)
        sleeve = ensure_pos(rf.extrude(V(0, 10.4, 0)))  # Y 25.0..35.4
        parts.append(("Terminal_Protect_Sleeve_" + tag, "插簧绝缘护套 " + tag, sleeve, "sleeve", PALETTE["SLEEVE_NYLON"], 30))

        # PVC wire cylinder R=1.50 from Y=32.0 (inside crimp hole R=1.58 with 0.08 radial clearance) out to Y=62.0
        wire = Part.makeCylinder(1.50, 30.0, V(xc, 32.0, zc), V(0, 1, 0))
        parts.append(("Power_Lead_Wire_" + tag, "电源引线 " + tag, ensure_pos(wire), "wire", wcol, 0))
    return parts


def fuse_all_valid(shapes):
    out = []
    for s in shapes:
        if s is None or s.isNull():
            continue
        out.append(s)
    return out


def run_validation(doc, builder, base_shape):
    doc.recompute()
    leaves = builder.leaves
    per_leaf = []
    invalid_leaves = []
    total_leaf_solids = 0
    visible_leaf_solids = 0
    for obj in leaves:
        sh = obj.Shape
        nsol = len(sh.Solids)
        valid = bool(sh.isValid())
        sol_vol = float(sum(s.Volume for s in sh.Solids))
        total_leaf_solids += nsol
        if obj.ViewObject.Visibility:
            visible_leaf_solids += nsol
        if (not valid) or nsol < 1 or sol_vol <= 1e-6:
            invalid_leaves.append(obj.Name)
        per_leaf.append({
            "name": obj.Name,
            "is_valid": valid,
            "solids": nsol,
            "faces": len(sh.Faces),
            "solids_volume_mm3": round(sol_vol, 3),
        })

    root_shape = builder.root.Shape
    root_solids = len(root_shape.Solids)
    root_valid = bool(root_shape.isValid())
    rbb = opt_bb(root_shape)
    root_bbox = [round(v, 4) for v in (rbb.XMin, rbb.YMin, rbb.ZMin, rbb.XMax, rbb.YMax, rbb.ZMax)]
    root_size = [round(rbb.XLength, 4), round(rbb.YLength, 4), round(rbb.ZLength, 4)]

    # Strict OCCT BOP check per leaf shape
    bop_errors = []
    for obj in leaves:
        try:
            obj.Shape.check(True)
        except Exception as e:
            bop_errors.append({"name": obj.Name, "error": str(e)[:300]})

    # Pairwise interference among ALL leaves (including hidden wire harness leaves)
    interferences = []
    n = len(leaves)
    shapes_cache = [obj.Shape for obj in leaves]
    bbs_cache = [opt_bb(sh) for sh in shapes_cache]
    for i in range(n):
        bi = bbs_cache[i]
        for j in range(i + 1, n):
            bj = bbs_cache[j]
            # bbox overlap check with small tolerance
            ox = min(bi.XMax, bj.XMax) - max(bi.XMin, bj.XMin)
            oy = min(bi.YMax, bj.YMax) - max(bi.YMin, bj.YMin)
            oz = min(bi.ZMax, bj.ZMax) - max(bi.ZMin, bj.ZMin)
            if ox <= 1e-4 or oy <= 1e-4 or oz <= 1e-4:
                continue
            try:
                c = shapes_cache[i].common(shapes_cache[j])
                vc = float(sum(s.Volume for s in c.Solids)) if c.Solids else 0.0
            except Exception as e:
                vc = -1.0
            if vc > 0.01 or vc < 0:
                interferences.append({"a": leaves[i].Name, "b": leaves[j].Name, "common_volume_mm3": round(vc, 4)})

    # Key probes
    probes = {}
    for side, xh in [("L_ear", -18.0), ("R_ear", 18.0)]:
        probes[side + "_through_hole_open"] = (not base_shape.isInside(V(xh, -1.5, 16.5), 1e-4, True))
        probes[side + "_csk_open_at_face"] = (not base_shape.isInside(V(xh + 2.5, -2.85, 16.5), 1e-4, True))
        probes[side + "_solid_below_csk"] = (base_shape.isInside(V(xh + 2.5, -0.5, 16.5), 1e-4, True))

    pin_bbs = {}
    for name in ("Pin_PE_Long_15mm", "Pin_L_Short_12mm", "Pin_N_Short_12mm"):
        o = doc.getObject(name)
        bb = opt_bb(o.Shape)
        pin_bbs[name] = [round(bb.XMin, 3), round(bb.XMax, 3), round(bb.YMin, 3), round(bb.YMax, 3), round(bb.ZMin, 3), round(bb.ZMax, 3)]
    probes["pin_bboxes_xyz"] = pin_bbs

    rear_objs = {o.Name: o for o in leaves if o.Name.startswith("Rear_Terminal_")}
    rprobe = {}
    for obj_name, obj in rear_objs.items():
        # find matching blade Z from center of blade section at Y=24.0 (probe candidate Zs)
        found_z = None
        for _, xc, zc in REAR_BLADES:
            if obj.Shape.isInside(V(xc, 19.5, zc), 1e-4, True) and obj.Shape.isInside(V(xc + 2.2, 19.5, zc), 1e-4, True) and (not obj.Shape.isInside(V(xc + 2.65, 19.5, zc), 1e-4, True)):
                found_z = (xc, zc)
        rprobe[obj_name] = {"y_max": round(opt_bb(obj.Shape).YMax, 3), "blade_center_xz_matched": found_z}
    probes["rear_blades"] = rprobe

    # Color check on rivets (gold faces present)
    riv_col_check = {}
    for obj in leaves:
        if obj.Name.startswith("Rivet_"):
            dc = list(obj.ViewObject.DiffuseColor)
            has_gold = any(abs(c[0] - PALETTE["RIVET_GOLD"][0]) < 0.03 and abs(c[1] - PALETTE["RIVET_GOLD"][1]) < 0.05 for c in dc)
            riv_col_check[obj.Name] = {"diffuse_count": len(dc), "face_count": len(obj.Shape.Faces), "has_gold_cross": has_gold}

    drawer_grp = doc.getObject("Grp_Fuse_Drawer")
    wires_grp = doc.getObject("Grp_Wire_Harness_Optional")
    wires_hidden = (not wires_grp.ViewObject.Visibility) and all(not o.ViewObject.Visibility for o in builder.groups["Wires"].Group)

    checks = {
        "all_leaves_valid_solids": len(invalid_leaves) == 0,
        "all_leaves_bop_check_pass": len(bop_errors) == 0,
        "root_shape_valid": root_valid,
        "invalid_leaves": invalid_leaves,
        "zero_pairwise_interference": len(interferences) == 0,
        "root_shape_solids_equals_visible_leaves_solids": root_solids == visible_leaf_solids,
        "overall_width_44_20": abs(rbb.XLength - 44.20) < 0.02,
        "overall_height_33_00": abs(rbb.ZLength - 33.00) < 0.02 and abs(rbb.ZMin) < 0.01,
        "front_face_at_minus5": abs(rbb.YMin - (-5.00)) < 0.02,
        "blade_tips_at_plus25_5": abs(rbb.YMax - 25.50) < 0.02,
        "drawer_closed_at_identity": abs(drawer_grp.Placement.Base.Length) < 1e-6,
        "wire_harness_hidden_by_default": wires_hidden,
    }
    pin_bb_dict = probes["pin_bboxes_xyz"]
    def pin_close(name, xc, y_tip_exp):
        vals = pin_bb_dict.get(name)
        if not vals:
            return False
        x0, x1, y0, y1, z0, z1 = vals
        return (abs((x0 + x1) / 2.0 - xc) < 0.005 and abs((x1 - x0) - 2.0) < 0.005 and
                abs((z1 - z0) - 4.0) < 0.005 and abs(y0 - y_tip_exp) < 0.005 and abs(y1 - Y_CAV_FLOOR) < 0.005)
    checks["front_pin_positions_lengths_exact"] = (
        pin_close("Pin_L_Short_12mm", -7.0, -0.5) and
        pin_close("Pin_N_Short_12mm", 7.0, -0.5) and
        pin_close("Pin_PE_Long_15mm", 0.0, -3.5)
    )
    rb_probe = probes["rear_blades"]
    checks["rear_blades_width_z_y_exact"] = (
        len(rb_probe) == 3 and all(v["blade_center_xz_matched"] is not None and abs(v["y_max"] - 25.5) < 0.005 for v in rb_probe.values())
    )
    # Teardrop hole position probes at new measured hole location (Y head center 22.38, top 21.06, tip 24.22)
    hole_probe_ok = True
    for obj in leaves:
        if obj.Name.startswith("Rear_Terminal_"):
            matched = None
            for _, xc, zc in REAR_BLADES:
                if obj.Shape.isInside(V(xc, 24.3, zc), 1e-4, True):
                    matched = (xc, zc)
                    break
            if matched is None:
                hole_probe_ok = False
                break
            xc, zc = matched
            # hole interior at round center (22.38) and taper (23.6) must be void; solid shaft before hole (20.2) and behind hole tip (24.32) must be solid
            if (obj.Shape.isInside(V(xc, 22.38, zc), 1e-4, True) or
                obj.Shape.isInside(V(xc, 23.6, zc), 1e-4, True) or
                not obj.Shape.isInside(V(xc, 20.2, zc), 1e-4, True) or
                not obj.Shape.isInside(V(xc, 24.32, zc), 1e-4, True)):
                hole_probe_ok = False
                break
    checks["rear_teardrop_hole_position_exact"] = hole_probe_ok

    # Verify pins are NOT wrapped by deep sleeves: side point at 1.8 mm from pin axis must be air along exposed shaft,
    # while root collar side wall at Y=10.2 exists, and pin shaft itself is solid there.
    unwrap_ok = True
    pin_objs = {o.Name: o.Shape for o in leaves if o.Name in ("Pin_L_Short_12mm", "Pin_N_Short_12mm", "Pin_PE_Long_15mm")}
    for pname, px, pz, shaft_ys in [
        ("Pin_L_Short_12mm", -7.0, 19.85, [-0.2, 2.0, 5.0, 8.5]),
        ("Pin_N_Short_12mm", 7.0, 19.85, [-0.2, 2.0, 5.0, 8.5]),
        ("Pin_PE_Long_15mm", 0.0, 23.85, [-3.0, -1.0, 3.0, 6.0, 8.5]),
    ]:
        psh = pin_objs[pname]
        for yy in shaft_ys:
            if base_shape.isInside(V(px + 1.8, yy, pz), 1e-4, True) or base_shape.isInside(V(px - 1.8, yy, pz), 1e-4, True):
                unwrap_ok = False
            if not psh.isInside(V(px, yy, pz), 1e-4, True):
                unwrap_ok = False
        if not base_shape.isInside(V(px + 1.8, 10.2, pz), 1e-4, True):
            unwrap_ok = False  # root collar side wall present at Y=10.2
    checks["pins_shafts_exposed_not_wrapped"] = unwrap_ok

    all_ok = all(bool(v) for k, v in checks.items() if k != "invalid_leaves")

    validation = {
        "all_ok": all_ok,
        "checks": checks,
        "root_shape_valid": root_valid,
        "root_shape_solids": root_solids,
        "visible_leaf_solids": visible_leaf_solids,
        "total_leaf_count": len(leaves),
        "total_leaf_solids_incl_hidden": total_leaf_solids,
        "root_bbox_optimal_xyz_minmax": root_bbox,
        "root_size_xyz_mm": root_size,
        "bop_errors": bop_errors,
        "bop_checked_count": len(leaves),
        "interferences_count": len(interferences),
        "interferences": interferences,
        "probes": probes,
        "rivet_color_check": riv_col_check,
        "per_leaf": per_leaf,
        "key_dimensions_mm": {
            "flange": "44.20 wide x 33.00 high, plate 3.00 thick (Y -3.0..0) with front perimeter bevel",
            "bezel_front_face_Y": Y_BEZEL_FRONT,
            "body_depth_from_bezel_front": 20.50,
            "housing_rear_floor_Y": Y_BODY_REAR_FLOOR,
            "rear_rim_top_Y": Y_REAR_RIM_TOP,
            "blade_projection_beyond_housing_rear": 10.00,
            "blade_tip_Y": Y_BLADE_TIP,
            "mounting_holes": "2 x Ø3.50 at X=+-18.00 (36.00 spacing), Z=16.50; front countersink Ø6.00 x 1.25",
            "front_cavity_shield": "24.00 x 16.00 (Z 14..30), top 45deg chamfers to X=+-7 at Z=30, bottom R2.0, floor Y=11.50 (depth 16.5 within 17 +0/-1)",
            "front_pins": "2.0 x 4.0 section, L/N at (+-7.0, 19.85) len 12.0 tip Y=-0.5; PE at (0, 23.85) len 15.0 tip Y=-3.5; tip flat 1.0 x 2.3 over 1.5 chamfer",
            "rear_blades_XZ": [[xc, zc] for _, xc, zc in REAR_BLADES],
            "rear_blade_section": "4.80 wide x 0.80 thick, teardrop hole, tip flat 3.0 wide",
            "fuse_cover": "24.50 x 8.60 (X +-12.25, Z 3.08..11.68), front Y=-5.00, engraved USE ONLY WITH 250V FUSE",
            "glass_fuse": "5 x 20 mm (Ø5.0 caps, total length X -10..+10), axis Z=7.12, Y=7.2",
            "panel_cutout_reference_mm": "27.50 x 31.50 R2.00 rounded rectangle, 2-Ø3.50 at 36.00 mm centers (for chassis rear panel)",
        },
    }
    json.dump(validation, open(str(VALIDATION_JSON), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    return validation


def save_and_reopen_validate(doc, builder, validation):
    OUT_FCSTD.parent.mkdir(parents=True, exist_ok=True)
    doc.recompute()
    doc.saveAs(str(OUT_FCSTD))
    groups_manifest = [{'name': gp.Name, 'label': gp.Label, 'visible': bool(gp.ViewObject.Visibility)} for gp in builder.groups.values()]
    name = doc.Name
    App.closeDocument(name)
    reopened = App.openDocument(str(OUT_FCSTD))
    reopened.recompute()
    feats = [o for o in reopened.Objects if o.TypeId == "Part::Feature"]
    bad = [o.Name for o in feats if (not o.Shape.isValid()) or len(o.Shape.Solids) < 1]
    root = reopened.getObject("ComponentRoot")
    rsh = root.Shape
    rbb = opt_bb(rsh)
    drawer = reopened.getObject("Grp_Fuse_Drawer")
    wires = reopened.getObject("Grp_Wire_Harness_Optional")
    rivet_sample = reopened.getObject("Rivet_C4_PE")
    dc_sample = list(rivet_sample.ViewObject.DiffuseColor) if rivet_sample is not None else []

    reopen_info = {
        "reopen_ok": len(bad) == 0 and root is not None and rsh.isValid(),
        "part_feature_count": len(feats),
        "invalid_after_reopen": bad,
        "root_solids_after_reopen": len(rsh.Solids),
        "root_size_after_reopen_mm": [round(rbb.XLength, 4), round(rbb.YLength, 4), round(rbb.ZLength, 4)],
        "drawer_placement_after_reopen": [drawer.Placement.Base.x, drawer.Placement.Base.y, drawer.Placement.Base.z],
        "wires_visible_after_reopen": bool(wires.ViewObject.Visibility),
        "rivet_diffuse_color_faces_match": len(dc_sample) == len(rivet_sample.Shape.Faces) if rivet_sample is not None else False,
    }
    reopened.save()
    validation["reopen_check"] = reopen_info
    if not reopen_info["reopen_ok"]:
        validation["all_ok"] = False
    json.dump(validation, open(str(VALIDATION_JSON), "w", encoding="utf-8"), ensure_ascii=False, indent=2)

    manifest = {
        "component_key": COMPONENT_KEY,
        "file": str(OUT_FCSTD.relative_to(ROOT)).replace("\\", "/"),
        "root_object": "ComponentRoot",
        "coordinate_convention": root.getPropertyByName("CoordinateConvention"),
        "groups": groups_manifest,
        "items": builder.manifest_items,
    }
    json.dump(manifest, open(str(MANIFEST_JSON), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print("IEC14 saved & reopen validated:", json.dumps(reopen_info, ensure_ascii=False))
    print("IEC14 validation all_ok:", validation["all_ok"], "interferences:", validation["interferences_count"])
    return reopened


def build_model():
    # Close only our own previously opened target doc if present (never touch user's other open docs)
    for name, d in list(App.listDocuments().items()):
        if name == DOC_NAME or (d.FileName and os.path.normcase(d.FileName) == os.path.normcase(str(OUT_FCSTD))):
            App.closeDocument(name)

    doc = App.newDocument(DOC_NAME)
    doc.Label = "IEC C14 带保险丝插座 DB-14-F1"
    builder = ComponentBuilder(doc)

    base_shape = build_base_shape()
    print("Base built: valid=", base_shape.isValid(), "solids=", len(base_shape.Solids), "volume=", round(sum(s.Volume for s in base_shape.Solids), 2))
    # Keep single solid if any tiny sliver separated (verify count)
    if len(base_shape.Solids) > 1:
        solids_sorted = sorted(base_shape.Solids, key=lambda s: -s.Volume)
        print("Base had multiple solids, volumes:", [round(s.Volume, 3) for s in solids_sorted])
        base_shape = ensure_pos(solids_sorted[0])

    builder.add_feature("Base_Housing_PBT", "DF-14-F1 基座（PBT 黑色，含法兰沉孔/腔体/根部浅方环/尾部隔筋）",
                        base_shape, "Housing", face_colors=color_base_faces(base_shape),
                        notes="Single molded PBT body: 44.2x33 flange, 3.0 thick, Ø6 countersinks, stepped bezel, shield cavity, three shallow 5x6 root collars (2.5 mm tall on cavity floor, leaving pin shafts bare), U ceiling ribs, rear pockets & Ø5 hole.")

    # Front pins
    pe_xc, pe_zc = PIN_PE_XZ
    pe_pin = make_pin_shape(pe_xc, pe_zc, PIN_LEN_PE)
    builder.add_feature("Pin_PE_Long_15mm", "DB-14-FC 长插销 PE（黄铜镀镍，15 mm）", pe_pin, "FrontPins",
                        uniform_color=PALETTE["NICKEL_PIN"], notes="X=0, Z=23.85; 2.0x4.0, length 15.0 from cavity floor Y=11.5 -> tip Y=-3.5, 1.5 chamfer to 1.0x2.3.")
    for idx, (xc, zc) in enumerate(PIN_SHORT_XZ):
        nm = "Pin_L_Short_12mm" if xc < 0 else "Pin_N_Short_12mm"
        lbl = "DB-14-FD 短插销 L（黄铜镀镍，12 mm）" if xc < 0 else "DB-14-FD 短插销 N（黄铜镀镍，12 mm）"
        sp = make_pin_shape(xc, zc, PIN_LEN_SHORT)
        builder.add_feature(nm, lbl, sp, "FrontPins", uniform_color=PALETTE["NICKEL_PIN"],
                            notes=f"X={xc:+.1f}, Z={zc:.2f}; 2.0x4.0, length 12.0 from Y=11.5 -> tip Y=-0.5.")

    # Fuse drawer group parts (all move together with Grp_Fuse_Drawer placement)
    drawer_body = build_drawer_body()
    builder.add_feature("Fuse_Drawer_Body_PA66", "DB-14-FG 保险盖/抽屉体（PA66 黑色，含刻字与方框凹槽）",
                        drawer_body, "FuseDrawer", face_colors=color_drawer_faces(drawer_body),
                        notes="Front 24.50 x 8.60 at Y=-5.0, open-top internal tray for 5x20 fuse; whole group translates along -Y to open.")
    glass, cap_l, cap_r, clip1, clip2 = build_fuse_and_caps_and_clips()
    builder.add_feature("Fuse_Glass_5x20", "5×20 玻璃保险管管身（250V 6.3A）", glass, "FuseDrawer",
                        uniform_color=PALETTE["GLASS_FUSE"], transparency=25, notes="Ø4.9 glass body between caps, axis X at Z=7.12, Y=7.2.")
    builder.add_feature("Fuse_EndCap_Left", "保险管镀镍铜帽（左）", cap_l, "FuseDrawer",
                        uniform_color=PALETTE["TIN_CAP"], notes="Cap Ø5.0, total fuse assembly length 20.0 mm.")
    builder.add_feature("Fuse_EndCap_Right", "保险管镀镍铜帽（右）", cap_r, "FuseDrawer",
                        uniform_color=PALETTE["TIN_CAP"], notes="Cap Ø5.0, total fuse assembly length 20.0 mm.")
    builder.add_feature("Fuse_Clip_Left", "DB-14-FJ 保险夹（磷铜镀锡，左）", clip1, "FuseDrawer",
                        uniform_color=PALETTE["TIN_CLIP"], notes="Spring C-clip around left end cap, radial clearance 0.08 mm.")
    builder.add_feature("Fuse_Clip_Right", "DB-14-FJ 保险夹（磷铜镀锡，右）", clip2, "FuseDrawer",
                        uniform_color=PALETTE["TIN_CLIP"], notes="Spring C-clip around right end cap, radial clearance 0.08 mm.")

    # Rear terminals
    term_specs = [
        ("Rear_Terminal_A_X0_Z26_9", "DB-14-D 端子 A（PE 侧，X=0, Z=26.90）", 0.00, 26.90, 2.2, 21.8, 26.8),
        ("Rear_Terminal_B_X7_Z16_8", "DB-14-D 端子 B（N 侧，X=+7.00, Z=16.80）", 7.00, 16.80, 2.2, 16.9, 21.8),
        ("Rear_Terminal_C_X8_5_Z4_28", "DB-14-D 端子 C（保险丝侧，X=+8.50, Z=4.28）", 8.50, 4.28, 2.2, 4.4, 9.2),
    ]
    for name, label, xc, zc, fhx, fz0, fz1 in term_specs:
        tsh = make_rear_terminal(xc, zc, foot_x_half=fhx, foot_z0=fz0, foot_z1=fz1)
        builder.add_feature(name, label, tsh, "RearTerm", uniform_color=PALETTE["TIN_TERM"],
                            notes=f"L-shaped stamped terminal: 4.80x0.80 blade at (X={xc:.2f}, Z={zc:.2f}), tip Y=25.50 (10.0 past housing rear 15.5), teardrop hole.")

    # Link strap
    strap = extrude_poly_y(STRAP_POLY_XZ, 15.55, 16.35)
    builder.add_feature("Link_Strap_DB14_FP", "DB-14-FP 连接片（黄铜镀锡铜排）", strap, "Strap",
                        uniform_color=PALETTE["TIN_STRAP"], notes="Stepped/chamfered link bar polygon from HCTL rear_int vector (X=-Xv), 0.80 mm thick.")

    # Rivets
    riv_labels = {
        "C4_PE": "铆钉 C4（PE 端子铆点）",
        "C2_N": "铆钉 C2（N 侧端子铆点）",
        "C0_Fuse": "DB-14-FT1 保险管铆钉（左/+X 侧）",
        "C3_StrapTop": "连接片上端铆钉",
        "C1_StrapBot": "DB-14-FT1 保险管铆钉（连接片下端）",
    }
    for tag, xc, zc in RIVETS_XZ:
        rsh, rcols = make_rivet(xc, zc, 16.35)
        builder.add_feature("Rivet_" + tag, riv_labels.get(tag, "铆钉 " + tag), rsh, "Rivets",
                            face_colors=rcols, notes="Single solid rivet head with cross recess; per-face tin silver + brass gold cross color, zero overlapping inserts.")

    # Optional wire harness (hidden by default)
    for name, label, sh, kind, col, trans in build_wire_harness_parts():
        builder.add_feature(name, label, sh, "Wires", uniform_color=col, visible=False, transparency=trans,
                            notes="Optional accessory harness matching user_photo_xh.png right unit; hidden by default so bare socket envelope matches dimension drawing.")

    doc.recompute()
    # Ensure Wires group & leaves hidden in both Visibility properties
    wg = builder.groups["Wires"]
    wg.Visibility = False
    wg.ViewObject.Visibility = False
    for o in wg.Group:
        o.Visibility = False
        o.ViewObject.Visibility = False
    builder.groups["FuseDrawer"].Placement = App.Placement(V(0, 0, 0), App.Rotation())
    doc.recompute()

    validation = run_validation(doc, builder, base_shape)
    print("Validation summary: all_ok=", validation["all_ok"], "checks=", json.dumps(validation["checks"], ensure_ascii=False))
    if validation["interferences"]:
        print("Interferences detail:", json.dumps(validation["interferences"][:30], ensure_ascii=False))
    reopened = save_and_reopen_validate(doc, builder, validation)
    return reopened


def _look_ortho(view, cam_dir_from_obj, up_hint):
    d = V(*cam_dir_from_obj)
    d.normalize()
    u = V(*up_hint)
    u = u - d * u.dot(d)
    u.normalize()
    right = u.cross(d)
    right.normalize()
    up = d.cross(right)
    up.normalize()
    m = App.Matrix()
    m.A11, m.A21, m.A31 = right.x, right.y, right.z
    m.A12, m.A22, m.A32 = up.x, up.y, up.z
    m.A13, m.A23, m.A33 = d.x, d.y, d.z
    rot = App.Rotation(m)
    view.setCameraType("Orthographic")
    view.setCameraOrientation(rot.Q)
    view.fitAll()
    return right, up


def render_previews(doc=None):
    import FreeCADGui as Gui
    from pivy import coin  # noqa: F401 - required for SWIG camera node wrapper
    if doc is None:
        doc = App.getDocument(DOC_NAME) if DOC_NAME in App.listDocuments() else App.openDocument(str(OUT_FCSTD))
    view = Gui.getDocument(doc.Name).activeView()
    PREVIEW_DIR.mkdir(parents=True, exist_ok=True)

    def shoot(fname, d, u, w, h, margin=1.22, extra_shapes=None):
        right, up = _look_ortho(view, d, u)
        view.redraw()
        Gui.updateGui()
        # compute projected extents from visible leaf shapes bboxes (and optional extra)
        shapes = []
        for obj in doc.getObject("ComponentRoot").Group:
            pass
        root = doc.getObject("ComponentRoot")
        for gp in root.Group:
            if not gp.ViewObject.Visibility:
                continue
            for leaf in gp.Group:
                if leaf.ViewObject.Visibility and leaf.Shape.Faces:
                    shapes.append(leaf.Shape)
        if extra_shapes:
            shapes.extend(extra_shapes)
        comp = Part.makeCompound(shapes)
        bb = opt_bb(comp)
        # project bbox center and 8 corners
        corners = []
        for x in (bb.XMin, bb.XMax):
            for y in (bb.YMin, bb.YMax):
                for z in (bb.ZMin, bb.ZMax):
                    corners.append(V(x, y, z))
        # world center offset along view direction is arbitrary; height determined by projected extents
        pr = [c.dot(right) for c in corners]
        pu = [c.dot(up) for c in corners]
        span_r = max(pr) - min(pr)
        span_u = max(pu) - min(pu)
        aspect = float(w) / float(h)
        height_mm = max(span_u, span_r / aspect) * margin
        cam = view.getCameraNode()
        cam.aspectRatio.setValue(float(w) / float(h))
        cam.height.setValue(float(height_mm))
        view.redraw()
        Gui.updateGui()
        view.saveImage(str(PREVIEW_DIR / fname), w, h, "White")

    shoot("front.png", (0, -1, 0), (0, 0, 1), 2000, 2000, margin=1.24)
    shoot("rear.png", (0, 1, 0), (0, 0, 1), 2000, 2000, margin=1.24)
    shoot("side_right.png", (1, 0, 0), (0, 0, 1), 2000, 1400, margin=1.24)
    shoot("bottom_view.png", (0, 0, -1), (0, -1, 0), 2000, 1800, margin=1.24)
    shoot("top_view.png", (0, 0, 1), (0, 1, 0), 2000, 1800, margin=1.24)

    shoot("iso_front_1.png", (-1.15, -1.5, 0.95), (0, 0, 1), 1800, 1350, margin=1.2)
    shoot("iso_front_2.png", (1.2, -1.4, 0.9), (0, 0, 1), 1800, 1350, margin=1.2)
    shoot("iso_rear_photo_angle.png", (0.62, 0.78, -0.40), (0, 0, 1), 1800, 1800, margin=1.18)
    shoot("iso_rear_top.png", (-0.95, 1.35, 1.05), (0, 0, 1), 1800, 1350, margin=1.2)

    # Drawer partially pulled out view (restore placement immediately after)
    drawer = doc.getObject("Grp_Fuse_Drawer")
    orig_drawer_pl = App.Placement(drawer.Placement)
    drawer.Placement = App.Placement(V(0, -16.0, 0), App.Rotation())
    doc.recompute()
    Gui.updateGui()
    shoot("drawer_open_view.png", (0.75, -1.55, 1.35), (0, 0, 1), 1800, 1350, margin=1.2)
    drawer.Placement = orig_drawer_pl
    doc.recompute()
    Gui.updateGui()

    # Optional wire harness shown view (restore hidden afterwards)
    wg = doc.getObject("Grp_Wire_Harness_Optional")
    wire_leaves = list(wg.Group)
    wg.Visibility = True
    wg.ViewObject.Visibility = True
    for o in wire_leaves:
        o.Visibility = True
        o.ViewObject.Visibility = True
    doc.recompute()
    Gui.updateGui()
    shoot("with_wires_view.png", (1.35, 1.45, 0.45), (0, 0, 1), 2000, 1500, margin=1.15)
    for o in wire_leaves:
        o.ViewObject.Visibility = False
        o.Visibility = False
    wg.ViewObject.Visibility = False
    wg.Visibility = False
    doc.recompute()
    Gui.updateGui()

    # Leave GUI view at clean front-left iso with default visibility states
    shoot("iso_front_hero.png", (-1.15, -1.5, 0.95), (0, 0, 1), 1800, 1350, margin=1.2)
    doc.recompute()
    doc.save()
    print("Preview images rendered to", str(PREVIEW_DIR))


MODE = globals().get("IEC14_MODE", "build")
if MODE in ("build", "all"):
    _doc = build_model()
elif MODE == "render":
    _doc = App.getDocument(DOC_NAME) if DOC_NAME in App.listDocuments() else App.openDocument(str(OUT_FCSTD))
else:
    raise ValueError("Unknown IEC14_MODE=" + str(MODE))

if MODE in ("render", "all"):
    render_previews(_doc)
