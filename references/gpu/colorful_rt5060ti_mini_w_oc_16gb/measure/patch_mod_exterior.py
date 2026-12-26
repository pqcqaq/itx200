from pathlib import Path

path = Path("scripts/colorful_5060ti_mini_w_oc/mod_exterior.py")
txt = path.read_text(encoding="utf-8")
reps = []


def rep(old, new):
    reps.append((old, new))


rep("""def _rect_ring_tool(x0, y0, w, h, inset, band_w, z0, z1, r_out):
    \"\"\"Thin rounded-rectangle ring tool for perimeter groove cuts.\"\"\"
    outer = C.rbox_min(x0 + inset, y0 + inset, z0, w - 2 * inset, h - 2 * inset, z1 - z0, max(0.5, r_out - inset), axis="Z")
    inner = C.rbox_min(x0 + inset + band_w, y0 + inset + band_w, z0 - 0.5, w - 2 * (inset + band_w), h - 2 * (inset + band_w), (z1 - z0) + 1.0, max(0.3, r_out - inset - band_w), axis="Z")
    return outer.cut(inner)
""", """def _rect_ring_tool(x0, y0, w, h, inset, band_w, z0, z1, r_center):
    \"\"\"Thin rounded-rectangle groove ring with groove centerline corner radius r_center.\"\"\"
    outer = C.rbox_min(x0 + inset, y0 + inset, z0, w - 2 * inset, h - 2 * inset, z1 - z0, r_center + band_w * 0.5, axis="Z")
    inner = C.rbox_min(x0 + inset + band_w, y0 + inset + band_w, z0 - 0.5, w - 2 * (inset + band_w), h - 2 * (inset + band_w), (z1 - z0) + 1.0, max(0.3, r_center - band_w * 0.5), axis="Z")
    return outer.cut(inner)


def _ring_centerline_rect(x0, y0, x1, y1, r_center, band_w, z0, z1):
    \"\"\"Closed groove ring whose centerline is rounded rect (x0,y0)-(x1,y1) with corner radius r_center.\"\"\"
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


def _yz_prism(pts_yz, x0, length_x):
    pts = [(float(y), float(z)) for y, z in pts_yz]
    clean = [pts[0]]
    for p in pts[1:]:
        if abs(p[0] - clean[-1][0]) > 1e-5 or abs(p[1] - clean[-1][1]) > 1e-5:
            clean.append(p)
    wire = Part.makePolygon([V(a, b, 0.0) for a, b in clean] + [V(clean[0][0], clean[0][1], 0.0)])
    s = Part.Face(wire).extrude(V(0, 0, length_x))
    return C.place_local(s, (x0, 0, 0), (0, 1, 0), (0, 0, 1))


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
""")

