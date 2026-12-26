# -*- coding: utf-8 -*-
"""Kingston FURY Beast DDR4 v5 — precision rebuild from official pixel calibration + MO-309.

Local stick coordinate system:
  x in [-66.675, +66.675] along PCB length; PCB thickness in Y centered at y=0;
  z = 0 at gold-finger insertion arc vertex (lowest point of curved edge); far ridge at z = -34.0.
Mapping from official front photo (xm mm from photo left edge, h mm above gold-finger tips):
  x = 66.675 - xm,  z = -h.
This maps official notch center xm=61.10 -> local x=+5.565, matching kit offset X=95.0 so notch world center = 100.575 (key P035).
Both -Y face and +Y face carry non-mirrored branding positioned via (xm,h); -Y face viewed from (0,-1,0) with up (0,0,-1)
reproduces official front photo directly.

Standalone stick: exact official silhouette (34.0 mm height, end tabs bottom h=3.05, middle bottom h=4.50).
Installed kit: two sticks translated to (95.0, 44.3, 38.5) and (95.0, 52.9, 38.5), with near bridge raised to local
z=-7.80 (world Z=30.70 < slot metal guard Z=30.85) so thick sleeve stays out of narrow 2.6 mm DIMM cavity.
"""
import json
import math
import time
from pathlib import Path

import FreeCAD as App
import Part

ROOT = Path(r"D:/Develop/Projects/computer cases/ITX200_AORUS_PROJECT")
STANDALONE_PATH = ROOT / "cad/components/Kingston_FURY_Beast_DDR4.FCStd"
KIT_PATH = ROOT / "cad/components/verified_parts/Memory_DDR4_Kit.FCStd"
REPORT_PATH = ROOT / "references/normal_assembly/fix_memory_fury_v5_report.json"
DONE_PATH = Path(r"C:/Users/pqcmm/AppData/Local/Temp/fury_v5_done.json")

V = App.Vector

BASE = dict(
    pcb_len=133.35, pcb_h=29.30, pcb_t=1.35,
    arc_sagitta=0.50,
    gold_top_z=-2.60, pad_t=0.035, pad_w=0.60, pitch=0.85, pin_x0_world=31.675, kit_off_x=95.0,
    pin_indices=list(range(0, 77)) + list(range(83, 150)),
    notch_cx_local=5.575, notch_half_w=0.85, notch_arch_c_z=-3.55, notch_r=0.80,  # arch apex at -4.35 -> world Z 34.15 (clears key Z 34.65)
    side_notch_depth=2.0, side_notch_r=0.45,
    side_notch_z_ranges=[(-10.45, -7.65), (-17.02, -14.22)],  # (z_bot_more_neg, z_top_less_neg)
    hole_d=1.36, hole_x_abs=64.625, hole_z=-2.05,
    hs_len=131.6, hs_y_inner=1.68, hs_y_outer=3.22,
    cap_t=1.75, bridge_t=1.8,
    fin_h_floor=30.05,
    fin_slot_xm_centers=[6.1, 12.2, 18.3, 24.4, 30.5],
    fin_slot_h_ref=31.7, fin_slot_slope=-0.68,  # xm(h) = xm_c + slope*(h - h_ref) -> at larger h, smaller xm (top leans left)
    color_pcb=(0.06, 0.11, 0.085),
    color_gold=(0.88, 0.70, 0.22),
    color_chip=(0.11, 0.12, 0.14),
    color_smd=(0.55, 0.50, 0.42),
    color_hs=(0.085, 0.085, 0.098),
    color_boss=(0.175, 0.175, 0.20),
    color_accent=(0.24, 0.24, 0.28),
    color_text=(0.68, 0.69, 0.72),
    color_fury=(0.74, 0.75, 0.78),
    color_dark=(0.025, 0.025, 0.03),
    font_bold=r"C:/Windows/Fonts/arialbd.ttf",
    font_italic=r"C:/Windows/Fonts/arialbi.ttf",
)

# Official far-ridge contour in (xm mm from photo-left, h mm above gold tips) — ascending xm
TOP_CONTOUR_XM_H = [
    (0.85, 31.95), (3.70, 31.95), (4.50, 34.00), (35.40, 34.00),
    (37.20, 32.20), (38.00, 31.35), (39.00, 32.10), (55.00, 32.10),
    (110.50, 33.88), (111.50, 33.90), (112.30, 34.00), (126.60, 34.00),
    (128.40, 32.05), (132.50, 31.95),
]


def xm2x(xm, P=BASE):
    return 0.5 * P["pcb_len"] - xm


def arc_circle(P=BASE):
    hl = P["pcb_len"] * 0.5
    s = P["arc_sagitta"]
    zc = -(hl * hl + s * s) / (2.0 * s)
    R = -zc
    return zc, R


def z_arc(x, P=BASE):
    zc, R = arc_circle(P)
    return zc + math.sqrt(max(0.0, R * R - x * x))


def area_signed(pts):
    s = 0.0
    for i in range(len(pts)):
        x0, y0 = pts[i]
        x1, y1 = pts[(i + 1) % len(pts)]
        s += x0 * y1 - x1 * y0
    return 0.5 * s


def inset_convex_poly(pts, d):
    p = list(pts)
    if area_signed(p) < 0:
        p = list(reversed(p))
    n = len(p)
    cx = sum(x for x, _ in p) / n
    cz = sum(y for _, y in p) / n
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
        out.append(((c1 * n2z - c2 * n1z) / det if abs(det) > 1e-12 else p[i][0], (n1x * c2 - n2x * c1) / det if abs(det) > 1e-12 else p[i][1]))
    return out


def quad_along_2d(p1, p2, half_w):
    (x1, z1), (x2, z2) = p1, p2
    dx, dz = x2 - x1, z2 - z1
    ln = math.hypot(dx, dz)
    nx, nz = -dz / ln, dx / ln
    return [
        (x1 + nx * half_w, z1 + nz * half_w),
        (x2 + nx * half_w, z2 + nz * half_w),
        (x2 - nx * half_w, z2 - nz * half_w),
        (x1 - nx * half_w, z1 - nz * half_w),
    ]


def prism_xz(quad_or_poly_xz, y0, y_len):
    vs = [V(x, y0, z) for (x, z) in quad_or_poly_xz]
    vs.append(vs[0])
    sh = Part.Face(Part.makePolygon(vs)).extrude(V(0, y_len, 0))
    if sh.Volume < 0:
        sh.reverse()
    return sh


def frustum_y(quad_xz, y_outer, y_floor, inset_floor):
    """Tapered groove cutter between quad_xz at y_outer and inset quad at y_floor (both in XZ plane)."""
    qf = inset_convex_poly(quad_xz, inset_floor)
    # Keep consistent point correspondence: reorder qf so starting point nearest to first of quad_xz
    best = None
    for cand in (qf, list(reversed(qf))):
        for shift in range(len(cand)):
            rot = cand[shift:] + cand[:shift]
            err = sum((rot[i][0] - quad_xz[i][0]) ** 2 + (rot[i][1] - quad_xz[i][1]) ** 2 for i in range(len(quad_xz)))
            if best is None or err < best[0]:
                best = (err, rot)
    qf_best = best[1]
    w_o = Part.makePolygon([V(x, y_outer, z) for (x, z) in quad_xz] + [V(quad_xz[0][0], y_outer, quad_xz[0][1])])
    w_f = Part.makePolygon([V(x, y_floor, z) for (x, z) in qf_best] + [V(qf_best[0][0], y_floor, qf_best[0][1])])
    sol = Part.makeLoft([w_o, w_f], True, True)
    if sol.Volume < 0:
        sol.reverse()
    return sol


