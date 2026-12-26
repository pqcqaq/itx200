# -*- coding: utf-8 -*-
"""Build and audit the installed ITX200 V3 assembly in FreeCAD GUI."""
from pathlib import Path
import json
import math
import FreeCAD as App
import FreeCADGui as Gui
import Part
from FreeCAD import Vector as V

ROOT = Path(r'E:/Projects/itx200')
OUT = ROOT / 'cad/final/ITX200_VERIFIED_ASSEMBLY_V3.FCStd'
PRE = ROOT / 'previews/assembly_v3'
REF = ROOT / 'references/rebuild'
PRE.mkdir(parents=True, exist_ok=True)

COMPONENTS = [
    ('CaseFrontIOFans', 'Case, front I/O and thin removable fans', 'cad/components/rebuilt/ITX200_Case_FrontIO_Fans_REBUILT.FCStd', 'RebuiltCaseAssembly', V(0, 0, 0), App.Rotation(), 'Case frame origin; final 80 x 80 x 15 fan source'),
    ('Mainboard', 'X570 I AORUS PRO WIFI rebuilt board', 'cad/components/rebuilt/ITX200_REBUILT_MAINBOARD.FCStd', 'Mainboard', V(20.5, 23.9, 33.1), App.Rotation(), 'Board mounting and rear I/O datum'),
    ('CPU', 'AMD Ryzen 7 5800X', 'cad/components/rebuilt/ITX200_REBUILT_CPU_RYZEN7_5800X.FCStd', 'CPU', V(86.5, 76.9, 39.95), App.Rotation(), 'World AM4 socket center (106.5,96.9); IHS top Z=43.65'),
    ('Memory', 'Kingston FURY Beast DDR4 2 x 8 GB', 'cad/components/rebuilt/ITX200_REBUILT_DDR4_MEMORY.FCStd', 'MemoryKit', V(166.1, 40.9, 38.1), App.Rotation(), 'DIMM slot contact and centerline datums'),
    ('M2PM9A1', 'Samsung PM9A1 M.2 2280', 'cad/components/rebuilt/ITX200_REBUILT_M2_2280.FCStd', 'M2_2280', V(132, 70, 50), App.Rotation(), 'M-key and retention axis review placement'),
    ('GPU_GIGABYTE', 'GIGABYTE GV-N4060OC-8GL OEM fan', 'cad/components/rebuilt/ITX200_GPU_ASTRA_V2.FCStd', 'GVN4060OC8GL', V(19.5, 184, 34.7), App.Rotation(V(0,0,1), V(0,-1,0), V(1,0,0), 'ZXY'), 'Rear bracket at Y=2..4.2; GPU edge connects to riser male'),
    ('PSU_FLEX', 'FLEX-ATX PSU Astra V2 with integrated C14', 'cad/components/rebuilt/ITX200_PSU_ASTRA_V2.FCStd', 'PSU_Assembly', V(112, 45, 56.5), App.Rotation(), 'C14 flange faces front panel; PSU bay fit still datum-dependent'),
    ('Cooler', 'ID-COOLING IS-53-XT BLACK', 'cad/components/ID_COOLING_IS_53_XT_BLACK.FCStd', 'CoolerAssembly', V(106.5, 96.9, 43.65), App.Rotation(), 'Centered on world AM4 socket; contact face at CPU IHS Z=43.65'),
]
GPU_ROTATION = COMPONENTS[5][6]
GPU_TRANSLATION = COMPONENTS[5][4]
RISER_FEMALE_ROTATION = App.Rotation(V(0,1,0), V(0,0,1), V(1,0,0), 'ZXY')
RISER_MALE_ROTATION = RISER_FEMALE_ROTATION
RISER_FEMALE_TRANSLATION = V(41.5, 103.4, 40.9)
# Male fingers meet the GPU contact pads at the shifted GPU endpoint.
RISER_MALE_TRANSLATION = V(19.76, 92.375, -154.95)
RISER_L_SOURCE_ESTIMATE_MM = 200.0


def close_doc(name):
    if App.getDocument(name):
        App.closeDocument(name)


def shape_leaves(obj):
    children = getattr(obj, 'Group', None) or []
    if children:
        out = []
        for child in children:
            out.extend(shape_leaves(child))
        return out
    shape = getattr(obj, 'Shape', None)
    if shape is not None and not shape.isNull() and shape.Volume > 0:
        return [obj]
    return []


def placed_shape(obj, transform):
    copied = obj.Shape.copy()
    copied.Placement = transform.multiply(getattr(obj, 'Placement', App.Placement()))
    return copied


