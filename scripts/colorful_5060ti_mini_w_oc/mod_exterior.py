# -*- coding: utf-8 -*-
"""Exterior builder for Colorful iGame RTX 5060 Ti Mini W OC 16GB:
one-piece white metal cage frame, metal backplate, I/O bracket, ARGB panel, embossed logos, screws.

Object Name prefixes: Cage_, BP_, IO_ (collision-free with PCB_ and Cool_/Fan_).
"""

import math
import FreeCAD as App
import Part
from FreeCAD import Vector as V

import common as C
import text_util as T
import noctua_fan_adapter as NFA


def _pc(p, k):
    return C.COL.get(k, (0.5, 0.5, 0.5))


def _rect_ring_tool(x0, y0, w, h, inset, band_w, z0, z1, r_center):
    """Thin rounded-rectangle groove ring with groove centerline corner radius r_center."""
    outer = C.rbox_min(x0 + inset, y0 + inset, z0, w - 2 * inset, h - 2 * inset, z1 - z0, r_center + band_w * 0.5, axis="Z")
    inner = C.rbox_min(x0 + inset + band_w, y0 + inset + band_w, z0 - 0.5, w - 2 * (inset + band_w), h - 2 * (inset + band_w), (z1 - z0) + 1.0, max(0.3, r_center - band_w * 0.5), axis="Z")
    return outer.cut(inner)


def _ring_centerline_rect(x0, y0, x1, y1, r_center, band_w, z0, z1):
    """Closed groove ring whose centerline is rounded rect (x0,y0)-(x1,y1) with corner radius r_center."""
    outer = C.rbox_min(x0 - band_w * 0.5, y0 - band_w * 0.5, z0, (x1 - x0) + band_w, (y1 - y0) + band_w, z1 - z0, r_center + band_w * 0.5, axis="Z")
    inner = C.rbox_min(x0 + band_w * 0.5, y0 + band_w * 0.5, z0 - 0.5, (x1 - x0) - band_w, (y1 - y0) - band_w, (z1 - z0) + 1.0, max(0.2, r_center - band_w * 0.5), axis="Z")
    return outer.cut(inner)


def _polyline_groove_shapes(pts_xy, band_w, z0, z1, closed=True):
    n = len(pts_xy)
    shapes = []
    m = n if closed else n - 1
    for i in range(m):
        x1, y1 = pts_xy[i]
        x2, y2 = pts_xy[(i + 1) % n]
        dx, dy = x2 - x1, y2 - y1
        L = math.hypot(dx, dy)
        if L < 1e-4:
            continue
        ang = math.degrees(math.atan2(dy, dx))
        b = C.rbox(0.5 * (x1 + x2), 0.5 * (y1 + y2), 0.5 * (z0 + z1), L + band_w * 0.9, band_w, z1 - z0, min(0.2, band_w * 0.3), axis="Z")
        b.rotate(V(0, 0, 0), V(0, 0, 1), ang)
        # rbox already centered at midpoint; rotate about its own center instead of origin:
        # (rebuild cleanly centered to avoid rotation displacement)
        b = C.rbox(0, 0, 0, L + band_w * 0.9, band_w, z1 - z0, min(0.2, band_w * 0.3), axis="Z")
        b.rotate(V(0, 0, 0), V(0, 0, 1), ang)
        b.translate(V(0.5 * (x1 + x2), 0.5 * (y1 + y2), 0.5 * (z0 + z1)))
        shapes.append(b)
    return shapes


def _swept_groove_pipe(pts_xy, radius, z_center):
    clean = []
    for p in pts_xy:
        if not clean or (abs(p[0] - clean[-1][0]) > 1e-4 or abs(p[1] - clean[-1][1]) > 1e-4):
            clean.append((float(p[0]), float(p[1])))
    if len(clean) > 2 and abs(clean[0][0] - clean[-1][0]) < 1e-4 and abs(clean[0][1] - clean[-1][1]) < 1e-4:
        clean = clean[:-1]
    vecs = [V(x, y, z_center) for x, y in clean]
    wire = Part.makePolygon(vecs + [vecs[0]])
    t0 = V(vecs[1] - vecs[0])
    t0.normalize()
    prof = Part.Wire([Part.makeCircle(radius, vecs[0], t0)])
    return wire.makePipeShell([prof], True, False, 2)


def _yz_prism(pts_yz, x0, length_x):
    pts = [(float(y), float(z)) for y, z in pts_yz]
    clean = [pts[0]]
    for p in pts[1:]:
        if abs(p[0] - clean[-1][0]) > 1e-5 or abs(p[1] - clean[-1][1]) > 1e-5:
            clean.append(p)
    wire = Part.makePolygon([V(a, b, 0.0) for a, b in clean] + [V(clean[0][0], clean[0][1], 0.0)])
    s = Part.Face(wire).extrude(V(0, 0, length_x))
    return C.place_local(s, (x0, 0, 0), (0, 1, 0), (0, 0, 1))


def _xz_prism(pts_xz, y0, dy):
    clean = []
    for x, z in pts_xz:
        p = (float(x), float(z))
        if not clean or abs(p[0] - clean[-1][0]) > 1e-5 or abs(p[1] - clean[-1][1]) > 1e-5:
            clean.append(p)
    if len(clean) > 1 and abs(clean[0][0] - clean[-1][0]) < 1e-5 and abs(clean[0][1] - clean[-1][1]) < 1e-5:
        clean = clean[:-1]
    wire = Part.makePolygon([V(a, y0, b) for a, b in clean] + [V(clean[0][0], y0, clean[0][1])])
    return Part.Face(wire).extrude(V(0.0, float(dy), 0.0))


