# -*- coding: utf-8 -*-
"""Split the reviewed ITX200 assembly into component files and rebuild a clean assembly.

This script runs inside FreeCAD. It reads the preserved final snapshot, writes one
file per real component, and writes a new modular assembly. The original final
snapshot is opened read-only by this script and is never saved.
"""

from pathlib import Path
import FreeCAD as App
import Part
from FreeCAD import Vector as V

ROOT = Path(__file__).resolve().parents[1]
FINAL_PATH = ROOT / "cad/final/ITX200_Fit_AORUS_REAL_ASTRA_FINAL.FCStd"
COOLER_PATH = ROOT / "cad/components/ID_COOLING_IS_53_XT_BLACK.FCStd"
COMPONENT_DIR = ROOT / "cad/components/modular"
ASSEMBLY_PATH = ROOT / "cad/final/ITX200_MODULAR_ASSEMBLY.FCStd"
COMPONENT_DIR.mkdir(parents=True, exist_ok=True)


def close_if_open(name):
    try:
        document = App.getDocument(name)
    except Exception:
        document = None
    if document is not None:
        App.closeDocument(name)


def children_with_shapes(obj):
    children = getattr(obj, "Group", None)
    if children:
        result = []
        for child in children:
            result.extend(children_with_shapes(child))
        return result
    shape = getattr(obj, "Shape", None)
    if shape is not None and not shape.isNull() and shape.Volume > 0:
        return [obj]
    return []


def roots_leaves(doc, roots):
    result = []
    for name in roots:
        obj = doc.getObject(name)
        if obj is not None:
            result.extend(children_with_shapes(obj))
    return result


def bounds_of(objects):
    boxes = [obj.Shape.BoundBox for obj in objects]
    if not boxes:
        raise RuntimeError("No shape objects found")
    return (
        min(box.XMin for box in boxes),
        min(box.YMin for box in boxes),
        min(box.ZMin for box in boxes),
        max(box.XMax for box in boxes),
        max(box.YMax for box in boxes),
        max(box.ZMax for box in boxes),
    )


def add_metadata(obj, label, source_file, component_name):
    obj.Label = label
    obj.addProperty("App::PropertyString", "ComponentName", "Module")
    obj.ComponentName = component_name
    obj.addProperty("App::PropertyString", "SourceFile", "Module")
    obj.SourceFile = str(source_file.relative_to(ROOT))
    obj.addProperty("App::PropertyString", "SourceGroups", "Module")
    obj.SourceGroups = label


def copy_leaf(target_parent, source, index, placement=None):
    name = "%s_%04d" % (source.Name, index)
    obj = target_parent.Document.addObject("Part::Feature", name)
    obj.Label = source.Label
    obj.Shape = source.Shape.copy()
    obj.Placement = source.Placement if placement is None else placement
    view = obj.ViewObject
    source_view = getattr(source, "ViewObject", None)
    if source_view is not None:
        view.ShapeColor = source_view.ShapeColor
        view.LineColor = source_view.LineColor
        view.DisplayMode = source_view.DisplayMode
        view.LineWidth = source_view.LineWidth
    target_parent.addObject(obj)
    return obj


def new_component(name, label, source_doc, roots, source_file, transform=None):
    close_if_open(name)
    doc = App.newDocument(name)
    root = doc.addObject("App::Part", "Component")
    add_metadata(root, label, source_file, name)
    leaves = roots_leaves(source_doc, roots)
    for index, source in enumerate(leaves):
        placement = source.Placement
        if transform is not None:
            placement = transform.multiply(placement)
        copy_leaf(root, source, index, placement)
    doc.recompute()
    doc.saveAs(str(COMPONENT_DIR / (name + ".FCStd")))
    return doc, root, leaves


def assembly_part(doc, name, label, source_file, source_groups):
    part = doc.addObject("App::Part", name)
    part.Label = label
    part.addProperty("App::PropertyString", "ComponentName", "Module")
    part.ComponentName = name
    part.addProperty("App::PropertyString", "SourceFile", "Module")
    part.SourceFile = str(source_file.relative_to(ROOT))
    part.addProperty("App::PropertyString", "SourceGroups", "Module")
    part.SourceGroups = ", ".join(source_groups)
    return part


def copy_into_assembly(parent, leaves, start_index=0, transform=None):
    for index, source in enumerate(leaves, start_index):
        placement = source.Placement
        if transform is not None:
            placement = transform.multiply(placement)
        copy_leaf(parent, source, index, placement)
    return start_index + len(leaves)


def translation_for(source_objects, target_objects):
    source_bounds = bounds_of(source_objects)
    target_bounds = bounds_of(target_objects)
    source_center = V(
        (source_bounds[0] + source_bounds[3]) / 2,
        (source_bounds[1] + source_bounds[4]) / 2,
        (source_bounds[2] + source_bounds[5]) / 2,
    )
    target_center = V(
        (target_bounds[0] + target_bounds[3]) / 2,
        (target_bounds[1] + target_bounds[4]) / 2,
        (target_bounds[2] + target_bounds[5]) / 2,
    )
    return App.Placement(target_center - source_center, App.Rotation())


