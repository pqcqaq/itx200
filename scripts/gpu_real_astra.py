"""Build a realistic low-profile triple-fan GIGABYTE-style GPU in a copy.

The reference envelope is the GIGABYTE GeForce RTX 4060 OC Low Profile 8G
(GV-N4060OC-8GL), whose official specification lists L=182, W=69, H=40 mm.
The supplied card photograph is represented with the same half-height envelope
and a three-fan shroud. The card sits in the assembly's existing coordinates,
with its long axis on +Y, width on +X and the fan face on +Z.

Local research archive files are under references/gpu/.
SOURCES.md contains URLs and construction notes. KEY_DIMENSIONS.md records
official and modeled sizes. gigabyte_gv_n4060oc_8gl_find.yml captures the
official dimensions and low-profile form, while
gigabyte_gv_n4060oc_8gl_page.png is the local page screenshot. The
gigabyte_windforce_triple_fan_search.yml file records WINDFORCE 3X cues.
Fan diameter, blade count, guard rings and bracket details are modeled as
visible mechanical approximations of the supplied triple-fan photograph.
"""

import math
from pathlib import Path

import FreeCAD as App
import Part
from FreeCAD import Vector as V


SRC = "ITX200_Fit_AORUS_ASTRA_Refined"
BUILD = Path(__file__).resolve().parent.parent / "build"
OUT = BUILD / "ITX200_Fit_AORUS_GPU_REAL_ASTRA.FCStd"
PREVIEW_DIR = BUILD / "previews"
PREVIEW_DIR.mkdir(parents=True, exist_ok=True)


def rounded_xy(x, y, z, dx, dy, dz, radius):
    """Rounded rectangle in XY extruded in +Z."""
    core = Part.makeBox(dx - 2 * radius, dy, dz, V(x + radius, y, z))
    core = core.fuse(Part.makeBox(dx, dy - 2 * radius, dz, V(x, y + radius, z)))
    for xx in (x + radius, x + dx - radius):
        for yy in (y + radius, y + dy - radius):
            core = core.fuse(Part.makeCylinder(radius, dz, V(xx, yy, z)))
    return core.removeSplitter()


def rounded_xz(x, y, z, dx, dy, dz, radius):
    """Rounded rectangle in XZ extruded in +Y."""
    core = Part.makeBox(dx - 2 * radius, dy, dz, V(x + radius, y, z))
    core = core.fuse(Part.makeBox(dx, dy, dz - 2 * radius, V(x, y, z + radius)))
    for xx in (x + radius, x + dx - radius):
        for zz in (z + radius, z + dz - radius):
            core = core.fuse(Part.makeCylinder(radius, dy, V(xx, y, zz), V(0, 1, 0)))
    return core.removeSplitter()


def polygon_prism(points, z, height):
    wire = Part.makePolygon([V(x, y, z) for x, y in points] + [V(points[0][0], points[0][1], z)])
    return Part.Face(wire).extrude(V(0, 0, height))


def blade(cx, cy, z, theta, r1=6.0, r2=19.2):
    """A swept, thin fan blade with a curved leading edge."""
    # Six points give each blade a visible sweep instead of a flat radial wedge.
    samples = ((r1, -13), (r1 + 2.0, -5), (r2 - 1.0, 5), (r2, 17),
               (r2 - 1.5, 23), (r1 + 1.0, 10))
    pts = []
    for radius, offset in samples:
        angle = math.radians(theta + offset)
        pts.append((cx + radius * math.cos(angle), cy + radius * math.sin(angle)))
    return polygon_prism(pts, z, 0.72)


def annulus(cx, cy, z, outer_radius, inner_radius, height):
    outer = Part.makeCylinder(outer_radius, height, V(cx, cy, z))
    inner = Part.makeCylinder(inner_radius, height + 0.2, V(cx, cy, z - 0.1))
    return outer.cut(inner)


def add_feature(doc, group, name, label, shape, color, transparency=0):
    old = doc.getObject(name)
    if old is not None:
        doc.removeObject(old.Name)
    obj = doc.addObject("Part::Feature", name)
    obj.Label = label
    obj.Shape = shape
    obj.ViewObject.ShapeColor = color
    obj.ViewObject.LineColor = (0.10, 0.10, 0.10)
    obj.ViewObject.Transparency = transparency
    group.addObject(obj)
    return obj