# Front cage windows, pockets, grooves
rep("""    # Shallow recess pockets for front chrome logos so letters sit raised but stay within Z <= 39.8
    emb_l = ex["front_emboss_left"]
    emb_r = ex["front_emboss_right"]
    pocket_l = C.rbox(emb_l["center_xy"][0], emb_l["center_xy"][1], sz_front - 0.4, 8.8, emb_l["str_w"] + 5.0, 0.8, 1.5, axis="Z")
    pocket_r = C.rbox(emb_r["center_xy"][0], emb_r["center_xy"][1], sz_front - 0.4, 8.8, emb_r["str_w"] + 5.0, 0.8, 1.5, axis="Z")

    # Perimeter front groove & circular trim line groove on bezel face
    perim_groove = _rect_ring_tool(sx0, sy0, sx1 - sx0, sy1 - sy0, 2.6, 0.65, sz_front - 0.32, sz_front + 0.3, ex["bezel_corner_r"])
    fan_ring_groove = C.annulus_z(fcx, fcy, sz_front - 0.32, 53.6, 53.0, 0.6)""",
    """    # Shallow 0.35 mm recess pockets for front white embossed logos (pocket floor at Z = sz_front - 0.35)
    emb_l = ex["front_emboss_left"]
    emb_r = ex["front_emboss_right"]
    pocket_l = C.rbox(emb_l["center_xy"][0], emb_l["center_xy"][1], sz_front + 0.5 - 0.175, 6.4, emb_l["str_w"] + 4.4, 0.35 + 1.0, 0.8, axis="Z")
    pocket_r = C.rbox(emb_r["center_xy"][0], emb_r["center_xy"][1], sz_front + 0.5 - 0.175, 6.8, emb_r["str_w"] + 4.0, 0.35 + 1.0, 0.8, axis="Z")
    # Correct pocket box centers: bottom exactly at sz_front - 0.35, top above sz_front + 1
    pocket_l = C.rbox_min(emb_l["center_xy"][0] - 3.2, emb_l["center_xy"][1] - (emb_l["str_w"] + 4.4) * 0.5, sz_front - 0.35, 6.4, emb_l["str_w"] + 4.4, 1.35, 0.8, axis="Z")
    pocket_r = C.rbox_min(emb_r["center_xy"][0] - 3.4, emb_r["center_xy"][1] - (emb_r["str_w"] + 4.0) * 0.5, sz_front - 0.35, 6.8, emb_r["str_w"] + 4.0, 1.35, 0.8, axis="Z")

    # Measured stadium perimeter groove (centerline rounded rect, R=16.2) and outer fan trim circle groove at R=56.1
    igx0, igy0, igx1, igy1, igr = ex["inner_stadium_groove_xyxy_r"]
    perim_groove = _ring_centerline_rect(igx0, igy0, igx1, igy1, igr, 0.65, sz_front - 0.28, sz_front + 0.3)
    fan_ring_groove = C.annulus_z(fcx, fcy, sz_front - 0.28, ex["black_ring_line_r"] + 0.25, ex["black_ring_line_r"] - 0.25, 0.58)""")

rep("""    # Top side grille channel pocket through top wall (leave Z rails 2.1..4.2 and 33.0..36.5, X posts 0..4.5 and 173.5..180)
    top_pocket = C.box_min(4.5, 120.0, 4.2, 173.5 - 4.5, 4.5, 33.0 - 4.2)
    # 8pin U cutout in top wall around 8pin connector
    p8_cut = C.box_min(143.0, 119.5, 3.2, 166.5 - 143.0, 5.0, 21.5 - 3.2)""",
    """    # Top side measured 22 + 2 rectangular grille slots through top wall (white ribs between slots stay intact)
    top_pocket_cuts = []
    for sx_slot in ex["top_grille_slot_centers_x"]:
        z_a, z_b = ex["top_grille_z_min"], ex["top_grille_z_max"]
        top_pocket_cuts.append(C.rbox(sx_slot, 121.7, 0.5 * (z_a + z_b), ex["top_grille_slot_w"], 5.4, z_b - z_a, 0.5, axis="Y"))
    # 8pin rounded rectangular pocket cutout through top wall
    p8p = ex["top_8pin_pocket"]
    p8_cut = C.rbox(0.5 * (p8p["x_min"] + p8p["x_max"]), 121.7, 0.5 * (p8p["z_min"] + p8p["z_max"]), p8p["x_max"] - p8p["x_min"], 5.4, p8p["z_max"] - p8p["z_min"], 1.4, axis="Y")
    # Shallow nameplate recess on outer Y=123 face (floor at Y=122.15) carrying MINI light plate and GEFORCE RTX letters
    npr = ex["top_nameplate_recess"]
    npr_cut = C.rbox_min(npr["x_min"], npr["y_floor"], npr["z_min"], npr["x_max"] - npr["x_min"], 125.0 - npr["y_floor"], npr["z_max"] - npr["z_min"], 1.0, axis="Y")""")

rep("""    cage = cage.cut(C.compound([wl_cut, wr_cut, fan_cyl, pocket_l, pocket_r, perim_groove, fan_ring_groove, tail_win, io_open, top_pocket, p8_cut] + bot_slots)).removeSplitter()""",
    """    cage = cage.cut(C.compound([wl_cut, wr_cut, fan_cyl, pocket_l, pocket_r, perim_groove, fan_ring_groove, tail_win, io_open, p8_cut, npr_cut] + top_pocket_cuts + bot_slots)).removeSplitter()""")

