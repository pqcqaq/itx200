"""Detail pass for the GPU, Flex PSU and PCIe 4.0 riser cable.

Run this inside the open ITX200_Fit_AORUS FreeCAD document.  It keeps the
original envelope and adds separate, editable detail groups.
"""
import FreeCAD as App
import Part
from FreeCAD import Vector as V
from pathlib import Path

DOC_NAME = "ITX200_Fit_AORUS"
BUILD = Path(__file__).resolve().parent.parent / "build"
OUT = BUILD / "gpu_psu_detail" / "ITX200_Fit_AORUS.FCStd"
PREVIEW = BUILD / "previews" / "gpu_psu_detail.png"
OUT.parent.mkdir(parents=True, exist_ok=True)
PREVIEW.parent.mkdir(exist_ok=True)
doc = App.getDocument(DOC_NAME)

def box(x, y, z, dx, dy, dz):
    return Part.makeBox(dx, dy, dz, V(x, y, z))

def cyl(x, y, z, r, h, direction=V(0, 0, 1)):
    return Part.makeCylinder(r, h, V(x, y, z), direction)

def rounded(shape, r):
    try:
        return shape.makeFillet(r, shape.Edges)
    except Exception:
        return shape

def add(group, name, label, shape, color, transparency=0):
    old = doc.getObject(name)
    if old is not None:
        doc.removeObject(name)
    o = doc.addObject("Part::Feature", name)
    o.Label = label
    o.Shape = shape
    o.ViewObject.ShapeColor = color
    o.ViewObject.LineColor = (0.12, 0.12, 0.12)
    o.ViewObject.Transparency = transparency
    group.addObject(o)
    return o

def reset_group(name, label):
    old = doc.getObject(name)
    if old:
        for child in list(old.Group):
            doc.removeObject(child.Name)
        doc.removeObject(name)
    g = doc.addObject("App::DocumentObjectGroup", name)
    g.Label = label
    return g

black = (0.055, 0.065, 0.08)
graphite = (0.16, 0.18, 0.21)
nickel = (0.66, 0.68, 0.70)
darknickel = (0.34, 0.36, 0.39)
brass = (0.79, 0.60, 0.24)
red = (0.75, 0.11, 0.08)
blue = (0.08, 0.20, 0.72)
green = (0.10, 0.42, 0.24)

# GPU detail group. The reference card remains 182 x 69 x 40 mm.
gpu = reset_group("GpuDetail", "04A   显卡细节 · 背板 / 风罩加强 / 后挡板")
back = box(43.2, 14.0, 55.85, 66.6, 181.0, 0.65)
back = back.cut(Part.makeCompound([cyl(x, y, 55.7, 2.0, 1.2) for x, y in ((47,18),(106,18),(47,191),(106,191))]))
slots = []
for y in range(32, 181, 12):
    slots.append(box(57.0, y, 55.6, 35.0, 5.0, 1.1))
back = back.cut(Part.makeCompound(slots))
add(gpu, "GpuBackplate", "显卡背板 · 开槽减重", back, graphite)
add(gpu, "GpuBackplateEdge", "显卡背板边缘折边", Part.makeCompound([
    box(43.2, 14.0, 55.85, 66.6, 1.0, 1.7), box(43.2, 194.0, 55.85, 66.6, 1.0, 1.7),
    box(43.2, 14.0, 55.85, 1.0, 181.0, 1.7), box(108.8, 14.0, 55.85, 1.0, 181.0, 1.7)]), darknickel)
add(gpu, "GpuBackplatePads", "背板绝缘隔离柱", Part.makeCompound([
    cyl(x, y, 56.45, 2.7, 1.0) for x, y in ((47,18),(106,18),(47,191),(106,191))]), (0.45,0.46,0.47))

# Fan shroud corner bosses and support rails, matching a printed / machined cover.
bosses = []
for cy in (42, 96, 150):
    for x, y in ((60, cy-22), (108, cy-22), (60, cy+22), (108, cy+22)):
        bosses.append(cyl(x, y, 95.8, 2.35, 1.2))
add(gpu, "GpuShroudBosses", "风罩安装柱与螺钉座", Part.makeCompound(bosses), darknickel)
rails = [box(57.0, 17.0, 96.2, 2.0, 166.0, 0.7), box(108.5, 17.0, 96.2, 2.0, 166.0, 0.7)]
add(gpu, "GpuShroudRails", "风罩纵向加强筋", Part.makeCompound(rails), graphite)
corner_tabs = []
for y in (14.5, 190.8):
    corner_tabs.extend([box(57.0, y, 96.0, 12.0, 2.0, 1.0), box(98.0, y, 96.0, 12.0, 2.0, 1.0)])
add(gpu, "GpuShroudTabs", "风罩端部防翘耳", Part.makeCompound(corner_tabs), black)

# Low-profile PCIe rear bracket strengthening ears and screws.
bracket = Part.makeCompound([
    box(44.0, 194.2, 58.5, 64.0, 1.1, 38.0),
    box(44.0, 193.0, 59.0, 7.5, 2.0, 4.0), box(100.5, 193.0, 59.0, 7.5, 2.0, 4.0)])
bracket = bracket.cut(Part.makeCompound([box(48, 192.5, 62.0, 11, 3, 4), box(79,192.5,62.0,11,3,4)]))
add(gpu, "GpuRearBracketDetail", "显卡后挡板 · 加强耳与开口", bracket, nickel)
rear_screws = []
for x in (47.8, 104.2):
    rear_screws.append(cyl(x, 192.7, 89.0, 2.0, 1.2, V(0,1,0)))
