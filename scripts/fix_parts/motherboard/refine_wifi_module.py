"""Refine the generic M.2 2230 WLAN card model on the X570 I board."""
from pathlib import Path

import FreeCAD as App
import Part


ROOT = Path(__file__).resolve().parents[3]
BOARD_PATH = ROOT / "cad/components/verified_parts/Mainboard_X570.FCStd"
BOARD_TRANSLATION = App.Vector(20.5, 23.9, 43.4)
V = App.Vector


def document_for(name, path):
    try:
        return App.getDocument(name), False
    except Exception:
        return App.openDocument(str(path)), True


def add_component_feature(doc, root, name, label, world_shape, color):
    feature = doc.addObject("Part::Feature", name)
    feature.Label = label
    local_shape = world_shape.copy()
    local_shape.translate(-BOARD_TRANSLATION)
    feature.Shape = local_shape
    feature.addProperty("App::PropertyColor", "BaseColor", "Style")
    feature.BaseColor = color
    if feature.ViewObject is not None:
        feature.ViewObject.ShapeColor = color
        feature.ViewObject.LineColor = (0.12, 0.13, 0.15)
    root.addObject(feature)
    return feature


def detail_shapes():
    pads = []
    for side_x in (151.42, 152.85):
        for index in range(25):
            if index in (11, 12):
                continue
            y = 164.35 + index * 0.79
            pads.append(Part.makeBox(0.09, 0.43, 1.35, V(side_x, y, 36.48)))

    antennas = []
    for y in (167.2, 182.2):
        z = 36.35
        outer = Part.makeCylinder(0.72, 0.34, V(154.15, y, z), V(1, 0, 0))
        inner = Part.makeCylinder(0.30, 0.34, V(154.15, y, z), V(1, 0, 0))
        antennas.append(outer.cut(inner))

    passives = []
    for y, z, width in (
        (166.8, 15.0, 1.15),
        (169.0, 15.0, 0.85),
        (179.6, 15.0, 0.85),
        (181.4, 15.0, 1.15),
        (166.8, 36.15, 0.9),
        (180.9, 36.15, 0.9),
    ):
        passives.append(Part.makeBox(0.22, width, 0.62, V(154.15, y, z)))

    rf_label = Part.makeBox(0.06, 5.8, 2.0, V(154.15, 171.0, 24.9))
    label_bars = [
        Part.makeBox(0.07, 3.8, 0.16, V(154.21, 172.0, 26.3)),
        Part.makeBox(0.07, 4.6, 0.12, V(154.21, 171.6, 25.9)),
        Part.makeBox(0.07, 2.4, 0.12, V(154.21, 172.7, 25.5)),
    ]
    return pads, antennas, passives, rf_label, label_bars


def refine_board(board):
    root = board.getObject("ComponentRoot")
    module = board.getObject("Mainboard_X570_P029")
    can = board.getObject("Mainboard_X570_P030")
    if root is None or module is None or can is None:
        raise RuntimeError("The WLAN module objects are missing from Mainboard_X570.FCStd")

    pcb = board.getObject("WiFi_M2_2230_PCB")
    if pcb is None:
        if len(module.Shape.Solids) != 2:
            raise RuntimeError("Expected the original M.2 socket housing and WLAN card solids")
        connector_solid, pcb_solid = [solid.copy() for solid in module.Shape.Solids]
        module.Shape = connector_solid
        module.Label = "M.2 E-key 2230 WLAN socket housing"
        pcb = board.addObject("Part::Feature", "WiFi_M2_2230_PCB")
        pcb.Label = "M.2 2230 WLAN card PCB"
        pcb.Shape = pcb_solid
        pcb.addProperty("App::PropertyColor", "BaseColor", "Style")
        root.addObject(pcb)
    pcb.BaseColor = (0.035, 0.20, 0.12)
    if pcb.ViewObject is not None:
        pcb.ViewObject.ShapeColor = (0.035, 0.20, 0.12)
        pcb.ViewObject.LineColor = (0.12, 0.13, 0.15)
    can.Label = "M.2 WLAN RF shield can"

    for name in (
        "WiFi_M2_EKey_Contacts",
        "WiFi_M2_Antenna_Sockets",
        "WiFi_M2_Passives",
        "WiFi_M2_RF_Label",
        "WiFi_M2_RF_Label_Bars",
    ):
        existing = board.getObject(name)
        if existing is not None:
            board.removeObject(existing.Name)

    pads, antennas, passives, rf_label, label_bars = detail_shapes()
    add_component_feature(board, root, "WiFi_M2_EKey_Contacts", "M.2 E-key contact fingers", Part.makeCompound(pads), (0.88, 0.66, 0.20))
    add_component_feature(board, root, "WiFi_M2_Antenna_Sockets", "Dual miniature RF antenna sockets", Part.makeCompound(antennas), (0.84, 0.68, 0.28))
    add_component_feature(board, root, "WiFi_M2_Passives", "WLAN RF passives and controller packages", Part.makeCompound(passives), (0.09, 0.10, 0.12))
    add_component_feature(board, root, "WiFi_M2_RF_Label", "RF shield identification label", rf_label, (0.72, 0.74, 0.70))
    add_component_feature(board, root, "WiFi_M2_RF_Label_Bars", "RF shield label print", Part.makeCompound(label_bars), (0.12, 0.13, 0.14))
    board.recompute()


def main():
    board, opened_board = document_for("Mainboard_X570", BOARD_PATH)
    try:
        refine_board(board)
        board.save()
    finally:
        if opened_board:
            App.closeDocument(board.Name)


main()
