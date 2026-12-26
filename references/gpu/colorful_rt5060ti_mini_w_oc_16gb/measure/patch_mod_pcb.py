from pathlib import Path

path = Path("scripts/colorful_5060ti_mini_w_oc/mod_pcb.py")
txt = path.read_text(encoding="utf-8")
reps = []


def rep(old, new):
    reps.append((old, new))


rep("""        self.res_bodies = {"front": [], "back": []}
""", """        self.res_bodies = {"front": [], "back": []}
        self.boxes = {"front": [], "back": []}

    def spot_free(self, cx, cy, w, h, side="front", gap=0.2):
        for bx, by, bw, bh in self.boxes[side]:
            if abs(bx - cx) < (bw + w) * 0.5 + gap and abs(by - cy) < (bh + h) * 0.5 + gap:
                return False
        return True
""")

rep("""        self.ends[side].extend(ends)
""", """        self.ends[side].extend(ends)
        self.boxes[side].append((cx, cy, W if abs(angle - 90.0) < 1.0 else L, L if abs(angle - 90.0) < 1.0 else W))
""")

rep("""    # Keepout & hole registries for auto-placement of MLCCs (prevents overlapping passives)
    keep_front = []
    keep_back = []
    hole_list = []
""", """    # Keepout & hole registries for auto-placement of MLCCs (prevents overlapping passives)
    keep_front = []
    keep_back = []
    hole_list = []
    silk_front_extra = []
""")

rep("""    for hx, hy in p["pcb"]["core_spring_holes"]:
        hd = p["pcb"]["core_spring_hole_diam"]
        drill_tools.append(C.cyl_z(hx, hy, z_back - 1, hd * 0.5, t_pcb + 2))
        hole_list.append((hx, hy, hd * 0.5 + 0.8))
    pcb_shape = pcb_shape.cut(C.compound(drill_tools)).removeSplitter()

    # Copper mounting rings on front & back around copper-ring holes
    rings = []
    for hx, hy, hd, rd in p["pcb"]["copper_mount_holes"]:
        rings.append(C.annulus_z(hx, hy, z_front - 0.01, rd * 0.5, hd * 0.5, 0.045))
        rings.append(C.annulus_z(hx, hy, z_back - 0.035, rd * 0.5, hd * 0.5, 0.045))
    # Metallic pads around core spring holes
    for hx, hy in p["pcb"]["core_spring_holes"]:
        rings.append(C.annulus_z(hx, hy, z_front - 0.01, 2.5, 1.6, 0.04))
        rings.append(C.annulus_z(hx, hy, z_back - 0.04, 2.5, 1.6, 0.045))
""", """    for hx, hy in p["pcb"]["core_spring_holes"]:
        hd = p["pcb"]["core_spring_hole_diam"]
        drill_tools.append(C.cyl_z(hx, hy, z_back - 1, hd * 0.5, t_pcb + 2))
        hole_list.append((hx, hy, hd * 0.5 + 0.8))
    for hx, hy, hd in p["pcb"].get("extra_drill_holes", []):
        drill_tools.append(C.cyl_z(hx, hy, z_back - 1, hd * 0.5, t_pcb + 2))
        hole_list.append((hx, hy, hd * 0.5 + 0.6))
    pcb_shape = pcb_shape.cut(C.compound(drill_tools)).removeSplitter()

    # Copper mounting rings on front & back around copper-ring holes (bright exposed copper rings)
    rings = []
    for hx, hy, hd, rd in p["pcb"]["copper_mount_holes"]:
        rings.append(C.annulus_z(hx, hy, z_front - 0.01, rd * 0.5, hd * 0.5, 0.045))
        rings.append(C.annulus_z(hx, hy, z_back - 0.035, rd * 0.5, hd * 0.5, 0.045))
    # Spring screw holes have dark solder-mask pads / dark hole interiors (no bright silver rings on front)
    dark_hole_rings = []
    for hx, hy in p["pcb"]["core_spring_holes"]:
        dark_hole_rings.append(C.annulus_z(hx, hy, z_front - 0.01, 3.5, hd * 0.5 if (hd := p["pcb"]["core_spring_hole_diam"]) else 1.6, 0.03))
        dark_hole_rings.append(C.annulus_z(hx, hy, z_back - 0.025, 3.5, p["pcb"]["core_spring_hole_diam"] * 0.5, 0.03))
    for hx, hy, hd in p["pcb"].get("extra_drill_holes", []):
        dark_hole_rings.append(C.annulus_z(hx, hy, z_back - 0.025, hd * 0.5 + 0.7, hd * 0.5, 0.03))
""")

rep("""    C.add_feature(doc, g_board, "PCB_MountRings", "安装孔露铜环与弹簧孔焊环 · 正反双面", C.compound(rings), p_color(p, "gold"), spec="Bare copper plated rings on 7 PCB mounting holes", lines=False)
""", """    C.add_feature(doc, g_board, "PCB_MountRings", "7 个安装孔露铜环 · 正反双面", C.compound(rings), p_color(p, "gold"), spec="Bare copper plated rings on 7 PCB mounting holes", lines=False)
    C.add_feature(doc, g_board, "PCB_SpringHoleDarkPads", "核心弹簧孔深色阻焊盘与背面固定孔黑环", C.compound(dark_hole_rings), (0.09, 0.10, 0.11), lines=False)
""")

rep("""    # Silver stiffener ring on substrate top around die
    ring_out = C.rbox(gcx, gcy, sub_top + 0.14, gp["substrate_w"] - 3.2, gp["substrate_h"] - 3.2, 0.28, 0.2, axis="Z")
    ring_in = C.box_c(gcx, gcy, sub_top + 0.14, gp["die_w"] + 2.6, gp["die_h"] + 2.6, 1.0)
    stiff_ring = ring_out.cut(ring_in)
    # Fine solder ball / capacitor dots on substrate ring between stiffener and die
    dots = []
    dw, dh = gp["die_w"] * 0.5 + 1.6, gp["die_h"] * 0.5 + 1.6
    for i in range(14):
        fx = gcx - dw + (2 * dw) * i / 13.0
        for sy in (gcy - dh, gcy + dh):
            dots.append(C.box_c(fx, sy, sub_top + 0.12, 0.45, 0.45, 0.24))
    for i in range(18):
        fy = gcy - dh + (2 * dh) * i / 17.0
        for sx in (gcx - dw, gcx + dw):
            dots.append(C.box_c(sx, fy, sub_top + 0.12, 0.45, 0.45, 0.24))
""", """    # Narrow dark stiffener/seal ring close around die + dense fine silver micro-cap/solder dot ring
    ring_out = C.rbox(gcx, gcy, sub_top + 0.10, gp["die_w"] + 3.6, gp["die_h"] + 3.6, 0.20, 0.15, axis="Z")
    ring_in = C.box_c(gcx, gcy, sub_top + 0.10, gp["die_w"] + 1.2, gp["die_h"] + 1.2, 0.6)
    stiff_ring = ring_out.cut(ring_in)
    dots = []
    dw, dh = gp["die_w"] * 0.5 + 2.5, gp["die_h"] * 0.5 + 2.5
    for i in range(30):
        fx = gcx - dw + (2 * dw) * i / 29.0
        for sy in (gcy - dh, gcy + dh):
            dots.append(C.box_c(fx, sy, sub_top + 0.08, 0.28, 0.28, 0.16))
    for i in range(36):
        fy = gcy - dh + (2 * dh) * i / 35.0
        for sx in (gcx - dw, gcx + dw):
            dots.append(C.box_c(sx, fy, sub_top + 0.08, 0.28, 0.28, 0.16))
""")

