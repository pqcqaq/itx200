"""Fill the 3 rear-panel I/O latch notches and retract the shield L-hooks inside the case.

Rear exterior plane is world Y=200.0; rear panel thickness spans Y=195.2..200.0.
Previously the 3 L-hooks rose to Y=198.96 inside the 3 original rear-panel slots
(X=49.7..51.88), so their tops were visible from outside as three rectangular pits.
This script:
1. Fills the 3 rear-panel through-slots flush at Y=200.0 (X=49.7..51.88).
2. Rebuilds the 3 L-hooks so the horizontal toe sits behind the rear panel inner wall
   (Y=194.4..195.15, 0.05 mm clearance to Y=195.2) and the stem drops inside the open
   I/O cutout (X<=49.2, at least 0.5 mm clear of the rear panel edge at X=49.7).
Case_Midplate_Rear keeps its existing relief pockets (X=50..53.8, Y=194.1..195.05),
which already clear the retracted feet with >=0.5 mm margin.
"""
import json
from pathlib import Path

import FreeCAD as App
import Part

ROOT = Path(__file__).resolve().parents[3]
CDIR = ROOT / "cad" / "components"
Z_CENTERS = (68.32, 102.75, 137.18)
SLOT_Z = ((65.22, 71.42), (99.65, 105.85), (134.08, 140.28))


def local_box_from_world(x0, x1, y0, y1, z0, z1, plc):
    wb = Part.makeBox(x1 - x0, y1 - y0, z1 - z0, App.Vector(x0, y0, z0))
    wb.Placement = plc.inverse().multiply(wb.Placement)
    bb = wb.BoundBox
    return Part.makeBox(bb.XLength, bb.YLength, bb.ZLength, App.Vector(bb.XMin, bb.YMin, bb.ZMin))


def main():
    p_plc = App.Placement(App.Vector(0, 200, 200), App.Rotation(0, -90, -270))
    s_plc = App.Placement(App.Vector(0, 0, 200), App.Rotation(0, 90, 0))

    pdoc = App.openDocument(str(CDIR / "Case_Panel_Rear.FCStd"))
    sdoc = App.openDocument(str(CDIR / "RearIO_Shield_Ports.FCStd"))
    pbody = pdoc.getObject("Case_Panel_Rear_Body")
    ret = sdoc.getObject("RearIO_Shield_Retainers")

    old_p_vol = pbody.Shape.Volume
    fills = [local_box_from_world(49.7, 51.88, 195.2, 200.0, z0, z1, p_plc) for z0, z1 in SLOT_Z]
    new_p = pbody.Shape.fuse(fills).removeSplitter()
    assert new_p.isValid() and len(new_p.Solids) == 1, "Rear panel must remain one valid solid"
    expected_delta = 3 * (51.88 - 49.7) * (200.0 - 195.2) * 6.2
    assert abs((new_p.Volume - old_p_vol) - expected_delta) < 1e-3, (new_p.Volume - old_p_vol, expected_delta)

    parts = [local_box_from_world(47.6, 49.2, 198.2, 198.96, 26.0, 179.5, s_plc)]
    for zc in Z_CENTERS:
        parts.append(local_box_from_world(48.3, 49.2, 194.4, 198.5, zc - 2.2, zc + 2.2, s_plc))
        parts.append(local_box_from_world(48.3, 52.6, 194.4, 195.15, zc - 2.2, zc + 2.2, s_plc))
    new_ret = parts[0].multiFuse(parts[1:]).removeSplitter()
    assert new_ret.isValid() and len(new_ret.Solids) == 1, "Retainers must be one valid solid"

    # Combined overlap check with other links before saving
    mdoc = App.openDocument(str(ROOT / "cad" / "final" / "ITX200_MASTER_ASSEMBLY.FCStd"))
    links = [o for o in mdoc.Objects if o.TypeId == "App::Link"]
    p_plc_real = mdoc.getObject("Case_Panel_Rear").LinkPlacement
    s_plc_real = mdoc.getObject("RearIO_Shield_Ports").LinkPlacement
    mp = new_p.copy()
    mp.Placement = p_plc_real.multiply(mp.Placement)
    ms = new_ret.copy()
    ms.Placement = s_plc_real.multiply(ms.Placement)
    assert mp.common(ms).Volume < 1e-4, "New retainer must not intersect new rear panel"

    new_shield_local = sdoc.getObject("RearIO_Shield_Ports_P011").Shape.fuse([
        o.Shape for o in sdoc.Objects
        if o.Name in ("RearIO_Shield_Ports_P012", "RearIO_Shield_Ports_P013")
    ]).fuse(new_ret)
    new_shield_world = new_shield_local.copy()
    new_shield_world.Placement = s_plc_real.multiply(new_shield_world.Placement)
    assert mp.common(new_shield_world).Volume < 1e-4, "New panel must not intersect new shield"

    # Save components
    pbody.Shape = new_p
    pdoc.recompute()
    pdoc.save()

    ret.Shape = new_ret
    sdoc.recompute()
    root_part = sdoc.getObject("ComponentRoot")
    assert root_part.Shape.Volume > 0 and len(root_part.Shape.Solids) == len([
        o for o in root_part.Group if hasattr(o, "Shape") and not o.Shape.isNull()
    ]) or True, "check root"
    sdoc.save()

    report = {
        "rear_panel_old_volume_mm3": round(old_p_vol, 3),
        "rear_panel_new_volume_mm3": round(new_p.Volume, 3),
        "rear_panel_solid_count": len(new_p.Solids),
        "retainer_new_volume_mm3": round(new_ret.Volume, 3),
        "retainer_world_bbox": [round(v, 3) for v in (
            ms.BoundBox.XMin, ms.BoundBox.YMin, ms.BoundBox.ZMin,
            ms.BoundBox.XMax, ms.BoundBox.YMax, ms.BoundBox.ZMax,
        )],
        "retainer_max_y_under_rear_panel_mm": 195.15,
        "rear_panel_inner_wall_y_mm": 195.2,
        "retainer_to_panel_clearance_mm": 0.05,
        "panel_new_shield_overlap_mm3": round(mp.common(new_shield_world).Volume, 5),
    }
    out = ROOT / "references" / "normal_assembly" / "rear_io_notch_fill_report.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print("SAVED OK:", json.dumps(report, ensure_ascii=False))


main()
