# -*- coding: utf-8 -*-
"""X570 I AORUS VRM heatsink armor v3: cross-section-polygon lofted multi-facet bodies.

4 disjoint body pieces lofted from convex 4-vertex cross-section polygons derived from one master hexagon per station:
  - Top sloped metallic plate (follows exact C-D top facet polyline at every X station)
  - Inner bevel shoulder + inner MOSFET block (dark gunmetal)
  - Outer Rear-I/O rim strip (dark charcoal)
  - Central lower core under top plate (dark grey)
Plus black slot floor inserts (strictly inside cut slot cavities) and raised AORUS emblem (sockets cut in body).
All neighbor collisions checked against 1090 cached obstacle BREPs; underside pocket cuts where needed.
World coordinates; link placement [0,0,0]. PCB front face Z=43.4; components grow toward -Z.
"""
import json
import math
import time
from pathlib import Path

import FreeCAD as App
import Part

ROOT = Path(r"D:/Develop/Projects/computer cases/ITX200_AORUS_PROJECT")
OUT_PATH = ROOT / "cad/components/verified_parts/VRM_Heatsink_Armor.FCStd"
REPORT_PATH = ROOT / "references/normal_assembly/fix_vrm_armor_report.json"
CACHE_DIR = Path(r"C:/Users/pqcmm/AppData/Local/Temp/vrm_obstacle_cache")
V = App.Vector

SLOPE = -0.3104
Z_AT_164 = 17.10


def z_top(y):
    return Z_AT_164 + SLOPE * (y - 164.0)


# Station tuple: (x, y_in, z_in_bot, z_in_top, y_top_in, z_top_in, y_top_out, z_top_out, y_out, z_out_top, z_out_bot)
# Smooth taper, no neck: inner bevel band y_top_in - y_in stays ~5.6..8 mm wide everywhere.
STATIONS = [
    (28.5, 159.5, 25.0, 22.2, 164.5, z_top(164.5), 191.0, z_top(191.0), 198.0, z_top(191.0) + 0.6, 14.6, 7.2),
    (33.0, 155.8, 30.0, 24.5, 164.0, z_top(164.0), 191.2, z_top(191.2), 198.0, z_top(191.2) + 0.5, 14.8, 7.4),
    (42.0, 155.8, 38.0, 24.5, 164.0, z_top(164.0), 191.2, z_top(191.2), 198.0, z_top(191.2) + 0.5, 14.8, 7.4),
    (120.0, 155.8, 38.0, 24.5, 164.0, z_top(164.0), 191.2, z_top(191.2), 198.0, z_top(191.2) + 0.5, 14.8, 7.2),
    (126.0, 157.2, 35.5, 23.6, 164.6, 16.85, 191.2, z_top(191.2), 198.0, z_top(191.2) + 0.5, 14.8, 4.2),
    (132.0, 160.8, 32.0, 22.0, 167.8, 16.0, 191.0, 9.15, 197.8, 9.75, 14.8, 3.0),
    (144.0, 165.8, 28.0, 20.4, 172.8, 15.0, 190.0, 10.1, 197.5, 10.6, 15.0, 3.0),
    (158.0, 171.5, 25.5, 19.2, 178.5, 14.0, 188.6, 11.0, 197.0, 11.4, 15.0, 3.2),
    (170.0, 176.0, 23.0, 18.0, 183.2, 13.2, 187.0, 11.8, 196.2, 12.2, 15.0, 3.0),
]


def area_signed(pts):
    s = 0.0
    n = len(pts)
    for i in range(n):
        x0, y0 = pts[i]
        x1, y1 = pts[(i + 1) % n]
        s += x0 * y1 - x1 * y0
    return 0.5 * s


def clip_halfplane(pts, y_cut, keep_le=True):
    """Clip 2D polygon (in (y,z)) by y <= y_cut (or y >= y_cut). Sutherland-Hodgman, preserves CCW."""
    out = []
    n = len(pts)
    for i in range(n):
        p0 = pts[i]
        p1 = pts[(i + 1) % n]
        d0 = (y_cut - p0[0]) if keep_le else (p0[0] - y_cut)
        d1 = (y_cut - p1[0]) if keep_le else (p1[0] - y_cut)
        in0 = d0 >= -1e-9
        in1 = d1 >= -1e-9
        if in0:
            out.append(p0)
        if (in0 and not in1) or (not in0 and in1):
            t = d0 / (d0 - d1)
            out.append((p0[0] + t * (p1[0] - p0[0]), p0[1] + t * (p1[1] - p0[1])))
    # remove near-duplicate consecutive vertices
    clean = []
    for p in out:
        if not clean or math.hypot(p[0] - clean[-1][0], p[1] - clean[-1][1]) > 1e-6:
            clean.append(p)
    if len(clean) > 1 and math.hypot(clean[0][0] - clean[-1][0], clean[0][1] - clean[-1][1]) < 1e-6:
        clean.pop()
    return clean


