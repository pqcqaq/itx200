# -*- coding: utf-8 -*-
from pathlib import Path
import json
import FreeCAD as App
import FreeCADGui as Gui
import Part
from FreeCAD import Vector as V

ROOT = Path(r"E:/Projects/itx200")
OUT = ROOT / "cad/final/ITX200_VERIFIED_ASSEMBLY_V2.FCStd"
PRE = ROOT / "previews/assembly_v2"
REF = ROOT / "references/rebuild"
PRE.mkdir(parents=True, exist_ok=True)

COMPONENTS = [
    ("CaseFrontIOFans", "机箱、前置 I/O 与独立风扇", "cad/components/rebuilt/ITX200_Case_FrontIO_Fans_REBUILT.FCStd", V(0, 0, 0), "case datum at world origin"),
    ("Mainboard", "主板与马甲", "cad/components/rebuilt/ITX200_REBUILT_MAINBOARD.FCStd", V(20.5, 23.9, 33.1), "PCB lower corner to case board reference"),
    ("CPU", "AMD Ryzen 7 5800X", "cad/components/rebuilt/ITX200_REBUILT_CPU_RYZEN7_5800X.FCStd", V(66, 53, 39.95), "CPU center over AM4 socket, pins meet socket lid"),
    ("Memory", "Kingston FURY Beast DDR4-3200 2x8 GB", "cad/components/rebuilt/ITX200_REBUILT_DDR4_MEMORY.FCStd", V(165.5, 40.9, 39.5), "DIMM contact datum over motherboard slots"),
    ("M2PM9A1", "Samsung PM9A1 1 TB M.2 2280", "cad/components/rebuilt/ITX200_REBUILT_M2_2280.FCStd", V(132, 70, 50.0), "M-key edge and top-side package review placement"),
    ("GPU_GIGABYTE", "GIGABYTE GV-N4060OC-8GL", "cad/components/rebuilt/ITX200_GPU_ASTRA_V2.FCStd", V(43.1, 13.8, 56.0), "GPU bracket and board envelope from previous card bay datum"),
    ("PSU_FLEX", "FLEX PSU Astra v2", "cad/components/rebuilt/ITX200_PSU_ASTRA_V2.FCStd", V(112, 45, 56.5), "FLEX bay shell datum, harnesses remain visible"),
    ("Riser", "GIGA-MEGA PCIe 4.0 dual reverse riser", "cad/components/rebuilt/ITX200_RISER_ASTRA_V2.FCStd", V(40, -2, 48.0), "review placement; female/male datums remain explicit"),
    ("IEC_C14", "IEC C14 dual fused inlet without wire leads", "cad/components/rebuilt/IEC_C14_DUAL_NO_WIRE_ASTRA.FCStd", V(145, 42, 58.0), "PSU front inlet review placement"),
    ("Cooler", "ID-COOLING IS-53-XT BLACK", "cad/components/ID_COOLING_IS_53_XT_BLACK.FCStd", V(86, 73, 43.9), "CoolerAssembly centered on CPU IHS, contact face at Z"),
]
OPTIONAL = [
    ("GPU_COLORFUL_OPTION", "可选显卡 · 七彩虹 GTX 1650 SUPER 灵动鲨 LE 4G", "cad/components/rebuilt/COLORFUL_GTX1650_SUPER_LINGDONGSHA_LE_4G_ASTRA.FCStd", V(260, 0, 0), "alternative GPU, hidden by default"),
    ("PSU_MORNSUN_OPTION", "可选电源 · MORNSUN LOF450-20B12", "cad/components/rebuilt/MORNSUN_LOF450_20B12.FCStd", V(260, 140, 0), "alternative open-frame PSU, hidden by default"),
]

def close_doc(name):
    try:
        if App.getDocument(name):
            App.closeDocument(name)
    except Exception:
        pass

def leaves(obj):
    children = getattr(obj, "Group", None)
    if children:
        result = []
        for child in children:
            result.extend(leaves(child))
        return result
    shape = getattr(obj, "Shape", None)
    if shape is not None and not shape.isNull() and shape.Volume > 0:
        return [obj]
    return []

def source_shapes(path, only_group=None):
    doc = App.openDocument(str(ROOT / path))
    if only_group:
        root = doc.getObject(only_group)
        result = leaves(root) if root else []
    else:
        result = [o for o in doc.Objects if hasattr(o, "Shape") and not o.Shape.isNull() and o.Shape.Volume > 0]
    return doc, result

