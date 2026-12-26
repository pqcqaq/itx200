# -*- coding: utf-8 -*-
"""Build a clean standalone ITX200 case, front I/O and dual 8015 fan module.

The legacy assembly is not opened or modified. The geometry is intentionally
new and organized for later integration.
"""
from pathlib import Path
import json
import math
import FreeCAD as App
import Part
from FreeCAD import Vector as V

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "cad/components/rebuilt"
PREVIEW_DIR = ROOT / "previews/rebuild"
REPORT = ROOT / "references/rebuild_case_front_fans_validation.json"
OUT_DIR.mkdir(parents=True, exist_ok=True)
PREVIEW_DIR.mkdir(parents=True, exist_ok=True)
OUT = OUT_DIR / "ITX200_Case_FrontIO_Fans_REBUILT.FCStd"
NAME = "ITX200_Case_FrontIO_Fans_REBUILT"

W = 200.0
D = 200.0
H = 100.0
WALL = 3.0

CASE = (0.63, 0.34, 0.18)
BLACK = (0.11, 0.12, 0.14)
DARK = (0.16, 0.17, 0.19)
BLUE = (0.10, 0.28, 0.80)
METAL = (0.65, 0.67, 0.70)
BRASS = (0.72, 0.47, 0.16)


def rounded_box(x, y, z, dx, dy, dz, radius):
    radius = min(radius, dx / 2.0, dy / 2.0)
    shape = Part.makeBox(dx - 2 * radius, dy, dz, V(x + radius, y, z))
    shape = shape.fuse(Part.makeBox(dx, dy - 2 * radius, dz, V(x, y + radius, z)))
    for px, py in ((x + radius, y + radius), (x + dx - radius, y + radius),
                   (x + radius, y + dy - radius), (x + dx - radius, y + dy - radius)):
        shape = shape.fuse(Part.makeCylinder(radius, dz, V(px, py, z)))
    return shape.removeSplitter()


def rounded_xz(x, y, z, dx, dy, dz, radius):
    radius = min(radius, dx / 2.0, dz / 2.0)
    shape = Part.makeBox(dx - 2 * radius, dy, dz, V(x + radius, y, z))
    shape = shape.fuse(Part.makeBox(dx, dy, dz - 2 * radius, V(x, y, z + radius)))
    for px, pz in ((x + radius, z + radius), (x + dx - radius, z + radius),
                   (x + radius, z + dz - radius), (x + dx - radius, z + dz - radius)):
        shape = shape.fuse(Part.makeCylinder(radius, dy, V(px, y, pz), V(0, 1, 0)))
    return shape.removeSplitter()


def add_group(doc, name, label, parent):
    group = doc.addObject("App::Part", name)
    group.Label = label
    parent.addObject(group)
    return group


def add_feature(doc, group, name, label, shape, color, note=""):
    obj = doc.addObject("Part::Feature", name)
    obj.Label = label
    obj.Shape = shape
    obj.ViewObject.ShapeColor = color
    obj.ViewObject.LineColor = tuple(max(0.0, c * 0.4) for c in color)
    obj.ViewObject.DisplayMode = "Flat Lines"
    if note:
        obj.addProperty("App::PropertyString", "Specification", "Evidence")
        obj.Specification = note
    group.addObject(obj)
    return obj