# Front traced chrome/white embossed logos
rep("""    # Front chrome embossed Mini (left) and iGame (right) bottom-to-top text
    # Pocket floor is at Z = sz_front - 0.8 = 39.0; place letters so top reaches Z = 39.78 (< 39.8 global envelope)
    z_letter_top = sz_front - 0.05
    l_depth = 0.74
    l_center_z = z_letter_top - l_depth
    txt_left = T.fit_text_at(emb_l["text"], emb_l["height"], l_depth, (emb_l["center_xy"][0], emb_l["center_xy"][1], l_center_z), ux=(0, 1, 0), uy=(-1, 0, 0), font=T.FONT_LOGO, embed=0.05, target_w=emb_l["str_w"], stretch=True)
    txt_right = T.fit_text_at(emb_r["text"], emb_r["height"], l_depth, (emb_r["center_xy"][0], emb_r["center_xy"][1], l_center_z), ux=(0, 1, 0), uy=(-1, 0, 0), font=T.FONT_LOGO, embed=0.05, target_w=emb_r["str_w"], stretch=True)
    C.add_feature(doc, g_cage, "Cage_FrontEmboss_Chrome", "正面左右镜面浮雕字：左 Mini、右 iGame（从下往上读）", C.compound([txt_left, txt_right]), (0.58, 0.61, 0.66), spec="Mirror-silver raised logos on recessed side bevels: left 'Mini' and right 'iGame', reading bottom-to-top (verified from rotated official render crops)", lines=False)""",
    """    # Front traced geometric Mini / iGame raised letters (white-satin on subtle pocket floor, bottom-to-top reading)
    z_floor_front = sz_front - 0.35
    l_depth_f, l_embed_f = 0.30, 0.04
    txt_left, base_l = T.front_logo_word_local("Mini", emb_l["height"], l_depth_f, embed=l_embed_f, centers_y=emb_l["y_centers"])
    txt_right, base_r = T.front_logo_word_local("iGame", emb_r["height"], l_depth_f, embed=l_embed_f, centers_y=emb_r["y_centers"])
    txt_left = C.place_local(txt_left, (emb_l["center_xy"][0], base_l, z_floor_front), (0, 1, 0), (-1, 0, 0))
    txt_right = C.place_local(txt_right, (emb_r["center_xy"][0], base_r, z_floor_front), (0, 1, 0), (-1, 0, 0))
    C.add_feature(doc, g_cage, "Cage_FrontEmboss_Chrome", "正面左右几何浮雕字：左 Mini、右 iGame（描摹字形、浅白凸起）", C.compound([txt_left, txt_right]), (0.93, 0.94, 0.96), spec="Traced geometric glyph polygons ('Mini' M I N I at measured Y centers, 'iGame' i G a m e) placed at exact measured strip centers, top Z=39.75 < 39.8", lines=False)""")

