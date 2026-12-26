# -*- coding: utf-8 -*-
import sys
sys.dont_write_bytecode = True

import math
import FreeCAD as App
import Part

PARAMS = {
    # SOURCES.md Section 1 contract (highest priority)
    "pcb_len": 133.35,
    "pcb_h": 31.25,
    "pcb_t": 1.35,
    "pitch": 0.85,
    "pad_w": 0.60,
    "pad_t": 0.035,
    "pad_len": 4.0,
    # X_pin(i) = 31.675 + 0.85*i for i in [0..76] union [83..149] -> 77 left + 67 right = 144 per face
    "pin_indices_left": list(range(0, 77)),
    "pin_indices_right": list(range(83, 150)),
    "pin_x0_world": 31.675,
    # Key notch per SOURCES.md: world X [99.825, 101.325] (center 100.575, width 1.50), floor Z = 34.50 (depth 4.0 mm)
    "notch_cx_world": 100.575,
    "notch_w": 1.50,
    "notch_depth": 4.0,
    # MO-309 side latch notches (Micron vector): h 8.00..11.00 and 14.60..17.60 above insertion edge, depth 2.20, R0.75
    "side_notch_depth": 2.20,
    "side_notch_h_ranges": [(8.00, 11.00), (14.60, 17.60)],
    "side_notch_r": 0.75,
    "far_chamfer": 1.25,
    "near_chamfer": 0.45,
    # Two small PTH holes per SOURCES.md 2.1 (Ø1.2~1.5 mm, center 1.7~2.1 mm from board end), clear of pads
    "hole_d": 1.40,
    "hole_x_from_end": 2.00,
    "hole_z_local": -5.40,
    # DRAM chips
    "chip_w": 10.5,
    "chip_h": 13.0,
    "chip_t": 0.95,
    "chip_z_c_local": -21.5,
    "chip_xs_local": [-51.0, -38.5, -26.0, -13.5, 13.5, 26.0, 38.5, 51.0],
    # Heatsink envelope per SOURCES.md: world Z in [4.50, 30.70] -> local z in [-34.00, -7.80] (insertion edge Z=38.5)
    "hs_len": 129.55,
    "hs_z_bot_local": -34.00,
    "hs_z_top_local": -7.80,
    "hs_y_inner": 1.68,
    "hs_y_outer": 3.15,
    "color_pcb": (0.09, 0.13, 0.10),
    "color_gold": (0.88, 0.68, 0.18),
    "color_chip": (0.12, 0.13, 0.15),
    "color_smd": (0.50, 0.48, 0.42),
    "color_hs": (0.11, 0.11, 0.12),
    "color_accent": (0.23, 0.23, 0.26),
    "color_text": (0.62, 0.63, 0.67),
    "font_bold": r"C:/Windows/Fonts/arialbd.ttf",
    "font_italic": r"C:/Windows/Fonts/arialbi.ttf",
}

OFF_HM_BOT = 5.27
OFF_HM_TOP = 34.0

LAST_BUILD_META = {}


def u2x(xm, P=PARAMS):
    # measured xm is mm from PCB left (0..133.35); stick local X origin at PCB center -> X_local = xm - 66.675
    return xm - 0.5 * P["pcb_len"]


def h2z(hm, P=PARAMS):
    return P["hs_z_bot_local"] + (hm - OFF_HM_BOT) * ((P["hs_z_top_local"] - P["hs_z_bot_local"]) / (OFF_HM_TOP - OFF_HM_BOT))


def gold_finger_x_local_list(P=PARAMS):
    idx = P["pin_indices_left"] + P["pin_indices_right"]
    return [P["pin_x0_world"] + P["pitch"] * i - 95.0 for i in idx]