def copy_component(doc, parent, key, label, relpath, root_name, translation, rotation, basis):
    src = App.openDocument(str(ROOT / relpath))
    root = src.getObject(root_name)
    if root is None:
        raise RuntimeError(f'Missing source root {root_name} in {relpath}')
    leaves = shape_leaves(root)
    if not leaves:
        raise RuntimeError(f'No nonempty shape leaves in {relpath}:{root_name}')
    transform = App.Placement(translation, rotation)
    part = doc.addObject('App::Part', key)
    part.Label = label
    parent.addObject(part)
    for prop, value in [('SourceFile', relpath), ('SourceRoot', root_name), ('PlacementBasis', basis), ('VerificationStatus', 'Copied from canonical source; reopened assembly audit pending')]:
        part.addProperty('App::PropertyString', prop, 'Review')
        setattr(part, prop, value)
    copied = []
    for index, source in enumerate(leaves):
        feature = doc.addObject('Part::Feature', f'{key}_Shape_{index:04d}')
        feature.Label = source.Label
        feature.Shape = source.Shape.copy()
        feature.Placement = transform.multiply(getattr(source, 'Placement', App.Placement()))
        if hasattr(source, 'ViewObject') and hasattr(source.ViewObject, 'ShapeColor'):
            feature.ViewObject.ShapeColor = source.ViewObject.ShapeColor
        part.addObject(feature)
        copied.append(feature)
    close_doc(src.Name)
    return part, copied


def make_ribbon(doc, parent, number, y_offset, width):
    cy = 103.4 + y_offset
    ey = 92.7 + y_offset
    points = [V(46.5, cy, 52.9), V(43, cy, 52), V(20.5, cy, 52), V(20.5, cy, 10)]
    center = V(38.5, cy - 5.35, 10)
    for index in range(1, 13):
        angle = math.pi + (9.79 - math.pi) * index / 12
        points.append(V(center.x + 18 * math.cos(angle), center.y + 12 * math.sin(angle), 10))
    points.append(V(21.5, ey, 29.25))
    curve = Part.BSplineCurve()
    curve.interpolate(points)
    path = Part.Wire(curve.toShape())
    tangent = points[1] - points[0]
    tangent.normalize()
    wide_axis = V(0, 1, 0)
    wide_axis = wide_axis - tangent * wide_axis.dot(tangent)
    wide_axis.normalize()
    thin_axis = tangent.cross(wide_axis)
    thin_axis.normalize()
    center_point = points[0]
    half_width = width / 2
    half_thickness = 0.3
    vertices = [
        center_point - wide_axis * half_width - thin_axis * half_thickness,
        center_point + wide_axis * half_width - thin_axis * half_thickness,
        center_point + wide_axis * half_width + thin_axis * half_thickness,
        center_point - wide_axis * half_width + thin_axis * half_thickness,
        center_point - wide_axis * half_width - thin_axis * half_thickness,
    ]
    profile = Part.Wire(Part.makePolygon(vertices).Edges)
    shape = path.makePipeShell([profile], True, False)
    feature = doc.addObject('Part::Feature', f'RiserRibbon_{number}')
    feature.Label = f'Curved flat ribbon group {number} | routed slack estimate'
    feature.Shape = shape
    feature.ViewObject.ShapeColor = (0.11, 0.26 + number * 0.08, 0.72)
    parent.addObject(feature)
    return feature, curve.length()


def component_shapes(part):
    return [obj for obj in part.Group if hasattr(obj, 'Shape') and not obj.Shape.isNull() and obj.Shape.Volume > 0]


def component_compound(part):
    return Part.makeCompound([placed_shape(obj, App.Placement()) for obj in component_shapes(part)])


