from pathlib import Path

# 1. mod_cooler fan-well disc back above pipes, clipped inside fin rectangle
mc = Path("scripts/colorful_5060ti_mini_w_oc/mod_cooler.py")
mt = mc.read_text(encoding="utf-8")

old_baf = '''    # Window dark baffles stay ABOVE all heatpipe legs (pipe tops 26.4 -> baffles at Z 26.41..26.65) so windows show pure louvers+dark slots.
    bz_a, bz_b = 26.41, 26.65
    baf_l_raw = _window_profile_prism(xw_l, wl_in, yw0, yw1, rw, bz_a, bz_b, fcx, fcy, r_ap)
    baf_r_raw = _window_profile_prism(wr_in, xw_r, yw0, yw1, rw, bz_a, bz_b, fcx, fcy, r_ap)
    C.add_feature(doc, g_fins, "Cool_WindowDarkBaffles", "正面左右鳍片窗底部深色挡板层（位于热管上方，窗内只见鳍片与深槽）", C.compound([baf_l_raw, baf_r_raw]), (0.11, 0.12, 0.14), spec="Window dark backing plates at Z 26.41..26.65 above heatpipe tops (26.4) and below secondary louvers (28.4), clipped to exact window profiles", lines=False)

    # Separate central fan-well inner dark backing disc between Layer A pipes (top 19.8) and Layer B pipes (bottom 20.4):
    # sits on main-fin cut floor at Z=20.2 inside fin rectangle footprint (no halo outside fins), Layer B heatpipes & struts visible ABOVE it in top view.
    fz_in = co.get("fan_well_inner_floor_z", 20.2)
    fan_well_disc = C.cyl_z(fcx, fcy, fz_in, 54.3, 0.15).common(C.box_min(fx0, fin_ya, fz_in - 0.5, fx1 - fx0, fin_yb - fin_ya, 2.0))
    C.add_feature(doc, g_fins, "Cool_FanWellInnerBacking", "风扇井内层深色挡板圆盘（两层热管之间 Z=20.2，不遮上层热管）", fan_well_disc, (0.13, 0.14, 0.16), spec="Dark backing disc at Z 20.2..20.35 in inter-layer gap (Layer A pipe top 19.8, Layer B pipe bottom 20.4) clipped inside fin footprint; hides PCB below while upper heatpipe legs remain visible from fan-side top view", lines=False)'''

new_baf = '''    # Unified dark backing at Z 26.41..26.65 (above heatpipe tops 26.4, below stator struts 26.7):
    # window baffles cover exact window profiles; fan-well disc covers inner fan circle clipped to fin footprint (no halo outside fins in bottom view).
    bz_a, bz_b = 26.41, 26.65
    baf_l_raw = _window_profile_prism(xw_l, wl_in, yw0, yw1, rw, bz_a, bz_b, fcx, fcy, r_ap)
    baf_r_raw = _window_profile_prism(wr_in, xw_r, yw0, yw1, rw, bz_a, bz_b, fcx, fcy, r_ap)
    fan_well_disc = C.cyl_z(fcx, fcy, bz_a, r_ap - 0.1, bz_b - bz_a).common(C.box_min(fx0, fin_ya, bz_a - 0.5, fx1 - fx0, fin_yb - fin_ya, (bz_b - bz_a) + 1.0))
    C.add_feature(doc, g_fins, "Cool_WindowDarkBaffles", "正面鳍片窗与风扇井统一深色挡板层（遮住热管与 PCB，不外露鳍片轮廓）", C.compound([baf_l_raw, baf_r_raw, fan_well_disc]), (0.11, 0.12, 0.14), spec="Dark backing plane at Z 26.41..26.65 above heatpipe tops (26.4) and below stator struts (26.7) covering windows and inner fan view; clipped inside fin footprint", lines=False)'''
assert mt.count(old_baf) == 1
mt = mt.replace(old_baf, new_baf)

old_fc_cut = '''    fw_z_in = co.get("fan_well_inner_floor_z", 20.2)
    fan_floor_cutter = C.cyl_z(fcx, fcy, fw_z_in, 54.3, (fz1 - fw_z_in) + 2.0).common(C.box_min(fx0, fin_ya, fw_z_in - 0.5, fx1 - fx0, fin_yb - fin_ya, (fz1 - fw_z_in) + 3.0))'''
new_fc_cut = '''    fan_floor_cutter = C.cyl_z(fcx, fcy, 26.4, 54.3, (fz1 - 26.4) + 2.0).common(C.box_min(fx0, fin_ya, 26.0, fx1 - fx0, fin_yb - fin_ya, (fz1 - 26.4) + 3.0))'''
assert mt.count(old_fc_cut) == 1
mt = mt.replace(old_fc_cut, new_fc_cut)
mc.write_text(mt, encoding="utf-8")

# 2. mod_exterior: PCB slot clearance channel in Cage_MetalFrame + deeper diagonal grooves
me = Path("scripts/colorful_5060ti_mini_w_oc/mod_exterior.py")
et = me.read_text(encoding="utf-8")

old_cg_cut = '''    cage = cage.cut(C.compound([wl_cut, wr_cut, fan_cyl, pocket_l, pocket_r, perim_groove, fan_ring_groove, tail_win, io_open, p8_cut, npr_cut] + top_pocket_cuts + bot_slots)).removeSplitter()'''
new_cg_cut = '''    # PCB board insertion slot clearance through inner shroud walls (Z from pcb_back-0.35 to pcb_front+0.85 clears PCB, MLCCs and shoulder labels)
    p_back_z, p_front_z = zs["pcb_back_z"], zs["pcb_front_z"]
    zc0 = p_back_z - 0.35
    zc_h = (p_front_z + 0.85) - zc0
    pcb_slot_clear = C.poly_prism(p["pcb"]["outline_clean_xy"], zc0, zc_h)
    pcb_left_clear = C.box_min(-1.2, 4.0, zc0, 1.6, 115.6, zc_h)
    cage = cage.cut(tuple([wl_cut, wr_cut, fan_cyl, pocket_l, pocket_r, perim_groove, fan_ring_groove, tail_win, io_open, p8_cut, npr_cut, pcb_slot_clear, pcb_left_clear] + top_pocket_cuts + bot_slots), 0.001).removeSplitter()'''
assert et.count(old_cg_cut) == 1
et = et.replace(old_cg_cut, new_cg_cut)

old_gr = '''        s = C.box_c(0, 0, 0, 190.0, bp["groove_width"], 0.36)
        s.rotate(V(0, 0, 0), V(0, 0, 1), bp["groove_angle_deg"])
        s.translate(V(bx_p, by_p, bz_out + 0.08))  # spans Z [bz_out-0.10, bz_out+0.26] -> 0.26 mm deep grooves'''
new_gr = '''        s = C.box_c(0, 0, 0, 190.0, bp["groove_width"], 0.60)
        s.rotate(V(0, 0, 0), V(0, 0, 1), bp["groove_angle_deg"])
        s.translate(V(bx_p, by_p, bz_out + 0.20))  # spans Z [bz_out-0.10, bz_out+0.50] -> 0.50 mm deep pressed grooves'''
assert et.count(old_gr) == 1
et = et.replace(old_gr, new_gr)

me.write_text(et, encoding="utf-8")
print("Applied round-4 patches.")
