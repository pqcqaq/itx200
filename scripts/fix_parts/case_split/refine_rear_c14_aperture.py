"""Resize the rear-panel C14 aperture to follow the IEC inlet shroud profile."""
import json
from pathlib import Path

import FreeCAD as App
import Part


ROOT = Path(__file__).resolve().parents[3]
MASTER_PATH = ROOT / "cad/final/ITX200_MASTER_ASSEMBLY.FCStd"
REPORT_PATH = ROOT / "references/normal_assembly/rear_c14_aperture_check.json"
APERTURE_CLEARANCE = 0.5
V = App.Vector


def document(name, path):
    try:
        return App.getDocument(name)
    except Exception:
        return App.openDocument(str(path))


def section_wire(shape, y):
    boundary = Part.Face(Part.Wire(Part.makePolygon([
        V(50, y, 0), V(100, y, 0), V(100, y, 100), V(50, y, 100), V(50, y, 0),
    ]).Edges))
    wire_groups = Part.sortEdges(shape.section(boundary).Edges)
    if len(wire_groups) != 1:
        raise RuntimeError(f"Expected one closed C14 shroud perimeter, found {len(wire_groups)}")
    wire = Part.Wire(wire_groups[0])
    if not wire.isClosed() or not wire.isValid():
        raise RuntimeError("C14 shroud perimeter is not a valid closed wire")
    return wire


def main():
    master = document(MASTER_PATH.stem, MASTER_PATH)
    links = {
        obj.ComponentKey: obj for obj in master.Objects
        if obj.TypeId == "App::Link" and "ComponentKey" in obj.PropertiesList
    }
    panel_link = links["Case_Panel_Rear"]
    psu_link = links["PSU_FLEX_500W"]
    panel_doc = panel_link.LinkedObject.Document
    panel_body = panel_doc.getObject("Case_Panel_Rear_Body")
    psu_body = psu_link.LinkedObject.Document.getObject("IEC_C14_Shroud_Body").Shape.copy()
    psu_body.transformShape(psu_link.LinkPlacement.toMatrix(), True)

    shroud_wire = section_wire(psu_body, 174.5)
    aperture_wire = shroud_wire.makeOffset2D(APERTURE_CLEARANCE, join=0)
    if aperture_wire.ShapeType == "Compound":
        aperture_wire = aperture_wire.Wires[0]
    aperture_face = Part.Face(aperture_wire)
    cutter = aperture_face.extrude(V(0, 27, 0))

    old_panel = panel_link.Shape
    old_opening_fill = Part.makeBox(32.0, 4.85, 25.2, V(58.0, 195.15, 7.5))
    rear_face_trim = Part.makeBox(120.0, 1.0, 220.0, V(-10.0, 200.0, -10.0))
    updated_world = (
        old_panel.fuse(old_opening_fill).removeSplitter()
        .cut(cutter).removeSplitter()
        .cut(rear_face_trim).removeSplitter()
    )
    if updated_world.isNull() or not updated_world.isValid() or len(updated_world.Solids) != 1:
        raise RuntimeError("Updated rear panel is not one valid solid")

    updated_local = updated_world.copy()
    updated_local.transformShape(panel_link.LinkPlacement.inverse().toMatrix(), True)
    panel_body.Shape = updated_local
    panel_doc.recompute()
    panel_doc.save()
    master.recompute()
    master.save()

    final_panel = panel_link.Shape
    report = {
        "passed": True,
        "source": "PSU IEC_C14_Shroud_Body outer profile",
        "offset_clearance_mm": APERTURE_CLEARANCE,
        "c14_outer_profile_bbox_world": [round(v, 4) for v in (
            shroud_wire.BoundBox.XMin, shroud_wire.BoundBox.ZMin,
            shroud_wire.BoundBox.XMax, shroud_wire.BoundBox.ZMax,
        )],
        "rear_aperture_bbox_world": [round(v, 4) for v in (
            aperture_wire.BoundBox.XMin, aperture_wire.BoundBox.ZMin,
            aperture_wire.BoundBox.XMax, aperture_wire.BoundBox.ZMax,
        )],
        "previous_aperture_bbox_world_mm": [58.2, 7.75, 89.7, 32.25],
        "previous_opening_width_height_mm": [31.5, 24.5],
        "new_opening_width_height_mm": [
            round(aperture_wire.BoundBox.XLength, 4),
            round(aperture_wire.BoundBox.ZLength, 4),
        ],
        "panel_valid": final_panel.isValid() and len(final_panel.Solids) == 1,
        "rear_outer_y_mm": round(final_panel.BoundBox.YMax, 4),
        "panel_shroud_overlap_mm3": round(final_panel.common(psu_body).Volume, 6),
        "rear_panel_file": panel_doc.FileName,
        "master_file": master.FileName,
    }
    report["passed"] = (
        report["panel_valid"]
        and report["panel_shroud_overlap_mm3"] == 0.0
        and report["rear_outer_y_mm"] == 200.0
    )
    REPORT_PATH.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if not report["passed"]:
        raise RuntimeError("Rear C14 aperture fit check failed")


main()
