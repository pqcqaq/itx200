# -*- coding: utf-8 -*-
"""Print-optimized middle PSU mounting plate + 4 spacer sleeves (AC_DC_Full_Hight_GPU).

3D-print friendly layout (flat -X face directly on print bed, ZERO support needed):
  Plate slab: world X 66.80..69.20 (2.4 mm thick). Its flat -X face at X=66.8 lies on print bed.
  ALL 8 bosses are on ONE side (+X, toward PSU) and all have EQUAL height (tips coplanar at X=73.4):
    boss height = 4.2 mm, boss OD = 8.0 mm -> total print height from bed = 73.4 - 66.8 = 6.6 mm.
    Every bore is vertical on the print bed -> round holes, no internal overhangs or long bridging.
    (Plate min X = 66.8 > PCIe riser max X = 66.21, so plate never touches PCIe riser.)

  1) 4 midplate-fixing bosses (+X side at ear positions) have Ø2.50 through pilot bores through boss+slab.
     Midplate countersunk screws (M3x20 from midplate outer face X=50.0) pass through midplate, a separate
     compression spacer sleeve (ID 3.5, OD 8.0, length 11.8 mm, X 55.0..66.8), and thread into boss/plate
     Ø2.5 pilot. 4 identical spacer sleeves are separate links of ONE component (print 4 copies standing on bed).
  2) 4 PSU bosses aligned with LOF350 PCB holes have Ø2.50 blind pilot bores 4.8 mm deep (mouth up on bed),
     M3x6 self-tap/tap screws through PSU PCB.
"""

import json
import os
import sys
import time
import FreeCAD as App
import Part

V = App.Vector
BASE = os.path.abspath(os.path.join(os.path.dirname(__file__), "..")) if "__file__" in globals() else r"D:/Develop/Projects/computer cases/ITX200_AORUS_PROJECT"
if not os.path.isdir(os.path.join(BASE, "cad")):
    BASE = r"D:/Develop/Projects/computer cases/ITX200_AORUS_PROJECT"

OUT_FCSTD = os.path.join(BASE, "cad", "components", "PSU_Mid_Mount_Plate.FCStd")
SPACER_FCSTD = os.path.join(BASE, "cad", "components", "PSU_Mid_Spacer_11p8.FCStd")
MASTER_FCSTD = os.path.join(BASE, "cad", "final", "AC_DC_Full_Hight_GPU.FCStd")
VALIDATION_JSON = os.path.join(BASE, "references", "normal_assembly", "psu_mid_mount_plate_validation.json")

PARAMS = {
    "slab_x0": 66.80, "slab_x1": 69.20,      # plate flat back at X=66.8 (bed face), slab thickness 2.4 mm
    "boss_tip_x": 73.40,                     # common boss tip plane = PSU PCB back face -> all 8 bosses height 4.2 mm
    "main_slab_yz": (30.0, 162.0, 120.0, 194.5),  # (y0, y1, z0, z1) main body
    "front_inner_yz": [(22.50, 172.50), (22.50, 150.00)],
    "rear_inner_yz": [(165.60, 162.00), (165.60, 150.00)],
    "psu_holes_yz": [(38.7, 124.5), (154.3, 124.5), (38.7, 189.3), (154.3, 189.3)],
    "boss_r": 4.0,                           # OD 8.0 for all 8 bosses and spacers
    "pilot_r": 1.25,                         # Ø2.50 M3 tap / self-tap pilot
    "psu_bore_depth": 4.8,                   # PSU boss blind pilot depth from tip X=73.4 -> bottom X=68.6 (1.8 mm floor to X=66.8)
    # midplate countersunk holes (idempotent CSG cut on midplate bodies)
    "midplate_screw_inner_x": 55.0,
    "midplate_screw_outer_x": 50.0,
    "midplate_csk_r": 3.45,                  # Ø6.90 countersink mouth at X=50.0
    "midplate_thru_r": 1.75,                 # Ø3.50 through hole
    # spacer sleeve (separate component, modeled along +Z from Z=0 for direct bed printing)
    "spacer_od_r": 4.0,                      # OD 8.0
    "spacer_id_r": 1.75,                     # ID Ø3.50 matching screw clearance
}


