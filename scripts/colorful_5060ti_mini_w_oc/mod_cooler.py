# -*- coding: utf-8 -*-
"""Cooler (coldplate, thermal pads, 4x6mm heatpipes, fin stacks) and 95mm 7-blade ring fan.

All object names prefixed 'Cool_' or 'Fan_' to avoid cross-module collisions.
Coordinates follow params.P frame:
  X=0 PCB left edge toward tail; Y=0 gold finger bottom tip upward; Z=0 backplate outer face toward fan.
"""

import math
import FreeCAD as App
import Part
from FreeCAD import Vector as V

import common as C
import text_util as T


def p_color(p, key):
    return C.COL.get(key, (0.5, 0.5, 0.5))


def _window_profile_prism(x_a, x_b, y_min, y_max, r, z0, z1, fan_cx, fan_cy, cut_r):
    rect = C.rbox_min(x_a, y_min, z0, x_b - x_a, y_max - y_min, z1 - z0, r, axis="Z")
    cyl = C.cyl_z(fan_cx, fan_cy, z0 - 1.0, cut_r, (z1 - z0) + 2.0)
    return rect.cut(cyl)


def _cyl_between(p1, p2, r):
    v1, v2 = V(*p1), V(*p2)
    d = V(v2 - v1)
    dn = V(d)
    dn.normalize()
    return Part.makeCylinder(r, d.Length, v1, dn)


def analytic_upipe(x1, x2, loop_side, y_c, y_start1, y_start2, z_c, d=6.0, R_b=10.0):
    """Exact analytic U-shaped heatpipe from cylinders and quarter-tori (no BSpline sweep artifacts)."""
    r = d * 0.5
    parts = []
    if loop_side == "high":
        yt = y_c - R_b
        parts.append(_cyl_between((x1, y_start1, z_c), (x1, yt, z_c), r))
        parts.append(_cyl_between((x2, y_start2, z_c), (x2, yt, z_c), r))
        parts.append(_cyl_between((x1 + R_b, y_c, z_c), (x2 - R_b, y_c, z_c), r))
        tL = Part.makeTorus(R_b, r, V(x1 + R_b, yt, z_c), V(0, 0, 1), 0, 360, 90)
        tL.rotate(V(x1 + R_b, yt, z_c), V(0, 0, 1), 90.0)
        tR = Part.makeTorus(R_b, r, V(x2 - R_b, yt, z_c), V(0, 0, 1), 0, 360, 90)
        tR.rotate(V(x2 - R_b, yt, z_c), V(0, 0, 1), 0.0)
    else:
        yt = y_c + R_b
        parts.append(_cyl_between((x1, yt, z_c), (x1, y_start1, z_c), r))
        parts.append(_cyl_between((x2, yt, z_c), (x2, y_start2, z_c), r))
        parts.append(_cyl_between((x1 + R_b, y_c, z_c), (x2 - R_b, y_c, z_c), r))
        tL = Part.makeTorus(R_b, r, V(x1 + R_b, yt, z_c), V(0, 0, 1), 0, 360, 90)
        tL.rotate(V(x1 + R_b, yt, z_c), V(0, 0, 1), 180.0)
        tR = Part.makeTorus(R_b, r, V(x2 - R_b, yt, z_c), V(0, 0, 1), 0, 360, 90)
        tR.rotate(V(x2 - R_b, yt, z_c), V(0, 0, 1), 270.0)
    s = parts[0]
    for q in parts[1:] + [tL, tR]:
        s = s.fuse(q)
    return s.removeSplitter()


def _fan_strut(cx, cy, angle_deg, r_inner, r_outer, z0, z1, width):
    # Local strut along +X from r_inner to r_outer, width in Y, height Z
    length = r_outer - r_inner
    s = C.box_min(r_inner, -width * 0.5, z0, length, width, z1 - z0)
    # Cut 2 small rectangular lightening slots near outer end (like fan rear struts in photos)
    slots = []
    for rr in (r_outer - 6.5, r_outer - 3.2):
        slots.append(C.box_c(rr, 0, 0.5 * (z0 + z1), 1.5, width * 0.45, (z1 - z0) + 2.0))
    s = s.cut(C.compound(slots))
    s.rotate(V(0, 0, 0), V(0, 0, 1), angle_deg)
    s.translate(V(cx, cy, 0))
    return s


