# -*- coding: utf-8 -*-
"""Rebuild Case_Panel_Front as two clean framed rectangular honeycomb windows.

Design (local root coords, plate Z in [0,3], bosses above Z=3):
- Exact ruled-loft base plate between original Z=0 and Z=3 outer perimeters (keeps sloped sides).
- All 22 bosses/ears above Z=3 (with their R2.1 insert bores and ear screw holes/cones) untouched.
- Functional openings preserved: power button dia12.2 + dia14.2x0.6 counterbore, 2 USB-A openings.
- Old 3 diagonal grooves removed (they crossed the new windows).
- Two left/right-aligned rectangular windows share left X=19 and right X=146:
  W1 Y in [-38.5,-14.5], W2 Y in [-85.5,-53.0] -> clean crossbar with existing bosses in between,
  and standing-front twin vertical grilles above the button/USB column.
- Uniform dense hex lattice (one common lattice origin for both windows) clipped cleanly to the
  straight window rectangles (pieces < MIN_PIECE_AREA mm^2 dropped), cut only in plate Z in [0,3].
- Thin recessed rectangular border groove around each window outside a 1.2 mm solid rim.
"""
import json
import math
from collections import Counter
from pathlib import Path

import FreeCAD as App
import Part

ROOT = Path(__file__).resolve().parents[3]
FRONT_FCSTD = ROOT / "cad/components/verified_parts/Case_Panel_Front.FCStd"
MASTER_PATH = ROOT / "cad/final/ITX200_MASTER_ASSEMBLY.FCStd"
REPORT_PATH = ROOT / "references/normal_assembly/rebuild_front_panel_clean_report.json"
SOURCE_BREP = ROOT / "references/cad_snapshots/Case_Panel_Front_original_source.brep"

V = App.Vector
WINDOWS = [
    (19.0, -38.5, 146.0, -14.5),   # (xmin, ymin, xmax, ymax)
    (19.0, -85.5, 146.0, -53.0),
]
HEX_S = 3.3
LATTICE_W_WEB = 1.2
MIN_PIECE_AREA = 2.5
GROOVE_OFFSET = 1.2
GROOVE_WIDTH = 0.9
GROOVE_DEPTH = 0.45
LABEL_ROOT = "机箱前面板（双蜂窝进风窗 / 前置 USB / 电源按键）"


def rect_wire_face(box, z=0.0):
    x0, y0, x1, y1 = box
    pts = [V(x0, y0, z), V(x1, y0, z), V(x1, y1, z), V(x0, y1, z), V(x0, y0, z)]
    return Part.Face(Part.makePolygon(pts))


def hex_face(cx, cy, s, z=0.0):
    pts = [V(cx + s * math.cos(math.radians(60 * i)), cy + s * math.sin(math.radians(60 * i)), z) for i in range(6)]
    return Part.Face(Part.makePolygon(pts + [pts[0]]))


