# -*- coding: utf-8 -*-
"""Rebuild Case_Panel_Left (standing left side panel) as one clean, un-patched solid.

The panel is generated from a single 200x200x3 mm R10 plate in local print coordinates
(outer face at Z=0, inner face at Z=3) with one boolean cut for:
- 121x121 mm square fan opening (world Y[33.7,154.7], Z[46.3,167.3]);
- 17 M3 countersunk holes at their original centers;
- 0.5 mm deep rounded-rect groove ring on the outer face;
- complete regular hexagonal intake openings (no clipped half-hexes).
"""
import json
import math
from pathlib import Path

import FreeCAD as App
import Part

ROOT = Path(__file__).resolve().parents[3]
MASTER_PATH = ROOT / "cad/final/ITX200_MASTER_ASSEMBLY.FCStd"
REPORT_PATH = ROOT / "references/normal_assembly/fan_side_panel_aperture_check.json"
PANEL_KEY = "Case_Panel_Left"
PANEL_LABEL = "机箱左侧板（121×121 风扇方孔 / 扩大蜂窝进风孔）"
BODY_LABEL = "机箱左侧板"
WINDOW_LOCAL_X0 = 32.7
WINDOW_LOCAL_Y0 = 33.7
WINDOW_SIDE = 121.0
HEX_RADIUS = 4.9
MIN_HEX_WEB_MM = 1.5
HEX_LATTICE_W_WEB = 1.6
HEX_X_PHASE = 6.8429
HEX_Y_PHASE = 1.8733
FALLBACK_HOLE_CENTERS = [
    (7.75, 34.0), (7.75, 62.0), (7.75, 80.0), (7.75, 104.0), (7.75, 146.0), (7.75, 166.0),
    (9.0, 191.45), (16.0, 6.75), (156.0, 6.75), (185.0, 191.45),
    (192.25, 66.0), (192.25, 82.0), (192.25, 100.0), (192.25, 116.0),
    (192.25, 134.0), (192.25, 152.0), (192.25, 168.0),
]
V = App.Vector


def document(name, path):
    try:
        return App.getDocument(name)
    except Exception:
        return App.openDocument(str(path))


def rr_wire(x0, y0, x1, y1, r, z):
    pts = [
        (V(x0 + r, y0, z), V(x1 - r, y0, z)),
        (V(x1, y0 + r, z), V(x1, y1 - r, z)),
        (V(x1 - r, y1, z), V(x0 + r, y1, z)),
        (V(x0, y1 - r, z), V(x0, y0 + r, z)),
    ]
    s2 = math.sqrt(2.0)
    edges = [
        Part.makeLine(*pts[0]),
        Part.Arc(V(x1 - r, y0, z), V(x1 - r + r / s2, y0 + r - r / s2, z), V(x1, y0 + r, z)).toShape(),
        Part.makeLine(*pts[1]),
        Part.Arc(V(x1, y1 - r, z), V(x1 - r + r / s2, y1 - r + r / s2, z), V(x1 - r, y1, z)).toShape(),
        Part.makeLine(*pts[2]),
        Part.Arc(V(x0 + r, y1, z), V(x0 + r - r / s2, y1 - r + r / s2, z), V(x0, y1 - r, z)).toShape(),
        Part.makeLine(*pts[3]),
        Part.Arc(V(x0, y0 + r, z), V(x0 + r - r / s2, y0 + r - r / s2, z), V(x0 + r, y0, z)).toShape(),
    ]
    return Part.Wire(edges)


def rr_prism(x0, y0, x1, y1, r, z0, z1):
    return Part.Face(rr_wire(x0, y0, x1, y1, r, z0)).extrude(V(0, 0, z1 - z0))


def hex_face(cx, cy, s, z=0.0):
    pts = [V(cx + s * math.cos(math.radians(60 * i)), cy + s * math.sin(math.radians(60 * i)), z) for i in range(6)]
    return Part.Face(Part.makePolygon(pts + [pts[0]]))


