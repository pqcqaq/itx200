from pathlib import Path

# 1. params generator: win_main_fin_cut_z -> 26.4
gp = Path("references/gpu/colorful_rt5060ti_mini_w_oc_16gb/measure/write_params_v4.py")
gt = gp.read_text(encoding="utf-8")
gt = gt.replace('"win_main_fin_cut_z": 22.65,', '"win_main_fin_cut_z": 26.4,')
gp.write_text(gt, encoding="utf-8")

# 2. mod_cooler baffle & window well edits
mc = Path("scripts/colorful_5060ti_mini_w_oc/mod_cooler.py")
mt = mc.read_text(encoding="utf-8")

old_wcut = '    wcut_z = co.get("win_main_fin_cut_z", 22.2)'
new_wcut = '    wcut_z = co.get("win_main_fin_cut_z", 26.4)'
assert mt.count(old_wcut) == 1
mt = mt.replace(old_wcut, new_wcut)

old_baf = '''    # Deep dark backing floor at window well bottom (Z wcut_z .. wcut_z+0.45, resting on main fin cut floor, 5.75 mm below secondary louvers)
    bz_a, bz_b = wcut_z, wcut_z + 0.45
    baf_l_raw = _window_profile_prism(xw_l, wl_in, yw0, yw1, rw, bz_a, bz_b, fcx, fcy, r_ap)
    baf_r_raw = _window_profile_prism(wr_in, xw_r, yw0, yw1, rw, bz_a, bz_b, fcx, fcy, r_ap)
    if baf_l_raw.Volume < 500 or baf_r_raw.Volume < 500:
        raise RuntimeError(f"Window baffles unexpectedly small: {baf_l_raw.Volume}, {baf_r_raw.Volume}")
    C.add_feature(doc, g_fins, "Cool_WindowDarkBaffles", "正面鳍片窗井底部深色挡板层（形成深暗槽缝背景）", C.compound([baf_l_raw, baf_r_raw]), (0.12, 0.13, 0.15), spec="Solid dark backing plates resting on window well floor Z 22.2..22.65 giving deep 5.75mm dark slot depth behind thin 0.35mm secondary fins", lines=False)'''
new_baf = '''    # Unified dark backing floor across BOTH front windows AND central fan circle at Z in [26.41, 26.65]:
    # strictly above heatpipe tops (26.4) and main fin cut plane (26.4), strictly below stator struts (26.7) -> zero overlap with all.
    bz_a, bz_b = 26.41, 26.65
    baf_l_raw = _window_profile_prism(xw_l, wl_in, yw0, yw1, rw, bz_a, bz_b, fcx, fcy, r_ap)
    baf_r_raw = _window_profile_prism(wr_in, xw_r, yw0, yw1, rw, bz_a, bz_b, fcx, fcy, r_ap)
    fan_well_disc = C.cyl_z(fcx, fcy, bz_a, r_ap - 0.08, bz_b - bz_a)
    if baf_l_raw.Volume < 200 or baf_r_raw.Volume < 200:
        raise RuntimeError("Window baffles unexpectedly small")
    C.add_feature(doc, g_fins, "Cool_WindowDarkBaffles", "正面鳍片窗与风扇井底部统一深色挡板层（遮住热管与 PCB）", C.compound([baf_l_raw, baf_r_raw, fan_well_disc]), (0.11, 0.12, 0.14), spec="Continuous dark backing plane at Z 26.41..26.65 under secondary louvers and fan rotor: hides heatpipe legs and PCB silk/components behind front openings with zero part overlap", lines=False)'''
assert mt.count(old_baf) == 1
mt = mt.replace(old_baf, new_baf)
mc.write_text(mt, encoding="utf-8")

# 3. mod_exterior edits
me = Path("scripts/colorful_5060ti_mini_w_oc/mod_exterior.py")
et = me.read_text(encoding="utf-8")

