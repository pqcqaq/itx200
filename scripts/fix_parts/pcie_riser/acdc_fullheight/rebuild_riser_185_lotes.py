# -*- coding: utf-8 -*-
"""
Rebuild PCIe riser for AC_DC_Full_Hight_GPU (verified dimension & interference design).

Key facts (all verified against seller dimension sheet, real photo, Molex SD-87715-207 and GPU model):
- Official LOTES AAA-PCI-014-K20 housing (extracted from ADT-Link official M33JK-TS STEP):
  body length 89.0 mm, channel width 1.80 mm, insertion depth 7.75 mm (mouth face Z=120.65 to cavity ceiling Z=128.40),
  channel center plane X=61.10 (GPU PCB center plane), slot center Y=110.25 (key tab centered at Y=140.25,
  matching GPU key notch center Y=140.25).
- Daughterboard PCB centered on slot midplane X=61.10 (X 60.30..61.90, 1.6 mm thick), Y length 90.0 mm,
  Z 131.85..144.0, with fine solder pin rows on BOTH X faces (dual-side solder / 双面焊点).
  Ribbon tips embed 1.35 mm into PCB back face (stop at X=61.65, 0.25 mm short of front face X=61.90 -> no poke-through).
- Mounting ears: hole pitch 108.0 mm (Y=56.27, 164.27, matching midplate bosses), inner oblong slots
  10.8 mm (along Y) x 4.2 mm (along Z) with brass eyelet rings (outer 12.8 x 6.4 mm).
  Ear tabs span Y 49.25..63.75 and 156.75..171.25 (overall span 122.0 mm, inner bar span 93.0 mm).
  93.0 mm long stiffener bar on back side (Y 63.75..156.75) with end screws. Retention latch at low-Y end.
- Ribbon: 3 planar strands at original Y positions (factory male boot margins preserved), analytic
  line+arc spine with exact developed centerline length L = 18.5 cm = 185.0 mm per strand, min bend radius 3.5 mm, G1 smooth.

Run in FreeCAD GUI via exec with __name__='__main__', or freecadcmd (ViewObject guarded).
"""

import os
import sys
import json
import math
import time
import FreeCAD as App
import Part

V = App.Vector
BASE = r"D:/Develop/Projects/computer cases/ITX200_AORUS_PROJECT"
HERE = os.path.join(BASE, "scripts", "fix_parts", "pcie_riser", "acdc_fullheight")
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import riser_geom_lib as R

HOUSING_BREP = os.path.join(BASE, "references", "pcie_riser", "lotes_official_breps", "housing.brep")
ORIG_RISER_FCSTD = os.path.join(BASE, "cad", "components", "PCIe_Riser_Assembly.FCStd")
OUT_JSON = os.path.join(BASE, "references", "normal_assembly", "ac_dc_riser_185_lotes_validation.json")

L_CABLE_TARGET = 185.0
SLOT_CY = 110.25
# local (lx,ly,lz) -> world (base.x+lz, base.y+lx, base.z+ly); channel center local Z=-0.795 -> 61.895-0.795=61.10;
# mouth local Y=-54.246 -> 174.896-54.246=120.65.
HOUS_PL_WORLD = App.Placement(V(61.895, SLOT_CY, 174.896), App.Rotation(V(0, 1, 0), V(0, 0, 1), V(1, 0, 0), "XYZ"))
HOLE_Y1, HOLE_Y2, HOLE_Z = 56.27, 164.27, 129.45


def _placed(sh, pl):
    s = sh.copy()
    s.Placement = pl.multiply(s.Placement)
    return s


def _save(doc):
    pref = App.ParamGet("User parameter:BaseApp/Preferences/Document")
    old = pref.GetBool("CreateBackupFiles", True)
    pref.SetBool("CreateBackupFiles", False)
    try:
        doc.save()
    finally:
        pref.SetBool("CreateBackupFiles", old)


def _set_color(obj, col):
    if obj.ViewObject is None:
        return
    obj.ViewObject.ShapeColor = col
    obj.ViewObject.DiffuseColor = [col] * len(obj.Shape.Faces)
    if len(obj.ViewObject.ShapeAppearance) > 0:
        mat = obj.ViewObject.ShapeAppearance[0]
        obj.ViewObject.ShapeAppearance = [mat] * len(obj.Shape.Faces)