rep("""    C.add_feature(doc, g_gpu, "PCB_GPU_Die", "GB206-300-A1 裸硅核心 die · 约 181 mm²", die, p_color(p, "die"), spec="Bare silicon die ~12.3 x 14.75 mm (~181 mm2 area per GPU-Z), TSMC 4N, 4608 CUDA", lines=True)
    C.add_feature(doc, g_gpu, "PCB_GPU_StiffenerAndDots", "基板金属密封框与周边微焊点阵列", C.compound([stiff_ring] + dots), p_color(p, "silver"), spec="Substrate perimeter stiffener frame and die perimeter micro passives/solder pads", lines=False)
""", """    C.add_feature(doc, g_gpu, "PCB_GPU_Die", "GB206-300-A1 裸硅核心 die · 约 181 mm²", die, p_color(p, "die"), spec="Bare silicon die ~12.6 x 15.0 mm (~181 mm2 area per GPU-Z), TSMC 4N, 4608 CUDA", lines=False)
    C.add_feature(doc, g_gpu, "PCB_GPU_Stiffener", "核心周边窄深色密封框", stiff_ring, (0.28, 0.30, 0.32), lines=False)
    C.add_feature(doc, g_gpu, "PCB_GPU_MicroDots", "核心周边高密度微焊点/微电容点环", C.compound(dots), p_color(p, "silver"), lines=False)
    pin1_tri = C.poly_prism([(gcx - gp["substrate_w"] * 0.5 + 0.8, gcy + gp["substrate_h"] * 0.5 - 0.8), (gcx - gp["substrate_w"] * 0.5 + 2.8, gcy + gp["substrate_h"] * 0.5 - 0.8), (gcx - gp["substrate_w"] * 0.5 + 0.8, gcy + gp["substrate_h"] * 0.5 - 2.8)], sub_top - 0.02, 0.06)
    C.add_feature(doc, g_gpu, "PCB_GPU_Pin1Triangle", "基板左上角黄色 Pin1 三角标记", pin1_tri, (0.88, 0.76, 0.20), lines=False)
    silk_front_extra.append(T.fit_text_at("G1", 2.8, 0.025, (95.5, 41.5, z_front), ux=(1, 0, 0), uy=(0, 1, 0), font=T.FONT_TEXT, embed=0.01))
    keep_front.append((95.5, 41.5, 6.0, 4.5))
""")

# Back memory text orientation ux=(-1,0,0), uy=(0,1,0)
rep("""        # Marking on back chip outer (-Z) face, readable with gold fingers up (ux=+X, uy=-Y)
        mem_texts.append(C.compound([
            T.fit_text_at("SAMSUNG", 1.1, 0.012, (cx, cy - 1.8, z_back - mh), ux=(1, 0, 0), uy=(0, -1, 0), font=T.FONT_TEXT, embed=0.004, target_w=min(wx - 2.0, 8.0), stretch=True),
            T.fit_text_at("K4VAF325ZC", 0.85, 0.012, (cx, cy + 1.2, z_back - mh), ux=(1, 0, 0), uy=(0, -1, 0), font=T.FONT_TEXT, embed=0.004, target_w=min(wx - 1.8, 10.0), stretch=True),
        ]))""", """        # Back face (-Z outward normal): reading direction -X, glyph up +Y
        mem_texts.append(C.compound([
            T.fit_text_at("SAMSUNG", 1.1, 0.01, (cx, cy + 1.6, z_back - mh), ux=(-1, 0, 0), uy=(0, 1, 0), font=T.FONT_TEXT, embed=0.004, target_w=min(wx - 2.0, 8.5), stretch=True),
            T.fit_text_at("K4VAF325ZC", 0.85, 0.01, (cx, cy - 1.3, z_back - mh), ux=(-1, 0, 0), uy=(0, 1, 0), font=T.FONT_TEXT, embed=0.004, target_w=min(wx - 1.8, 10.5), stretch=True),
        ]))""")

# Left 100 horizontal caps & C column & mem caps
rep("""    # Polymer caps left (input) & right (output) & memory
    pw, ph = v["poly_cap_size_xy"]
    for cy in v["core_left_caps_ys"]:
        b, m, w = _poly_cap(v["core_left_caps_x"], cy, pw, ph, v["poly_cap_h"], z_front, "front")
        cap_bodies_all.append(b); cap_metals_all.append(m); cap_whites_all.append(w)
        keep_front.append((v["core_left_caps_x"], cy, pw + 0.4, ph + 0.4))
    for cy in v["core_right_caps_ys"]:
        b, m, w = _poly_cap(v["core_right_caps_x"], cy, pw, ph, v["poly_cap_h"], z_front, "front")
        cap_bodies_all.append(b); cap_metals_all.append(m); cap_whites_all.append(w)
        keep_front.append((v["core_right_caps_x"], cy, pw + 0.4, ph + 0.4))
""", """    # Left 6 input polymer caps: HORIZONTAL (6.6 X x 4.3 Y), X-end silver electrodes, left '100' + right grey square box with dark '+'
    pw, ph = v["poly_cap_size_xy"]
    lc_wx, lc_hy = v.get("core_left_cap_size_xy", [6.6, 4.3])
    lc_h = v["poly_cap_h"]
    cap_dark_plus = []
    for cy in v["core_left_caps_ys"]:
        cx = v["core_left_caps_x"]
        zc = z_front + lc_h * 0.5
        cap_bodies_all.append(C.rbox(cx, cy, zc, lc_wx, lc_hy, lc_h, 0.15, axis="Z"))
        for sgn in (-1, 1):
            ex = cx + sgn * (lc_wx * 0.5 - 0.35)
            cap_metals_all.append(C.box_c(ex, cy, zc, 0.8, lc_hy + 0.08, lc_h + 0.03))
        fz = z_front + lc_h
        cap_whites_all.append(C.box_c(cx + 2.4, cy, fz + 0.005, 1.75, 1.75, 0.03))
        cap_dark_plus.append(C.box_c(cx + 2.4, cy, fz + 0.03, 1.12, 0.26, 0.02))
        cap_dark_plus.append(C.box_c(cx + 2.4, cy, fz + 0.03, 0.26, 1.12, 0.02))
        cap_whites_all.append(T.fit_text_at("100", 1.25, 0.02, (cx - 1.55, cy, fz), ux=(1, 0, 0), uy=(0, 1, 0), font=T.FONT_TEXT, embed=0.01))
        keep_front.append((cx, cy, lc_wx + 0.9, lc_hy + 0.6))
        # white silk reference ticks beside left caps
        silk_front_extra.append(C.box_c(cx - lc_wx * 0.5 - 1.3, cy + 1.0, z_front + 0.012, 1.2, 0.22, 0.025))
        silk_front_extra.append(C.box_c(cx - lc_wx * 0.5 - 1.3, cy - 0.2, z_front + 0.012, 1.5, 0.22, 0.025))

    # Right C-column: 10 slim dark caps (no '+' polarity box), Y pitch ~5.55 mm, with C-designator silk
    c_names = ["C413", "C88", "C1425", "C75", "C1426", "C76", "C1424", "C1431", "C1432", "C242"]
    c_cx = v.get("core_c_col_x", 54.3)
    c_wx, c_hy = v.get("core_c_col_size_xy", [3.0, 4.2])
    c_bodies = []
    for i, cy in enumerate(v.get("core_c_col_ys", [])):
        cx = c_cx
        c_bodies.append(C.rbox(cx, cy, z_front + 0.75, c_wx, c_hy, 1.5, 0.2, axis="Z"))
        for sgn in (-1, 1):
            cap_metals_all.append(C.box_c(cx, cy + sgn * (c_hy * 0.5 - 0.3), z_front + 0.6, c_wx + 0.1, 0.65, 1.2))
        silk_front_extra.append(T.fit_text_at(c_names[i] if i < len(c_names) else f"C{i}", 0.95, 0.02, (cx + 2.35, cy, z_front), ux=(1, 0, 0), uy=(0, 1, 0), font=T.FONT_TEXT, embed=0.008, target_w=3.4, stretch=True))
        keep_front.append((cx + 1.4, cy, 7.2, c_hy + 0.5))
    if c_bodies:
        C.add_feature(doc, g_vrm, "PCB_VRM_ColSlimCaps10", "核心右侧 C 列 10 颗细长黑电容（无 + 框，330 类）", C.compound(c_bodies), (0.15, 0.16, 0.17), lines=False)
""")