def hide_old_gpu_objects(doc):
    # Existing broad GPU objects overlap the replacement card.  Keep the source
    # document intact, but make only the old GPU groups and explicit GPU
    # children invisible.  Generic names such as FanFrame belong to the case
    # airflow and must remain visible.
    explicit = {
        "VideoCard", "Shroud", "Hubs", "GpuBrand", "GpuHubEdge",
        "GpuSidePlates", "VideoTongues", "Aux", "LP", "CardCatch",
        "GpuBackplate", "GpuBackplateEdge", "GpuBackplatePads",
        "GpuShroudBosses", "GpuShroudRails", "GpuShroudTabs",
        "GpuRearBracketDetail", "GpuRearBracketScrews",
    }
    old_groups = {"GpuDetail", "AstraGpuRefined"}
    for obj in doc.Objects:
        if obj.Name == "GPURealAstra":
            continue
        hide = obj.Name in explicit or obj.Name in old_groups or obj.Name.startswith("AstraGpuRefined_")
        if not hide:
            for group_name in old_groups:
                group = doc.getObject(group_name)
                if group is not None and hasattr(group, "Group") and obj in group.Group:
                    hide = True
                    break
        if hide:
            try:
                obj.ViewObject.Visibility = False
            except Exception:
                pass


src = App.getDocument(SRC)
if src is None:
    raise RuntimeError("source document is not open: " + SRC)

if OUT.exists():
    try:
        old = App.getDocument(OUT.stem)
        if old:
            App.closeDocument(old.Name)
    except Exception:
        pass

src.saveCopy(str(OUT))
doc = App.openDocument(str(OUT))
hide_old_gpu_objects(doc)

old_group = doc.getObject("GPURealAstra")
if old_group is not None:
    for child in list(old_group.Group):
        doc.removeObject(child.Name)
    doc.removeObject(old_group.Name)

gpu = doc.addObject("App::DocumentObjectGroup", "GPURealAstra")
gpu.Label = "04B   GIGABYTE 风格 · 半高三风扇真实外观"
gpu.addProperty("App::PropertyString", "ReferenceSource", "Reference")
gpu.ReferenceSource = "GIGABYTE GV-N4060OC-8GL official specification: https://www.gigabyte.com/Graphics-Card/GV-N4060OC-8GL/sp"
gpu.addProperty("App::PropertyString", "ReferenceCardSize", "Reference")
gpu.ReferenceCardSize = "182 x 69 x 40 mm (L x W x H), low-profile dual-slot envelope"
gpu.addProperty("App::PropertyString", "AssemblyEnvelope", "Reference")
gpu.AssemblyEnvelope = "X=42..111 mm, Y=13..195 mm, Z=56.7..97.3 mm in ITX200 coordinates"
gpu.addProperty("App::PropertyString", "ModelNotes", "Reference")
gpu.ModelNotes = "Three 42 mm thin fans, swept blades, raised guard rings, side fin stack, backplate, low-profile bracket and three display interfaces follow the supplied photograph."

# Appearance palette.
pcb_green = (0.055, 0.20, 0.10)
black = (0.035, 0.045, 0.060)
graphite = (0.11, 0.13, 0.16)
dark_graphite = (0.055, 0.065, 0.08)
silver = (0.62, 0.66, 0.70)
aluminium = (0.42, 0.46, 0.50)
blue = (0.06, 0.16, 0.72)
brass = (0.72, 0.50, 0.16)

# Existing card envelope in the assembly: 182 x 69 x 40 mm.
x0, y0 = 43.5, 14.0
card_w, card_l = 66.0, 181.0
z_pcb = 57.2

# PCB, edge keep-out and rear I/O bracket.
add_feature(doc, gpu, "GPUReal_PCB", "显卡 PCB · 182 x 66 x 1.6", rounded_xy(x0, y0, z_pcb, card_w, card_l, 1.6, 1.8), pcb_green)
backplate = rounded_xy(x0 - 0.4, y0 - 0.2, 56.45, card_w + 0.8, card_l + 0.4, 0.75, 1.4)
slot_tools = []
for sy in (35, 53, 71, 89, 107, 125, 143, 161):
    slot_tools.append(Part.makeBox(28.0, 5.0, 1.3, V(62.0, sy, 56.2)))
for sx, sy in ((47.2, 18.5), (106.2, 18.5), (47.2, 190.3), (106.2, 190.3)):
    slot_tools.append(Part.makeCylinder(2.0, 1.4, V(sx, sy, 56.2)))
backplate = backplate.cut(Part.makeCompound(slot_tools))
add_feature(doc, gpu, "GPUReal_Backplate", "显卡背板 · 开槽减重与四角定位孔", backplate, graphite)