def build_clean_front(sh):
    planes = [f for f in sh.Faces if abs(f.normalAt(0, 0).z) > 0.999 and f.BoundBox.ZLength < 1e-3]
    outer_face = next(f for f in planes if abs(f.BoundBox.ZMin) < 1e-3 and f.Area > 5000)
    inner_face = next(f for f in planes if abs(f.BoundBox.ZMin - 3.0) < 1e-3 and f.Area > 5000)
    w0 = outer_face.OuterWire.copy()
    w3 = inner_face.OuterWire.copy()
    w0.translate(V(0, 0, -w0.BoundBox.ZMin))
    w3.translate(V(0, 0, 3.0 - w3.BoundBox.ZMin))
    base_slab = Part.makeLoft([w0, w3], True, True)
    if not base_slab.isValid() or len(base_slab.Solids) != 1:
        raise RuntimeError("Base loft slab is not one valid solid")

    # Functional through-openings from mid-plate Z=1.5 slice (3 non-hex openings)
    sec = sh.slice(V(0, 0, 1), 1.5)
    fm = Part.makeFace(sec, "Part::FaceMakerBullseye")
    plate_sec = max(fm.Faces if fm.ShapeType == "Compound" else [fm], key=lambda f: f.Area)
    cut_plate_cutters = []
    n_open = 0
    for w in plate_sec.Wires:
        is_hex = (
            len(w.Edges) == 6
            and all(type(e.Curve).__name__ == "Line" for e in w.Edges)
            and 4 < w.BoundBox.XLength < 20 and 4 < w.BoundBox.YLength < 20
        )
        is_outer = w.BoundBox.XLength > 150 and w.BoundBox.YLength > 80
        if not is_hex and not is_outer:
            n_open += 1
            fc = Part.Face(w)
            fc.translate(V(0, 0, -0.5 - w.BoundBox.ZMin))
            cut_plate_cutters.append(fc.extrude(V(0, 0, 4.0)))

    # Power button counterbore ring only (zf=0.6); skip the 3 old diagonal grooves (zf=0.75)
    n_counterbore = 0
    for gf in planes:
        zf = gf.BoundBox.ZMin
        if 0.05 < zf < 0.65 and gf.Area < 500:
            n_counterbore += 1
            gcut = gf.copy()
            gcut.translate(V(0, 0, -0.2 - zf))
            cut_plate_cutters.append(gcut.extrude(V(0, 0, zf + 0.2)))
    if n_open != 3 or n_counterbore != 1:
        raise RuntimeError(f"Expected 3 functional openings + 1 counterbore, got {n_open} / {n_counterbore}")

    # Boss footprints isolation check: windows must keep >=3.0 mm from every boss footprint
    bosses_above = sh.common(Part.makeBox(300, 300, 20, V(-50, -150, 3.0)))
    bw = bosses_above.slice(V(0, 0, 1), 3.2)
    bfm = Part.makeFace(bw, "Part::FaceMakerBullseye")
    boss_faces = bfm.Faces if bfm.ShapeType == "Compound" else [bfm]
    min_win_to_boss = 1e9
    for wrect in WINDOWS:
        wf = rect_wire_face(wrect, 3.0)
        for bf in boss_faces:
            bff = bf.copy()
            min_win_to_boss = min(min_win_to_boss, wf.distToShape(bff)[0])
    if min_win_to_boss < 3.0:
        raise RuntimeError(f"Window too close to boss footprint: {min_win_to_boss:.3f} mm")

    # Rectangular border grooves on outer face
    for wrect in WINDOWS:
        x0, y0, x1, y1 = wrect
        r_out = (x0 - GROOVE_OFFSET - GROOVE_WIDTH, y0 - GROOVE_OFFSET - GROOVE_WIDTH,
                 x1 + GROOVE_OFFSET + GROOVE_WIDTH, y1 + GROOVE_OFFSET + GROOVE_WIDTH)
        r_in = (x0 - GROOVE_OFFSET, y0 - GROOVE_OFFSET, x1 + GROOVE_OFFSET, y1 + GROOVE_OFFSET)
        ring = rect_wire_face(r_out, -0.2).extrude(V(0, 0, GROOVE_DEPTH + 0.2)).cut(
            rect_wire_face(r_in, -0.3).extrude(V(0, 0, GROOVE_DEPTH + 0.4))
        )
        cut_plate_cutters.append(ring)

    # Common lattice origin so rows/columns align across both windows
    s = HEX_S
    h_touch = math.sqrt(3.0) * s
    k = 1.0 + LATTICE_W_WEB / h_touch
    dx = k * 1.5 * s
    dy = k * h_touch
    st = dy / 2.0
    x_origin = 100.0
    y_origin = -50.25

    clipped_hex_prisms = []
    for wrect in WINDOWS:
        wf_clip = rect_wire_face(wrect, 0.0)
        for i in range(-30, 31):
            cx = x_origin + i * dx
            if cx < wrect[0] - s or cx > wrect[2] + s:
                continue
            for j in range(-30, 31):
                cy = y_origin + (i % 2) * st + j * dy
                if cy < wrect[1] - h_touch or cy > wrect[3] + h_touch:
                    continue
                hf = hex_face(cx, cy, s, 0.0)
                inter = hf.common(wf_clip)
                if inter.isNull():
                    continue
                fs = inter.Faces if hasattr(inter, "Faces") and inter.Faces else []
                for cf in fs:
                    if cf.Area < MIN_PIECE_AREA:
                        continue
                    c = cf.copy()
                    c.translate(V(0, 0, -0.2 - c.BoundBox.ZMin))
                    clipped_hex_prisms.append(c.extrude(V(0, 0, 3.4)))

    n_hex = len(clipped_hex_prisms)
    if not (120 <= n_hex <= 400):
        raise RuntimeError(f"Unexpected honeycomb piece count: {n_hex}")

    plate_cut = base_slab.cut(Part.makeCompound(cut_plate_cutters + clipped_hex_prisms)).removeSplitter()
    if not plate_cut.isValid() or len(plate_cut.Solids) != 1:
        raise RuntimeError("Cut plate is not one valid solid")

    new_front = plate_cut.fuse(bosses_above).removeSplitter()
    if not new_front.isValid() or len(new_front.Solids) != 1:
        raise RuntimeError("Final front panel is not one valid solid")
    return new_front, n_hex, len(boss_faces), min_win_to_boss