# Guard R10 top text overlap? Keep R10 text, aux inductor marks guard & copper pads
rep("""    # Aux inductors
    for ai in v["aux_inductors"]:
        cx, cy = ai["center"]
        wx, hy = ai["size_xy"]
        h = ai["h"]
        ind_bodies.append(C.rbox(cx, cy, z_front + h * 0.5, wx, hy, h, 0.3, axis="Z"))
        for sgn in (-1, 1):
            ind_caps.append(C.box_c(cx + sgn * (wx * 0.5 - 0.2), cy, z_front + 0.5, 0.55, hy - 0.4, 1.0))
        ind_texts.append(T.fit_text_at(ai["mark"], 1.6, 0.03, (cx, cy, z_front + h), ux=(1, 0, 0), uy=(0, 1, 0), font=T.FONT_TEXT, embed=0.02))
        keep_front.append((cx, cy, wx + 0.8, hy + 0.8))
""", """    # Aux inductors with exposed orange-copper solder pad base and realistic small body sizes
    aux_cu_pads = []
    for ai in v["aux_inductors"]:
        cx, cy = ai["center"]
        wx, hy = ai["size_xy"]
        h = ai["h"]
        aux_cu_pads.append(C.rbox(cx, cy, z_front + 0.08, wx + 1.5, hy + 1.5, 0.16, 0.25, axis="Z"))
        ind_bodies.append(C.rbox(cx, cy, z_front + h * 0.5 + 0.08, wx, hy, h, 0.3, axis="Z"))
        for sgn in (-1, 1):
            ind_caps.append(C.box_c(cx + sgn * (wx * 0.5 - 0.15), cy, z_front + 0.55, 0.45, hy - 0.4, 1.0))
        if ai.get("mark"):
            ind_texts.append(T.fit_text_at(ai["mark"], 1.45, 0.03, (cx, cy + 0.7, z_front + h + 0.08), ux=(1, 0, 0), uy=(0, 1, 0), font=T.FONT_TEXT, embed=0.015))
            if ai["mark"] in ("2R2", "1R0"):
                ind_texts.append(T.fit_text_at("2535" if ai["mark"] == "2R2" else "2534", 0.95, 0.025, (cx, cy - 1.2, z_front + h + 0.08), ux=(1, 0, 0), uy=(0, 1, 0), font=T.FONT_TEXT, embed=0.015))
        keep_front.append((cx, cy, wx + 1.8, hy + 1.8))
    C.add_feature(doc, g_vrm, "PCB_VRM_AuxCuPads", "辅助小电感外露橙色铜焊盘底座", C.compound(aux_cu_pads), (0.80, 0.50, 0.22), lines=False)
""")

rep("""    C.add_feature(doc, g_vrm, "PCB_VRM_IndMarkings", "电感顶部印字 R10 / R20 / R22 / 2R2", C.compound(ind_texts), p_color(p, "inductor_text"), lines=False)""",
    """    C.add_feature(doc, g_vrm, "PCB_VRM_IndMarkings", "电感印字与左电容极性方框内 '+'", C.compound(ind_texts + cap_dark_plus), p_color(p, "inductor_text"), lines=False)""")

rep("""    C.add_feature(doc, g_vrm, "PCB_VRM_PolyCaps", "聚合物电容本体（左 6 输入 + 右 7 输出 + 显存 2 颗 100uF）", C.compound(cap_bodies_all), p_color(p, "cap_polymer"), spec="Conductive polymer capacitors 7343-class with polarity markings", lines=False)""",
    """    C.add_feature(doc, g_vrm, "PCB_VRM_PolyCaps", "聚合物电容本体（左 6 横放 100uF + 显存 2 颗 100）", C.compound(cap_bodies_all), p_color(p, "cap_polymer"), spec="Conductive polymer capacitors with measured horizontal orientation on left input column", lines=False)""")

# BIOS size + 330 block + extra ICs (U4, U5, U51, U61)
rep("""    bios_b, bios_l = _ic_soic(v["bios_ic"]["center"][0], v["bios_ic"]["center"][1], z_front, 5.0, 6.2, v["bios_ic"]["h"], n_pins_side=4, pitch=1.27)""",
    """    bios_b, bios_l = _ic_soic(v["bios_ic"]["center"][0], v["bios_ic"]["center"][1], z_front, v["bios_ic"]["size_xy"][0], v["bios_ic"]["size_xy"][1], v["bios_ic"]["h"], n_pins_side=4, pitch=1.4)""")