bracket = rounded_xz(43.5, 194.7, 58.6, 66.0, 2.1, 37.3, 1.1)
port_tools = [
    Part.makeBox(11.0, 2.8, 6.0, V(48.0, 194.3, 64.0)),
    Part.makeBox(11.0, 2.8, 6.0, V(62.0, 194.3, 64.0)),
    Part.makeBox(11.0, 2.8, 6.0, V(76.0, 194.3, 64.0)),
]
bracket = bracket.cut(Part.makeCompound(port_tools))
add_feature(doc, gpu, "GPUReal_LowProfileBracket", "半高后挡板 · 三接口开口", bracket, silver)
add_feature(doc, gpu, "GPUReal_BracketFlange", "后挡板折边与加强耳", Part.makeCompound([
    Part.makeBox(66.0, 1.6, 2.5, V(43.5, 193.2, 58.5)),
    Part.makeBox(66.0, 1.6, 2.5, V(43.5, 193.2, 93.4)),
]), aluminium)

# DisplayPort / HDMI metal shells and dark inner tongues.
for idx, px in enumerate((48.0, 62.0, 76.0), 1):
    add_feature(doc, gpu, f"GPUReal_PortShell{idx}", f"视频接口金属壳 {idx}", rounded_xz(px, 195.0, 64.7, 11.0, 2.6, 4.6, 0.45), dark_graphite)
    add_feature(doc, gpu, f"GPUReal_PortTongue{idx}", f"视频接口绝缘芯 {idx}", Part.makeBox(7.5, 2.7, 1.2, V(px + 1.75, 195.1, 66.4)), blue)
    add_feature(doc, gpu, f"GPUReal_PortScrews{idx}", f"接口固定螺钉 {idx}", Part.makeCompound([
        Part.makeCylinder(0.8, 1.0, V(px + 1.8, 197.5, 65.2), V(0, 1, 0)),
        Part.makeCylinder(0.8, 1.0, V(px + 9.2, 197.5, 65.2), V(0, 1, 0)),
    ]), brass)

# Aluminium base and dense side fin stack.  Fins are individual solids so the
# side profile remains inspectable and printable.
base = rounded_xy(46.0, 17.0, 59.1, 61.0, 175.0, 3.0, 1.3)
add_feature(doc, gpu, "GPUReal_HeatsinkBase", "GPU 铝合金底板 · 61 x 175 x 3", base, aluminium)
fins = []
for i in range(34):
    fy = 20.0 + i * 4.95
    # Each fin is a thin XZ profile extruded along the card's Y axis.  The
    # sloped top edge clears the shroud while retaining a real fin-stack side
    # silhouette.
    profile = [(106.0, 61.1), (110.0, 61.1), (110.0, 88.6), (108.8, 90.1), (106.0, 89.2)]
    wire = Part.makePolygon([V(px, fy, pz) for px, pz in profile] + [V(profile[0][0], fy, profile[0][1])])
    fin = Part.Face(wire).extrude(V(0, 2.45, 0))
    fins.append(fin)
add_feature(doc, gpu, "GPUReal_SideFins", "侧面铝合金鳍片阵列 · 34 片", Part.makeCompound(fins), silver)
add_feature(doc, gpu, "GPUReal_FinRails", "鳍片端部压条与热管座", Part.makeCompound([
    Part.makeBox(4.2, 174.0, 1.4, V(105.8, 17.5, 60.0)),
    Part.makeBox(4.2, 174.0, 1.4, V(105.8, 17.5, 89.1)),
]), aluminium)

# Shroud outer contour.  The clipped corners and raised nose reproduce the
# angular GIGABYTE-style plastic cover around the three fans.
outer_points = [(44.0, 16.0), (47.5, 14.0), (104.8, 14.0), (109.5, 18.5),
                (109.5, 190.5), (105.3, 194.5), (47.3, 194.5), (44.0, 191.0)]
shroud = polygon_prism(outer_points, 94.0, 3.2)
centres = ((76.8, 44.5), (76.8, 98.8), (76.8, 153.1))
for cx, cy in centres:
    shroud = shroud.cut(Part.makeCylinder(21.0, 3.6, V(cx, cy, 93.8)))
add_feature(doc, gpu, "GPUReal_Shroud", "三风扇主风罩 · clipped contour / 42 mm openings", shroud, black)