# ---------------------------------------------------------------------------
# PCB with curved insertion arc, R-arch key notch, rounded side latch notches, holes
# ---------------------------------------------------------------------------
def build_pcb(P):
    t, hl, H = P["pcb_t"], P["pcb_len"] * 0.5, P["pcb_h"]
    y0 = -t * 0.5
    V3 = lambda x, z: V(x, y0, z)
    edges = []
    start_pt = (-hl + 0.6, z_arc(-hl + 0.6, P))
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

    # Traverse along curved insertion edge from left (-hl) to right (+hl), going around notch at nc (local +5.575)
    nc_l = P["notch_cx_local"] - P["notch_half_w"]
    nc_r = P["notch_cx_local"] + P["notch_half_w"]
    zc_arch = P["notch_arch_c_z"]
    nr = P["notch_r"]
    ncx = P["notch_cx_local"]

    arc_to(nc_l, z_arc(nc_l, P))
    line_to(nc_l, zc_arch)
    # semicircle inner end bulging upward (toward negative z): midpoint at (ncx, zc_arch - nr)
    edges.append(Part.Arc(V3(nc_l, zc_arch), V3(ncx, zc_arch - nr), V3(nc_r, zc_arch)).toShape())
    cur = [nc_r, zc_arch]
    line_to(nc_r, z_arc(nc_r, P))
    arc_to(hl - 0.6, z_arc(hl - 0.6, P))
    line_to(hl, z_arc(hl, P) - 0.6)

    # Right side edge (x=+hl) going up (toward negative z) through side notches sorted by z
    # side_notch_z_ranges entries: (z_lo_more_neg, z_hi_less_neg); traverse from z=-0.5 upward -> first notch (-10.45,-7.65) then (-17.02,-14.22)
    d_in, rr = P["side_notch_depth"], P["side_notch_r"]
    x_ledge_r = hl - (d_in - rr)
    x_wall_r = hl - d_in
    ranges_sorted_right = sorted(P["side_notch_z_ranges"], key=lambda r: -r[1])  # (-7.65 top first)
    for (z_lo, z_hi) in ranges_sorted_right:
        # moving upward from current z (near 0 -> -31.25? careful: from insertion edge z~0 going UP means z becomes MORE negative!)
        # Start after insertion edge: current z is around -0.5; next notch going upward (more negative) is z_hi=-7.65 first then z_lo=-10.45
        line_to(hl, z_hi)
        line_to(x_ledge_r, z_hi)
        corner_arc_to(x_ledge_r, z_hi - rr, x_wall_r, z_hi - rr)
        line_to(x_wall_r, z_lo + rr)
        corner_arc_to(x_ledge_r, z_lo + rr, x_ledge_r, z_lo)
        line_to(hl, z_lo)
    line_to(hl, -H + 0.5)
    line_to(hl - 0.5, -H)
    line_to(-hl + 0.5, -H)
    line_to(-hl, -H + 0.5)

    # Left side edge (x=-hl) going down from -H+0.5 back to insertion edge z_arc(-hl): encounter more negative notches first
    xl_ledge, xl_wall = -x_ledge_r, -x_wall_r
    for (z_lo, z_hi) in sorted(P["side_notch_z_ranges"], key=lambda r: r[0]):
        # coming from z=-H+0.5 (~-30.75) toward 0 (less negative): first reaches z_lo (-17.02 or -10.45)
        line_to(-hl, z_lo)
        line_to(xl_ledge, z_lo)
        corner_arc_to(xl_ledge, z_lo + rr, xl_wall, z_lo + rr)
        line_to(xl_wall, z_hi - rr)
        corner_arc_to(xl_ledge, z_hi - rr, xl_ledge, z_hi)
        line_to(-hl, z_hi)
    line_to(-hl, z_arc(-hl + 0.6, P) - 0.6)
    line_to(*start_pt)

    w = Part.Wire(edges)
    if not w.isClosed():
        raise RuntimeError("PCB wire not closed")
    face = Part.Face(w)
    if face.Area < 1000:
        raise RuntimeError("PCB face area abnormal %.1f (self-intersection?)" % face.Area)
    pcb = face.extrude(V(0, t, 0))
    hr = P["hole_d"] * 0.5
    for sx in (-1.0, 1.0):
        pcb = pcb.cut(Part.makeCylinder(hr, t + 0.6, V(sx * P["hole_x_abs"], -t * 0.5 - 0.3, P["hole_z"]), V(0, 1, 0)))
    pcb = pcb.removeSplitter()
    if not pcb.isValid() or len(pcb.Solids) != 1:
        raise RuntimeError("PCB invalid or not 1 solid")
    return pcb


def build_gold_fingers(P):
    t, pt, pw = P["pcb_t"], P["pad_t"], P["pad_w"]
    solids = []
    for i in P["pin_indices"]:
        xc = P["pin_x0_world"] + P["pitch"] * i - P["kit_off_x"]  # local x (kit offset 95.0 -> world matches contacts)
        x0, x1 = xc - pw * 0.5, xc + pw * 0.5
        zb0, zb1 = z_arc(x0, P) + 0.04, z_arc(x1, P) + 0.04  # just inside curved PCB edge
        zt = P["gold_top_z"]  # flat inner-end line (-2.60) -> lengths 2.56..2.06 mm (MO-309 2.6 / 2.1)
        quad = [(x0, zt), (x1, zt), (x1, zb1), (x0, zb0)]
        solids.append(prism_xz(quad, -t * 0.5 - pt, pt))
        solids.append(prism_xz(quad, t * 0.5, pt))
    return Part.makeCompound(solids)


# ---------------------------------------------------------------------------
# Closed U-sleeve heatspreader: front/back sculpted plates + contoured closed top cap + near bridge
# ---------------------------------------------------------------------------
def near_bottom_contour_xz(mode, z_near_local):
    """Return list of (x, z) along near (insertion-side) bottom edge from local x=-hl_hs to +hl_hs (left to right in x)."""
    L = BASE["hs_len"]
    xL, xR = -L * 0.5, L * 0.5
    if mode == "kit":
        return [(xL, z_near_local), (xR, z_near_local)]
    # Standalone official stepped bottom: end tabs at h=3.05 (z=-3.05), middle at h=4.50 (z=-4.50)
    # Convert xm ranges to local x = 66.675 - xm (so xm 0.85..132.5 maps to x -65.825..+65.825)
    # End tab on xm in [0.85, 4.2] -> local x in [62.475, 65.825]; middle -> x in [-63.15, +62.475]? Compute all in xm then sort by x.
    xm_pts = [
        (0.85, -3.05), (4.20, -3.05), (5.50, -4.50), (127.80, -4.50), (129.15, -3.05), (132.50, -3.05),
    ]
    pts = [(xm2x(xm), z) for (xm, z) in xm_pts]  # xm ascending -> x descending
    pts.sort(key=lambda p: p[0])
    # clamp to [xL, xR]
    out = []
    for x, z in pts:
        xx = min(max(x, xL), xR)
        if not out or abs(out[-1][0] - xx) > 1e-6:
            out.append((xx, z))
    return out