rep("""    ic330 = v["ind_330_top"]
    b330 = C.rbox(ic330["center"][0], ic330["center"][1], z_front + ic330["h"] * 0.5, ic330["size_xy"][0], ic330["size_xy"][1], ic330["h"], 0.25, axis="Z")
    t330 = T.fit_text_at("330", 1.6, 0.03, (ic330["center"][0], ic330["center"][1], z_front + ic330["h"]), ux=(0, 1, 0), uy=(-1, 0, 0), font=T.FONT_TEXT, embed=0.02)
    C.add_feature(doc, g_smd, "PCB_SMD_SmallICs", "BIOS 芯片 (U3)、8pin 驱动 IC (U13) 及引脚", C.compound([bios_b, bios_l, ht_b, ht_l]), p_color(p, "ic_black"), lines=False)
    C.add_feature(doc, g_smd, "PCB_SMD_330Inductor", "顶部 330 屏蔽小电感与印字", C.compound([b330, t330]), p_color(p, "inductor"), lines=False)
""", """    ic330 = v["ind_330_top"]
    b330 = C.rbox(ic330["center"][0], ic330["center"][1], z_front + ic330["h"] * 0.5, ic330["size_xy"][0], ic330["size_xy"][1], ic330["h"], 0.25, axis="Z")
    b330_ends = C.compound([
        C.box_c(ic330["center"][0], ic330["center"][1] + sgn * (ic330["size_xy"][1] * 0.5 - 0.35), z_front + ic330["h"] * 0.45, ic330["size_xy"][0] + 0.1, 0.75, ic330["h"] * 0.9)
        for sgn in (-1, 1)
    ])
    C.add_feature(doc, g_smd, "PCB_SMD_SmallICs", "BIOS 芯片 (U3)、8pin 驱动 IC (U13) 及引脚", C.compound([bios_b, bios_l, ht_b, ht_l]), p_color(p, "ic_black"), lines=False)
    C.add_feature(doc, g_smd, "PCB_SMD_330Inductor", "顶部 C1321 位旁长圆角黑电容/电感本体", b330, p_color(p, "chip_black"), lines=False)
    C.add_feature(doc, g_smd, "PCB_SMD_330InductorEnds", "C1321 块两端银电极", b330_ends, p_color(p, "silver"), lines=False)
    silk_front_extra.append(T.fit_text_at("C1321", 1.2, 0.02, (90.5, 105.5, z_front), ux=(0, 1, 0), uy=(-1, 0, 0), font=T.FONT_TEXT, embed=0.01, target_w=6.8, stretch=True))
    silk_front_extra.append(T.fit_text_at("U3", 1.4, 0.02, (76.3, 100.0, z_front), ux=(1, 0, 0), uy=(0, 1, 0), font=T.FONT_TEXT, embed=0.01))
    silk_front_extra.append(T.fit_text_at("U503", 1.3, 0.02, (76.5, 114.0, z_front), ux=(1, 0, 0), uy=(0, 1, 0), font=T.FONT_TEXT, embed=0.01))

    ex_bodies, ex_leads = [], []
    for eic in p["pcb"].get("extra_small_ics", []):
        ecx, ecy = eic["center"]
        ewx, ehy = eic["size_xy"]
        if eic["kind"] == "qfn":
            eb, el = _qfn32(ecx, ecy, z_front, "front", size=min(ewx, ehy), h=eic["h"])
        else:
            eb, el = _ic_soic(ecx, ecy, z_front, ewx, ehy, eic["h"], n_pins_side=4, pitch=0.75)
        ex_bodies.append(eb)
        ex_leads.append(el)
        keep_front.append((ecx, ecy, ewx + 2.0, ehy + 2.0))
    if ex_bodies:
        C.add_feature(doc, g_smd, "PCB_SMD_U4_U5_U51_ICs", "右下 U5 / 左下 U4 / 8pin 旁 U51,U61 补充芯片本体", C.compound(ex_bodies), p_color(p, "chip_black"), lines=False)
        C.add_feature(doc, g_smd, "PCB_SMD_U4_U5_Leads", "U4/U5/U51/U61 芯片引脚焊端", C.compound(ex_leads), p_color(p, "solder"), lines=False)
        silk_front_extra.append(T.fit_text_at("U5", 1.35, 0.02, (158.0, 31.0, z_front), ux=(1, 0, 0), uy=(0, 1, 0), font=T.FONT_TEXT, embed=0.01))
        silk_front_extra.append(T.fit_text_at("U4", 1.25, 0.02, (29.0, 24.2, z_front), ux=(1, 0, 0), uy=(0, 1, 0), font=T.FONT_TEXT, embed=0.01))
""")

# 8pin latch, solder U loops & back silver rings
rep("""    latch = C.rbox(bx_c, by1 - 2.0, z_front + bh_z + 0.25, 5.5, 3.2, 0.5, 0.2, axis="Z")
    body = body.fuse(rib).fuse(latch).removeSplitter()""", """    body = body.fuse(rib).removeSplitter()""")

rep("""    solder_front, gold_back_rings, solder_back_bumps = [], [], []
    for px in p8["pin_cols_x"]:
        for sy in p8["solder_rows_y"]:
            # L-shaped bent leg from housing bottom to pad
            solder_front.append(C.box_c(px, sy, z_front + 0.08, 1.3, 2.2, 0.16))
            solder_front.append(C.box_c(px, sy, z_front + 0.55, 0.65, 0.65, 1.1))
            # solder bump on PCB back
            gold_back_rings.append(C.annulus_z(px, sy, z_back - 0.06, 1.35, 0.55, 0.06))
            solder_back_bumps.append(C.cyl_z(px, sy, z_back - 0.45, 0.6, 0.45))
    C.add_feature(doc, g_conn, "PCB_Conn_8Pin_Housing", "单 8pin PCIe 供电插座胶壳 · 右弯 2×4 卧式（插孔朝上 +Y）", body, p_color(p, "conn_8pin"), spec="PCIe CEM 8.2.1 2x4 right-angle through-hole receptacle; 4.2 mm pin pitch; mating opening on +Y top face; Colorful grey-blue housing", lines=False)
    C.add_feature(doc, g_conn, "PCB_Conn_8Pin_Contacts", "8pin 插孔内金属端子与焊脚焊点（正面 U 形焊点 + 背面 8 个镀金焊环）", C.compound(well_pins + solder_front + gold_back_rings + solder_back_bumps), p_color(p, "gold"), spec="8 pin contacts on 4.2mm grid, front solder tails and back annular plated pads visible in teardown", lines=False)
    # Contacts split color: make well pins/solder silver instead of all gold -> separate object for solder
    doc.getObject("PCB_Conn_8Pin_Contacts").ViewObject.ShapeColor = (0.80, 0.82, 0.84)
    C.add_feature(doc, g_conn, "PCB_Conn_8Pin_BackGoldRings", "8pin 背面镀金焊盘环", C.compound(gold_back_rings), p_color(p, "gold_pad"), lines=False)
    # Remove gold rings from mixed contact compound to avoid duplicate overlapping solids: rebuild contacts cleanly
    doc.removeObject("PCB_Conn_8Pin_Contacts")
    C.add_feature(doc, g_conn, "PCB_Conn_8Pin_SolderPins", "8pin 插孔内端子与焊接引脚/锡点", C.compound(well_pins + solder_front + solder_back_bumps), p_color(p, "solder"), lines=False)""",
    """    solder_front, back_silver_rings, back_pin_holes, u_loops_front = [], [], [], []
    for px in p8["pin_cols_x"]:
        for sy in p8["solder_rows_y"]:
            solder_front.append(C.box_c(px, sy, z_front + 0.08, 2.4, 2.0, 0.16))
            u_pts = [(px - 1.15, sy, z_front + 0.1), (px - 1.15, sy, z_front + 2.3), (px + 1.15, sy, z_front + 2.3), (px + 1.15, sy, z_front + 0.1)]
            u_loops_front.append(C.pipe_from_points(u_pts, diameter=0.8, bend_radius=0.55))
            # Back side: bright silver solder ring OD ~4.0 mm, ID ~1.4 mm + dark pin hole core
            back_silver_rings.append(C.annulus_z(px, sy, z_back - 0.07, 2.0, 0.7, 0.075))
            back_pin_holes.append(C.cyl_z(px, sy, z_back - 0.08, 0.68, 0.06))
    C.add_feature(doc, g_conn, "PCB_Conn_8Pin_Housing", "单 8pin PCIe 供电插座胶壳 · 右弯 2×4 卧式（插孔朝上 +Y）", body, p_color(p, "conn_8pin"), spec="PCIe CEM 8.2.1 2x4 right-angle through-hole receptacle; 4.2 mm pin pitch; mating opening on +Y top face", lines=False)
    C.add_feature(doc, g_conn, "PCB_Conn_8Pin_SolderPins", "8pin 插孔内端子与正面焊盘焊锡", C.compound(well_pins + solder_front), p_color(p, "solder"), lines=False)
    C.add_feature(doc, g_conn, "PCB_Conn_8Pin_SolderULoops", "8pin 正面 8 个醒目银色 U 形立焊环", C.compound(u_loops_front), p_color(p, "solder"), lines=False)
    C.add_feature(doc, g_conn, "PCB_Conn_8Pin_BackSilverRings", "8pin 背面 8 个银白焊锡大圆环（OD 4.0mm）", C.compound(back_silver_rings), p_color(p, "solder"), lines=False)
    C.add_feature(doc, g_conn, "PCB_Conn_8Pin_BackPinHoles", "8pin 背面中心针孔", C.compound(back_pin_holes), (0.07, 0.08, 0.09), lines=False)
    silk_front_extra.append(T.fit_text_at("J4", 1.5, 0.02, (145.0, 109.0, z_front), ux=(1, 0, 0), uy=(0, 1, 0), font=T.FONT_TEXT, embed=0.01))""")

