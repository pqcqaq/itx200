"""FLEX-ATX wiring and Mean Well LOP-200-24 enclosure refinement.

This script is intended to run in the FreeCAD GUI process.  It creates two
independent FCStd copies so the source design stays available for comparison.
The FLEX housing uses the existing ITX200 coordinate system from the AORUS
assembly.  All cable paths start at the front output face of the FLEX supply
and terminate at the named motherboard or GPU connectors.

Reference records used by this script are kept in
``references/psu/`` and ``references/lop200/``. See
``flex_atx_sources.md``, ``flex_atx_key_dimensions.csv``,
``lop200_sources.md``, and ``lop200_key_dimensions.csv`` before changing the
nominal envelopes or connector placement.
"""
from pathlib import Path
import math
import FreeCAD as App
import Part
from FreeCAD import Vector as V

BUILD = Path(__file__).resolve().parent.parent / "build"
OUT_FLEX = BUILD / "ITX200_Fit_AORUS_PSU_Wiring_ASTRA.FCStd"
OUT_LOP = BUILD / "MeanWell_LOP200_24_ASTRA_Refined.FCStd"
PREVIEW = BUILD / "previews"
PREVIEW.mkdir(parents=True, exist_ok=True)


def box(x, y, z, dx, dy, dz):
    return Part.makeBox(dx, dy, dz, V(x, y, z))


def cyl(x, y, z, radius, height, direction=V(0, 0, 1)):
    return Part.makeCylinder(radius, height, V(x, y, z), direction)


def rounded(shape, radius):
    try:
        return shape.makeFillet(radius, shape.Edges)
    except Exception:
        return shape


def pipe(points, radius):
    """Create a robust round cable along a polyline.

    Segmented cylinders plus spherical elbows are used deliberately here.  A
    swept pipe through the long EPS route can reverse shell orientation at a
    tight elbow in OCCT, which produces a negative-volume compound even when
    the visual result looks acceptable.
    """
    pts = [V(*p) for p in points]
    segments = []
    for a, b in zip(pts, pts[1:]):
        delta = b - a
        segments.append(Part.makeCylinder(radius, delta.Length, a, delta))
    segments.extend(Part.makeSphere(radius, p) for p in pts[1:-1])
    return Part.makeCompound(segments)


def add_feature(doc, group, name, label, shape, color, transparency=0):
    old = doc.getObject(name)
    if old:
        doc.removeObject(name)
    obj = doc.addObject("Part::Feature", name)
    obj.Label = label
    obj.Shape = shape
    obj.ViewObject.ShapeColor = color
    obj.ViewObject.LineColor = (0.10, 0.10, 0.10)
    obj.ViewObject.Transparency = transparency
    if group:
        group.addObject(obj)
    return obj


def group(doc, name, label, parent=None):
    old = doc.getObject(name)
    if old:
        for child in list(getattr(old, "Group", [])):
            doc.removeObject(child.Name)
        doc.removeObject(name)
    obj = doc.addObject("App::DocumentObjectGroup", name)
    obj.Label = label
    if parent:
        parent.addObject(obj)
    return obj


def set_hidden_by_name(doc, names):
    for name in names:
        obj = doc.getObject(name)
        if obj:
            obj.Visibility = False


