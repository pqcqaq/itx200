from pathlib import Path

# 1. common.py MLCC colors
c = Path("scripts/colorful_5060ti_mini_w_oc/common.py")
ct = c.read_text(encoding="utf-8")
ct = ct.replace('"mlcc_tan": (0.64, 0.60, 0.53),', '"mlcc_tan": (0.72, 0.62, 0.46),')
ct = ct.replace('"mlcc_silver": (0.74, 0.75, 0.76),', '"mlcc_silver": (0.58, 0.60, 0.62),')
c.write_text(ct, encoding="utf-8")

# 2. mod_pcb thinner end caps & smaller M1/M2 silk
p = Path("scripts/colorful_5060ti_mini_w_oc/mod_pcb.py")
pt = p.read_text(encoding="utf-8")
old_end = '''            end_x = [-(L * 0.5 - 0.2), (L * 0.5 - 0.2)]
            ends = [C.box_min(ex - 0.2, -W * 0.5 - 0.03, -0.01, 0.4, W + 0.06, H + 0.02) for ex in end_x]'''
new_end = '''            end_x = [-(L * 0.5 - 0.16), (L * 0.5 - 0.16)]
            ends = [C.box_min(ex - 0.16, -W * 0.5 - 0.03, -0.01, 0.32, W + 0.06, H + 0.02) for ex in end_x]'''
assert pt.count(old_end) == 1
pt = pt.replace(old_end, new_end)
old_end_b = '''            end_x = [-(L * 0.5 - 0.2), (L * 0.5 - 0.2)]
            ends = [C.box_min(ex - 0.2, -W * 0.5 - 0.03, -H - 0.01, 0.4, W + 0.06, H + 0.02) for ex in end_x]'''
new_end_b = '''            end_x = [-(L * 0.5 - 0.16), (L * 0.5 - 0.16)]
            ends = [C.box_min(ex - 0.16, -W * 0.5 - 0.03, -H - 0.01, 0.32, W + 0.06, H + 0.02) for ex in end_x]'''
assert pt.count(old_end_b) == 1
pt = pt.replace(old_end_b, new_end_b)
pt = pt.replace('T.fit_text_at("M1", 1.45, 0.02, (114.7, 72.7, z_front)', 'T.fit_text_at("M1", 1.25, 0.02, (114.7, 72.7, z_front)')
pt = pt.replace('T.fit_text_at("M2", 1.45, 0.02, (114.7, 56.3, z_front)', 'T.fit_text_at("M2", 1.25, 0.02, (114.7, 56.3, z_front)')
p.write_text(pt, encoding="utf-8")

# 3. params generator: add fan_well_inner_floor_z = 20.2
gp = Path("references/gpu/colorful_rt5060ti_mini_w_oc_16gb/measure/write_params_v4.py")
gt = gp.read_text(encoding="utf-8")
gt = gt.replace('"win_main_fin_cut_z": 26.4,', '"win_main_fin_cut_z": 26.4, "fan_well_inner_floor_z": 20.2,')
gp.write_text(gt, encoding="utf-8")

# 4. mod_cooler: fan inner floor disc between pipe layers, remove Q shelf bridge neck
mc = Path("scripts/colorful_5060ti_mini_w_oc/mod_cooler.py")
mt = mc.read_text(encoding="utf-8")

old_b = '''    base_nickel = plate.fuse(q_shelf_low).fuse(q_shelf_bridge).removeSplitter()'''
new_b = '''    base_nickel = plate.removeSplitter()'''
assert mt.count(old_b) == 1
mt = mt.replace(old_b, new_b)

old_qtab = '''    C.add_feature(doc, g_base, "Cool_NickelBaseplate", "镀镍底座盖板（含弹簧孔圆耳与右侧显存 MOS 导热延伸台）", base_nickel, (0.86, 0.88, 0.90), spec="Nickel-plated coldplate base cover with spring screw ears and right VRM contact shelf (measured outline X 70.6..133.5, Y 23..100 from expw_18)", lines=False)'''
new_qtab = '''    C.add_feature(doc, g_base, "Cool_NickelBaseplate", "镀镍底座盖板（含弹簧孔圆耳，主体 X 70.6..133.5）", base_nickel, (0.86, 0.88, 0.90), spec="Nickel-plated coldplate base cover with spring screw ears (measured outline X 70.6..133.5, Y 23..100 from expw_18); left of Q pad is bare fins as in teardown", lines=False)
    C.add_feature(doc, g_base, "Cool_RightVRMContactTab", "右侧显存 MOS 导热接触台（压在 Q 导热垫上方，左侧无桥颈）", q_shelf_low, (0.86, 0.88, 0.90), lines=False)'''
assert mt.count(old_qtab) == 1
mt = mt.replace(old_qtab, new_qtab)

old_baf = '''    # Unified dark backing floor across BOTH front windows AND central fan circle at Z in [26.41, 26.65]:
    # strictly above heatpipe tops (26.4) and main fin cut plane (26.4), strictly below stator struts (26.7) -> zero overlap with all.
    bz_a, bz_b = 26.41, 26.65
    baf_l_raw = _window_profile_prism(xw_l, wl_in, yw0, yw1, rw, bz_a, bz_b, fcx, fcy, r_ap)
    baf_r_raw = _window_profile_prism(wr_in, xw_r, yw0, yw1, rw, bz_a, bz_b, fcx, fcy, r_ap)
    fan_well_disc = C.cyl_z(fcx, fcy, bz_a, r_ap - 0.08, bz_b - bz_a)
    if baf_l_raw.Volume < 200 or baf_r_raw.Volume < 200:
        raise RuntimeError("Window baffles unexpectedly small")
    C.add_feature(doc, g_fins, "Cool_WindowDarkBaffles", "正面鳍片窗与风扇井底部统一深色挡板层（遮住热管与 PCB）", C.compound([baf_l_raw, baf_r_raw, fan_well_disc]), (0.11, 0.12, 0.14), spec="Continuous dark backing plane at Z 26.41..26.65 under secondary louvers and fan rotor: hides heatpipe legs and PCB silk/components behind front openings with zero part overlap", lines=False)'''