# Top side details replacement (lines 170-216)
i_ts0 = txt.index("    # ================= 2. Top side details:")
i_ts1 = txt.index("    # ================= 3. Metal backplate =================")
top_new = """    # ================= 2. Top side details: MINI light plate, GEFORCE RTX letters, 8pin U collar =================
    # White ribs between grille slots are part of Cage_MetalFrame itself; add subtle inner dark grille depth rails below openings
    inner_rails = []
    for rx in (6.2, 44.0, 100.0, 138.8, 177.6):
        inner_rails.append(C.box_c(rx, 120.7, 13.7, 1.2, 1.2, 12.2))
    C.add_feature(doc, g_topside, "Cage_TopInnerFrameRibs", "顶部格栅窗内侧加强立筋（在槽内深处，不外凸）", C.compound(inner_rails), (0.80, 0.82, 0.84), lines=False)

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
    C.add_feature(doc, g_topside, "Cage_MINI_ARGB_LightPlate", "MINI 灯板柔光面板（奶白磨砂）", light_plate, (0.90, 0.96, 0.93), lines=False)
    mini_argb_txt = T.mini_logo_at(mini_t["cap_h"], depth=0.60, center=(mcx, npr_y + 0.15, mcz), ux=(1, 0, 0), uy=(0, 0, -1), embed=0.03, target_w=mini_t["target_w"])
    C.add_feature(doc, g_topside, "Cage_MINI_ARGB_Letters", "MINI 灯板精确几何字母（柔光白色）", mini_argb_txt, (0.98, 1.0, 0.99), spec="Traced geometric MINI wordmark on frosted light diffuser, raised to Y=122.90 < 123.0 envelope", lines=False)

    # GEFORCE RTX raised bright-silver letters on nameplate recess floor
    gt = ex["top_geforce"]
    geforce_top = T.fit_text_at("GEFORCE RTX", gt["height"], 0.75, (gt["center_xz"][0], npr_y, gt["center_xz"][1]), ux=(1, 0, 0), uy=(0, 0, -1), font=T.FONT_LOGO, embed=0.04, target_w=gt["width"], stretch=True)
    C.add_feature(doc, g_topside, "Cage_Top_GEFORCE_RTX", "顶部侧面 GEFORCE RTX 亮银立体浮雕字", geforce_top, (0.86, 0.88, 0.92), spec="Raised bright-silver GEFORCE RTX on measured nameplate band at Z center ~27.8 (measured from top_mini_argb_lit 2x4 pin homography)", lines=False)

    # White U collar lip around 8pin pocket on outer top face (Y up to 122.90 < 123.0)
    u_left = C.rbox_min(139.6, npr_y, 4.0, 1.2, 0.75, 18.2, 0.4, axis="Y")
    u_right = C.rbox_min(167.9, npr_y, 4.0, 1.2, 0.75, 18.2, 0.4, axis="Y")
    u_base = C.rbox_min(139.6, npr_y, 21.0, 29.5, 0.75, 1.4, 0.4, axis="Y")
    # Note: collar sits proud on solid top surface at Y=123 -> build on Y=123 outward to 122.90? Use recess floor around pocket edges.
    u_left = C.rbox(140.2, npr_y + 0.37, 13.2, 1.2, 0.74, 18.4, 0.4, axis="Y")
    u_right = C.rbox(168.5, npr_y + 0.37, 13.2, 1.2, 0.74, 18.4, 0.4, axis="Y")
    u_base = C.rbox(154.35, npr_y + 0.37, 21.8, 29.5, 0.74, 1.4, 0.4, axis="Y")
    C.add_feature(doc, g_topside, "Cage_8Pin_UCollar", "8pin 供电口 U 形包裹槽框压边", C.compound([u_left, u_right, u_base]), (0.92, 0.92, 0.91), lines=False)

"""
txt = txt[:i_ts0] + top_new + txt[i_ts1:]

# Backplate cut1 T cutout & step notch & counterbore depths
rep("""    for hx, hy in bp["perimeter_screws_xy"]:
        cut1.append(C.cyl_z(hx, hy, bz_out - 1.0, 1.4, bt + 2.0))           # through hole
        cut1.append(C.cyl_z(hx, hy, bz_out - 0.5, 2.6, 1.7))                 # screw head counterbore

    pcu = bp["power_cutout"]
    cut1.append(C.box_min(pcu["x_min"], pcu["y_bottom"], bz_out - 1.0, pcu["x_max"] - pcu["x_min"], (by1 + 3.0) - pcu["y_bottom"], bt + 2.0))
    # Small corner step notch near IO/gold-finger corner (reference backplate shape)
    cut1.append(C.box_min(bx0 - 0.5, by0 - 0.5, bz_out - 1.0, 5.5, 3.0, bt + 2.0))""",
    """    for hx, hy in bp["perimeter_screws_xy"]:
        cut1.append(C.cyl_z(hx, hy, bz_out - 1.0, 1.4, bt + 2.0))            # through hole
        cut1.append(C.cyl_z(hx, hy, bz_out - 0.5, 2.6, 1.35))                # counterbore floor at bz_out + 0.85

    cut1.append(C.poly_prism(bp["power_cutout_poly_xy"], bz_out - 1.0, bt + 2.0))
    # Measured low-Y outer edge small step notch at X 166.81..167.82
    cut1.append(C.box_min(166.81, by0 - 0.5, bz_out - 1.0, 1.01, 14.62 - (by0 - 0.5), bt + 2.0))""")