def build_io_bracket_features(doc, g_io, io):
    ix0 = io["plate_x_front"]
    ix1 = ix0 + io["plate_thickness"]
    ix_len = ix1 - ix0 + 2.0
    bracket = _yz_prism(io["outer_polygon_yz"], ix0, ix1 - ix0)

    port_cuts = []
    for pc in io["port_cutouts_yz"]:
        yw = pc["y_max"] - pc["y_min"]
        zh = pc["z_max"] - pc["z_min"]
        port_cuts.append(C.rbox(0.5 * (ix0 + ix1), pc["y_center"], pc["z_center"], ix1 - ix0 + 1.0, yw, zh, 0.7, axis="X"))

    vent_cuts = []
    for vw in io["vent_windows_yz"]:
        yw = vw["y_max"] - vw["y_min"]
        zh = vw["z_max"] - vw["z_min"]
        rr = min(vw["r"], yw * 0.45, zh * 0.45)
        vent_cuts.append(C.rbox(0.5 * (ix0 + ix1), 0.5 * (vw["y_min"] + vw["y_max"]), 0.5 * (vw["z_min"] + vw["z_max"]), ix1 - ix0 + 1.0, yw, zh, rr, axis="X"))

    boss_keep = []
    io_hole_tools = []
    for sy, sz in io["screws_yz"]:
        boss_keep.append(C.cyl_dir((ix0 - 1.0, sy, sz), (1, 0, 0), 2.95, ix_len + 2.0))
        io_hole_tools.append(C.cyl_dir((ix0 - 0.3, sy, sz), (1, 0, 0), 2.45, 1.05))
        io_hole_tools.append(C.cyl_dir((ix0 - 0.3, sy, sz), (1, 0, 0), 1.05, (ix1 - ix0) + 0.8))

    vents_comp = C.compound(vent_cuts).cut(C.compound(boss_keep)) if vent_cuts else C.box_c(-100, 0, 0, 0.1, 0.1, 0.1)
    bracket = bracket.cut(C.compound(port_cuts + [vents_comp] + io_hole_tools)).removeSplitter()

    # 1:1 bent sheet-metal flange in XZ plane (thickness along Y ~1.1 mm) with 2 outer notches, 1 oval slot and small finger tongue
    fy0 = io.get("flange_y_min", 104.3)
    fyt = io.get("flange_y_thickness", 1.1)
    fyc = fy0 + 0.5 * fyt
    flange_sheet = _xz_prism(io["flange_polygon_xz"], fy0, fyt)

    sx, sz = io["flange_slot_xz_center"]
    sw, sh = io["flange_slot_size_xz"]
    sr = sw * 0.5
    dz_off = max(0.0, (sh - sw) * 0.5)
    slot_parts = [
        C.cyl_dir((sx, fy0 - 1.0, sz - dz_off), (0, 1, 0), sr, fyt + 2.0),
        C.cyl_dir((sx, fy0 - 1.0, sz + dz_off), (0, 1, 0), sr, fyt + 2.0),
        C.box_c(sx, fyc, sz, sw, fyt + 2.0, max(0.1, sh - sw)),
    ]
    oval_slot = slot_parts[0].fuse(slot_parts[1:]).removeSplitter()
    flange_sheet = flange_sheet.cut(oval_slot).removeSplitter()

    # Small offset L-bent EMI spring finger: thin tab standing off flange in +Y with clear air gap behind it
    fbx, fby, fbz, fbdx, fbdy, fbdz = io["finger_tab_bridge_min_size"]
    tpx, tpy, tpz, tpd_x, tpd_y, tpd_z = io["finger_tab_plate_min_size"]
    bridge = C.box_min(fbx, fby, fbz, fbdx, fbdy, fbdz)
    finger_plate = C.box_min(tpx, tpy, tpz, tpd_x, tpd_y, tpd_z)
    finger_tab = bridge.fuse(finger_plate).removeSplitter()

    bracket_all = bracket.fuse(flange_sheet).fuse(finger_tab).removeSplitter()
    if bracket_all.Volume < 1000 or not bracket_all.isValid() or len(bracket_all.Solids) != 1:
        raise RuntimeError("Dual-slot IO bracket fused shape invalid or not single solid: nsol=%d" % len(bracket_all.Solids))

    out = []
    out.append(C.add_feature(doc, g_io, "IO_BracketPlate", "双槽全高 I/O 金属挡板（3 DP + 1 HDMI 冲孔、7 散热窗、6 螺丝沉孔、双钩爪与 1:1 折弯法兰）", bracket_all, (0.80, 0.81, 0.83), spec="Dual-slot full-height nickel bracket: main plate Z 3.5..39.8 mm (36.3 mm wide); 3 DP + 1 HDMI aligned cutouts at Z 5.6..12.8; 7 vent windows; 90-deg bent 1.1 mm sheet flange in XZ plane at Y 104.3..105.4 to X=-13.5 with 2 rectangular outer notches and 4.6x6.6 oval slot hole, plus narrow spring finger tongue to Y=115.6; fork hooks Y=-15.2; exact 193.5 x 138.2 x 39.8 mm envelope", lines=False))
    stamp_txt = T.fit_text_at("5-HP-2-18", 1.6, 0.02, (ix0, 0.9, 13.0), ux=(0, 0, 1), uy=(0, 1, 0), font=T.FONT_TEXT, embed=0.008, target_w=10.0, stretch=True)
    out.append(C.add_feature(doc, g_io, "IO_StampCode_Print", "挡板左侧 5-HP-2-18 浅灰钢印字", stamp_txt, (0.42, 0.43, 0.45), lines=False))

    io_screws = []
    io_crosses = []
    for sy, sz in io["screws_yz"]:
        io_screws.append(C.screw_at((ix0 + 0.22, sy, sz), normal=(-1, 0, 0), head_r=1.95, head_h=0.52, washer_r=0.0, washer_h=0.0, shank_r=0.85, shank_l=0.8, cross=True))
        io_crosses.append(_cross_mark_at((ix0 + 0.22, sy, sz), (-1, 0, 0), arm_len=2.2, w=0.34, protrude=0.04, embed=0.03))
    out.append(C.add_feature(doc, g_io, "IO_BracketScrews", "双槽 I/O 挡板固定十字螺丝（6 颗，沉孔内）", C.compound(io_screws), (0.80, 0.82, 0.85), lines=False))
    out.append(C.add_feature(doc, g_io, "IO_ScrewCrossMarks", "I/O 挡板螺丝十字暗纹", C.compound(io_crosses), (0.22, 0.23, 0.25), lines=False))
    return out


