"""Put the X570 I rear I/O connectors in the motherboard component.

Keep the integrated I/O cover as its own visible component. The connector
housings, port inserts, antenna sockets, and contacts belong to the board.
"""
import json
from pathlib import Path

import FreeCAD as App
import Part


ROOT = Path(__file__).resolve().parents[3]
COMP_DIR = ROOT / "cad/components/verified_parts"
MAINBOARD_PATH = COMP_DIR / "Mainboard_X570.FCStd"
REAR_IO_PATH = COMP_DIR / "RearIO_Shield_Ports.FCStd"
REPORT_PATH = ROOT / "references/normal_assembly/rear_io_component_reassignment_report.json"
MANIFEST_PATH = ROOT / "references/normal_assembly/component_extraction_manifest.json"
BOARD_TRANSLATION = App.Vector(20.5, 23.9, 43.4)
V = App.Vector

PORT_OBJECT_IDS = tuple(range(11)) + (14, 15, 16)
SHIELD_OBJECT_IDS = (11, 12, 13)


def component_document(name, path):
    try:
        return App.getDocument(name)
    except Exception:
        return App.openDocument(str(path))


def copy_port_to_board(mainboard, board_root, source):
    object_id = int(source.Name.rsplit("P", 1)[1])
    name = f"Mainboard_X570_RearIO_P{object_id:03d}"
    old = mainboard.getObject(name)
    if old is not None:
        mainboard.removeObject(old.Name)

    local_shape = source.Shape.copy()
    local_shape.translate(-BOARD_TRANSLATION)
    target = mainboard.addObject("Part::Feature", name)
    target.Label = source.Label
    target.Shape = local_shape
    target.addProperty("App::PropertyColor", "BaseColor", "Style")
    target.BaseColor = tuple(source.BaseColor[:3])
    if target.ViewObject is not None:
        target.ViewObject.ShapeColor = tuple(source.BaseColor[:3])
        target.ViewObject.LineColor = (0.12, 0.13, 0.15)
    board_root.addObject(target)
    return target


def make_shield_retainer_shape(cover):
    # Component local (x, y, z) maps to assembly world (z, y, 200 - x).
    # Build in world coordinates first so Y heights match the rear panel planes:
    # outer face Y=200.0, cover back Y=198.96, rear panel inner wall Y=195.2.
    def world_box(x0, x1, y0, y1, z0, z1):
        return Part.makeBox(z1 - z0, y1 - y0, x1 - x0, V(200.0 - z1, y0, x0))

    z_centers = (68.32, 102.75, 137.18)
    parts = [world_box(47.6, 49.4, 198.2, 198.96, 26.0, 179.5)]
    for zc in z_centers:
        shoulder = world_box(48.5, 51.19, 198.2, 198.96, zc - 2.2, zc + 2.2)
        stem = world_box(50.39, 51.19, 194.4, 198.96, zc - 2.2, zc + 2.2)
        foot = world_box(50.39, 53.6, 194.4, 195.15, zc - 2.2, zc + 2.2)
        parts.extend((shoulder, stem, foot))

    shape = parts[0]
    for part in parts[1:]:
        shape = shape.fuse(part)
    shape = shape.removeSplitter()
    return shape, list(z_centers)


def midplate_relief_cutters():
    # World-space pockets on the rear end of Case_Midplate_Rear (X 50..55, YMax 195.05)
    # giving the 3 inner L-hook feet room to sit against the rear panel inner wall.
    return [
        Part.makeBox(53.8 - 49.9, 195.3 - 194.1, 5.0, V(49.9, 194.1, zc - 2.5))
        for zc in (68.32, 102.75, 137.18)
    ]


def add_rear_io_retainer(mainboard, root, cover):
    name = "RearIO_Shield_Retainers"
    old = mainboard.getObject(name)
    if old is not None:
        mainboard.removeObject(old.Name)

    shape, tab_centers = make_shield_retainer_shape(cover)
    feature = mainboard.addObject("Part::Feature", name)
    feature.Label = "Stepped inner L-hook retainers (inside case, on rear panel inner side)"
    feature.Shape = shape
    feature.addProperty("App::PropertyColor", "BaseColor", "Style")
    feature.BaseColor = (0.68, 0.70, 0.72)
    if feature.ViewObject is not None:
        feature.ViewObject.ShapeColor = (0.68, 0.70, 0.72)
        feature.ViewObject.LineColor = (0.12, 0.13, 0.15)
    root.addObject(feature)
    return feature, tab_centers