def audit(doc, parts, report):
    report['invalid_shapes'] = []
    report['components'] = {}
    report['pairs'] = []
    report['accidental_overlaps'] = []
    compounds = {}
    for key, part in parts.items():
        objs = component_shapes(part)
        invalid = [obj.Name for obj in objs if obj.Shape.isNull() or not obj.Shape.isValid()]
        report['invalid_shapes'].extend(invalid)
        compound = component_compound(part)
        compounds[key] = compound
        box = compound.BoundBox
        report['components'][key] = {'objects': len(objs), 'bounds_mm': [box.XMin, box.YMin, box.ZMin, box.XMax, box.YMax, box.ZMax]}
    intended = {
        frozenset(('Mainboard', 'CPU')), frozenset(('CPU', 'Cooler')),
        frozenset(('Mainboard', 'Memory')), frozenset(('Mainboard', 'M2PM9A1')),
        frozenset(('Mainboard', 'RiserInstalled')), frozenset(('GPU_GIGABYTE', 'RiserInstalled')),
        frozenset(('PSU_FLEX', 'CaseFrontIOFans')),
    }
    keys = list(compounds)
    for index, first in enumerate(keys):
        first_box = compounds[first].BoundBox
        for second in keys[index + 1:]:
            second_box = compounds[second].BoundBox
            candidate = (min(first_box.XMax, second_box.XMax) > max(first_box.XMin, second_box.XMin) and
                         min(first_box.YMax, second_box.YMax) > max(first_box.YMin, second_box.YMin) and
                         min(first_box.ZMax, second_box.ZMax) > max(first_box.ZMin, second_box.ZMin))
            if not candidate:
                continue
            volume = compounds[first].common(compounds[second]).Volume
            intentional = frozenset((first, second)) in intended
            item = {'a': first, 'b': second, 'aabb_candidate': True, 'intersection_volume_mm3': round(volume, 6), 'intentional_contact_pair': intentional}
            report['pairs'].append(item)
            if volume > 0.01 and not intentional:
                report['accidental_overlaps'].append(item)
    report['audit_passed'] = not report['invalid_shapes'] and not report['accidental_overlaps']


close_doc('ITX200_VERIFIED_ASSEMBLY_V3')
doc = App.newDocument('ITX200_VERIFIED_ASSEMBLY_V3')
doc.Label = 'ITX200 verified installed assembly V3'
root = doc.addObject('App::Part', 'VerifiedAssembly')
root.Label = 'ITX200 installed assembly V3'
primary = doc.addObject('App::DocumentObjectGroup', 'PrimaryComponents')
primary.Label = 'Canonical installed components'
root.addObject(primary)
riser_group = doc.addObject('App::Part', 'RiserInstalled')
riser_group.Label = 'GIGA-MEGA riser | installed endpoints and curved ribbons'
root.addObject(riser_group)
parts = {}

for key, label, path, source_root, translation, rotation, basis in COMPONENTS:
    parts[key], _ = copy_component(doc, primary, key, label, path, source_root, translation, rotation, basis)

# The frozen case source has no PCIe rear slot cutout. Derive the opening from the transformed GPU bracket outline.
case_part = parts['CaseFrontIOFans']
rear_panel = next((obj for obj in component_shapes(case_part) if obj.Label == 'Rear panel'), None)
if rear_panel is None:
    raise RuntimeError('Case source has no Rear panel shape')
rear_slot = Part.makeBox(40.4, 3.02, 69.2, V(19.3, -0.01, 34.6))
rear_panel.Shape = rear_panel.Shape.cut(rear_slot)

riser_src = App.openDocument(str(ROOT / 'cad/components/rebuilt/ITX200_RISER_ASTRA_V2.FCStd'))
for source_group, key, label, transform in [
    ('FemaleSlot', 'RiserFemale', 'Riser female endpoint | motherboard PCIe slot', App.Placement(RISER_FEMALE_TRANSLATION, RISER_FEMALE_ROTATION)),
    ('MaleEdgeCard', 'RiserMale', 'Riser male endpoint | GPU edge connector', App.Placement(RISER_MALE_TRANSLATION, RISER_MALE_ROTATION)),
]:
    for index, source in enumerate(shape_leaves(riser_src.getObject(source_group))):
        obj = doc.addObject('Part::Feature', f'{key}_{index:03d}')
        obj.Label = f'{label} | {source.Label}'
        obj.Shape = source.Shape.copy()
        obj.Placement = transform.multiply(getattr(source, 'Placement', App.Placement()))
        if hasattr(source, 'ViewObject') and hasattr(source.ViewObject, 'ShapeColor'):
            obj.ViewObject.ShapeColor = source.ViewObject.ShapeColor
        riser_group.addObject(obj)
close_doc(riser_src.Name)

ribbon_lengths = []
for number, (offset, width) in enumerate([(-39, 8), (0, 28), (39, 28)], 1):
    ribbon, length = make_ribbon(doc, riser_group, number, offset, width)
    ribbon_lengths.append(round(length, 3))
parts['RiserInstalled'] = riser_group