def station_subpolys(par):
    y_in, z_in_bot, z_in_top, y_top_in, z_top_in, y_top_out, z_top_out, y_out, z_out_top, z_out_bot = par[:10]
    t_plate_req = par[10] if len(par) > 10 else 6.0
    hex_pts = [
        (y_in, z_in_bot),
        (y_in, z_in_top),
        (y_top_in, z_top_in),
        (y_top_out, z_top_out),
        (y_out, z_out_top),
        (y_out, z_out_bot),
    ]
    if area_signed(hex_pts) < 0:
        hex_pts = list(reversed(hex_pts))

    y_cut_in = y_top_in - 0.06
    y_cut_out = y_top_out + 0.06
    gap_in_top = 0.04  # extra Y clearance for top/core from inner piece
    ya = y_cut_in + gap_in_top
    yb = y_cut_out - gap_in_top

    # Inner piece: hex clipped Y <= y_cut_in (expected 4 vertices)
    inner_poly = clip_halfplane(hex_pts, y_cut_in, keep_le=True)
    # Outer piece: hex clipped Y >= y_cut_out (expected 4 vertices)
    outer_poly = clip_halfplane(hex_pts, y_cut_out, keep_le=False)
    # Middle strip top line on C->D segment:
    # z along segment C->D at y: linear interpolation between (y_top_in, z_top_in) and (y_top_out, z_top_out)
    t_a = (ya - y_top_in) / (y_top_out - y_top_in)
    t_b = (yb - y_top_in) / (y_top_out - y_top_in)
    z_a = z_top_in + t_a * (z_top_out - z_top_in)
    z_b = z_top_in + t_b * (z_top_out - z_top_in)
    # Underside line F->A evaluated at ya, yb
    # F = (y_out, z_out_bot), A = (y_in, z_in_bot)
    def under_z(y):
        t = (y - y_out) / (y_in - y_out)
        return z_out_bot + t * (z_in_bot - z_out_bot)

    z_ua = under_z(ya)
    z_ub = under_z(yb)
    t_plate = min(t_plate_req, 0.72 * min(z_ua - z_a, z_ub - z_b))

    top_poly = [(ya, z_a), (yb, z_b), (yb, z_b + t_plate), (ya, z_a + t_plate)]
    core_poly = [(ya, z_a + t_plate + 0.05), (yb, z_b + t_plate + 0.05), (yb, z_ub), (ya, z_ua)]

    # Ensure consistent CCW orientation and 4 vertices for top/core
    if area_signed(top_poly) < 0:
        top_poly = list(reversed(top_poly))
    if area_signed(core_poly) < 0:
        core_poly = list(reversed(core_poly))
    return {
        "top": top_poly,
        "inner": inner_poly,
        "outer": outer_poly,
        "core": core_poly,
        "top_ref_line": ((ya, z_a), (yb, z_b)),
        "hex": hex_pts,
    }


def loft_polys_along_x(poly_by_x):
    segs = []
    items = sorted(poly_by_x.items(), key=lambda kv: kv[0])
    for i in range(len(items) - 1):
        x0, p0 = items[i]
        x1, p1 = items[i + 1]
        if len(p0) != len(p1):
            raise RuntimeError("Polygon vertex count mismatch between x=%.1f (%d) and x=%.1f (%d): p0=%s p1=%s" % (x0, len(p0), x1, len(p1), p0, p1))
        w0 = Part.makePolygon([V(x0, y, z) for (y, z) in p0] + [V(x0, p0[0][0], p0[0][1])])
        w1 = Part.makePolygon([V(x1, y, z) for (y, z) in p1] + [V(x1, p1[0][0], p1[0][1])])
        seg = Part.makeLoft([w0, w1], True, True)
        if seg.Volume < 0:
            seg.reverse()
        segs.append(seg)
    fused = segs[0].fuse(segs[1:]).removeSplitter()
    return fused


def build_four_bodies():
    sub_by_station = {st[0]: station_subpolys(st[1:]) for st in STATIONS}
    keys = ["top", "inner", "outer", "core"]
    bodies = {}
    for k in keys:
        poly_by_x = {x: sub_by_station[x][k] for x in sub_by_station}
        b = loft_polys_along_x(poly_by_x)
        if b.isNull() or not b.isValid() or len(b.Solids) != 1:
            # If fuse produced multiple touching solids keep compound, check validity
            if b.isNull() or not b.isValid():
                raise RuntimeError("Invalid body %s" % k)
        bodies[k] = b
    return bodies, sub_by_station