def existing_hole_centers(old_shape):
    cones = [f for f in old_shape.Faces if type(f.Surface).__name__ == "Cone"]
    centers = sorted(set(
        (round((f.BoundBox.XMin + f.BoundBox.XMax) / 2.0, 4), round((f.BoundBox.YMin + f.BoundBox.YMax) / 2.0, 4))
        for f in cones
    ))
    return centers if len(centers) == 17 else sorted(FALLBACK_HOLE_CENTERS)


def build_clean_panel(hole_centers):
    base = rr_prism(0.0, 0.0, 200.0, 200.0, 10.0, 0.0, 3.0)
    wx0, wy0 = WINDOW_LOCAL_X0, WINDOW_LOCAL_Y0
    wx1, wy1 = wx0 + WINDOW_SIDE, wy0 + WINDOW_SIDE
    win_box = Part.makeBox(WINDOW_SIDE, WINDOW_SIDE, 3.4, V(wx0, wy0, -0.2))
    win_face = Part.Face(Part.makePolygon([
        V(wx0, wy0, 0), V(wx1, wy0, 0), V(wx1, wy1, 0), V(wx0, wy1, 0), V(wx0, wy0, 0),
    ]))

    ring_cut = rr_prism(15.0, 15.0, 185.0, 185.0, 6.0, -0.1, 0.5).cut(
        rr_prism(16.0, 16.0, 184.0, 184.0, 5.0, -0.2, 0.6)
    )

    csk_cutters = []
    for cx, cy in hole_centers:
        cone = Part.makeCone(3.95, 1.75, 2.2, V(cx, cy, -0.5), V(0, 0, 1))
        cyl = Part.makeCylinder(1.75, 4.0, V(cx, cy, -0.5), V(0, 0, 1))
        csk_cutters.append(cone.fuse(cyl))

    s = HEX_RADIUS
    k = 1.0 + HEX_LATTICE_W_WEB / (math.sqrt(3.0) * s)
    dx_step = k * 1.5 * s
    dy_step = k * math.sqrt(3.0) * s
    kept = []
    kept_faces = []
    for i in range(-20, 21):
        cx = HEX_X_PHASE + i * dx_step
        for j in range(-20, 21):
            cy = HEX_Y_PHASE + (i % 2) * (dy_step / 2.0) + j * dy_step
            hf = hex_face(cx, cy, s)
            b = hf.BoundBox
            if b.XMin < 17.8 or b.XMax > 182.2 or b.YMin < 17.8 or b.YMax > 182.2:
                continue
            if hf.distToShape(win_face)[0] < 2.0:
                continue
            ok = True
            for hx, hy in hole_centers:
                if abs(hx - cx) > 12 or abs(hy - cy) > 12:
                    continue
                circ = Part.Face(Part.Wire(Part.makeCircle(3.45 + 1.8, V(hx, hy, 0))))
                if hf.common(circ).Area > 1e-6:
                    ok = False
                    break
            if ok:
                for kf in kept_faces:
                    if hf.distToShape(kf)[0] < MIN_HEX_WEB_MM:
                        ok = False
                        break
            if ok:
                kept_faces.append(hf)
                kept.append(hf)

    shifted_hex = []
    for hf in kept:
        f2 = hf.copy()
        f2.translate(V(0, 0, -0.2))
        shifted_hex.append(f2.extrude(V(0, 0, 3.4)))

    clean = base.cut(Part.makeCompound([win_box, ring_cut] + csk_cutters + shifted_hex)).removeSplitter()
    min_web = min(
        kept_faces[a].distToShape(kept_faces[b])[0]
        for a in range(len(kept_faces)) for b in range(a + 1, len(kept_faces))
    )
    return clean, len(kept_faces), round(min_web, 3)