# Headers long slot & silk position
rep("""        # 4 pin holes at 2.0mm pitch on top face
        holes = []
        for k in range(4):
            px = cx - 3.0 + k * 2.0
            holes.append(C.box_c(px, cy, z_front + h - 1.0, 0.95, 0.95, 2.6))
            hdr_pins.append(C.box_c(px, cy, z_front + h - 2.2, 0.35, 0.35, 1.4))
        b = b.cut(C.compound(holes))
        # side latch wall
        latch = C.box_c(cx, cy - hy * 0.5 + 0.35, z_front + h + 0.3, wx * 0.45, 0.7, 0.6)
        hdr_bodies.append(b.fuse(latch).removeSplitter())
        hdr_marks.append(T.fit_text_at(hd["name"], 1.2, 0.025, (cx, cy - hy * 0.5 - 1.3, z_front), ux=(1, 0, 0), uy=(0, 1, 0), font=T.FONT_TEXT, embed=0.01))""",
    """        # Single long mating slot on top face with 4 gold pins inside
        slot = C.box_c(cx, cy, z_front + h - 0.8, wx - 2.2, 2.4, 2.4)
        b = b.cut(slot)
        for k in range(4):
            px = cx - 3.0 + k * 2.0
            hdr_pins.append(C.box_c(px, cy, z_front + h - 1.6, 0.36, 0.36, 1.8))
        hdr_bodies.append(b)
        hdr_marks.append(T.fit_text_at(hd["name"], 1.3, 0.025, (cx, cy - hy * 0.5 - 0.95, z_front), ux=(1, 0, 0), uy=(0, 1, 0), font=T.FONT_TEXT, embed=0.01))""")

# Back IC marks from params mark + back text direction
rep("""    ic_marks = C.compound([
        T.fit_text_at("AOZ73004", 0.62, 0.01, (u21["center"][0], u21["center"][1], z_back - 0.75), ux=(1, 0, 0), uy=(0, -1, 0), font=T.FONT_TEXT, embed=0.003, target_w=3.4, stretch=True),
        T.fit_text_at("uS5650Q", 0.7, 0.01, (u10["center"][0], u10["center"][1], z_back - 0.75), ux=(1, 0, 0), uy=(0, -1, 0), font=T.FONT_TEXT, embed=0.003, target_w=3.2, stretch=True),
    ])""",
    """    ic_marks = C.compound([
        T.fit_text_at(u21.get("mark", "uS5650Q"), 0.72, 0.01, (u21["center"][0], u21["center"][1], z_back - 0.75), ux=(-1, 0, 0), uy=(0, 1, 0), font=T.FONT_TEXT, embed=0.003, target_w=3.3, stretch=True),
        T.fit_text_at(u10.get("mark", "ENCO"), 0.8, 0.01, (u10["center"][0], u10["center"][1], z_back - 0.75), ux=(-1, 0, 0), uy=(0, 1, 0), font=T.FONT_TEXT, embed=0.003, target_w=2.9, stretch=True),
    ])""")

rep("""    back_cap_bodies, back_cap_marks = [], []
    for bc in p["pcb_back_extra"]["cap330_back"]:
        cx, cy = bc["center"]
        wx, hy = bc["size_xy"]
        b, m, w = _poly_cap(cx, cy, wx, hy, 1.8, z_back, "back")
        back_cap_bodies.append(b)
        back_ic_leads.append(m)
        cap_bodies_all  # keep clean
        keep_back.append((cx, cy, wx + 0.8, hy + 0.8))""",
    """    back_cap_bodies, back_cap_marks = [], []
    for bc in p["pcb_back_extra"]["cap330_back"]:
        cx, cy = bc["center"]
        wx, hy = bc["size_xy"]
        b, m, w = _poly_cap(cx, cy, wx, hy, 1.8, z_back, "back")
        back_cap_bodies.append(b)
        back_ic_leads.append(m)
        back_cap_marks.append(w)
        keep_back.append((cx, cy, wx + 0.8, hy + 0.8))""")

rep("""    C.add_feature(doc, g_back, "PCB_Back_Cap330", "背面辅助聚合物电容（330 标识区）", C.compound(back_cap_bodies), p_color(p, "cap_polymer"), lines=False)""",
    """    C.add_feature(doc, g_back, "PCB_Back_Cap330", "背面辅助聚合物电容（330 标识区）", C.compound(back_cap_bodies), p_color(p, "cap_polymer"), lines=False)
    C.add_feature(doc, g_back, "PCB_Back_Cap330Marks", "背面辅助电容极性标记", C.compound(back_cap_marks), p_color(p, "silk_white"), lines=False)
    C.add_feature(doc, g_back, "PCB_Back_Cap330Labels", "背面电容位号标记与去耦", C.compound(back_cap_marks[:0]) if False else T.fit_text_at("330", 1.0, 0.01, (p["pcb_back_extra"]["cap330_back"][0]["center"][0], p["pcb_back_extra"]["cap330_back"][0]["center"][1], z_back - 1.8), ux=(-1, 0, 0), uy=(0, 1, 0), font=T.FONT_TEXT, embed=0.004), (0.35, 0.37, 0.39), lines=False)""")