def inset_quad(q, d):
    cx = sum(p[0] for p in q) / 4.0
    cy = sum(p[1] for p in q) / 4.0
    p = list(q)
    if area_signed(p) < 0:
        p = list(reversed(p))
    lines = []
    for i in range(4):
        x0, y0 = p[i]
        x1, y1 = p[(i + 1) % 4]
        dx, dy = x1 - x0, y1 - y0
        ln = math.hypot(dx, dy)
        nx, ny = -dy / ln, dx / ln
        if (cx - x0) * nx + (cy - y0) * ny < 0:
            nx, ny = -nx, -ny
        lines.append((nx, ny, nx * x0 + ny * y0 + d))
    res = []
    for i in range(4):
        a1, b1, c1 = lines[i - 1]
        a2, b2, c2 = lines[i]
        det = a1 * b2 - a2 * b1
        res.append(((c1 * b2 - c2 * b1) / det, (a1 * c2 - a2 * c1) / det))
    return res


def make_loft2(pts_bot_3d, pts_top_3d):
    w1 = Part.makePolygon([V(*p) for p in pts_bot_3d] + [V(*pts_bot_3d[0])])
    w2 = Part.makePolygon([V(*p) for p in pts_top_3d] + [V(*pts_top_3d[0])])
    return Part.makeLoft([w1, w2], True, True)


def normal_of_sloped():
    n = V(0.0, SLOPE, -1.0)
    n.normalize()
    return n


def surface_top_plane_z(sub_by_station, x, y):
    """Exact Z of top surface (line C(x)-D(x) interpolated between bracketing X stations) at (x,y)."""
    xs = [s[0] for s in STATIONS]
    # find bracketing stations
    if x <= xs[0]:
        i0 = i1 = 0
        f = 0.0
    elif x >= xs[-1]:
        i0 = i1 = len(xs) - 1
        f = 0.0
    else:
        for i in range(len(xs) - 1):
            if xs[i] <= x <= xs[i + 1]:
                i0, i1 = i, i + 1
                f = (x - xs[i]) / (xs[i + 1] - xs[i])
                break
    p0 = STATIONS[i0]
    p1 = STATIONS[i1]
    yt0, zt0, yo0, zo0 = p0[4], p0[5], p0[6], p0[7]
    yt1, zt1, yo1, zo1 = p1[4], p1[5], p1[6], p1[7]
    yt = yt0 + f * (yt1 - yt0)
    zt = zt0 + f * (zt1 - zt0)
    yo = yo0 + f * (yo1 - yo0)
    zo = zo0 + f * (zo1 - zo0)
    t = (y - yt) / (yo - yt)
    return zt + t * (zo - zt)


def slot_quads_xy():
    raw = [
        ((52.61, 187.24), (81.14, 163.44), (82.17, 164.68), (53.64, 188.47)),
        ((58.75, 187.17), (87.13, 163.45), (88.13, 164.64), (59.75, 188.36)),
        ((65.50, 186.67), (93.10, 163.44), (94.05, 164.56), (66.44, 187.79)),
        ((71.90, 186.34), (98.89, 163.50), (99.82, 164.60), (72.83, 187.44)),
    ]
    out = []
    for po1, pi1, pi2, po2 in raw:
        ox = 0.5 * (po1[0] + po2[0])
        oy = 0.5 * (po1[1] + po2[1])
        ix = 0.5 * (pi1[0] + pi2[0])
        iy = 0.5 * (pi1[1] + pi2[1])
        dx, dy = ix - ox, iy - oy
        ln = math.hypot(dx, dy)
        ux, uy = dx / ln, dy / ln
        t_y1 = (189.5 - oy) / uy
        t_y2 = (164.45 - oy) / uy
        t_a, t_b = min(t_y1, t_y2), max(t_y1, t_y2)
        pa = (ox + t_a * ux, oy + t_a * uy)
        pb = (ox + t_b * ux, oy + t_b * uy)
        nx, ny = -uy, ux
        hw = 0.72
        quad = [
            (pa[0] + nx * hw, pa[1] + ny * hw),
            (pb[0] + nx * hw, pb[1] + ny * hw),
            (pb[0] - nx * hw, pb[1] - ny * hw),
            (pa[0] - nx * hw, pa[1] - ny * hw),
        ]
        out.append(quad)
    return out