# Backplate groove passes (pass 2 & pass 3)
i_bp2 = txt.index("    # Pass 2 cuts: perimeter stadium groove, through vent slots, MINI deboss")
i_bp3 = txt.index("    bp_obj = C.add_feature(doc, g_bp, \"BP_MetalPlate\"")
bp_groove_new = """    # Pass 2 cuts: outer reference stadium groove, inner home-plate groove, vent slots, MINI deboss
    cut2 = []
    ogx0, ogy0, ogx1, ogy1, ogr = bp["outer_groove_rect_xyxy_r"]
    cut2.append(_ring_centerline_rect(ogx0, ogy0, ogx1, ogy1, ogr, 0.62, bz_out - 0.2, bz_out + 0.22))
    cut2.extend(_polyline_groove_shapes(bp["inner_groove_filleted_xy"], 0.65, bz_out - 0.2, bz_out + 0.24, closed=True))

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
        s = C.box_c(0, 0, 0, 190.0, bp["groove_width"], 0.36)
        s.rotate(V(0, 0, 0), V(0, 0, 1), bp["groove_angle_deg"])
        s.translate(V(bx_p, by_p, bz_out + 0.08))  # spans Z [bz_out-0.10, bz_out+0.26] -> 0.26 mm deep grooves
        s = s.common(clip_poly)
        if not s.isNull() and s.Volume > 0.5:
            groove_tools.append(s)
        d += pitch_n

    if groove_tools:
        plate = plate.cut(C.compound(groove_tools))

    # Clean re-cut of all openings, counterbores and MINI deboss so no groove ledges intrude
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
    recut.append(mini_cut_final)
    cut_og = _ring_centerline_rect(ogx0, ogy0, ogx1, ogy1, ogr, 0.62, bz_out - 0.2, bz_out + 0.22)
    recut.append(cut_og)
    recut.extend(_polyline_groove_shapes(bp["inner_groove_filleted_xy"], 0.65, bz_out - 0.2, bz_out + 0.24, closed=True))
    plate = plate.cut(C.compound(recut)).removeSplitter()

"""
txt = txt[:i_bp2] + bp_groove_new + txt[i_bp3:]

# BP MINI inlay proper Z placement
rep("""    mini_inlay = T.mini_logo_at(mb["size_xy"][1], depth=0.24, center=(mb["center"][0], mb["center"][1], bz_out + 0.36), ux=(1, 0, 0), uy=(0, -1, 0), embed=0.0)
    C.add_feature(doc, g_bp, "BP_MINI_DebossInlay", "背板 MINI 凹刻浅银嵌字", mini_inlay, (0.72, 0.73, 0.76), lines=False)""",
    """    # Inlay sits on pocket floor (bz_out + cut_depth_mini) and outer face is 0.04 mm below bz_out (no floating)
    mini_inlay = T.mini_logo_at(mb["size_xy"][1], depth=0.24, center=(mb["center"][0], mb["center"][1], bz_out + cut_depth_mini), ux=(1, 0, 0), uy=(0, -1, 0), embed=0.04, target_w=mb["size_xy"][0])
    C.add_feature(doc, g_bp, "BP_MINI_DebossInlay", "背板 MINI 精确凹刻嵌字（与凹槽齐平微沉）", mini_inlay, (0.80, 0.82, 0.85), lines=False)""")