def _cross_mark_at(pos, normal_vec, arm_len=3.2, w=0.42, protrude=0.04, embed=0.03):
    n = V(*normal_vec)
    n.normalize()
    ref = V(1, 0, 0) if abs(n.x) < 0.9 else V(0, 1, 0)
    ux = ref - n * ref.dot(n)
    ux.normalize()
    uy = n.cross(ux)
    zc = 0.5 * (protrude - embed)
    h = protrude + embed
    b1 = C.box_c(0, 0, zc, arm_len, w, h)
    b2 = C.box_c(0, 0, zc, w, arm_len, h)
    s = C.compound([b1, b2])
    return C.place_local(s, pos, (ux.x, ux.y, ux.z), (uy.x, uy.y, uy.z))


def _rot_prism_centered(w, h, z0, h_ext, r, cx, cy, angle_deg):
    s = C.rbox(0, 0, 0, w, h, h_ext, r, axis="Z")
    # rbox extrudes along local Z centered at 0; move local z range to [z0, z0+h_ext] before rotating in XY
    s.translate(V(0, 0, z0 + h_ext * 0.5))
    s.rotate(V(0, 0, 0), V(0, 0, 1), angle_deg)
    s.translate(V(cx, cy, 0))
    return s


def _tri_ring_prism(tri_pts, inset_scale, z0, h):
    # inset_scale < 1 shrinks triangle toward centroid
    cx = sum(p[0] for p in tri_pts) / 3.0
    cy = sum(p[1] for p in tri_pts) / 3.0
    inner = [(cx + (x - cx) * inset_scale, cy + (y - cy) * inset_scale) for x, y in tri_pts]
    outer_s = C.poly_prism(tri_pts, z0, h)
    inner_s = C.poly_prism(inner, z0 - 0.5, h + 1.0)
    return outer_s.cut(inner_s)


def _port_opening_tool(kind, yc, zc, x_start, x_len):
    """Port cutout polygon in YZ plane extruded along +X (ux=(0,1,0), uy=(0,0,1) -> normal +X)."""
    if kind == "DP":
        ow, oh = 11.8, 4.6
        # Single bevel DP style (two chamfered corners for clean cutout)
        pts = [
            (yc - ow * 0.5, zc - oh * 0.5 + 0.7),
            (yc - ow * 0.5 + 0.7, zc - oh * 0.5),
            (yc + ow * 0.5, zc - oh * 0.5),
            (yc + ow * 0.5, zc + oh * 0.5 - 0.7),
            (yc + ow * 0.5 - 0.7, zc + oh * 0.5),
            (yc - ow * 0.5, zc + oh * 0.5),
        ]
    else:
        ow, oh = 10.8, 4.6
        pts = [
            (yc - ow * 0.5, zc - oh * 0.25),
            (yc - ow * 0.5 + 1.2, zc - oh * 0.5),
            (yc + ow * 0.5 - 1.2, zc - oh * 0.5),
            (yc + ow * 0.5, zc - oh * 0.25),
            (yc + ow * 0.5 - 0.7, zc + oh * 0.5),
            (yc - ow * 0.5 + 0.7, zc + oh * 0.5),
        ]
    wire = Part.makePolygon([V(a, b, 0) for a, b in pts] + [V(pts[0][0], pts[0][1], 0)])
    s = Part.Face(wire).extrude(V(0, 0, x_len))
    return C.place_local(s, (x_start, 0, 0), (0, 1, 0), (0, 0, 1))