notes = doc.addObject('App::FeaturePython', 'AssemblyNotes')
notes.Label = 'V3 placement and verification notes'
root.addObject(notes)
for name, value in {
    'GPUPlacement': 'GPU occupies the corridor between side fans and CPU cooler; edge connects to riser male endpoint.',
    'RiserSourceSpan': 'L=200 mm is unconfirmed. Curved assembly ribbons are explicitly modeled as slack loops.',
    'RiserModeledPathLengths': ', '.join(str(value) for value in ribbon_lengths) + ' mm',
    'PSUC14': 'C14 is integrated in PSU_Assembly; no standalone IEC C14 component is included.',
    'CPUCoolerFan': 'Original ID-COOLING seven-blade fan is retained through CoolerAssembly.',
    'CaseRearSlot': 'Assembly-level PCIe bracket clearance cut from the rear panel because the source case has no rear slot opening.',
    'KnownSourceLimits': 'Riser L is unconfirmed. Case rear slot and PSU bay placement require review against physical case openings.',
}.items():
    notes.addProperty('App::PropertyString', name, 'Review')
    setattr(notes, name, value)

doc.recompute()
report = {
    'document': doc.Name,
    'source_files': {key: path for key, label, path, source_root, translation, rotation, basis in COMPONENTS},
    'transforms': {key: {'translation_mm': [translation.x, translation.y, translation.z], 'rotation_quaternion': list(rotation.Q), 'basis': basis} for key, label, path, source_root, translation, rotation, basis in COMPONENTS},
    'gpu_finger_center_world_mm': [22.3, 92.7, 40.3],
    'board_slot_center_world_mm': [46.5, 103.4, 40.9],
    'riser_source_L_estimate_mm': RISER_L_SOURCE_ESTIMATE_MM,
    'riser_modeled_path_lengths_mm': ribbon_lengths,
    'case_rear_slot_cutout_mm': {'x': [19.3, 59.7], 'y': [-0.01, 3.01], 'z': [34.6, 103.8]},
    'intentional_contacts': ['Mainboard-CPU', 'CPU-Cooler', 'Mainboard-Memory', 'Mainboard-M2PM9A1', 'Mainboard-RiserInstalled', 'GPU_GIGABYTE-RiserInstalled', 'PSU_FLEX-CaseFrontIOFans'],
}

doc.recompute()
doc.saveAs(str(OUT))
close_doc(doc.Name)
reopened = App.openDocument(str(OUT))
reopened.recompute()
parts = {key: reopened.getObject(key) for key, *_ in COMPONENTS}
parts['RiserInstalled'] = reopened.getObject('RiserInstalled')
audit(reopened, parts, report)
report['reopened'] = True
report['reopened_shape_objects'] = len([obj for obj in reopened.Objects if hasattr(obj, 'Shape') and not obj.Shape.isNull() and obj.Shape.Volume > 0])

# Capture all views from the reopened saved assembly.
all_parts = [reopened.getObject(key) for key, *_ in COMPONENTS] + [reopened.getObject('RiserInstalled')]
def screenshot(name, visible, view_name='Isometric'):
    for item in all_parts:
        item.Visibility = item in visible
    view = Gui.activeDocument().activeView()
    {'Isometric': view.viewAxonometric, 'Top': view.viewTop, 'Front': view.viewFront, 'Rear': view.viewRear}.get(view_name, view.viewAxonometric)()
    view.fitAll()
    view.saveImage(str(PRE / f'{name}.png'), 1600, 1100, 'Current')

screenshot('assembled_isometric', all_parts)
screenshot('assembled_top', all_parts, 'Top')
screenshot('assembled_rear', all_parts, 'Rear')
screenshot('assembled_interior', [reopened.getObject(k) for k in ['Mainboard', 'CPU', 'Memory', 'M2PM9A1', 'GPU_GIGABYTE', 'PSU_FLEX', 'Cooler', 'RiserInstalled']])
screenshot('gpu_edge_riser', [reopened.getObject(k) for k in ['Mainboard', 'GPU_GIGABYTE', 'RiserInstalled']])
screenshot('cpu_cooler', [reopened.getObject(k) for k in ['Mainboard', 'CPU', 'Cooler']])
screenshot('c14_fan_front', [reopened.getObject(k) for k in ['CaseFrontIOFans', 'PSU_FLEX']], 'Front')
for key, *_ in COMPONENTS:
    screenshot(f'part_{key.lower()}', [reopened.getObject(key)])

REF.joinpath('assembly_v3_validation.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
REF.joinpath('ASSEMBLY_V3_REVIEW.md').write_text(
    '# ITX200 verified assembly V3\n\n'
    'This file records the installed canonical components, transformed datums, reopened solid validity and OpenCascade intersection volumes. '
    'The 200 mm riser span remains an unconfirmed estimate. The assembly adds a PCIe bracket opening because the case source has no rear slot cutout. '
    'The validation report lists every broad-phase candidate pair and its measured `common().Volume`; any accidental overlap above 0.01 mm³ is marked as a failure.\n',
    encoding='utf-8')
print(json.dumps(report, indent=2))