# GEFORCE TM position
rep("""    g3 = T.fit_text_at("TM", 1.7, 0.04, (rb["center"][0] + rb["size_xy"][0] * 0.5 + 2.2, rb["center"][1] + 2.4, bz_out), ux=(1, 0, 0), uy=(0, -1, 0), font=T.FONT_TEXT, embed=0.02)""",
    """    g3 = T.fit_text_at("TM", 1.7, 0.04, (bp["tm_pos"][0], bp["tm_pos"][1], bz_out), ux=(1, 0, 0), uy=(0, -1, 0), font=T.FONT_TEXT, embed=0.02)""")

# Sticker print layout (top model line at lower Y, full barcode middle, SN bottom at higher Y)
rep("""    # Barcode band in middle of sticker (deterministic pseudo-random bar widths)
    bx_cur = sb["x_min"] + 2.2
    i_bar = 0
    while bx_cur < sb["x_max"] - 10.0:
        bw_b = 0.32 if (i_bar % 3) else 0.65
        bars.append(C.box_c(bx_cur, scy + 0.2, z_stk_out - 0.01, bw_b, 3.4, 0.02))
        bx_cur += bw_b + (0.38 if i_bar % 2 else 0.65)
        i_bar += 1
    t_line1 = T.fit_text_at("iGame GeForce RTX 5060 Ti Mini W OC 16GB", 1.05, 0.02, (scx - 0.8, scy - 3.5, z_stk_out), ux=(1, 0, 0), uy=(0, -1, 0), font=T.FONT_TEXT, embed=0.008, target_w=sw - 3.2, stretch=True)
    t_sn = T.fit_text_at("SN: 8D02K04BPXY0006", 1.15, 0.02, (scx - 5.2, scy + 3.8, z_stk_out), ux=(1, 0, 0), uy=(0, -1, 0), font=T.FONT_TEXT, embed=0.008, target_w=27.0, stretch=True)
    t_num = T.fit_text_at("1286", 1.15, 0.02, (sb["x_max"] - 4.5, scy + 3.8, z_stk_out), ux=(1, 0, 0), uy=(0, -1, 0), font=T.FONT_TEXT, embed=0.008)""",
    """    # Full-width barcode band between top model line and bottom SN line (as in photo)
    bx_cur = sb["x_min"] + 2.2
    i_bar = 0
    while bx_cur < sb["x_max"] - 2.4:
        bw_b = 0.28 if (i_bar % 3) else 0.56
        bars.append(C.box_c(bx_cur, scy - 0.2, z_stk_out + 0.005, bw_b, 3.2, 0.02))
        bx_cur += bw_b + (0.34 if i_bar % 2 else 0.55)
        i_bar += 1
    t_line1 = T.fit_text_at("iGame GeForce RTX 5060 Ti Mini W OC 16GB", 1.05, 0.02, (scx, sb["y_min"] + 1.75, z_stk_out), ux=(1, 0, 0), uy=(0, -1, 0), font=T.FONT_TEXT, embed=0.008, target_w=sw - 3.2, stretch=True)
    t_sn = T.fit_text_at("SN: 8D02K04BPXY0006", 1.2, 0.02, (sb["x_min"] + 13.8, sb["y_max"] - 1.75, z_stk_out), ux=(1, 0, 0), uy=(0, -1, 0), font=T.FONT_TEXT, embed=0.008, target_w=23.5, stretch=True)
    t_num = T.fit_text_at("1286", 1.25, 0.02, (sb["x_max"] - 4.8, sb["y_max"] - 1.75, z_stk_out), ux=(1, 0, 0), uy=(0, -1, 0), font=T.FONT_TEXT, embed=0.008, target_w=4.8, stretch=True)""")

