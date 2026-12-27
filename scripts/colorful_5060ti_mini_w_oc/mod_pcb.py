# -*- coding: utf-8 -*-
"""PCB and board-mounted component builder for Colorful iGame RTX 5060 Ti Mini W OC 16GB.

All coordinates from params.P (verified by PCIe 1.000 mm gold pitch calibration and
cross-checked by independent homographies and CEM/Molex/KiCad standards).
All object internal Names are prefixed with 'PCB_' to avoid cross-module collisions.
"""

import json
import math
import FreeCAD as App
import Part
from FreeCAD import Vector as V

import common as C
import text_util as T


def _overlap_rect(a, b, margin=0.0):
    # a, b = (cx, cy, w, h)
    return (abs(a[0] - b[0]) < (a[2] + b[2]) * 0.5 + margin and
            abs(a[1] - b[1]) < (a[3] + b[3]) * 0.5 + margin)


class MLCCCollector:
    def __init__(self, z_front, z_back):
        self.z_front = z_front
        self.z_back = z_back
        self.bodies = {"front": [], "back": []}
        self.ends = {"front": [], "back": []}
        self.res_bodies = {"front": [], "back": []}
        self.boxes = {"front": [], "back": []}

    def spot_free(self, cx, cy, w, h, side="front", gap=0.2):
        for bx, by, bw, bh in self.boxes[side]:
            if abs(bx - cx) < (bw + w) * 0.5 + gap and abs(by - cy) < (bh + h) * 0.5 + gap:
                return False
        return True

    def add(self, cx, cy, side="front", L=1.6, W=0.8, H=0.75, angle=0.0, resistor=False):
        if side == "front":
            z0 = self.z_front
            s_body = C.rbox(0, 0, H * 0.5, L, W, H, 0.08, axis="Z")
            end_x = [-(L * 0.5 - 0.16), (L * 0.5 - 0.16)]
            ends = [C.box_min(ex - 0.16, -W * 0.5 - 0.03, -0.01, 0.32, W + 0.06, H + 0.02) for ex in end_x]
        else:
            z0 = self.z_back
            s_body = C.rbox(0, 0, -H * 0.5, L, W, H, 0.08, axis="Z")
            end_x = [-(L * 0.5 - 0.16), (L * 0.5 - 0.16)]
            ends = [C.box_min(ex - 0.16, -W * 0.5 - 0.03, -H - 0.01, 0.32, W + 0.06, H + 0.02) for ex in end_x]
        for s in [s_body] + ends:
            s.rotate(V(0, 0, 0), V(0, 0, 1), angle)
            s.translate(V(cx, cy, z0))
        if resistor:
            self.res_bodies[side].append(s_body)
        else:
            self.bodies[side].append(s_body)
        self.ends[side].extend(ends)
        self.boxes[side].append((cx, cy, W if abs(angle - 90.0) < 1.0 else L, L if abs(angle - 90.0) < 1.0 else W))


def _is_free(cx, cy, w, h, keepouts, holes, x_bounds, y_bounds):
    if cx - w * 0.5 < x_bounds[0] or cx + w * 0.5 > x_bounds[1]:
        return False
    if cy - h * 0.5 < y_bounds[0] or cy + h * 0.5 > y_bounds[1]:
        return False
    r = (abs(cx), cy, w, h)
    rect = (cx, cy, w, h)
    for k in keepouts:
        if _overlap_rect(rect, k, margin=0.35):
            return False
    for hx, hy, hr in holes:
        # approximate distance from circle center to rect
        dx = max(abs(cx - hx) - w * 0.5, 0.0)
        dy = max(abs(cy - hy) - h * 0.5, 0.0)
        if math.hypot(dx, dy) < hr + 0.6:
            return False
    return True


def _poly_cap(cx, cy, wx, hy, h, z0, side="front"):
    """Conductive polymer capacitor with silver end bands and white + polarity stripe."""
    bodies = []
    metals = []
    white = []
    zc = (z0 + h * 0.5) if side == "front" else (z0 - h * 0.5)
    body = C.rbox(cx, cy, zc, wx, hy, h, 0.15, axis="Z")
    # end metal caps along Y ends (top/bottom of body)
    for sgn in (-1, 1):
        ey = cy + sgn * (hy * 0.5 - 0.38)
        metals.append(C.box_c(cx, ey, zc, wx + 0.12, 0.8, h + 0.04, App.Rotation()))
    # polarity + mark on top/bottom outer face
    pz = (z0 + h + 0.01) if side == "front" else (z0 - h - 0.01)
    p_dir = 1 if side == "front" else -1
    p1 = C.box_c(cx, cy + hy * 0.24, pz, wx * 0.55, 0.28, 0.03)
    p2 = C.box_c(cx, cy + hy * 0.24, pz, 0.28, wx * 0.45, 0.03)
    white.extend([p1, p2])
    return body, C.compound(metals), C.compound(white)


def _qfn32(cx, cy, z0, side="back", size=4.0, h=0.75):
    zc = z0 - h * 0.5 if side == "back" else z0 + h * 0.5
    body = C.rbox(cx, cy, zc, size, size, h, 0.12, axis="Z")
    leads = []
    n_per = 8
    pitch = 0.4
    span = (n_per - 1) * pitch
    for i in range(n_per):
        off = -span * 0.5 + i * pitch
        for sgn in (-1, 1):
            # leads on left/right X edges
            lx = cx + sgn * (size * 0.5 + 0.12)
            ly = cy + off
            lz = (z0 - 0.12) if side == "back" else (z0 + 0.12)
            leads.append(C.box_c(lx, ly, lz, 0.35, 0.2, 0.24))
            # leads on top/bottom Y edges
            ty = cy + sgn * (size * 0.5 + 0.12)
            tx = cx + off
            leads.append(C.box_c(tx, ty, lz, 0.2, 0.35, 0.24))
    return body, C.compound(leads)


def _ic_soic(cx, cy, z0, wx, hy, h, n_pins_side=4, pitch=1.27):
    body = C.rbox(cx, cy, z0 + h * 0.5, wx, hy, h, 0.15, axis="Z")
    leads = []
    span = (n_pins_side - 1) * pitch
    for i in range(n_pins_side):
        yy = cy - span * 0.5 + i * pitch
        for sgn in (-1, 1):
            xx = cx + sgn * (wx * 0.5 + 0.35)
            leads.append(C.box_c(xx, yy, z0 + 0.12, 0.8, 0.35, 0.22))
    return body, C.compound(leads)


def _notch_cut_tools(p, z0, h):
    n = p["pcb"]["notch"]
    xl, xr = n["x_left"], n["x_right"]
    yt = n["y_straight_top"]
    r = n["radius"]
    ch = n["mouth_chamfer"]
    tools = []
    # rectangular notch from below card bottom up to straight wall end
    tools.append(C.box_min(xl, -1.0, z0 - 1, xr - xl, yt + 1.0, h + 2))
    # semicircular round end
    tools.append(C.cyl_z(0.5 * (xl + xr), yt, z0 - 1, r, h + 2))
    # mouth chamfers (triangular prisms)
    t_left = C.poly_prism([(xl - ch, -0.5), (xl + 0.05, -0.5), (xl - 0.05, ch + 0.2), (xl - ch, ch + 0.2)], z0 - 1, h + 2)
    # precise small corner triangles at mouth
    tri_l = C.poly_prism([(xl - ch, -0.1), (xl + 0.02, -0.1), (xl - 0.02, ch), (xl - ch, ch)], z0 - 1, h + 2)
    # clean explicit chamfer triangles cutting outside corners at notch mouth
    tri1 = C.poly_prism([(xl - ch, 0.0), (xl, 0.0), (xl, ch)], z0 - 1, h + 2)
    tri2 = C.poly_prism([(xr, 0.0), (xr + ch, 0.0), (xr, ch)], z0 - 1, h + 2)
    return C.compound([tools[0], tools[1], tri1, tri2])


def _u_notch_round_tool(x_left, x_right, y_straight_top, r, z0, h):
    xc = 0.5 * (x_left + x_right)
    box = C.box_min(x_left, -2.0, z0 - 1.0, x_right - x_left, y_straight_top + 2.0, h + 2.0)
    cyl = C.cyl_z(xc, y_straight_top, z0 - 1.0, r, h + 2.0)
    return box.fuse(cyl)