def build_aorus_on_sloped(font_path):
    # Outward normal of sloped plane (SLOPE = -0.3104): plane tangent along +Y is (0,1,SLOPE)
    e3 = V(0.0, SLOPE, -1.0)
    e3.normalize()  # (0,-0.294,-0.956) points up away from PCB
    # Advance direction in world XY tilted slightly: A at (larger X, slightly smaller Y), S at (smaller X, larger Y)
    # angle 10 deg from -X toward -Y
    ang = math.radians(10.0)
    e1 = V(-math.cos(ang), -math.sin(ang), 0.0)
    # project e1 onto sloped plane and normalize
    e1 = e1 - e3 * e1.dot(e3)
    e1.normalize()
    e2 = e3.cross(e1)
    e2.normalize()
    assert e2.y > 0 and abs(e1.cross(e2).dot(e3) - 1.0) < 1e-6
    M = App.Matrix(e1.x, e2.x, e3.x, 0, e1.y, e2.y, e3.y, 0, e1.z, e2.z, e3.z, 0, 0, 0, 0, 1)
    rot = App.Rotation(M)

    target_w = 22.85
    tracking = 0.14
    cap_h = 6.0
    for _ in range(6):
        fsize0 = cap_h / 0.933
        c_ref = Part.makeWireString("H", font_path, fsize0, 0.0)
        f_ref = Part.makeFace(c_ref[0], "Part::FaceMakerBullseye")
        fsize = cap_h / (f_ref.BoundBox.YLength / fsize0)
        widths = []
        char_faces = []
        for ch in "AORUS":
            cl = Part.makeWireString(ch, font_path, fsize, 0.0)
            f = Part.makeFace(cl[0], "Part::FaceMakerBullseye")
            char_faces.append(f)
            widths.append(f.BoundBox.XLength)
        span = sum(widths) + tracking * 4.0
        if abs(span - target_w) / target_w < 0.004:
            break
        cap_h *= target_w / span
    fsize = cap_h / (Part.Face(Part.makeWireString("H", font_path, cap_h / 0.933, 0.0)[0], "Part::FaceMakerBullseye").BoundBox.YLength / (cap_h / 0.933)) if False else fsize
    # rebuild with final cap_h cleanly
    fsize0 = cap_h / 0.933
    f_ref = Part.makeFace(Part.makeWireString("H", font_path, fsize0, 0.0)[0], "Part::FaceMakerBullseye")
    fsize = cap_h / (f_ref.BoundBox.YLength / fsize0)
    char_faces, widths = [], []
    for ch in "AORUS":
        cl = Part.makeWireString(ch, font_path, fsize, 0.0)
        char_faces.append(Part.makeFace(cl[0], "Part::FaceMakerBullseye"))
        widths.append(char_faces[-1].BoundBox.XLength)
    span = sum(widths) + tracking * 4.0
    gap = (target_w - sum(widths)) / 4.0
    cur = 0.0
    anchor = V(43.89, 169.52, z_top(169.52))
    pl = App.Placement(anchor, rot)
    solids = []
    for fc, w in zip(char_faces, widths):
        bb = fc.BoundBox
        fx = fc.copy()
        fx.translate(V(cur - bb.XMin - span * 0.5, -bb.YMin - cap_h * 0.5, 0.0))
        ext = fx.extrude(V(0, 0, 0.44))
        ext.translate(V(0, 0, -0.32))
        ext.Placement = pl.multiply(ext.Placement)
        solids.append(ext)
        cur += w + gap
    return Part.makeCompound(solids)


def build_main_slot_cutters_and_inserts():
    n = normal_of_sloped()
    cutters, inserts = [], []
    for q in slot_quads_xy():
        q_in = inset_quad(q, 0.38)
        top3d = [V(x, y, z_top(y)) + n * 1.4 for (x, y) in q]
        bot3d = [V(x, y, z_top(y)) - n * 3.1 for (x, y) in q_in]
        cutters.append(make_loft2(bot3d, top3d))

        # Insert strictly inside cutter volume; cutter inset varies linearly with normal offset o from (-3.1 -> inset 0.38) to (+1.4 -> inset 0.0)
        # Safe interior: stay 0.14 mm inside wall at both ends.
        def ins_at(o):
            t = (1.4 - o) / 4.5  # 0 at o=+1.4, 1 at o=-3.1
            return 0.38 * t + 0.14

        o_top, o_bot = -0.42, -2.85
        qt = inset_quad(q, ins_at(o_top))
        qb = inset_quad(q, ins_at(o_bot))
        it3d = [V(x, y, z_top(y)) + n * o_top for (x, y) in qt]
        ib3d = [V(x, y, z_top(y)) + n * o_bot for (x, y) in qb]
        inserts.append(make_loft2(ib3d, it3d))
    return cutters, inserts