def build_cooler(doc, root_group, p=None):
    if p is None:
        from params import P as p
    zs = p["z_stack"]
    co = p["cooler"]
    fa = p["fan"]
    z_front_pcb = zs["pcb_front_z"]
    die_top_z = zs["gpu_die_top_z"]
    m_top_z = z_front_pcb + p["memory_height"]

    top = C.make_group(doc, "Cooler_Assembly", "02 散热模组与 95mm 七叶环型风扇 · 4×6mm 热管 / 镀镍铜底 / 回流焊鳍片", parent=root_group, props={
        "CoolerDesign": "Vortex cooler (旋涡散热器): nickel-plated copper baseplate, 4x 6mm heatpipes, reflow-soldered fin stack, exposed secondary fin windows",
        "FanSpec": "95 mm class ring fan: 7 swept blades connected by outer blade-tip ring, dual ball bearing, 4 rear stator struts, iGame logo hub sticker",
        "ThermalPads": "Front memory pads (M1-M4), DrMOS long pad, R10 inductor pad strip, right memory VRM pad",
    })
    g_base = C.make_group(doc, "Cool_Group_Baseplate", "镀镍铜底座、裸铜接触块与导热垫", parent=top)
    g_hp = C.make_group(doc, "Cool_Group_Heatpipes", "4 根 6mm 镀镍热管（回流焊穿鳍）", parent=top)
    g_fins = C.make_group(doc, "Cool_Group_Fins", "主散热鳍片组与正面外露第二层鳍片", parent=top)
    g_fan = C.make_group(doc, "Fan_Group_95mm", "95mm 七叶环型风扇 · 叶尖圆环 / 定子外环 / 后支架 / iGame 铭牌", parent=top)

    # ---------------- 1. Coldplate baseplate, copper boss & VRM shelves ----------------
    bz0, bz1 = co["baseplate_z_bottom"], co["baseplate_z_top"]
    bx0, bx1 = co["baseplate_x_min"], co["baseplate_x_max"]
    by0, by1 = co["baseplate_y_min"], co["baseplate_y_max"]
    plate = C.rbox_min(bx0, by0, bz0, bx1 - bx0, by1 - by0, bz1 - bz0, 3.5, axis="Z")

    # Rounded spring-screw boss ears on coldplate perimeter (left two protrude past plate edge as in photo)
    ear_parts = []
    for hx, hy in p["pcb"]["core_spring_holes"]:
        ear_parts.append(C.cyl_z(hx, hy, bz0, 5.3, bz1 - bz0))
    plate = plate.fuse(C.compound(ear_parts)).removeSplitter()

    # Square window for bare copper contact block
    cw_x, cw_y = co["copper_contact_size"]
    ccx, ccy = co["copper_contact_center"]
    win_cut = C.box_c(ccx, ccy, 0.5 * (bz0 + bz1), cw_x + 0.3, cw_y + 0.3, (bz1 - bz0) + 4.0)

    # 4 core spring screw clearance holes through coldplate
    spring_tools = []
    for hx, hy in p["pcb"]["core_spring_holes"]:
        spring_tools.append(C.cyl_z(hx, hy, bz0 - 1.0, 2.05, (bz1 - bz0) + 2.0))
        spring_tools.append(C.cyl_z(hx, hy, bz0 - 0.5, 3.1, 1.2))

    # Right memory VRM Q-MOSFET contact shelf (bottom Z=10.0 above R20 inductor tops 9.7) fused into main nickel plate
    qshelf_z0 = 10.0
    q_shelf_low = C.rbox_min(139.8, 51.8, qshelf_z0, 149.0 - 139.8, 71.4 - 51.8, bz1 - qshelf_z0, 0.8, axis="Z")
    q_shelf_bridge = C.rbox_min(132.5, 55.5, qshelf_z0, 140.2 - 132.5, 68.5 - 55.5, bz1 - qshelf_z0, 0.8, axis="Z")

    base_nickel = plate.removeSplitter()
    for _st in [win_cut] + spring_tools:
        base_nickel = base_nickel.cut(_st)
    base_nickel = base_nickel.removeSplitter()

    # Bare copper contact block (bottom at die_top_z = 8.2)
    copper_block = C.rbox(ccx, ccy, 0.5 * (die_top_z + bz1), cw_x, cw_y, bz1 - die_top_z, 0.4, axis="Z")

    C.add_feature(doc, g_base, "Cool_NickelBaseplate", "镀镍底座盖板（含弹簧孔圆耳，主体 X 70.6..133.5）", base_nickel, (0.86, 0.88, 0.90), spec="Nickel-plated coldplate base cover with spring screw ears (measured outline X 70.6..133.5, Y 23..100 from expw_18); left of Q pad is bare fins as in teardown", lines=False)
    C.add_feature(doc, g_base, "Cool_RightVRMContactTab", "右侧显存 MOS 导热接触台（压在 Q 导热垫上方，左侧无桥颈）", q_shelf_low, (0.86, 0.88, 0.90), lines=False)
    C.add_feature(doc, g_base, "Cool_CopperContactBlock", "GPU 核心裸铜接触块（底面 Z=8.20 贴合 die）", copper_block, p_color(p, "copper_bright"), spec="Exposed bare copper/champagne-nickel contact pad on nickel baseplate (measured ~32.5x32.2 mm square window), bottom flush on GB206 die top at Z=8.2", lines=False)

    # Left Dr.MOS vertical contact bar + lowered boss (measured bar X 30.8..36.9, Y 24.5..107.5 on expw_18)
    vb = co["vrm_contact_bar"]
    phase_ys = p["vrm"]["core_phase_ys"]
    boss_y0 = min(phase_ys) - 4.4
    boss_y1 = max(phase_ys) + 4.4
    vbar_up = C.rbox_min(vb["x_min"], vb["y_min"], vb["z_bar_bottom"], vb["x_max"] - vb["x_min"], vb["y_max"] - vb["y_min"], bz1 - vb["z_bar_bottom"], 0.8, axis="Z")
    vbar_boss = C.rbox_min(vb["x_min"], boss_y0, vb["z_boss_bottom"], vb["x_max"] - vb["x_min"], boss_y1 - boss_y0, vb["z_bar_bottom"] + 0.2 - vb["z_boss_bottom"], 0.5, axis="Z")
    vbar_solid = vbar_up.fuse(vbar_boss).removeSplitter()
    C.add_feature(doc, g_base, "Cool_VRMContactBar", "左侧核心供电 Dr.MOS 散热压条与接触凸台", vbar_solid, (0.87, 0.89, 0.91), spec="Nickel VRM contact bar measured at X 30.8..36.9 spanning Y 24.5..107.5 with lowered boss pressing 6 thermal pads onto SiC653A DrMOS (R10 inductors have no pad, verified from expw_18)", lines=False)

    # Fin-end folded flange bars & measured white L-bracket tab on fin underside (Z 12.5..13.45 just below fin bottom 13.5)
    fb_z0, fb_z1 = 12.5, 13.45
    flanges = [
        C.rbox_min(8.2, 25.0, fb_z0, 5.0, 87.0, fb_z1 - fb_z0, 0.4, axis="Z"),
        C.rbox_min(168.3, 25.0, fb_z0, 5.0, 87.0, fb_z1 - fb_z0, 0.4, axis="Z"),
    ]
    tab = C.rbox_min(123.5, 99.0, fb_z0, 145.0 - 123.5, 108.5 - 99.0, fb_z1 - fb_z0, 1.0, axis="Z")
    tab_ear = C.cyl_z(130.5, 111.2, fb_z0, 3.6, fb_z1 - fb_z0)
    tab_hole = C.cyl_z(130.5, 111.2, fb_z0 - 0.5, 1.6, (fb_z1 - fb_z0) + 1.0)
    tab_all = tab.fuse(tab_ear).cut(tab_hole).removeSplitter()
    C.add_feature(doc, g_base, "Cool_FinEndFlangesAndTab", "鳍片端部折边压条与尾部侧固定金属片（带圆孔耳）", C.compound(flanges + [tab_all]), (0.90, 0.91, 0.93), spec="Folded fin-end flange strips at X 8.2..13.2 and 168.3..173.3 plus measured white bracket tab X 123.5..145 Y 99..108.5 with mounting ear", lines=False)

    # Thermal pads (all bridge exactly from component top Z to cooler contact surface Z -> zero interpenetration)
    pads = []
    # M1 & M2 front memory pads: measured continuous long pad with narrow ~0.6mm seam at Y=58.8 (X 115.3..130.8)
    for cy_p, h_p in [(50.5, 16.0), (66.3, 14.4)]:
        t = bz0 - m_top_z
        pads.append(C.rbox(123.1, cy_p, m_top_z + t * 0.5, 15.5, h_p, t, 0.4, axis="Z"))
    # M3/M4 memory block: wide left (over M3) + narrow middle + wide right (over M4), seams at measured X 93.2 / 98.7
    for x_a, x_b in [(79.8, 93.2), (93.6, 98.3), (98.7, 111.6)]:
        t = bz0 - m_top_z
        pads.append(C.rbox(0.5 * (x_a + x_b), 88.1, m_top_z + t * 0.5, x_b - x_a, 16.2, t, 0.3, axis="Z"))
    # 6 Dr.MOS thermal pads centered on each phase chip top (narrow 0.45mm emboss seams)
    d_top_z = z_front_pcb + p["vrm"]["core_drmos_h"]
    dz_boss = vb["z_boss_bottom"]
    dt = dz_boss - d_top_z
    dx_pad = p["vrm"]["core_drmos_x"]
    for yc_p in phase_ys:
        pads.append(C.rbox(dx_pad, yc_p, d_top_z + dt * 0.5, 6.2, 8.1, dt, 0.35, axis="Z"))
    # Right Q-MOSFET continuous pad (audit measured center (144.7, 61.4), 7.8 x 17.8 mm)
    mos_top = z_front_pcb + p["vrm"]["mem_mosfet_h"]
    qt = qshelf_z0 - mos_top
    pads.append(C.rbox(144.7, 61.4, mos_top + qt * 0.5, 7.8, 17.8, qt, 0.4, axis="Z"))

    C.add_feature(doc, g_base, "Cool_FrontThermalPads", "正面导热硅脂垫组（Dr.MOS 6 分段垫、M1/M2 双垫、M3/M4 三段垫、右侧 MOS 双垫）", C.compound(pads), (0.73, 0.79, 0.80), spec="Silicone thermal pads measured from expw_18 pixel segmentation bridging exact component top Z to cooler contact surfaces", lines=False)

    # Coldplate underside QR label (measured X 75.5..89.5, Y 23.5..38.0 near left spring ear) + silkscreen model code on nickel
    qr_p = C.rbox(82.5, 30.75, bz0 - 0.03, 14.0, 14.5, 0.06, 0.4, axis="Z")
    qr_hole_cut = C.cyl_z(p["pcb"]["core_spring_holes"][2][0], p["pcb"]["core_spring_holes"][2][1], bz0 - 0.5, 3.3, 1.2)
    qr_p = qr_p.cut(qr_hole_cut)
    C.add_feature(doc, g_base, "Cool_BaseLabelSticker", "底座二维码白色贴纸", qr_p, p_color(p, "sticker_white"), lines=False)
    lbl_marks = []
    # QR-like dark modules on upper part of label (viewed from -Z, ux=+X, uy=-Y)
    for ix in range(12):
        for iy in range(11):
            edge = ix in (0, 1, 2, 9, 10, 11) and iy in (0, 1, 2, 8, 9, 10)
            if edge or ((ix * 5 + iy * 7 + ix * iy) % 7 < 3):
                lx = 77.0 + ix * 0.9
                ly = 25.2 + iy * 0.9
                if math.hypot(lx - p["pcb"]["core_spring_holes"][2][0], ly - p["pcb"]["core_spring_holes"][2][1]) > 3.6:
                    lbl_marks.append(C.box_c(lx, ly, bz0 - 0.065, 0.82, 0.82, 0.02))
    lbl_marks.append(T.fit_text_at("2512010011", 1.45, 0.02, (83.5, 36.8, bz0 - 0.06), ux=(1, 0, 0), uy=(0, -1, 0), font=T.FONT_TEXT, embed=0.005, target_w=12.6, stretch=True))
    lbl_marks.append(T.fit_text_at("N-S91H4-50-PS-04", 1.45, 0.02, (105.5, 24.9, bz0), ux=(1, 0, 0), uy=(0, -1, 0), font=T.FONT_TEXT, embed=0.015, target_w=21.0, stretch=True))
    lbl_marks.append(T.fit_text_at("CM  20251211", 1.35, 0.02, (103.0, 27.3, bz0), ux=(1, 0, 0), uy=(0, -1, 0), font=T.FONT_TEXT, embed=0.015, target_w=14.5, stretch=True))
    C.add_feature(doc, g_base, "Cool_BaseLabel_Print", "底座标签二维码、序列号与 N-S91H4-50-PS-04 印刷字", C.compound(lbl_marks), (0.18, 0.18, 0.19), lines=False)

    # ---------------- 2. Heatpipes (4 x 6mm) ----------------
    # 4 measured U-pipes on two Z layers (0.4 mm vertical separation between layers -> zero pipe-pipe collision).
    # U-bend outer envelopes & straight leg X positions measured from calibrated expw_18 underside photo.
    fin_ya = co.get("fin_stack_y_min", 25.5)
    fin_yb = co.get("fin_stack_y_max", 111.8)
    # (x1, x2, loop_side, y_c_centerline_corner, y_end1, y_end2, z_center, bend_radius)
    hp_specs_a = [
        (50.3, 88.2, "high", 113.7, 23.5, 23.5, 16.8, 12.0),
        (100.0, 154.5, "high", 114.3, 24.0, 93.5, 23.4, 12.0),
        (35.5, 85.0, "low", 22.6, 101.0, 101.0, 23.4, 11.0),
        (114.0, 126.0, "low", 24.4, 100.5, 100.5, 16.8, 5.0),
    ]
    hp_shapes = []
    hp_cut_shapes = []
    for x1, x2, side, yc, ys1, ys2, zc, rb in hp_specs_a:
        hp = analytic_upipe(x1, x2, side, yc, ys1, ys2, zc, co["heatpipe_diameter"], rb)
        if not hp.isValid() or len(hp.Solids) != 1:
            raise RuntimeError("Analytic U heatpipe invalid")
        hp_shapes.append(hp)
        hp_cut_shapes.append(analytic_upipe(x1, x2, side, yc, ys1, ys2, zc, co["heatpipe_diameter"] + 0.6, rb))
    # Verify pairwise pipe non-interference
    for _i in range(len(hp_shapes)):
        for _j in range(_i + 1, len(hp_shapes)):
            if hp_shapes[_i].common(hp_shapes[_j]).Volume > 1e-3:
                raise RuntimeError(f"Heatpipes {_i} and {_j} interpenetrate")

    C.add_feature(doc, g_hp, "Cool_Heatpipes_4x6mm", "4 根 6mm 镀镍热管（两 U 弯靠底侧高 Y、两 U 弯靠金手指侧低 Y，双层高度穿鳍回流焊）", C.compound(hp_shapes), (0.86, 0.88, 0.91), spec="4 x 6.0 mm nickel-plated heatpipes with measured U-bend envelopes (low-Y outer 19.6/21.4 mm, high-Y outer 116.7/117.3 mm) on two non-intersecting Z layers 16.8 and 23.2 mm", lines=True)

    # ---------------- 3. Main fin stack (XZ plane plates stacked along Y) ----------------
    fx0, fx1 = co["fin_x_min"], co["fin_x_max"]
    fz0, fz1 = co["fin_z_min"], co["fin_z_max"]
    pitch = co["fin_pitch"]
    ft = co["fin_thickness"]
    n_fins = int((fin_yb - fin_ya) / pitch) + 1

    fin_proto = C.rbox(0, 0, 0, fx1 - fx0, ft, fz1 - fz0, 0.9, axis="Y")
    fins = []
    for i in range(n_fins):
        yy = fin_ya + i * pitch
        f = fin_proto.copy()
        f.translate(V(0.5 * (fx0 + fx1), yy, 0.5 * (fz0 + fz1)))
        fins.append(f)
    fin_comp = C.compound(fins)

    fcx, fcy = fa["center_xy"]
    wz0, wz1 = co["front_sec_fin_z_min"], co["front_sec_fin_z_max"]
    r_ap = p["exterior"]["bezel_fan_aperture_r"]
    wl_in = p["exterior"]["win_inner_rect_x_left"]
    wr_in = p["exterior"]["win_inner_rect_x_right"]
    yw0, yw1 = p["exterior"]["front_win_y_min"], p["exterior"]["front_win_y_max"]
    rw = p["exterior"]["front_win_corner_r"]
    xw_l = p["exterior"]["front_win_x_outer_left"]
    xw_r = p["exterior"]["front_win_x_outer_right"]

    # Window wells: main fins recessed down to wcut_z inside window profiles so secondary louvers have deep dark channels
    wcut_z = co.get("win_main_fin_cut_z", 26.4)
    win_well_l = _window_profile_prism(xw_l, wl_in, yw0, yw1, rw, wcut_z, fz1 + 1.0, fcx, fcy, r_ap)
    win_well_r = _window_profile_prism(wr_in, xw_r, yw0, yw1, rw, wcut_z, fz1 + 1.0, fcx, fcy, r_ap)

    # Two middle white stiffener bars on fin top (measured at X~61.5 and X~109.5), below fan struts Z=26.7
    top_bars = [
        C.rbox(61.5, 66.0, 0.5 * (25.6 + 26.35), 3.6, 60.0, 26.35 - 25.6, 0.25, axis="Z"),
        C.rbox(109.5, 66.0, 0.5 * (25.6 + 26.35), 3.6, 60.0, 26.35 - 25.6, 0.25, axis="Z"),
    ]
    top_bar_cuts = [
        C.rbox(61.5, 66.0, 0.5 * (25.4 + fz1 + 1.0), 4.0, 60.4, (fz1 + 1.0) - 25.4, 0.3, axis="Z"),
        C.rbox(109.5, 66.0, 0.5 * (25.4 + fz1 + 1.0), 4.0, 60.4, (fz1 + 1.0) - 25.4, 0.3, axis="Z"),
    ]

    fan_recess = C.cyl_z(fcx, fcy, co["fan_fin_recess_z_below"], co["fan_fin_recess_r"], (fz1 - co["fan_fin_recess_z_below"]) + 4.0)
    p8_clear = C.rbox_min(143.5, 100.0, fz0 - 1.0, 24.0, 18.0, 5.5, 1.5, axis="Z")
    fan_floor_cutter = C.cyl_z(fcx, fcy, 26.4, 54.3, (fz1 - 26.4) + 2.0).common(C.box_min(fx0, fin_ya, 26.0, fx1 - fx0, fin_yb - fin_ya, (fz1 - 26.4) + 3.0))
    fin_comp = fin_comp.cut(tuple(hp_cut_shapes + top_bar_cuts + [win_well_l, win_well_r, fan_recess, p8_clear, fan_floor_cutter]), 0.001).removeSplitter()
    if not fin_comp.isValid() or not fin_comp.Solids:
        raise RuntimeError("Main fin stack invalid after multi-tool fuzzy cut")

    C.add_feature(doc, g_fins, "Cool_MainFinStack", f"主散热鳍片组 · 平行 XZ 沿 Y 叠片（{n_fins} 片，节距 {pitch}mm，含热管通道、风扇圆弧让位与正面窗井）", fin_comp, p_color(p, "fin_silver"), spec=f"{n_fins} aluminium/nickel fins in XZ planes stacked along Y over measured span Y {fin_ya}..{fin_yb}, thickness {ft} mm pitch {pitch} mm, heatpipe channels and fan circular recess cut through", lines=False)
    C.add_feature(doc, g_fins, "Cool_TopWhiteStiffenerBars", "鳍片顶面两条白色加强压条（X≈61.5 与 X≈109.5）", C.compound(top_bars), (0.91, 0.92, 0.93), lines=False)

    prof_l = _window_profile_prism(xw_l, wl_in, yw0, yw1, rw, wz0, wz1, fcx, fcy, r_ap)
    prof_r = _window_profile_prism(wr_in, xw_r, yw0, yw1, rw, wz0, wz1, fcx, fcy, r_ap)

    sec_fins = []
    sp = co["front_sec_fin_pitch"]
    sft = co["front_sec_fin_thickness"]
    n_sec = int((yw1 - yw0 - 0.8) / sp)
    for i in range(n_sec + 1):
        yy = yw0 + 0.55 + sft * 0.5 + i * sp
        if yy + sft * 0.5 > yw1 - 0.4:
            continue
        seg_l = C.box_c(0.5 * (xw_l + wl_in), yy, 0.5 * (wz0 + wz1), (wl_in - xw_l) + 2.0, sft, wz1 - wz0).common(prof_l)
        if not seg_l.isNull() and seg_l.Volume > 1.0:
            sec_fins.append(seg_l)
        seg_r = C.box_c(0.5 * (wr_in + xw_r), yy, 0.5 * (wz0 + wz1), (xw_r - wr_in) + 2.0, sft, wz1 - wz0).common(prof_r)
        if not seg_r.isNull() and seg_r.Volume > 1.0:
            sec_fins.append(seg_r)

    # Unified dark backing at Z 26.41..26.65 (above heatpipe tops 26.4, below stator struts 26.7):
    # window baffles cover exact window profiles; fan-well disc covers inner fan circle clipped to fin footprint (no halo outside fins in bottom view).
    bz_a, bz_b = 26.41, 26.65
    baf_l_raw = _window_profile_prism(xw_l, wl_in, yw0, yw1, rw, bz_a, bz_b, fcx, fcy, r_ap)
    baf_r_raw = _window_profile_prism(wr_in, xw_r, yw0, yw1, rw, bz_a, bz_b, fcx, fcy, r_ap)
    fan_well_disc = C.cyl_z(fcx, fcy, bz_a, r_ap - 0.1, bz_b - bz_a).common(C.box_min(fx0, fin_ya, bz_a - 0.5, fx1 - fx0, fin_yb - fin_ya, (bz_b - bz_a) + 1.0))
    C.add_feature(doc, g_fins, "Cool_WindowDarkBaffles", "正面鳍片窗与风扇井统一深色挡板层（遮住热管与 PCB，不外露鳍片轮廓）", C.compound([baf_l_raw, baf_r_raw, fan_well_disc]), (0.11, 0.12, 0.14), spec="Dark backing plane at Z 26.41..26.65 above heatpipe tops (26.4) and below stator struts (26.7) covering windows and inner fan view; clipped inside fin footprint", lines=False)

    C.add_feature(doc, g_fins, "Cool_FrontSecondaryFins", "正面左右外露第二层鳍片（圆弧让位内缘，细密水平鳍片）", C.compound(sec_fins), p_color(p, "fin_silver"), spec=f"{len(sec_fins)} secondary exposed fin strips inside left/right stadium windows with circular cutout around central fan bezel (matches Expreview 'second layer of fins' description)", lines=False)

    # ---------------- 4. 95 mm 7-blade ring fan ----------------
    fc_x, fc_y = fa["center_xy"]
    hz0, hz1 = fa["hub_z_bottom"], fa["hub_z_top"]
    hub = C.cyl_z(fc_x, fc_y, hz0, fa["hub_r"], hz1 - hz0)
    # Slight dome/bevel ring on hub top edge
    hub_ring = C.annulus_z(fc_x, fc_y, hz1 - 0.4, fa["hub_r"], fa["hub_r"] - 0.8, 0.6)
    C.add_feature(doc, g_fan, "Fan_Hub", "风扇中心轮毂（双滚珠轴承）", C.compound([hub, hub_ring]), p_color(p, "white_fan"), spec="Fan rotor hub, dual ball bearing per official spec", lines=False)

    # 7 swept twisted blades via tested loft builder
    blades = C.fan_rotor_blades_compound(
        (fc_x, fc_y), fa["blade_z_center"],
        n_blades=fa["blade_count"],
        r_root=fa["blade_r_root"],
        r_tip=fa["blade_r_tip"],
        chord_root=fa["blade_chord_root"],
        chord_tip=fa["blade_chord_tip"],
        sweep_span_deg=fa["blade_sweep_deg"],
        thickness=fa["blade_thickness"],
        phase_deg=8.0,
        pitch_root_deg=fa["blade_pitch_root"],
        pitch_tip_deg=fa["blade_pitch_tip"],
        camber=0.9,
    )
    C.add_feature(doc, g_fan, "Fan_Blades_7", "7 片后掠宽扇叶（扭转曲面放样）", blades, p_color(p, "white_fan"), spec="7 swept cambered blades per official iGame ring fan spec", lines=False)

    # Rotating blade-tip outer ring (signature ring fan feature)
    tr_z0, tr_z1 = fa["tip_ring_z_bottom"], fa["tip_ring_z_top"]
    tip_ring = C.annulus_z(fc_x, fc_y, tr_z0, fa["tip_ring_r_out"], fa["tip_ring_r_in"], tr_z1 - tr_z0)
    C.add_feature(doc, g_fan, "Fan_BladeTipRing", "叶尖连接白色转动圆环（环型风扇特征结构）", tip_ring, p_color(p, "white_fan"), spec="Outer ring band connecting blade tips for stiffness and airflow pressure (环形风扇叶尖连接环)", lines=False)

    # Stator outer frame ring (thin dark gap r=48.25..49.25 at r=48.75 between tip ring and stator ring, wide bright band 49.25..55.1)
    fr_z0, fr_z1 = fa["frame_ring_z_bottom"], fa["frame_ring_z_top"]
    frame_ring = C.annulus_z(fc_x, fc_y, fr_z0, fa["frame_ring_r_out"], fa["frame_ring_r_in"], fr_z1 - fr_z0)
    rear_disc = C.annulus_z(fc_x, fc_y, fa["strut_z_bottom"], fa["hub_r"] + 3.5, 3.0, fa["strut_z_top"] - fa["strut_z_bottom"])
    # Motor cup housing wall (r 47.25..49.5) stays well inside shroud inner top/bottom walls (distance ~53.3 mm from fan axis)
    housing_wall = C.annulus_z(fc_x, fc_y, fa["strut_z_bottom"], 49.5, 47.25, (fr_z0 + 0.2) - fa["strut_z_bottom"])
    struts = []
    for k in range(fa["strut_count"]):
        struts.append(_fan_strut(fc_x, fc_y, 15.0 + k * (360.0 / fa["strut_count"]), fa["hub_r"] + 1.5, 49.5, fa["strut_z_bottom"], fa["strut_z_top"], fa["strut_width"]))
    stator_solid = frame_ring
    for part_s in [rear_disc, housing_wall] + struts:
        stator_solid = stator_solid.fuse(part_s)
    stator_solid = stator_solid.removeSplitter()
    C.add_feature(doc, g_fan, "Fan_StatorFrameAndStruts", "定子外环与 4 根后支架（融合一体，外环亮面带至 R=55.1）", stator_solid, (0.93, 0.93, 0.92), spec="Front stator ring (R 49.33..55.1 at Z 36.52..39.2 inside shroud circular cut) fused via motor cup wall R 47.25..49.5 to rear disc and 4 struts", lines=False)

    # Hub sticker + exact traced iGame emblem (12 polygons + 2 open inner ring arcs + outer rim ring)
    stk_z = hz1 + 0.03
    sticker = C.cyl_z(fc_x, fc_y, stk_z - 0.04, fa["sticker_r"], 0.06)
    C.add_feature(doc, g_fan, "Fan_HubSticker", "轮毂圆形铭牌贴纸", sticker, (0.94, 0.94, 0.92), lines=False)
    if hasattr(T, "igame_emblem_local"):
        logo = T.igame_emblem_local(14.8, depth=0.045, embed=0.0, include_inner_ring=True, include_outer_ring=True)
        logo = C.place_local(logo, (fc_x, fc_y, stk_z + 0.02), (1, 0, 0), (0, 1, 0))
    else:
        logo = C.igame_logo_local(13.0, depth=0.04)
        logo = C.place_local(logo, (fc_x, fc_y, stk_z + 0.02), (1, 0, 0), (0, 1, 0))
    C.add_feature(doc, g_fan, "Fan_HubLogo", "轮毂 iGame 精确几何徽标与缺口细环刻线", logo, (0.50, 0.53, 0.56), spec="Traced iGame geometric emblem with two open inner decorative ring arcs and outer rim ring from expw_15 macro photo", lines=False)

    doc.recompute()

    # Validate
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
        raise RuntimeError("Cooler/fan module produced invalid/empty shapes: " + ", ".join(invalid))

    comp = C.compound([o.Shape for o in feats])
    bb = comp.BoundBox
    return {
        "group": top.Name,
        "object_count": len(feats),
        "solid_count": nsolids,
        "invalid_count": len(invalid),
        "main_fin_count": n_fins,
        "secondary_fin_segments": len(sec_fins),
        "bbox": [round(bb.XMin, 2), round(bb.YMin, 2), round(bb.ZMin, 2), round(bb.XMax, 2), round(bb.YMax, 2), round(bb.ZMax, 2)],
    }