def main():
    master = App.openDocument(str(MASTER_PATH))
    master.recompute()
    lk_m = master.getObject("Case_Panel_Front")

    orig_world = Part.Shape()
    orig_world.read(str(SOURCE_BREP))
    orig_root = orig_world.copy()
    orig_root.transformShape(lk_m.LinkPlacement.inverse().toMatrix(), True)

    new_sh, n_hex, n_boss, min_win_boss = build_clean_front(orig_root)

    def bore_axes(s):
        keys = set()
        for f in s.Faces:
            if type(f.Surface).__name__ == "Cylinder":
                r = round(f.Surface.Radius, 3)
                if r in (2.1, 1.75, 6.1, 7.1):
                    c = f.Surface.Center
                    keys.add((round(c.x, 2), round(c.y, 2), r))
        return keys
    b_old, b_new = bore_axes(orig_root), bore_axes(new_sh)
    if not b_old.issubset(b_new):
        raise RuntimeError(f"Critical bore axes missing: {sorted(b_old - b_new)}")
    cr_new = Counter(k[2] for k in b_new)

    new_world = new_sh.copy()
    new_world.transformShape(lk_m.LinkPlacement.toMatrix(), True)
    obb = orig_world.BoundBox
    nwb = new_world.BoundBox
    bb_err = max(abs(a - b) for a, b in [
        (nwb.XMin, obb.XMin), (nwb.XMax, obb.XMax),
        (nwb.YMin, obb.YMin), (nwb.YMax, obb.YMax),
        (nwb.ZMin, obb.ZMin), (nwb.ZMax, obb.ZMax),
    ])
    if bb_err > 0.2:
        raise RuntimeError(f"World bounding box changed by {bb_err} mm")

    overlaps = []
    for other in master.Objects:
        if other.TypeId != "App::Link" or other.Name == lk_m.Name or not hasattr(other, "Shape") or other.Shape.isNull():
            continue
        os_list = [(os.BoundBox, os) for os in other.Shape.Solids]
        for s in new_world.Solids:
            sb = s.BoundBox
            for ob, os in os_list:
                if sb.XMax <= ob.XMin + 1e-5 or ob.XMax <= sb.XMin + 1e-5 or sb.YMax <= ob.YMin + 1e-5 or ob.YMax <= sb.YMin + 1e-5 or sb.ZMax <= ob.ZMin + 1e-5 or ob.ZMax <= sb.ZMin + 1e-5:
                    continue
                v = s.common(os).Volume
                if v > 1e-4:
                    overlaps.append({"other": getattr(other, "ComponentKey", other.Name), "vol_mm3": round(v, 5)})

    passed = (not overlaps) and new_sh.isValid() and len(new_sh.Solids) == 1
    report = {
        "passed": passed,
        "design": "twin framed rectangular honeycomb windows, aligned common lattice",
        "windows_local_rect_mm": WINDOWS,
        "hex_radius_mm": HEX_S,
        "lattice_web_mm": LATTICE_W_WEB,
        "min_clipped_piece_area_mm2": MIN_PIECE_AREA,
        "honeycomb_piece_count": n_hex,
        "border_groove_mm": [GROOVE_WIDTH, GROOVE_DEPTH],
        "bosses_preserved": n_boss,
        "min_window_to_boss_distance_mm": round(min_win_boss, 3),
        "critical_bore_axis_counts": {str(k): v for k, v in sorted(cr_new.items())},
        "world_bb_max_diff_mm": round(bb_err, 4),
        "panel_volume_mm3": round(new_sh.Volume, 3),
        "panel_solids": len(new_sh.Solids),
        "panel_valid": new_sh.isValid(),
        "cross_link_overlaps_gt_1e-4_mm3": overlaps,
        "front_file": str(FRONT_FCSTD),
    }
    if not passed:
        REPORT_PATH.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        raise RuntimeError(f"Front rebuild failed checks (no files saved): overlaps={overlaps[:5]}")

    doc = App.getDocument("Case_Panel_Front")
    if doc is not None:
        App.closeDocument(doc.Name)
    doc = App.openDocument(str(FRONT_FCSTD))
    body = [o for o in doc.getObject("ComponentRoot").Group if o.TypeId == "Part::Feature"][0]
    body.Shape = new_sh
    body.Placement = App.Placement()
    body.Label = "机箱前面板"
    doc.getObject("ComponentRoot").Label = LABEL_ROOT
    doc.getObject("ComponentRoot").ComponentKey = "Case_Panel_Front"
    doc.Label = "Case_Panel_Front"
    doc.recompute()
    assert abs(body.Shape.Volume - new_sh.Volume) < 1e-2
    doc.save()

    lk_m.setLink(doc.getObject("ComponentRoot"))
    lk_m.Label = LABEL_ROOT
    master.recompute()
    for o in master.Objects:
        if o.TypeId == "App::Link" and o.ViewObject is not None:
            vis = (o.Name != "PSU_Power_Cables")
            o.Visibility = vis
            o.ViewObject.Visibility = vis
    master.save()

    REPORT_PATH.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print("FRONT_REBUILD_REPORT " + json.dumps(report, ensure_ascii=False))


main()