def clip_segment_to_box_2d(p1, p2, ylo, yhi):
    """Parametric clip of 2D segment (x,y) to y in [ylo, yhi]. Returns clipped (pa, pb) or None."""
    (x1, y1), (x2, y2) = p1, p2
    t0, t1 = 0.0, 1.0
    dy = y2 - y1
    for bound, sign in ((ylo, 1.0), (yhi, -1.0)):
        # require sign*(y - bound) >= 0 -> sign*y1 + t*sign*dy - sign*bound >= 0
        val0 = sign * (y1 - bound)
        rate = sign * dy
        if abs(rate) < 1e-12:
            if val0 < 0:
                return None
        else:
            tc = -val0 / rate
            if rate > 0:
                t0 = max(t0, tc)
            else:
                t1 = min(t1, tc)
    if t1 - t0 <= 0.02:
        return None
    return ((x1 + t0 * (x2 - x1), y1 + t0 * (y2 - y1)), (x1 + t1 * (x2 - x1), y1 + t1 * (y2 - y1)))


def build_fine_groove_cutters(sub_by_station):
    """Fine parallel diagonal wedge grooves on the lower tapered sloped facet + 3 long accent bevel lines."""
    cutters = []
    ux, uy = 0.775, -0.632  # parallel to main 4 slots direction in XY
    nx, ny = -uy, ux
    # Lower facet band from outer ridge D(x) inward along -u: choose outer start points along outer ridge x in [132..166]
    n_g = 19
    for k in range(n_g):
        s = k / (n_g - 1)
        x_out = 132.5 + 33.0 * s
        y_do = None
        for i in range(len(STATIONS) - 1):
            xa, xb = STATIONS[i][0], STATIONS[i + 1][0]
            if xa <= x_out <= xb:
                f = (x_out - xa) / (xb - xa)
                pa, pb = STATIONS[i], STATIONS[i + 1]
                y_do = pa[6] + f * (pb[6] - pa[6])
                break
        # line starts 1.2 mm inside outer ridge along -u and runs L=22 mm along -u
        sx = x_out - 1.0 * ux
        sy = y_do - 1.2
        # direction into the face is (-ux, -uy)? main slot u was (ix-ox, iy-oy) where inner has larger X and smaller Y: dx>0, dy<0 -> u=(0.775,-0.632) points inward!
        # So from outer ridge point go INWARD along +u:
        p1 = (x_out + 1.2 * ux, (y_do - 1.2) + 1.2 * uy)
        p2 = (p1[0] + 24.0 * ux, p1[1] + 24.0 * uy)
        # clip to lower top surface polygon roughly via y bounds: use fine sample & keep sub-segments inside band Y between local yt and yo
        # Simpler: clip parametric t where point's Y is within [y_top_in_at_x + 0.8, y_top_out_at_x - 0.9]
        def inside_band(x, y):
            # find interpolated yt, yo at x
            if x < 130.0 or x > 167.0:
                return False
            for i in range(len(STATIONS) - 1):
                xa, xb = STATIONS[i][0], STATIONS[i + 1][0]
                if xa <= x <= xb:
                    f = (x - xa) / (xb - xa)
                    pa, pb = STATIONS[i], STATIONS[i + 1]
                    yt = pa[4] + f * (pb[4] - pa[4])
                    yo = pa[6] + f * (pb[6] - pa[6])
                    return (yt + 0.8) <= y <= (yo - 0.9)
            return False
        ts = [t / 120.0 for t in range(0, 121)]
        good_t = [t for t in ts if inside_band(p1[0] + t * (p2[0] - p1[0]), p1[1] + t * (p2[1] - p1[1]))]
        if len(good_t) < 8:
            continue
        t0, t1 = min(good_t), max(good_t)
        # trim 0.3mm at ends for clean margin
        ta = (p1[0] + t0 * (p2[0] - p1[0]), p1[1] + t0 * (p2[1] - p1[1]))
        tb = (p1[0] + t1 * (p2[0] - p1[0]), p1[1] + t1 * (p2[1] - p1[1]))
        hw_top, hw_bot = 0.44, 0.19
        q_top = [(ta[0] + nx * hw_top, ta[1] + ny * hw_top), (tb[0] + nx * hw_top, tb[1] + ny * hw_top), (tb[0] - nx * hw_top, tb[1] - ny * hw_top), (ta[0] - nx * hw_top, ta[1] - ny * hw_top)]
        q_bot = [(ta[0] + nx * hw_bot, ta[1] + ny * hw_bot), (tb[0] + nx * hw_bot, tb[1] + ny * hw_bot), (tb[0] - nx * hw_bot, tb[1] - ny * hw_bot), (ta[0] - nx * hw_bot, ta[1] - ny * hw_bot)]
        # Offset along sloped normal n=(0, SLOPE, -1)/|..|: surface Z at point is surface_top_plane_z; convert normal offset to Z offset: dz for unit normal n with n.z<0 -> moving by o along n changes Z by o*n.z
        n = normal_of_sloped()
        # cutter bottom at normal depth -1.15, top at +1.6 above local surface
        b3 = []
        t3 = []
        for (xb_, yb_) in q_bot:
            zs = surface_top_plane_z(sub_by_station, xb_, yb_) + (-1.15) * n.z - 0.0
            # adjust Z for normal offset x/y? normal has n.x=0 so X unchanged, Y shifts by o*n.y: include exact point:
            p_base = V(xb_, yb_, surface_top_plane_z(sub_by_station, xb_, yb_)) + n * (-1.15)
            b3.append(tuple(p_base))
        for (xt_, yt_) in q_top:
            p_top = V(xt_, yt_, surface_top_plane_z(sub_by_station, xt_, yt_)) + n * 1.6
            t3.append(tuple(p_top))
        # make bottom & top Z planar per quad via averaging offsets relative to z_top plane: use local surface slope constant -> compute plane z of quad corners and snap bottom to parallel plane
        mb = sum(p[2] for p in b3) / 4.0
        mt = sum(p[2] for p in t3) / 4.0
        b3 = [(p[0], p[1], mb) for p in b3]
        t3 = [(p[0], p[1], mt) for p in t3]
        cutters.append(make_loft2(b3, t3))

    # 3 crisp geometric accent grooves along outer-left margin of silver sloped face (echo AORUS shard lines)
    for (x1, y1, x2, y2) in [(78.0, 189.6, 113.0, 183.2), (84.0, 189.8, 118.0, 183.8), (91.0, 189.6, 123.0, 184.0)]:
        pa, pb = (x1, y1), (x2, y2)
        dx, dy = x2 - x1, y2 - y1
        ln = math.hypot(dx, dy)
        ux2, uy2 = dx / ln, dy / ln
        nx2, ny2 = -uy2, ux2
        hw = 0.24
        q = [(pa[0] + nx2 * hw, pa[1] + ny2 * hw), (pb[0] + nx2 * hw, pb[1] + ny2 * hw), (pb[0] - nx2 * hw, pb[1] - ny2 * hw), (pa[0] - nx2 * hw, pa[1] - ny2 * hw)]
        zs = [z_top(y) for (x, y) in q]
        b3 = [(x, y, z + 0.55) for (x, y), z in zip(q, zs)]
        t3 = [(x, y, z - 2.5) for (x, y), z in zip(q, zs)]
        cutters.append(make_loft2(b3, t3))
    return cutters


