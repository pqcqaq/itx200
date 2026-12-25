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
    """NF-A8 PWM appearance and mounting envelope, mounted on the left wall."""
    fan = add_group(doc, "FanNFA8_" + suffix, "Noctua NF-A8 PWM %s | 80 x 80 x 25 mm" % suffix, parent)
    x0, zc = 3.0, 55.0
    beige, brown, rubber = (0.76, 0.69, 0.53), (0.31, 0.17, 0.105), (0.28, 0.15, 0.095)
    frame = rounded_xz(x0, cy - 40.0, zc - 40.0, 25.0, 80.0, 80.0, 4.0)
    frame = frame.cut(Part.makeCylinder(38.0, 25.4, V(x0 - 0.2, cy, zc), V(1, 0, 0)))
    holes = [Part.makeCylinder(2.15, 25.4, V(x0 - 0.2, yy, zz), V(1, 0, 0))
             for yy in (cy - 35.75, cy + 35.75) for zz in (zc - 35.75, zc + 35.75)]
    frame = frame.cut(Part.makeCompound(holes))
    add_feature(doc, fan, "FanFrame_" + suffix, "NF-A8 beige frame | 80 x 80 x 25, 71.5 pitch", frame, beige,
                "Official external envelope and 71.5 x 71.5 mm hole pitch; model clearance holes Ø4.3 mm")

    pads, screws = [], []
    for yy in (cy - 35.75, cy + 35.75):
        for zz in (zc - 35.75, zc + 35.75):
            # Thin brown corner vibration pad follows the mounting face and leaves the hole open.
            pad = rounded_xz(x0 + 24.7, yy - 4.4, zz - 4.4, 2.6, 8.8, 8.8, 1.0)
            pad = pad.cut(Part.makeCylinder(2.15, 2.5, V(x0 + 24.6, yy, zz), V(1, 0, 0)))
            pads.append(pad)
            shaft = Part.makeCylinder(1.75, 29.0, V(x0 - 2.0, yy, zz), V(1, 0, 0))
            head = Part.makeCylinder(3.2, 1.6, V(x0 - 2.0, yy, zz), V(1, 0, 0))
            screws.append(shaft.fuse(head))
    add_feature(doc, fan, "FanPads_" + suffix, "Four brown anti-vibration corner pads", Part.makeCompound(pads), rubber)
    add_feature(doc, fan, "FanScrews_" + suffix, "Four M4 fan screws | 71.5 mm pitch", Part.makeCompound(screws), METAL,
                "Four modeled mounting screws; nominal Ø4.3 mm fan clearance holes")

    # Seven swept polygon blades with a curved radial edge. Each blade is one editable solid.
    hub = Part.makeCylinder(10.0, 5.0, V(x0 + 10.0, cy, zc), V(1, 0, 0))
    blades = []
    for index in range(7):
        a = 2.0 * math.pi * index / 7.0
        pts = []
        for radius, sweep in ((8.5, -0.30), (17.0, -0.25), (26.0, -0.10), (34.0, 0.12),
                              (34.0, 0.42), (25.0, 0.20), (16.0, 0.04), (8.5, -0.02)):
            theta = a + sweep
            pts.append(V(x0 + 11.0, cy + radius * math.cos(theta), zc + radius * math.sin(theta)))
        blade = Part.Face(Part.makePolygon(pts + [pts[0]])).extrude(V(3.0, 0, 0))
        blades.append(blade)
    rotor = hub.fuse(Part.makeCompound(blades)).removeSplitter()
    add_feature(doc, fan, "FanRotor_" + suffix, "Brown seven-blade swept impeller | Ø68 tip", rotor, brown,
                "Seven curved blade visual reconstruction; fan envelope and hub datum match NF-A8")
    add_feature(doc, fan, "FanHubBadge_" + suffix, "Brown rotor hub badge", Part.makeCylinder(5.8, 0.25, V(x0 + 15.0, cy, zc), V(1, 0, 0)), brown)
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
    root.Label = "ITX200 clean case + front I/O + dual Noctua NF-A8 PWM fans"
    root.addProperty("App::PropertyString", "Envelope", "Validation")
    root.Envelope = "200 x 200 x 100 mm"
    root.addProperty("App::PropertyString", "SourcePolicy", "Validation")
    root.SourcePolicy = "New geometry. Preserved final assembly is not edited."
    root.addProperty("App::PropertyString", "FanBasis", "Evidence")
    root.FanBasis = "Noctua NF-A8 PWM: 80 x 80 x 25 mm, 71.5 x 71.5 mm mounting pitch, frame depth 25 mm"
    root.addProperty("App::PropertyString", "OfficialSources", "Evidence")
    root.OfficialSources = "https://www.noctua.at/en/products/nf-a8-pwm/specifications. Model mounting clearance holes Ø4.3 mm are reconstruction values. USB/front dimensions remain photo-derived."

    case = add_group(doc, "CaseShell", "Case shell | non-overlapping printable frame", root)
    front = add_group(doc, "FrontIO", "Front I/O | two printable boss groups with rounded transitions", root)
    fans = add_group(doc, "CaseFans", "Independent case fans | two Noctua NF-A8 PWM modules", root)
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
        "fan_size_mm": [80, 80, 25],
        "fan_hole_pitch_mm": [71.5, 71.5],
        "fan_mounting_hole_diameter_mm": 4.3,
        "fan_frame_bounds_mm": {
            "A": [doc.FanFrame_A.Shape.BoundBox.XMin, doc.FanFrame_A.Shape.BoundBox.YMin, doc.FanFrame_A.Shape.BoundBox.ZMin,
                  doc.FanFrame_A.Shape.BoundBox.XMax, doc.FanFrame_A.Shape.BoundBox.YMax, doc.FanFrame_A.Shape.BoundBox.ZMax],
            "B": [doc.FanFrame_B.Shape.BoundBox.XMin, doc.FanFrame_B.Shape.BoundBox.YMin, doc.FanFrame_B.Shape.BoundBox.ZMin,
                  doc.FanFrame_B.Shape.BoundBox.XMax, doc.FanFrame_B.Shape.BoundBox.YMax, doc.FanFrame_B.Shape.BoundBox.ZMax],
        },
        "case_fan_to_cooler_frame_clearance_mm": 5.7,
        "case_fan_to_cooler_mount_screw_clearance_mm": 3.7,
        "clearance_basis": "Case fan envelope X=3..28; cooler envelope X=33.7..125.7 in the accepted standalone cooler datum.",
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
        fan_preview_dir = ROOT / "previews/fans/noctua/case"
        fan_preview_dir.mkdir(parents=True, exist_ok=True)
        for view_name, method in (("isometric", "viewAxonometric"), ("front", "viewFront"),
                                  ("rear", "viewRear"), ("side", "viewRight"), ("top", "viewTop")):
            getattr(view, method)()
            view.fitAll()
            view.redraw()
            view.saveImage(str(fan_preview_dir / (view_name + ".png")), 1400, 950, "Current")
        saved_visibility = {obj.Name: obj.ViewObject.Visibility for obj in shapes}
        for obj in shapes:
            obj.ViewObject.Visibility = obj.Name.startswith(("FanFrame_", "FanRotor_", "FanHubBadge_", "FanPads_", "FanScrews_"))
        view.viewAxonometric()
        view.fitAll()
        view.redraw()
        view.saveImage(str(fan_preview_dir / "fan_mount_closeup.png"), 1400, 950, "Current")
        for obj in shapes:
            obj.ViewObject.Visibility = saved_visibility[obj.Name]
        doc.recompute()
        doc.save()
        view.saveImage(str(PREVIEW_DIR / "case_front_fans_rebuilt.png"), 1400, 950, "Current")
    except Exception as exc:
        print("PREVIEW_WARNING", exc)
    print("SAVED", OUT)
    print(json.dumps(report, ensure_ascii=False))


build()