def build_u_sleeve(mode, z_near_local, P=BASE):
    L, hs_in, hs_out = P["hs_len"], P["hs_y_inner"], P["hs_y_outer"]
    xL, xR = -L * 0.5, L * 0.5

    near_lr = near_bottom_contour_xz(mode, z_near_local)  # sorted ascending x
    # far top contour (convert xm,h -> x,z and sort ascending x)
    far_pts = [(xm2x(xm, P), -h) for (xm, h) in TOP_CONTOUR_XM_H]
    far_pts.sort(key=lambda p: p[0])

    # Outline polygon for front/back plates: near bottom edge left->right (with small corner bevels), then far ridge right->left
    outline = []
    # bevel bottom-left corner slightly
    (xa, za), (xb, zb) = near_lr[0], near_lr[1]
    outline.append((xa + 0.35, za))
    for p in near_lr[1:-1]:
        outline.append(p)
    outline.append((near_lr[-1][0] - 0.35, near_lr[-1][1]))
    # small right bottom bevel up to outer right edge at far first point z
    outline.append((xR, near_lr[-1][1] - 0.35))
    for p in reversed(far_pts):
        outline.append((min(max(p[0], xL), xR), p[1]))
    outline.append((xL, near_lr[0][1] - 0.35))
    # Clean consecutive duplicates and ensure simple non-self-intersecting polygon
    clean = []
    for p in outline:
        if not clean or math.hypot(p[0] - clean[-1][0], p[1] - clean[-1][1]) > 1e-5:
            clean.append(p)
    outline = clean
    # Ensure far points x all within (xL, xR) and bottom points between
    # Better construct explicitly with exact xL, xR boundary points at far ends:
    far_c = [(xL, far_pts[0][1])] + [(p[0], p[1]) for p in far_pts if xL + 1e-4 < p[0] < xR - 1e-4] + [(xR, far_pts[-1][1])]
    nb = near_lr  # from xL to xR
    # Simple outline: start bottom-left (xL, nb0.z), go along bottom to bottom-right (xR, nb_last.z) with corner bevels via offset inset
    outline_raw = nb + list(reversed(far_c))
    # Apply small corner rounding/chamfer by inset? Instead build polygon with chamfered bottom corners explicitly:
    pts_poly = []
    # bottom-left start after 0.4 bevel
    pts_poly.append((xL + 0.4, nb[0][1]))
    for p in nb[1:]:
        pts_poly.append((p[0] if p is not nb[-1] else xR - 0.4, p[1]))
    pts_poly.append((xR, nb[-1][1] - 0.4))
    # right side up to far right
    pts_poly.append((xR, far_c[-1][1]))
    # far contour right->left (excluding duplicate right endpoint if same)
    for p in reversed(far_c[:-1]):
        pts_poly.append((p[0], p[1]))
    pts_poly.append((xL, far_c[0][1]))
    pts_poly.append((xL, nb[0][1] - 0.4))
    # dedup & remove collinear close points
    outline = []
    for p in pts_poly:
        if not outline or math.hypot(p[0] - outline[-1][0], p[1] - outline[-1][1]) > 1e-4:
            outline.append(p)
    # remove last if equals first
    if math.hypot(outline[0][0] - outline[-1][0], outline[0][1] - outline[-1][1]) < 1e-4:
        outline.pop()
    # Ensure bottom points don't duplicate far points x causing self-touch: verify face valid & area positive
    front = prism_xz(outline, hs_in, hs_out - hs_in)
    back = prism_xz(outline, -hs_out, hs_out - hs_in)

    # Far contoured closed top bridge band between far contour and inner offset (z + cap_t, i.e. down toward cavity)
    far_lr = far_pts  # sorted ascending x
    cap_top = list(far_lr)
    cap_bot = [(x, z + P["cap_t"]) for (x, z) in reversed(far_lr)]
    cap_poly = cap_top + cap_bot
    far_bridge = prism_xz(cap_poly, -hs_out, 2.0 * hs_out)

    # Near closed bridge band: between z_near_max and z_near_max - bridge_t (strictly inside plates vertically; clipped to outline to avoid poking below stepped bottom)
    z_near_max = max(z for (_, z) in near_lr)
    nb_band = [(xL, z_near_max), (xR, z_near_max), (xR, z_near_max - P["bridge_t"]), (xL, z_near_max - P["bridge_t"])]
    near_bridge = prism_xz(nb_band, -hs_out, 2.0 * hs_out)

    # Closed-top U-channel sleeve: front + back plates joined by contoured far top bridge (bottom is open slot for PCB; no cross-Y near bridge through PCB)
    fused = front.fuse(back).fuse(far_bridge).removeSplitter()
    # Ensure stepped bottom silhouette clean: intersect with vertical prism of outline so near bridge never protrudes below stepped bottom edge
    outline_prism = prism_xz(outline, -hs_out - 0.1, 2.0 * hs_out + 0.2)
    if fused.common(outline_prism).Volume > 1e-3:
        clipped = fused.common(outline_prism)
        if clipped.isValid() and len(clipped.Solids) == 1:
            fused = clipped.removeSplitter()

    if fused.isNull() or not fused.isValid() or len(fused.Solids) != 1:
        raise RuntimeError("U-sleeve base not 1 valid solid: solids=%d valid=%s" % (len(fused.Solids), fused.isValid()))

    # 5 through fin slots across Y on left fin block (xm centers -> local x via xm2x), floor at h=fin_h_floor
    fin_cutters = []
    for xm_c in P["fin_slot_xm_centers"]:
        h_hi, h_lo = 34.6, P["fin_h_floor"]
        h_ref = P["fin_slot_h_ref"]
        xm_top = xm_c + P["fin_slot_slope"] * (h_hi - h_ref)
        xm_bot = xm_c + P["fin_slot_slope"] * (h_lo - h_ref)
        # local x = xm2x(xm); note mirror of slope automatically via xm2x
        xt, xb = xm2x(xm_top, P), xm2x(xm_bot, P)
        quad = [(xt - 0.80, -h_hi), (xt + 0.80, -h_hi), (xb + 0.52, -h_lo), (xb - 0.52, -h_lo)]
        fin_cutters.append(prism_xz(quad, -hs_out - 0.5, 2.0 * hs_out + 1.0))

    sleeve = fused.cut(fin_cutters).removeSplitter()
    if sleeve.isNull() or not sleeve.isValid() or len(sleeve.Solids) != 1:
        raise RuntimeError("Sleeve after fin slots not 1 valid solid: solids=%d" % len(sleeve.Solids))

    # Side latch notches on outer heatspreader sides so PCB white cutouts are visible through both plates (slightly larger clearance)
    side_cutters = []
    for (z_lo, z_hi) in P["side_notch_z_ranges"]:
        for sx in (-1.0, 1.0):
            x_out = sx * (L * 0.5 + 0.5)
            x_in = sx * (P["pcb_len"] * 0.5 - P["side_notch_depth"] - 0.14)
            xa, xb2 = min(x_out, x_in), max(x_out, x_in)
            side_cutters.append(Part.makeBox(xb2 - xa, 2.0 * hs_out + 2.0, (z_hi + 0.08) - (z_lo - 0.08), V(xa, -hs_out - 1.0, z_lo - 0.08)))
    if mode != "kit":
        sleeve = sleeve.cut(side_cutters).removeSplitter()
    if not sleeve.isValid() or len(sleeve.Solids) != 1:
        raise RuntimeError("Sleeve after side notches not 1 valid solid")
    return sleeve, outline