# Replace MLCC zones & placement section
old_mlcc_start = "    # Candidate front zones: (x_min, x_max, y_min, y_max) strips where passives cluster in photo"
old_mlcc_end = "    C.add_feature(doc, g_smd, \"PCB_SMD_MLCC_Front\""
i0 = txt.index(old_mlcc_start)
i1 = txt.index(old_mlcc_end)
mlcc_new = """    # Measured passive clusters (no large uniform fake carpets); uniform orientation inside each cluster.
    # Tuple: (x0, x1, y0, y1, angle, L, W, pitch_x, pitch_y, is_res_frac)
    front_zones = [
        (19.2, 21.6, 30.0, 40.0, 0.0, 1.5, 0.75, 1.9, 1.4, 0.2),
        (19.2, 21.6, 94.0, 101.0, 0.0, 1.5, 0.75, 1.9, 1.4, 0.2),
        (27.6, 30.0, 30.5, 40.5, 90.0, 1.5, 0.75, 1.5, 1.95, 0.15),
        (27.6, 30.0, 93.0, 100.5, 90.0, 1.5, 0.75, 1.5, 1.95, 0.15),
        (49.2, 51.8, 40.0, 95.0, 0.0, 1.6, 0.8, 2.0, 1.55, 0.15),
        (58.4, 62.5, 40.0, 94.0, 0.0, 1.6, 0.8, 2.0, 1.6, 0.15),
        (74.4, 77.4, 48.0, 73.0, 90.0, 1.4, 0.7, 1.4, 1.8, 0.05),   # dense strip right against GPU substrate left edge
        (63.0, 68.0, 50.0, 62.0, 0.0, 1.4, 0.7, 1.8, 1.3, 0.1),      # small cluster left-lower of GPU
        (82.0, 96.0, 96.8, 99.4, 0.0, 1.3, 0.65, 1.7, 1.3, 0.1),     # narrow sparse strip above M3/M4
        (58.0, 72.0, 101.0, 110.0, 0.0, 1.4, 0.7, 1.9, 1.4, 0.15),   # upper-left cluster near board ID (avoid GB206MW8)
        (112.9, 115.3, 58.0, 75.0, 90.0, 1.3, 0.65, 1.3, 1.7, 0.05), # narrow strip between substrate and M1/M2
        (116.0, 130.0, 24.0, 42.0, 0.0, 1.4, 0.7, 1.85, 1.4, 0.15),  # lower-right cluster above FAN/LED
        (108.5, 113.5, 80.0, 96.0, 90.0, 1.4, 0.7, 1.4, 1.8, 0.1),   # right of M4 lower strip
        (60.0, 74.0, 13.8, 20.5, 0.0, 1.5, 0.75, 1.95, 1.45, 0.2),   # bottom broken MLCC clusters
        (82.0, 98.0, 14.0, 21.0, 0.0, 1.5, 0.75, 1.95, 1.45, 0.2),
        (104.0, 116.0, 14.0, 21.0, 90.0, 1.5, 0.75, 1.4, 1.95, 0.2),
        (132.0, 144.0, 75.0, 92.0, 90.0, 1.4, 0.7, 1.4, 1.85, 0.15),
    ]
    # Keep clear of GB206MW8 silk text and G1 silk and major silk labels
    keep_front.append((53.0, 103.2, 22.0, 4.5))
    for zx0, zx1, zy0, zy1, ang, L, W, dx, dy, rfrac in front_zones:
        yy = zy0
        while yy <= zy1 + 1e-6:
            xx = zx0
            while xx <= zx1 + 1e-6:
                bw_ = L if ang == 0 else W
                bh_ = W if ang == 0 else L
                if _is_free(xx, yy, bw_, bh_, keep_front, hole_list, xb_front, yb_front) and mlcc.spot_free(xx, yy, bw_, bh_, "front"):
                    xmax_here = pcb_x_max_at_y(yy)
                    if xx + bw_ * 0.5 + 0.6 < xmax_here and xx - bw_ * 0.5 - 0.6 > 1.2:
                        is_res = (rfrac > 0.0) and (int(abs(xx * 13 + yy * 7)) % 11 < int(rfrac * 11))
                        mlcc.add(xx, yy, "front", L=L, W=W, H=0.7 if not is_res else 0.55, angle=ang, resistor=is_res)
                xx += dx
            yy += dy

    # Core back MLCC array (tighter uniform array inside measured 17 x 15 mm box)
    cml = p["pcb_back_extra"]["core_mlcc_box"]
    cx_m, cy_m = cml["center"]
    sx_m, sy_m = cml["size_xy"]
    nx = int((sx_m - 1.0) / 1.2)
    ny = int((sy_m - 1.0) / 1.15)
    for ix in range(nx):
        for iy in range(ny):
            xx = cx_m - sx_m * 0.5 + 0.75 + ix * 1.2
            yy = cy_m - sy_m * 0.5 + 0.75 + iy * 1.15
            if _is_free(xx, yy, 0.95, 0.52, keep_back, hole_list, (2, 163), (14, 117)) and mlcc.spot_free(xx, yy, 0.95, 0.52, "back"):
                mlcc.add(xx, yy, "back", L=0.95, W=0.52, H=0.45, angle=90.0)

    back_zones = [
        (2.5, 5.5, 26.0, 42.0, 0.0, 1.5, 0.75, 2.0, 1.5, 0.2),
        (13.5, 18.5, 34.0, 43.0, 90.0, 1.5, 0.75, 1.5, 1.95, 0.15),
        (55.0, 68.0, 95.5, 103.0, 0.0, 1.5, 0.75, 1.95, 1.45, 0.15),
        (30.0, 56.0, 20.0, 32.0, 0.0, 1.5, 0.75, 2.0, 1.5, 0.2),
        (106.0, 118.0, 20.0, 38.0, 90.0, 1.5, 0.75, 1.5, 1.95, 0.15),
        (128.0, 142.0, 78.0, 92.0, 0.0, 1.5, 0.75, 2.0, 1.5, 0.15),
        (108.0, 138.0, 15.5, 32.0, 0.0, 1.5, 0.75, 2.0, 1.5, 0.2),
    ]
    # Keep back test point columns and MADE IN CHINA / silk labels free of MLCCs
    keep_back.append((41.5, 70.0, 4.0, 58.0))
    keep_back.append((47.2, 70.0, 4.0, 58.0))
    keep_back.append((115.0, 98.2, 21.0, 4.5))
    for zx0, zx1, zy0, zy1, ang, L, W, dx, dy, rfrac in back_zones:
        yy = zy0
        while yy <= zy1 + 1e-6:
            xx = zx0
            while xx <= zx1 + 1e-6:
                bw_ = L if ang == 0 else W
                bh_ = W if ang == 0 else L
                if _is_free(xx, yy, bw_, bh_, keep_back, hole_list, (2.0, 163.5), (14.5, 116.5)) and mlcc.spot_free(xx, yy, bw_, bh_, "back"):
                    near_p8 = any(math.hypot(xx - px, yy - sy) < 2.6 for px in p8["pin_cols_x"] for sy in p8["solder_rows_y"])
                    if not near_p8:
                        is_res = (rfrac > 0.0) and (int(abs(xx * 11 + yy * 5)) % 13 < int(rfrac * 13))
                        mlcc.add(xx, yy, "back", L=L, W=W, H=0.65 if not is_res else 0.5, angle=ang, resistor=is_res)
                xx += dx
            yy += dy

    # Dense decoupling MLCC ring around back U21 and U10
    for ic in p["pcb_back_ics"]:
        icx, icy = ic["center"]
        for dx_r in [-5.2, -3.8, 3.8, 5.2]:
            for dy_r in [-4.2, -2.6, -1.0, 0.6, 2.2, 3.8]:
                xx, yy = icx + dx_r, icy + dy_r
                if _is_free(xx, yy, 1.3, 0.7, keep_back, hole_list, (2.0, 163.5), (14.5, 116.5)) and mlcc.spot_free(xx, yy, 1.3, 0.7, "back", gap=0.25):
                    mlcc.add(xx, yy, "back", L=1.3, W=0.7, H=0.6, angle=0.0)
        for dy_r in [-5.2, -3.8, 3.8, 5.2]:
            for dx_r in [-3.6, -2.1, -0.6, 0.9, 2.4]:
                xx, yy = icx + dx_r, icy + dy_r
                if _is_free(xx, yy, 0.7, 1.3, keep_back, hole_list, (2.0, 163.5), (14.5, 116.5)) and mlcc.spot_free(xx, yy, 0.7, 1.3, "back", gap=0.25):
                    mlcc.add(xx, yy, "back", L=1.3, W=0.7, H=0.6, angle=90.0)

"""
txt = txt[:i0] + mlcc_new + txt[i1:]