def copy_component(assembly, parent, key, label, path, placement, basis, visible=True, only_group=None):
    source_doc, source_objects = source_shapes(path, only_group)
    part = assembly.addObject("App::Part", key)
    part.Label = label
    for prop, value in (("SourceFile", path), ("PlacementBasis", basis), ("VerificationStatus", "Independently reopened and checked in references/rebuild/INDEPENDENT_VERIFICATION.md")):
        part.addProperty("App::PropertyString", prop, "Review")
        setattr(part, prop, value)
    parent.addObject(part)
    copied = []
    for index, source in enumerate(source_objects):
        obj = assembly.addObject("Part::Feature", f"{key}_Shape_{index:04d}")
        obj.Label = source.Label
        obj.Shape = source.Shape.copy()
        source_placement = getattr(source, 'Placement', App.Placement())
        obj.Placement = placement.multiply(source_placement)
        if hasattr(source, "ViewObject"):
            if hasattr(source.ViewObject, 'ShapeColor') and hasattr(obj.ViewObject, 'ShapeColor'):
                obj.ViewObject.ShapeColor = source.ViewObject.ShapeColor
            if hasattr(source.ViewObject, 'LineColor') and hasattr(obj.ViewObject, 'LineColor'):
                obj.ViewObject.LineColor = source.ViewObject.LineColor
            if hasattr(source.ViewObject, 'LineWidth') and hasattr(obj.ViewObject, 'LineWidth'):
                obj.ViewObject.LineWidth = source.ViewObject.LineWidth
        part.addObject(obj)
        copied.append(obj)
    part.Visibility = visible
    for obj in copied:
        obj.Visibility = visible
    close_doc(source_doc.Name)
    return part, copied

def bbox(objects):
    if not objects:
        return None
    return Part.makeCompound([o.Shape for o in objects]).BoundBox

def save_view(name, view_mode="iso", hide=None):
    hidden = []
    if hide:
        for part in hide:
            if part.Visibility:
                part.Visibility = False
                hidden.append(part)
    view = Gui.activeDocument().activeView()
    if view_mode == "top": view.viewTop()
    elif view_mode == "front": view.viewFront()
    elif view_mode == "rear": view.viewRear()
    else: view.viewAxonometric()
    view.fitAll()
    view.saveImage(str(PRE / f"{name}.png"), 1600, 1100, "Current")
    for part in hidden:
        part.Visibility = True

close_doc("ITX200_VERIFIED_ASSEMBLY_V2")
assembly = App.newDocument("ITX200_VERIFIED_ASSEMBLY_V2")
assembly.Label = "ITX200 verified assembly v2 | canonical rebuilt components"
root = assembly.addObject("App::Part", "VerifiedAssembly")
root.Label = "ITX200 总装 v2 · 已核验独立组件"
root.addProperty("App::PropertyString", "AssemblyStatus", "Review")
root.AssemblyStatus = "Primary assembly from canonical V2 components; exact physical identity remains subject to audit limits"
root.addProperty("App::PropertyString", "VerificationReport", "Review")
root.VerificationReport = "references/rebuild/INDEPENDENT_VERIFICATION.md"
primary_group = assembly.addObject("App::DocumentObjectGroup", "PrimaryComponents")
primary_group.Label = "主配置 · 组件 V2"
root.addObject(primary_group)
hardware_group = assembly.addObject("App::DocumentObjectGroup", "AssemblyHardware")
hardware_group.Label = "装配硬件 · 铜柱、螺丝与扣具（仅总装层）"
root.addObject(hardware_group)
optional_group = assembly.addObject("App::DocumentObjectGroup", "OptionalComponents")
optional_group.Label = "可选组件 · 默认隐藏"
root.addObject(optional_group)

parts = {}
component_shapes = {}
for key, label, path, placement, basis in COMPONENTS:
    only = "CoolerAssembly" if key == "Cooler" else None
    parts[key], component_shapes[key] = copy_component(assembly, primary_group, key, label, path, App.Placement(placement, App.Rotation()), basis, True, only)
for key, label, path, placement, basis in OPTIONAL:
    parts[key], component_shapes[key] = copy_component(assembly, optional_group, key, label, path, App.Placement(placement, App.Rotation()), basis, False)