add(gpu, "GpuRearBracketScrews", "后挡板固定螺钉", Part.makeCompound(rear_screws), darknickel)

# Flex PSU details, kept within the existing 150 x 81.5 x 40.5 envelope.
psu = reset_group("FlexDetail", "05A   FLEX-500W 细节 · 风扇护网 / 接口 / 固定孔")
fan_guard = cyl(135.5, 195.4, 77.0, 17.5, 1.0, V(0,1,0)).cut(cyl(135.5,195.2,77.0, 15.6, 1.4, V(0,1,0)))
guard_bars = [box(119.0,195.2,76.6, 33.0, 1.0, 0.8), box(135.1,195.2,60.5, 0.8, 1.0, 33.0)]
add(psu, "PsuFanGuard", "电源风扇护网", fan_guard.fuse(Part.makeCompound(guard_bars)), nickel)
add(psu, "PsuFanGuardScrews", "风扇护网四角螺钉", Part.makeCompound([
    cyl(x,195.0,z,1.25,1.4,V(0,1,0)) for x,z in ((120,62),(151,62),(120,92),(151,92))]), darknickel)
mounts = []
for x, z in ((121,61),(121,93),(191.7,93)):
    mounts.append(cyl(x, 194.9, z, 2.8, 1.4, V(0,1,0)).cut(cyl(x,194.7,z,1.65,1.8,V(0,1,0))))
add(psu, "PsuMountBosses", "FLEX 三点固定孔加强圈", Part.makeCompound(mounts), nickel)
bezel = rounded(box(168.0, 194.7, 59.0, 24.5, 2.0, 31.5), 1.0)
bezel = bezel.cut(box(170.0,194.3,62.0,20.5,2.8,25.5))
add(psu, "PsuACBezel", "IEC C14 输入接口外框", bezel, darknickel)
ac_pins = [box(173.5+i*7.0, 194.0, 67.0, 1.6, 2.0, 4.0) for i in range(3)]
add(psu, "PsuACPins", "IEC 输入端子三极", Part.makeCompound(ac_pins), nickel)
vents = []
for i in range(12):
    vents.append(box(119.0+i*5.5, 82.0, 97.05, 3.0, 10.0, .45))
add(psu, "PsuTopVents", "电源顶盖通风槽", Part.makeCompound(vents), darknickel)
add(psu, "PsuLabelCorner", "电源铭牌折角", box(118.0, 98.5, 97.06, 69.0, 1.2, .12), red)

# PCIe 4.0 dual reverse riser. Three flat ribbons are deliberately kept as
# separate solids so a printed cable guide can be checked independently.
riser = reset_group("RiserCableDetail", "07A   PCIe 4.0 双反向延长线 · L 200 / 孔距 108")
connector1 = rounded(box(31.0, 24.0, 58.7, 14.5, 10.5, 5.2), .9)
connector2 = rounded(box(31.0, 170.0, 58.7, 14.5, 10.5, 5.2), .9)
add(riser, "RiserConnectorLower", "PCIe 4.0 反向连接器 A", connector1, black)
add(riser, "RiserConnectorUpper", "PCIe 4.0 反向连接器 B", connector2, black)
pins_a = [box(33.2+i*0.58, 24.0, 59.5, .30, 10.4, .45) for i in range(20)]
pins_b = [box(33.2+i*0.58, 170.0, 59.5, .30, 10.4, .45) for i in range(20)]
add(riser, "RiserConnectorPins", "PCIe 金手指触点", Part.makeCompound(pins_a+pins_b), brass)
ears = []
for y in (25.0, 168.7):
    ears.extend([box(30.0,y,59.0,2.0,3.0,4.2), box(44.5,y,59.0,2.0,3.0,4.2)])
add(riser, "RiserConnectorEars", "连接器固定耳", Part.makeCompound(ears), graphite)
ribbons = []
for i in range(3):
    x = 34.3 + i*2.4
    ribbon = box(x, 34.5, 59.2+i*.18, 1.55, 135.0, .48)
    ribbon = ribbon.fuse(box(x, 31.5, 59.0+i*.18, 1.55, 4.2, .48))
    ribbon = ribbon.fuse(box(x, 169.5, 59.0+i*.18, 1.55, 4.2, .48))
    ribbons.append(ribbon)
add(riser, "RiserFlatRibbons", "三条 PCIe 4.0 扁平带状线", Part.makeCompound(ribbons), black)
guides = []
for y in (48.0, 156.0):
    guides.append(cyl(37.0, y, 59.0, 2.6, 1.0))
add(riser, "RiserGuideHoles", "线束导向孔 · 孔距 108 mm", Part.makeCompound(guides), nickel)
add(riser, "RiserBendGuide", "线束弯曲半径导向块 R8", Part.makeCompound([
    box(31.5, 31.0, 58.5, 16.0, 3.0, 1.0), box(31.5, 169.5, 58.5, 16.0, 3.0, 1.0)]), darknickel)
add(riser, "RiserLabel", "PCIe 4.0 · 200 mm", box(31.5, 89.0, 59.75, 14.0, .4, .08), blue)

doc.recompute()
doc.saveAs(str(OUT))
try:
    import FreeCADGui as Gui
    Gui.activeDocument().activeView().viewAxonometric()
    Gui.activeDocument().activeView().fitAll()
    Gui.activeDocument().activeView().saveImage(str(PREVIEW), 1200, 850, "Current")
except Exception as exc:
    print("PREVIEW_WARNING", exc)
print("GPU_PSU_DETAIL_SAVED", OUT)
print("GROUPS", gpu.Name, psu.Name, riser.Name)