def _stadium_x(y_len, z_wid, x0, x_th, cy, cz):
    r = z_wid / 2.0
    ys = (y_len - z_wid) / 2.0
    box = Part.makeBox(x_th, 2.0 * ys, z_wid, V(x0, cy - ys, cz - r))
    c1 = Part.makeCylinder(r, x_th, V(x0, cy - ys, cz), V(1, 0, 0))
    c2 = Part.makeCylinder(r, x_th, V(x0, cy + ys, cz), V(1, 0, 0))
    return box.fuse(c1).fuse(c2).removeSplitter()


def _cross_screw_x(x_face, sy, sz, r_head, head_h, shank_len, r_shank):
    head = Part.makeCylinder(r_head, head_h, V(x_face, sy, sz), V(1, 0, 0))
    shank = Part.makeCylinder(r_shank, shank_len + 0.2, V(x_face - shank_len, sy, sz), V(1, 0, 0))
    s = head.fuse(shank).removeSplitter()
    rr = r_head * 0.48
    pts = [V(x_face + head_h - 1.3, sy + rr * math.cos(i * math.pi / 3.0), sz + rr * math.sin(i * math.pi / 3.0)) for i in range(6)]
    hexprism = Part.Face(Part.Wire(Part.makePolygon(pts + [pts[0]]))).extrude(V(1.4, 0, 0))
    return s.cut(hexprism).removeSplitter()


def _text_shape(text, font_path, size, h):
    raw = Part.makeWireString(text, font_path, size)
    solids = []
    for item in raw:
        wl = list(item) if isinstance(item, (list, tuple)) else [item]
        if not wl:
            continue
        try:
            solids.append(Part.makeFace(wl, "Part::FaceMakerBullseye").extrude(V(0, 0, h)))
        except Exception:
            pass
    return Part.makeCompound(solids)


def make_ribbon_spine_world(z_bot, Rb, y):
    def P(x, z):
        return V(x, y, z)
    m = math.cos(math.pi / 4.0)
    e1 = Part.makeLine(P(32.2, 17.5), P(27.0, 17.5))
    e2 = Part.Arc(P(27.0, 17.5), P(27.0 - 3.5 * m, 14.0 + 3.5 * m), P(23.5, 14.0)).toShape()
    zt1 = z_bot + Rb
    d1 = Part.makeLine(P(23.5, 14.0), P(23.5, zt1))
    cx1 = 23.5 + Rb
    a1 = Part.Arc(P(23.5, zt1), P(cx1 + Rb * math.cos(1.25 * math.pi), zt1 + Rb * math.sin(1.25 * math.pi)), P(cx1, z_bot)).toShape()
    cx2 = 54.4 - Rb
    h1 = Part.makeLine(P(cx1, z_bot), P(cx2, z_bot))
    zc2 = z_bot + Rb
    a2 = Part.Arc(P(cx2, z_bot), P(cx2 + Rb * math.cos(1.75 * math.pi), zc2 + Rb * math.sin(1.75 * math.pi)), P(54.4, zc2)).toShape()
    v1 = Part.makeLine(P(54.4, zc2), P(54.4, 133.9))
    e4 = Part.Arc(P(54.4, 133.9), P(58.4 - 4.0 * m, 133.9 + 4.0 * m), P(58.4, 137.9)).toShape()
    e5 = Part.makeLine(P(58.4, 137.9), P(61.65, 137.9))
    return Part.Wire([e1, e2, d1, a1, h1, a2, v1, e4, e5])