# Screws & triangle badge block replacement
i_sc0 = txt.index("    # Backplate screws:\n")
i_sc1 = txt.index("    # ================= 4. I/O bracket =================")
sc_new = """    # Backplate screws: counterbored black ring + silver Phillips heads; dark cross inlays visible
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
    C.add_feature(doc, g_bp, "BP_TriangleBadge", "背板立体三角形边框与精确 iGame 徽标", C.compound([tri_ring, emblem]), (0.84, 0.86, 0.88), spec="Raised triangular bevel frame flush-topped with traced iGame emblem inside, positioned left of vent slot column per homography", lines=False)

"""
txt = txt[:i_sc0] + sc_new + txt[i_sc1:]

# IO bracket section replacement
i_io0 = txt.index("    # ================= 4. I/O bracket =================")
i_io1 = txt.index("    doc.recompute()\n\n    def collect_objs(g):")
io_new = """    # ================= 4. I/O bracket (homography-verified YZ outline, 7 vents, 6 screws, flanges) =================
    ix0 = io["plate_x_front"]
    ix1 = ix0 + io["plate_thickness"]
    ix_len = ix1 - ix0 + 2.0
    bracket = _yz_prism(io["outer_polygon_yz"], ix0, ix1 - ix0)

    # Cutouts on bracket main plane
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

    # Keep solid screw boss seats around all 6 measured screws (vents get U-notches around bosses instead of cutting through screws)
    boss_keep = []
    io_hole_tools = []
    for sy, sz in io["screws_yz"]:
        boss_keep.append(C.cyl_dir((ix0 - 1.0, sy, sz), (1, 0, 0), 2.95, ix_len + 2.0))
        # counterbore from outer face ix0 down to ix0 + 0.75, through hole r=1.05
        io_hole_tools.append(C.cyl_dir((ix0 - 0.3, sy, sz), (1, 0, 0), 2.45, 1.05))
        io_hole_tools.append(C.cyl_dir((ix0 - 0.3, sy, sz), (1, 0, 0), 1.05, (ix1 - ix0) + 0.8))

    vents_comp = C.compound(vent_cuts).cut(C.compound(boss_keep)) if vent_cuts else C.box_c(-100, 0, 0, 0.1, 0.1, 0.1)
    bracket = bracket.cut(C.compound(port_cuts + [vents_comp] + io_hole_tools)).removeSplitter()

    # High-Y bent side flange extending outward in -X to flange_outer_x (-13.5) with oval slot and outer notches
    fx_out = io["flange_outer_x"]
    flange_web = C.rbox_min(fx_out, 104.5, 4.9, (ix1 - fx_out), 1.8, 25.6, 0.5, axis="X")
    oval_slot = C.rbox(-8.8, 105.3, 18.5, 3.2, 4.2, 9.0, 1.5, axis="Y")
    fn1 = C.box_min(fx_out - 0.5, 104.0, 4.4, 2.6, 3.0, 3.4)
    fn2 = C.box_min(fx_out - 0.5, 104.0, 27.4, 2.6, 3.0, 3.4)
    flange_web = flange_web.cut(C.compound([oval_slot, fn1, fn2])).removeSplitter()

    # Vertical strap up to top mounting ear (fuses flange to horizontal thumbscrew tab)
    ear_web = C.box_min(-4.5, 105.0, 8.0, 2.5, 14.0, 18.0)
    # Horizontal L mounting tab in XZ plane at Y=118.0..119.5 reaching X = -13.5 with round thumbscrew hole and fork notches
    tab_top = C.rbox(-8.0, 118.75, 17.0, 11.0, 1.5, 16.0, 0.6, axis="Y")
    th_hole = C.cyl_dir((-8.2, 117.2, 17.0), (0, 1, 0), 2.4, 4.0)
    tn1 = C.box_min(-14.0, 117.5, 8.4, 2.9, 2.8, 2.8)
    tn2 = C.box_min(-14.0, 117.5, 23.0, 2.9, 2.8, 2.6)
    tab_top = tab_top.cut(C.compound([th_hole, tn1, tn2])).removeSplitter()

    bracket_all = bracket.fuse(flange_web).fuse(ear_web).fuse(tab_top).removeSplitter()
    # Re-drill thumbscrew through-hole cleanly in case fusions touched it
    bracket_all = bracket_all.cut(th_hole).removeSplitter()
    if bracket_all.Volume < 1000 or not bracket_all.isValid():
        raise RuntimeError("IO bracket fused shape invalid or too small")

    C.add_feature(doc, g_io, "IO_BracketPlate", "全高 I/O 金属挡板（实测 YZ 外形含双钩爪/V 缺口、7 个散热窗、4 接口冲孔、6 螺丝沉孔与 -X 外伸折耳法兰）", bracket_all, (0.80, 0.81, 0.83), spec="Nickel full-height bracket traced from homography of io_bracket_ports.jpg; main flat plate Z 4.7..31.1, fork hooks reach Y=-15.2, top flange reaches X=-13.5 giving exact 193.5 x 138.2 mm overall envelope", lines=False)
    C.add_feature(doc, g_io, "IO_StampCode_Print", "挡板左侧 5-HP-2-18 浅灰印字（简化）", C.box_c(ix0 - 0.02, 1.0, 11.5, 0.03, 1.2, 9.0), (0.45, 0.46, 0.48), lines=False)

    # Bracket Phillips screws on outer face X = ix0 (recessed in counterbores) + dark cross inlays
    io_screws = []
    io_crosses = []
    for sy, sz in io["screws_yz"]:
        io_screws.append(C.screw_at((ix0 + 0.22, sy, sz), normal=(-1, 0, 0), head_r=1.95, head_h=0.52, washer_r=0.0, washer_h=0.0, shank_r=0.85, shank_l=0.8, cross=True))
        io_crosses.append(_cross_mark_at((ix0 + 0.22, sy, sz), (-1, 0, 0), arm_len=2.2, w=0.34, protrude=0.04, embed=0.03))
    C.add_feature(doc, g_io, "IO_BracketScrews", "I/O 挡板固定十字螺丝（6 颗，沉孔内）", C.compound(io_screws), (0.80, 0.82, 0.85), lines=False)
    C.add_feature(doc, g_io, "IO_ScrewCrossMarks", "I/O 挡板螺丝十字暗纹", C.compound(io_crosses), (0.22, 0.23, 0.25), lines=False)

"""
txt = txt[:i_io0] + io_new + txt[i_io1:]