def main():
    master = document("ITX200_MASTER_ASSEMBLY", MASTER_PATH)
    links = {
        obj.ComponentKey: obj for obj in master.Objects
        if obj.TypeId == "App::Link" and "ComponentKey" in obj.PropertiesList
    }
    panel_link = links[PANEL_KEY]
    panel_doc = panel_link.LinkedObject.Document
    panel_body = panel_doc.getObject("Case_Panel_Left_Body") or next(
        obj for obj in panel_doc.getObject("ComponentRoot").Group if obj.TypeId == "Part::Feature"
    )

    hole_centers = existing_hole_centers(panel_body.Shape)
    clean_local, n_hex, measured_min_web = build_clean_panel(hole_centers)
    if clean_local.isNull() or not clean_local.isValid() or len(clean_local.Solids) != 1:
        raise RuntimeError("Clean left panel is not one valid solid")

    panel_body.Shape = clean_local
    panel_body.Placement = App.Placement()
    panel_body.Label = BODY_LABEL
    panel_doc.getObject("ComponentRoot").Label = PANEL_LABEL
    panel_doc.getObject("ComponentRoot").ComponentKey = PANEL_KEY
    panel_doc.recompute()
    panel_doc.save()

    master.recompute()
    master.save()

    world_shape = panel_link.Shape
    win_local = Part.makeBox(WINDOW_SIDE, WINDOW_SIDE, 1.0, V(WINDOW_LOCAL_X0, WINDOW_LOCAL_Y0, 1.0))
    win_world = win_local.copy()
    win_world.transformShape(panel_link.LinkPlacement.toMatrix(), True)
    wb = win_world.BoundBox

    overlaps = []
    for other in master.Objects:
        if other.TypeId != "App::Link" or other.Name == panel_link.Name or not hasattr(other, "Shape"):
            continue
        if other.Shape.isNull() or not world_shape.BoundBox.intersect(other.Shape.BoundBox):
            continue
        vol = world_shape.common(other.Shape).Volume
        if vol > 1e-4:
            overlaps.append({"key": other.ComponentKey, "vol_mm3": round(vol, 5)})

    local_zlevels = sorted({
        round(f.BoundBox.ZMin, 3) for f in panel_body.Shape.Faces
        if abs(f.normalAt(0, 0).z) > 0.999
    })

    leads = links["Front_Panel_Leads"]
    leads_bb = leads.Shape.BoundBox
    cable_links_clear = leads_bb.XMin >= world_shape.BoundBox.XMax - 1e-4

    report = {
        "passed": (
            not overlaps
            and len(world_shape.Solids) == 1
            and world_shape.isValid()
            and local_zlevels == [0.0, 0.5, 3.0]
            and cable_links_clear
            and abs(wb.YLength - WINDOW_SIDE) < 0.01
            and abs(wb.ZLength - WINDOW_SIDE) < 0.01
        ),
        "construction": "single 200x200x3 mm R10 plate + one boolean cut; no fused patches",
        "panel_key": PANEL_KEY,
        "current_panel_label": panel_link.Label,
        "fan_nominal_size_mm": 120.0,
        "opening_size_mm": WINDOW_SIDE,
        "opening_world_bbox_yz_mm": [round(wb.YMin, 3), round(wb.ZMin, 3), round(wb.YMax, 3), round(wb.ZMax, 3)],
        "opening_is_sharp_square": True,
        "hex_count": n_hex,
        "hex_radius_mm": HEX_RADIUS,
        "min_hex_web_mm": measured_min_web,
        "countersunk_hole_count": len(hole_centers),
        "horizontal_face_z_levels_local_mm": local_zlevels,
        "panel_volume_mm3": round(panel_body.Shape.Volume, 3),
        "panel_valid": world_shape.isValid() and len(world_shape.Solids) == 1,
        "cross_link_overlaps_gt_1e-4_mm3": overlaps,
        "front_panel_cable_routes_clear_of_panel": cable_links_clear,
        "panel_file": panel_doc.FileName,
        "master_file": master.FileName,
    }
    REPORT_PATH.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if not report["passed"]:
        raise RuntimeError("Clean left panel verification failed")


main()