et_old1 = '''    pocket_l = C.rbox(emb_l["center_xy"][0], emb_l["center_xy"][1], sz_front + 0.5 - 0.175, 6.4, emb_l["str_w"] + 4.4, 0.35 + 1.0, 0.8, axis="Z")
    pocket_r = C.rbox(emb_r["center_xy"][0], emb_r["center_xy"][1], sz_front + 0.5 - 0.175, 6.8, emb_r["str_w"] + 4.0, 0.35 + 1.0, 0.8, axis="Z")
    # Correct pocket box centers: bottom exactly at sz_front - 0.35, top above sz_front + 1
    pocket_l = C.rbox_min(emb_l["center_xy"][0] - 3.2, emb_l["center_xy"][1] - (emb_l["str_w"] + 4.4) * 0.5, sz_front - 0.35, 6.4, emb_l["str_w"] + 4.4, 1.35, 0.8, axis="Z")
    pocket_r = C.rbox_min(emb_r["center_xy"][0] - 3.4, emb_r["center_xy"][1] - (emb_r["str_w"] + 4.0) * 0.5, sz_front - 0.35, 6.8, emb_r["str_w"] + 4.0, 1.35, 0.8, axis="Z")'''
et_new1 = '''    pocket_l = C.rbox_min(emb_l["center_xy"][0] - 3.2, emb_l["center_xy"][1] - (emb_l["str_w"] + 4.4) * 0.5, sz_front - 0.70, 6.4, emb_l["str_w"] + 4.4, 1.70, 0.8, axis="Z")
    pocket_r = C.rbox_min(emb_r["center_xy"][0] - 3.4, emb_r["center_xy"][1] - (emb_r["str_w"] + 4.0) * 0.5, sz_front - 0.70, 6.8, emb_r["str_w"] + 4.0, 1.70, 0.8, axis="Z")'''
assert et.count(et_old1) == 1
et = et.replace(et_old1, et_new1)

et_old2 = '''    z_floor_front = sz_front - 0.35
    l_depth_f, l_embed_f = 0.30, 0.04'''
et_new2 = '''    z_floor_front = sz_front - 0.70
    l_depth_f, l_embed_f = 0.62, 0.05'''
assert et.count(et_old2) == 1
et = et.replace(et_old2, et_new2)

old_spec_f = 'spec="Traced geometric glyph polygons (\'Mini\' M I N I at measured Y centers, \'iGame\' i G a m e) placed at exact measured strip centers, top Z=39.75 < 39.8"'
assert et.count(old_spec_f) == 1
et = et.replace('C.compound([txt_left, txt_right]), (0.93, 0.94, 0.96), ' + old_spec_f,
                'C.compound([txt_left, txt_right]), (0.68, 0.71, 0.76), spec="Traced geometric glyph polygons at measured strip centers raised 0.62 mm above pocket floor, top Z=39.72 < 39.8"')

# Remove inner_rails and add dark light-trap backing behind top grille slots
i_ir0 = et.index("    # White ribs between grille slots are part of Cage_MetalFrame itself; add subtle inner dark grille depth rails below openings")
i_ir1 = et.index("    # MINI frosted light plate & thin light-grey square outline frame on nameplate recess floor")
new_grille_backing = '''    # Deep dark inner light-trap backing behind top grille slots (in empty cavity at Y 119.2..119.8, clear of heatpipes Y<=117.3 and shroud wall Y>=120.4)
    gbk_a = C.rbox_min(5.4, 119.2, ex["top_grille_z_min"] - 0.2, 133.2 - 5.4, 0.6, ex["top_grille_z_max"] - ex["top_grille_z_min"] + 0.4, 0.3, axis="Y")
    gbk_b = C.rbox_min(169.0, 119.2, ex["top_grille_z_min"] - 0.2, 177.2 - 169.0, 0.6, ex["top_grille_z_max"] - ex["top_grille_z_min"] + 0.4, 0.3, axis="Y")
    C.add_feature(doc, g_topside, "Cage_TopGrilleDarkBacking", "顶部格栅窗深色内衬吸光板（使散热窗呈深黑背景）", C.compound([gbk_a, gbk_b]), (0.08, 0.09, 0.10), lines=False)

'''
et = et[:i_ir0] + new_grille_backing + et[i_ir1:]