def build_exterior(doc, root_group, p=None):
    if p is None:
        from params import P as p
    ex = p["exterior"]
    bp = p["backplate"]
    io = p["io_bracket"]
    co = p["cooler"]
    zs = p["z_stack"]

    sx0, sx1 = ex["shroud_x_min"], ex["shroud_x_max"]
    sy0, sy1 = ex["shroud_y_bottom"], ex["shroud_y_top"]
    sz_front = ex["shroud_z_front"]
    bz_th = ex["bezel_thickness_z"]
    bz0 = sz_front - bz_th  # 36.5
    fcx, fcy = ex["fan_center_xy"]
    r_ap = ex["bezel_fan_aperture_r"]

    top = C.make_group(doc, "Exterior_Assembly", "03 金属外框、金属背板与 I/O 挡板 · 星钻白浮雕与 ARGB", parent=root_group, props={
        "CageSpec": "One-piece cast metal outer frame, white matte fine-sparkle powder coat; front stadium fin windows + circular fan bezel; side embossed Mini / iGame chrome text",
        "BackplateSpec": "Metal backplate (white for Mini W), GEFORCE RTX print, MINI deboss, diagonal groove texture, fan-through vent cutouts, 8-pin top cutout, serial sticker, 4 spring screws + 6 perimeter screws",
        "IOSpec": "Dual-slot full-height I/O bracket (card thickness 39.8 mm) with 3x DP 2.1b + 1x HDMI 2.1b and wide ventilation cutouts; no OC button on this Mini W OC",
    })
    g_cage = C.make_group(doc, "Cage_Group", "一体成型白色金属外框与正面浮雕字", parent=top)
    g_topside = C.make_group(doc, "Cage_Group_TopSide", "顶部侧面格栅、MINI ARGB 灯板、GEFORCE RTX 浮雕与 8pin U 形槽", parent=top)
    g_bp = C.make_group(doc, "BP_Group", "白色金属背板（斜纹刻槽、镂空槽、丝印、螺丝、内侧导热垫）", parent=top)
    g_io = C.make_group(doc, "IO_Group", "双槽全高 I/O 金属挡板（3 DP + 1 HDMI 开孔、散热窗、螺丝与折耳）", parent=top)

    # ================= 1. One-piece cast metal cage =================
    # Outer block from Z=2.1 (on backplate inner face) to front face Z=39.8
    outer = C.rbox_min(sx0, sy0, 2.1, sx1 - sx0, sy1 - sy0, sz_front - 2.1, ex["bezel_corner_r"], axis="Z")
    # Hollow interior up to bezel bottom Z=bz0 (36.5)
    inner = C.rbox_min(sx0 + 2.6, sy0 + 2.6, 2.0, (sx1 - sx0) - 5.2, (sy1 - sy0) - 5.2, bz0 - 2.0, 3.5, axis="Z")
    cage = outer.cut(inner)

    # Window cutters on front bezel (left/right windows minus fan circle + central fan circle)
    cut_r = r_ap
    wl_inner_x = ex.get("win_inner_rect_x_left", 69.5)
    wr_inner_x = ex.get("win_inner_rect_x_right", 109.5)
    wl_rect = C.rbox_min(ex["front_win_x_outer_left"], ex["front_win_y_min"], bz0 - 0.5, wl_inner_x - ex["front_win_x_outer_left"], ex["front_win_y_max"] - ex["front_win_y_min"], bz_th + 1.0, ex["front_win_corner_r"], axis="Z")
    wr_rect = C.rbox_min(wr_inner_x, ex["front_win_y_min"], bz0 - 0.5, ex["front_win_x_outer_right"] - wr_inner_x, ex["front_win_y_max"] - ex["front_win_y_min"], bz_th + 1.0, ex["front_win_corner_r"], axis="Z")
    fan_cyl = C.cyl_z(fcx, fcy, bz0 - 1.0, cut_r, bz_th + 2.0)
    wl_cut = wl_rect.cut(fan_cyl)
    wr_cut = wr_rect.cut(fan_cyl)

    # Shallow 0.35 mm recess pockets for front white embossed logos (pocket floor at Z = sz_front - 0.35)
    emb_l = ex["front_emboss_left"]
    emb_r = ex["front_emboss_right"]
    pocket_l = C.rbox_min(emb_l["center_xy"][0] - 3.2, emb_l["center_xy"][1] - (emb_l["str_w"] + 4.4) * 0.5, sz_front - 0.70, 6.4, emb_l["str_w"] + 4.4, 1.70, 0.8, axis="Z")
    pocket_r = C.rbox_min(emb_r["center_xy"][0] - 3.4, emb_r["center_xy"][1] - (emb_r["str_w"] + 4.0) * 0.5, sz_front - 0.70, 6.8, emb_r["str_w"] + 4.0, 1.70, 0.8, axis="Z")

    # Measured stadium perimeter groove (centerline rounded rect, R=16.2) and outer fan trim circle groove at R=56.1
    igx0, igy0, igx1, igy1, igr = ex["inner_stadium_groove_xyxy_r"]
    perim_groove = _ring_centerline_rect(igx0, igy0, igx1, igy1, igr, 0.65, sz_front - 0.28, sz_front + 0.3)
    fan_ring_groove = C.annulus_z(fcx, fcy, sz_front - 0.28, ex["black_ring_line_r"] + 0.25, ex["black_ring_line_r"] - 0.25, 0.58)

    # Tail end rectangular outlet window (+X wall): X from 173 to 182, Y 26..108, Z 5..32.5
    tail_win = C.rbox(178.0, 67.0, 22.2, 10.0, 80.0, 20.8, 2.2, axis="X")

    # IO opening on -X side for bracket & ports: X -2..4, Y 16.5..99.5, Z 2.2..34
    io_open = C.box_min(sx0 - 2.0, 16.5, 2.2, 6.0, 83.0, 32.0)

    # Top side measured 22 + 2 rectangular grille slots through top wall (white ribs between slots stay intact)
    top_pocket_cuts = []
    for sx_slot in ex["top_grille_slot_centers_x"]:
        z_a, z_b = ex["top_grille_z_min"], ex["top_grille_z_max"]
        top_pocket_cuts.append(C.rbox(sx_slot, 121.7, 0.5 * (z_a + z_b), ex["top_grille_slot_w"], 5.4, z_b - z_a, 0.5, axis="Y"))
    # 8pin rounded rectangular pocket cutout through top wall
    p8p = ex["top_8pin_pocket"]
    p8_cut = C.rbox(0.5 * (p8p["x_min"] + p8p["x_max"]), 121.7, 0.5 * (p8p["z_min"] + p8p["z_max"]), p8p["x_max"] - p8p["x_min"], 5.4, p8p["z_max"] - p8p["z_min"], 1.4, axis="Y")
    # Shallow nameplate recess on outer Y=123 face (floor at Y=122.15) carrying MINI light plate and GEFORCE RTX letters
    npr = ex["top_nameplate_recess"]
    npr_cut = C.rbox_min(npr["x_min"], npr["y_floor"], npr["z_min"], npr["x_max"] - npr["x_min"], 125.0 - npr["y_floor"], npr["z_max"] - npr["z_min"], 1.0, axis="Y")

    # Bottom side louver slots flanking PCIe gold tab (avoid gold tab X 44.48..128.78)
    bot_slots = []
    for xx in [7.5, 12.0, 16.5, 21.0, 25.5, 30.0, 34.5, 39.0]:
        s = C.box_c(0, 0, 0, 2.0, 6.0, 23.0, App.Rotation(V(0, 1, 0), 22))
        s.translate(V(xx, 12.7, 18.5))
        bot_slots.append(s)
    for xx in [134.5, 139.0, 143.5, 148.0, 152.5, 157.0, 161.5, 166.0, 170.5]:
        s = C.box_c(0, 0, 0, 2.0, 6.0, 23.0, App.Rotation(V(0, 1, 0), 22))
        s.translate(V(xx, 12.7, 18.5))
        bot_slots.append(s)

    # PCB board insertion slot clearance through inner shroud walls (Z from pcb_back-0.35 to pcb_front+0.85 clears PCB, MLCCs and shoulder labels)
    p_back_z, p_front_z = zs["pcb_back_z"], zs["pcb_front_z"]
    zc0 = p_back_z - 0.35
    zc_h = (p_front_z + 0.85) - zc0
    pcb_slot_clear = C.poly_prism(p["pcb"]["outline_clean_xy"], zc0, zc_h)
    pcb_left_clear = C.box_min(-1.2, 4.0, zc0, 1.6, 115.6, zc_h)
    cage = cage.cut(tuple([wl_cut, wr_cut, fan_cyl, pocket_l, pocket_r, perim_groove, fan_ring_groove, tail_win, io_open, p8_cut, npr_cut, pcb_slot_clear, pcb_left_clear] + top_pocket_cuts + bot_slots), 0.001).removeSplitter()
    C.add_feature(doc, g_cage, "Cage_MetalFrame", "一体成型白色金属外框（细磨砂星钻白漆、双圆角矩形鳍片窗、中央圆环、尾部斜切出风口、底部百叶）", cage, _pc(p, "white_cage"), spec="One-piece die-cast metal cage in matte white finish; 180 mm body length; front bezel top at Z=39.8; left/right stadium windows with circular fan cutout; tail and bottom ventilation openings", lines=False)

    # Inner tail window bevel collar (thin frame accent inside tail opening)
    tail_collar_outer = C.rbox(176.2, 67.0, 22.2, 1.6, 83.0, 23.6, 2.6, axis="X")
    tail_collar_inner = C.rbox(176.2, 67.0, 22.2, 3.0, 79.0, 19.8, 2.0, axis="X")
    tail_collar = tail_collar_outer.cut(tail_collar_inner)
    C.add_feature(doc, g_cage, "Cage_TailVentCollar", "尾部出风口内凹边框压环", tail_collar, (0.88, 0.89, 0.90), lines=False)

    # Front traced geometric Mini / iGame raised letters (white-satin on subtle pocket floor, bottom-to-top reading)
    z_floor_front = sz_front - 0.70
    l_depth_f, l_embed_f = 0.62, 0.05
    txt_left, base_l = T.front_logo_word_local("Mini", emb_l["height"], l_depth_f, embed=l_embed_f, centers_y=emb_l["y_centers"])
    txt_right, base_r = T.front_logo_word_local("iGame", emb_r["height"], l_depth_f, embed=l_embed_f, centers_y=emb_r["y_centers"])
    txt_left = C.place_local(txt_left, (emb_l["center_xy"][0], base_l, z_floor_front), (0, 1, 0), (-1, 0, 0))
    txt_right = C.place_local(txt_right, (emb_r["center_xy"][0], base_r, z_floor_front), (0, 1, 0), (-1, 0, 0))
    C.add_feature(doc, g_cage, "Cage_FrontEmboss_Chrome", "正面左右几何浮雕字：左 Mini、右 iGame（描摹字形、浅白凸起）", C.compound([txt_left, txt_right]), (0.68, 0.71, 0.76), spec="Traced geometric glyph polygons at measured strip centers raised 0.62 mm above pocket floor, top Z=39.72 < 39.8", lines=False)

    # ================= 2. Top side details: MINI light plate, GEFORCE RTX letters, 8pin U collar =================
    # Deep dark inner light-trap backing behind top grille slots (in empty cavity at Y 119.2..119.8, clear of heatpipes Y<=117.3 and shroud wall Y>=120.4)
    gbk_a = C.rbox_min(5.4, 119.2, ex["top_grille_z_min"] - 0.2, 133.2 - 5.4, 0.6, ex["top_grille_z_max"] - ex["top_grille_z_min"] + 0.4, 0.3, axis="Y")
    gbk_b = C.rbox_min(169.0, 119.2, ex["top_grille_z_min"] - 0.2, 177.2 - 169.0, 0.6, ex["top_grille_z_max"] - ex["top_grille_z_min"] + 0.4, 0.3, axis="Y")
    C.add_feature(doc, g_topside, "Cage_TopGrilleDarkBacking", "顶部格栅窗深色内衬吸光板（使散热窗呈深黑背景）", C.compound([gbk_a, gbk_b]), (0.08, 0.09, 0.10), lines=False)

    # MINI frosted light plate & thin light-grey square outline frame on nameplate recess floor (Y_floor = 122.15)
    npr_y = ex["top_nameplate_recess"]["y_floor"]
    mini_t = ex["top_mini"]
    fx0m, fz0m, fx1m, fz1m = mini_t["frame_xz"]
    mcx, mcz = mini_t["center_xz"]
    frame_out = C.rbox(0.5 * (fx0m + fx1m), npr_y + 0.12, 0.5 * (fz0m + fz1m), fx1m - fx0m, 0.24, fz1m - fz0m, 0.5, axis="Y")
    frame_in = C.rbox(0.5 * (fx0m + fx1m), npr_y + 0.12, 0.5 * (fz0m + fz1m), fx1m - fx0m - 0.9, 0.5, fz1m - fz0m - 0.9, 0.4, axis="Y")
    mini_frame_ring = frame_out.cut(frame_in)
    light_plate = C.rbox(mcx, npr_y + 0.075, mcz, fx1m - fx0m - 1.2, 0.15, fz1m - fz0m - 1.2, 0.4, axis="Y")
    C.add_feature(doc, g_topside, "Cage_MINI_ARGB_FrameLine", "顶部 MINI 灯板细方框线", mini_frame_ring, (0.58, 0.61, 0.64), lines=False)
    C.add_feature(doc, g_topside, "Cage_MINI_ARGB_LightPlate", "MINI 灯板柔光面板（奶白磨砂）", light_plate, (0.80, 0.86, 0.83), lines=False)
    mini_argb_txt = T.mini_logo_at(mini_t["cap_h"], depth=0.60, center=(mcx, npr_y + 0.15, mcz), ux=(1, 0, 0), uy=(0, 0, -1), embed=0.03, target_w=mini_t["target_w"])
    C.add_feature(doc, g_topside, "Cage_MINI_ARGB_Letters", "MINI 灯板精确几何字母（柔光白色）", mini_argb_txt, (0.98, 1.0, 0.99), spec="Traced geometric MINI wordmark on frosted light diffuser, raised to Y=122.90 < 123.0 envelope", lines=False)

    # GEFORCE RTX raised bright-silver letters on nameplate recess floor
    gt = ex["top_geforce"]
    geforce_top = T.fit_text_at("GEFORCE RTX", gt["height"], 0.75, (gt["center_xz"][0], npr_y, gt["center_xz"][1]), ux=(1, 0, 0), uy=(0, 0, -1), font=T.FONT_LOGO, embed=0.04, target_w=gt["width"], stretch=True)
    C.add_feature(doc, g_topside, "Cage_Top_GEFORCE_RTX", "顶部侧面 GEFORCE RTX 亮银立体浮雕字", geforce_top, (0.72, 0.76, 0.82), spec="Raised bright-silver GEFORCE RTX on measured nameplate band at Z center ~27.8 (measured from top_mini_argb_lit 2x4 pin homography)", lines=False)

    # White U collar lip around 8pin pocket on outer top face (Y up to 122.90 < 123.0)
    u_left = C.rbox_min(139.6, npr_y, 4.0, 1.2, 0.75, 18.2, 0.4, axis="Y")
    u_right = C.rbox_min(167.9, npr_y, 4.0, 1.2, 0.75, 18.2, 0.4, axis="Y")
    u_base = C.rbox_min(139.6, npr_y, 21.0, 29.5, 0.75, 1.4, 0.4, axis="Y")
    # Note: collar sits proud on solid top surface at Y=123 -> build on Y=123 outward to 122.90? Use recess floor around pocket edges.
    u_left = C.rbox(140.2, npr_y + 0.37, 13.2, 1.2, 0.74, 18.4, 0.4, axis="Y")
    u_right = C.rbox(168.5, npr_y + 0.37, 13.2, 1.2, 0.74, 18.4, 0.4, axis="Y")
    u_base = C.rbox(154.35, npr_y + 0.37, 21.8, 29.5, 0.74, 1.4, 0.4, axis="Y")
    C.add_feature(doc, g_topside, "Cage_8Pin_UCollar", "8pin 供电口 U 形包裹槽框压边", C.compound([u_left, u_right, u_base]), (0.92, 0.92, 0.91), lines=False)

    # ================= 3. Metal backplate =================
    bx0, bx1 = bp["outer_x_min"], bp["outer_x_max"]
    by0, by1 = bp["outer_y_min"], bp["outer_y_max"]
    bz_out = bp["z_outer"]
    bt = bp["thickness"]
    plate = C.rbox_min(bx0, by0, bz_out, bx1 - bx0, by1 - by0, bt, bp["corner_radius"], axis="Z")

    # Pass 1 cuts: holes, counterbores, 8pin top cutout, corner notches
    cut1 = []
    for hx, hy in bp["core_spring_screws_xy"]:
        cut1.append(C.cyl_z(hx, hy, bz_out - 1.0, 2.5, bt + 2.0))           # through hole r=2.5
        cut1.append(C.cyl_z(hx, hy, bz_out - 0.5, 5.2, 1.25))                 # washer counterbore up to Z ~1.5
    for hx, hy in bp["perimeter_screws_xy"]:
        cut1.append(C.cyl_z(hx, hy, bz_out - 1.0, 1.4, bt + 2.0))            # through hole
        cut1.append(C.cyl_z(hx, hy, bz_out - 0.5, 2.6, 1.35))                # counterbore floor at bz_out + 0.85

    cut1.append(C.poly_prism(bp["power_cutout_poly_xy"], bz_out - 1.0, bt + 2.0))
    # Measured low-Y outer edge small step notch at X 166.81..167.82
    cut1.append(C.box_min(166.81, by0 - 0.5, bz_out - 1.0, 1.01, 14.62 - (by0 - 0.5), bt + 2.0))
    plate = plate.cut(C.compound(cut1)).removeSplitter()

    # Pass 2 cuts: outer reference stadium groove, inner home-plate groove, vent slots, MINI deboss
    cut2 = []
    ogx0, ogy0, ogx1, ogy1, ogr = bp["outer_groove_rect_xyxy_r"]
    cut2.append(_ring_centerline_rect(ogx0, ogy0, ogx1, ogy1, ogr, 0.62, bz_out - 0.2, bz_out + 0.22))
    cut2.append(_swept_groove_pipe(bp["inner_groove_filleted_xy"], 0.46, bz_out + 0.22))

    slot_ang = bp["slot_angle_deg"]
    for s in bp["vent_slots"]:
        cx, cy = s["center"]
        L, W = s["length"], s["width"]
        cut2.append(_rot_prism_centered(L, W, bz_out - 1.0, bt + 2.0, min(W * 0.48, 0.85), cx, cy, slot_ang))

    mb = bp["mini_deboss_box"]
    cut_depth_mini = 0.28
    mini_cut_final = T.mini_logo_at(mb["size_xy"][1], depth=cut_depth_mini + 0.05, center=(mb["center"][0], mb["center"][1], bz_out), ux=(1, 0, 0), uy=(0, -1, 0), embed=cut_depth_mini, target_w=mb["size_xy"][0])
    cut2.append(mini_cut_final)
    plate = plate.cut(C.compound(cut2)).removeSplitter()

    # Pass 3: shallow diagonal pressed groove texture inside measured embossed polygon (134.95 deg, pitch 3.48 mm)
    clip_pts = bp["emboss_clip_poly_xy"]
    clip_poly = C.poly_prism(clip_pts, bz_out - 1.0, 3.0)
    groove_tools = []
    ang = math.radians(bp["groove_angle_deg"])
    px_dir, py_dir = -math.sin(ang), math.cos(ang)
    pitch_n = bp["groove_pitch_normal"]
    ref_x, ref_y = 130.0, 65.0
    corners = [(60, 15), (178, 15), (60, 120), (178, 120)]
    ds = [(x - ref_x) * px_dir + (y - ref_y) * py_dir for x, y in corners]
    d = min(ds) - 5.0
    d_max = max(ds) + 5.0
    while d <= d_max:
        bx_p = ref_x + px_dir * d
        by_p = ref_y + py_dir * d
        s = C.box_c(0, 0, 0, 190.0, bp["groove_width"], 0.60)
        s.rotate(V(0, 0, 0), V(0, 0, 1), bp["groove_angle_deg"])
        s.translate(V(bx_p, by_p, bz_out + 0.20))  # spans Z [bz_out-0.10, bz_out+0.50] -> 0.50 mm deep pressed grooves
        s = s.common(clip_poly)
        if not s.isNull() and s.Volume > 0.5:
            groove_tools.append(s)
        d += pitch_n

    if groove_tools:
        plate = plate.cut(C.compound(groove_tools))

    # Clean re-cut ONLY through-holes, counterbores and T-cutout once (grooves & MINI pocket are NOT cut twice -> no split sliver faces)
    recut = []
    for hx, hy in bp["core_spring_screws_xy"]:
        recut.append(C.cyl_z(hx, hy, bz_out - 1.0, 2.5, bt + 2.0))
        recut.append(C.cyl_z(hx, hy, bz_out - 0.5, 5.25, 1.7))
    for hx, hy in bp["perimeter_screws_xy"]:
        recut.append(C.cyl_z(hx, hy, bz_out - 1.0, 1.4, bt + 2.0))
        recut.append(C.cyl_z(hx, hy, bz_out - 0.5, 2.6, 1.35))
    recut.append(C.poly_prism(bp["power_cutout_poly_xy"], bz_out - 1.0, bt + 2.0))
    for s in bp["vent_slots"]:
        cx, cy = s["center"]
        recut.append(_rot_prism_centered(s["length"], s["width"], bz_out - 1.0, bt + 2.0, min(s["width"] * 0.48, 0.85), cx, cy, slot_ang))
    plate = plate.cut(tuple(recut), 0.001).removeSplitter()

    bp_obj = C.add_feature(doc, g_bp, "BP_MetalPlate", "白色金属背板本体（细磨砂漆面、斜切压纹阵列、贯穿散热斜槽、8pin 开槽、MINI 凹刻）", plate, _pc(p, "white_cage"), spec="Painted metal backplate with stadium perimeter groove, 135.7 deg diagonal texture grooves at 3.33 mm pitch, cut-through diagonal vent slots, 8-pin cable cutout on top edge, recessed MINI logo", lines=True)
    bp_obj.ViewObject.DisplayMode = "Shaded"
    bp_obj.ViewObject.LineColor = (0.78, 0.80, 0.82)
    bp_obj.ViewObject.LineWidth = 1.0
    # Inlay sits on pocket floor (bz_out + cut_depth_mini) and outer face is 0.04 mm below bz_out (no floating)
    mini_inlay = T.mini_logo_at(mb["size_xy"][1], depth=cut_depth_mini, center=(mb["center"][0], mb["center"][1], bz_out + cut_depth_mini), ux=(1, 0, 0), uy=(0, -1, 0), embed=0.04, target_w=mb["size_xy"][0])
    C.add_feature(doc, g_bp, "BP_MINI_DebossInlay", "背板 MINI 精确凹刻嵌字（与凹槽齐平微沉）", mini_inlay, (0.80, 0.82, 0.85), lines=False)

    # Backplate inner memory thermal pads (Z from backplate inner face bz_out+bt to back memory inner face pcb_back_z - mem_h)
    bp_inner_z = bz_out + bt
    mem_back_inner_z = zs["pcb_back_z"] - p["memory_height"]
    ipads = []
    for ip in bp["inner_pads"]:
        cx, cy = ip["center"]
        wx, hy = ip["size_xy"]
        t = mem_back_inner_z - bp_inner_z
        if t > 0.1:
            ipads.append(C.rbox(cx, cy, bp_inner_z + t * 0.5, wx, hy, t, 0.5, axis="Z"))
    C.add_feature(doc, g_bp, "BP_InnerMemoryPads", "背板内侧显存导热垫 ×4（对应背面 4 颗 GDDR7）", C.compound(ipads), _pc(p, "thermal_pad"), spec="4 thermal pads on backplate inner surface cooling backside memory chips (positions from registered backplate inner photo expw_21)", lines=False)

    # Backplate silkscreen GEFORCE RTX + TM (on outer face bz_out, normal -Z, ux=+X, uy=-Y)
    gb = bp["geforce_box"]
    rb = bp["rtx_box"]
    g1 = T.fit_text_at(gb["text"], gb["size_xy"][1], 0.04, (gb["center"][0], gb["center"][1], bz_out), ux=(1, 0, 0), uy=(0, -1, 0), font=T.FONT_TEXT, embed=0.02, target_w=gb["size_xy"][0], stretch=True)
    g2 = T.fit_text_at(rb["text"], rb["size_xy"][1], 0.04, (rb["center"][0], rb["center"][1], bz_out), ux=(1, 0, 0), uy=(0, -1, 0), font=T.FONT_TEXT, embed=0.02, target_w=rb["size_xy"][0], stretch=True)
    g3 = T.fit_text_at("TM", 1.7, 0.04, (bp["tm_pos"][0], bp["tm_pos"][1], bz_out), ux=(1, 0, 0), uy=(0, -1, 0), font=T.FONT_TEXT, embed=0.02)
    C.add_feature(doc, g_bp, "BP_GEFORCE_RTX_Print", "背板 GEFORCE RTX 浅灰丝印", C.compound([g1, g2, g3]), (0.66, 0.68, 0.70), spec="Light grey GEFORCE RTX two-line silkscreen print on backplate outer surface (TM on RTX line)", lines=False)

    # Barcode serial sticker (black glossy label with white barcode bars and exact text read from photo)
    sb = bp["sticker_box"]
    scx = 0.5 * (sb["x_min"] + sb["x_max"])
    scy = 0.5 * (sb["y_min"] + sb["y_max"])
    sw = sb["x_max"] - sb["x_min"]
    sh = sb["y_max"] - sb["y_min"]
    bst = C.rbox(scx, scy, bz_out - 0.07, sw, sh, 0.14, 0.6, axis="Z")
    C.add_feature(doc, g_bp, "BP_SerialSticker", "背板黑色序列号/条码贴纸", bst, (0.16, 0.16, 0.17), lines=False)
    # White text & barcode bars on outer (-Z) face of sticker (sticker outer face at Z = bz_out - 0.14)
    z_stk_out = bz_out - 0.14
    # ux=+X, uy=(0,-1,0) so text normal -Z and reads correctly when gold fingers up
    bars = []
    # Full-width barcode band between top model line and bottom SN line (as in photo)
    bx_cur = sb["x_min"] + 2.2
    i_bar = 0
    while bx_cur < sb["x_max"] - 2.4:
        bw_b = 0.28 if (i_bar % 3) else 0.56
        bars.append(C.box_c(bx_cur, scy - 0.2, z_stk_out + 0.005, bw_b, 3.2, 0.02))
        bx_cur += bw_b + (0.34 if i_bar % 2 else 0.55)
        i_bar += 1
    t_line1 = T.fit_text_at("iGame GeForce RTX 5060 Ti Mini W OC 16GB", 1.05, 0.02, (scx, sb["y_min"] + 1.75, z_stk_out), ux=(1, 0, 0), uy=(0, -1, 0), font=T.FONT_TEXT, embed=0.008, target_w=sw - 3.2, stretch=True)
    t_sn = T.fit_text_at("SN: 8D02K04BPXY0006", 1.2, 0.02, (sb["x_min"] + 13.8, sb["y_max"] - 1.75, z_stk_out), ux=(1, 0, 0), uy=(0, -1, 0), font=T.FONT_TEXT, embed=0.008, target_w=23.5, stretch=True)
    t_num = T.fit_text_at("1286", 1.25, 0.02, (sb["x_max"] - 4.8, sb["y_max"] - 1.75, z_stk_out), ux=(1, 0, 0), uy=(0, -1, 0), font=T.FONT_TEXT, embed=0.008, target_w=4.8, stretch=True)
    C.add_feature(doc, g_bp, "BP_SerialSticker_Print", "条码贴纸白色条码与型号/SN 文字", C.compound(bars + [t_line1, t_sn, t_num]), _pc(p, "sticker_white"), lines=False)

    # Backplate screws: counterbored black ring + silver Phillips heads; dark cross inlays visible
    washers = []
    spring_heads = []
    bp_crosses = []
    for hx, hy in bp["core_spring_screws_xy"]:
        washers.append(C.annulus_z(hx, hy, 0.35, 5.0, 3.35, 1.35))
        spring_heads.append(C.screw_at((hx, hy, 0.04), normal=(0, 0, -1), head_r=3.25, head_h=1.55, washer_r=0.0, washer_h=0.0, shank_r=1.25, shank_l=1.4, cross=True))
        bp_crosses.append(_cross_mark_at((hx, hy, 0.04), (0, 0, -1), arm_len=3.4, w=0.46, protrude=0.04, embed=0.03))
    C.add_feature(doc, g_bp, "BP_CoreSpringWashers", "核心弹簧螺丝黑色垫圈 ×4（沉孔内）", C.compound(washers), (0.16, 0.17, 0.18), lines=False)
    C.add_feature(doc, g_bp, "BP_CoreSpringScrews", "核心弹簧固定银色十字螺丝 ×4", C.compound(spring_heads), _pc(p, "chrome"), lines=False)

    p_screws = []
    for px, py in bp["perimeter_screws_xy"]:
        p_screws.append(C.screw_at((px, py, bz_out + 0.24), normal=(0, 0, -1), head_r=2.05, head_h=0.61, washer_r=0.0, washer_h=0.0, shank_r=0.95, shank_l=1.2, cross=True))
        bp_crosses.append(_cross_mark_at((px, py, bz_out + 0.24), (0, 0, -1), arm_len=2.4, w=0.36, protrude=0.04, embed=0.03))
    C.add_feature(doc, g_bp, "BP_PerimeterScrews", "背板周边固定十字螺丝 ×6（沉孔内）", C.compound(p_screws), (0.78, 0.80, 0.83), lines=False)
    C.add_feature(doc, g_bp, "BP_ScrewCrossMarks", "背板全部螺丝清晰十字凹槽暗纹", C.compound(bp_crosses), (0.20, 0.21, 0.23), lines=False)

    # Triangle iGame badge: raised bevel ring + flush traced iGame emblem inside triangle
    tri = bp["badge_tri_xy"]
    tri_ring = _tri_ring_prism(tri, 0.80, bz_out - 0.40, 0.48)
    tcx = sum(pt[0] for pt in tri) / 3.0
    tcy = sum(pt[1] for pt in tri) / 3.0
    emblem = T.igame_emblem_local(10.6, depth=0.48, embed=0.0, include_inner_ring=False, include_outer_ring=False)
    emblem = C.place_local(emblem, (tcx - 0.3, tcy, bz_out + 0.08), (1, 0, 0), (0, -1, 0))
    C.add_feature(doc, g_bp, "BP_TriangleBadge", "背板立体三角形边框与精确 iGame 徽标", C.compound([tri_ring, emblem]), (0.70, 0.73, 0.77), spec="Raised triangular bevel frame flush-topped with traced iGame emblem inside, positioned left of vent slot column per homography", lines=False)

    # ================= 4. Dual-slot full-height I/O bracket =================
    build_io_bracket_features(doc, g_io, io)
    NFA.trim_fan_stator_to_pocket(doc)

    doc.recompute()

    def collect_objs(g):
        out = []
        for ch in g.Group:
            out.append(ch)
            if hasattr(ch, "Group"):
                out.extend(collect_objs(ch))
        return out

    all_objs = collect_objs(top)
    feats = [o for o in all_objs if o.TypeId == "Part::Feature"]
    invalid = [o.Name for o in feats if o.Shape.isNull() or not o.Shape.isValid() or len(o.Shape.Solids) == 0]
    nsolids = sum(len(o.Shape.Solids) for o in feats)
    if invalid:
        raise RuntimeError("Exterior module produced invalid shapes: " + ", ".join(invalid))

    comp = C.compound([o.Shape for o in feats])
    bb = comp.BoundBox
    return {
        "group": top.Name,
        "object_count": len(feats),
        "solid_count": nsolids,
        "invalid_count": len(invalid),
        "bbox": [round(bb.XMin, 2), round(bb.YMin, 2), round(bb.ZMin, 2), round(bb.XMax, 2), round(bb.YMax, 2), round(bb.ZMax, 2)],
    }