# Validation reject null/empty features
rep("""    feats = [o for o in all_objs if o.TypeId == "Part::Feature" and not o.Shape.isNull()]
    invalid = [o.Name for o in feats if not o.Shape.isValid()]""",
    """    feats = [o for o in all_objs if o.TypeId == "Part::Feature"]
    invalid = [o.Name for o in feats if o.Shape.isNull() or not o.Shape.isValid() or len(o.Shape.Solids) == 0]""")

# Remove stray placeholder stamp box? Replace IO_StampCode_Print simple box with neat vertical text 5-HP-2-18 instead of grey block
rep("""    C.add_feature(doc, g_io, "IO_StampCode_Print", "挡板左侧 5-HP-2-18 浅灰印字（简化）", C.box_c(ix0 - 0.02, 1.0, 11.5, 0.03, 1.2, 9.0), (0.45, 0.46, 0.48), lines=False)""",
    """    stamp_txt = T.fit_text_at("5-HP-2-18", 1.6, 0.02, (ix0, 1.2, 10.5), ux=(0, 0, 1), uy=(0, 1, 0), font=T.FONT_TEXT, embed=0.008, target_w=10.0, stretch=True)
    C.add_feature(doc, g_io, "IO_StampCode_Print", "挡板左侧 5-HP-2-18 浅灰钢印字", stamp_txt, (0.42, 0.43, 0.45), lines=False)""")

for idx, (old, new) in enumerate(reps):
    cnt = txt.count(old)
    assert cnt == 1, f"Exterior replacement {idx} expected 1 match, found {cnt}: {old[:100]!r}"

for old, new in reps:
    txt = txt.replace(old, new, 1)

path.write_text(txt, encoding="utf-8")
print(f"Applied {len(reps)} replacements to mod_exterior.py.")