et = et.replace('C.add_feature(doc, g_topside, "Cage_MINI_ARGB_LightPlate", "MINI 灯板柔光面板（奶白磨砂）", light_plate, (0.90, 0.96, 0.93), lines=False)',
                'C.add_feature(doc, g_topside, "Cage_MINI_ARGB_LightPlate", "MINI 灯板柔光面板（奶白磨砂）", light_plate, (0.80, 0.86, 0.83), lines=False)')
et = et.replace('geforce_top, (0.86, 0.88, 0.92),', 'geforce_top, (0.72, 0.76, 0.82),')

# Clean recut block: only cut holes & T-cutout, never re-cut grooves or MINI pocket
i_r0 = et.index("    # Clean re-cut of all openings, counterbores and MINI deboss so no groove ledges intrude")
i_r1 = et.index('    bp_obj = C.add_feature(doc, g_bp, "BP_MetalPlate"')
clean_recut = '''    # Clean re-cut ONLY through-holes, counterbores and T-cutout once (grooves & MINI pocket are NOT cut twice -> no split sliver faces)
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

'''
et = et[:i_r0] + clean_recut + et[i_r1:]

# Replace inner groove segmented boxes in cut2 with single swept pipe
old_ig = '    cut2.extend(_polyline_groove_shapes(bp["inner_groove_filleted_xy"], 0.65, bz_out - 0.2, bz_out + 0.24, closed=True))'
new_ig = '    cut2.append(_swept_groove_pipe(bp["inner_groove_filleted_xy"], 0.46, bz_out + 0.22))'
assert et.count(old_ig) == 1
et = et.replace(old_ig, new_ig)

et = et.replace('''bp_obj.ViewObject.LineColor = (0.56, 0.58, 0.61)
    bp_obj.ViewObject.LineWidth = 1.0''',
                '''bp_obj.ViewObject.DisplayMode = "Shaded"
    bp_obj.ViewObject.LineColor = (0.78, 0.80, 0.82)
    bp_obj.ViewObject.LineWidth = 1.0''')

old_inlay = 'mini_inlay = T.mini_logo_at(mb["size_xy"][1], depth=0.24, center=(mb["center"][0], mb["center"][1], bz_out + cut_depth_mini), ux=(1, 0, 0), uy=(0, -1, 0), embed=0.04, target_w=mb["size_xy"][0])'
new_inlay = 'mini_inlay = T.mini_logo_at(mb["size_xy"][1], depth=cut_depth_mini, center=(mb["center"][0], mb["center"][1], bz_out + cut_depth_mini), ux=(1, 0, 0), uy=(0, -1, 0), embed=0.04, target_w=mb["size_xy"][0])'
assert et.count(old_inlay) == 1
et = et.replace(old_inlay, new_inlay)

et = et.replace('C.add_feature(doc, g_bp, "BP_TriangleBadge", "背板立体三角形边框与精确 iGame 徽标", C.compound([tri_ring, emblem]), (0.84, 0.86, 0.88),',
                'C.add_feature(doc, g_bp, "BP_TriangleBadge", "背板立体三角形边框与精确 iGame 徽标", C.compound([tri_ring, emblem]), (0.70, 0.73, 0.77),')

# Add _swept_groove_pipe helper before _yz_prism
anchor_yz = "def _yz_prism(pts_yz, x0, length_x):"
sweep_fn = '''def _swept_groove_pipe(pts_xy, radius, z_center):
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


'''
assert et.count(anchor_yz) == 1
et = et.replace(anchor_yz, sweep_fn + anchor_yz)

me.write_text(et, encoding="utf-8")
print("Patched mod_exterior & mod_cooler for round-2 visual refinement")