new_baf = '''    # Window dark baffles stay ABOVE all heatpipe legs (pipe tops 26.4 -> baffles at Z 26.41..26.65) so windows show pure louvers+dark slots.
    bz_a, bz_b = 26.41, 26.65
    baf_l_raw = _window_profile_prism(xw_l, wl_in, yw0, yw1, rw, bz_a, bz_b, fcx, fcy, r_ap)
    baf_r_raw = _window_profile_prism(wr_in, xw_r, yw0, yw1, rw, bz_a, bz_b, fcx, fcy, r_ap)
    C.add_feature(doc, g_fins, "Cool_WindowDarkBaffles", "正面左右鳍片窗底部深色挡板层（位于热管上方，窗内只见鳍片与深槽）", C.compound([baf_l_raw, baf_r_raw]), (0.11, 0.12, 0.14), spec="Window dark backing plates at Z 26.41..26.65 above heatpipe tops (26.4) and below secondary louvers (28.4), clipped to exact window profiles", lines=False)

    # Separate central fan-well inner dark backing disc between Layer A pipes (top 19.8) and Layer B pipes (bottom 20.4):
    # sits on main-fin cut floor at Z=20.2 inside fin rectangle footprint (no halo outside fins), Layer B heatpipes & struts visible ABOVE it in top view.
    fz_in = co.get("fan_well_inner_floor_z", 20.2)
    disc_foot_2d = C.cyl_z(fcx, fcy, 0.0, 54.3, 1.0)
    fin_rect_box = C.box_min(fx0, fin_ya, -1.0, fx1 - fx0, fin_yb - fin_ya, 3.0)
    disc_xy_clip = disc_foot_2d.common(fin_rect_box)
    fan_well_cut_cyl = C.cyl_z(fcx, fcy, fz_in, 54.3, (fz1 - fz_in) + 2.0)
    fan_well_floor_tool = fan_well_cut_cyl.common(C.box_min(fx0, fin_ya, fz_in - 0.1, fx1 - fx0, fin_yb - fin_ya, (fz1 - fz_in) + 3.0))
    # Add floor cutter via separate cut after main fin creation is handled below via extra list attribute
    fan_well_disc = C.cyl_z(fcx, fcy, fz_in, 54.3, 0.15).common(C.box_min(fx0, fin_ya, fz_in - 0.5, fx1 - fx0, fin_yb - fin_ya, 2.0))
    C.add_feature(doc, g_fins, "Cool_FanWellInnerBacking", "风扇井内层深色挡板圆盘（两层热管之间 Z=20.2，不遮上层热管）", fan_well_disc, (0.13, 0.14, 0.16), spec="Dark backing disc at Z 20.2..20.35 in inter-layer gap (Layer A pipe top 19.8, Layer B pipe bottom 20.4) clipped inside fin footprint; hides PCB below while upper heatpipe legs remain visible from fan-side top view", lines=False)'''
assert mt.count(old_baf) == 1
mt = mt.replace(old_baf, new_baf)

# Add fan_well_floor_tool into main fin cut tools list (it is defined after fin_comp currently -> compute floor tool before fin cut or cut fins again safely)
old_fc_cut = '''    fin_comp = fin_comp.cut(tuple(hp_cut_shapes + top_bar_cuts + [win_well_l, win_well_r, fan_recess, p8_clear]), 0.001).removeSplitter()'''
new_fc_cut = '''    fw_z_in = co.get("fan_well_inner_floor_z", 20.2)
    fan_floor_cutter = C.cyl_z(fcx, fcy, fw_z_in, 54.3, (fz1 - fw_z_in) + 2.0).common(C.box_min(fx0, fin_ya, fw_z_in - 0.5, fx1 - fx0, fin_yb - fin_ya, (fz1 - fw_z_in) + 3.0))
    fin_comp = fin_comp.cut(tuple(hp_cut_shapes + top_bar_cuts + [win_well_l, win_well_r, fan_recess, p8_clear, fan_floor_cutter]), 0.001).removeSplitter()'''
assert mt.count(old_fc_cut) == 1
mt = mt.replace(old_fc_cut, new_fc_cut)

# Remove unused intermediate clip variables inside baffle block for cleanliness (harmless but clean)
mt = mt.replace('''    disc_foot_2d = C.cyl_z(fcx, fcy, 0.0, 54.3, 1.0)
    fin_rect_box = C.box_min(fx0, fin_ya, -1.0, fx1 - fx0, fin_yb - fin_ya, 3.0)
    disc_xy_clip = disc_foot_2d.common(fin_rect_box)
    fan_well_cut_cyl = C.cyl_z(fcx, fcy, fz_in, 54.3, (fz1 - fz_in) + 2.0)
    fan_well_floor_tool = fan_well_cut_cyl.common(C.box_min(fx0, fin_ya, fz_in - 0.1, fx1 - fx0, fin_yb - fin_ya, (fz1 - fz_in) + 3.0))
    # Add floor cutter via separate cut after main fin creation is handled below via extra list attribute
''', '')

mc.write_text(mt, encoding="utf-8")
print("Applied round-3 patches.")