def main():
    board = component_document("Mainboard_X570", MAINBOARD_PATH)
    rear_io = component_document("RearIO_Shield_Ports", REAR_IO_PATH)
    board_root = board.getObject("ComponentRoot")
    rear_root = rear_io.getObject("ComponentRoot")
    if board_root is None or rear_root is None:
        raise RuntimeError("Both component roots are required")

    port_sources = []
    for object_id in PORT_OBJECT_IDS:
        source = rear_io.getObject(f"RearIO_Shield_Ports_P{object_id:03d}")
        if source is not None:
            if source.Shape.isNull() or not source.Shape.isValid():
                raise RuntimeError(f"Rear I/O source feature {object_id:03d} is invalid")
            port_sources.append((source, source.Name, source.Label))

    existing_ports = [
        board.getObject(f"Mainboard_X570_RearIO_P{object_id:03d}")
        for object_id in PORT_OBJECT_IDS
    ]
    if port_sources and len(port_sources) != len(PORT_OBJECT_IDS):
        raise RuntimeError("The source I/O component has only part of its port features")
    if not port_sources and not all(existing_ports):
        raise RuntimeError("The source I/O port features and their motherboard copies are both incomplete")

    shield_objects = []
    for object_id in SHIELD_OBJECT_IDS:
        source = rear_io.getObject(f"RearIO_Shield_Ports_P{object_id:03d}")
        if source is None or source.Shape.isNull() or not source.Shape.isValid():
            raise RuntimeError(f"I/O cover source feature {object_id:03d} is missing or invalid")
        shield_objects.append(source)

    moved = []
    if port_sources:
        existing_reassigned = [
            obj for obj in board_root.Group
            if obj.Name.startswith("Mainboard_X570_RearIO_P")
        ]
        for obj in existing_reassigned:
            board.removeObject(obj.Name)
        for source, _, _ in port_sources:
            moved.append(copy_port_to_board(board, board_root, source))
    else:
        moved = existing_ports

    cover = rear_io.getObject("RearIO_Shield_Ports_P011")
    cover_shift_y = 200.0 - cover.Shape.BoundBox.YMax
    if abs(cover_shift_y) > 1e-7:
        for obj in shield_objects:
            shape = obj.Shape.copy()
            shape.translate(V(0, cover_shift_y, 0))
            obj.Shape = shape
    retainer, tab_centers = add_rear_io_retainer(rear_io, rear_root, cover)
    rear_root.Label = "GIGABYTE X570 I AORUS PRO WIFI integrated rear I/O cover"
    rear_io.Label = rear_root.Label
    board_root.Label = "主板 X570 I AORUS PRO WIFI（含板载后置接口）"
    board.Label = board_root.Label
    cover.Label = "AORUS integrated I/O cover faceplate"
    rear_io.getObject("RearIO_Shield_Ports_P012").Label = "AORUS diagonal cover graphics"
    rear_io.getObject("RearIO_Shield_Ports_P013").Label = "Rear I/O port legends"

    for _, source_name, _ in port_sources:
        rear_io.removeObject(source_name)

    board.recompute()
    rear_io.recompute()
    invalid = [
        obj.Name for obj in list(board_root.Group) + list(rear_root.Group)
        if not hasattr(obj, "Shape") or obj.Shape.isNull() or not obj.Shape.isValid()
    ]
    if invalid:
        raise RuntimeError("Invalid I/O features after reassignment: " + ", ".join(invalid))

    board.save()
    rear_io.save()
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    for entry in manifest["components"]:
        if entry["key"] == "Mainboard_X570":
            entry["label"] = board_root.Label
            entry["n_features"] = len(board_root.Group)
        elif entry["key"] == "RearIO_Shield_Ports":
            entry["label"] = rear_root.Label
            entry["n_features"] = len(rear_root.Group)
    MANIFEST_PATH.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    REPORT_PATH.write_text(json.dumps({
        "passed": True,
        "source_component": "RearIO_Shield_Ports",
        "moved_port_features": [
            {
                "source": source_name,
                "label": source_label,
                "target": target.Name,
            }
            for (_, source_name, source_label), target in zip(port_sources, moved)
        ] if port_sources else [
            {"target": target.Name, "label": target.Label} for target in moved
        ],
        "shield_features_retained": [obj.Name for obj in shield_objects],
        "retainer_tab_centers_z_world_mm": [round(value, 3) for value in tab_centers],
        "faceplate_outer_y_mm": round(cover.Shape.BoundBox.YMax, 3),
        "faceplate_shift_y_mm": round(cover_shift_y, 3),
        "rear_panel_inner_y_mm": 195.2,
        "inner_hook_foot_y_mm": [194.4, 195.15],
        "inner_hook_to_rear_inner_wall_clearance_mm": 0.05,
        "bridge_recess_below_outer_face_mm": 1.04,
        "hook_recess_below_outer_face_mm": 4.85,
        "retainer_feature": retainer.Name,
        "mainboard_feature_count": len(board_root.Group),
        "rear_io_cover_feature_count": len(rear_root.Group),
        "invalid_features": invalid,
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    print("Rear I/O ports assigned to Mainboard_X570 and shield cover retained separately")


main()