# ---------------------------------------------------------------------------
# Text helpers (non-mirrored on -Y and +Y faces, letter tops toward -Z far ridge)
# ---------------------------------------------------------------------------
def build_text_faces(text, font_path, cap_h, tracking=0.2):
    fsize0 = cap_h / 0.933
    f_ref = Part.makeFace(Part.makeWireString("H", font_path, fsize0, 0.0)[0], "Part::FaceMakerBullseye")
    fsize = cap_h / (f_ref.BoundBox.YLength / fsize0)
    char_faces, widths = [], []
    for ch in text:
        if ch == " ":
            char_faces.append(None)
            widths.append(fsize * 0.45)
        else:
            cl = Part.makeWireString(ch, font_path, fsize, 0.0)
            f = Part.makeFace(cl[0], "Part::FaceMakerBullseye")
            char_faces.append(f)
            widths.append(f.BoundBox.XLength)
    return char_faces, widths, fsize


def place_face_local_xy_to_plate(f_xy, cx_xz, cz_xz, y_base_abs, side):
    """f_xy is planar face in XY with (x_txt, y_txt). Map to XZ plane at local x,z so that:
    for side=-1 (-Y outer face): advance (+x_txt) -> local -X (screen right when viewed from -Y with up -Z),
        letter tops (+y_txt) -> local -Z (up toward far ridge), normal -> -Y.
    for side=+1 (+Y outer face): advance -> local +X, letter tops -> -Z, normal -> +Y (non-mirrored viewed from +Y).
    """
    bb = f_xy.BoundBox
    fc = f_xy.copy()
    # normalize face so bbox center at origin in local XY
    fc.translate(V(-(bb.XMin + bb.XMax) * 0.5, -(bb.YMin + bb.YMax) * 0.5, 0.0))
    if side == -1:
        M = App.Matrix(-1, 0, 0, 0, 0, 0, -1, 0, 0, -1, 0, 0, 0, 0, 0, 1)
    else:
        M = App.Matrix(1, 0, 0, 0, 0, 0, 1, 0, 0, -1, 0, 0, 0, 0, 0, 1)
    rot = App.Rotation(M)
    pl = App.Placement(V(cx_xz, side * y_base_abs, cz_xz), rot)
    fc.Placement = pl.multiply(fc.Placement)
    return fc


def text_solids_on_face(text, font_path, cap_h, target_w, cx_local, cz_local, y_base_abs, thickness, side, tracking=0.25, font_spread=True):
    # Build at cap_h, compute natural span, adjust cap_h once to match target_w nicely, then center at (cx_local, cz_local)
    ch_cap = cap_h
    for _ in range(4):
        cfs, ws, fsz = build_text_faces(text, font_path, ch_cap, tracking)
        n = len([c for c in text if c != " "])
        natural = sum(ws) + tracking * (len(text) - 1)
        if target_w is None or abs(natural - target_w) / target_w < 0.01:
            break
        ch_cap *= target_w / natural
    cfs, ws, fsz = build_text_faces(text, font_path, ch_cap, tracking)
    sum_w = sum(ws)
    gap = max(0.06, (target_w - sum_w) / (len(text) - 1)) if target_w is not None else tracking
    span = sum_w + gap * (len(text) - 1)
    if side == -1:
        M = App.Matrix(-1, 0, 0, 0, 0, 0, -1, 0, 0, -1, 0, 0, 0, 0, 0, 1)
    else:
        M = App.Matrix(1, 0, 0, 0, 0, 0, 1, 0, 0, -1, 0, 0, 0, 0, 0, 1)
    rot = App.Rotation(M)
    pl_base = App.Placement(V(cx_local, side * y_base_abs, cz_local), rot)
    # Rebuild cleanly with cursor offsets applied in local x_txt:
    solids = []
    cur = -span * 0.5
    for f, w in zip(cfs, ws):
        if f is not None:
            off_x = cur + w * 0.5  # cur already starts at -span/2, so cur + w/2 is exact center offset
            fc = f.copy()
            bb = f.BoundBox
            # move char center to (off_x, 0) in XY
            fc.translate(V(off_x - (bb.XMin + bb.XMax) * 0.5, -(bb.YMin + bb.YMax) * 0.5, 0.0))
            ext = fc.extrude(V(0, 0, thickness))
            # For side=-1 normal must point outward (-Y): local +z maps to (0,-1,0) via matrix M above -> extrude +z is outward!
            ext.Placement = pl_base.multiply(ext.Placement)
            solids.append(ext)
        cur += w + gap
    return solids


