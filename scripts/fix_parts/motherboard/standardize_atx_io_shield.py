"""Standardize I/O shield to ATX 158.75 x 44.45 mm and remove custom hooks/cutouts.

Runs both in headless FreeCAD (freecadcmd) and inside FreeCAD GUI.

1. RearIO_Shield_Ports:
   - Rebuild faceplate P011 with exact ATX outer rectangle (world X 5.25..49.7 = 44.45 mm,
     Z 23.37..182.12 = 158.75 mm, thickness 1.04 mm at world Y 198.96..200.0) extruded
     from its outer rectangle plus ALL original inner hole wires (17 holes) so port
     openings remain open and in their exact positions.
   - Remove RearIO_Shield_Retainers (the 3 L-hooks) completely.
2. Case_Midplate_Rear: fill the 3 relief pockets on its rear edge that were previously
   cut to clear the L-hooks (world X 50.0..53.8, Y 194.1..195.05, 5 mm wide each).

NOTE: Never call `.common()` between `App::Link` proxy `.Shape` compounds (causes OCCT
hasher mismatch / GUI freeze). Use native body shapes with placement and solid-by-solid
bounding-box prefiltering.
"""
import json
import os

import FreeCAD as App
import Part

ROOT = r"D:/Develop/Projects/computer cases/ITX200_AORUS_PROJECT"
CDIR = os.path.join(ROOT, "cad", "components")
MASTER = os.path.join(ROOT, "cad", "final", "ITX200_MASTER_ASSEMBLY.FCStd")


def get_doc(name, filename):
    d = App.listDocuments().get(name)
    if d is None:
        d = App.openDocument(os.path.join(CDIR, filename))
    return d


def local_box_from_world(x0, x1, y0, y1, z0, z1, plc):
    wb = Part.makeBox(x1 - x0, y1 - y0, z1 - z0, App.Vector(x0, y0, z0))
    wb.Placement = plc.inverse().multiply(wb.Placement)
    bb = wb.BoundBox
    return Part.makeBox(bb.XLength, bb.YLength, bb.ZLength, App.Vector(bb.XMin, bb.YMin, bb.ZMin))


def placed_solids(doc, obj_name, plc):
    sh = doc.getObject(obj_name).Shape
    out = []
    for s in sh.Solids:
        c = s.copy()
        c.Placement = plc.multiply(c.Placement)
        out.append(c)
    return out