def build_pcb_shape(P=PARAMS):
    L = P["pcb_len"]
    H = P["pcb_h"]
    t = P["pcb_t"]
    hl = L * 0.5
    y0 = -t * 0.5

    def V3(x, z):
        return App.Vector(x, y0, z)

    edges = []
    cur = [-hl + P["near_chamfer"], 0.0]
    start_pt = list(cur)

    def line_to(x, z):
        nonlocal cur
        if math.hypot(x - cur[0], z - cur[1]) > 1e-9:
            edges.append(Part.makeLine(V3(cur[0], cur[1]), V3(x, z)))
        cur = [x, z]

    def arc_center_to(cx, cz, xe, ze):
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
    nz_floor = -P["notch_depth"]

    # Flat-bottom rectangular key notch cut through full PCB thickness (SOURCES.md 1.2)
    line_to(nc_xl, 0.0)
    line_to(nc_xl, nz_floor)
    line_to(nc_xr, nz_floor)
    line_to(nc_xr, 0.0)
    line_to(hl - P["near_chamfer"], 0.0)
    line_to(hl, -P["near_chamfer"])

    d_in = P["side_notch_depth"]
    rr = P["side_notch_r"]
    x_ledge = hl - (d_in - rr)
    x_wall = hl - d_in

    for (h_lo, h_hi) in P["side_notch_h_ranges"]:
        z_top = -h_lo
        z_bot = -h_hi
        line_to(hl, z_top)
        line_to(x_ledge, z_top)
        arc_center_to(x_ledge, z_top - rr, x_wall, z_top - rr)
        line_to(x_wall, z_bot + rr)
        arc_center_to(x_ledge, z_bot + rr, x_ledge, z_bot)
        line_to(hl, z_bot)
    line_to(hl, -(H - P["far_chamfer"]))
    line_to(hl - P["far_chamfer"], -H)
    line_to(-hl + P["far_chamfer"], -H)
    line_to(-hl, -(H - P["far_chamfer"]))

    xl_ledge = -x_ledge
    xl_wall = -x_wall
    for (h_lo, h_hi) in reversed(P["side_notch_h_ranges"]):
        z_bot = -h_hi
        z_top = -h_lo
        line_to(-hl, z_bot)
        line_to(xl_ledge, z_bot)
        arc_center_to(xl_ledge, z_bot + rr, xl_wall, z_bot + rr)
        line_to(xl_wall, z_top - rr)
        arc_center_to(xl_ledge, z_top - rr, xl_ledge, z_top)
        line_to(-hl, z_top)
    line_to(-hl, -P["near_chamfer"])
    line_to(*start_pt)

    face = Part.Face(Part.Wire(edges))
    pcb = face.extrude(App.Vector(0.0, t, 0.0))

    hr = P["hole_d"] * 0.5
    hx = hl - P["hole_x_from_end"]
    hz = P["hole_z_local"]
    for sx in (-1.0, 1.0):
        cyl = Part.makeCylinder(hr, t + 0.4, App.Vector(sx * hx, -t * 0.5 - 0.2, hz), App.Vector(0, 1, 0))
        pcb = pcb.cut(cyl)
    return pcb


def build_gold_fingers_shape(P=PARAMS):
    t = P["pcb_t"]
    pt = P["pad_t"]
    pw = P["pad_w"]
    plen = P["pad_len"]
    xs = gold_finger_x_local_list(P)
    solids = []
    for xc in xs:
        solids.append(Part.makeBox(pw, pt, plen, App.Vector(xc - pw * 0.5, -t * 0.5 - pt, -plen)))
        solids.append(Part.makeBox(pw, pt, plen, App.Vector(xc - pw * 0.5, t * 0.5, -plen)))
    return Part.makeCompound(solids)


def build_dram_shape(P=PARAMS):
    t = P["pcb_t"]
    cw, ch, ct = P["chip_w"], P["chip_h"], P["chip_t"]
    zc = P["chip_z_c_local"]
    solids = []
    for xc in P["chip_xs_local"]:
        for sy in (-1.0, 1.0):
            yb = t * 0.5 if sy > 0 else -t * 0.5 - ct
            solids.append(Part.makeBox(cw, ct, ch, App.Vector(xc - cw * 0.5, yb, zc - ch * 0.5)))
    return Part.makeCompound(solids)


def build_smd_shape(P=PARAMS):
    t = P["pcb_t"]
    solids = []
    for side_y in (-1.0, 1.0):
        for k in range(25):
            x = -57.0 + k * 4.7
            w, h, d = 1.3, 0.62, 0.32
            yb = t * 0.5 if side_y > 0 else -t * 0.5 - d
            solids.append(Part.makeBox(w, d, h, App.Vector(x - w * 0.5, yb, -32.3 - h * 0.5)))
        ew, et, eh = 4.6, 0.80, 4.2
        yb = t * 0.5 if side_y > 0 else -t * 0.5 - et
        solids.append(Part.makeBox(ew, et, eh, App.Vector(-0.5 - ew * 0.5, yb, -21.5 - eh * 0.5)))
    return Part.makeCompound(solids)