# Hardware stays in assembly only. Board file remains free of standoffs and screws.
for i, (x, y) in enumerate(((26.1, 29.5), (184.4, 29.5), (26.1, 188.3), (184.4, 188.3)), 1):
    standoff = assembly.addObject("Part::Feature", f"AssemblyStandoff_{i}")
    standoff.Label = f"M3 brass standoff {i}"
    standoff.Shape = Part.makeCylinder(3.0, 6.0, V(x, y, 27.1))
    standoff.ViewObject.ShapeColor = (0.72, 0.48, 0.18)
    hardware_group.addObject(standoff)
    screw = assembly.addObject("Part::Feature", f"AssemblyScrew_{i}")
    screw.Label = f"M3 motherboard screw {i}"
    screw.Shape = Part.makeCylinder(2.0, 1.2, V(x, y, 33.1))
    screw.ViewObject.ShapeColor = (0.65, 0.65, 0.68)
    hardware_group.addObject(screw)

notes = assembly.addObject("App::FeaturePython", "AssemblyNotes")
notes.Label = "READ ME · placement and verification notes"
for key, value in {
    "PrimaryFiles": "; ".join(path for _, _, path, _, _ in COMPONENTS),
    "OptionalFiles": "; ".join(path for _, _, path, _, _ in OPTIONAL),
    "DatumPolicy": "Board lower corner, CPU socket center, CPU IHS, DIMM slot, M-key edge, GPU bracket, cooler contact face, PSU shell and IEC flange are placement datums",
    "KnownLimits": "Riser L is unconfirmed 200 mm estimate. Internal PSU, Colorful card width/height and photo-derived details remain estimates per independent audit.",
    "HardwarePolicy": "Standoffs and screws are owned by VerifiedAssembly/AssemblyHardware only.",
}.items():
    notes.addProperty("App::PropertyString", key, "Review")
    setattr(notes, key, value)

assembly.recompute()
# Shape validity and component bbox report.
report = {"document": assembly.Name, "invalid": [], "components": {}, "bbox_overlap_candidates": []}
for key, objs in component_shapes.items():
    valid = [o for o in objs if not o.Shape.isValid() or o.Shape.isNull()]
    if valid:
        report["invalid"].extend([o.Name for o in valid])
    b = bbox(objs)
    if b:
        report["components"][key] = {"objects": len(objs), "bounds_mm": [b.XMin, b.YMin, b.ZMin, b.XMax, b.YMax, b.ZMax], "visible": parts[key].Visibility}
keys = [item[0] for item in COMPONENTS]
for i, a in enumerate(keys):
    ba = bbox(component_shapes[a])
    if not ba: continue
    for bkey in keys[i+1:]:
        bb = bbox(component_shapes[bkey])
        if bb and min(ba.XMax, bb.XMax) > max(ba.XMin, bb.XMin) and min(ba.YMax, bb.YMax) > max(ba.YMin, bb.YMin) and min(ba.ZMax, bb.ZMax) > max(ba.ZMin, bb.ZMin):
            report["bbox_overlap_candidates"].append([a, bkey])
report["intentional_contacts"] = ["Mainboard-CPU", "CPU-Cooler", "Mainboard-Memory", "Mainboard-M2PM9A1", "GPU-Riser", "PSU-IEC_C14", "Case-all"]
report["unresolved_fit"] = ["Riser local L is an explicit 200 mm estimate and must be matched to the purchased cable before manufacturing", "Cable harnesses are omitted from the clean presentation assembly", "Case/front I/O candidate has no exact vendor mechanical drawing"]

assembly.saveAs(str(OUT))
# Review images with canonical primary visible and optional hidden.
save_view("full_assembly", "iso")
save_view("top_assembly", "top")
save_view("rear_io_assembly", "rear")
save_view("interior_assembly", "iso", [parts["CaseFrontIOFans"]])
save_view("gpu_riser_assembly", "iso", [parts[k] for k in ["CaseFrontIOFans", "Mainboard", "CPU", "Memory", "M2PM9A1", "PSU_FLEX", "IEC_C14", "Cooler"]])
save_view("psu_c14_assembly", "iso", [parts[k] for k in ["CaseFrontIOFans", "Mainboard", "CPU", "Memory", "M2PM9A1", "GPU_GIGABYTE", "Riser", "Cooler"]])
# Reopen saved file and verify all objects survived.
close_doc(assembly.Name)
reopened = App.openDocument(str(OUT))
reopened.recompute()
reopened_shapes = [o for o in reopened.Objects if hasattr(o, "Shape") and not o.Shape.isNull() and o.Shape.Volume > 0]
report["reopened_shape_objects"] = len(reopened_shapes)
report["reopened_invalid"] = [o.Name for o in reopened_shapes if not o.Shape.isValid()]
report["reopened"] = True
REF.joinpath("verified_assembly_v2_validation.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
Gui.activeDocument().activeView().viewAxonometric(); Gui.activeDocument().activeView().fitAll()
print(json.dumps({"output": str(OUT), "report": report}, ensure_ascii=False))
