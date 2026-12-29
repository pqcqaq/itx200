# -*- coding: utf-8 -*-
"""GPU PCIe bracket retainer solid block on the OUTER rear panel face (AC_DC_Full_Hight_GPU).

Function:
1) Block back face Y=200.0 sits flat on rear panel outer face. Two M3x8 countersunk screws go
   from INSIDE rear panel (inner pocket floor Y=197.05, Ø6.90/Ø3.50 countersink) outward (+Y)
   through rear panel into 2x M3x5.7 heat-set inserts inside block.
2) GPU IO_BracketPlate bottom foot (Z 22.6..23.7, Y 199.9..210.4) rests on block top face Z=22.60.
   Block top center (X=74.70, Y=204.70) aligns with bracket foot slot (X 71.4..78.0, Y 202.4..207.0).
   One M3x6 button/socket-head screw goes top-down through slot into a vertical M3x5.7 heat-set
   insert at block center.

Coordinates (world mm, link Placement = identity):
  Block box: X 57.50..96.30 (W 38.8, covers PCIe bracket foot width X 59.5..95.8), Y 200.00..209.40 (D 9.4), Z 10.00..22.60 (H 12.6).
  3x heat-set insert pockets: Ø4.20, blind depth 6.30 mm (for M3x5.7 inserts).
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

OUT_FCSTD = os.path.join(BASE, "cad", "components", "GPU_PCIe_Retainer_Block.FCStd")
MASTER_FCSTD = os.path.join(BASE, "cad", "final", "AC_DC_Full_Hight_GPU.FCStd")
VALIDATION_JSON = os.path.join(BASE, "references", "normal_assembly", "gpu_retainer_block_validation.json")

PARAMS = {
    "box_x0": 57.50, "box_x1": 96.30,
    "box_y0": 200.00, "box_y1": 209.40,
    "box_z0": 10.00, "box_z1": 22.60,
    "insert_bore_r": 2.10,          # Ø4.20 pilot for M3x5.7 heat-set insert
    "bore_depth": 6.30,             # 6.30 = 5.7 insert + 0.6 tolerance
    "y_bores_xz": [(63.30, 16.40), (90.50, 16.40)],   # symmetric on block X center 76.90 (5.80 mm inset from each end)
    "z_bore_xy": (74.70, 204.70),                     # along -Z from Z=22.60 top face (bracket slot center)
}


def _save(doc):
    import sys
    sdir = os.path.dirname(os.path.abspath(__file__))
    if sdir not in sys.path:
        sys.path.insert(0, sdir)
    import assembly_visibility as av
    av.save_preserving_view(doc)


def build_block_shape(p):
    w = Part.makeBox(p["box_x1"] - p["box_x0"], p["box_y1"] - p["box_y0"], p["box_z1"] - p["box_z0"], V(p["box_x0"], p["box_y0"], p["box_z0"]))
    br, bd = p["insert_bore_r"], p["bore_depth"]
    for (hx, hz) in p["y_bores_xz"]:
        # cut from slightly behind mouth Y=200.0 to blind end Y=200.0 + bd -> in-solid depth exactly bd
        w = w.cut(Part.makeCylinder(br, bd + 0.2, V(hx, p["box_y0"] - 0.2, hz), V(0, 1, 0)))
    bx, by = p["z_bore_xy"]
    # cut from top Z=box_z1 downward bd -> blind bottom at box_z1 - bd
    w = w.cut(Part.makeCylinder(br, bd + 0.2, V(bx, by, p["box_z1"] - bd), V(0, 0, 1)))
    w = w.removeSplitter()
    sols = [s for s in w.Solids if s.Volume > 1e-3]
    assert len(sols) == 1 and sols[0].isValid(), ("block solids", len(sols))
    return sols[0]


def main():
    t0 = time.time()
    p = PARAMS
    shp = build_block_shape(p)

    rd = None
    if os.path.exists(OUT_FCSTD):
        for d in App.listDocuments().values():
            if os.path.normcase(getattr(d, "FileName", "") or "") == os.path.normcase(OUT_FCSTD):
                rd = d
                break
        if rd is None:
            rd = App.openDocument(OUT_FCSTD)
    else:
        rd = App.newDocument("GPU_PCIe_Retainer_Block")

    root = rd.getObject("ComponentRoot")
    if root is None:
        root = rd.addObject("App::Part", "ComponentRoot")
        root.Label = "显卡 PCIe 挡板固定实心块（PET-CF 实心打印件）"
    body = rd.getObject("Retainer_Block_Body")
    if body is None:
        body = rd.addObject("Part::Feature", "Retainer_Block_Body")
        root.addObject(body)
    body.Placement = App.Placement()
    body.Shape = shp
    body.Placement = App.Placement()
    body.Label = "Retainer_Block_Body（38.8×9.4×12.6 覆盖PCIe宽度 · 3×Ø4.2深6.3热熔螺母盲孔）"
    col = (0.447, 0.475, 0.502)
    if body.ViewObject is not None:
        body.ViewObject.ShapeColor = col
        body.ViewObject.Visibility = True
    if not hasattr(root, "ComponentKey"):
        root.addProperty("App::PropertyString", "ComponentKey")
    root.ComponentKey = "GPU_PCIe_Retainer_Block"
    root.Placement = App.Placement()
    rd.recompute()
    if os.path.normcase(getattr(rd, "FileName", "") or "") == os.path.normcase(OUT_FCSTD):
        _save(rd)
    else:
        rd.saveAs(OUT_FCSTD)
        _save(rd)

    if os.path.dirname(os.path.abspath(__file__)) not in sys.path:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import assembly_visibility as av
    m = App.getDocument("AC_DC_Full_Hight_GPU") if "AC_DC_Full_Hight_GPU" in App.listDocuments() else App.openDocument(MASTER_FCSTD)
    entry_vis = av.capture_visibility(m)
    is_new_link = m.getObject("GPU_PCIe_Retainer_Block") is None
    lnk = m.getObject("GPU_PCIe_Retainer_Block")
    if lnk is None:
        lnk = m.addObject("App::Link", "GPU_PCIe_Retainer_Block")
    lnk.LinkedObject = root
    lnk.LinkPlacement = App.Placement()
    lnk.Placement = App.Placement()
    lnk.Label = "显卡 PCIe 挡板固定实心块（后板外侧 · M3×8 内沉头固定 + M3×6 顶丝固定挡板）"
    if is_new_link:
        entry_vis[lnk.Name] = True
    ma = m.getObject("MasterAssembly")
    if ma is not None and lnk not in ma.Group:
        ma.addObject(lnk)
    av.apply_visibility(m, entry_vis)
    m.recompute()
    _save(m)

    # Overlap check of block vs all non-variant links (world coords via lnk.Shape)
    skip = {"GPU_PCIe_Retainer_Block", "Case_Panel_Left_AllHex", "Case_Panel_Right_AllHex", "Case_Panel_Top_AllHex", "Case_Panel_Top_FullHex", "Case_Fans_Noctua_8015_Alt", "CPU_Cooler_IS53XT_Fan"}
    bsh = lnk.Shape
    wb = bsh.BoundBox
    hits = []
    for lk in m.Objects:
        if lk.TypeId != "App::Link" or not lk.LinkedObject or lk.LinkedObject.Document is None or lk.Name in skip:
            continue
        lsh = lk.Shape
        if lsh.isNull():
            continue
        for s in lsh.Solids:
            b = s.BoundBox
            if b.XMax < wb.XMin or b.XMin > wb.XMax or b.YMax < wb.YMin or b.YMin > wb.YMax or b.ZMax < wb.ZMin or b.ZMin > wb.ZMax:
                continue
            cv = s.common(bsh).Volume
            if cv > 0.01:
                hits.append((lk.Name, round(cv, 4)))

    # Line probes in world coords (local shape coords == world coords)
    def z_iv(wx, wy):
        sec = shp.common(Part.makeLine(V(wx, wy, 0.0), V(wx, wy, 30.0)))
        return sorted([[round(min(v.Point.z for v in e.Vertexes), 2), round(max(v.Point.z for v in e.Vertexes), 2)] for e in sec.Edges])

    def y_iv(wx, wz):
        sec = shp.common(Part.makeLine(V(wx, 198.0, wz), V(wx, 212.0, wz)))
        return sorted([[round(min(v.Point.y for v in e.Vertexes), 2), round(max(v.Point.y for v in e.Vertexes), 2)] for e in sec.Edges])

    probes = {
        "vertical_insert_axis_Z": z_iv(*p["z_bore_xy"]),
        "left_insert_axis_Y": y_iv(*p["y_bores_xz"][0]),
        "right_insert_axis_Y": y_iv(*p["y_bores_xz"][1]),
    }
    probes_ok = (
        probes["vertical_insert_axis_Z"] == [[p["box_z0"], round(p["box_z1"] - p["bore_depth"], 2)]]
        and probes["left_insert_axis_Y"] == [[round(p["box_y0"] + p["bore_depth"], 2), p["box_y1"]]]
        and probes["right_insert_axis_Y"] == [[round(p["box_y0"] + p["bore_depth"], 2), p["box_y1"]]]
    )

    # Check coaxial alignment with rear panel holes (ray along +Y through rear panel + block -> void 197.05..206.3)
    rsh = m.getObject("Case_Panel_Rear").Shape
    align_ok = True
    for (hx, hz) in p["y_bores_xz"]:
        sec = rsh.common(Part.makeLine(V(hx, 197.05, hz), V(hx, 206.30, hz)))
        if sec.Edges:
            align_ok = False

    passed = bool(shp.isValid() and len(shp.Solids) == 1 and not hits and probes_ok and align_ok)
    rep = {
        "passed": passed,
        "params": PARAMS,
        "block_volume_mm3": round(shp.Volume, 1),
        "block_bbox_world": [round(v, 2) for v in (wb.XMin, wb.XMax, wb.YMin, wb.YMax, wb.ZMin, wb.ZMax)],
        "overlaps": hits,
        "probes": probes,
        "rear_panel_coaxial_void": align_ok,
        "recommended_hardware": {
            "heat_set_inserts": "3 x M3x5.7 (Ø4.2 bore depth 6.3): 2 along +Y from Y=200 face, 1 vertical from top Z=22.6 face",
            "panel_screws": "2 x M3x8 ISO 10642 countersunk, driven from rear panel inner side (Y=197.05) outward into block",
            "bracket_screw": "1 x M3x6 button/socket head screw top-down through bracket foot slot (X 71.4..78.0, Y 202.4..207.0) into block center insert",
        },
        "elapsed_s": round(time.time() - t0, 2),
    }
    os.makedirs(os.path.dirname(VALIDATION_JSON), exist_ok=True)
    with open(VALIDATION_JSON, "w", encoding="utf-8") as f:
        json.dump(rep, f, indent=2, ensure_ascii=False)
    print("GPU_RETAINER_BLOCK_RESULT", json.dumps(rep, ensure_ascii=True), flush=True)


if __name__ == "__main__":
    main()