def prism_xz(points_xz, y_start, y_len):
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
    # Homothetic planar-faced frustum: top polygon is pure homothety of bottom polygon in XZ plus centroid translation,
    # so all corresponding edges are strictly parallel and every side quad is exactly coplanar (Part.Plane faces -> tight BoundBox).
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
    try:
        rs = sol.removeSplitter()
        if rs is not None and rs.isValid() and len(rs.Solids) == 1 and abs(rs.Volume - sol.Volume) < 1e-3:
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


def band_x(xt, xb, zt, zb, wx):
    return [(xt - wx * 0.5, zt), (xt + wx * 0.5, zt), (xb + wx * 0.5, zb), (xb - wx * 0.5, zb)]


def make_text_solids(text, font_path, cap_h, cx, cz, target_w=None, tracking=0.0, shear=0.0, y_base_abs=3.13, thickness=0.11, side=-1):
    # Native font curves via makeWireString at exact font_size (no GTransform, no fuse -> analytic faces & fast booleans)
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
                raise RuntimeError(f"Invalid char face for {ch} in {text}")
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
            raise RuntimeError(f"Invalid extruded text solid for {text}")
        solids.append(s)
    return solids


def build_heatsink_outline_points(P=PARAMS):
    xL = -P["hs_len"] * 0.5
    xR = P["hs_len"] * 0.5
    zb = P["hs_z_bot_local"]
    zt = P["hs_z_top_local"]
    # Measured top profile from fury_beast_heatsink_measured_params.json (xm in mm from PCB left, hm above insertion edge)
    top_xm_hm = [
        (131.45, 31.98),
        (128.6, 31.98),
        (127.3, 33.85),
        (126.5, 34.0),
        (111.3, 34.0),
        (110.5, 33.8),
        (61.0, 32.2),
        (38.5, 31.98),
        (36.2, 31.98),
        (35.4, 34.0),
        (4.5, 34.0),
        (3.7, 31.98),
        (1.90, 31.98),
    ]
    top_pts = [(u2x(xm, P), h2z(hm, P)) for (xm, hm) in top_xm_hm]
    # top_pts goes right -> left; prepend bottom edge and append down left edge
    return [(xL + 0.55, zb), (xR - 0.55, zb), (xR, zb + 0.55)] + top_pts + [(xL, zb + 0.55)]