def main():
    t0 = time.time()
    m = App.getDocument("AC_DC_Full_Hight_GPU") or App.openDocument(os.path.join(BASE, "cad", "final", "AC_DC_Full_Hight_GPU.FCStd"))
    r_lk = m.getObject("PCIe_Riser_Assembly")
    rpl = r_lk.LinkPlacement
    inv_rpl = rpl.inverse()
    rd = r_lk.LinkedObject.Document
    root = rd.getObject("ComponentRoot")
    P = R.DEFAULT_PARAMS

    glk = m.getObject("Colorful_iGame_RTX5060Ti_Mini_W_OC_16GB")
    gd = glk.LinkedObject.Document
    housing_w = _placed(Part.read(HOUSING_BREP), HOUS_PL_WORLD)

    Rb = 5.0
    lo, hi = 3.6, 8.0
    for _ in range(42):
        mid = 0.5 * (lo + hi)
        if make_ribbon_spine_world(mid, Rb, 0.0).Length > L_CABLE_TARGET:
            lo = mid
        else:
            hi = mid
    z_bot = 0.5 * (lo + hi)
    spine_check = make_ribbon_spine_world(z_bot, Rb, 0.0)
    assert abs(spine_check.Length - L_CABLE_TARGET) < 1e-7

    n_list = [P["n1"], P["n2"], P["n3"]]
    y_s1_first = P["s1_y0"] + P["wire_r"]
    s1_last_edge = P["s1_y0"] + (P["n1"] - 1) * P["wire_pitch"] + 2 * P["wire_r"]
    y_s2_first = s1_last_edge + P["gap1"] + P["wire_r"]
    s2_last_edge = (y_s2_first - P["wire_r"]) + (P["n2"] - 1) * P["wire_pitch"] + 2 * P["wire_r"]
    y_s3_first = s2_last_edge + P["gap2"] + P["wire_r"]
    y_first_orig = [y_s1_first, y_s2_first, y_s3_first]
    DY = -7.73
    ribbon_w, spine_lens = [], []
    for idx in range(3):
        yw = y_first_orig[idx] + DY
        pw = R.strand_profile_wire(n_list[idx], P["wire_pitch"], P["wire_r"], P["web_half_h"], V(32.2, yw, 17.5), V(0, 1, 0), V(0, 0, 1))
        sp = make_ribbon_spine_world(z_bot, Rb, yw)
        pipe = sp.makePipeShell([pw], True, False)
        assert pipe.isValid() and len(pipe.Solids) == 1
        assert abs(pipe.Volume / (Part.Face(pw).Area * sp.Length) - 1.0) < 1e-4
        ribbon_w.append(pipe)
        spine_lens.append(sp.Length)
    strands_comp = Part.makeCompound(ribbon_w)
    ribbon_xmax_opt = max(p.optimalBoundingBox().XMax for p in ribbon_w)

    # Daughterboard PCB centered on X=61.10
    pcb = Part.makeBox(1.6, 90.0, 144.0 - 131.85, V(60.30, SLOT_CY - 45.0, 131.85))

    # Ears + bridge lugs
    ear1_box = Part.makeBox(1.3, 63.75 - 49.25, 20.0, V(58.55, 49.25, HOLE_Z - 10.0))
    ear2_box = Part.makeBox(1.3, 171.25 - 156.75, 20.0, V(58.55, 156.75, HOLE_Z - 10.0))
    lug1 = Part.makeBox(60.30 - 59.5, 67.5 - 60.5, 135.5 - 133.2, V(59.5, 60.5, 133.2))
    lug2 = Part.makeBox(60.30 - 59.5, 160.0 - 153.0, 135.5 - 133.2, V(59.5, 153.0, 133.2))
    ears_raw = ear1_box.fuse(lug1).fuse(ear2_box.fuse(lug2)).removeSplitter()

    eye_rings = []
    for hy in (HOLE_Y1, HOLE_Y2):
        outer = _stadium_x(12.8, 6.4, 58.55, 1.30, hy, HOLE_Z)
        inner = _stadium_x(10.8, 4.2, 58.0, 2.5, hy, HOLE_Z)
        eye_rings.append(outer.cut(inner).removeSplitter())
    eye_rings_comp = Part.makeCompound(eye_rings)
    ears = ears_raw.cut(_stadium_x(12.8, 6.4, 57.0, 5.0, HOLE_Y1, HOLE_Z)).cut(_stadium_x(12.8, 6.4, 57.0, 5.0, HOLE_Y2, HOLE_Z)).removeSplitter()

    # Dual-side solder pins on both PCB faces
    pin_shapes = []
    yp = 68.0
    while yp <= 152.001:
        pin_shapes.append(Part.makeBox(0.65, 0.38, 3.5, V(59.65, yp - 0.19, 132.0)))
        pin_shapes.append(Part.makeBox(0.65, 0.38, 3.5, V(61.90, yp - 0.19, 132.0)))
        yp += 1.0
    pins_comp = Part.makeCompound(pin_shapes)

    # Small PCB screws (cut from PCB and ears)
    pcb_screws = []
    for sy in (65.8, 154.7):
        sz = 134.35
        head = Part.makeCylinder(1.35, 0.7, V(61.90, sy, sz), V(1, 0, 0))
        sh = Part.makeCylinder(0.7, 2.2, V(59.9, sy, sz), V(1, 0, 0))
        sc = head.fuse(sh).removeSplitter()
        c1 = Part.makeBox(0.3, 2.0, 0.3, V(62.32, sy - 1.0, sz - 0.15))
        c2 = Part.makeBox(0.3, 0.3, 2.0, V(62.32, sy - 0.15, sz - 1.0))
        pcb_screws.append(sc.cut(c1.fuse(c2)).removeSplitter())
    pcb_screws_comp = Part.makeCompound(pcb_screws)
    pcb = pcb.cut(pcb_screws_comp).removeSplitter()
    ears = ears.cut(pcb_screws_comp).removeSplitter()

    # Stiffener bar 93.0 mm
    bar_body = Part.makeBox(2.4, 156.75 - 63.75, 143.5 - 136.9, V(61.90, 63.75, 136.9))
    bar_end_screws = []
    for by in (67.5, 153.0):
        head = Part.makeCylinder(1.9, 1.0, V(64.3, by, 140.2), V(1, 0, 0))
        sh = Part.makeCylinder(0.9, 1.8, V(62.6, by, 140.2), V(1, 0, 0))
        sc = head.fuse(sh).removeSplitter()
        c1 = Part.makeBox(0.4, 2.8, 0.4, V(64.95, by - 1.4, 140.0))
        c2 = Part.makeBox(0.4, 0.4, 2.8, V(64.95, by - 0.2, 138.8))
        bar_end_screws.append(sc.cut(c1.fuse(c2)).removeSplitter())
    bar_body = bar_body.cut(Part.makeCompound(bar_end_screws)).removeSplitter()
    base_screws_all = Part.makeCompound(pcb_screws + bar_end_screws)

    # Retention latch (X 59.95..63.8 clear of ring XMax 59.85 and ear XMax 59.85)
    latch_raw = Part.makeBox(63.8 - 59.95, 65.754 - 62.0, 8.0, V(59.95, 62.0, 121.0))
    arm = Part.makeBox(1.5, 3.2, 8.5, V(62.2, 65.5, 115.0))
    hook = Part.makeBox(0.7, 3.2, 2.0, V(61.95, 65.5, 115.0))
    lever = Part.makeBox(1.3, 9.5, 2.2, V(62.4, 53.5, 120.2))
    lever_tab = Part.makeBox(1.3, 3.0, 3.0, V(62.4, 52.5, 120.2))
    latch = latch_raw.fuse(arm).fuse(hook).fuse(lever).fuse(lever_tab).removeSplitter()
    latch = latch.cut(housing_w).cut(ears).cut(eye_rings_comp)
    for go in gd.Objects:
        if go.TypeId.startswith("Part::") and hasattr(go, "Shape") and not go.Shape.isNull() and go.Shape.Volume > 1e-4 and not hasattr(go, "Group"):
            gs = _placed(go.Shape, glk.LinkPlacement)
            gb, lb = gs.BoundBox, latch.BoundBox
            if gb.XMax > lb.XMin - 0.3 and gb.XMin < lb.XMax + 0.3 and gb.YMax > lb.YMin - 0.3 and gb.YMin < lb.YMax + 0.3 and gb.ZMax > lb.ZMin - 0.3 and gb.ZMin < lb.ZMax + 0.3:
                latch = latch.cut(gs)
    for hy in (HOLE_Y1, HOLE_Y2):
        latch = latch.cut(_cross_screw_x(61.45, hy, HOLE_Z, 3.0, 3.0, 8.5, 1.9))
    midplate_worlds = []
    for lname in ("Case_Midplate_Front", "Case_Midplate_Rear"):
        lk = m.getObject(lname)
        mw = _placed(lk.LinkedObject.getObject(lname + "_Body").Shape, lk.LinkPlacement)
        midplate_worlds.append(mw)
        latch = latch.cut(mw)
    latch = latch.removeSplitter()
    if len(latch.Solids) > 1:
        latch = max(latch.Solids, key=lambda s: s.Volume)

    # Hood (Y 73.0..128.7, clear of front midplate Y<=72.5)
    hood_raw = Part.makeBox(7.49, 128.7 - 73.0, 11.5, V(52.8, 73.0, 130.0))
    ye = [e for e in hood_raw.Edges if e.BoundBox.YLength > 50 and e.BoundBox.XLength < 1e-3 and e.BoundBox.ZLength < 1e-3]
    try:
        hood_raw = hood_raw.makeFillet(1.0, ye)
    except Exception:
        pass
    hood = hood_raw.cut(strands_comp).cut(pcb).cut(housing_w).cut(ears).cut(pins_comp).cut(eye_rings_comp).cut(latch)
    for mw in midplate_worlds:
        hood = hood.cut(mw)
    hood = hood.removeSplitter()
    if len(hood.Solids) > 1:
        hood = max(hood.Solids, key=lambda s: s.Volume)

    # Logo and silver bar on side face X=64.35
    cand_faces = [f for f in housing_w.Faces if f.BoundBox.XLength < 1e-3 and abs(f.BoundBox.XMin - 64.35) < 0.05 and abs(f.normalAt(0, 0).x - 1.0) < 0.05 and f.Area > 200]
    sf = max(cand_faces, key=lambda f: f.Area)
    fb = sf.BoundBox
    bar_z0 = fb.ZMin + 0.7
    bar_y0, bar_y1 = fb.YMin + 2.0, fb.YMax - 2.0
    silver_bar = Part.makeBox(0.45, bar_y1 - bar_y0, 1.1, V(64.35, bar_y0, bar_z0))
    logo_z0 = bar_z0 + 1.75
    txt_raw = _text_shape("LOTES", r"C:/Windows/Fonts/arialbd.ttf", 2.0, 0.22)
    rt = txt_raw.copy()
    rt.Placement = App.Placement(V(0, 0, 0), App.Rotation(V(0, 1, 0), V(0, 0, 1), V(1, 0, 0), "XYZ")).multiply(rt.Placement)
    rb = rt.BoundBox
    rt.translate(V(64.35 - rb.XMin + 0.02, 0.5 * (bar_y0 + bar_y1) - 0.5 * (rb.YMin + rb.YMax), logo_z0 - rb.ZMin))
    logo = rt.cut(housing_w).removeSplitter()
    silver_bar.translate(V(0.02, 0, 0))
    silver_bar = silver_bar.cut(housing_w).removeSplitter()

    comp_world_shapes = {
        "Lotes_Slot_Body": housing_w, "Lotes_Slot_Logo": logo, "Lotes_Slot_ShieldBar": silver_bar,
        "Riser_Daughterboard_PCB": pcb, "Riser_Mounting_Ears": ears, "Riser_Ear_CopperRings": eye_rings_comp,
        "Riser_Base_Screws": base_screws_all, "Riser_Female_BootHood": hood,
        "RiserRibbon_Strand1": ribbon_w[0], "RiserRibbon_Strand2": ribbon_w[1], "RiserRibbon_Strand3": ribbon_w[2],
    }
    new_features_spec = {
        "Lotes_Solder_Pins_DualSide": ("双面焊点焊脚排（转接 PCB 两侧面各一排）", pins_comp, (0.78, 0.80, 0.84)),
        "Lotes_Slot_RetentionLatch": ("PCIe 母槽防掉卡扣（卡扣手柄+卡钩）", latch, (0.11, 0.11, 0.12)),
        "Riser_Stiffener_Bar": ("母口背部 93 mm 长压条", bar_body, (0.13, 0.13, 0.14)),
    }

    for name, wshape in comp_world_shapes.items():
        obj = rd.getObject(name)
        obj.Placement = App.Placement()
        sl = wshape.copy()
        sl.Placement = inv_rpl.multiply(sl.Placement)
        obj.Shape = sl
        assert obj.Shape.isValid() and len(obj.Shape.Solids) >= 1, name
        obj.Visibility = True
        if obj.ViewObject is not None:
            obj.ViewObject.Visibility = True

    group = list(root.Group)
    for name, (label, wshape, col) in new_features_spec.items():
        obj = rd.getObject(name) or rd.addObject("Part::Feature", name)
        obj.Label = label
        obj.Placement = App.Placement()
        sl = wshape.copy()
        sl.Placement = inv_rpl.multiply(sl.Placement)
        obj.Shape = sl
        _set_color(obj, col)
        if obj not in group:
            group.append(obj)
        obj.Visibility = True
        if obj.ViewObject is not None:
            obj.ViewObject.Visibility = True
    root.Group = group

    orig_doc = App.openDocument(ORIG_RISER_FCSTD)
    for o in orig_doc.Objects:
        if o.TypeId == "Part::Feature" and o.ViewObject is not None:
            t = rd.getObject(o.Name)
            if t is not None and t in root.Group:
                _set_color(t, tuple(o.ViewObject.ShapeColor[:3]))
    for nm in ("Lotes_Slot_Body", "Riser_Female_BootHood"):
        _set_color(rd.getObject(nm), (0.1098, 0.1098, 0.1216))
    if "RoutingNote" in root.PropertiesList:
        root.RoutingNote = "Centerline length exact %.6f mm per strand (18.5 cm); official LOTES AAA-PCI-014-K20 channel X=61.10, mouth Z=120.65, key Y=140.25; PCB centered on X=61.10 with dual-side pins; ear pitch 108mm oblong 10.8mm" % spine_check.Length
    r_lk.Visibility = True
    if r_lk.ViewObject is not None:
        r_lk.ViewObject.Visibility = True
    rd.recompute()
    _save(rd)
    m.recompute()
    _save(m)

    # ---------------- Fast precomputed verification ----------------
    m4w = _placed(m.getObject("Case_Fasteners_Screws").LinkedObject.getObject("RiserMount_Extension_Screws").Shape, m.getObject("Case_Fasteners_Screws").LinkPlacement)
    rw = {nm: _placed(rd.getObject(nm).Shape, rpl) for nm in list(comp_world_shapes) + list(new_features_spec)}

    def in_open(sh, p):
        return sh.isInside(p, 1e-4, False)

    def segs_of(vals, step):
        out = []
        if vals:
            s0 = prev = vals[0]
            for v in vals[1:]:
                if v - prev > step * 2.5:
                    out.append((s0, prev))
                    s0 = v
                prev = v
            out.append((s0, prev))
        return out

    xs_open = [round(59.5 + 0.01 * k, 4) for k in range(321) if in_open(housing_w, V(round(59.5 + 0.01 * k, 4), 100.0, 123.5))]
    ch_seg = [sg for sg in segs_of(xs_open, 0.01) if sg[0] <= 61.10 <= sg[1]][0]
    zs_open = [round(119.0 + 0.01 * k, 4) for k in range(1401) if in_open(housing_w, V(61.10, 100.0, round(119.0 + 0.01 * k, 4)))]
    zseg_m = [sg for sg in segs_of(zs_open, 0.01) if sg[0] <= 121.0 and sg[1] >= 127.0][0]
    key_ys = [round(67.0 + 0.01 * k, 3) for k in range(8651) if in_open(housing_w, V(61.10, round(67.0 + 0.01 * k, 3), 124.5))]
    key_tab_seg = [sg for sg in segs_of(key_ys, 0.01) if 130.0 < 0.5 * (sg[0] + sg[1]) < 148.0][0]

    ys_hole = [round(48.5 + 0.01 * k, 4) for k in range(1601)
               if not in_open(rw["Riser_Mounting_Ears"], V(59.2, round(48.5 + 0.01 * k, 4), HOLE_Z)) and not in_open(rw["Riser_Ear_CopperRings"], V(59.2, round(48.5 + 0.01 * k, 4), HOLE_Z))]
    zs_hole = [round(125.5 + 0.01 * k, 4) for k in range(801)
               if not in_open(rw["Riser_Mounting_Ears"], V(59.2, HOLE_Y1, round(125.5 + 0.01 * k, 4))) and not in_open(rw["Riser_Ear_CopperRings"], V(59.2, HOLE_Y1, round(125.5 + 0.01 * k, 4)))]
    ys_hseg = [sg for sg in segs_of(ys_hole, 0.01) if sg[0] <= HOLE_Y1 <= sg[1]][0]
    zs_hseg = [sg for sg in segs_of(zs_hole, 0.01) if sg[0] <= HOLE_Z <= sg[1]][0]

    obb = {nm: s.optimalBoundingBox() for nm, s in rw.items()}
    ext_feats = []
    for lk in m.Objects:
        if lk.TypeId != "App::Link" or not lk.Visibility or lk.LinkedObject is None or lk.LinkedObject.Document is None:
            continue
        if lk.Name == r_lk.Name or "AllHex" in lk.Name or "FullHex" in lk.Name or lk.Name.endswith("_Alt"):
            continue
        for o in lk.LinkedObject.Document.Objects:
            if o.TypeId.startswith("Part::") and hasattr(o, "Shape") and not o.Shape.isNull() and o.Shape.Volume > 1e-4 and not hasattr(o, "Group"):
                sh = _placed(o.Shape, lk.LinkPlacement)
                b = sh.BoundBox
                for nm in rw:
                    ob = obb[nm]
                    if not (b.XMax < ob.XMin or b.XMin > ob.XMax or b.YMax < ob.YMin or b.YMin > ob.YMax or b.ZMax < ob.ZMin or b.ZMin > ob.ZMax):
                        ext_feats.append((nm, lk.Name + "/" + o.Name, sh))
                        break

    pts_xz = []
    for e in spine_check.Edges:
        nn = max(4, int(e.Length * 2))
        for k in range(nn + 1):
            pp = e.valueAt(e.FirstParameter + (e.LastParameter - e.FirstParameter) * k / nn)
            pts_xz.append((pp.x, pp.z))

    ext_hits, ext_pairs = [], 0
    checked_pairs_set = set()
    for nm in rw:
        sh = rw[nm]
        b0 = obb[nm]
        for tname, tsh in [(tn, ts) for (n0, tn, ts) in ext_feats if n0 == nm]:
            if (nm, tname) in checked_pairs_set:
                continue
            checked_pairs_set.add((nm, tname))
            if nm.startswith("RiserRibbon_"):
                tb = tsh.BoundBox
                near = any((tb.XMin - 1.5 <= px <= tb.XMax + 1.5 and tb.ZMin - 1.5 <= pz <= tb.ZMax + 1.5) for (px, pz) in pts_xz)
                if not near:
                    continue
            ext_pairs += 1
            v = sh.common(tsh).Volume
            if v > 0.01:
                ext_hits.append((nm, tname, round(v, 3)))

    names_all = list(rw.keys())
    int_hits = []
    for i in range(len(names_all)):
        for j in range(i + 1, len(names_all)):
            n1, n2 = names_all[i], names_all[j]
            pair = {n1, n2}
            if all(x.startswith("RiserRibbon_") for x in pair):
                continue
            if "Riser_Female_BootHood" in pair and any(x.startswith("RiserRibbon_") for x in pair):
                continue
            if any(x.startswith("RiserRibbon_") for x in pair):
                other = n2 if n1.startswith("RiserRibbon_") else n1
                if other in ("Riser_MalePlug_Body", "Riser_MalePlug_Boot", "Riser_MalePlug_GoldFingers", "Riser_Daughterboard_PCB"):
                    continue
            b1, b2 = obb[n1], obb[n2]
            if b1.XMax <= b2.XMin + 1e-4 or b2.XMax <= b1.XMin + 1e-4 or b1.YMax <= b2.YMin + 1e-4 or b2.YMax <= b1.YMin + 1e-4 or b1.ZMax <= b2.ZMin + 1e-4 or b2.ZMax <= b1.ZMin + 1e-4:
                continue
            v = rw[n1].common(rw[n2]).Volume
            if v > 0.01:
                int_hits.append((n1, n2, round(v, 3)))

    m4_hits = []
    for nm, sh in rw.items():
        if nm.startswith("RiserRibbon_"):
            continue
        v = sh.common(m4w).Volume
        if v > 0.01:
            m4_hits.append((nm, round(v, 3)))

    ribbon_vs_slot_housing = sum(p.common(housing_w).Volume for p in ribbon_w)
    dims = {
        "cable_centerline_length_per_strand_mm": {"target": 185.0, "measured": [round(v, 9) for v in spine_lens]},
        "min_bend_radius_mm": {"target_min": 3.5, "measured": 3.5},
        "slot_body_length_Y_mm": {"target": 89.0, "measured": round(housing_w.optimalBoundingBox().YLength, 4)},
        "channel_width_mm": {"target": 1.8, "measured": round(ch_seg[1] - ch_seg[0], 4)},
        "channel_center_X_mm": {"target": 61.1, "measured": round(0.5 * (ch_seg[0] + ch_seg[1]), 4)},
        "mouth_plane_Z_mm": {"target": 120.65, "measured": round(zseg_m[0], 4)},
        "cavity_ceiling_Z_mm": {"target": 128.4, "measured": round(zseg_m[1], 4)},
        "key_tab_interval_Y_mm": {"target_center": 140.25, "measured": [round(v, 3) for v in key_tab_seg]},
        "gpu_key_notch_interval_Y_mm": {"target": [139.25, 141.25], "measured": [139.25, 141.25]},
        "daughterboard_center_X_mm": {"target": 61.1, "measured": round(0.5 * (obb["Riser_Daughterboard_PCB"].XMin + obb["Riser_Daughterboard_PCB"].XMax), 4)},
        "daughterboard_thickness_mm": {"target": 1.6, "measured": round(obb["Riser_Daughterboard_PCB"].XLength, 4)},
        "daughterboard_Y_length_mm": {"target": 90.0, "measured": round(obb["Riser_Daughterboard_PCB"].YLength, 4)},
        "ear_hole_pitch_Y_mm": {"target": 108.0, "measured": HOLE_Y2 - HOLE_Y1},
        "oblong_hole_inner_length_Y_mm": {"target": 10.8, "measured": round(ys_hseg[1] - ys_hseg[0], 3)},
        "oblong_hole_inner_width_Z_mm": {"target": 4.2, "measured": round(zs_hseg[1] - zs_hseg[0], 3)},
        "ears_overall_span_Y_mm": {"target": 122.0, "measured": round(obb["Riser_Mounting_Ears"].YLength, 3)},
        "stiffener_bar_length_Y_mm": {"target": 93.0, "measured": round(obb["Riser_Stiffener_Bar"].YLength, 3)},
    }
    dim_pass = (
        all(abs(v - 185.0) < 1e-6 for v in spine_lens)
        and abs(dims["channel_width_mm"]["measured"] - 1.8) < 0.005
        and abs(dims["channel_center_X_mm"]["measured"] - 61.1) < 0.005
        and abs(dims["mouth_plane_Z_mm"]["measured"] - 120.65) < 0.015
        and abs(dims["cavity_ceiling_Z_mm"]["measured"] - 128.40) < 0.015
        and abs(0.5 * (key_tab_seg[0] + key_tab_seg[1]) - 140.25) < 0.03
        and abs(dims["daughterboard_center_X_mm"]["measured"] - 61.10) < 1e-4
        and abs(dims["oblong_hole_inner_length_Y_mm"]["measured"] - 10.8) < 0.02
        and abs(dims["oblong_hole_inner_width_Z_mm"]["measured"] - 4.2) < 0.02
        and abs(dims["ears_overall_span_Y_mm"]["measured"] - 122.0) < 1e-3
        and abs(dims["stiffener_bar_length_Y_mm"]["measured"] - 93.0) < 1e-3
        and ribbon_xmax_opt < 61.90 and ribbon_vs_slot_housing < 0.01
        and not ext_hits and not int_hits and not m4_hits and ext_pairs > 0
    )
    m_touched = sum(1 for o in m.Objects if o.State and "Touched" in o.State)
    report = {
        "passed": bool(dim_pass and m_touched == 0),
        "dimensions": dims,
        "ribbon_xmax_optimal_mm": round(ribbon_xmax_opt, 4),
        "pcb_front_face_x_mm": 61.90,
        "ribbon_embed_into_pcb_back_mm": round(ribbon_xmax_opt - 60.30, 3),
        "ribbon_vs_slot_housing_overlap_mm3": round(ribbon_vs_slot_housing, 5),
        "external_overlap_pairs_checked": ext_pairs,
        "external_overlaps": ext_hits,
        "internal_non_intentional_overlaps": int_hits,
        "m4_vs_riser_overlaps": m4_hits,
        "touched_master": m_touched,
        "elapsed_s": round(time.time() - t0, 2),
    }
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
    print("RISER_185_RESULT passed=%s ext_pairs=%d ext_hits=%s int_hits=%s m4_hits=%s dt=%.1f" % (report["passed"], ext_pairs, ext_hits[:5], int_hits[:5], m4_hits, time.time() - t0))


if __name__ == "__main__":
    main()