def create_flex_copy():
    source = App.getDocument("ITX200_Fit_AORUS_ASTRA_Refined")
    if source is None:
        raise RuntimeError("ITX200_Fit_AORUS_ASTRA_Refined is not open")
    if OUT_FLEX.exists():
        try:
            App.closeDocument("ITX200_Fit_AORUS_PSU_Wiring_ASTRA")
        except Exception:
            pass
        OUT_FLEX.unlink()
    source.saveCopy(str(OUT_FLEX))
    doc = App.openDocument(str(OUT_FLEX))
    doc.Label = "ITX200 Fit · AORUS · PSU Wiring Astra"

    # The older PSU and loom placeholders stay in the document for comparison
    # but are hidden so the new group is the only visible power solution.
    set_hidden_by_name(doc, [
        "Flex", "FlexDetail", "PsuRefined", "AstraPsuRefined", "Loom",
        "RiserFlex", "Bundle", "PSU", "PowerPCB", "SupplyLabel", "PsuFan",
        "PsuScrews", "LoomBoot", "FlexLogo", "FlexIcon", "FlexTable",
        "FlexInfo", "PsuFanGuard", "PsuFanGuardScrews", "PsuMountBosses",
        "PsuACBezel", "PsuACPins", "PsuTopVents", "PsuLabelCorner",
        "AstraPsuRefined_PsuGuardRings", "AstraPsuRefined_PsuGuardSpokes",
        "AstraPsuRefined_PsuIECLabel", "AstraPsuRefined_PsuRockSwitch",
        "AstraPsuRefined_PsuSwitchMark", "AstraPsuRefined_PsuRatingPlate",
        "AstraPsuRefined_PsuRatingBars", "AstraPsuRefined_PsuWarningStripe",
    ])
    root = group(doc, "PSUWiringASTRA", "05C · FLEX-ATX 500 W · 真实外壳与供电走线")
    housing = group(doc, "FLEX500W_Housing", "FLEX-ATX 500 W · 折边钢壳 / IEC / 风扇 / 铭牌", root)
    wiring = group(doc, "FLEX500W_Wiring", "FLEX 出线 · EPS / 24-pin / GPU / 前置线路", root)
    checks = group(doc, "FLEX500W_Checks", "FLEX 走线检查与标注", root)

    black = (0.045, 0.052, 0.062)
    graphite = (0.13, 0.15, 0.18)
    dark = (0.025, 0.030, 0.038)
    steel = (0.48, 0.50, 0.53)
    nickel = (0.70, 0.71, 0.70)
    white = (0.84, 0.85, 0.82)
    red = (0.76, 0.08, 0.05)
    yellow = (0.88, 0.64, 0.10)
    blue = (0.08, 0.22, 0.72)

    # FLEX nominal envelope, matching the existing case datum.
    x0, y0, z0 = 112.0, 45.2, 56.5
    W, D, H = 81.5, 150.0, 40.5
    t = 1.2
    fan_x, fan_z, fan_r = 135.5, 77.0, 17.4

    bottom = box(x0, y0, z0, W, D, t)
    top = box(x0 + .35, y0 + .35, z0 + H - t, W - .7, D - .7, t)
    vent_slots = [box(119.5 + i * 5.4, 82.0, z0 + H - 1.4, 3.0, 10.5, 2.0)
                  for i in range(12)]
    top = top.cut(Part.makeCompound(vent_slots))
    left = box(x0, y0, z0, t, D, H)
    right = box(x0 + W - t, y0, z0, t, D, H)
    front = box(x0, y0, z0, W, t, H)
    # Two cable gland openings leave a visibly folded front flange around the
    # harness.  They are at the +X output side used by the existing assembly.
    for cx in (130.0, 171.0):
        front = front.cut(box(cx - 5.5, y0 - .5, 63.0, 11.0, 2.3, 26.0))
    rear = box(x0, y0 + D - t, z0, W, t, H)
    rear = rear.cut(cyl(fan_x, y0 + D - t - .4, fan_z, fan_r, 2.0, V(0, 1, 0)))
    rear = rear.cut(box(169.0, y0 + D - t - .4, 61.5, 21.2, 2.0, 26.5))
    outer = Part.makeCompound([bottom, top, left, right, front, rear])
    add_feature(doc, housing, "FLEX500W_ShellPanels", "折边钢壳 · 六面板 / 前出线双开口", outer, black)

    # Folded seams and returns give the sheet metal a real shell silhouette.
    folds = []
    folds += [box(x0 + 2.0, y0 + 2.0, z0 + H - .45, W - 4.0, 1.1, .65),
              box(x0 + 2.0, y0 + D - 3.1, z0 + H - .45, W - 4.0, 1.1, .65)]
    folds += [box(x0 + 2.0, y0 + 2.0, z0 + 2.0, 1.0, D - 4.0, 1.0),
              box(x0 + W - 3.0, y0 + 2.0, z0 + 2.0, 1.0, D - 4.0, 1.0)]
    folds += [box(x0 + 2.0, y0 + 2.0, z0 + 2.0, W - 4.0, 1.0, 1.0),
              box(x0 + 2.0, y0 + D - 3.0, z0 + 2.0, W - 4.0, 1.0, 1.0)]
    add_feature(doc, housing, "FLEX500W_FoldedEdges", "外壳折边 / 压筋 / 顶盖回边", Part.makeCompound(folds), graphite)

    # Rear 40 mm fan, wire guard, four screws, and a recessed black fan disk.
    fan_disk = cyl(fan_x, y0 + D - 1.28, fan_z, 16.8, .35, V(0, 1, 0))
    guard_rings = []
    for ro, ri in ((18.4, 17.5), (14.8, 14.1), (10.7, 10.0)):
        guard_rings.append(cyl(fan_x, y0 + D + .12, fan_z, ro, .65, V(0, 1, 0)).cut(
            cyl(fan_x, y0 + D - .05, fan_z, ri, 1.0, V(0, 1, 0))))
    spokes = [box(fan_x - .55, y0 + D + .15, fan_z - 16.8, 1.1, .65, 33.6),
              box(fan_x - 16.8, y0 + D + .15, fan_z - .55, 33.6, .65, 1.1)]
    screws = [cyl(x, y0 + D + .12, z, 1.2, 1.0, V(0, 1, 0))
              for x, z in ((120.2, 61.7), (150.8, 61.7), (120.2, 92.3), (150.8, 92.3))]
    add_feature(doc, housing, "FLEX500W_FanDisk", "后置 40 mm 风扇 / 黑色叶轮遮挡", fan_disk, dark)
    add_feature(doc, housing, "FLEX500W_FanGuard", "风扇护网 · 三重同心环 / 十字径向筋",
                Part.makeCompound(guard_rings + spokes), nickel)
    add_feature(doc, housing, "FLEX500W_FanGuardScrews", "风扇护网四角螺钉", Part.makeCompound(screws), steel)

    # Three genuine M3 mounting bosses on the rear flange.
    mount_parts = []
    for x, z in ((121.0, 61.2), (121.0, 92.8), (191.5, 92.8)):
        ring = cyl(x, y0 + D - .25, z, 3.0, 1.4, V(0, 1, 0)).cut(
            cyl(x, y0 + D - .5, z, 1.65, 1.9, V(0, 1, 0)))
        mount_parts.append(ring)
    add_feature(doc, housing, "FLEX500W_MountBosses", "三点 M3 固定孔加强圈", Part.makeCompound(mount_parts), nickel)

    # IEC C14 inlet with proper recessed bezel, three contacts, and rocker.
    bezel = rounded(box(167.2, y0 + D - .05, 58.7, 26.2, 2.1, 32.0), .8)
    bezel = bezel.cut(box(169.7, y0 + D - .55, 61.5, 21.2, 3.2, 26.4))
    add_feature(doc, housing, "FLEX500W_IEC_C14_Bezel", "IEC C14 输入端凹框", bezel, graphite)
    contacts = [box(173.4 + i * 7.0, y0 + D + .02, 67.3, 1.8, 1.6, 4.8) for i in range(3)]
    add_feature(doc, housing, "FLEX500W_IEC_Contacts", "IEC L / N / PE 三极接点", Part.makeCompound(contacts), nickel)
    rocker = rounded(box(159.7, y0 + D + .02, 71.3, 6.6, 1.7, 11.2), .75)
    add_feature(doc, housing, "FLEX500W_AC_Rocker", "AC 输入船型开关", rocker, dark)
    mark = Part.makeCompound([box(160.5, y0 + D + 1.78, 83.8, 1.0, .12, .65),
                              box(163.0, y0 + D + 1.78, 83.8, 1.0, .12, .65)])
    add_feature(doc, housing, "FLEX500W_AC_RockerMark", "开关 I / O 标记", mark, red)

    # Front output grommets and strain relief collars.
    grommets = []
    for cx in (130.0, 171.0):
        outer_ring = cyl(cx, y0 - .10, 76.0, 6.0, 1.0, V(0, 1, 0)).cut(
            cyl(cx, y0 - .35, 76.0, 4.6, 1.5, V(0, 1, 0)))
        grommets.append(outer_ring)
    add_feature(doc, housing, "FLEX500W_OutputGrommets", "前出线橡胶护套 / 应力释放", Part.makeCompound(grommets), graphite)

    # Top label, warning stripe, and vent louvers.
    label = box(118.0, 99.0, z0 + H + .03, 68.5, 29.0, .18)
    add_feature(doc, housing, "FLEX500W_RatingPlate", "FLEX-500W 规格铭牌", label, white)
    bars = [box(120.2, 103.0 + i * 4.1, z0 + H + .22, 64.0, .35, .05) for i in range(5)]
    add_feature(doc, housing, "FLEX500W_RatingRules", "铭牌额定信息线", Part.makeCompound(bars), dark)
    add_feature(doc, housing, "FLEX500W_WarningStripe", "高压警示色带", box(118.3, 126.0, z0 + H + .22, 68.0, 2.2, .06), red)
    louvers = [box(119.5 + i * 5.4, 82.0, z0 + H + .18, 3.0, 10.5, .55) for i in range(12)]
    add_feature(doc, housing, "FLEX500W_VentLouvers", "顶盖冲压通风槽 / 百叶折片", Part.makeCompound(louvers), steel)

    # Cable routes.  The first point of each route is outside y=45.2, so no
    # cable loops back through the PSU shell.  Offsets separate conductors and
    # make the no-self-intersection check meaningful.
    route_defs = [
        ("Main24Pin", "ATX 24-pin 主电源线束", (130.0, 43.7, 72.0),
         [(130.0, 43.7, 72.0), (130.0, 38.0, 61.0), (118.0, 33.0, 52.0), (100.0, 30.0, 47.0), (84.0, 29.0, 38.0)],
         [(-1.05, 0, 0), (-.35, 0, .55), (.35, 0, -.55), (1.05, 0, 0)],
         [red, dark, yellow, dark]),
        ("EPS8Pin", "ATX_12V CPU EPS 8-pin 线束", (171.0, 43.7, 86.0),
         [(171.0, 43.7, 86.0), (171.0, 37.0, 82.0), (158.0, 33.0, 67.0), (16.0, 33.0, 59.0), (15.0, 72.0, 55.0), (15.0, 130.0, 49.0), (15.0, 164.0, 44.0), (25.0, 176.0, 38.0)],
         [(-1.05, 0, 0), (-.35, 0, .55), (.35, 0, -.55), (1.05, 0, 0)],
         [yellow, dark, yellow, dark]),
        ("GpuPcie8Pin", "显卡 PCIe 8-pin 供电线束", (150.0, 43.7, 82.0),
         [(150.0, 43.7, 82.0), (150.0, 36.0, 84.0), (126.0, 32.0, 87.0), (115.0, 35.0, 89.0), (111.0, 58.0, 89.0), (111.0, 112.0, 89.0)],
         [(-1.05, 0, 0), (-.35, 0, .55), (.35, 0, -.55), (1.05, 0, 0)],
         [yellow, dark, yellow, dark]),
    ]
    route_shapes = {}
    for name, label_text, center, points, offsets, colors in route_defs:
        conductors = []
        for off, color in zip(offsets, colors):
            pts = [(x + off[0], y + off[1], z + off[2]) for x, y, z in points]
            conductors.append(pipe(pts, .72))
        # A compact dark plug at the board end gives each route a real mating
        # interface without hiding the connector datum already in the assembly.
        ex, ey, ez = points[-1]
        plug = rounded(box(ex - 4.2, ey - 2.5, ez - 4.6, 8.4, 5.0, 9.2), .55)
        shape = Part.makeCompound(conductors + [plug])
        route_shapes[name] = Part.makeCompound(conductors)
        add_feature(doc, wiring, "FLEX500W_" + name, label_text, shape, dark)
        add_feature(doc, wiring, "FLEX500W_" + name + "_Conductors", label_text + " · 彩色导线", Part.makeCompound(conductors), colors[0])

    # Keep source collars separate from conductors so the start direction is
    # explicit in the tree and easy to inspect.
    collars = [cyl(130.0, 43.1, 72.0, 4.0, 2.4, V(0, 1, 0)),
               cyl(171.0, 43.1, 86.0, 4.0, 2.4, V(0, 1, 0)),
               cyl(150.0, 43.1, 82.0, 4.0, 2.4, V(0, 1, 0))]
    add_feature(doc, wiring, "FLEX500W_OutputCollars", "PSU 出线端三组护套", Part.makeCompound(collars), graphite)

    # Front-panel signal wires originate at the motherboard F_PANEL header,
    # then pass to the front button.  They are intentionally a separate route
    # from the PSU DC harness.
    fp_paths = [
        ([(94.0, 31.0, 35.0), (108.0, 28.0, 32.0), (130.0, 22.0, 29.0), (151.0, 17.0, 25.0)], red),
        ([(92.0, 31.6, 34.0), (106.0, 28.5, 31.0), (128.0, 21.5, 28.0), (155.0, 16.4, 23.8)], dark),
    ]
    fp_shapes = [pipe(points, .52) for points, _ in fp_paths]
    route_shapes["FrontPanel"] = Part.makeCompound(fp_shapes)
    add_feature(doc, wiring, "FLEX500W_FrontPanelWiring", "F_PANEL → 前置电源键 · 两芯信号线",
                Part.makeCompound(fp_shapes), red)
    add_feature(doc, wiring, "FLEX500W_FrontPanelPlug", "前置电源键插头", rounded(box(151.5, 14.5, 21.5, 6.0, 4.0, 4.0), .5), dark)

    # A small route manifest plus a geometry check stored inside the FCStd.
    manifest = doc.addObject("App::FeaturePython", "FLEX500W_RouteManifest")
    manifest.Label = "FLEX 供电走线清单 / 方向"
    manifest.addProperty("App::PropertyString", "Main24Pin", "Routes")
    manifest.addProperty("App::PropertyString", "EPS8Pin", "Routes")
    manifest.addProperty("App::PropertyString", "GpuPcie8Pin", "Routes")
    manifest.addProperty("App::PropertyString", "FrontPanel", "Routes")
    manifest.Main24Pin = "PSU front gland (130,43.7,72) -> ATX header (84,29,38)"
    manifest.EPS8Pin = "PSU front gland (171,43.7,86) -> EPS header (25,176,38) via left side corridor"
    manifest.GpuPcie8Pin = "PSU front gland (150,43.7,82) -> GPU edge (111,112,89)"
    manifest.FrontPanel = "F_PANEL (94,31,35) -> front power button (155,16,24)"
    checks.addObject(manifest)

    validity = []
    all_shapes = []
    for obj in list(doc.Objects):
        if obj.Name.startswith("FLEX500W_") and hasattr(obj, "Shape") and not obj.Shape.isNull():
            validity.append(obj.Name + "=" + ("valid" if obj.Shape.isValid() else "INVALID"))
            all_shapes.append(obj)
    intersections = []
    route_names = list(route_shapes)
    for i, a in enumerate(route_names):
        for b in route_names[i + 1:]:
            common = route_shapes[a].common(route_shapes[b])
            if common and common.Volume > 0.02:
                intersections.append(a + " x " + b)
    check = doc.addObject("App::FeaturePython", "FLEX500W_GeometryCheck")
    check.Label = "FLEX 形体有效性 / 线束自交检查"
    check.addProperty("App::PropertyStringList", "ShapeValidity", "Checks")
    check.addProperty("App::PropertyStringList", "RouteIntersections", "Checks")
    check.addProperty("App::PropertyString", "Result", "Checks")
    check.ShapeValidity = validity
    check.RouteIntersections = intersections
    check.Result = "PASS" if not intersections and all("INVALID" not in item for item in validity) else "REVIEW"
    checks.addObject(check)

    doc.recompute()
    doc.saveAs(str(OUT_FLEX))
    try:
        import FreeCADGui as Gui
        Gui.activeDocument().activeView().viewAxonometric()
        Gui.activeDocument().activeView().fitAll()
        Gui.activeDocument().activeView().saveImage(str(PREVIEW / "psu_wiring_overall.png"), 1400, 1000, "Current")
        Gui.Selection.clearSelection()
        Gui.Selection.addSelection(doc.getObject("FLEX500W_ShellPanels"))
        Gui.activeDocument().activeView().fitSelection()
        Gui.activeDocument().activeView().saveImage(str(PREVIEW / "psu_wiring_closeup.png"), 1100, 900, "Current")
        Gui.Selection.clearSelection()
    except Exception as exc:
        print("FLEX_PREVIEW_WARNING", exc)
    print("FLEX_SAVED", OUT_FLEX)
    print("FLEX_CHECK", check.Result, len(intersections), len(validity))
    return doc