def main():
    master_doc = App.listDocuments().get("ITX200_MASTER_ASSEMBLY") or App.openDocument(MASTER)
    links = {o.Name: o for o in master_doc.Objects if o.TypeId == "App::Link"}

    # 1. Midplate rear: fill 3 relief notches
    mid_doc = get_doc("Case_Midplate_Rear", "Case_Midplate_Rear.FCStd")
    mid_body = mid_doc.getObject("Case_Midplate_Rear_Body")
    mid_plc = links["Case_Midplate_Rear"].LinkPlacement
    fill_boxes = [
        local_box_from_world(50.0, 53.8, 194.1, 195.05, z0, z1, mid_plc)
        for (z0, z1) in ((65.82, 70.82), (100.25, 105.25), (134.68, 139.68))
    ]
    new_mid = mid_body.Shape.fuse(fill_boxes).removeSplitter()
    assert new_mid.isValid() and len(new_mid.Solids) == 1
    mid_body.Shape = new_mid
    mid_doc.recompute()
    mid_doc.save()

    # 2. I/O shield: rebuild faceplate with exact ATX outer rectangle + original hole wires
    s_doc = get_doc("RearIO_Shield_Ports", "RearIO_Shield_Ports.FCStd")
    p011 = s_doc.getObject("RearIO_Shield_Ports_P011")
    s_plc = links["RearIO_Shield_Ports"].LinkPlacement
    old_p011 = p011.Shape

    outer_face_old = None
    for f in old_p011.Faces:
        bb = f.BoundBox
        if bb.YLength < 1e-4 and abs(bb.YMin - 200.0) < 1e-3 and len(f.Wires) > 5:
            outer_face_old = f
            break
    assert outer_face_old is not None, "Faceplate outer face with port holes not found"
    inner_wires = [w.copy() for w in outer_face_old.Wires if not w.isSame(outer_face_old.OuterWire)]

    # World X 5.25..49.7, Z 23.37..182.12 -> local x = 200 - world_z, local z = world_x
    y_outer = 200.0
    p0 = App.Vector(200.0 - 182.12, y_outer, 5.25)   # local x = 17.88
    p1 = App.Vector(200.0 - 23.37, y_outer, 5.25)    # local x = 176.63
    p2 = App.Vector(200.0 - 23.37, y_outer, 49.7)
    p3 = App.Vector(200.0 - 182.12, y_outer, 49.7)
    outer_wire = Part.makePolygon([p0, p1, p2, p3, p0])
    face_new = Part.makeFace([outer_wire] + inner_wires, "Part::FaceMakerBullseye")
    assert face_new.isValid()
    base_p011 = face_new.extrude(App.Vector(0, -1.04, 0))
    # Long-edge stepped flanges (ATX inward side skirts + outward return feet):
    # Legs pass down through the window inside X 5.25..49.7; outward feet sit behind the
    # rear panel inner wall (Y 194.35..195.15, 0.05 mm below Y=195.2) and stay inside the
    # window footprint so they never overlap rear panel, midplate or side panels.
    fz0, fz1 = 23.47, 182.02
    flange_parts = [
        local_box_from_world(6.35, 7.15, 194.35, 199.1, fz0, fz1, s_plc),
        local_box_from_world(5.25, 7.15, 194.35, 195.15, fz0, fz1, s_plc),
        local_box_from_world(47.8, 48.6, 194.35, 199.1, fz0, fz1, s_plc),
        local_box_from_world(47.8, 49.7, 194.35, 195.15, fz0, fz1, s_plc),
    ]
    new_p011 = base_p011.multiFuse(flange_parts).removeSplitter()
    assert new_p011.isValid() and len(new_p011.Solids) == 1
    p011.Shape = new_p011

    ret = s_doc.getObject("RearIO_Shield_Retainers")
    if ret is not None:
        root_part = s_doc.getObject("ComponentRoot")
        if root_part is not None and ret in root_part.Group:
            root_part.removeObject(ret)
        s_doc.removeObject(ret.Name)

    s_doc.recompute()
    s_doc.save()

    # 3. Refresh master links and recompute
    for name in ("RearIO_Shield_Ports", "Case_Midplate_Rear"):
        links[name].touch()
    master_doc.recompute()

    w_p011 = new_p011.copy()
    w_p011.Placement = s_plc.multiply(w_p011.Placement)
    wbb = w_p011.BoundBox
    assert abs(wbb.ZLength - 158.75) < 1e-4 and abs(wbb.XLength - 44.45) < 1e-4

    # Native solid interference check against all links (solid-by-solid bbox prefilter)
    s_solids = []
    for nm in ("RearIO_Shield_Ports_P011", "RearIO_Shield_Ports_P012", "RearIO_Shield_Ports_P013"):
        s_solids.extend(placed_solids(s_doc, nm, s_plc))

    overlaps = {}
    for lname, o in links.items():
        if lname == "RearIO_Shield_Ports":
            continue
        croot = o.LinkedObject
        plc = o.LinkPlacement
        t_solids = []
        for feat in croot.Group:
            if hasattr(feat, "Shape") and not feat.Shape.isNull() and feat.Shape.Solids:
                for s in feat.Shape.Solids:
                    c = s.copy()
                    c.Placement = plc.multiply(c.Placement)
                    t_solids.append(c)
        tot = 0.0
        for a in s_solids:
            ab = a.BoundBox
            for b in t_solids:
                if ab.intersect(b.BoundBox):
                    v = a.common(b).Volume
                    if v > 1e-4:
                        tot += v
        if tot > 1e-4:
            overlaps[lname] = round(tot, 4)

    mid_world = new_mid.copy()
    mid_world.Placement = mid_plc.multiply(mid_world.Placement)
    edge_straight = True
    for z in (66.5, 68.32, 70.0, 100.5, 102.75, 105.0, 135.0, 137.18, 139.0):
        for yy in (194.5, 194.9, 195.0):
            if not mid_world.isInside(App.Vector(52.5, yy, z), 1e-4, True):
                edge_straight = False

    # Saving master in headless freecadcmd strips GuiDocument.xml (ViewObject visibility);
    # only save master from a GUI session here.
    if App.GuiUp:
        master_doc.save()

    sec = new_p011.slice(App.Vector(0, 1, 0), 199.48)
    report = {
        "shield_faceplate_world_z_length_mm": round(wbb.ZLength, 5),
        "shield_faceplate_world_x_height_mm": round(wbb.XLength, 5),
        "shield_faceplate_world_bbox": [round(v, 4) for v in (wbb.XMin, wbb.YMin, wbb.ZMin, wbb.XMax, wbb.YMax, wbb.ZMax)],
        "port_holes_preserved_count": len(sec) - 1,
        "retainer_object_present": s_doc.getObject("RearIO_Shield_Retainers") is not None,
        "shield_overlaps_with_visible_links_mm3": overlaps,
        "midplate_new_volume_mm3": round(new_mid.Volume, 3),
        "midplate_edge_straight_and_filled": edge_straight,
        "link_count": len(links),
    }
    out_path = os.path.join(ROOT, "references", "normal_assembly", "atx_io_shield_standard_report.json")
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print("ATX shield report:", json.dumps(report, ensure_ascii=False))


main()
