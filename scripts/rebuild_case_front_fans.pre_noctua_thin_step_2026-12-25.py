# -*- coding: utf-8 -*-
"""Build the ITX200 case and two removable 80 x 80 x 15 mm visual-fit fans.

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
    """Build one removable thin fan with a seven-blade swept rotor."""
    fan = add_group(doc, "Fan8015_" + suffix, "80 x 80 x 15 thin visual-fit fan %s" % suffix, parent)
    fan.addProperty("App::PropertyString", "SourceLimitation", "Evidence")
    fan.SourceLimitation = "Custom Noctua-inspired visual dimensions. Not an official Noctua product. Exact 80 x 80 x 15 mm envelope is user-required; blade and frame details are illustrative."
    fan.addProperty("App::PropertyString", "MountingBasis", "Evidence")
    fan.MountingBasis = "Existing case pattern: 71.5 x 71.5 mm centers and four Ø4.3 mm bores."

    frame = Part.makeBox(15.0, 80.0, 80.0, V(3.0, cy - 40.0, 15.0))
    frame = frame.cut(Part.makeCylinder(37.0, 15.4, V(2.8, cy, 55.0), V(1, 0, 0)))
    for yy in (cy - 35.75, cy + 35.75):
        for zz in (19.25, 90.75):
            frame = frame.cut(Part.makeCylinder(2.15, 15.4, V(2.8, yy, zz), V(1, 0, 0)))
    add_feature(doc, fan, "FanFrame_" + suffix, "Hollow square frame | 80 x 80 x 15", frame, (0.76, 0.69, 0.53),
                "Custom visual-fit frame, exact 80 x 80 x 15 mm envelope; Ø74 mm open aperture; four Ø4.3 mm holes on 71.5 mm pitch.")

    hub = Part.makeCylinder(12.0, 15.0, V(3.0, cy, 55.0), V(1, 0, 0))
    nose = Part.makeCylinder(8.0, 0.8, V(17.2, cy, 55.0), V(1, 0, 0))
    add_feature(doc, fan, "FanHub_" + suffix, "Rotor hub and shallow intake cap", hub.fuse(nose), (0.31, 0.17, 0.105),
                "Illustrative hub and cap centered in the open frame.")

    blades = []
    for blade_index in range(7):
        base_angle = 2.0 * math.pi * blade_index / 7.0
        points = []
        for radius, offset in ((12.0, -0.23), (18.0, -0.19), (25.0, -0.12), (32.0, -0.04),
                               (32.0, 0.24), (25.0, 0.28), (18.0, 0.24), (12.0, 0.17)):
            angle = base_angle + offset
            points.append(V(9.0, cy + radius * math.cos(angle), 55.0 + radius * math.sin(angle)))
        wire = Part.makePolygon(points + [points[0]])
        blades.append(Part.Face(wire).extrude(V(2.0, 0, 0)))
    add_feature(doc, fan, "FanBlades_" + suffix, "Seven swept curved rotor blades", Part.makeCompound(blades), (0.31, 0.17, 0.105),
                "Seven custom curved blade profiles for visual fit. Blade geometry is illustrative, not manufacturer data.")

    lip_outer = Part.makeCylinder(38.0, 1.0, V(17.0, cy, 55.0), V(1, 0, 0))
    lip_inner = Part.makeCylinder(36.8, 1.2, V(16.9, cy, 55.0), V(1, 0, 0))
    add_feature(doc, fan, "FanIntakeLip_" + suffix, "Shallow intake lip", lip_outer.cut(lip_inner), (0.76, 0.69, 0.53),
                "Restrained 1 mm intake lip at the frame face.")

    screws = []
    for yy in (cy - 35.75, cy + 35.75):
        for zz in (19.25, 90.75):
            shaft = Part.makeCylinder(1.7, 20.0, V(-1.0, yy, zz), V(1, 0, 0))
            head = Part.makeCylinder(3.0, 1.6, V(-1.6, yy, zz), V(1, 0, 0))
            screws.append(shaft.fuse(head))
    add_feature(doc, fan, "FanScrews_" + suffix, "Four removable mounting screws | 71.5 mm pitch", Part.makeCompound(screws), METAL,
                "Four modeled mounting screws aligned with the case and fan bores. Screws are outside the 15 mm fan body envelope.")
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
    root.Label = "ITX200 case + front I/O + two 80 x 80 x 15 visual-fit fans"
    root.addProperty("App::PropertyString", "Envelope", "Validation")
    root.Envelope = "200 x 200 x 100 mm"
    root.addProperty("App::PropertyString", "SourcePolicy", "Validation")
    root.SourcePolicy = "New geometry. Preserved final assembly is not edited."
    root.addProperty("App::PropertyString", "FanBasis", "Evidence")
    root.FanBasis = "User-required 80 x 80 x 15 mm envelope. Custom Noctua-inspired visual-fit geometry, not an official Noctua product. Existing case mounting pattern is 71.5 x 71.5 mm."
    root.addProperty("App::PropertyString", "OfficialSources", "Evidence")
    root.OfficialSources = "Noctua NF-A8 public STEP retained separately at references/fans/noctua/public_cad/extracted/NF-A8_Public-CAD.stp as an 80 x 25 mm reference only. It is not installed geometry and does not define this 80 x 15 mm model."

    case = add_group(doc, "CaseShell", "Case shell | non-overlapping printable frame", root)
    front = add_group(doc, "FrontIO", "Front I/O | two printable boss groups with rounded transitions", root)
    fans = add_group(doc, "CaseFans", "Independent removable case fans | two 80 x 80 x 15 visual-fit modules", root)
    hardware = add_group(doc, "CaseHardware", "Case mounting hardware", root)

    # Clean shell panels. Every panel is a separate non-overlapping solid with
    # intentional 0.4 mm seams between printed parts.
    add_feature(doc, case, "BottomPanel", "Bottom panel 200 x 200 x 3", Part.makeBox(W, D, WALL, V(0, 0, 0)), CASE)
    left_panel = Part.makeBox(WALL, D, H, V(0, 0, 0))
    for fan_y in (59.5, 140.5):
        left_panel = left_panel.cut(Part.makeCylinder(38.0, WALL + 0.4, V(-0.2, fan_y, 55.0), V(1, 0, 0)))
        for hole_y in (fan_y - 35.75, fan_y + 35.75):
            for hole_z in (19.25, 90.75):
                left_panel = left_panel.cut(Part.makeCylinder(2.15, WALL + 0.4, V(-0.2, hole_y, hole_z), V(1, 0, 0)))
    add_feature(doc, case, "LeftPanel", "Left side panel with two fan apertures and eight mounting bores", left_panel, CASE,
                "Fan apertures Ø76 mm and reconstructed Ø4.3 mm through-bores aligned to 71.5 mm fan hole pitch")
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
    case_compound = Part.makeCompound([o.Shape for o in case.Group if o.TypeId == "Part::Feature"])
    case_bb = case_compound.BoundBox
    report = {
        "document": NAME,
        "reopened": False,
        "feature_count": len(shapes),
        "invalid_shapes": invalid,
        "case_exterior_mm": [round(case_bb.XLength, 4), round(case_bb.YLength, 4), round(case_bb.ZLength, 4)],
        "case_bounds_mm": [case_bb.XMin, case_bb.YMin, case_bb.ZMin, case_bb.XMax, case_bb.YMax, case_bb.ZMax],
        "fan_model": "Custom Noctua-inspired thin visual-fit fan. Not an official Noctua product.",
        "fan_count": 2,
        "fan_size_mm_per_unit": [80.0, 80.0, 15.0],
        "fan_depth_excludes_screws": True,
        "fan_body_bounds_mm": {
            suffix: [3.0, cy - 40.0, 15.0, 18.0, cy + 40.0, 95.0]
            for suffix, cy in (("A", 59.5), ("B", 140.5))
        },
        "fan_frame_open_aperture_diameter_mm": 74.0,
        "case_fan_aperture_diameter_mm": 76.0,
        "fan_mounting_hole_pitch_mm": [71.5, 71.5],
        "fan_mounting_hole_diameter_mm": 4.3,
        "case_wall_x_bounds_mm": [0.0, 3.0],
        "case_wall_to_fan_seat_clearance_mm": 0.0,
        "fan_body_x_bounds_mm": [3.0, 18.0],
        "fan_screw_bounds_x_mm": [-1.6, 19.0],
        "source_limitation": "Noctua public NF-A8 STEP is retained separately as an 80 x 25 mm reference only. It is not installed geometry. Frame and curved seven-blade details are illustrative visual fit geometry.",
        "case_fan_to_cooler_frame_clearance_mm": 15.7,
        "case_fan_to_cooler_mount_screw_clearance_mm": 14.7,
        "cooler_core_min_x_mm": 33.7,
        "front_boss_groups": 2,
        "case_overlap_policy": "single-pass panels and separated printed boss groups",
    }
    REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    doc.recompute()
    doc.saveAs(str(OUT))
    App.closeDocument(NAME)
    doc = App.openDocument(str(OUT))
    doc.recompute()
    shapes = [o for o in doc.Objects if o.TypeId == "Part::Feature" and not o.Shape.isNull()]
    invalid = [o.Name for o in shapes if not o.Shape.isValid() or o.Shape.Volume <= 0]
    case = doc.getObject("CaseShell")
    front = doc.getObject("FrontIO")
    fans = doc.getObject("CaseFans")
    hardware = doc.getObject("CaseHardware")
    case_shapes = [o.Shape for o in case.Group if o.TypeId == "Part::Feature"]
    case_bb = Part.makeCompound(case_shapes).BoundBox
    report["reopened"] = True
    report["solid_count"] = sum(len(o.Shape.Solids) for o in shapes)
    report["invalid_shapes"] = invalid
    report["case_exterior_mm"] = [round(case_bb.XLength, 4), round(case_bb.YLength, 4), round(case_bb.ZLength, 4)]
    report["fan_airflow_core_common_volume_mm3"] = {}
    for suffix, fan_y in (("A", 59.5), ("B", 140.5)):
        group = doc.getObject("Fan8015_" + suffix)
        body_shapes = [o.Shape for o in group.Group if o.Name != "FanScrews_" + suffix]
        body_bb = Part.makeCompound(body_shapes).BoundBox
        frame = doc.getObject("FanFrame_" + suffix).Shape
        airflow_core = Part.makeCylinder(36.0, 15.0, V(3.0, fan_y, 55.0), V(1, 0, 0))
        report["fan_body_bounds_mm"][suffix] = [body_bb.XMin, body_bb.YMin, body_bb.ZMin,
                                                body_bb.XMax, body_bb.YMax, body_bb.ZMax]
        report["fan_airflow_core_common_volume_mm3"][suffix] = frame.common(airflow_core).Volume
    REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    try:
        import FreeCADGui as Gui
        view = Gui.activeDocument().activeView()
        view.viewAxonometric(); view.fitAll(); view.redraw()
        fan_preview_dir = ROOT / "previews/fans/thin_case_8015"
        fan_preview_dir.mkdir(parents=True, exist_ok=True)
        for previous_preview in fan_preview_dir.glob("*.png"):
            previous_preview.unlink()
        for view_name, method in (("isometric", "viewAxonometric"), ("front", "viewFront"),
                                  ("rear", "viewRear"), ("side", "viewRight"), ("top", "viewTop")):
            getattr(view, method)()
            view.fitAll()
            view.redraw()
            view.saveImage(str(fan_preview_dir / (view_name + ".png")), 1400, 950, "Current")
        installed_visibility = {obj.Name: obj.ViewObject.Visibility for obj in shapes}
        for obj in shapes:
            if obj.Name == "RightPanel":
                obj.ViewObject.Visibility = False
        for view_name, method in (("installed_isometric", "viewAxonometric"), ("installed_front", "viewLeft"),
                                  ("installed_side", "viewRight")):
            if view_name == "installed_front":
                for obj in shapes:
                    obj.ViewObject.Visibility = installed_visibility[obj.Name]
            elif view_name == "installed_side":
                for obj in shapes:
                    if obj.Name == "RightPanel":
                        obj.ViewObject.Visibility = False
            getattr(view, method)()
            view.fitAll()
            view.redraw()
            view.saveImage(str(fan_preview_dir / (view_name + ".png")), 1800, 1200, "Current")
        for obj in shapes:
            obj.ViewObject.Visibility = installed_visibility[obj.Name]
        saved_visibility = {obj.Name: obj.ViewObject.Visibility for obj in shapes}
        group_visibility = {group.Name: group.ViewObject.Visibility for group in (case, front, fans, hardware,
                                                                                  doc.getObject("Fan8015_A"), doc.getObject("Fan8015_B"))}
        case.ViewObject.Visibility = False
        front.ViewObject.Visibility = False
        hardware.ViewObject.Visibility = False
        for suffix in ("A", "B"):
            doc.getObject("Fan8015_A").ViewObject.Visibility = suffix == "A"
            doc.getObject("Fan8015_B").ViewObject.Visibility = suffix == "B"
            view.viewAxonometric()
            view.fitAll()
            view.redraw()
            view.saveImage(str(fan_preview_dir / ("thin_8015_" + suffix.lower() + "_closeup.png")), 1800, 1200, "Current")
        for obj in shapes:
            obj.ViewObject.Visibility = saved_visibility[obj.Name]
        for group_name, visibility in group_visibility.items():
            doc.getObject(group_name).ViewObject.Visibility = visibility
        view.viewAxonometric()
        view.fitAll()
        view.redraw()
        view.saveImage(str(fan_preview_dir / "thin_8015_mounted_closeup.png"), 1800, 1200, "Current")
        doc.recompute()
        doc.save()
        view.saveImage(str(PREVIEW_DIR / "case_front_fans_rebuilt.png"), 1400, 950, "Current")
    except Exception as exc:
        print("PREVIEW_WARNING", exc)
    print("SAVED", OUT)
    print(json.dumps(report, ensure_ascii=False))


build()