def _save(doc):
    sdir = os.path.dirname(os.path.abspath(__file__))
    if sdir not in sys.path:
        sys.path.insert(0, sdir)
    import assembly_visibility as av
    av.save_preserving_view(doc)


def _new_or_open_doc(doc_name, path):
    if os.path.exists(path):
        for d in App.listDocuments().values():
            if os.path.normcase(getattr(d, "FileName", "") or "") == os.path.normcase(path):
                return d
        return App.openDocument(path)
    return App.newDocument(doc_name)


def build_plate_shape(p):
    x0, x1, xt = p["slab_x0"], p["slab_x1"], p["boss_tip_x"]
    br = p["boss_r"]
    my0, my1, mz0, mz1 = p["main_slab_yz"]
    boxes = [(my0, my1, mz0, mz1)]
    # front ear sized dynamically to enclose front bosses with >=0.8 mm margin
    fy_min = min(z[0] for z in p["front_inner_yz"])
    fz_min = min(z[1] for z in p["front_inner_yz"])
    fz_max = max(z[1] for z in p["front_inner_yz"])
    boxes.append((max(17.5, fy_min - br - 0.8), my0 + 0.5, fz_min - br - 1.0, fz_max + br + 1.0))
    # rear ear
    ry_max = max(z[0] for z in p["rear_inner_yz"])
    rz_min = min(z[1] for z in p["rear_inner_yz"])
    rz_max = max(z[1] for z in p["rear_inner_yz"])
    boxes.append((my1 - 0.5, ry_max + br + 0.8, rz_min - br - 1.0, rz_max + br + 1.0))

    w = None
    for (ay0, ay1, az0, az1) in boxes:
        b = Part.makeBox(x1 - x0, ay1 - ay0, az1 - az0, V(x0, ay0, az0))
        w = b if w is None else w.fuse(b)

    # All 8 bosses on +X side, all ending at common tip plane X=xt (uniform height xt - x1 = 4.2 mm)
    boss_h = xt - (x1 - 0.8)
    for (yc, zc) in (p["front_inner_yz"] + p["rear_inner_yz"] + p["psu_holes_yz"]):
        w = w.fuse(Part.makeCylinder(br, boss_h, V(x1 - 0.8, yc, zc), V(1, 0, 0)))

    # 4 midplate-fixing positions: Ø2.50 through pilot bore (boss + slab, open at bottom face X=x0 and top tip X=xt)
    inner_len = xt - (x0 - 0.2)
    for (yc, zc) in (p["front_inner_yz"] + p["rear_inner_yz"]):
        w = w.cut(Part.makeCylinder(p["pilot_r"], inner_len, V(x0 - 0.2, yc, zc), V(1, 0, 0)))

    # 4 PSU positions: Ø2.50 blind pilot from tip X=xt downward depth 4.8 mm -> bottom X=68.6
    pr = p["pilot_r"]
    bot = xt - p["psu_bore_depth"]
    for (yc, zc) in p["psu_holes_yz"]:
        w = w.cut(Part.makeCylinder(pr, xt + 0.2 - bot, V(bot, yc, zc), V(1, 0, 0)))

    w = w.removeSplitter()
    sols = [s for s in w.Solids if s.Volume > 1e-3]
    assert len(sols) == 1 and sols[0].isValid(), ("plate solids", len(sols))
    return sols[0]


def build_spacer_shape(p):
    length = p["slab_x0"] - p["midplate_screw_inner_x"]  # 66.8 - 55.0 = 11.8 mm
    outer = Part.makeCylinder(p["spacer_od_r"], length, V(0, 0, 0), V(0, 0, 1))
    inner = Part.makeCylinder(p["spacer_id_r"], length + 0.4, V(0, 0, -0.2), V(0, 0, 1))
    s = outer.cut(inner).removeSplitter()
    assert s.isValid() and len(s.Solids) == 1
    return s