def load_obstacles():
    meta = json.loads((CACHE_DIR / "meta.json").read_text(encoding="utf-8"))
    obs = []
    for m in meta["obstacles"]:
        b = m["bbox"]
        if b[3] < 26.5 or b[0] > 172.5 or b[4] < 154.5 or b[1] > 199.0 or b[5] < 3.5 or b[2] > 41.0:
            continue
        s = Part.Shape()
        s.importBrep(m["brep"])
        obs.append((m["key"], m["label"], b, s))
    return obs


def apply_cuts_and_trim(feats, slot_cutters, fine_cutters, text_comp, obs):
    log = []
    t0 = time.time()
    def prog(tag):
        Path(r"C:/Users/pqcmm/AppData/Local/Temp/vrm_cut_prog.txt").write_text("%s %.2f" % (tag, time.time() - t0), encoding="utf-8")

    # 1. Obstacle clearance cuts on clean lofted bodies first (avoid fragile cuts on already grooved BSpline surfaces)
    stage0 = []
    for nm, lab, sh, col, is_body in feats:
        cur = sh
        tools_hit = []
        for oi, (key, olab, b, osolid) in enumerate(obs):
            bb = cur.BoundBox
            if min(bb.XMax, b[3]) - max(bb.XMin, b[0]) <= 0.0 or min(bb.YMax, b[4]) - max(bb.YMin, b[1]) <= 0.0 or min(bb.ZMax, b[5]) - max(bb.ZMin, b[2]) <= 0.0:
                continue
            com = cur.common(osolid)
            vol = 0.0 if com.isNull() else com.Volume
            if vol > 1e-4:
                prog("obs_hit_%s_oi%d" % (nm, oi))
                tools_hit.append((key, osolid, vol))
        if tools_hit:
            # cut one by one on clean body but log before each
            for key, osolid, vol in tools_hit:
                prog("cutting_%s_%s" % (nm, key))
                log.append({"feat": nm, "obs_key": key, "vol_before_cut": round(vol, 4)})
                cur = cur.cut(osolid)
        vols = [s.Volume for s in cur.Solids]
        vmax = max(vols) if vols else 0.0
        keep_sols = [s for s in cur.Solids if s.Volume >= max(4.0, 0.08 * vmax)]
        if keep_sols:
            cur = Part.makeCompound(keep_sols) if len(keep_sols) > 1 else keep_sols[0]
        # Verify zero overlap after stage0
        for key, olab, b, osolid in obs:
            bb2 = cur.BoundBox
            if min(bb2.XMax, b[3]) - max(bb2.XMin, b[0]) <= 0.0 or min(bb2.YMax, b[4]) - max(bb2.YMin, b[1]) <= 0.0 or min(bb2.ZMax, b[5]) - max(bb2.ZMin, b[2]) <= 0.0:
                continue
            c2 = cur.common(osolid)
            if not c2.isNull() and c2.Volume > 1e-4:
                log.append({"WARNING_stage0_residual": nm, "obs_key": key, "v": round(c2.Volume, 5)})
        stage0.append((nm, lab, cur, col, is_body))
        prog("stage0_done_" + nm)

    # 2. Decorative cuts in small guarded batches with validity & volume sanity checks (never accept negative/inverted results)
    def safe_cut(base, tools):
        if not tools:
            return base
        try:
            cand = base.cut(tools)
            if cand is not None and not cand.isNull() and cand.isValid() and cand.Volume > 0 and len(cand.Solids) >= 1:
                # sanity: removed volume cannot exceed original volume or be absurdly negative
                removed = base.Volume - cand.Volume
                if removed > -1e-3 and removed <= base.Volume + 1e-3:
                    return cand
        except Exception:
            pass
        return None

    stage1 = []
    text_tools = list(text_comp.Solids)
    for nm, lab, sh, col, is_body in stage0:
        cur = sh
        prog("s1_start_" + nm)
        if is_body:
            # 2a. main slots (4 cutters)
            stools = [t for t in slot_cutters if cur.BoundBox.intersect(t.BoundBox)]
            r = safe_cut(cur, stools)
            if r is None:
                for sc in stools:
                    if cur.BoundBox.intersect(sc.BoundBox):
                        r2 = safe_cut(cur, [sc])
                        if r2 is not None:
                            cur = r2
            else:
                cur = r
            # 2b. fine grooves in batches of 3
            ftools = [t for t in fine_cutters if cur.BoundBox.intersect(t.BoundBox)]
            prog("fine_%s_n%d" % (nm, len(ftools)))
            for bi in range(0, len(ftools), 2):
                batch = ftools[bi:bi+2]
                r = safe_cut(cur, batch)
                if r is not None:
                    cur = r
                else:
                    for t in batch:
                        r2 = safe_cut(cur, [t])
                        if r2 is not None:
                            cur = r2
            # 2c. text sockets
            cur = safe_cut(cur, text_tools) or cur
        stage1.append((nm, lab, cur, col, is_body))
        prog("s1_done_" + nm)

    # 3. Final verification against all obstacles
    cross_hits, internal_hits = [], []
    prog("verify_start")
    for nm, lab, sh, col, is_body in stage1:
        if sh.isNull() or not sh.Solids:
            continue
        for key, olab, b, osolid in obs:
            vtot = 0.0
            for sol in sh.Solids:
                sb = sol.BoundBox
                if min(sb.XMax, b[3]) - max(sb.XMin, b[0]) <= 0.001 or min(sb.YMax, b[4]) - max(sb.YMin, b[1]) <= 0.001 or min(sb.ZMax, b[5]) - max(sb.ZMin, b[2]) <= 0.001:
                    continue
                c = sol.common(osolid)
                if not c.isNull():
                    vtot += c.Volume
            if vtot > 1e-4:
                cross_hits.append({"feat": nm, "obs_key": key, "v": round(vtot, 6)})
        prog("verified_" + nm)

    sols = []
    for nm, lab, sh, col, is_body in stage1:
        for si, s in enumerate(sh.Solids):
            sols.append((nm, si, s))
    for i in range(len(sols)):
        for j in range(i + 1, len(sols)):
            na, ia, sa = sols[i]
            nb, jb, sb = sols[j]
            if na == nb:
                continue
            ba, bb = sa.BoundBox, sb.BoundBox
            if min(ba.XMax, bb.XMax) - max(ba.XMin, bb.XMin) <= 0.001 or min(ba.YMax, bb.YMax) - max(ba.YMin, bb.YMin) <= 0.001 or min(ba.ZMax, bb.ZMax) - max(ba.ZMin, bb.ZMin) <= 0.001:
                continue
            c = sa.common(sb)
            v = 0.0 if c.isNull() else c.Volume
            if v > 1e-4:
                internal_hits.append({"a": na, "b": nb, "v": round(v, 6)})

    prog("all_done")
    out = [(nm, lab, sh, col) for (nm, lab, sh, col, _) in stage1 if not sh.isNull() and sh.Solids]
    return out, log, cross_hits, internal_hits