def _yz_extrude_x(pts_yz, x0, x1):
    w = Part.makePolygon([V(x0, y, z) for y, z in pts_yz] + [V(x0, pts_yz[0][0], pts_yz[0][1])])
    return Part.Face(w).extrude(V(float(x1 - x0), 0, 0))


def _bevel_gold_strip(x0, x1, y_lo, y_hi, y_full, z_edge_pt, z_full_pt, th, outward_sign):
    # Parallelogram lying exactly on bevel line between (y_lo..y_hi), offset outward along bevel normal by th
    def z_on_line(y):
        t = y / y_full
        return z_edge_pt + (z_full_pt - z_edge_pt) * t
    dy, dz = y_full, (z_full_pt - z_edge_pt) * outward_sign
    length = math.hypot(dy, dz)
    ny, nz = -dz / length, (dy / length) * outward_sign
    p0 = (y_lo, z_on_line(y_lo))
    p1 = (y_hi, z_on_line(y_hi))
    pts = [p0, p1, (p1[0] + th * ny, p1[1] + th * nz), (p0[0] + th * ny, p0[1] + th * nz)]
    return _yz_extrude_x(pts, x0, x1)


def build_gold_pads(p, z_front, z_back):
    pads_data = json.load(open(p["pcb"]["gold_finger_pads_json"], encoding="utf-8"))
    eb = p["pcb"]["pcie_edge_bevel"]
    prsnt_len = eb.get("prsnt_pad_length_mm", 3.91)
    gold_front, gold_back = [], []
    pin1_x = p["pcb"]["pin1_x"]
    gt = p["pcb"]["gold_thickness"]
    for pd in pads_data:
        px = pin1_x + pd["x_from_pin1"]
        w = pd["w"]
        if pd["h"] < 4.2:
            # CEM 4.0 PRSNT short finger length 3.91 mm (top aligned at Y=5.6, leaving 0.39 mm extra gap above Y=1.30)
            h = prsnt_len
            y_bot = p["pcb"]["pcie_edge_bevel"]["chamfer_region_h_mm"] + 0.39
            py = y_bot + h * 0.5
        else:
            py = pd["y_center"]
            h = pd["h"]
        if pd["side"] == "B":
            gold_front.append(C.box_min(px - w * 0.5, py - h * 0.5, z_front - 0.005, w, h, gt + 0.005))
        else:
            gold_back.append(C.box_min(px - w * 0.5, py - h * 0.5, z_back - gt, w, h, gt + 0.005))
    return gold_front, gold_back


def apply_pcie_edge_details(pcb_shape, p, z_back, z_front):
    eb = p["pcb"]["pcie_edge_bevel"]
    t_pcb = z_front - z_back
    void_tools = []

    # Tail latch U-notch right after pin 82 and left leading-edge U-slot before pin 1
    for (xl, xr, ys, rr) in eb["tail_u_notch"] + eb["lead_u_notch"]:
        tl = _u_notch_round_tool(xl, xr, ys, rr, z_back, t_pcb)
        pcb_shape = pcb_shape.cut(tl)
        void_tools.append(tl)

    # CEM leading-edge chamfer region Y in [0, y_chamfer]: double-sided bevel to thickness 2*tip_half at card bottom edge
    yc = eb["chamfer_region_h_mm"]
    tip_half = eb["tip_half_thickness_mm"]
    z_mid = 0.5 * (z_front + z_back)
    z_edge_f = z_mid + tip_half
    z_edge_b = z_mid - tip_half
    bx0, bx1 = eb["bevel_x_span"]
    # Front bevel cuts material above line (y=-0.6 -> z_ext, y=yc -> z_front)
    slope = (z_front - z_edge_f) / yc
    y_ext = -0.8
    z_ext_f = z_edge_f + slope * y_ext
    z_ext_b = z_edge_b - slope * y_ext
    cut_f = _yz_extrude_x([(y_ext, z_ext_f), (yc, z_front), (yc, z_front + 2.0), (y_ext, z_front + 2.0)], bx0 - 1.0, bx1 + 1.0)
    cut_b = _yz_extrude_x([(y_ext, z_ext_b), (yc, z_back), (yc, z_back - 2.0), (y_ext, z_back - 2.0)], bx0 - 1.0, bx1 + 1.0)
    pcb_shape = pcb_shape.cut(cut_f).cut(cut_b).removeSplitter()

    # Small rounded bottom corners on PCIe tongue (real card has R~0.65 rounded bottom corners, not big cut-off triangles)
    r_c = eb.get("bottom_corner_fillet_r_mm", 0.0)
    if r_c > 0.05:
        tab_l = eb["bevel_x_span"][0]
        tab_r = eb["bevel_x_span"][1]
        cb_l = C.box_min(tab_l - 0.2, -0.2, z_back - 1.0, r_c + 0.2, r_c + 0.2, t_pcb + 2.0)
        cc_l = Part.makeCylinder(r_c, t_pcb + 3.0, V(tab_l + r_c, r_c, z_back - 1.5))
        cb_r = C.box_min(tab_r - r_c, -0.2, z_back - 1.0, r_c + 0.2, r_c + 0.2, t_pcb + 2.0)
        cc_r = Part.makeCylinder(r_c, t_pcb + 3.0, V(tab_r - r_c, r_c, z_back - 1.5))
        pcb_shape = pcb_shape.cut(cb_l.cut(cc_l)).cut(cb_r.cut(cc_r)).removeSplitter()

    # CEM chamfer region (Y 0..1.3) is metal-free: bevelled edge stays bare black PCB, no gold strips added.
    bev_f, bev_b = [], []
    return pcb_shape, bev_f, bev_b, void_tools


def _rohs_shapes(p, z_front):
    rd = p["pcb"].get("rohs_sticker", {"center": [136.6, 6.0], "size_xy": [8.8, 3.8]})
    rohs_cx, rohs_cy = rd["center"]
    rohs_wx, rohs_hy = rd["size_xy"]
    rohs_sticker = C.rbox(rohs_cx, rohs_cy, z_front + 0.03, rohs_wx, rohs_hy, 0.06, 0.2, axis="Z")
    rohs_txt = C.compound([
        T.fit_text_at("RoHS", 1.3, 0.02, (rohs_cx, rohs_cy + 0.7, z_front + 0.06), ux=(1, 0, 0), uy=(0, 1, 0), font=T.FONT_TEXT, embed=0.008, target_w=4.6, stretch=True),
        T.fit_text_at("COMPLIANT", 0.75, 0.02, (rohs_cx, rohs_cy - 0.85, z_front + 0.06), ux=(1, 0, 0), uy=(0, 1, 0), font=T.FONT_TEXT, embed=0.008, target_w=6.2, stretch=True),
    ])
    # Thin white rectangular border frame printed on sticker face
    bw = 0.22
    outer = C.box_c(rohs_cx, rohs_cy, z_front + 0.06, rohs_wx - 0.3, rohs_hy - 0.3, 0.02)
    inner = C.box_c(rohs_cx, rohs_cy, z_front + 0.06, rohs_wx - 0.3 - 2 * bw, rohs_hy - 0.3 - 2 * bw, 0.04)
    frame = outer.cut(inner)
    rohs_txt = C.compound([rohs_txt, frame])
    return rohs_sticker, rohs_txt