final_name = "ITX200_Fit_AORUS_REAL_ASTRA_FINAL"
final_doc = App.getDocument(final_name)
if final_doc is None:
    final_doc = App.openDocument(str(FINAL_PATH))

cooler_name = "ID_COOLING_IS_53_XT_BLACK"
cooler_doc = App.getDocument(cooler_name)
if cooler_doc is None:
    cooler_doc = App.openDocument(str(COOLER_PATH))

module_specs = [
    ("ITX200_Module_Case", "Case and frame", ["AssemblyFrame", "AstraCaseRefined"], FINAL_PATH),
    ("ITX200_Module_Mainboard", "Mainboard with armor and rear I/O", [
        "Mainboard", "BoardBack", "VRMArmor", "PCHBaseSink", "PCHArmor", "PCHRotor", "RearIO"
    ], FINAL_PATH),
    ("ITX200_Module_GPU", "GPU real Astra", ["GPURealAstra"], FINAL_PATH),
    ("ITX200_Module_PSU", "PSU housing and wiring", ["PSUWiringASTRA"], FINAL_PATH),
    ("ITX200_Module_Riser", "PCIe riser", ["AstraRiserRefined"], FINAL_PATH),
    ("ITX200_Module_CPU", "Ryzen CPU reference", ["AstraRyzen5800X"], FINAL_PATH),
    ("ITX200_Module_FrontIO", "Front power key and USB", ["PowerKey", "USBFront"], FINAL_PATH),
]

created = {}
for name, label, roots, path in module_specs:
    created[name] = new_component(name, label, final_doc, roots, path)

# The new official cooler remains canonical and centred in its own standalone file.
cooler_leaves = roots_leaves(cooler_doc, ["CoolerAssembly"])
old_cooler_leaves = roots_leaves(final_doc, ["CoolerRealKit"])
cooler_placement = translation_for(cooler_leaves, old_cooler_leaves)

close_if_open("ITX200_Modular_Assembly")
assembly = App.newDocument("ITX200_Modular_Assembly")
assembly_root = assembly.addObject("App::Part", "ModularAssembly")
assembly_root.Label = "ITX200 modular assembly | independent component modules"
assembly_root.addProperty("App::PropertyString", "AssemblyPurpose", "Module")
assembly_root.AssemblyPurpose = "Clean review assembly built from independent component files"
assembly_root.addProperty("App::PropertyString", "OriginalSnapshot", "Module")
assembly_root.OriginalSnapshot = str(FINAL_PATH.relative_to(ROOT))

assembly_modules = []
for name, label, roots, path in module_specs:
    leaves = roots_leaves(final_doc, roots)
    part = assembly_part(assembly, name, label, path, roots)
    assembly_root.addObject(part)
    copy_into_assembly(part, leaves)
    assembly_modules.append((name, len(leaves)))

cooler_part = assembly_part(
    assembly,
    "ITX200_Module_Cooler",
    "ID-COOLING IS-53-XT BLACK | new official-spec cooler",
    COOLER_PATH,
    ["CoolerAssembly"],
)
assembly_root.addObject(cooler_part)
copy_into_assembly(cooler_part, cooler_leaves, transform=cooler_placement)
assembly_modules.append(("ITX200_Module_Cooler", len(cooler_leaves)))

notes = assembly.addObject("App::FeaturePython", "AssemblyNotes")
notes.Label = "READ ME | modular assembly sources"
for key, value in {
    "ComponentDirectory": str(COMPONENT_DIR.relative_to(ROOT)),
    "CoolerSource": str(COOLER_PATH.relative_to(ROOT)),
    "OriginalFinalPreserved": str(FINAL_PATH.relative_to(ROOT)),
    "ComponentModules": ", ".join("%s=%d shapes" % item for item in assembly_modules),
    "CoolerPlacement": "Translated from centred standalone cooler to the previous CoolerRealKit envelope centre",
}.items():
    notes.addProperty("App::PropertyString", key, "Module")
    setattr(notes, key, value)

assembly.recompute()
assembly.saveAs(str(ASSEMBLY_PATH))

readme_path = COMPONENT_DIR / "README.md"
if not readme_path.exists():
    readme_path.write_text(
        "# ITX200 modular components\n\n"
        "The component files in this directory are independent copies of the reviewed final snapshot. "
        "The unified assembly is `cad/final/ITX200_MODULAR_ASSEMBLY.FCStd`. The new official-spec cooler "
        "remains in `cad/components/ID_COOLING_IS_53_XT_BLACK.FCStd` and is included as the cooler module.\n",
        encoding="utf-8",
    )
print("Created modular assembly", ASSEMBLY_PATH)
print("Modules", assembly_modules)