def save_component(feats):
    key = "VRM_Heatsink_Armor"
    if key in App.listDocuments():
        App.closeDocument(key)
    doc = App.newDocument(key)
    doc.Label = "X570 I AORUS 供电散热装甲（多折面斜面 + 装饰斜槽 + AORUS）"
    root = doc.addObject("App::Part", "ComponentRoot")
    root.Label = doc.Label
    root.addProperty("App::PropertyString", "ComponentKey", "Spec")
    root.ComponentKey = key
    for nm, lab, sh, col in feats:
        f = doc.addObject("Part::Feature", nm)
        f.Label = lab
        f.Shape = sh
        f.addProperty("App::PropertyColor", "BaseColor", "Style")
        f.BaseColor = col
        f.Visibility = True
        root.addObject(f)
    doc.recompute()
    App.ParamGet("User parameter:BaseApp/Preferences/Document").SetBool("CreateBackupFiles", False)
    doc.saveAs(str(OUT_PATH))
    App.closeDocument(doc.Name)


def tight_bbox(sh):
    try:
        b = sh.optimalBoundingBox()
        return [round(x, 3) for x in (b.XMin, b.YMin, b.ZMin, b.XMax, b.YMax, b.ZMax)]
    except Exception:
        verts, _ = sh.tessellate(0.2)
        return [round(v, 3) for v in (min(p.x for p in verts), min(p.y for p in verts), min(p.z for p in verts), max(p.x for p in verts), max(p.y for p in verts), max(p.z for p in verts))]