# Front silk labels & stickers & back silk & stickers
rep("""    silks_front = []
    silk = p["silkscreen_pcb"]
    silks_front.append(T.fit_text_at(silk["board_id"], silk["board_id_size"], 0.03, (silk["board_id_center"][0], silk["board_id_center"][1], z_front), ux=(1, 0, 0), uy=(0, 1, 0), font=T.FONT_TEXT, embed=0.012, target_w=24.0, stretch=True))
    # M3, M4 labels in gap above GPU substrate (Y ~79.5), M1/M2 in vertical gap right of substrate
    silks_front.append(T.fit_text_at("M3", 1.5, 0.025, (87.0, 79.5, z_front), ux=(1, 0, 0), uy=(0, 1, 0), font=T.FONT_TEXT, embed=0.01))
    silks_front.append(T.fit_text_at("M4", 1.5, 0.025, (104.0, 79.5, z_front), ux=(1, 0, 0), uy=(0, 1, 0), font=T.FONT_TEXT, embed=0.01))
    silks_front.append(T.fit_text_at("M1", 1.3, 0.025, (114.2, 67.2, z_front), ux=(0, 1, 0), uy=(-1, 0, 0), font=T.FONT_TEXT, embed=0.01))
    silks_front.append(T.fit_text_at("M2", 1.3, 0.025, (114.2, 50.4, z_front), ux=(0, 1, 0), uy=(-1, 0, 0), font=T.FONT_TEXT, embed=0.01))
    silks_front.extend(hdr_marks)""",
    """    silks_front = list(silk_front_extra)
    silk = p["silkscreen_pcb"]
    silks_front.append(T.fit_text_at(silk["board_id"], silk["board_id_size"], 0.025, (silk["board_id_center"][0], silk["board_id_center"][1], z_front), ux=(1, 0, 0), uy=(0, 1, 0), font=T.FONT_TEXT, embed=0.01, target_w=silk.get("board_id_target_w", 20.0), stretch=True))
    # Measured M1~M4 silk positions & directions from teardown audit
    silks_front.append(T.fit_text_at("M3", 1.65, 0.02, (91.3, 80.2, z_front), ux=(1, 0, 0), uy=(0, 1, 0), font=T.FONT_TEXT, embed=0.008, target_w=3.6, stretch=True))
    silks_front.append(T.fit_text_at("M4", 1.65, 0.02, (97.3, 80.2, z_front), ux=(1, 0, 0), uy=(0, 1, 0), font=T.FONT_TEXT, embed=0.008, target_w=3.6, stretch=True))
    silks_front.append(T.fit_text_at("M1", 1.45, 0.02, (114.7, 72.7, z_front), ux=(1, 0, 0), uy=(0, 1, 0), font=T.FONT_TEXT, embed=0.008, target_w=3.1, stretch=True))
    silks_front.append(T.fit_text_at("M2", 1.45, 0.02, (114.7, 56.3, z_front), ux=(1, 0, 0), uy=(0, 1, 0), font=T.FONT_TEXT, embed=0.008, target_w=3.1, stretch=True))
    silks_front.extend(hdr_marks)""")

rep("""    # Front QR sticker near bottom-left of gold tab (measured in img_07 around X 34..41, Y 5.5..15)
    qr_sticker = C.rbox(37.0, 10.5, z_front + 0.03, 6.4, 8.5, 0.06, 0.3, axis="Z")
    qr_marks = []
    # simple QR-like deterministic grid of tiny dark squares
    for ix in range(9):
        for iy in range(11):
            if ((ix * 7 + iy * 11 + ix * iy) % 5) < 2 or (ix in (0, 1, 7, 8) and iy in (0, 1, 9, 10)):
                qr_marks.append(C.box_c(34.3 + ix * 0.67, 6.6 + iy * 0.72, z_front + 0.07, 0.55, 0.6, 0.02))
    # RoHS sticker near right end of gold finger shoulder
    rohs_sticker = C.rbox(133.2, 8.6, z_front + 0.03, 8.2, 4.6, 0.06, 0.2, axis="Z")
    rohs_txt = T.fit_text_at("RoHS", 1.7, 0.02, (133.2, 8.6, z_front + 0.06), ux=(1, 0, 0), uy=(0, 1, 0), font=T.FONT_TEXT, embed=0.01)

    C.add_feature(doc, g_silk, "PCB_Silk_Front", "PCB 正面丝印（GB206MW8 板号、M1~M4 显存位号、FAN1/LED1）", C.compound(silks_front), p_color(p, "silk_white"), lines=False)
    C.add_feature(doc, g_silk, "PCB_Stickers_QR_RoHS", "正面二维码贴纸与 RoHS 标签", C.compound([qr_sticker, rohs_sticker]), p_color(p, "sticker_white"), lines=False)
    C.add_feature(doc, g_silk, "PCB_Stickers_QR_Text", "二维码与 RoHS 印刷图案", C.compound(qr_marks + [rohs_txt]), p_color(p, "ic_black"), lines=False)""",
    """    # Front QR sticker on left bottom PCB shoulder tab (stays below shroud bottom Y=11.4)
    qr_sticker = C.rbox(36.5, 7.8, z_front + 0.03, 5.0, 5.4, 0.06, 0.3, axis="Z")
    qr_marks = []
    for ix in range(8):
        for iy in range(9):
            if ((ix * 7 + iy * 11 + ix * iy) % 5) < 2 or (ix in (0, 1, 6, 7) and iy in (0, 1, 7, 8)):
                qr_marks.append(C.box_c(34.5 + ix * 0.58, 5.6 + iy * 0.54, z_front + 0.065, 0.48, 0.46, 0.015))
    # RoHS black-background sticker with white text (audit B-F10), partially overhanging Y=14.3 edge like real card
    rohs_cx, rohs_cy = p["pcb"].get("rohs_sticker", {"center": [134.5, 15.3], "size_xy": [8.6, 4.4]})["center"]
    rohs_wx, rohs_hy = p["pcb"].get("rohs_sticker", {"center": [134.5, 15.3], "size_xy": [8.6, 4.4]})["size_xy"]
    rohs_sticker = C.rbox(rohs_cx, rohs_cy, z_front + 0.03, rohs_wx, rohs_hy, 0.06, 0.2, axis="Z")
    rohs_txt = C.compound([
        T.fit_text_at("RoHS", 1.5, 0.02, (rohs_cx, rohs_cy + 0.9, z_front + 0.06), ux=(1, 0, 0), uy=(0, 1, 0), font=T.FONT_TEXT, embed=0.008, target_w=5.6, stretch=True),
        T.fit_text_at("COMPLIANT", 0.85, 0.02, (rohs_cx, rohs_cy - 1.0, z_front + 0.06), ux=(1, 0, 0), uy=(0, 1, 0), font=T.FONT_TEXT, embed=0.008, target_w=7.0, stretch=True),
    ])

    C.add_feature(doc, g_silk, "PCB_Silk_Front", "PCB 正面丝印（GB206MW8、M1~M4、C 列位号、U5/U4、G1、J4、FAN/LED1 等）", C.compound(silks_front), p_color(p, "silk_white"), lines=False)
    C.add_feature(doc, g_silk, "PCB_QRSticker_Front", "正面左下二维码白贴纸", qr_sticker, p_color(p, "sticker_white"), lines=False)
    C.add_feature(doc, g_silk, "PCB_QRSticker_FrontInk", "正面二维码图案", C.compound(qr_marks), p_color(p, "ic_black"), lines=False)
    C.add_feature(doc, g_silk, "PCB_RoHSSticker_Black", "RoHS 黑底标签贴纸", rohs_sticker, (0.12, 0.12, 0.13), lines=False)
    C.add_feature(doc, g_silk, "PCB_RoHSSticker_WhiteText", "RoHS 白字印刷", rohs_txt, p_color(p, "silk_white"), lines=False)""")