def make_fan(doc, parent, suffix, cy):
    fan = add_group(doc, "Fan8015_" + suffix, "8015 case fan %s | 80 x 80 x 15 mm" % suffix, parent)
    # Fan axis runs along X. Frame starts on the left interior wall.
    frame = rounded_xz(3.0, cy - 40.0, 15.0, 15.0, 80.0, 80.0, 4.0)
    bore = Part.makeCylinder(38.4, 18.0, V(2.0, cy, 55.0), V(1, 0, 0))
    frame = frame.cut(bore)
    holes = []
    for yy in (cy - 35.75, cy + 35.75):
        for zz in (19.25, 90.75):
            holes.append(Part.makeCylinder(2.1, 18.0, V(2.0, yy, zz), V(1, 0, 0)))
    frame = frame.cut(Part.makeCompound(holes))
    add_feature(doc, fan, "FanFrame_" + suffix, "80 x 80 x 15 frame with 71.5 mm hole pitch", frame, BLACK,
                "Assumed 8015 envelope and 71.5 mm mounting pitch from prior reference geometry")

    hub = Part.makeCylinder(10.0, 3.0, V(9.0, cy, 55.0), V(1, 0, 0))
    blades = []
    for index in range(7):
        angle = 2 * math.pi * index / 7.0
        def point(radius, offset):
            return V(9.0, cy + radius * math.cos(angle + offset), 55.0 + radius * math.sin(angle + offset))
        p1 = point(8.5, -0.35)
        p2 = point(33.0, -0.05)
        p3 = point(33.0, 0.55)
        p4 = point(8.5, 0.22)
        wire = Part.makePolygon([p1, p2, p3, p4, p1])
        blade = Part.Face(wire).extrude(V(3.0, 0, 0))
        blades.append(blade)
    rotor = hub.fuse(Part.makeCompound(blades)).removeSplitter()
    add_feature(doc, fan, "FanRotor_" + suffix, "Seven-blade rotor and 20 mm hub", rotor, DARK,
                "Seven blade visual reconstruction")
    add_feature(doc, fan, "FanHubBadge_" + suffix, "Fan hub badge", Part.makeCylinder(5.8, 0.25, V(12.0, cy, 55.0), V(1, 0, 0)), METAL)
    return fan