def build_stick_features(P=PARAMS):
    t = P["pcb_t"]
    hs_in = P["hs_y_inner"]
    hs_out = P["hs_y_outer"]

    pcb_sh = build_pcb_shape(P)
    gf_sh = build_gold_fingers_shape(P)
    dram_sh = build_dram_shape(P)
    smd_sh = build_smd_shape(P)

    groove_quads = []

    # 6 short slanted slots below BEAST (measured centers & pitch ~4.7 mm, 45 deg '\')
    zc_short = h2z(13.90)
    ux, uz = 1.0 / math.sqrt(2.0), -1.0 / math.sqrt(2.0)
    nx, nz = -uz, ux
    hl_s, hw_s = 1.90, 0.52
    for xm_c in [97.05, 101.73, 106.42, 111.09, 115.80, 120.55]:
        xc = u2x(xm_c)
        q = [
            (xc - hl_s * ux - hw_s * nx, zc_short - hl_s * uz - hw_s * nz),
            (xc + hl_s * ux - hw_s * nx, zc_short + hl_s * uz - hw_s * nz),
            (xc + hl_s * ux + hw_s * nx, zc_short + hl_s * uz + hw_s * nz),
            (xc - hl_s * ux + hw_s * nx, zc_short - hl_s * uz + hw_s * nz),
        ]
        groove_quads.append(q)

    # Horizontal separator groove above the 3 bottom parallelograms (measured hm=10.39)
    z_sep = h2z(10.39)
    groove_quads.append([(26.5, z_sep + 0.20), (64.0, z_sep + 0.20), (64.0, z_sep - 0.20), (26.5, z_sep - 0.20)])

    # 3 bottom-right slanted parallelogram grooves (measured corners mapped, kept 0.7 mm above bottom edge)
    zt_b = h2z(8.81)
    zb_b = P["hs_z_bot_local"] + 0.70
    for tl_x, tr_x, dx_sl in [(97.18, 103.53, 3.47), (108.15, 114.51, 3.47), (119.05, 125.55, 3.47)]:
        # scale slant slightly to groove height so ends align inside band
        dz_h = zt_b - zb_b
        dx_s = dx_sl * (dz_h / (8.81 - 5.34))
        x0 = u2x(tl_x)
        x1 = u2x(tr_x)
        groove_quads.append([(x0, zt_b), (x1, zt_b), (x1 + dx_s, zb_b), (x0 + dx_s, zb_b)])

    # Central chevron ridge + parallel grooves + dark recessed parallelogram facet
    ridge_quad = band_x(-1.5, 21.5, -10.4, -28.4, 3.4)
    groove_quads.append(band_x(2.6, 25.6, -10.4, -28.4, 0.90))
    groove_quads.append(band_x(4.7, 27.7, -10.7, -28.4, 0.80))
    groove_quads.append(band_x(6.8, 29.8, -11.0, -28.4, 0.80))
    facet_quad = [(-13.2, -12.8), (-5.2, -12.8), (5.8, -21.4), (-2.2, -21.4)]
    groove_quads.append(facet_quad)

    # Left-edge zigzag grooves (below fin slots, left of FURY)
    zig = [(-61.4, -13.4), (-57.8, -15.5), (-61.4, -17.6), (-57.8, -19.7), (-61.4, -21.8), (-57.8, -23.9), (-61.4, -26.0)]
    for i in range(len(zig) - 1):
        groove_quads.append(quad_along_segment(zig[i], zig[i + 1], 0.0, 0.30))
    zig2 = [(-63.0, -12.8), (-60.2, -14.6), (-63.0, -16.4)]
    for i in range(len(zig2) - 1):
        groove_quads.append(quad_along_segment(zig2[i], zig2[i + 1], 0.0, 0.28))

    # Top gentle slope bevel accent grooves (left and right of small top FURY text)
    s_a = (u2x(63.0), h2z(31.55))
    s_b = (u2x(109.0), h2z(33.0))
    for t0, t1 in ((0.02, 0.36), (0.70, 0.98)):
        p1 = (s_a[0] + (s_b[0] - s_a[0]) * t0, s_a[1] + (s_b[1] - s_a[1]) * t0)
        p2 = (s_a[0] + (s_b[0] - s_a[0]) * t1, s_a[1] + (s_b[1] - s_a[1]) * t1)
        # shift slightly downward in z away from top edge
        p1 = (p1[0], p1[1] - 0.55)
        p2 = (p2[0], p2[1] - 0.55)
        groove_quads.append(quad_along_segment(p1, p2, 0.0, 0.26))

    # 5 top-left slanted beveled through-fin slots at measured centers, pitch ~6.17, slant dx/dz from measured -0.717
    fin_slot_quads = []
    z_top_c = P["hs_z_top_local"] + 0.55
    z_bot_c = h2z(28.8)
    z_mid = 0.5 * (P["hs_z_top_local"] + z_bot_c)
    slope_dx_dz = -0.717  # dx/dh with h upward => going down (dz<0), x increases by 0.717*|dz|
    for xm_c in [11.97, 18.14, 24.31, 30.48, 36.65]:
        xc_mid = u2x(xm_c)
        # center x at arbitrary z: xc(z) = xc_mid + 0.717*(z_mid - z)
        xc_t = xc_mid + 0.717 * (z_mid - z_top_c)
        xc_b = xc_mid + 0.717 * (z_mid - z_bot_c)
        w_sl = 2.05
        q = band_x(xc_t, xc_b, z_top_c, z_bot_c, w_sl)
        fin_slot_quads.append(q)

    # Raised DDR4 boss polygon (measured/official outline mapped)
    boss_official = [(110.8, 32.4), (111.8, 33.9), (127.0, 33.9), (129.5, 31.9), (128.0, 28.0), (116.2, 28.0), (113.4, 30.7)]
    boss_pts = [(u2x(a, P), h2z(b, P)) for (a, b) in boss_official]

    hs_out_pts = build_heatsink_outline_points(P)
    plates = {}
    for side in (-1, 1):
        y_start = hs_in if side > 0 else -hs_out
        plate = prism_xz(hs_out_pts, y_start, hs_out - hs_in)
        cutters = []
        for q in fin_slot_quads:
            q_in = inset_convex_poly(q, 0.50)
            if side > 0:
                cutters.append(loft_frustum_xz(q_in, hs_in - 0.2, q, hs_out + 0.2))
            else:
                cutters.append(loft_frustum_xz(q, -hs_out - 0.2, q_in, -hs_in + 0.2))
        for q in groove_quads:
            q_bot = inset_convex_poly(q, 0.22)
            if side > 0:
                cutters.append(loft_frustum_xz(q_bot, hs_out - 0.30, q, hs_out + 0.08))
            else:
                cutters.append(loft_frustum_xz(q, -hs_out - 0.08, q_bot, -hs_out + 0.30))
        plate_cut = plate.cut(cutters)
        if plate_cut.isNull() or not plate_cut.isValid() or len(plate_cut.Solids) != 1:
            plate_cut = plate
            for c in cutters:
                try:
                    cand = plate_cut.cut(c)
                    if cand.isValid() and len(cand.Solids) == 1 and not cand.isNull():
                        plate_cut = cand
                except Exception:
                    pass
        if not plate_cut.isValid() or len(plate_cut.Solids) != 1:
            raise RuntimeError(f"Heatsink plate invalid/multi-solid for side {side}: nsolids={len(plate_cut.Solids)}")
        plates[side] = plate_cut

    # Raised DDR4 bosses with beveled sides: |Y| from hs_out-0.02=3.13 to 3.55 (0.40 mm proud of 3.15)
    boss_outer_y = hs_out + 0.40
    boss_top_pts = inset_convex_poly(boss_pts, 0.40)
    boss_solids = []
    for side in (-1, 1):
        if side > 0:
            boss_solids.append(loft_frustum_xz(boss_pts, hs_out - 0.02, boss_top_pts, boss_outer_y))
        else:
            boss_solids.append(loft_frustum_xz(boss_pts, -hs_out + 0.02, boss_top_pts, -boss_outer_y))

    # Raised chevron accent bars (beveled, top at |Y| = 3.42 < boss 3.55)
    accent_solids = []
    outline_prism = {}
    for side in (-1, 1):
        y_start = (hs_in - 0.2) if side > 0 else -(hs_out + 1.2)
        outline_prism[side] = prism_xz(hs_out_pts, y_start, (hs_out - hs_in) + 2.4)
        for q in (ridge_quad, band_x(-6.2, 16.8, -11.6, -24.6, 1.35)):
            q_top = inset_convex_poly(q, 0.22)
            if side > 0:
                raw_s = loft_frustum_xz(q, hs_out - 0.02, q_top, hs_out + 0.29)
            else:
                raw_s = loft_frustum_xz(q, -hs_out + 0.02, q_top, -hs_out - 0.29)
            clipped = raw_s.common(outline_prism[side])
            if clipped is not None and not clipped.isNull() and clipped.Volume > 1e-6:
                accent_solids.extend(list(clipped.Solids))

    text_y_base = hs_out - 0.02  # 3.13
    text_th = 0.11               # proud to 3.24

    ks = []
    for side in (-1, 1):
        ks.extend(make_text_solids("KINGSTON", P["font_bold"], 1.85, u2x(26.135), h2z(23.895), target_w=19.5, tracking=0.5, shear=0.0, y_base_abs=text_y_base, thickness=text_th, side=side))

    fury = []
    stripe_ux, stripe_uz = 0.50, 0.8660254
    stripe_nx, stripe_nz = -stripe_uz, stripe_ux
    fury_cx, fury_cz = u2x(34.87), h2z(16.965)
    for side in (-1, 1):
        big_fury = make_text_solids("FURY", P["font_italic"], 8.4, fury_cx, fury_cz, target_w=35.5, shear=0.14, y_base_abs=text_y_base, thickness=text_th, side=side)
        y_lo, y_hi = (-3.8, -2.9) if side < 0 else (2.9, 3.8)
        stripe_solids = []
        pitch_s = 0.62
        w_s = 0.30
        half_len = 9.5
        for k in range(-42, 43):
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
            st_prism = prism_xz(q_st, y_lo, y_hi - y_lo)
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
        fury.extend(make_text_solids("TM", P["font_bold"], 1.15, -11.6, h2z(11.8), target_w=2.3, shear=0.0, y_base_abs=text_y_base, thickness=text_th, side=side))
        fury.extend(make_text_solids("FURY", P["font_italic"], 1.35, 19.51, -9.90, target_w=None, tracking=0.22, shear=0.0, y_base_abs=text_y_base, thickness=text_th, side=side))

    beast = []
    for side in (-1, 1):
        beast.extend(make_text_solids("BEAST", P["font_italic"], 3.2, u2x(106.275), h2z(20.14), target_w=None, tracking=0.28, shear=0.0, y_base_abs=text_y_base, thickness=text_th, side=side))

    # DDR4 on boss face: boss outer |Y| = 3.55 -> base 3.53, thickness 0.09 -> top |Y| = 3.62 (total 7.24 mm)
    ddr = []
    boss_text_base = boss_outer_y - 0.02
    for side in (-1, 1):
        ddr.extend(make_text_solids("DDR4", P["font_bold"], 2.2, 54.8, -10.2, target_w=None, tracking=0.30, shear=0.0, y_base_abs=boss_text_base, thickness=0.09, side=side))

    all_text_s = ks + fury + beast + ddr
    text_groove_hits = []
    for ti, s in enumerate(all_text_s):
        sb = s.BoundBox
        for gi, q in enumerate(groove_quads + fin_slot_quads):
            c = s.common(prism_xz(q, sb.YMin - 0.2, sb.YLength + 0.4))
            v = 0.0 if (c is None or c.isNull()) else c.Volume
            if v > 1e-4:
                text_groove_hits.append({"text_idx": ti, "groove_idx": gi, "vol": round(v, 5)})

    accent_comp = Part.makeCompound(accent_solids)
    text_accent_overlap = 0.0
    for s in all_text_s:
        c = s.common(accent_comp)
        if c and not c.isNull() and c.Solids:
            text_accent_overlap += sum(x.Volume for x in c.Solids)

    LAST_BUILD_META.clear()
    LAST_BUILD_META.update({
        "text_groove_hits": text_groove_hits,
        "text_groove_hit_count": len(text_groove_hits),
        "text_accent_overlap_vol": round(text_accent_overlap, 5),
        "boss_top_pts": boss_top_pts,
    })

    features = [
        {"name": "PCB", "label": "DDR4 裸 PCB（133.35×31.25×1.35 mm，MO-309 卡口/倒角/标准防呆缺口/圆孔）", "shape": pcb_sh, "color": P["color_pcb"]},
        {"name": "GoldFingers_288", "label": "DDR4 288 金手指（正面 144 + 背面 144，pitch 0.85 mm，宽 0.60 mm）", "shape": gf_sh, "color": P["color_gold"]},
        {"name": "DRAM_Chips_16", "label": "DDR4 DRAM 颗粒芯片组（双面各 8 颗）", "shape": dram_sh, "color": P["color_chip"]},
        {"name": "SMD_Components", "label": "SPD EEPROM 与贴片电容电阻组", "shape": smd_sh, "color": P["color_smd"]},
        {"name": "Heatsink_Front", "label": "前铝合金黑色散热马甲（斜齿鳍槽/斜凹槽/对角棱纹）", "shape": plates[-1], "color": P["color_hs"]},
        {"name": "Heatsink_Back", "label": "后铝合金黑色散热马甲（斜齿鳍槽/斜凹槽/对角棱纹）", "shape": plates[1], "color": P["color_hs"]},
        {"name": "Raised_Boss_DDR4", "label": "右上 DDR4 斜角倒边凸框块（前后双面）", "shape": Part.makeCompound(boss_solids), "color": P["color_hs"]},
        {"name": "Accent_Bevel_Strips", "label": "中部人字形对角凸起棱线条", "shape": Part.makeCompound(accent_solids), "color": P["color_accent"]},
        {"name": "Text_Kingston", "label": "KINGSTON 银灰浮雕字标", "shape": Part.makeCompound(ks), "color": P["color_text"]},
        {"name": "Text_FURY", "label": "FURY 斜纹斜体主标志 + ™ + 顶部斜面小 FURY 字标", "shape": Part.makeCompound(fury), "color": P["color_text"]},
        {"name": "Text_BEAST", "label": "BEAST 大号斜体银灰字标", "shape": Part.makeCompound(beast), "color": P["color_text"]},
        {"name": "Text_DDR4", "label": "DDR4 凸框内银灰浮雕字标", "shape": Part.makeCompound(ddr), "color": P["color_text"]},
    ]
    return features