# ---------------------------------------------------------------------------
# Full stick assembly builder
# ---------------------------------------------------------------------------
def build_stick(mode, P=BASE):
    t, hs_in, hs_out = P["pcb_t"], P["hs_y_inner"], P["hs_y_outer"]
    z_near = -7.80 if mode == "kit" else -4.50

    pcb_sh = build_pcb(P)
    gf_sh = build_gold_fingers(P)

    # Interior DRAM chips on both PCB faces inside cavity (between PCB surface t/2 and hs_in, below near bridge and above far cap)
    cav_z_hi = z_near - P["bridge_t"] - 0.35  # more negative than near bridge inner face
    cav_z_lo = -31.0  # above far cap inner bottom (saddle min -31.95 + 1.75 = -30.2 -> keep above -30.0)
    ch_h = 10.5
    ch_cz = cav_z_hi - 1.2 - ch_h * 0.5  # place chips just below near bridge: ch_cz around -21 for kit
    if ch_cz - ch_h * 0.5 < cav_z_lo:
        ch_cz = (cav_z_hi + cav_z_lo) * 0.5
    chip_t = 0.85
    chips = []
    for xm_c in [14.0, 26.5, 39.0, 51.5, 81.85, 94.35, 106.85, 119.35]:
        xc = xm2x(xm_c, P)
        for sy in (-1.0, 1.0):
            yb = t * 0.5 if sy > 0 else -t * 0.5 - chip_t
            chips.append(Part.makeBox(10.2, chip_t, ch_h, V(xc - 5.1, yb, ch_cz - ch_h * 0.5)))
    dram_sh = Part.makeCompound(chips)

    # Visible SMD components on the bare PCB strip between gold pads (top -2.60) and middle heatspreader bottom (-4.50 standalone)
    smd_zc = -3.85
    smd_h = 0.62
    smd_w = 1.05
    smd_t = 0.30
    smds = []
    for sxm in [8.5 + 3.3 * k for k in range(35)]:
        xc = xm2x(sxm, P)
        if abs(xc - P["notch_cx_local"]) < 3.2:
            continue
        if abs(xc) > 61.0:
            continue  # stay within middle straight bottom edge segment
        for sy in (-1.0, 1.0):
            yb = t * 0.5 if sy > 0 else -t * 0.5 - smd_t
            smds.append(Part.makeBox(smd_w, smd_t, smd_h, V(xc - smd_w * 0.5, yb, smd_zc - smd_h * 0.5)))
    smd_ext_sh = Part.makeCompound(smds)

    sleeve, outline = build_u_sleeve(mode, z_near, P)

    # ---------------- Face decorations in official (xm, h) coordinates ----------------
    # Map helper for (xm, h) -> local (x, z)
    def P2(xm, h):
        return (xm2x(xm, P), -h)

    # 1) Groove cutters (tapered frustums cut into outer faces of both plates) and dark floor inserts strictly inside cutters
    groove_specs = []  # list of (quad_local_xz, depth, inset, half_dark)
    # (a) 6 short slanted slots below BEAST: center xm 94.5..122.5 around h=13.5, slant dxm/dh? In crop2 slant down-right as xm increases -> as h decreases xm increases
    for k in range(6):
        xm_c = 94.5 + 5.6 * k
        h_c = 13.4
        p_top = P2(xm_c - 1.1, h_c + 1.45)
        p_bot = P2(xm_c + 1.1, h_c - 1.45)
        groove_specs.append((quad_along_2d(p_top, p_bot, 0.40), 0.55, 0.17, True))

    # (b) 3 parallelogram recessed dark accents near lower-right
    for q_m in [
        [(94.5, 11.0), (100.3, 11.0), (103.2, 6.5), (97.4, 6.5)],
        [(106.5, 11.0), (112.3, 11.0), (115.2, 6.5), (109.4, 6.5)],
        [(118.5, 11.0), (124.3, 11.0), (127.2, 6.5), (121.4, 6.5)],
    ]:
        q_loc = [P2(xm, h) for (xm, h) in q_m]
        groove_specs.append((inset_convex_poly(q_loc, 0.05), 0.55, 0.16, True))

    # (c) Center chevron / dual long diagonal bevel grooves from upper saddle to lower-right (official chevron from xm~56..92)
    groove_specs.append((quad_along_2d(P2(61.5, 31.9), P2(91.5, 6.2), 0.55), 0.50, 0.22, False))
    groove_specs.append((quad_along_2d(P2(57.8, 31.9), P2(87.8, 6.2), 0.28), 0.40, 0.12, False))
    # Stepped geometric accent outline next to chevron
    chev_pts = [P2(64.5, 30.5), P2(70.0, 30.5), P2(80.0, 20.5), P2(80.0, 17.8), P2(86.0, 12.2)]
    for i in range(len(chev_pts) - 1):
        groove_specs.append((quad_along_2d(chev_pts[i], chev_pts[i + 1], 0.24), 0.35, 0.10, False))

    # (d) Far-left zigzag chevron motif (xm 1.8..6.8 -> local x around +60..+65; check hs_len xL = -65.8 so local x up to +65.8 ok)
    zig = [(6.3, 25.2), (2.4, 22.4), (6.3, 19.6), (2.4, 16.8), (6.3, 14.0)]
    zl = [P2(xm, h) for (xm, h) in zig]
    for i in range(len(zl) - 1):
        groove_specs.append((quad_along_2d(zl[i], zl[i + 1], 0.30), 0.40, 0.12, False))

    # (e) Thin outline groove framing BEAST lower-left slant accent (optional clean line)
    groove_specs.append((quad_along_2d(P2(88.0, 26.5), P2(91.5, 23.0), 0.22), 0.32, 0.10, False))

    # Build cutters per side and cut into sleeve; dark floor inserts are strictly subsets of removed pocket volume
    dark_final = []
    pre_cut_sleeve = sleeve.copy()
    for side in (-1, 1):
        cutters = []
        pocket_vols = []
        for q_xz, depth, inset, add_dark in groove_specs:
            if side > 0:
                y_out, y_floor = hs_out + 0.15, hs_out - depth
            else:
                y_out, y_floor = -hs_out - 0.15, -hs_out + depth
            c_cut = frustum_y(q_xz, y_out, y_floor, inset)
            cutters.append(c_cut)
            if add_dark:
                pocket = pre_cut_sleeve.common(c_cut)
                if not pocket.isNull() and pocket.Volume > 0.5:
                    q_d = inset_convex_poly(q_xz, inset + 0.10)
                    # candidate prism placed near bottom of groove, then intersected with exact removed pocket volume
                    if side > 0:
                        ya = hs_out - depth * 0.88
                    else:
                        ya = -hs_out + depth * 0.35
                    cand_d = prism_xz(q_d, ya, depth * 0.5)
                    d_sub = cand_d.common(pocket)
                    if d_sub is not None and not d_sub.isNull() and d_sub.Volume > 0.05:
                        for ds in d_sub.Solids:
                            if ds.Volume > 0.02:
                                dark_final.append(ds)
        cand = sleeve.cut(cutters)
        if cand is not None and not cand.isNull() and cand.isValid() and len(cand.Solids) == 1:
            sleeve = cand
        else:
            for c in cutters:
                cc = sleeve.cut(c)
                if cc is not None and not cc.isNull() and cc.isValid() and len(cc.Solids) == 1 and cc.Volume > 0:
                    sleeve = cc
    # Extra guarantee: no dark insert overlaps sleeve
    dark_final = [ds for ds in dark_final if ds.common(sleeve).Volume <= 1e-6]

    # 2) DDR4 raised angular boss (frustum) on right high block, cut its volume from sleeve to guarantee zero overlap
    boss_m = [(112.4, 33.5), (126.4, 33.5), (128.0, 31.7), (127.4, 26.2), (125.6, 24.4), (115.4, 24.4), (113.0, 26.2)]
    boss_pts = [P2(xm, h) for (xm, h) in boss_m]
    boss_in = inset_convex_poly(boss_pts, 0.38)
    boss_top_y = hs_out + 0.30
    boss_solids = []
    for side in (-1, 1):
        yb0 = side * (hs_out - 0.06)
        yb1 = side * boss_top_y
        ya, yb2 = min(yb0, yb1), max(yb0, yb1)
        # loft between outer base quad at hs_out-0.06 and inset top quad at boss_top_y
        q_base = boss_pts
        # orient base points near top points
        q_top_best = inset_convex_poly(q_base, 0.38)
        # use frustum_y with custom outer/floor positions: frustum_y(quad, y_outer, y_floor, inset) -> top at y_floor with inset
        # For boss we want BASE larger and TOP smaller -> call frustum_y with y_outer at base and y_floor at boss_top_y:
        b_sol = frustum_y(q_base, side * (hs_out - 0.06), side * boss_top_y, 0.38)
        boss_solids.append(b_sol)
    boss_comp = Part.makeCompound(boss_solids)
    sleeve = sleeve.cut(boss_comp).removeSplitter()

    # 3) Texts: build letter solids and cut their full envelopes from housing/boss so zero overlap, then place pinstriped FURY subset
    text_y_base = hs_out - 0.03
    text_th = 0.13  # extends from y_base to y_base+th -> outer face at hs_out - 0.03 + 0.13 = hs_out + 0.10 proud

    ks_solids, beast_solids, ddr_solids, fury_full, fury_stripes = [], [], [], [], []
    for side in (-1, 1):
        # KINGSTON center (xm=24.5, h=24.1)
        ks_solids.extend(text_solids_on_face("KINGSTON", P["font_bold"], 1.95, 22.0, xm2x(24.5, P), -24.1, text_y_base, text_th, side, tracking=0.35))
        # BEAST center (xm=103.0, h=19.0)
        beast_solids.extend(text_solids_on_face("BEAST", P["font_italic"], 4.3, 21.5, xm2x(103.0, P), -19.0, text_y_base, text_th + 0.02, side, tracking=0.25))

        # FURY full solid letters (xm center 31.8, h center 16.6, cap_h 10.6, width 37.0)
        fury_cx, fury_cz = xm2x(31.8, P), -16.6
        f_full = text_solids_on_face("FURY", P["font_italic"], 10.6, 37.0, fury_cx, fury_cz, text_y_base, text_th + 0.02, side, tracking=0.45)
        fury_full.extend(f_full)
        fury_env = Part.makeCompound(f_full)
        # Hatched stripes: parallel slabs in local XZ plane along direction slanting '/' in screen (xm,h): (dxm, dh) = (0.48, 1.0) -> local (dx, dz) = (-0.48, -1.0)
        # Build stripe slabs in XZ covering FURY bbox and intersect fury solids with union of disjoint stripe slabs.
        # Instead of many booleans per letter, intersect whole fury_env with a compound of stripe prisms using common() ONCE per stripe? Faster: build one compound of stripe prisms and do fury_env.common(stripe_comp)!
        # But fury_env.common(stripe_comp) may join touching pieces? Stripes are disjoint so result solids remain separate pieces (each solid inside one stripe -> mutually disjoint!).
        fbb = fury_env.BoundBox
        ux, uz = -0.48, -1.0  # direction along stripe in local (x,z)
        ln = math.hypot(ux, uz)
        ux, uz = ux / ln, uz / ln
        nx, nz = -uz, ux  # perpendicular direction in XZ
        pitch_st, w_st = 0.78, 0.48
        # project fury bbox corners onto perpendicular axis n to find offset range
        corners = [(fbb.XMin, fbb.ZMin), (fbb.XMin, fbb.ZMax), (fbb.XMax, fbb.ZMin), (fbb.XMax, fbb.ZMax)]
        ns = [x * nx + z * nz for (x, z) in corners]
        n_min, n_max = min(ns) - 1.0, max(ns) + 1.0
        cx_c, cz_c = fury_cx, fury_cz
        stripe_prisms = []
        off = n_min
        while off < n_max:
            # stripe center point at perpendicular offset off from origin projected near (cx_c,cz_c)
            # line: p(t) = base_pt + t*u where base_pt has dot(n, base_pt) = off -> choose base_pt = (off*nx, off*nz)
            bx, bz = off * nx, off * nz
            L_half = 80.0
            p1 = (bx - L_half * ux, bz - L_half * uz)
            p2 = (bx + L_half * ux, bz + L_half * uz)
            quad = quad_along_2d(p1, p2, w_st * 0.5)
            # Build slab in XZ extruded over y range of text (from side*y_base-0.1 to side*(y_base+th)) — slab direction in Y only for placement
            y_slab0 = min(side * (text_y_base - 0.05), side * (text_y_base + text_th + 0.05))
            y_slab_len = abs((text_y_base + text_th + 0.05) - (text_y_base - 0.05))
            stripe_prisms.append(prism_xz(quad, y_slab0, y_slab_len))
            off += pitch_st
        stripe_comp = Part.makeCompound(stripe_prisms)
        striped = fury_env.common(stripe_comp)
        if striped is not None and not striped.isNull() and striped.Solids:
            # Keep only pieces fully inside fury_env (guaranteed by common) and not overlapping each other (disjoint stripes)
            for s in striped.Solids:
                if s.Volume > 0.005:
                    fury_stripes.append(s)

        # DDR4 text inside raised boss: base at boss_top_y - 0.03, protrude +0.08
        ddr_b = boss_top_y - 0.03
        ddr_solids.extend(text_solids_on_face("DDR4", P["font_bold"], 3.15, 10.6, xm2x(120.3, P), -29.4, ddr_b, 0.11, side, tracking=0.2))

    # Cut housing by FULL fury letters + other texts so their pockets remove volume; pinstripes sit strictly inside removed fury volume
    text_body_tools = ks_solids + beast_solids + ddr_solids + fury_full
    sleeve = sleeve.cut(text_body_tools).removeSplitter()
    # Cut boss by DDR4 text too (ddr_solids base at boss_top_y-0.03 overlaps boss top) and sleeve already cut by them
    boss_comp = boss_comp.cut(ddr_solids).removeSplitter()

    # Filter pinstripes to guarantee no overlap with sleeve or with each other
    clean_stripes = []
    for s in fury_stripes:
        if s.common(sleeve).Volume <= 1e-5 and s.common(boss_comp).Volume <= 1e-5:
            clean_stripes.append(s)

    # Raised thin accent bevel strips along chevron (small metallic strips sitting in shallow pockets? Use groove-only design to keep clean — add 1 sleek raised accent bar in chevron)
    # Keep minimal raised accent: slim chamfered strip between the two long diagonal grooves
    acc_solids = []
    q_acc = quad_along_2d(P2(63.8, 31.0), P2(93.8, 5.6), 0.26)
    for side in (-1, 1):
        # sits proud of surface by 0.12 mm, cut sleeve for it
        y_out = side * (hs_out + 0.12)
        # build as box-prism from hs_out-0.08 to hs_out+0.12
        s_acc = prism_xz(q_acc, min(side * (hs_out - 0.08), y_out), abs(y_out - side * (hs_out - 0.08)))
        # clip inside sleeve outline to avoid extending past stepped top/bottom
        op = prism_xz(outline, -hs_out - 1.0, 2 * hs_out + 2.0)
        s_acc = s_acc.common(op)
        if s_acc.Volume > 0.05:
            acc_solids.append(s_acc)
    acc_comp = Part.makeCompound(acc_solids)
    sleeve = sleeve.cut(acc_comp).removeSplitter()

    if sleeve.isNull() or not sleeve.isValid() or len(sleeve.Solids) != 1:
        raise RuntimeError("Final sleeve not 1 valid solid for mode=%s: solids=%d" % (mode, len(sleeve.Solids)))

    features = [
        ("PCB", "DDR4 裸 PCB（133.35 mm，MO-309 圆弧插入边矢高 0.50 mm + R0.80 缺口 + 双侧卡口）", pcb_sh, P["color_pcb"]),
        ("GoldFingers_288", "DDR4 288 金手指（144×2，顶边平直 MO-309 2.60/2.10 mm 随弧底边）", gf_sh, P["color_gold"]),
        ("DRAM_Chips_16", "DDR4 双面 16 颗内存颗粒", dram_sh, P["color_chip"]),
        ("SMD_External_Strip", "马甲下缘裸 PCB 贴片电容电阻排", smd_ext_sh, P["color_smd"]),
        ("Heatsink_Closed_U", "一体封闭 U 型起伏黑马甲（顶桥实心封闭 + 左鳍块 5 斜透槽 + 阶梯下沿）", sleeve, P["color_hs"]),
        ("Raised_DDR4_Boss", "DDR4 斜角凸起饰框（双面）", boss_comp, P["color_boss"]),
        ("Chevron_Accent_Strip", "中部斜向高光细饰条", acc_comp, P["color_accent"]),
        ("Slot_Dark_Floors", "斜槽与平行四边形凹槽黑色底衬", Part.makeCompound(dark_final), P["color_dark"]),
        ("Text_KINGSTON", "KINGSTON 银灰浮雕字标", Part.makeCompound(ks_solids), P["color_text"]),
        ("Text_FURY_Pinstripe", "FURY 斜纹细条填充斜体大标 + 银灰底", Part.makeCompound(clean_stripes), P["color_fury"]),
        ("Text_FURY_Base", "FURY 字母底衬", Part.makeCompound([]), P["color_hs"]),  # placeholder removed below if empty
        ("Text_BEAST", "BEAST 斜体银灰字标", Part.makeCompound(beast_solids), P["color_text"]),
        ("Text_DDR4", "DDR4 凸框内银灰字标", Part.makeCompound(ddr_solids), P["color_text"]),
    ]
    # Remove empty placeholder feature; also drop FURY_Base (stripes are self-contained silver letters)
    features = [f for f in features if not f[2].isNull() and len(f[2].Solids) > 0]
    return features


