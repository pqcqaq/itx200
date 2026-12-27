"""Build ATX I/O shield with real thin-sheet shallow Z-step outward flanges, dimples, spring tabs,
and thin (mill pockets on inner face of) Case_Panel_Rear where flanges overlap.

Reference: user's 4 real photos + red cross-section sketch.
- Faceplate: 158.75 x 44.45 mm (world X 5.25..49.7, Z 23.37..182.12), t = 0.7 mm at Y=199.3..200.0,
  outer surface flush at Y=200.0, all 17 port holes preserved from current faceplate.
- Long-edge flanges (Omega outward-brim section, NOT I-beam):
  legs 0.7 mm thick at X 5.25..5.95 (left) and 49.0..49.7 (right) dropping to Y=197.9;
  outward feet 0.7 mm thick at Y 197.9..198.6 extending outward to X=3.10 (left) and X=51.85 (right),
  i.e. 2.15 mm beyond plate edges, total outer width 48.75 mm.
- Dimples on left foot: two groups of 3 at world Z = 29.9/38.2/46.4 and 159.1/167.3/175.6.
- Right edge: continuous bridge + 6 double-dimple spring tabs (width 10 mm along Z, R1.2 outer corners)
  + 5 intermediate narrower single-dimple tabs, leaving open gaps between tabs.
- Rear panel inner face milled pockets:
  left X 2.9..5.25, right X 49.7..52.15, Y from 195.2 up to ceiling 199.0, Z 23.37..182.12,
  leaving 1.0 mm wall thickness (Y 199.0..200.0). Zero interference with shield (incl. dimples to 198.9).
"""
import json
import os
from pathlib import Path

import FreeCAD as App
import Part

ROOT = Path(__file__).resolve().parents[3]
CDIR = ROOT / "cad" / "components"
MASTER = ROOT / "cad" / "final" / "ITX200_MASTER_ASSEMBLY.FCStd"

T = 0.7
Y_TOP = 200.0
Y_PLATE_BOT = Y_TOP - T          # 199.3
Y_FOOT_BOT = 197.9
Y_FOOT_TOP = Y_FOOT_BOT + T      # 198.6
XL_LEG_OUT, XL_LEG_IN = 5.32, 6.02   # left leg local z range [5.32, 6.02] (0.07 mm inside plate edge)
XL_TIP = 3.10
XR_LEG_IN, XR_LEG_OUT = 48.93, 49.63 # right leg local z range [48.93, 49.63]
XR_TIP = 51.85
X_OUTER_Z0, X_OUTER_Z1 = 23.37, 182.12
# Flange run along world Z (slightly inset from ends for corner relief)
FL_Z0, FL_Z1 = 23.57, 181.92


def local_box_from_world(x0, x1, y0, y1, z0, z1, plc):
    wb = Part.makeBox(x1 - x0, y1 - y0, z1 - z0, App.Vector(x0, y0, z0))
    wb.Placement = plc.inverse().multiply(wb.Placement)
    bb = wb.BoundBox
    return Part.makeBox(bb.XLength, bb.YLength, bb.ZLength, App.Vector(bb.XMin, bb.YMin, bb.ZMin))


def get_or_open(name, path):
    if name in App.listDocuments():
        return App.getDocument(name)
    return App.openDocument(str(path))