def main():
    t0 = time.time()
    prog = lambda tag: Path(r"C:/Users/pqcmm/AppData/Local/Temp/vrm_prog.txt").write_text("%s %.2f" % (tag, time.time() - t0), encoding="utf-8")
    prog("start")
    bodies, sub_by_station = build_four_bodies()
    prog("bodies")
    font_path = r"C:/Windows/Fonts/arialbi.ttf"
    if not Path(font_path).exists():
        font_path = r"C:/Windows/Fonts/arialbd.ttf"
    text_comp = build_aorus_on_sloped(font_path)
    slot_cutters, slot_inserts = build_main_slot_cutters_and_inserts()
    fine_cutters = build_fine_groove_cutters(sub_by_station)

    feats_in = [
        ("VRM_Top_Sloped_Plate", "VRM 主斜面拉丝银灰阳极氧化顶板（含 4 深斜槽）", bodies["top"], (0.54, 0.56, 0.60), True),
        ("VRM_Inner_Shoulder_Body", "VRM 内侧斜肩与 MOSFET 散热基体（深枪灰）", bodies["inner"], (0.31, 0.325, 0.355), True),
        ("VRM_Outer_Frame_Rim", "VRM 外侧 Rear I/O 暗色窄边框", bodies["outer"], (0.13, 0.135, 0.155), True),
        ("VRM_Lower_Core_Block", "VRM 斜面下方支撑基块", bodies["core"], (0.23, 0.24, 0.27), True),
        ("VRM_Slot_Black_Floor_Inserts", "4 条深斜槽近表层黑槽内衬", Part.makeCompound(slot_inserts), (0.025, 0.025, 0.03), False),
        ("VRM_AORUS_Emblem", "AORUS 银白斜体浮雕字标（斜面上）", text_comp, (0.82, 0.84, 0.88), False),
    ]
    prog("cutters_built")
    obs = load_obstacles()
    prog("obs_loaded")
    feats, trim_log, cross_hits, internal_hits = apply_cuts_and_trim(feats_in, slot_cutters, fine_cutters, text_comp, obs)
    prog("trimmed")
    save_component(feats)
    prog("saved")

    info = [{"name": nm, "solids": len(sh.Solids), "bbox": tight_bbox(sh), "vol": round(sh.Volume, 1), "valid": sh.isValid()} for (nm, lab, sh, col) in feats]
    passed = (not cross_hits) and (not internal_hits) and all(f["valid"] for f in info) and len(feats) == 6
    rep = {
        "passed": passed,
        "seconds": round(time.time() - t0, 1),
        "features": info,
        "neighbor_trims_applied": trim_log,
        "cross_component_overlap_hits_after": cross_hits,
        "internal_overlap_hits": internal_hits,
        "n_fine_groove_cutters": len(fine_cutters),
    }
    REPORT_PATH.write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")


try:
    main()
    Path(r"C:/Users/pqcmm/AppData/Local/Temp/vrm_build_done.json").write_text(json.dumps({"ok": True}), encoding="utf-8")
except Exception:
    import traceback
    tb = traceback.format_exc()
    REPORT_PATH.write_text(json.dumps({"passed": False, "error": tb}, ensure_ascii=True, indent=2), encoding="utf-8")
    Path(r"C:/Users/pqcmm/AppData/Local/Temp/vrm_build_done.json").write_text(json.dumps({"ok": False, "err": tb}), encoding="utf-8")