def make_doc(key, label, items, out_path):
    if key in App.listDocuments():
        App.closeDocument(key)
    doc = App.newDocument(key)
    doc.Label = label
    root = doc.addObject("App::Part", "ComponentRoot")
    root.Label = label
    root.addProperty("App::PropertyString", "ComponentKey", "Spec")
    root.ComponentKey = key
    for nm, slab, sh, col in items:
        f = doc.addObject("Part::Feature", nm)
        f.Label = slab
        f.Shape = sh
        f.addProperty("App::PropertyColor", "BaseColor", "Style")
        f.BaseColor = col
        f.Visibility = True
        root.addObject(f)
    doc.recompute()
    App.ParamGet("User parameter:BaseApp/Preferences/Document").SetBool("CreateBackupFiles", False)
    doc.saveAs(str(out_path))
    App.closeDocument(doc.Name)


def max_vertex_z(sh):
    return max(v.Point.z for v in sh.Vertexes)


def pairwise_internal_overlaps(sol_entries):
    """sol_entries: list of (feature_name, solid_index, solid). Checks different features' solids."""
    hits = []
    n = len(sol_entries)
    bbs = [e[2].BoundBox for e in sol_entries]
    for i in range(n):
        bi = bbs[i]
        for j in range(i + 1, n):
            if sol_entries[i][0] == sol_entries[j][0]:
                continue
            bj = bbs[j]
            if min(bi.XMax, bj.XMax) - max(bi.XMin, bj.XMin) <= 0.0005 or min(bi.YMax, bj.YMax) - max(bi.YMin, bj.YMin) <= 0.0005 or min(bi.ZMax, bj.ZMax) - max(bi.ZMin, bj.ZMin) <= 0.0005:
                continue
            c = sol_entries[i][2].common(sol_entries[j][2])
            v = 0.0 if c.isNull() else c.Volume
            if v > 1e-4:
                hits.append({"fa": sol_entries[i][0], "fb": sol_entries[j][0], "v": round(v, 5)})
    return hits


