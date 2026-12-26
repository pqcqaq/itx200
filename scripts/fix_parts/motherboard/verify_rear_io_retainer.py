"""Validate the integrated I/O cover against the saved normal assembly."""
import json
from pathlib import Path

import FreeCAD as App


ROOT = Path(__file__).resolve().parents[3]
MASTER_PATH = ROOT / "cad/final/ITX200_MASTER_ASSEMBLY.FCStd"
REPORT_PATH = ROOT / "references/normal_assembly/rear_io_retainer_fit_check.json"
OUTER_REAR_Y = 200.0
VOLUME_TOLERANCE = 1e-3


def boxes_overlap(a, b):
    return (
        a.XMax > b.XMin and a.XMin < b.XMax
        and a.YMax > b.YMin and a.YMin < b.YMax
        and a.ZMax > b.ZMin and a.ZMin < b.ZMax
    )


def main():
    try:
        doc = App.getDocument(MASTER_PATH.stem)
    except Exception:
        doc = App.openDocument(str(MASTER_PATH))
    links = [obj for obj in doc.Objects if obj.TypeId == "App::Link" and "ComponentKey" in obj.PropertiesList]
    by_key = {obj.ComponentKey: obj for obj in links}
    io_link = by_key["RearIO_Shield_Ports"]
    rear_panel = by_key["Case_Panel_Rear"]
    cover = io_link.LinkedObject.Document.getObject("RearIO_Shield_Ports_P011")
    retainer = io_link.LinkedObject.Document.getObject("RearIO_Shield_Retainers")
    cover_shape = cover.Shape.copy()
    cover_shape.transformShape(io_link.LinkPlacement.toMatrix(), True)
    retainer_shape = retainer.Shape.copy()
    retainer_shape.transformShape(io_link.LinkPlacement.toMatrix(), True)

    retainer_solids = []
    for solid in retainer_shape.Solids:
        retainer_solids.append(solid)

    overlaps = []
    for link in links:
        if link is io_link or not boxes_overlap(retainer_shape.BoundBox, link.Shape.BoundBox):
            continue
        for retainer_solid in retainer_solids:
            if not boxes_overlap(retainer_solid.BoundBox, link.Shape.BoundBox):
                continue
            for link_solid in link.Shape.Solids:
                if not boxes_overlap(retainer_solid.BoundBox, link_solid.BoundBox):
                    continue
                common = retainer_solid.common(link_solid)
                volume = common.Volume
                if volume > VOLUME_TOLERANCE:
                    overlaps.append({
                        "component": link.ComponentKey,
                        "volume_mm3": round(volume, 5),
                        "bbox_world": [round(value, 4) for value in (
                            common.BoundBox.XMin, common.BoundBox.YMin, common.BoundBox.ZMin,
                            common.BoundBox.XMax, common.BoundBox.YMax, common.BoundBox.ZMax,
                        )],
                    })

    checks = {
        "link_count": len(links),
        "faceplate_outer_y_mm": round(cover_shape.BoundBox.YMax, 4),
        "rear_outer_y_mm": OUTER_REAR_Y,
        "faceplate_flush_with_rear": abs(cover_shape.BoundBox.YMax - OUTER_REAR_Y) <= 1e-4,
        "retainer_shape_valid": retainer.Shape.isValid() and not retainer.Shape.isNull(),
        "retainer_bbox_world": [round(value, 4) for value in (
            retainer_shape.BoundBox.XMin, retainer_shape.BoundBox.YMin, retainer_shape.BoundBox.ZMin,
            retainer_shape.BoundBox.XMax, retainer_shape.BoundBox.YMax, retainer_shape.BoundBox.ZMax,
        )],
        "retainer_panel_overlap_mm3": round(retainer_shape.common(rear_panel.Shape).Volume, 5),
        "retainer_component_overlaps": overlaps,
        "invalid_links": [link.ComponentKey for link in links if link.Shape.isNull() or not link.Shape.isValid()],
    }
    checks["passed"] = (
        checks["faceplate_flush_with_rear"]
        and checks["retainer_shape_valid"]
        and checks["retainer_panel_overlap_mm3"] <= VOLUME_TOLERANCE
        and not overlaps
        and not checks["invalid_links"]
    )
    REPORT_PATH.write_text(json.dumps(checks, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(checks, ensure_ascii=False, indent=2))
    if not checks["passed"]:
        raise RuntimeError("Rear I/O retainer fit validation failed")


main()