def create_lop_copy():
    source = App.getDocument("MeanWell_LOP200_24")
    if source is None:
        raise RuntimeError("MeanWell_LOP200_24 is not open")
    if OUT_LOP.exists():
        try:
            App.closeDocument("MeanWell_LOP200_24_ASTRA_Refined")
        except Exception:
            pass
        OUT_LOP.unlink()
    source.saveCopy(str(OUT_LOP))
    doc = App.openDocument(str(OUT_LOP))
    doc.Label = "Mean Well LOP-200-24 · Astra 外壳精修"
    set_hidden_by_name(doc, ["LOP200_24", "BaseAssembly", "PCBAssembly", "PowerComponents", "Terminals", "Nameplate"])

    root = group(doc, "LOP200_24_ASTRA", "Mean Well LOP-200-24 · 黑色阻燃外壳精修")
    shell = group(doc, "LOP200_24_ShellAssembly", "外壳装配 · 底壳 / 四周侧壁 / 顶盖", root)
    internals = group(doc, "LOP200_24_InternalAssembly", "壳内板级元件（装配关系）", root)
    exploded = group(doc, "LOP200_24_Exploded", "爆炸图专用副本（默认隐藏）", root)
    checks = group(doc, "LOP200_24_Checks", "LOP-200-24 形体与包络检查", root)

    black = (0.045, 0.050, 0.058)
    graphite = (0.12, 0.14, 0.17)
    dark = (0.025, 0.030, 0.036)
    steel = (0.48, 0.50, 0.53)
    nickel = (0.68, 0.70, 0.70)
    green = (0.08, 0.28, 0.16)
    white = (0.86, 0.86, 0.80)
    red = (0.74, 0.08, 0.05)

    # Preserve the 101.6 x 50.8 x 25.4 mm nominal envelope.
    W, D, H = 101.6, 50.8, 25.4
    wall = 2.0
    bottom = box(0, 0, 0, W, D, 2.2)
    left = box(0, 0, 0, wall, D, H)
    right = box(W - wall, 0, 0, wall, D, H)
    front = box(0, 0, 0, W, wall, H)
    rear = box(0, D - wall, 0, W, wall, H)
    # IEC/AC terminal and DC output windows are cut through both end walls.
    front = front.cut(box(74.0, -.5, 4.0, 25.0, 3.0, 13.0))
    rear = rear.cut(box(74.0, D - 2.5, 4.0, 25.0, 3.0, 14.0))
    add_feature(doc, shell, "LOP200_24_BottomShell", "黑色阻燃底壳 · 2.2 mm", bottom, black)
    add_feature(doc, shell, "LOP200_24_SideWalls", "四周侧壁 · 注塑圆角外壳", Part.makeCompound([left, right, front, rear]), black)

    lid = box(0, 0, H - 2.0, W, D, 2.0)
    slots = []
    for x in range(10, 67, 8):
        slots.append(box(x, 18.0, H - 2.5, 4.2, 14.5, 3.0))
    lid = lid.cut(Part.makeCompound(slots))
    add_feature(doc, shell, "LOP200_24_TopLid", "顶盖 · 通风槽格栅", lid, black)
    vents = [box(10 + i * 8, 18.0, H - .05, 4.2, 14.5, .05) for i in range(8)]
    add_feature(doc, shell, "LOP200_24_VentBars", "顶盖格栅折片", Part.makeCompound(vents), steel)

    # Corner snap / screw towers stay inside the envelope and give the shell a
    # plausible serviceable assembly.
    posts = []
    post_screws = []
    for x, y in ((4.0, 4.0), (97.6, 4.0), (4.0, 46.8), (97.6, 46.8)):
        posts.append(cyl(x, y, 2.2, 3.4, 18.8))
        post_screws.append(cyl(x, y, 23.4, 2.2, .75))
    add_feature(doc, shell, "LOP200_24_ScrewTowers", "四角卡扣 / 螺钉柱", Part.makeCompound(posts), graphite)
    add_feature(doc, shell, "LOP200_24_LidScrews", "顶盖四角螺钉", Part.makeCompound(post_screws), nickel)

    # Terminal bezels and protective hoods around the two end openings.
    in_bezel = box(72.8, 0.0, 3.0, 27.5, 2.0, 15.2).cut(box(75.0, -.1, 5.0, 23.0, 2.2, 11.0))
    out_bezel = box(72.8, D - 2.0, 3.0, 27.5, 2.0, 16.0).cut(box(75.0, D - 2.1, 5.0, 23.0, 2.2, 12.0))
    add_feature(doc, shell, "LOP200_24_InputBezel", "AC 输入端子护罩 / 开口", in_bezel, graphite)
    add_feature(doc, shell, "LOP200_24_OutputBezel", "DC 输出端子护罩 / 开口", out_bezel, graphite)
    add_feature(doc, shell, "LOP200_24_TerminalLabels", "端子 L / N / PE / V+ / V− 标记条", Part.makeCompound([
        box(76.0, 2.45, 8.0, 20.0, .18, 4.0), box(76.0, D - 2.63, 8.0, 20.0, .18, 4.0)]), white)

    # Nameplate on the top shell, with a red identification stripe.
    plate = box(9.0, 4.0, H - .16, 43.0, 10.5, .16)
    add_feature(doc, shell, "LOP200_24_Nameplate", "MEAN WELL LOP-200-24 铭牌", plate, white)
    add_feature(doc, shell, "LOP200_24_NameplateStripe", "铭牌红色识别条", box(9.2, 12.9, H - .02, 42.6, 1.0, .02), red)
    rules = [box(11.0, 5.5 + i * 1.7, H - .02, 38.0, .14, .02) for i in range(4)]
    add_feature(doc, shell, "LOP200_24_NameplateRules", "铭牌额定信息线", Part.makeCompound(rules), dark)

    # Keep the board-level relationship available for the exploded view.  The
    # original reference groups are reused and remain hidden in the assembled
    # state so components are properly occluded by the black enclosure.
    for n in ("PCB", "PCBEdge", "PCBMountPads", "Transformer", "TransformerTape",
              "TransformerFoot", "ElectrolyticCaps", "CapTops", "CapStripe",
              "PrimaryHeatsink", "SwitchingDevices", "ACInputTerminal",
              "DCOutputTerminal", "ACScrews", "DCScrews", "TerminalLabels",
              "ControlComponents", "OutputWire00", "OutputWire01", "OutputWire02"):
        obj = doc.getObject(n)
        if obj:
            obj.Visibility = False
            try:
                internals.addObject(obj)
            except Exception:
                pass

    # A few board-level stand-ins are positioned exactly under the shell so the
    # exploded screenshot documents the occlusion relationship.
    pcb = box(2.0, 2.0, 2.6, 97.6, 46.8, 1.5).cut(Part.makeCompound([cyl(x, y, 2.2, 1.65, 2.5) for x, y in ((4,4),(97.6,4),(4,46.8),(97.6,46.8))]))
    add_feature(doc, internals, "LOP200_24_InternalPCB", "板级 PCB · 壳内遮挡基准", pcb, (0.05, 0.20, 0.11))
    transformer = rounded(box(34.5, 8.0, 4.4, 30.0, 23.0, 16.0), .8)
    add_feature(doc, internals, "LOP200_24_InternalTransformer", "高频变压器 · 壳内", transformer, (0.20, 0.10, 0.06))
    caps = [cyl(16.0, 14.0, 4.2, 5.4, 15.2), cyl(27.0, 14.0, 4.2, 5.0, 13.8), cyl(19.0, 37.0, 4.2, 4.2, 11.0)]
    add_feature(doc, internals, "LOP200_24_InternalCaps", "电解电容组 · 壳内", Part.makeCompound(caps), dark)
    add_feature(doc, internals, "LOP200_24_InternalTerminals", "输入输出端子块 · 壳内", Part.makeCompound([
        box(77.0, 2.5, 4.2, 20.0, 10.0, 8.5), box(77.0, 38.3, 4.2, 20.0, 10.0, 9.5)]), green)

    # Exploded pieces are hidden by default.  They are translated from the
    # assembly to produce a clear service diagram without changing nominal size.
    exploded_top = lid.copy()
    exploded_top.translate(V(0, 0, 14.0))
    exploded_side = Part.makeCompound([left, right, front, rear])
    exploded_side.translate(V(0, 0, 7.0))
    add_feature(doc, exploded, "LOP200_24_ExplodedTop", "爆炸图 · 顶盖 + 通风格栅", exploded_top, black)
    add_feature(doc, exploded, "LOP200_24_ExplodedWalls", "爆炸图 · 四周侧壁", exploded_side, black)
    add_feature(doc, exploded, "LOP200_24_ExplodedPosts", "爆炸图 · 螺钉柱与卡扣", Part.makeCompound(posts + post_screws), graphite)
    exploded.Visibility = False
    internals.Visibility = False

    check = doc.addObject("App::FeaturePython", "LOP200_24_GeometryCheck")
    check.Label = "LOP-200-24 Shape 有效性 / 总包络检查"
    check.addProperty("App::PropertyString", "NominalEnvelope", "Checks")
    check.addProperty("App::PropertyString", "MeasuredEnvelope", "Checks")
    check.addProperty("App::PropertyStringList", "ShapeValidity", "Checks")
    check.NominalEnvelope = "101.6 x 50.8 x 25.4 mm"
    shell_names = ["LOP200_24_BottomShell", "LOP200_24_SideWalls", "LOP200_24_TopLid",
                   "LOP200_24_VentBars", "LOP200_24_ScrewTowers", "LOP200_24_LidScrews",
                   "LOP200_24_InputBezel", "LOP200_24_OutputBezel", "LOP200_24_TerminalLabels",
                   "LOP200_24_Nameplate", "LOP200_24_NameplateStripe", "LOP200_24_NameplateRules"]
    shell_objs = [doc.getObject(name) for name in shell_names
                  if doc.getObject(name) is not None and hasattr(doc.getObject(name), "Shape") and not doc.getObject(name).Shape.isNull()]
    validity = [o.Name + "=" + ("valid" if o.Shape.isValid() else "INVALID") for o in shell_objs]
    check.ShapeValidity = validity
    bb = Part.makeCompound([o.Shape for o in shell_objs]).BoundBox
    check.MeasuredEnvelope = "%.2f x %.2f x %.2f mm" % (bb.XLength, bb.YLength, bb.ZLength)
    checks.addObject(check)

    doc.recompute()
    doc.saveAs(str(OUT_LOP))
    try:
        import FreeCADGui as Gui
        Gui.activeDocument().activeView().viewAxonometric()
        Gui.activeDocument().activeView().fitAll()
        Gui.activeDocument().activeView().saveImage(str(PREVIEW / "lop200_24_shell_assembly.png"), 1100, 800, "Current")
        shell.Visibility = False
        exploded.Visibility = True
        internals.Visibility = True
        Gui.activeDocument().activeView().fitAll()
        Gui.activeDocument().activeView().saveImage(str(PREVIEW / "lop200_24_shell_exploded.png"), 1100, 800, "Current")
        shell.Visibility = True
        exploded.Visibility = False
        internals.Visibility = False
        Gui.activeDocument().activeView().fitAll()
    except Exception as exc:
        print("LOP_PREVIEW_WARNING", exc)
    doc.saveAs(str(OUT_LOP))
    print("LOP_SAVED", OUT_LOP)
    print("LOP_ENVELOPE", check.MeasuredEnvelope)
    return doc


if __name__ == "__main__":
    create_flex_copy()
    create_lop_copy()