# Raised guard rings, screws and shallow side intake rails.
rings = []
screws = []
for cx, cy in centres:
    rings.append(annulus(cx, cy, 97.0, 22.2, 20.1, 1.6))
    rings.append(annulus(cx, cy, 98.6, 20.9, 20.0, 0.55))
    for angle in (45, 135, 225, 315):
        a = math.radians(angle)
        screws.append(Part.makeCylinder(1.05, 1.25, V(cx + 20.8 * math.cos(a), cy + 20.8 * math.sin(a), 98.0)))
add_feature(doc, gpu, "GPUReal_FanGuardRings", "三枚风扇护环 · stepped raised lip", Part.makeCompound(rings), graphite)
add_feature(doc, gpu, "GPUReal_FanGuardScrews", "风扇护环固定螺钉 · 12 枚", Part.makeCompound(screws), brass)
vent_bars = []
for sy in (25, 31, 174, 180):
    vent_bars.append(Part.makeBox(12.0, 2.0, 1.0, V(48.0, sy, 97.0)))
    vent_bars.append(Part.makeBox(12.0, 2.0, 1.0, V(94.0, sy, 97.0)))
add_feature(doc, gpu, "GPUReal_ShroudVents", "风罩两侧进气栅格", Part.makeCompound(vent_bars), dark_graphite)

# Three thin axial fans with swept blades and individual hubs.
rotors = []
hubs = []
for fan_index, (cx, cy) in enumerate(centres, 1):
    rotors.extend(blade(cx, cy, 97.65, fan_index * 4.0 + k * 40.0) for k in range(9))
    hubs.append(Part.makeCylinder(6.2, 1.25, V(cx, cy, 97.45)))
    hubs.append(annulus(cx, cy, 98.55, 6.3, 5.5, 0.35))
add_feature(doc, gpu, "GPUReal_FanBlades", "三枚九叶薄扇 · swept blade surfaces", Part.makeCompound(rotors), dark_graphite)
add_feature(doc, gpu, "GPUReal_FanHubs", "三枚风扇轮毂与轴承盖", Part.makeCompound(hubs), silver)
hub_marks = []
for cx, cy in centres:
    hub_marks.append(Part.makeCylinder(2.0, 0.35, V(cx, cy, 98.9)))
add_feature(doc, gpu, "GPUReal_HubBadges", "轮毂中心铭牌", Part.makeCompound(hub_marks), blue)

# Four visible backplate screws and a side power socket.
bp_screws = [Part.makeCylinder(1.45, 1.2, V(x, y, 57.15)) for x, y in ((47.2, 18.5), (106.2, 18.5), (47.2, 190.3), (106.2, 190.3))]
add_feature(doc, gpu, "GPUReal_BackplateScrews", "背板固定螺钉 · 四角", Part.makeCompound(bp_screws), brass)
socket = rounded_xz(47.0, 20.0, 61.0, 8.2, 3.0, 8.0, 1.0)
socket = socket.cut(Part.makeBox(5.0, 3.2, 4.0, V(48.6, 19.8, 63.0)))
add_feature(doc, gpu, "GPUReal_AuxSocket", "显卡辅助供电接口", socket, dark_graphite)

doc.recompute()
bad = []
for obj in gpu.Group:
    if hasattr(obj, "Shape") and (obj.Shape.isNull() or not obj.Shape.isValid()):
        bad.append(obj.Name)
    elif hasattr(obj, "Shape"):
        bb = obj.Shape.BoundBox
        if bb.XMin < 40 or bb.XMax > 114 or bb.YMin < 10 or bb.YMax > 201 or bb.ZMin < 54 or bb.ZMax > 101:
            bad.append(obj.Name + "[envelope]")
if bad:
    raise RuntimeError("invalid or out-of-envelope GPU shapes: " + ", ".join(bad))

doc.recompute()
doc.saveAs(str(OUT))
try:
    import FreeCADGui as Gui
    Gui.activeDocument().activeView().viewAxonometric()
    Gui.activeDocument().activeView().fitAll()
    Gui.activeDocument().activeView().saveImage(str(PREVIEW_DIR / "gpu_real_astra_overview.png"), 1400, 950, "Current")
    Gui.activeDocument().activeView().setCameraOrientation("0 0 0 1")
    Gui.activeDocument().activeView().saveImage(str(PREVIEW_DIR / "gpu_real_astra_top.png"), 1400, 950, "Current")
except Exception:
    pass
print("GPU_REAL_ASTRA_SAVED", OUT)
print("GPU_REAL_ASTRA_OBJECTS", len(gpu.Group))
print("GPU_REAL_ASTRA_VALID", len(bad) == 0)