def main():
    mdoc = get_or_open("ITX200_MASTER_ASSEMBLY", MASTER)
    links = {o.Name: o for o in mdoc.Objects if o.TypeId == "App::Link"}
    p_plc = links["Case_Panel_Rear"].LinkPlacement
    s_plc = links["RearIO_Shield_Ports"].LinkPlacement

    # ---- 1. Build shield faceplate + flanges in local coords of RearIO_Shield_Ports ----
    sdoc = get_or_open("RearIO_Shield_Ports", CDIR / "RearIO_Shield_Ports.FCStd")
    p011 = sdoc.getObject("RearIO_Shield_Ports_P011")
    cur = p011.Shape
    # Extract 17 inner hole wires from outer face at local y=200.0
    outer_face = None
    for f in cur.Faces:
        if f.BoundBox.YLength < 1e-4 and abs(f.BoundBox.YMin - Y_TOP) < 1e-3 and f.Area > 3000:
            outer_face = f
            break
    assert outer_face is not None, "Outer faceplate face not found"
    inner_wires = [w.copy() for w in outer_face.Wires if not w.isSame(outer_face.OuterWire)]
    assert len(inner_wires) == 17, len(inner_wires)

    # Plate outer wire in local coords at local y=200.0:
    # local x from 200 - Zmax to 200 - Zmin = 17.88..176.63; local z from X 5.25..49.7
    lx0, lx1 = 200.0 - X_OUTER_Z1, 200.0 - X_OUTER_Z0  # 17.88, 176.63
    lz0, lz1 = 5.25, 49.7
    p0 = App.Vector(lx0, Y_TOP, lz0)
    p1 = App.Vector(lx1, Y_TOP, lz0)
    p2 = App.Vector(lx1, Y_TOP, lz1)
    p3 = App.Vector(lx0, Y_TOP, lz1)
    outer_wire = Part.makePolygon([p0, p1, p2, p3, p0])
    face_new = Part.makeFace([outer_wire] + inner_wires, "Part::FaceMakerBullseye")
    assert face_new.isValid()
    # Extrude in local -y by 0.7 mm (to y=199.3)
    plate = face_new.extrude(App.Vector(0, -T, 0))
    assert plate.isValid() and len(plate.Solids) == 1

    # Cross-section polygons in local (z, y) plane extruded along local x (length direction).
    # Helper: build polygon in local x = x_start plane with (z, y) points, extrude along local +x by length
    def prism_zy(pts_zy, x_start, x_end):
        vecs = [App.Vector(x_start, y, z) for (z, y) in pts_zy]
        w = Part.makePolygon(vecs + [vecs[0]])
        f = Part.makeFace([w], "Part::FaceMakerBullseye")
        assert f.isValid(), "Profile face invalid"
        pr = f.extrude(App.Vector(x_end - x_start, 0, 0))
        assert pr.isValid(), "Prism invalid"
        return pr

    fx0 = 200.0 - FL_Z1  # local x start
    fx1 = 200.0 - FL_Z0  # local x end
    # Cross-section assignment verified from P013 legends + photo 1:
    # - world X = 49.7 side (local z high, MIC side, LEFT in photo 1): smooth outward flange + 2 groups of 3 dimples
    # - world X = 5.25 side (local z low, LINE IN side, RIGHT in photo 1): outward spring tabs with dimples

    # 1) MIC side (local z high): leg z in [48.93, 49.63], smooth foot out to z=51.85
    smooth_poly = [
        (49.63, Y_PLATE_BOT + 0.2),
        (48.93, Y_PLATE_BOT + 0.2),
        (48.93, Y_FOOT_BOT),
        (XR_TIP, Y_FOOT_BOT),
        (XR_TIP, Y_FOOT_TOP),
        (49.63, Y_FOOT_TOP),
    ]
    smooth_flange = prism_zy(smooth_poly, fx0, fx1)
    exp_s_vol = (0.7 * 1.6 + (XR_TIP - 49.63) * 0.7) * (fx1 - fx0)
    assert abs(smooth_flange.Volume - exp_s_vol) < 1.0, (smooth_flange.Volume, exp_s_vol)

    # 2) LINE IN side (local z low): leg z in [5.32, 6.02], narrow continuous bridge out to z=5.05
    bridge_poly = [
        (5.32, Y_PLATE_BOT + 0.2),
        (6.02, Y_PLATE_BOT + 0.2),
        (6.02, Y_FOOT_BOT),
        (5.05, Y_FOOT_BOT),
        (5.05, Y_FOOT_TOP),
        (5.32, Y_FOOT_TOP),
    ]
    bridge_flange = prism_zy(bridge_poly, fx0, fx1)
    exp_b_vol = (0.7 * 1.6 + (5.32 - 5.05) * 0.7) * (fx1 - fx0)
    assert abs(bridge_flange.Volume - exp_b_vol) < 1.0, (bridge_flange.Volume, exp_b_vol)

    def pad_local(xa, xb, za, zb, y0, y1, r_at_zmin):
        b = Part.makeBox(xb - xa, y1 - y0, zb - za, App.Vector(xa, y0, za))
        if r_at_zmin > 0:
            es = []
            for e in b.Edges:
                eb = e.BoundBox
                if eb.YLength > 0.5 and eb.XLength < 1e-5 and eb.ZLength < 1e-5 and abs(eb.ZMin - za) < 1e-4:
                    es.append(e)
            if es:
                b = b.makeFillet(r_at_zmin, es)
        return b

    tabs = []
    # 6 main double-dimple spring tabs at world Z centers, extending outward to local z=XL_TIP (3.10):
    main_z_centers = [46.5, 69.0, 91.5, 114.0, 136.5, 159.0]
    for zc in main_z_centers:
        xc = 200.0 - zc
        pad = pad_local(xc - 5.0, xc + 5.0, XL_TIP, 5.60, Y_FOOT_BOT, Y_FOOT_TOP, 1.2)
        tabs.append(pad)

    # 5 intermediate narrower single-dimple tabs at midpoints, reaching local z=4.75:
    mid_z_centers = [57.75, 80.25, 102.75, 125.25, 147.75]
    for zc in mid_z_centers:
        xc = 200.0 - zc
        pad = pad_local(xc - 4.0, xc + 4.0, XL_TIP, 5.60, Y_FOOT_BOT, Y_FOOT_TOP, 0.9)
        tabs.append(pad)

    # Dimples (spherical caps in local coords on y=198.6 plane, base embedded 0.1 mm into foot)
    def cap_local(xd, zd):
        sph = Part.makeSphere(0.8, App.Vector(xd, 198.1, zd))  # top at 198.9
        cutb = Part.makeBox(4, 2, 4, App.Vector(xd - 2, 198.5 - 2.0, zd - 2))  # remove y < 198.5
        return sph.cut(cutb)

    # Smooth MIC-side foot dimples: 2 groups of 3 at local z = mid of outward flat part (49.7..51.85 -> 50.775)
    mic_dimple_z = [29.9, 38.2, 46.4, 159.1, 167.3, 175.6]
    caps = []
    for wz in mic_dimple_z:
        caps.append(cap_local(200.0 - wz, 50.775))
    # Main spring tab dimples: 2 per tab at local z = 4.20 (outward part 3.10..5.05)
    for zc in main_z_centers:
        for dz in (-2.2, 2.2):
            caps.append(cap_local(200.0 - (zc + dz), 4.20))
    # Intermediate tab single dimple at local z = 4.05 (tab spans 3.10..4.75, clear of fillet center)
    for zc in mid_z_centers:
        caps.append(cap_local(200.0 - zc, 4.05))

    fused = plate.fuse([smooth_flange, bridge_flange] + tabs + caps)
    assert fused.isValid(), "fuse result invalid"
    assert len(fused.Solids) == 1, f"After fuse solids={len(fused.Solids)} (expected 1)"
    refined = fused.removeSplitter()
    new_p011 = refined if (refined.isValid() and len(refined.Solids) == 1) else fused
    assert new_p011.isValid() and len(new_p011.Solids) == 1

    # ---- 2. Thin (mill pockets on inner face of) Case_Panel_Rear where outward feet overlap ----
    pdoc = get_or_open("Case_Panel_Rear", CDIR / "Case_Panel_Rear.FCStd")
    pbody = pdoc.getObject("Case_Panel_Rear_Body")
    old_p_vol = pbody.Shape.Volume
    # Mill from inner face Y=195.2 up to Y=199.0 ceiling (leaving 1.0 mm wall Y=199.0..200.0)
    # Left strip world X 2.9..5.25 (outside foot tip 3.10 by plenty; opens to rear panel edge 3.15), Z window full length
    pocket_l = local_box_from_world(2.9, 5.25, 194.9, 199.0, X_OUTER_Z0, X_OUTER_Z1, p_plc)
    # Right strip world X 49.7..52.15 (0.3 mm past right foot tip 51.85), Z window full length
    pocket_r = local_box_from_world(49.7, 52.15, 194.9, 199.0, X_OUTER_Z0, X_OUTER_Z1, p_plc)
    new_rear = pbody.Shape.cut([pocket_l, pocket_r]).removeSplitter()
    assert new_rear.isValid() and len(new_rear.Solids) == 1, "New rear panel must be 1 valid solid"

    # ---- 3. Overlap checks BEFORE saving using native world shapes ----
    # Shield full compound in local = P011 + P012 + P013; transform each solid to world via s_plc
    shield_solids_world = []
    for nm in ("RearIO_Shield_Ports_P011", "RearIO_Shield_Ports_P012", "RearIO_Shield_Ports_P013"):
        src_sh = new_p011 if nm.endswith("P011") else sdoc.getObject(nm).Shape
        for s in src_sh.Solids:
            c = s.copy()
            c.Placement = s_plc.multiply(c.Placement)
            shield_solids_world.append(c)

    # Rear panel world candidate
    rp_world = new_rear.copy()
    rp_world.Placement = p_plc.multiply(rp_world.Placement)

    overlaps = {}
    # Check shield vs all visible links except itself (using native ComponentRoot feature shapes)
    for lname, lk in links.items():
        if lname == "RearIO_Shield_Ports":
            continue
        t_solids = []
        if lname == "Case_Panel_Rear":
            t_solids = list(rp_world.Solids)
        else:
            if not lk.Visibility:
                continue
            croot = lk.LinkedObject
            if croot is None or not hasattr(croot, "Group"):
                continue
            for feat in croot.Group:
                if hasattr(feat, "Shape") and not feat.Shape.isNull() and feat.Shape.Solids:
                    for s in feat.Shape.Solids:
                        c = s.copy()
                        c.Placement = lk.LinkPlacement.multiply(c.Placement)
                        t_solids.append(c)
        tot = 0.0
        for a in shield_solids_world:
            if a.Volume < 0.05:
                continue
            ab = a.BoundBox
            for b in t_solids:
                if ab.intersect(b.BoundBox):
                    v = a.common(b).Volume
                    if v > 1e-3:
                        tot += v
        if tot > 1e-3:
            overlaps[lname] = round(tot, 4)

    # Check rear panel vs all visible other links (besides shield) to make sure thinning introduced no issues (only removes material, so 0 new overlaps)
    print("Shield overlaps with all visible links (expect {}):", overlaps)
    assert not overlaps, f"Interference found: {overlaps}"

    # Save components
    p011.Shape = new_p011
    sdoc.recompute()
    sdoc.save()

    pbody.Shape = new_rear
    pdoc.recompute()
    pdoc.save()

    # Report
    outer_face_new = [f for f in new_p011.Faces if f.BoundBox.YLength < 1e-4 and abs(f.BoundBox.YMin - Y_TOP) < 1e-3 and f.Area > 3000][0]
    report = {
        "faceplate_plate_thickness_mm": T,
        "faceplate_plate_dims_local_xz_mm": [round(new_p011.BoundBox.XLength, 4), None],
        "shield_total_local_bbox_xyz": [round(v, 4) for v in (new_p011.BoundBox.XMin, new_p011.BoundBox.YMin, new_p011.BoundBox.ZMin, new_p011.BoundBox.XMax, new_p011.BoundBox.YMax, new_p011.BoundBox.ZMax)],
        "shield_total_outer_width_world_X_mm": round(XR_TIP - XL_TIP, 4),
        "shield_outer_foot_depth_from_top_mm": round(Y_TOP - Y_FOOT_BOT, 4),
        "outer_face_hole_count": len(outer_face_new.Wires) - 1,
        "p011_solids": len(new_p011.Solids),
        "p011_valid": new_p011.isValid(),
        "p011_volume_mm3": round(new_p011.Volume, 2),
        "rear_old_volume_mm3": round(old_p_vol, 2),
        "rear_new_volume_mm3": round(new_rear.Volume, 2),
        "rear_volume_removed_mm3": round(old_p_vol - new_rear.Volume, 2),
        "rear_solids": len(new_rear.Solids),
        "rear_valid": new_rear.isValid(),
        "shield_overlaps_visible_links_mm3": overlaps,
        "note": "Do NOT save master from headless to preserve GuiDocument.xml",
    }
    out_json = ROOT / "references" / "normal_assembly" / "real_io_shield_step_thin_rear_report.json"
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print("SAVED COMPONENTS OK:", json.dumps(report, ensure_ascii=False))


main()