def build_pcb(doc, root_group, p=None):
    if p is None:
        from params import P as p
    z_front = p["z_stack"]["pcb_front_z"]
    z_back = p["z_stack"]["pcb_back_z"]
    t_pcb = p["pcb"]["thickness"]

    # Group hierarchy
    top = C.make_group(doc, "PCB_Assembly", "01 显卡 PCB 与板载元件 · GB206MW8 (RTX 5060 Ti Mini W OC 16GB)", parent=root_group, props={
        "BoardPartNumber": "GB206MW8 (silkscreen on PCB front)",
        "GPUCore": "NVIDIA GB206-300-A1, 181 mm2, 4608 CUDA cores, bare die",
        "MemoryConfig": "8 x Samsung K4VAF325ZC-SC28 (16Gb GDDR7 28Gbps) = 4 front + 4 back = 16GB, 128-bit clamshell",
        "PowerDesign": "6+2 phases: core SiC653A DrMOS (6x) + memory QA311N6N MOSFET (2x), back PWM AOZ73004CQI (U21), monitor uS5650Q (U10)",
        "CoordinateSystem": "X=0 PCB left edge toward tail; Y=0 PCIe gold finger bottom tip upward; Z=0 backplate outer face toward fan",
    })
    g_board = C.make_group(doc, "PCB_Group_Board", "PCB 板体、安装孔与 PCIe x16 金手指", parent=top)
    g_gpu = C.make_group(doc, "PCB_Group_GPU", "GB206-300-A1 核心封装与基板", parent=top)
    g_mem = C.make_group(doc, "PCB_Group_Memory", "16GB GDDR7 显存 · 三星 K4VAF325ZC-SC28 · 正4背4 clamshell", parent=top)
    g_vrm = C.make_group(doc, "PCB_Group_VRM", "6+2 相供电 · SiC653A Dr.MOS / R10 电感 / QA311N6N / 聚合物电容", parent=top)
    g_smd = C.make_group(doc, "PCB_Group_SMD", "MLCC 陶瓷电容、贴片电阻、QFN/SOP 控制与辅助 IC", parent=top)
    g_back = C.make_group(doc, "PCB_Group_Back", "PCB 背面元件 · 背面显存 / 核心背面 MLCC 阵列 / PWM 与监控芯片", parent=top)
    g_conn = C.make_group(doc, "PCB_Group_Conn", "单 8pin 右弯供电座、3×DP+1×HDMI 插座、风扇/ARGB 接口", parent=top)
    g_silk = C.make_group(doc, "PCB_Group_Silk", "PCB 丝印、板号、RoHS 与条码标签", parent=top)

    # Keepout & hole registries for auto-placement of MLCCs (prevents overlapping passives)
    keep_front = []
    keep_back = []
    hole_list = []
    silk_front_extra = []

    # ---- 1. PCB bare board ----
    pcb_shape = C.poly_prism(p["pcb"]["outline_clean_xy"], z_back, t_pcb)
    # Cut key notch and apply PCIe CEM leading-edge bevel + tail latch U-notch/hook ear + lead U-notch
    pcb_shape = pcb_shape.cut(_notch_cut_tools(p, z_back, t_pcb))
    pcb_shape, bev_gold_f, bev_gold_b, pcie_void_tools = apply_pcie_edge_details(pcb_shape, p, z_back, z_front)

    # Drill holes
    drill_tools = []
    for hx, hy, hd, rd in p["pcb"]["copper_mount_holes"]:
        drill_tools.append(C.cyl_z(hx, hy, z_back - 1, hd * 0.5, t_pcb + 2))
        hole_list.append((hx, hy, rd * 0.5))
    for hx, hy in p["pcb"]["core_spring_holes"]:
        hd = p["pcb"]["core_spring_hole_diam"]
        drill_tools.append(C.cyl_z(hx, hy, z_back - 1, hd * 0.5, t_pcb + 2))
        hole_list.append((hx, hy, hd * 0.5 + 0.8))
    for hx, hy, hd in p["pcb"].get("extra_drill_holes", []):
        drill_tools.append(C.cyl_z(hx, hy, z_back - 1, hd * 0.5, t_pcb + 2))
        hole_list.append((hx, hy, hd * 0.5 + 0.6))
    pcb_shape = pcb_shape.cut(C.compound(drill_tools)).removeSplitter()

    # Copper mounting rings on front & back around copper-ring holes (copper-orange rings; exposed bottom-left hole gets silver screw head)
    rings = []
    for hx, hy, hd, rd in p["pcb"]["copper_mount_holes"]:
        is_bl_screw = abs(hx - 6.89) < 0.05 and abs(hy - 8.02) < 0.05
        if not is_bl_screw:
            rings.append(C.annulus_z(hx, hy, z_front - 0.01, rd * 0.5, hd * 0.5, 0.045))
        rings.append(C.annulus_z(hx, hy, z_back - 0.035, rd * 0.5, hd * 0.5, 0.045))
    # Spring screw holes have dark solder-mask pads / dark hole interiors (no bright silver rings on front)
    dark_hole_rings = []
    for hx, hy in p["pcb"]["core_spring_holes"]:
        dark_hole_rings.append(C.annulus_z(hx, hy, z_front - 0.01, 3.5, hd * 0.5 if (hd := p["pcb"]["core_spring_hole_diam"]) else 1.6, 0.03))
        dark_hole_rings.append(C.annulus_z(hx, hy, z_back - 0.025, 3.5, p["pcb"]["core_spring_hole_diam"] * 0.5, 0.03))
    for hx, hy, hd in p["pcb"].get("extra_drill_holes", []):
        dark_hole_rings.append(C.annulus_z(hx, hy, z_back - 0.025, hd * 0.5 + 0.7, hd * 0.5, 0.03))

    # Gold fingers (164 pads from KiCad positions with CEM 4.0 PRSNT length 3.91mm)
    gold_front, gold_back = build_gold_pads(p, z_front, z_back)
    pin1_x = p["pcb"]["pin1_x"]

    # Gold tab bottom bevel visual strip (thin lighter substrate edge)
    C.add_feature(doc, g_board, "PCB_BareBoard", "显卡 PCB 异形板体 · GB206MW8（含右侧贯穿风道凹口与安装孔）", pcb_shape, p_color(p, "pcb"), spec="PCB 1.6 mm thick, custom irregular outline with right-side through-flow concave cutout", lines=False)
    C.add_feature(doc, g_board, "PCB_MountRings", "安装孔露铜橙环（除左下银螺丝孔）", C.compound(rings), (0.82, 0.50, 0.26), spec="Copper-orange plated rings on PCB mounting holes", lines=False)
    # Dark hole barrel cores just inside drilled holes so through-holes render deep black instead of showing white backdrop
    hole_cores = []
    for hx, hy in p["pcb"]["core_spring_holes"]:
        hole_cores.append(C.cyl_z(hx, hy, z_back + 0.12, p["pcb"]["core_spring_hole_diam"] * 0.5 - 0.03, (z_front - z_back) - 0.22))
    for hx, hy, hd in p["pcb"].get("extra_drill_holes", []):
        hole_cores.append(C.cyl_z(hx, hy, z_back + 0.12, hd * 0.5 - 0.03, (z_front - z_back) - 0.22))
    for hx, hy, hd, rd in p["pcb"]["copper_mount_holes"]:
        if abs(hx - 6.89) < 0.05 and abs(hy - 8.02) < 0.05:
            continue
        hole_cores.append(C.cyl_z(hx, hy, z_back + 0.12, hd * 0.5 - 0.03, (z_front - z_back) - 0.22))
    C.add_feature(doc, g_board, "PCB_HoleInnerDarkCores", "安装/弹簧/固定孔深黑孔芯（模拟孔内暗腔）", C.compound(hole_cores), (0.03, 0.035, 0.04), lines=False)
    # Silver Phillips screw head on exposed bottom-left PCB ear (visible below shroud in official front render)
    bl_screw = C.cyl_z(6.89, 8.02, z_front - 0.02, 2.55, 0.35)
    bl_cross = C.compound([
        C.box_c(6.89, 8.02, z_front + 0.33, 2.6, 0.42, 0.06),
        C.box_c(6.89, 8.02, z_front + 0.33, 0.42, 2.6, 0.06),
    ])
    C.add_feature(doc, g_board, "PCB_LeftEarSilverScrew", "左下外露 PCB 耳银色十字螺丝头", bl_screw, (0.82, 0.84, 0.87), lines=False)
    C.add_feature(doc, g_board, "PCB_LeftEarScrewCross", "左下螺丝十字槽", bl_cross, (0.18, 0.19, 0.21), lines=False)
    C.add_feature(doc, g_board, "PCB_SpringHoleDarkPads", "核心弹簧孔深色阻焊盘与背面固定孔黑环", C.compound(dark_hole_rings), (0.09, 0.10, 0.11), lines=False)
    C.add_feature(doc, g_board, "PCB_GoldFingers_Front", "PCIe x16 金手指正面 B 面 · 82 触点（黑色斜切倒角边）", C.compound(gold_front + bev_gold_f), p_color(p, "gold_pad"), spec="PCIe CEM x16 edge fingers side B, 1.0mm pitch, pads Y 1.3..5.6 above bare black PCB bevel zone Y 0..1.3 (metal-free chamfer region)", lines=False)
    C.add_feature(doc, g_board, "PCB_GoldFingers_Back", "PCIe x16 金手指背面 A 面 · 82 触点（含 PRSNT 与黑色斜切边）", C.compound(gold_back + bev_gold_b), p_color(p, "gold_pad"), spec="PCIe CEM x16 edge fingers side A, PRSNT short pads, pads Y 1.3..5.6 above bare black PCB bevel zone Y 0..1.3 (metal-free chamfer region)", lines=False)

    # Keepout for gold finger area and tab margins
    keep_front.append((pin1_x + 41.5, 5.8, 84.3 + 2, 11.6))
    keep_back.append((pin1_x + 41.5, 5.8, 84.3 + 2, 11.6))
    # Edge keepouts near left video connector zone and PCB border
    keep_front.append((7.5, 58.0, 17.0, 82.0))  # left connector strip X -2..16 (refined per port below)

    # ---- 2. GPU package ----
    gp = p["gpu_package"]
    gcx, gcy = gp["center"]
    sub_t = gp["substrate_t"]
    sub = C.rbox(gcx, gcy, z_front + sub_t * 0.5, gp["substrate_w"], gp["substrate_h"], sub_t, 0.25, axis="Z")
    sub_top = z_front + sub_t
    die_t = gp["die_t"]
    die_z_top = sub_top + die_t
    die = C.rbox(gcx, gcy, sub_top + die_t * 0.5, gp["die_w"], gp["die_h"], die_t, 0.12, axis="Z")
    # Narrow dark stiffener/seal ring close around die + dense fine silver micro-cap/solder dot ring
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

    die_mark1 = T.fit_text_at("NVIDIA", 1.5, 0.012, (gcx, gcy + 2.6, die_z_top), ux=(1, 0, 0), uy=(0, 1, 0), font=T.FONT_TEXT, embed=0.004, stretch=True, target_w=8.5)
    die_mark2 = T.fit_text_at("GB206-300-A1", 1.05, 0.012, (gcx, gcy - 2.8, die_z_top), ux=(1, 0, 0), uy=(0, 1, 0), font=T.FONT_TEXT, embed=0.004, stretch=True, target_w=9.8)

    C.add_feature(doc, g_gpu, "PCB_GPU_Substrate", "GB206 BGA 封装基板 · 34.3 × 34.3 mm 蓝绿基板", sub, p_color(p, "substrate"), spec="GB206 package organic BGA substrate ~34.3 x 34.3 mm, teal solder mask", lines=False)
    C.add_feature(doc, g_gpu, "PCB_GPU_Die", "GB206-300-A1 裸硅核心 die · 约 181 mm²", die, p_color(p, "die"), spec="Bare silicon die ~12.6 x 15.0 mm (~181 mm2 area per GPU-Z), TSMC 4N, 4608 CUDA", lines=False)
    C.add_feature(doc, g_gpu, "PCB_GPU_Stiffener", "核心周边窄深色密封框", stiff_ring, (0.28, 0.30, 0.32), lines=False)
    C.add_feature(doc, g_gpu, "PCB_GPU_MicroDots", "核心周边高密度微焊点/微电容点环", C.compound(dots), p_color(p, "silver"), lines=False)
    pin1_tri = C.poly_prism([(gcx - gp["substrate_w"] * 0.5 + 0.8, gcy + gp["substrate_h"] * 0.5 - 0.8), (gcx - gp["substrate_w"] * 0.5 + 2.8, gcy + gp["substrate_h"] * 0.5 - 0.8), (gcx - gp["substrate_w"] * 0.5 + 0.8, gcy + gp["substrate_h"] * 0.5 - 2.8)], sub_top - 0.02, 0.06)
    C.add_feature(doc, g_gpu, "PCB_GPU_Pin1Triangle", "基板左上角黄色 Pin1 三角标记", pin1_tri, (0.88, 0.76, 0.20), lines=False)
    silk_front_extra.append(T.fit_text_at("G1", 2.8, 0.025, (95.5, 41.5, z_front), ux=(1, 0, 0), uy=(0, 1, 0), font=T.FONT_TEXT, embed=0.01))
    keep_front.append((95.5, 41.5, 6.0, 4.5))
    C.add_feature(doc, g_gpu, "PCB_GPU_DieMarking", "核心 die 激光刻字 NVIDIA / GB206-300-A1", C.compound([die_mark1, die_mark2]), (0.58, 0.60, 0.62), spec="Laser markings read from teardown macro photos", lines=False)

    keep_front.append((gcx, gcy, gp["substrate_w"] + 0.8, gp["substrate_h"] + 0.8))

    # ---- 3. Memory front & back (4 front + 4 back = 16GB) ----
    mh = p["memory_height"]
    front_mem_bodies = []
    back_mem_bodies = []
    mem_texts = []
    for m in p["memory_front"]:
        cx, cy = m["center"]
        wx, hy = m["size_xy"]
        front_mem_bodies.append(C.rbox(cx, cy, z_front + mh * 0.5, wx, hy, mh, 0.22, axis="Z"))
        # Subtle grey laser etch on top
        lines = C.compound([
            T.fit_text_at("SAMSUNG", 1.15, 0.012, (cx, cy + 2.4, z_front + mh), ux=(1, 0, 0), uy=(0, 1, 0), font=T.FONT_TEXT, embed=0.004, target_w=min(wx - 2.0, 8.5), stretch=True),
            T.fit_text_at("K4VAF325ZC-SC28", 0.78, 0.012, (cx, cy - 0.2, z_front + mh), ux=(1, 0, 0), uy=(0, 1, 0), font=T.FONT_TEXT, embed=0.004, target_w=min(wx - 1.5, 11.2), stretch=True),
            T.fit_text_at("646", 0.8, 0.012, (cx - wx * 0.25, cy - 2.6, z_front + mh), ux=(1, 0, 0), uy=(0, 1, 0), font=T.FONT_TEXT, embed=0.004),
        ])
        mem_texts.append(lines)
        keep_front.append((cx, cy, wx + 0.6, hy + 0.6))

    for m in p["memory_back"]:
        cx, cy = m["center"]
        wx, hy = m["size_xy"]
        back_mem_bodies.append(C.rbox(cx, cy, z_back - mh * 0.5, wx, hy, mh, 0.22, axis="Z"))
        # Back face (-Z outward normal): reading direction -X, glyph up +Y
        mem_texts.append(C.compound([
            T.fit_text_at("SAMSUNG", 1.1, 0.01, (cx, cy + 1.6, z_back - mh), ux=(-1, 0, 0), uy=(0, 1, 0), font=T.FONT_TEXT, embed=0.004, target_w=min(wx - 2.0, 8.5), stretch=True),
            T.fit_text_at("K4VAF325ZC", 0.85, 0.01, (cx, cy - 1.3, z_back - mh), ux=(-1, 0, 0), uy=(0, 1, 0), font=T.FONT_TEXT, embed=0.004, target_w=min(wx - 1.8, 10.5), stretch=True),
        ]))
        keep_back.append((cx, cy, wx + 0.6, hy + 0.6))

    C.add_feature(doc, g_mem, "PCB_Memory_Front4", "正面 4 颗 GDDR7 显存 · M3/M4 核心上方竖放，M1/M2 核心右侧横放", C.compound(front_mem_bodies), p_color(p, "chip_black"), spec="4 x Samsung K4VAF325ZC-SC28 16Gb (2GB) GDDR7 28Gbps FBGA266, front side (8GB total on front)", lines=False)
    C.add_feature(doc, g_mem, "PCB_Memory_Back4", "背面 4 颗 GDDR7 显存 · 与正面 4 颗 clamshell 对位（M501~M504）", C.compound(back_mem_bodies), p_color(p, "chip_black"), spec="4 x Samsung K4VAF325ZC-SC28 on PCB back side directly behind front M3/M4/M1/M2 positions (total 16GB, 128-bit bus)", lines=False)
    C.add_feature(doc, g_mem, "PCB_Memory_LaserText", "显存表面激光刻字（K4VAF325ZC-SC28）", C.compound(mem_texts), (0.36, 0.38, 0.40), spec="Subtle dark grey laser part markings matching teardown macro photos", lines=False)

    # ---- 4. VRM front ----
    v = p["vrm"]
    drmos_bodies, drmos_leads = [], []
    ind_bodies, ind_caps, ind_texts = [], [], []
    cap_bodies_all, cap_metals_all, cap_whites_all = [], [], []

    for y in v["core_phase_ys"]:
        # DrMOS SiC653A 5x5x0.75
        dx0 = v["core_drmos_x"]
        dw, dh = v["core_drmos_size_xy"]
        drmos_bodies.append(C.rbox(dx0, y, z_front + v["core_drmos_h"] * 0.5, dw, dh, v["core_drmos_h"], 0.12, axis="Z"))
        for k in range(6):
            off = -2.0 + k * 0.8
            for sgn in (-1, 1):
                drmos_leads.append(C.box_c(dx0 + sgn * (dw * 0.5 + 0.2), y + off, z_front + 0.1, 0.45, 0.3, 0.2))
                drmos_leads.append(C.box_c(dx0 + off, y + sgn * (dh * 0.5 + 0.2), z_front + 0.1, 0.3, 0.45, 0.2))
        keep_front.append((dx0, y, dw + 1.2, dh + 0.8))

        # R10 grey molded inductor with end electrodes and R10 marking
        ix0 = v["core_ind_x"]
        iw, ih = v["core_ind_body_xy"]
        ih_h = v["core_ind_h"]
        ind_bodies.append(C.rbox(ix0, y, z_front + ih_h * 0.5, iw, ih, ih_h, 0.35, axis="Z"))
        for sgn in (-1, 1):
            ind_caps.append(C.box_c(ix0 + sgn * (iw * 0.5 - 0.25), y, z_front + 0.65, 0.7, ih - 0.4, 1.3))
        ind_texts.append(T.fit_text_at("R10", 2.2, 0.035, (ix0, y, z_front + ih_h), ux=(1, 0, 0), uy=(0, 1, 0), font=T.FONT_TEXT, embed=0.02))
        keep_front.append((ix0, y, iw + 0.5, ih + 0.5))

    # Left 6 input polymer caps: HORIZONTAL (6.6 X x 4.3 Y), X-end silver electrodes, left '100' + right grey square box with dark '+'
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
    for cx, cy in v["mem_cap_centers"]:
        b, m, w = _poly_cap(cx, cy, pw, ph, v["poly_cap_h"], z_front, "front")
        cap_bodies_all.append(b); cap_metals_all.append(m); cap_whites_all.append(w)
        cap_whites_all.append(T.fit_text_at("100", 1.05, 0.02, (cx, cy - 1.2, z_front + v["poly_cap_h"]), ux=(1, 0, 0), uy=(0, 1, 0), font=T.FONT_TEXT, embed=0.01))
        keep_front.append((cx, cy, pw + 0.5, ph + 0.5))

    # R22 and R20 right inductors
    for key, pos, bxy, mark, vert in [
        ("R22", v["r22_center"], v["r22_body_xy"], "R22", True),
        ("R20a", v["r20_centers"][0], v["r20_body_xy"], "R20", False),
        ("R20b", v["r20_centers"][1], v["r20_body_xy"], "R20", False),
    ]:
        cx, cy = pos
        wx, hy = bxy
        h = 3.6
        ind_bodies.append(C.rbox(cx, cy, z_front + h * 0.5, wx, hy, h, 0.35, axis="Z"))
        # end electrodes oriented along body orientation
        if vert:
            for sgn in (-1, 1):
                ind_caps.append(C.box_c(cx, cy + sgn * (hy * 0.5 - 0.25), z_front + 0.6, wx - 0.4, 0.7, 1.2))
            ux, uy = (0, 1, 0), (-1, 0, 0)
        else:
            for sgn in (-1, 1):
                ind_caps.append(C.box_c(cx + sgn * (wx * 0.5 - 0.25), cy, z_front + 0.6, 0.7, hy - 0.4, 1.2))
            ux, uy = (1, 0, 0), (0, 1, 0)
        ind_texts.append(T.fit_text_at(mark, 2.1, 0.035, (cx, cy, z_front + h), ux=ux, uy=uy, font=T.FONT_TEXT, embed=0.02))
        keep_front.append((cx, cy, wx + 0.6, hy + 0.6))

    # Memory MOSFETs QA311N6N
    mos_bodies, mos_leads = [], []
    for cx, cy in v["mem_mosfet_centers"]:
        wx, hy = v["mem_mosfet_size_xy"]
        h = v["mem_mosfet_h"]
        mos_bodies.append(C.rbox(cx, cy, z_front + h * 0.5, wx, hy, h, 0.12, axis="Z"))
        mos_leads.append(C.box_c(cx, cy, z_front + 0.08, wx + 0.7, hy + 0.6, 0.16))
        keep_front.append((cx, cy, wx + 1.2, hy + 1.2))

    # Aux inductors with exposed orange-copper solder pad base and realistic small body sizes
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

    C.add_feature(doc, g_vrm, "PCB_VRM_CoreDrMOS6", "核心 6 相 Dr.MOS · Vishay SiC653A（MLP55 5×5×0.75mm，50A）", C.compound(drmos_bodies), p_color(p, "ic_black"), spec="6 x Vishay SiC653A 50A VRPower DrMOS in PowerPAK MLP55-31L 5.0x5.0x0.75 mm, X=33.3 column (silkscreen U labels)", lines=False)
    C.add_feature(doc, g_vrm, "PCB_VRM_DrMOSLeads", "Dr.MOS 周边焊端/引脚", C.compound(drmos_leads), p_color(p, "solder"), lines=False)
    r10_bodies = [C.rbox(v["core_ind_x"], y, z_front + v["core_ind_h"] * 0.5, v["core_ind_body_xy"][0], v["core_ind_body_xy"][1], v["core_ind_h"], 0.35, axis="Z") for y in v["core_phase_ys"]]
    C.add_feature(doc, g_vrm, "PCB_VRM_CoreInductors6", "核心 6 相 R10 模压功率电感（中心距 8.71mm）", C.compound(r10_bodies), p_color(p, "inductor"), spec="6 x R10 (0.10 uH class) molded power inductors in left column X=44.38", lines=False)
    # Remaining inductors (right R22, R20, aux) separate object so R10 group is exact 6 bodies
    other_inds = ind_bodies[6:]
    C.add_feature(doc, g_vrm, "PCB_VRM_OtherInductors", "显存/辅助电感 · R22、2×R20、2R2/1R0 辅助电感", C.compound(other_inds), p_color(p, "inductor"), spec="R22 (vertical orientation), 2x R20 memory VRM inductors and auxiliary buck inductors", lines=False)
    C.add_feature(doc, g_vrm, "PCB_VRM_IndEndCaps", "电感金属端电极", C.compound(ind_caps), p_color(p, "solder"), lines=False)
    C.add_feature(doc, g_vrm, "PCB_VRM_IndMarkings", "电感印字与左电容极性方框内 '+'", C.compound(ind_texts + cap_dark_plus), p_color(p, "inductor_text"), lines=False)
    C.add_feature(doc, g_vrm, "PCB_VRM_PolyCaps", "聚合物电容本体（左 6 横放 100uF + 显存 2 颗 100）", C.compound(cap_bodies_all), p_color(p, "cap_polymer"), spec="Conductive polymer capacitors with measured horizontal orientation on left input column", lines=False)
    C.add_feature(doc, g_vrm, "PCB_VRM_PolyCapMetals", "聚合物电容金属端子", C.compound(cap_metals_all), p_color(p, "silver"), lines=False)
    C.add_feature(doc, g_vrm, "PCB_VRM_PolyCapMarks", "聚合物电容极性 + 与 100 容量标记", C.compound(cap_whites_all), p_color(p, "silk_white"), lines=False)
    C.add_feature(doc, g_vrm, "PCB_VRM_MemMOSFET2", "显存供电 2 相 MOSFET · uPI QA311N6N 上下桥封装", C.compound(mos_bodies + mos_leads), p_color(p, "chip_black"), spec="2 x uPI QA311N6N asymmetric dual N-channel MOSFET (59A HS / 135A LS class), silkscreen Q labels", lines=False)

    # Small ICs (BIOS SOIC, U503/330 inductor, HT32 driver IC)
    bios_b, bios_l = _ic_soic(v["bios_ic"]["center"][0], v["bios_ic"]["center"][1], z_front, v["bios_ic"]["size_xy"][0], v["bios_ic"]["size_xy"][1], v["bios_ic"]["h"], n_pins_side=4, pitch=1.4)
    ht_b, ht_l = _ic_soic(v["ht32_ic"]["center"][0], v["ht32_ic"]["center"][1], z_front, v["ht32_ic"]["size_xy"][0], v["ht32_ic"]["size_xy"][1], v["ht32_ic"]["h"], n_pins_side=3, pitch=1.2)
    # HT32 pin rows along long X edges instead: simple add leads on top/bottom Y
    ht_l = C.compound([C.box_c(v["ht32_ic"]["center"][0] - 3.2 + i * 0.8, v["ht32_ic"]["center"][1] + sgn * (v["ht32_ic"]["size_xy"][1] * 0.5 + 0.25), z_front + 0.1, 0.35, 0.55, 0.2)
                       for i in range(9) for sgn in (-1, 1)])
    ic330 = v["ind_330_top"]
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
    for ic in (v["bios_ic"], v["ht32_ic"]):
        keep_front.append((ic["center"][0], ic["center"][1], ic["size_xy"][0] + 1.5, ic["size_xy"][1] + 1.5))
    keep_front.append((ic330["center"][0], ic330["center"][1], ic330["size_xy"][0] + 1.2, ic330["size_xy"][1] + 1.2))

    # ---- 5. 8pin right-angle header ----
    p8 = p["power_8pin"]
    bx_c = p8["body_x_center"]
    by0, by1 = p8["body_y_back"], p8["body_y_front"]
    bw = p8["body_w_x"]
    bh_z = p8["body_h_z"]
    body = C.rbox(bx_c, 0.5 * (by0 + by1), z_front + bh_z * 0.5, bw, by1 - by0, bh_z, 0.45, axis="Z")
    # Cut 8 square pin wells on +Y mating face (Y = by1), 4 columns along X at 4.2 pitch, 2 rows along Z at 4.2 pitch
    z_mid = z_front + bh_z * 0.5
    z_rows = [z_mid - p8["pin_hole_pitch_z"] * 0.5, z_mid + p8["pin_hole_pitch_z"] * 0.5]
    well_tools = []
    well_pins = []
    for px in p8["pin_cols_x"]:
        for zr in z_rows:
            well_tools.append(C.box_c(px, by1 - 2.2, zr, 2.35, 5.2, 2.35))
            # inner contact pin inside well (thin brass pin along Y)
            well_pins.append(C.box_c(px, by1 - 1.5, zr, 1.2, 1.6, 1.2))
    body = body.cut(C.compound(well_tools))
    # Polarization alignment rib on +Y face side (CEM 2x4 alignment rib) + latch boss
    rib = C.box_c(bx_c + bw * 0.5 + 0.25, by1 - 0.3, z_mid, 0.7, 1.4, bh_z - 1.5)
    body = body.fuse(rib).removeSplitter()

    # Solder legs and pads: 8 pins at pin_cols_x and solder_rows_y, visible solder fillets on front and gold rings + bumps on back
    solder_front, back_silver_rings, back_pin_holes, u_loops_front = [], [], [], []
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
    silk_front_extra.append(T.fit_text_at("J4", 1.5, 0.02, (145.0, 109.0, z_front), ux=(1, 0, 0), uy=(0, 1, 0), font=T.FONT_TEXT, embed=0.01))

    keep_front.append((bx_c, 0.5 * (by0 + by1) - 3.0, bw + 2.5, (by1 - by0) + 8.0))
    keep_back.append((bx_c, 0.5 * (by0 + by1) - 4.0, bw + 2.0, (by1 - by0) + 9.0))

    # ---- 6. Video connectors on PCB left edge (HDMI low Y, DP1/2/3 above) ----
    port_front_faces = []
    for vp in p["video_ports_pcb"]:
        kind = vp["kind"]
        yc = vp["y_center"]
        wf = vp["shell_w_y"]
        x0 = vp["shell_x_front"]
        x1 = vp["shell_x_back"]
        depth_x = x1 - x0
        is_dp = kind == "DP"
        hz = 6.6 if is_dp else 5.8
        body_w = wf - 2.1  # shell main body width along Y, ears extend to wf
        shell = C.rbox(0.5 * (x0 + x1), yc, z_front + hz * 0.5, depth_x, body_w, hz, 0.4, axis="Z")
        # Mounting ears on left/right Y sides at front/rear -> brings Y span to shell_w_y
        ear_shapes = []
        for sgn in (-1, 1):
            ey = yc + sgn * (wf * 0.5 - 0.55)
            ear_shapes.append(C.box_c(x0 + depth_x * 0.32, ey, z_front + hz * 0.42, depth_x * 0.5, 1.1, hz * 0.84))
        shell = shell.fuse(C.compound(ear_shapes)).removeSplitter()

        # Cut mating cavity on -X face (facing rear bracket)
        cav_len = depth_x * 0.65
        if is_dp:
            # DP opening polygon in local (Y, Z) around (yc, z_c) - asymmetric bevel
            zc = z_front + hz * 0.5
            ow, oh = 11.6, 4.3
            pts_yz = [
                (yc - ow * 0.5, zc - oh * 0.5 + 1.0),
                (yc - ow * 0.5 + 1.0, zc - oh * 0.5),
                (yc + ow * 0.5, zc - oh * 0.5),
                (yc + ow * 0.5, zc + oh * 0.5 - 1.0),
                (yc + ow * 0.5 - 1.0, zc + oh * 0.5),
                (yc - ow * 0.5, zc + oh * 0.5),
            ]
            # Build prism in XZ? Use poly_prism in XY then map: easier make polygon in (x_local=X, y_local=Y) and extrude along Z then rotate so opening along X
            # Build 2D polygon in (Y, Z) and place via place_local with ux=(0,1,0), uy=(0,0,1) -> local Z = ux cross uy = (1,0,0) = +X
            wire = Part.makePolygon([V(a, b, 0) for a, b in pts_yz] + [V(pts_yz[0][0], pts_yz[0][1], 0)])
            cav = Part.Face(wire).extrude(V(0, 0, cav_len + 0.4))
            cav = C.place_local(cav, (x0 - 0.2, 0, 0), (0, 1, 0), (0, 0, 1))
            shell = shell.cut(cav)
            # Cut 3 EMI spring slots on top +Z face of shell
            slots = []
            for sxx in (x0 + depth_x * 0.28, x0 + depth_x * 0.52, x0 + depth_x * 0.74):
                slots.append(C.box_c(sxx, yc, z_front + hz - 0.12, 2.8, 1.3, 0.6))
            shell = shell.cut(C.compound(slots))
            # Dark inner tongue + gold contact pins visible inside
            tongue = C.box_c(x0 + cav_len * 0.45, yc, zc - oh * 0.22, cav_len * 0.85, ow - 2.2, 1.1)
            pins = [C.box_c(x0 + 1.2 + (cav_len * 0.55) * i / 9.0, yc, zc - oh * 0.22 + 0.56, 0.45, ow - 3.0, 0.04) for i in range(1)]
            pin_strips = C.box_c(x0 + 0.35, yc, zc - oh * 0.22 + 0.57, 0.9, ow - 2.8, 0.05)
        else:
            # HDMI symmetric trapezoidal opening in YZ
            zc = z_front + hz * 0.5
            ow, oh = 10.2, 4.4
            pts_yz = [
                (yc - ow * 0.5, zc - oh * 0.25),
                (yc - ow * 0.5 + 1.5, zc - oh * 0.5),
                (yc + ow * 0.5 - 1.5, zc - oh * 0.5),
                (yc + ow * 0.5, zc - oh * 0.25),
                (yc + ow * 0.5 - 1.0, zc + oh * 0.5),
                (yc - ow * 0.5 + 1.0, zc + oh * 0.5),
            ]
            wire = Part.makePolygon([V(a, b, 0) for a, b in pts_yz] + [V(pts_yz[0][0], pts_yz[0][1], 0)])
            cav = Part.Face(wire).extrude(V(0, 0, cav_len + 0.4))
            cav = C.place_local(cav, (x0 - 0.2, 0, 0), (0, 1, 0), (0, 0, 1))
            shell = shell.cut(cav)
            slots = [C.box_c(x0 + depth_x * 0.4, yc, z_front + hz - 0.12, 2.6, 1.3, 0.6),
                     C.box_c(x0 + depth_x * 0.7, yc, z_front + hz - 0.12, 2.6, 1.3, 0.6)]
            shell = shell.cut(C.compound(slots))
            tongue = C.box_c(x0 + cav_len * 0.45, yc, zc - 0.2, cav_len * 0.85, ow - 2.4, 1.0)
            pin_strips = C.compound([
                C.box_c(x0 + 0.35, yc, zc + 0.32, 0.8, ow - 3.2, 0.05),
                C.box_c(x0 + 0.35, yc, zc - 0.72, 0.8, ow - 3.2, 0.05),
            ])

        # Port solder feet on PCB
        feet = [C.box_c(x0 + depth_x * 0.3, yc + sgn * (wf * 0.5 + 0.1), z_front + 0.12, 2.2, 1.1, 0.24) for sgn in (-1, 1)] + \
               [C.box_c(x1 - 1.0, yc + sgn * (body_w * 0.5 + 0.2), z_front + 0.12, 2.4, 1.2, 0.24) for sgn in (-1, 1)]
        C.add_feature(doc, g_conn, f"PCB_Conn_{kind}_{int(round(yc))}_Shell", f"{kind} 金属屏蔽壳与弹片槽（Y={yc:.2f}，插口朝 -X）", shell, p_color(p, "silver"), spec=f"{kind} 2.1 receptacle metal shell mounted on PCB left edge, opening faces -X", lines=False)
        C.add_feature(doc, g_conn, f"PCB_Conn_{kind}_{int(round(yc))}_Core", f"{kind} 内部绝缘舌片", tongue, p_color(p, "conn_plastic"), lines=False)
        C.add_feature(doc, g_conn, f"PCB_Conn_{kind}_{int(round(yc))}_Feet", f"{kind} 外壳固定焊脚", C.compound(feet), p_color(p, "solder"), lines=False)
        # Also gold pin strip overlay for realism
        C.add_feature(doc, g_conn, f"PCB_Conn_{kind}_{int(round(yc))}_Pins", f"{kind} 触点针排", pin_strips if isinstance(pin_strips, Part.Shape) else C.compound(pin_strips), p_color(p, "gold_pad"), lines=False)
        keep_front.append(((x0 + x1) * 0.5, yc, depth_x + 2.5, wf + 2.5))
        port_front_faces.append({"kind": kind, "x_front": x0, "y_center": yc, "z_center": z_front + hz * 0.5, "w_y": ow if is_dp else ow, "h_z": oh, "is_dp": is_dp})

    # ---- 7. Fan and ARGB LED headers ----
    hdr_bodies, hdr_pins = [], []
    hdr_marks = []
    for hd in p["headers_pcb_front"]:
        cx, cy = hd["center"]
        wx, hy = hd["size_xy"]
        h = hd["h"]
        b = C.rbox(cx, cy, z_front + h * 0.5, wx, hy, h, 0.25, axis="Z")
        # Single long mating slot on top face with 4 gold pins inside
        slot = C.box_c(cx, cy, z_front + h - 0.8, wx - 2.2, 2.4, 2.4)
        b = b.cut(slot)
        for k in range(4):
            px = cx - 3.0 + k * 2.0
            hdr_pins.append(C.box_c(px, cy, z_front + h - 1.6, 0.36, 0.36, 1.8))
        hdr_bodies.append(b)
        hdr_marks.append(T.fit_text_at(hd["name"], 1.3, 0.025, (cx, cy - hy * 0.5 - 0.95, z_front), ux=(1, 0, 0), uy=(0, 1, 0), font=T.FONT_TEXT, embed=0.01))
        keep_front.append((cx, cy, wx + 1.5, hy + 3.2))

    C.add_feature(doc, g_conn, "PCB_Conn_FanLED_Headers", "风扇 4pin (FAN1) 与 ARGB 灯效插座 (LED1) · 白色胶壳 4 针", C.compound(hdr_bodies), p_color(p, "sticker_white"), spec="Two 4-pin headers near bottom-right PCB edge for fan PWM and ARGB", lines=False)
    C.add_feature(doc, g_conn, "PCB_Conn_FanLED_Pins", "风扇/灯条插座镀金针脚", C.compound(hdr_pins), p_color(p, "gold"), lines=False)

    # ---- 8. Backside ICs, back MLCC cluster, back small caps ----
    back_ic_bodies, back_ic_leads = [], []
    for ic in p["pcb_back_ics"]:
        cx, cy = ic["center"]
        b, l = _qfn32(cx, cy, z_back, "back", size=4.0, h=0.75)
        back_ic_bodies.append(b)
        back_ic_leads.append(l)
        keep_back.append((cx, cy, 6.8, 6.8))
    # Tiny laser label on U21/U10 outer face
    u21 = p["pcb_back_ics"][0]
    u10 = p["pcb_back_ics"][1]
    ic_marks = C.compound([
        T.fit_text_at(u21.get("mark", "uS5650Q"), 0.72, 0.01, (u21["center"][0], u21["center"][1], z_back - 0.75), ux=(-1, 0, 0), uy=(0, 1, 0), font=T.FONT_TEXT, embed=0.003, target_w=3.3, stretch=True),
        T.fit_text_at(u10.get("mark", "ENCO"), 0.8, 0.01, (u10["center"][0], u10["center"][1], z_back - 0.75), ux=(-1, 0, 0), uy=(0, 1, 0), font=T.FONT_TEXT, embed=0.003, target_w=2.9, stretch=True),
    ])

    back_cap_bodies, back_cap_marks = [], []
    for bc in p["pcb_back_extra"]["cap330_back"]:
        cx, cy = bc["center"]
        wx, hy = bc["size_xy"]
        b, m, w = _poly_cap(cx, cy, wx, hy, 1.8, z_back, "back")
        back_cap_bodies.append(b)
        back_ic_leads.append(m)
        back_cap_marks.append(w)
        keep_back.append((cx, cy, wx + 0.8, hy + 0.8))
    C.add_feature(doc, g_back, "PCB_Back_PWM_U21_U10", "背面供电主控 U21（AOS AOZ73004CQI 4相 PWM，QFN-32 4×4）与监控 U10（uPI uS5650Q）", C.compound(back_ic_bodies), p_color(p, "ic_black"), spec="U21 AOS AOZ73004CQI 4x4mm 32-pin QFN core PWM controller; U10 uPI uS5650Q WQFN-4x4-32L power monitor; both located on back near X=9.3 column (cross-verified by two independent registrations on expw_24)", lines=False)
    C.add_feature(doc, g_back, "PCB_Back_IC_Leads", "背面 QFN 芯片引脚与背面聚合物电容金属端子", C.compound(back_ic_leads), p_color(p, "solder"), lines=False)
    C.add_feature(doc, g_back, "PCB_Back_IC_Marks", "背面芯片激光印字", ic_marks, (0.38, 0.40, 0.42), lines=False)
    C.add_feature(doc, g_back, "PCB_Back_Cap330", "背面辅助聚合物电容（330 标识区）", C.compound(back_cap_bodies), p_color(p, "cap_polymer"), lines=False)
    C.add_feature(doc, g_back, "PCB_Back_Cap330Marks", "背面辅助电容极性标记", C.compound(back_cap_marks), p_color(p, "silk_white"), lines=False)
    C.add_feature(doc, g_back, "PCB_Back_Cap330Labels", "背面电容位号标记与去耦", C.compound(back_cap_marks[:0]) if False else T.fit_text_at("330", 1.0, 0.01, (p["pcb_back_extra"]["cap330_back"][0]["center"][0], p["pcb_back_extra"]["cap330_back"][0]["center"][1], z_back - 1.8), ux=(-1, 0, 0), uy=(0, 1, 0), font=T.FONT_TEXT, embed=0.004), (0.35, 0.37, 0.39), lines=False)

    # ---- 9. Auto-placed MLCCs and chip resistors (collision-free against keepouts & holes) ----
    mlcc = MLCCCollector(z_front, z_back)
    xb_front = (1.5, 164.5)
    yb_front = (12.2, 117.5)
    # Avoid right concave notch region: PCB exists only left of right outline - enforce extra keepout outside outline approx
    # Right outline: for Y in 46.5..80 PCB max X is 149.8; for Y in 80..103.5 line from (149.8,80) to (165.83,103.5); for Y>103.5 max X 165.83
    def pcb_x_max_at_y(yy):
        if yy < 14.3:
            return 166.7
        if yy <= 32.5:
            return 166.7
        if yy < 46.5:
            t = (yy - 32.5) / (46.5 - 32.5)
            return 166.7 + (149.8 - 166.7) * t
        if yy <= 80.0:
            return 149.8
        if yy < 103.5:
            t = (yy - 80.0) / (103.5 - 80.0)
            return 149.8 + (165.83 - 149.8) * t
        return 165.83

    # Measured passive clusters (no large uniform fake carpets); uniform orientation inside each cluster.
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

    C.add_feature(doc, g_smd, "PCB_SMD_MLCC_Front", "正面 MLCC 陶瓷电容群（自动避障排布，米黄本体）", C.compound(mlcc.bodies["front"]), p_color(p, "mlcc_tan"), spec=f"{len(mlcc.bodies['front'])} front MLCC bodies placed in verified passive zones avoiding all chips/inductors/holes", lines=False)
    C.add_feature(doc, g_smd, "PCB_SMD_MLCC_FrontEnds", "正面 MLCC 银色焊端", C.compound(mlcc.ends["front"]), p_color(p, "mlcc_silver"), lines=False)
    if mlcc.res_bodies["front"]:
        C.add_feature(doc, g_smd, "PCB_SMD_Resistor_Front", "正面贴片电阻本体（簇内统一方向）", C.compound(mlcc.res_bodies["front"]), p_color(p, "ic_black"), lines=False)
    C.add_feature(doc, g_back, "PCB_SMD_MLCC_Back", "背面 MLCC 电容群（含核心正后方 17×17 去耦阵列，米黄本体）", C.compound(mlcc.bodies["back"]), p_color(p, "mlcc_tan"), spec=f"{len(mlcc.bodies['back'])} back MLCC bodies incl dense CORE_MLCC array directly behind GPU die", lines=False)
    C.add_feature(doc, g_back, "PCB_SMD_MLCC_BackEnds", "背面 MLCC 银色焊端", C.compound(mlcc.ends["back"]), p_color(p, "mlcc_silver"), lines=False)
    if mlcc.res_bodies["back"]:
        C.add_feature(doc, g_back, "PCB_SMD_Resistor_Back", "背面贴片电阻本体", C.compound(mlcc.res_bodies["back"]), p_color(p, "ic_black"), lines=False)

    # ---- 10. PCB silkscreen & stickers ----
    silks_front = list(silk_front_extra)
    silk = p["silkscreen_pcb"]
    silks_front.append(T.fit_text_at(silk["board_id"], silk["board_id_size"], 0.025, (silk["board_id_center"][0], silk["board_id_center"][1], z_front), ux=(1, 0, 0), uy=(0, 1, 0), font=T.FONT_TEXT, embed=0.01, target_w=silk.get("board_id_target_w", 20.0), stretch=True))
    # Measured M1~M4 silk positions & directions from teardown audit
    silks_front.append(T.fit_text_at("M3", 1.65, 0.02, (91.3, 80.2, z_front), ux=(1, 0, 0), uy=(0, 1, 0), font=T.FONT_TEXT, embed=0.008, target_w=3.6, stretch=True))
    silks_front.append(T.fit_text_at("M4", 1.65, 0.02, (97.3, 80.2, z_front), ux=(1, 0, 0), uy=(0, 1, 0), font=T.FONT_TEXT, embed=0.008, target_w=3.6, stretch=True))
    silks_front.append(T.fit_text_at("M1", 1.25, 0.02, (114.7, 72.7, z_front), ux=(1, 0, 0), uy=(0, 1, 0), font=T.FONT_TEXT, embed=0.008, target_w=3.1, stretch=True))
    silks_front.append(T.fit_text_at("M2", 1.25, 0.02, (114.7, 56.3, z_front), ux=(1, 0, 0), uy=(0, 1, 0), font=T.FONT_TEXT, embed=0.008, target_w=3.1, stretch=True))
    silks_front.extend(hdr_marks)

    # Front QR sticker on left bottom PCB shoulder tab (stays below shroud bottom Y=11.4)
    qr_sticker = C.rbox(36.5, 7.8, z_front + 0.03, 5.0, 5.4, 0.06, 0.3, axis="Z")
    qr_marks = []
    for ix in range(8):
        for iy in range(9):
            if ((ix * 7 + iy * 11 + ix * iy) % 5) < 2 or (ix in (0, 1, 6, 7) and iy in (0, 1, 7, 8)):
                qr_marks.append(C.box_c(34.5 + ix * 0.58, 5.6 + iy * 0.54, z_front + 0.065, 0.48, 0.46, 0.015))
    # RoHS black-background sticker with white text (audit B-F10), partially overhanging Y=14.3 edge like real card
    rohs_sticker, rohs_txt = _rohs_shapes(p, z_front)

    C.add_feature(doc, g_silk, "PCB_Silk_Front", "PCB 正面丝印（GB206MW8、M1~M4、C 列位号、U5/U4、G1、J4、FAN/LED1 等）", C.compound(silks_front), p_color(p, "silk_white"), lines=False)
    C.add_feature(doc, g_silk, "PCB_QRSticker_Front", "正面左下二维码白贴纸", qr_sticker, p_color(p, "sticker_white"), lines=False)
    C.add_feature(doc, g_silk, "PCB_QRSticker_FrontInk", "正面二维码图案", C.compound(qr_marks), p_color(p, "ic_black"), lines=False)
    C.add_feature(doc, g_silk, "PCB_RoHSSticker_Black", "RoHS 黑底标签贴纸", rohs_sticker, (0.12, 0.12, 0.13), lines=False)
    C.add_feature(doc, g_silk, "PCB_RoHSSticker_WhiteText", "RoHS 白字印刷", rohs_txt, p_color(p, "silk_white"), lines=False)

    # Back silkscreen: all back text uses ux=(-1,0,0), uy=(0,1,0) (normal -Z, non-mirrored reading along -X, glyph up +Y)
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
    ])
    C.add_feature(doc, g_silk, "PCB_Silk_Back", "PCB 背面丝印（MADE IN CHINA、电源标识、四角对位框）", C.compound(bsilks), p_color(p, "silk_white"), lines=False)
    C.add_feature(doc, g_silk, "PCB_Back_BarcodeSticker", "PCB 背面白色条码标签", bsticker, p_color(p, "sticker_white"), lines=False)
    C.add_feature(doc, g_silk, "PCB_Back_BarcodeText", "背面条码标签文字", bstext, p_color(p, "ic_black"), lines=False)

    doc.recompute()

    # Validate all shapes in our top group subtree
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
        raise RuntimeError("PCB module produced invalid/empty shapes: " + ", ".join(invalid))

    comp = C.compound([o.Shape for o in feats])
    bb = comp.BoundBox
    return {
        "group": top.Name,
        "object_count": len(feats),
        "solid_count": nsolids,
        "invalid_count": len(invalid),
        "bbox": [round(bb.XMin, 2), round(bb.YMin, 2), round(bb.ZMin, 2), round(bb.XMax, 2), round(bb.YMax, 2), round(bb.ZMax, 2)],
        "port_front_faces": port_front_faces,
        "mlcc_front_count": len(mlcc.bodies["front"]),
        "mlcc_back_count": len(mlcc.bodies["back"]),
    }


def p_color(p, key):
    return C.COL.get(key, (0.5, 0.5, 0.5))