def cut_midplate_csk_in_local(body_local_shape, lpl, centers_yz, p):
    inv = lpl.inverse()
    work = body_local_shape.copy()
    dir_l = inv.Rotation.multVec(V(1, 0, 0))
    for (yc, zc) in centers_yz:
        a = inv.multVec(V(49.0, yc, zc))
        b = inv.multVec(V(56.0, yc, zc))
        dv = b - a
        work = work.cut(Part.makeCylinder(p["midplate_thru_r"], dv.Length, a, dv))
        cx0 = p["midplate_screw_outer_x"] - 0.05
        c0 = inv.multVec(V(cx0, yc, zc))
        work = work.cut(Part.makeCone(p["midplate_csk_r"] + 0.05, p["midplate_thru_r"], 1.75, c0, dir_l))
    work = work.removeSplitter()
    sols = [s for s in work.Solids if s.Volume > 1e-3]
    assert len(sols) == 1 and sols[0].isValid(), ("midplate cut solids", len(sols))
    return sols[0]


def line_x_intervals(sh_world, yc, zc, x_start, x_end):
    sec = sh_world.common(Part.makeLine(V(x_start, yc, zc), V(x_end, yc, zc)))
    iv = sorted([[round(min(v.Point.x for v in e.Vertexes), 2), round(max(v.Point.x for v in e.Vertexes), 2)] for e in sec.Edges])
    mg = []
    for a, b in iv:
        if not mg or a > mg[-1][1] + 0.05:
            mg.append([a, b])
        else:
            mg[-1][1] = max(mg[-1][1], b)
    return mg