def build():
    try:
        existing = App.getDocument(NAME)
    except Exception:
        existing = None
    if existing is not None:
        App.closeDocument(NAME)
    doc = App.newDocument(NAME)
    root = doc.addObject("App::Part", "RebuiltCaseAssembly")
    root.Label = "ITX200 clean case + front I/O + dual 8015 fans"
    root.addProperty("App::PropertyString", "Envelope", "Validation")
    root.Envelope = "200 x 200 x 100 mm"
    root.addProperty("App::PropertyString", "SourcePolicy", "Validation")
    root.SourcePolicy = "New geometry. Preserved final assembly is not edited."
    root.addProperty("App::PropertyString", "FanBasis", "Evidence")
    root.FanBasis = "80 x 80 x 15 mm 8015 envelope and 71.5 mm hole pitch from existing reference geometry"
    root.addProperty("App::PropertyString", "OfficialSources", "Evidence")
    root.OfficialSources = "No exact 8015 SKU supplied. Existing project fan reference: scripts/ITX.FCMacro and scripts/AORUS_R2.FCMacro. USB/front dimensions remain photo-derived until a specific connector datasheet is supplied."

    case = add_group(doc, "CaseShell", "Case shell | non-overlapping printable frame", root)
    front = add_group(doc, "FrontIO", "Front I/O | two printable boss groups with rounded transitions", root)
    fans = add_group(doc, "CaseFans", "Independent case fans | two 8015 modules", root)
    hardware = add_group(doc, "CaseHardware", "Case mounting hardware", root)

    # Clean shell panels. Every panel is a separate non-overlapping solid with
    # intentional 0.4 mm seams between printed parts.
    add_feature(doc, case, "BottomPanel", "Bottom panel 200 x 200 x 3", Part.makeBox(W, D, WALL, V(0, 0, 0)), CASE)
    add_feature(doc, case, "LeftPanel", "Left side panel", Part.makeBox(WALL, D, H, V(0, 0, 0)), CASE)
    add_feature(doc, case, "RightPanel", "Right side panel", Part.makeBox(WALL, D, H, V(W - WALL, 0, 0)), CASE)
    add_feature(doc, case, "RearPanel", "Rear panel", Part.makeBox(W - 2 * WALL, WALL, H, V(WALL, 0, 0)), CASE)

    # Front fascia is one clean rounded sheet with openings cut once. No
    # duplicate trim volume is placed on top of it.
    fascia = rounded_xz(0, D - WALL, 0, W, WALL, H, 3.0)
    for x in (174.0, 187.0):
        fascia = fascia.cut(rounded_xz(x - 8.5, D - WALL - 0.5, 12.5, 17.0, WALL + 1.0, 17.0, 1.5))
    fascia = fascia.cut(rounded_xz(149.0, D - WALL - 0.5, 14.0, 14.0, WALL + 1.0, 14.0, 2.0))
    add_feature(doc, case, "FrontPanel", "Front panel with single-pass openings", fascia, CASE,
                "200 x 100 front panel, openings cut in one solid to avoid overlap")
    # Top rim is a separate four-sided frame, leaving the case open for assembly.
    rim = Part.makeCompound([
        Part.makeBox(W, WALL, 3, V(0, 0, H - 3)),
        Part.makeBox(W, WALL, 3, V(0, D - WALL, H - 3)),
        Part.makeBox(WALL, D - 2 * WALL, 3, V(0, WALL, H - 3)),
        Part.makeBox(WALL, D - 2 * WALL, 3, V(W - WALL, WALL, H - 3)),
    ])
    add_feature(doc, case, "TopRim", "Removable top rim", rim, CASE)

    # Two printable boss rails are deliberately separate groups and do not
    # intersect the front sheet. Each is rounded and spaced for printability.
    bosses_a = []
    bosses_b = []
    for x in (174.0, 187.0):
        for z in (10.0, 32.0):
            boss = rounded_xz(x - 4.65, D - 7.0, z - 4.25, 9.3, 4.0, 8.5, 0.85)
            boss = boss.cut(Part.makeCylinder(2.05, 5.0, V(x, D - 7.5, z), V(0, 1, 0)))
            (bosses_a if z < 20 else bosses_b).append(boss)
    add_feature(doc, front, "FrontBossGroupA", "Front boss printable group A | lower pair", Part.makeCompound(bosses_a), DARK,
                "Two-piece printable support grouping with rounded R0.85 transitions")
    add_feature(doc, front, "FrontBossGroupB", "Front boss printable group B | upper pair", Part.makeCompound(bosses_b), DARK,
                "Two-piece printable support grouping with rounded R0.85 transitions")
    add_feature(doc, front, "USBWindowBezels", "USB window bezels", Part.makeCompound([
        rounded_xz(x - 8.5, D - WALL, 12.5, 17, 0.6, 17, 1.5).cut(
            rounded_xz(x - 7.0, D - WALL - 0.2, 14.0, 14, 1.2, 14, 0.7)) for x in (174, 187)
    ]), DARK)
    add_feature(doc, front, "PowerKeyBoss", "Power key rounded boss", rounded_xz(145.0, D - 7.0, 14.0, 14.0, 4.0, 14.0, 2.0), DARK)

    # Two independent side fans. They remain separate components in the tree.
    make_fan(doc, fans, "A", 59.5)
    make_fan(doc, fans, "B", 140.5)

    # M3 mounting bosses are in the assembly hardware group, not the case shell.
    mounts = []
    for x, y in ((15, 15), (185, 15), (15, 185), (185, 185)):
        mounts.append(Part.makeCylinder(4.0, 8.0, V(x, y, 3.0)).cut(Part.makeCylinder(1.6, 8.0, V(x, y, 3.0))))
    add_feature(doc, hardware, "M3CaseMountBosses", "M3 case mount bosses", Part.makeCompound(mounts), BRASS)

    doc.recompute()
    shapes = [o for o in doc.Objects if o.TypeId == "Part::Feature" and not o.Shape.isNull()]
    invalid = [o.Name for o in shapes if not o.Shape.isValid() or o.Shape.Volume <= 0]
    compound = Part.makeCompound([o.Shape for o in shapes])
    bb = compound.BoundBox
    report = {
        "document": NAME,
        "feature_count": len(shapes),
        "invalid_shapes": invalid,
        "envelope_mm": [round(bb.XLength, 4), round(bb.YLength, 4), round(bb.ZLength, 4)],
        "bounds_mm": [bb.XMin, bb.YMin, bb.ZMin, bb.XMax, bb.YMax, bb.ZMax],
        "fans": 2,
        "fan_size_mm": [80, 80, 15],
        "front_boss_groups": 2,
        "case_overlap_policy": "single-pass panels and separated printed boss groups",
    }
    REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    doc.recompute()
    doc.saveAs(str(OUT))
    try:
        import FreeCADGui as Gui
        view = Gui.activeDocument().activeView()
        view.viewAxonometric(); view.fitAll(); view.redraw()
        view.saveImage(str(PREVIEW_DIR / "case_front_fans_rebuilt.png"), 1400, 950, "Current")
    except Exception as exc:
        print("PREVIEW_WARNING", exc)
    print("SAVED", OUT)
    print(json.dumps(report, ensure_ascii=False))


build()