def run():
    t0 = time.time()
    P = dict(BASE)
    # 1. Standalone stick
    s_feats = build_stick("standalone", P)
    make_doc("Kingston_FURY_Beast_DDR4", "Kingston FURY Beast DDR4 Black (standalone precision v5)", [(a, b, c, d) for a, b, c, d in s_feats], STANDALONE_PATH)

    # 2. Installed kit: build kit stick template then translate to both DIMM slots
    k_feats = build_stick("kit", P)
    kit_items = []
    for dim_idx, yc in ((1, 44.3), (2, 52.9)):
        off = V(95.0, yc, 38.5)
        for (nm, slab, sh, col) in k_feats:
            sc = sh.copy()
            sc.translate(off)
            kit_items.append(("DIMM%d_%s" % (dim_idx, nm), "DIMM%d | %s" % (dim_idx, slab), sc, col))
    make_doc("Memory_DDR4_Kit", "Kingston FURY Beast DDR4 Kit (2x seated v5)", kit_items, KIT_PATH)

    # 3. Verification
    ver = {}
    sd = App.openDocument(str(STANDALONE_PATH))
    sroot = sd.getObject("ComponentRoot")
    sf = {o.Name: o for o in sroot.Group if o.TypeId == "Part::Feature"}
    hs_s = sf["Heatsink_Closed_U"].Shape
    pcb_s = sf["PCB"].Shape
    gf_s = sf["GoldFingers_288"].Shape

    # Sealed bridge checks on Y=0 mid-plane: between the 5 fin slots and right of last slot along fin block
    fin_floor_z = -P["fin_h_floor"]
    slot_x_at_h = []
    h_test = 33.15
    for xm_c in P["fin_slot_xm_centers"]:
        xm_at_h = xm_c + P["fin_slot_slope"] * (h_test - P["fin_slot_h_ref"])
        slot_x_at_h.append(xm2x(xm_at_h, P))
    slot_x_at_h.sort()
    # midpoint between adjacent slot centers lies on solid fin bridge at h_test (which is within cap band [32.25, 34.0])
    bridge_between_ok = all(hs_s.isInside(V(0.5 * (slot_x_at_h[i] + slot_x_at_h[i + 1]), 0.0, -h_test), 1e-4, True) for i in range(len(slot_x_at_h) - 1))
    # Also bridge sealed outside outer slots at xm=3.5? Use xm=33.2? Between last slot and saddle: midpoint between last slot x and saddle start x
    x_last = slot_x_at_h[-1]
    x_after_last = xm2x(33.6, P)
    if x_after_last > x_last:  # x_after_last should be smaller x if xm larger? local x=66.675-xm: larger xm -> smaller x
        pass
    # compute midpoint between last slot center and next feature at xm=34.2
    x_other = 0.5 * (x_last + xm2x(34.4, P))
    # verify midpoint x_other is outside all slots at h_test by checking isInside on it too
    bridge_between_ok = bridge_between_ok and hs_s.isInside(V(x_other, 0.0, -h_test), 1e-4, True)
    # Below slot floors at Y=0? Interior cavity is hollow, test on front plate center y=-(hs_in+hs_out)/2= -2.45 at h=28.5 (below floor 30.05 -> solid plate)
    y_mid_plate = -0.5 * (P["hs_y_inner"] + P["hs_y_outer"])
    fin_floor_plate_ok = all(hs_s.isInside(V(xm2x(xm, P), y_mid_plate, -28.5), 1e-4, True) for xm in (6.1, 12.2, 18.3, 24.4, 30.5))

    # PCB curved edge verification via robust probe-box common volumes (avoid near-boundary isInside tolerance flakiness)
    curve_errs = []
    for x in (-55.0, -30.0, -10.0, 25.0, 45.0, 60.0):
        za = z_arc(x, P)
        # Interior of PCB is toward more negative local z (toward far ridge -29.3), exterior below insertion arc is larger z
        box_inside = Part.makeBox(0.8, 0.6, 0.14, V(x - 0.4, -0.3, za - 0.16))  # inside PCB just toward ridge from curved bottom edge
        box_outside = Part.makeBox(0.8, 0.6, 0.14, V(x - 0.4, -0.3, za + 0.02))  # outside PCB just below curved bottom edge
        va = pcb_s.common(box_inside).Volume / box_inside.Volume
        vb = pcb_s.common(box_outside).Volume
        inside_above = va > 0.99
        outside_below = vb < 1e-4
        curve_errs.append({"x": x, "z_arc": round(za, 4), "inside_fill_ratio": round(va, 4), "outside_overlap_vol": round(vb, 6), "above_inside": inside_above, "below_outside": outside_below})
    arc_sag = z_arc(0.0, P) - z_arc(66.0, P)

    s_internal_hits = pairwise_internal_overlaps([(nm, i, sol) for nm in sf for i, sol in enumerate(sf[nm].Shape.Solids)])
    sb = hs_s.optimalBoundingBox()
    ver["standalone"] = {
        "n_features": len(sf),
        "invalid": [nm for nm in sf if sf[nm].Shape.isNull() or not sf[nm].Shape.isValid()],
        "goldfinger_solids": len(gf_s.Solids),
        "hs_solid_count": len(hs_s.Solids),
        "hs_height_from_gold_datum": round(0.0 - sb.ZMin, 3),
        "hs_near_bottom_z": round(sb.ZMax, 3),
        "bridge_between_slots_solid_at_y0": bridge_between_ok,
        "plate_below_fin_slots_solid": fin_floor_plate_ok,
        "arc_sagitta_measured": round(arc_sag, 4),
        "pcb_arc_edge_checks": curve_errs,
        "internal_feature_overlap_hits": s_internal_hits,
        "feature_summary": {nm: len(sf[nm].Shape.Solids) for nm in sf},
    }
    App.closeDocument(sd.Name)

    kd = App.openDocument(str(KIT_PATH))
    kroot = kd.getObject("ComponentRoot")
    kf = {o.Name: o for o in kroot.Group if o.TypeId == "Part::Feature"}
    thick_prefixes = ("Heatsink_Closed_U", "Raised_DDR4_Boss", "Chevron_Accent_Strip", "Slot_Dark_Floors", "Text_")
    thick_z_max = max(max_vertex_z(o.Shape) for nm, o in kf.items() if any(p in nm for p in thick_prefixes))
    # Key block clearance for PCB and gold fingers
    key_boxes = [Part.makeBox(1.20, 2.60, 6.15, V(99.975, 43.0, 34.65)), Part.makeBox(1.20, 2.60, 6.15, V(99.975, 51.6, 34.65))]
    key_hits = []
    for nm, o in kf.items():
        if nm.endswith("_PCB") or "GoldFingers" in nm:
            for kb in key_boxes:
                c = o.Shape.common(kb)
                if not c.isNull() and c.Volume > 1e-5:
                    key_hits.append({"feat": nm, "v": round(c.Volume, 5)})
    # Exact kit vs Mainboard DIMM slot body / metal guards / contacts overlap check (load Mainboard read-only)
    mb_path = ROOT / "cad/components/verified_parts/Mainboard_X570.FCStd"
    mb_doc = App.openDocument(str(mb_path))
    mb_names = ["Mainboard_X570_P033", "Mainboard_X570_P034", "Mainboard_X570_P035"]
    # Find contact feature names by solid count ~288 per slot or label containing contact
    contact_objs = []
    for o in mb_doc.getObject("ComponentRoot").Group:
        if o.TypeId == "Part::Feature":
            if "接触" in o.Label or "Contact" in o.Name or "触点" in o.Label:
                contact_objs.append(o.Name)
    # also include P033/34/35 solids
    mb_solids = []
    pl_mb = App.Placement(V(20.5, 23.9, 43.4), App.Rotation())
    for o in mb_doc.getObject("ComponentRoot").Group:
        if o.TypeId == "Part::Feature" and (o.Name in mb_names or o in contact_objs or "DIMM" in o.Label.encode("ascii", "ignore").decode()):
            sh = o.Shape.copy()
            sh.Placement = pl_mb.multiply(sh.Placement)
            for si, s in enumerate(sh.Solids):
                mb_solids.append((o.Name + "#%d" % si, s))
    # Filter to bbox near RAM region to speed
    kit_sol_entries = [(nm, i, s) for nm in kf for i, s in enumerate(kf[nm].Shape.Solids)]
    mb_sol_near = []
    for mnm, s in mb_solids:
        b = s.BoundBox
        if b.XMax > 25 and b.XMin < 165 and b.YMax > 39 and b.YMin < 58 and b.ZMax > 30 and b.ZMin < 41:
            mb_sol_near.append((mnm, s))
    mb_hits = []
    # prefilter via numpy for speed
    import numpy as np
    arr_mb = np.array([[s.BoundBox.XMin, s.BoundBox.YMin, s.BoundBox.ZMin, s.BoundBox.XMax, s.BoundBox.YMax, s.BoundBox.ZMax] for _, s in mb_sol_near]) if mb_sol_near else np.zeros((0, 6))
    for knm, si, s in kit_sol_entries:
        b = s.BoundBox
        if len(arr_mb):
            mask = (np.minimum(b.XMax, arr_mb[:, 3]) - np.maximum(b.XMin, arr_mb[:, 0]) > 0.001) & (np.minimum(b.YMax, arr_mb[:, 4]) - np.maximum(b.YMin, arr_mb[:, 1]) > 0.001) & (np.minimum(b.ZMax, arr_mb[:, 5]) - np.maximum(b.ZMin, arr_mb[:, 2]) > 0.001)
            idxs = np.nonzero(mask)[0].tolist()
            for mi in idxs:
                mnm, ms = mb_sol_near[mi]
                c = s.common(ms)
                v = 0.0 if c.isNull() else c.Volume
                if v > 1e-4:
                    mb_hits.append({"kit_feat": knm, "mb_solid": mnm, "v": round(v, 5)})
    # group mb_hits by feature pair to avoid huge lists
    agg = {}
    for h in mb_hits:
        k = (h["kit_feat"], h["mb_solid"].split("#")[0])
        agg[k] = agg.get(k, 0.0) + h["v"]
    mb_hits_agg = [{"kit_feat": k[0], "mb_feat": k[1], "total_v": round(v, 5)} for k, v in sorted(agg.items())]

    App.closeDocument(mb_doc.Name)
    ver["installed_kit"] = {
        "n_features": len(kf),
        "invalid": [nm for nm in kf if kf[nm].Shape.isNull() or not kf[nm].Shape.isValid()],
        "goldfinger_counts": [len(kf["DIMM1_GoldFingers_288"].Shape.Solids), len(kf["DIMM2_GoldFingers_288"].Shape.Solids)],
        "max_world_z_thick_parts": round(thick_z_max, 4),
        "thick_parts_below_guard_ok": thick_z_max <= 30.7001,
        "pcb_and_gold_vs_key_overlap": key_hits,
        "kit_vs_dimm_slots_guards_contacts_overlap": mb_hits_agg,
        "n_mb_neighbor_solids_tested": len(mb_sol_near),
    }
    App.closeDocument(kd.Name)

    ver["standalone_pass"] = (
        not ver["standalone"]["invalid"]
        and ver["standalone"]["goldfinger_solids"] == 288
        and ver["standalone"]["hs_solid_count"] == 1
        and abs(ver["standalone"]["hs_height_from_gold_datum"] - 34.0) < 0.03
        and ver["standalone"]["bridge_between_slots_solid_at_y0"]
        and ver["standalone"]["plate_below_fin_slots_solid"]
        and all(c["above_inside"] and c["below_outside"] for c in ver["standalone"]["pcb_arc_edge_checks"])
        and not ver["standalone"]["internal_feature_overlap_hits"]
    )
    ver["kit_pass"] = (
        not ver["installed_kit"]["invalid"]
        and ver["installed_kit"]["goldfinger_counts"] == [288, 288]
        and ver["installed_kit"]["thick_parts_below_guard_ok"]
        and not ver["installed_kit"]["pcb_and_gold_vs_key_overlap"]
        and not mb_hits_agg
    )
    passed = ver["standalone_pass"] and ver["kit_pass"]
    rep = {"passed": passed, "seconds": round(time.time() - t0, 1), "verification": ver}
    REPORT_PATH.write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")
    DONE_PATH.write_text(json.dumps({"ok": True, "passed": passed, "ver": ver}, ensure_ascii=True), encoding="utf-8")


try:
    run()
except Exception:
    import traceback
    tb = traceback.format_exc()
    REPORT_PATH.write_text(json.dumps({"passed": False, "error": tb}, ensure_ascii=True, indent=2), encoding="utf-8")
    DONE_PATH.write_text(json.dumps({"ok": False, "err": tb}, ensure_ascii=True), encoding="utf-8")