def main():
    t0 = time.time()
    sdir = os.path.dirname(os.path.abspath(__file__))
    if sdir not in sys.path:
        sys.path.insert(0, sdir)
    import assembly_visibility as av

    p = PARAMS
    m = App.getDocument("AC_DC_Full_Hight_GPU") if "AC_DC_Full_Hight_GPU" in App.listDocuments() else App.openDocument(MASTER_FCSTD)
    entry_vis = av.capture_visibility(m)

    # 1. Plate component
    shp = build_plate_shape(p)
    rd = _new_or_open_doc("PSU_Mid_Mount_Plate", OUT_FCSTD)
    root = rd.getObject("ComponentRoot")
    if root is None:
        root = rd.addObject("App::Part", "ComponentRoot")
        root.Label = "电源中间安装板（单面 8 凸台 · 平板贴床打印）"
    body = rd.getObject("PSU_Mid_Mount_Plate_Body")
    if body is None:
        body = rd.addObject("Part::Feature", "PSU_Mid_Mount_Plate_Body")
        root.addObject(body)
    body.Placement = App.Placement()
    body.Shape = shp
    body.Placement = App.Placement()
    body.Label = "PSU_Mid_Mount_Plate_Body（2.4mm 平板 · 单面 8×Ø8 等高通孔/盲孔凸台）"
    if body.ViewObject is not None:
        body.ViewObject.ShapeColor = (0.35, 0.42, 0.48)
        body.ViewObject.Visibility = True
    if not hasattr(root, "ComponentKey"):
        root.addProperty("App::PropertyString", "ComponentKey")
    root.ComponentKey = "PSU_Mid_Mount_Plate"
    root.Placement = App.Placement()
    rd.recompute()
    if os.path.normcase(getattr(rd, "FileName", "") or "") == os.path.normcase(OUT_FCSTD):
        _save(rd)
    else:
        rd.saveAs(OUT_FCSTD)
        _save(rd)

    # 2. Spacer component (1 solid along local +Z from Z=0 -> ready to print 4 copies on bed)
    sp_shp = build_spacer_shape(p)
    sd = _new_or_open_doc("PSU_Mid_Spacer_11p8", SPACER_FCSTD)
    sroot = sd.getObject("ComponentRoot")
    if sroot is None:
        sroot = sd.addObject("App::Part", "ComponentRoot")
        sroot.Label = "安装板间隔套筒（Ø8×Ø3.5×11.8 · 竖打 4 件）"
    sbody = sd.getObject("Spacer_Body")
    if sbody is None:
        sbody = sd.addObject("Part::Feature", "Spacer_Body")
        sroot.addObject(sbody)
    sbody.Placement = App.Placement()
    sbody.Shape = sp_shp
    sbody.Placement = App.Placement()
    sbody.Label = "Spacer_Body（Ø8.0 / IDØ3.5 / 长 11.8 mm）"
    if sbody.ViewObject is not None:
        sbody.ViewObject.ShapeColor = (0.35, 0.42, 0.48)
        sbody.ViewObject.Visibility = True
    if not hasattr(sroot, "ComponentKey"):
        sroot.addProperty("App::PropertyString", "ComponentKey")
    sroot.ComponentKey = "PSU_Mid_Spacer_11p8"
    sroot.Placement = App.Placement()
    sd.recompute()
    if os.path.normcase(getattr(sd, "FileName", "") or "") == os.path.normcase(SPACER_FCSTD):
        _save(sd)
    else:
        sd.saveAs(SPACER_FCSTD)
        _save(sd)

    # 3. Midplate countersunk holes (idempotent, same hole positions)
    mid_ok = True
    for lname, body_name, centers in (
        ("Case_Midplate_Front", "Case_Midplate_Front_Body", p["front_inner_yz"]),
        ("Case_Midplate_Rear", "Case_Midplate_Rear_Body", p["rear_inner_yz"]),
    ):
        lnk = m.getObject(lname)
        mdoc = lnk.LinkedObject.Document
        mb = mdoc.getObject(body_name)
        lpl = App.Placement(lnk.LinkPlacement)
        new_local = cut_midplate_csk_in_local(mb.Shape, lpl, centers, p)
        mb.Placement = App.Placement()
        mb.Shape = new_local
        mb.Placement = App.Placement()
        mdoc.recompute()
        _save(mdoc)
        sw = new_local.copy()
        sw.Placement = lpl.multiply(sw.Placement)
        for (yc, zc) in centers:
            if line_x_intervals(sw, yc, zc, 49.5, 55.5) != []:
                mid_ok = False

    # 4. Links in master: main plate + 4 spacer instances
    is_new = m.getObject("PSU_Mid_Mount_Plate") is None
    lnk = m.getObject("PSU_Mid_Mount_Plate")
    if lnk is None:
        lnk = m.addObject("App::Link", "PSU_Mid_Mount_Plate")
    lnk.LinkedObject = root
    lnk.LinkPlacement = App.Placement()
    lnk.Placement = App.Placement()
    lnk.Label = "电源中间安装板（单面 8 凸台 · 平板贴床无支撑打印）"
    if is_new:
        entry_vis[lnk.Name] = True
    ma = m.getObject("MasterAssembly")
    if ma is not None and lnk not in ma.Group:
        ma.addObject(lnk)

    rot_z_to_x = App.Rotation(V(0, 0, 1), V(1, 0, 0))
    assert (rot_z_to_x.multVec(V(0, 0, 1)) - V(1, 0, 0)).Length < 1e-6
    spacer_len = round(p["slab_x0"] - p["midplate_screw_inner_x"], 2)
    spacer_specs = [
        ("PSU_Mid_Spacer_F1", p["front_inner_yz"][0]),
        ("PSU_Mid_Spacer_F2", p["front_inner_yz"][1]),
        ("PSU_Mid_Spacer_R1", p["rear_inner_yz"][0]),
        ("PSU_Mid_Spacer_R2", p["rear_inner_yz"][1]),
    ]
    spacer_links = []
    for sname, (yc, zc) in spacer_specs:
        sl = m.getObject(sname)
        new_sl = sl is None
        if sl is None:
            sl = m.addObject("App::Link", sname)
        sl.LinkedObject = sroot
        lp = App.Placement(V(p["midplate_screw_inner_x"], yc, zc), rot_z_to_x)
        sl.LinkPlacement = lp
        sl.Placement = lp
        sl.Label = "安装板间隔套筒（Ø8×Ø3.5×11.8 打印 4 件之一）"
        if new_sl:
            entry_vis[sname] = True
        if ma is not None and sl not in ma.Group:
            ma.addObject(sl)
        spacer_links.append(sl)

    av.apply_visibility(m, entry_vis)
    m.recompute()
    av.apply_visibility(m, entry_vis)
    _save(m)

    # Update visibility snapshot (add new link entries True, keep user values)
    try:
        with open(str(av.SNAPSHOT_JSON), encoding="utf-8") as f:
            snap = json.load(f)
        for sname, _ in spacer_specs:
            snap.setdefault("visibility", {})[sname] = True
        snap["visibility"]["PSU_Mid_Mount_Plate"] = True
        with open(str(av.SNAPSHOT_JSON), "w", encoding="utf-8") as f:
            json.dump(snap, f, indent=2, ensure_ascii=False)
    except Exception as e:
        print("snapshot warning:", e)

    # 5. Fast boolean overlap checks (bbox prefilter; no slow distToShape)
    skip_links = {
        "PSU_Mid_Mount_Plate", "PSU_MORNSUN_LOF450_20B12",
        # Hidden legacy FLEX DC cable harness not used by open-frame LOF350 build (reported separately below)
        "PSU_Power_Cables",
        "Case_Panel_Left", "Case_Panel_Right", "Case_Panel_Top",
        "Case_Panel_Left_AllHex", "Case_Panel_Right_AllHex", "Case_Panel_Top_AllHex",
        "Case_Fans_Noctua_8015", "Case_Fans_Noctua_8015_Alt", "CPU_Cooler_IS53XT_Fan",
    }
    skip_links.update(s for s, _ in spacer_specs)

    def overlap_scan(shapes_list):
        hits = []
        pairs = 0
        for sh in shapes_list:
            if sh.isNull():
                continue
            cb = sh.BoundBox
            for lk in m.Objects:
                if lk.TypeId != "App::Link" or not lk.LinkedObject or lk.LinkedObject.Document is None:
                    continue
                if lk.Name in skip_links:
                    continue
                # skip the 4 spacer links themselves when scanning spacers? they are added to skip_links above; check plate vs spacers separately below
                lsh = lk.Shape
                if lsh.isNull():
                    continue
                for s in lsh.Solids:
                    b = s.BoundBox
                    if b.XMax < cb.XMin or b.XMin > cb.XMax or b.YMax < cb.YMin or b.YMin > cb.YMax or b.ZMax < cb.ZMin or b.ZMin > cb.ZMax:
                        continue
                    pairs += 1
                    cv = s.common(sh).Volume
                    if cv > 0.01:
                        hits.append((lk.Name, round(cv, 4)))
        return pairs, hits

    pairs_p, hits_p = overlap_scan([bsh for bsh in [lnk.Shape]])
    # Also check plate does not touch riser or PSU in overlap volume (riser/PSU are in m.Objects so included above)
    spacer_shapes = [sl.Shape for sl in spacer_links]
    sp_pairs, sp_hits = overlap_scan(spacer_shapes)
    # Check plate vs spacers mutual overlap
    plate_vs_spacer_hits = 0.0
    for ssp in spacer_shapes:
        plate_vs_spacer_hits = max(plate_vs_spacer_hits, ssp.common(lnk.Shape).Volume)

    riser_sh = m.getObject("PCIe_Riser_Assembly").Shape
    riser_overlap_plate = round(lnk.Shape.common(riser_sh).Volume, 4)
    riser_overlap_spacers = round(sum(ss.common(riser_sh).Volume for ss in spacer_shapes), 4)
    psu_sh = m.getObject("PSU_MORNSUN_LOF350_20Bxx").Shape
    # per-solid bbox filter for fast active PSU overlap
    psu_ov = 0.0
    pb = lnk.Shape.BoundBox
    for s in psu_sh.Solids:
        b = s.BoundBox
        if b.XMax < pb.XMin or b.XMin > pb.XMax or b.YMax < pb.YMin or b.YMin > pb.YMax or b.ZMax < pb.ZMin or b.ZMin > pb.ZMax:
            continue
        psu_ov = max(psu_ov, s.common(lnk.Shape).Volume)
    psu_overlap_plate = round(psu_ov, 4)
    cab_sh = m.getObject("PSU_Power_Cables").Shape
    legacy_cable_ov = round(lnk.Shape.common(cab_sh).Volume, 3) if not cab_sh.isNull() else 0.0

    # Pocket probes: inner axes through bore -> fully empty X 66.8..73.4 (axis line has no solid)
    p_in_ok = True
    for (yc, zc) in (p["front_inner_yz"] + p["rear_inner_yz"]):
        if line_x_intervals(lnk.Shape, yc, zc, p["slab_x0"] - 0.5, p["boss_tip_x"] + 0.5) != []:
            p_in_ok = False
    for (yc, zc) in p["psu_holes_yz"]:
        bot = round(p["boss_tip_x"] - p["psu_bore_depth"], 2)
        iv = line_x_intervals(lnk.Shape, yc, zc, p["slab_x0"] - 0.5, p["boss_tip_x"] + 0.5)
        if iv != [[p["slab_x0"], bot]]:
            p_in_ok = False

    # Spacer world BB checks: X 55.0..66.8
    sp_bb_ok = all(abs(sl.Shape.BoundBox.XMin - 55.0) < 0.01 and abs(sl.Shape.BoundBox.XMax - p["slab_x0"]) < 0.01 for sl in spacer_links)

    # All 8 boss tip planes coplanar at X=73.4 -> bbox XMax must equal 73.4 and single solid
    passed = bool(
        shp.isValid() and len(shp.Solids) == 1 and abs(shp.BoundBox.XMax - p["boss_tip_x"]) < 1e-3
        and abs(shp.BoundBox.XMin - p["slab_x0"]) < 1e-3
        and not hits_p and not sp_hits and plate_vs_spacer_hits < 0.01
        and mid_ok and p_in_ok and sp_bb_ok
        and riser_overlap_plate == 0.0 and riser_overlap_spacers == 0.0 and psu_overlap_plate < 0.01
    )
    rep = {
        "passed": passed,
        "print_friendly_features": {
            "single_side_bosses": "all 8 bosses on +X face only; flat -X plate face directly on bed",
            "uniform_boss_height_mm": round(p["boss_tip_x"] - p["slab_x1"], 2),
            "total_print_height_mm": round(p["boss_tip_x"] - p["slab_x0"], 2),
            "slab_thickness_mm": round(p["slab_x1"] - p["slab_x0"], 2),
            "supports_needed": False,
            "bore_orientation_on_bed": "vertical (all 8 bosses point up in print Z)",
        },
        "params": PARAMS,
        "plate_volume_mm3": round(shp.Volume, 1),
        "plate_bbox_world": [round(v, 2) for v in (lnk.Shape.BoundBox.XMin, lnk.Shape.BoundBox.XMax, lnk.Shape.BoundBox.YMin, lnk.Shape.BoundBox.YMax, lnk.Shape.BoundBox.ZMin, lnk.Shape.BoundBox.ZMax)],
        "spacer_length_mm": spacer_len,
        "spacer_count_links": 4,
        "plate_overlap_pairs_checked": pairs_p, "plate_overlaps": hits_p,
        "spacer_overlaps": sp_hits, "plate_vs_spacer_overlap": round(plate_vs_spacer_hits, 4),
        "riser_overlap_plate_mm3": riser_overlap_plate,
        "riser_overlap_spacers_mm3": riser_overlap_spacers,
        "psu_lof350_overlap_mm3": psu_overlap_plate,
        "hidden_legacy_dc_cable_overlap_info_mm3": legacy_cable_ov,
        "midplate_holes_ok": mid_ok,
        "pocket_depth_probes_ok": p_in_ok,
        "spacer_world_bbox_ok": sp_bb_ok,
        "recommended_hardware": {
            "midplate_screws": "4 x M3x20 countersunk screws (from midplate outer face X=50.0, into Ø2.5 pilot in plate+boss; spacer OD8/ID3.5 length 11.8 printed x4)",
            "psu_screws": "4 x M3x6 self-tapping or tapped M3 machine screws through PSU PCB into Ø2.5 blind pilots",
        },
        "elapsed_s": round(time.time() - t0, 2),
    }
    with open(VALIDATION_JSON, "w", encoding="utf-8") as f:
        json.dump(rep, f, indent=2, ensure_ascii=False)
    print("PSU_MID_MOUNT_PLATE_RESULT", json.dumps(rep, ensure_ascii=True), flush=True)


if __name__ == "__main__":
    main()