rep("""    # Back silkscreen and barcode sticker
    bsilks = []
    bsilks.append(T.fit_text_at("MADE IN CHINA", 1.55, 0.025, (95.0, 111.5, z_back), ux=(1, 0, 0), uy=(0, -1, 0), font=T.FONT_TEXT, embed=0.01, target_w=19.0, stretch=True))
    bsilks.append(T.fit_text_at("CEM5_12V_A", 1.25, 0.025, (23.0, 84.0, z_back), ux=(1, 0, 0), uy=(0, -1, 0), font=T.FONT_TEXT, embed=0.01, target_w=12.0, stretch=True))
    bsilks.append(T.fit_text_at("DP_PWR", 1.25, 0.025, (24.0, 38.0, z_back), ux=(1, 0, 0), uy=(0, -1, 0), font=T.FONT_TEXT, embed=0.01))
    # Back barcode sticker measured at X 75.2..97.0, Y 7.5..14.2 on PCB back
    bs_box = p["pcb_back_extra"]["barcode_sticker"]
    bscx = 0.5 * (bs_box["x_min"] + bs_box["x_max"])
    bscy = 0.5 * (bs_box["y_min"] + bs_box["y_max"])
    bsw = bs_box["x_max"] - bs_box["x_min"]
    bsh = bs_box["y_max"] - bs_box["y_min"]
    bsticker = C.rbox(bscx, bscy, z_back - 0.03, bsw, bsh, 0.06, 0.3, axis="Z")
    bstext = C.compound([
        T.fit_text_at("220143998041-0005", 1.0, 0.02, (bscx, bscy + 2.6, z_back - 0.06), ux=(1, 0, 0), uy=(0, -1, 0), font=T.FONT_TEXT, embed=0.01, target_w=bsw - 2.5, stretch=True),
        T.fit_text_at("98.06.4E.80.55", 1.25, 0.02, (bscx, bscy - 1.5, z_back - 0.06), ux=(1, 0, 0), uy=(0, -1, 0), font=T.FONT_TEXT, embed=0.01, target_w=bsw * 0.62, stretch=True),
    ])""",
    """    # Back silkscreen: all back text uses ux=(-1,0,0), uy=(0,1,0) (normal -Z, non-mirrored reading along -X, glyph up +Y)
    bsilks = []
    bsilks.append(T.fit_text_at("MADE IN CHINA", 2.0, 0.02, (115.0, 98.2, z_back), ux=(-1, 0, 0), uy=(0, 1, 0), font=T.FONT_TEXT, embed=0.008, target_w=19.0, stretch=True))
    bsilks.append(T.fit_text_at("CEM5_12V_F", 1.35, 0.02, (29.7, 64.0, z_back), ux=(0, 1, 0), uy=(1, 0, 0), font=T.FONT_TEXT, embed=0.008, target_w=12.5, stretch=True))
    bsilks.append(T.fit_text_at("DP_PWR", 1.3, 0.02, (16.0, 57.4, z_back), ux=(0, 1, 0), uy=(1, 0, 0), font=T.FONT_TEXT, embed=0.008, target_w=9.5, stretch=True))
    bsilks.append(T.fit_text_at("M503", 1.45, 0.02, (86.5, 78.3, z_back), ux=(-1, 0, 0), uy=(0, 1, 0), font=T.FONT_TEXT, embed=0.008, target_w=4.2, stretch=True))
    bsilks.append(T.fit_text_at("M504", 1.45, 0.02, (100.5, 78.3, z_back), ux=(-1, 0, 0), uy=(0, 1, 0), font=T.FONT_TEXT, embed=0.008, target_w=4.2, stretch=True))
    bsilks.append(T.fit_text_at("M501", 1.35, 0.02, (113.0, 66.5, z_back), ux=(0, 1, 0), uy=(1, 0, 0), font=T.FONT_TEXT, embed=0.008, target_w=4.5, stretch=True))
    bsilks.append(T.fit_text_at("M502", 1.35, 0.02, (113.0, 49.5, z_back), ux=(0, 1, 0), uy=(1, 0, 0), font=T.FONT_TEXT, embed=0.008, target_w=4.5, stretch=True))
    # Core back MLCC silk frame + white ring test points + L alignment corner marks
    cml_b = p["pcb_back_extra"]["core_mlcc_box"]
    cmx, cmy = cml_b["center"]
    cw_, ch_ = cml_b["size_xy"]
    for sgn in (-1, 1):
        bsilks.append(C.box_c(cmx, cmy + sgn * (ch_ * 0.5 + 0.6), z_back - 0.012, cw_ + 1.2, 0.22, 0.024))
        bsilks.append(C.box_c(cmx + sgn * (cw_ * 0.5 + 0.6), cmy, z_back - 0.012, 0.22, ch_ + 1.2, 0.024))
    tp_rings = []
    for tx_col, tys in [(41.5, [43.9, 52.5, 61.0, 69.6, 78.2, 86.7, 95.2]), (47.2, [45.8, 54.4, 62.9, 71.4, 80.0, 88.5, 97.1])]:
        for ty_ in tys:
            tp_rings.append(C.annulus_z(tx_col, ty_, z_back - 0.025, 1.25, 0.8, 0.03))
    C.add_feature(doc, g_silk, "PCB_Back_TestPointRings", "背面 14 个白圈圆测试点丝印环", C.compound(tp_rings), p_color(p, "silk_white"), lines=False)
    for lx, ly in [(39.0, 101.5), (22.5, 101.5), (76.0, 101.0), (88.0, 101.0)]:
        bsilks.append(C.box_c(lx, ly, z_back - 0.012, 3.2, 0.3, 0.024))
        bsilks.append(C.box_c(lx - 1.45, ly - 1.4, z_back - 0.012, 0.3, 3.1, 0.024))
    # Back barcode sticker at measured shoulder box (text upright with ux=-X, uy=+Y so line1 at +Y above line2)
    bs_box = p["pcb_back_extra"]["barcode_sticker"]
    bscx = 0.5 * (bs_box["x_min"] + bs_box["x_max"])
    bscy = 0.5 * (bs_box["y_min"] + bs_box["y_max"])
    bsw = bs_box["x_max"] - bs_box["x_min"]
    bsh = bs_box["y_max"] - bs_box["y_min"]
    bsticker = C.rbox(bscx, bscy, z_back - 0.03, bsw, bsh, 0.06, 0.3, axis="Z")
    bstext = C.compound([
        T.fit_text_at("220143998041-0005", 1.1, 0.015, (bscx, bscy + 1.9, z_back - 0.06), ux=(-1, 0, 0), uy=(0, 1, 0), font=T.FONT_TEXT, embed=0.006, target_w=bsw - 2.8, stretch=True),
        T.fit_text_at("98.06.4E.80.55", 1.45, 0.015, (bscx, bscy - 1.6, z_back - 0.06), ux=(-1, 0, 0), uy=(0, 1, 0), font=T.FONT_TEXT, embed=0.006, target_w=bsw * 0.6, stretch=True),
    ])""")

# Fix specs strings mentioning old coordinates? Keep clean & update validation to reject null/0-solid
rep("""    feats = [o for o in all_objs if o.TypeId == "Part::Feature" and not o.Shape.isNull()]
    invalid = [o.Name for o in feats if not o.Shape.isValid()]
    nsolids = sum(len(o.Shape.Solids) for o in feats)
    if invalid:
        raise RuntimeError("PCB module produced invalid shapes: " + ", ".join(invalid))""",
    """    feats = [o for o in all_objs if o.TypeId == "Part::Feature"]
    invalid = [o.Name for o in feats if o.Shape.isNull() or not o.Shape.isValid() or len(o.Shape.Solids) == 0]
    nsolids = sum(len(o.Shape.Solids) for o in feats)
    if invalid:
        raise RuntimeError("PCB module produced invalid/empty shapes: " + ", ".join(invalid))""")

# Apply atomically
for idx, (old, new) in enumerate(reps):
    cnt = txt.count(old)
    assert cnt == 1, f"Replacement {idx} expected 1 match, found {cnt}: {old[:90]!r}"

for old, new in reps:
    txt = txt.replace(old, new, 1)

# Remove unused dummy fallback boxes at (-50,-50) for resistor features if empty -> guard with tiny far component? Replace fallback with resistor from bodies if available
path.write_text(txt, encoding="utf-8")
print(f"Applied {len(reps)} replacements to mod_pcb.py successfully.")
