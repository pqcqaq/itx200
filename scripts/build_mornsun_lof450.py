"""Recreate the 12 V LOF450-20B12 from the B/9 drawing and product photographs.

Execute in FreeCAD's GUI Python console with __file__ set to this script.
Dimensions are millimetres. The board occupies Z=3..4.6, so Z=0 includes
the maximum solder-side projection. See references/lof450/README.md.
"""

import json
from itertools import combinations
from pathlib import Path

import FreeCAD as App
import FreeCADGui as Gui
import Part
from FreeCAD import Vector as V

ROOT = Path(__file__).resolve().parents[1]
NAME = "MORNSUN_LOF450_20B12"
OUT = ROOT / "cad/components/rebuilt" / (NAME + ".FCStd")
REF = ROOT / "references/lof450"
PREVIEW = ROOT / "previews/lof450"
for directory in (OUT.parent, REF, PREVIEW):
    directory.mkdir(parents=True, exist_ok=True)

if any(d.FileName and Path(d.FileName).resolve() == OUT for d in App.listDocuments().values()):
    raise RuntimeError("Close the LOF450-20B12 document before regenerating it.")

doc = App.newDocument(NAME)
doc.Label = "MORNSUN LOF450-20B12  |  12 V  ·  33.3 A"
root = doc.addObject("App::Part", "LOF450")
root.Label = "金升阳 LOF450-20B12  ·  127 × 76.2 × 38.5 mm"
for key, value in {
    "Drawing": "MORNSUN LOF450-20Bxx, 2025.09.05 B/9, p.5",
    "Envelope": "127 × 76.2 mm, H ≤ 38.5 mm, PCB 1.6 mm, underside ≤ 3 mm",
    "Mounting": "4 × Ø3.5, 115.8 ± 0.25 × 64.8 ± 0.25 mm",
    "Output": "12 V, 20.8 A (air cooling) / 33.3 A (25 CFM)",
    "DetailBasis": "Unspecified part outlines reconstructed from B/9 views and photos. See references/lof450/README.md.",
}.items():
    root.addProperty("App::PropertyString", key, "Manufacturer")
    setattr(root, key, value)

X, Y, Z = V(1, 0, 0), V(0, 1, 0), V(0, 0, 1)
PCB = (0.035, 0.45, 0.28)
MASK = (0.10, 0.55, 0.32)
SILK = (0.93, 0.95, 0.87)
TIN = (0.79, 0.81, 0.83)
STEEL = (0.50, 0.54, 0.58)
BLACK = (0.125, 0.132, 0.15)
PLATE = (0.21, 0.215, 0.235)
CORE = (0.17, 0.18, 0.20)
COPPER = (0.88, 0.43, 0.15)
AMBER = (0.86, 0.54, 0.11)
TAPE = (0.98, 0.88, 0.56)
IVORY = (0.97, 0.96, 0.88)
BLUE = (0.07, 0.32, 0.70)
NAVY = (0.12, 0.15, 0.21)
RED = (0.44, 0.13, 0.09)
FONT = "C:/Windows/Fonts/arialbd.ttf"
TOP = 4.6
MOUNTS = [(5.6, 5.7), (121.4, 5.7), (121.4, 70.5), (5.6, 70.5)]


def group(name, label):
    folder = doc.getObject("PSU_Group_Folders")
    if folder is None:
        folder = doc.addObject("App::DocumentObjectGroup", "PSU_Group_Folders")
        folder.Label = "显示分组（可整组切换散热片/磁件/接口显隐）"
    g = doc.addObject("App::DocumentObjectGroup", name)
    g.Label = label
    folder.addObject(g)
    return g


def add(g, name, label, shape, colour):
    if isinstance(shape, list):
        shape = Part.makeCompound(shape)
    obj = doc.addObject("Part::Feature", name)
    obj.Label = label
    obj.Shape = shape
    obj.ViewObject.ShapeColor = colour
    obj.ViewObject.DisplayMode = "Shaded"
    obj.ViewObject.Deviation = 0.12
    obj.ViewObject.AngularDeflection = 10
    root.addObject(obj)
    g.addObject(obj)
    return obj


def box(x, y, z, dx, dy, dz, radius=0, axis=Z):
    s = Part.makeBox(dx, dy, dz, V(x, y, z))
    if radius:
        edges = [e for e in s.Edges if abs(e.tangentAt(0).dot(axis)) > 0.99]
        s = s.makeFillet(radius, edges)
    return s


def cyl(x, y, z, r, length, axis=Z):
    return Part.makeCylinder(r, length, V(x, y, z), axis)


def ring(x, y, z, outer, inner, length, axis=Z):
    center = V(x, y, z)
    return Part.makeCylinder(outer, length, center, axis).cut(
        Part.makeCylinder(inner, length + 0.2, center - axis * 0.1, axis))


def panel(points, z, gauge):
    loop = [V(x, y, z) for x, y in points]
    return Part.Face(Part.makePolygon(loop + [loop[0]])).extrude(Z * gauge)


def print_text(text, height, center, ux=X, uy=Y):
    outlines = Part.makeWireString(text, FONT, height, 0)
    solid = Part.makeCompound([
        Part.makeFace(loops, "Part::FaceMakerBullseye").extrude(Z * 0.035)
        for loops in outlines if loops
    ])
    bb = solid.BoundBox
    solid.translate(V(-bb.Center.x, -bb.Center.y, -bb.ZMin))
    rotation = App.Rotation(ux, uy, ux.cross(uy), "ZXY")
    solid.Placement = App.Placement(V(*center), rotation).multiply(solid.Placement)
    return solid


def screw(x, y, z, r, h):
    head = cyl(x, y, z, r, h)
    top_edges = [e for e in head.Edges if e.CenterOfMass.z > z + h - 0.01]
    head = head.makeFillet(0.24 * h, top_edges)
    recess = box(x - 0.70*r, y - 0.14*r, z + h*0.44, 1.4*r, 0.28*r, h)
    recess = recess.fuse(box(x - 0.14*r, y - 0.70*r, z + h*0.44, 0.28*r, 1.4*r, h))
    return head.cut(recess)


def outline(x, y, w, d):
    return box(x, y, TOP, w, d, 0.035, 0.4).cut(
        box(x+0.18, y+0.18, TOP-0.05, w-0.36, d-0.36, 0.2, 0.22))


board = group("Substrate", "01  电路板  ·  孔位、焊盘、丝印")
ac = group("Mains", "02  交流输入  ·  插座、保险、滤波器件")
primary = group("Primary", "03  初级磁件  ·  双绕组电感与变压器")
bulk = group("Bulk", "04  电容与中间级器件")
power = group("Secondary", "05  输出变压器  ·  绕组、绝缘和磁芯")
ctrl = group("Controls", "06  控制板  ·  CN2、CN5、CN6、ADJ")
dc = group("Output", "07  直流输出  ·  双 M4 接线端子")
sink_a = group("PrimaryPlate", "08  初级散热片  ·  开窗、百叶、折边、铭牌")
sink_b = group("SecondaryPlate", "09  次级散热片  ·  槽孔、压片、折边")
solder = group("Underside", "10  焊接面  ·  引脚、焊点和贴片器件")

# Datum and nominal mounting pattern taken from the dimensioned B/9 drawing.
pcb = box(0, 0, 3, 127, 76.2, 1.6, 1.5)
pcb = pcb.cut(Part.makeCompound([cyl(x, y, 2, 1.75, 4) for x, y in MOUNTS]))
add(board, "PCB", "FR-4  ·  127 × 76.2 × 1.6  ·  4 × Ø3.5", pcb, PCB)
add(board, "MountPads", "四角镀锡环  ·  双面", [
    ring(x, y, z, 3.3, 1.75, 0.065) for x, y in MOUNTS for z in (2.935, TOP)
], TIN)
add(board, "Registration", "元件轮廓及安装孔丝印", [
    ring(x, y, TOP, 3.97, 3.76, 0.035) for x, y in MOUNTS
] + [outline(*r) for r in [
    (0.65, 16.9, 9.5, 13.7), (10.6, 0.6, 9.3, 9.2), (21.1, 0.4, 23.9, 16.2),
    (12, 49.3, 33.7, 26.1), (63, 39, 17.0, 36.6), (76.0, 0.6, 21.5, 35.6),
    (113.8, 18.7, 13.1, 9.8), (113.8, 39.8, 13.1, 9.8)
]], SILK)
add(board, "PCBText", "板号及极性丝印", [
    print_text("LOF450-20B12", 1.05, (52.3, 74.8, TOP)),
    print_text("L", 1.5, (6, 31.9, TOP)), print_text("N", 1.5, (4, 15.6, TOP)),
    print_text("PE", 1.15, (8.4, 10, TOP)), print_text("CN5", 1.1, (123, 10.6, TOP)),
    print_text("CN2", 1.1, (122.5, 56.7, TOP)),
    print_text("+", 1.7, (115.0, 30.2, TOP)), print_text("-", 1.7, (115.0, 38.8, TOP))
], SILK)

# The centre AC position is NC in the mechanical drawing and in the photograph.
add(ac, "ACHeader", "VH 交流针座  ·  3.96 mm 间距  ·  中位空脚", [
    box(1.4, 17.79, TOP, 7.3, 11.82, 2.7, 0.3),
    box(1.4, 17.79, 7.3, 1.15, 11.82, 6.1),
    box(1.2, 18.32, 13.4, 1.85, 10.76, 0.85, 0.18),
    *[box(2.55, y, 7.3, 2.3, 0.8, 3.8) for y in (17.79, 28.81)]
], IVORY)
add(ac, "ACProngs", "L / N  ·  插针与倒角", [
    box(5.3, y-0.55, 7.3, 1.1, 1.1, 7.0, 0.12)
    for y in (19.74, 27.66)
] + [Part.makeCone(0.55, 0.25, 0.9, V(5.85, y, 14.3)) for y in (19.74, 27.66)], TIN)
blade = box(2.2, 11.36, TOP, 6.35, 0.78, 9.3, 0.45, Y)
blade = blade.cut(cyl(5.375, 11.2, 10.7, 0.92, 1.2, Y))
add(ac, "Earth", "接地插片与定位孔", blade, TIN)
for i, (x, y, r, z) in enumerate([(7.4, 35.5, 4.8, 12.0), (9.97, 8.23, 2.7, 10.4), (12.85, 3.48, 2.7, 10.4)]):
    disk = cyl(x-1.35, y, z, r, 2.7, X)
    disk = disk.makeFillet(1.0, [e for e in disk.Edges if e.Length > r*5])
    add(ac, "Disc", "蓝色圆片元件 %d" % (i+1), disk, BLUE)
    add(ac, "DiscLeads", "圆片引线 %d" % (i+1), [
        cyl(x, y+a, TOP, 0.28, z-r+0.55-TOP).cut(disk) for a in (-0.82, 0.82)
    ], TIN)
add(ac, "FilmCaps", "红棕色薄膜电容", [
    box(1.4, 31.3, TOP, 3.8, 3.4, 7.4, 0.45),
    box(7.4, 23.4, 7.3, 3.2, 6.0, 4.3, 0.4),
], RED)
add(ac, "InputBlock", "交流输入滤波模块", box(11.1, 10.5, TOP, 9.6, 20.0, 20.4, 0.65), CORE)
add(ac, "FuseCap", "白色保险座及端帽", [
    cyl(15.8, 8.4, 12.3, 4.1, 2.1, Y), cyl(15.8, 7.7, 12.3, 3.1, 0.7, Y)
], IVORY)
add(ac, "Relay", "输入继电器外壳", box(0.8, 47, TOP, 9.4, 15.8, 15.0, 0.5), CORE)
add(ac, "RelayID", "继电器外壳标记", [
    print_text("AC", 1.35, (0.8, 55, 13), -Y, Z),
    print_text("INPUT", 1.18, (0.8, 55, 10.3), -Y, Z)
], STEEL)

# Two enamelled windings on the green common-mode core at the near edge.
lead_clearance = Part.makeCompound([
    cyl(x+a, 3.2, 4.2, 0.34, 4.1) for x in (27.7, 38.1) for a in (-0.85, 0.85)
])
add(primary, "ChokeFeet", "共模电感骨架与支座", [
    box(22, 1.8, TOP, 21.8, 12.5, 2.5, 0.6).cut(lead_clearance),
    box(23.3, 3.0, 7.1, 19.2, 8.6, 0.9, 0.4).cut(lead_clearance)
], BLACK)
for i, x in enumerate((27.7, 38.1), 1):
    add(primary, "ChokeCore", "铁氧体芯柱 %d" % i, cyl(x, 7.3, 8, 3.65, 22.9), CORE)
    turns = [Part.makeTorus(4.23, 0.425, V(x, 7.3, 8.53+j*0.91)) for j in range(24)]
    add(primary, "ChokeWinding", "漆包铜线圈 %d  ·  绕组外观" % i, turns, COPPER)
    add(primary, "ChokeWire", "漆包线引出端 %d" % i, [
        cyl(x + a, 3.2, TOP, 0.31, 4.25).cut(turns[0]) for a in (-0.85, 0.85)
    ], COPPER)
add(primary, "ChokeBridge", "共模铁芯绿色绝缘桥", box(23.1, 4.15, 30.9, 19.5, 6.3, 2.1, 1.0), PCB)

# The shadow through the primary slots shows a second winding and its bobbin.
add(primary, "RearFormer", "内侧电感  ·  挡边和磁芯", [
    box(22.35, 17, TOP, 21.80, 22.9, 2.1, 0.6),
    box(22.35, 17, 6.7, 2.15, 22.9, 21.2, 0.3),
    box(42.0, 17, 6.7, 2.15, 22.9, 21.2, 0.3),
    cyl(24.5, 28.45, 17.4, 5.4, 17.5, X),
], CORE)
add(primary, "RearTurns", "内侧电感  ·  铜线与绝缘分隔", [
    Part.makeTorus(8.6, 0.49, V(25.1 + i * 1.07, 28.45, 17.4), X) for i in range(16)
], COPPER)
add(primary, "RearStraps", "内侧电感固定带", [
    ring(x, 28.45, 17.4, 9.5, 9.12, 1.2, X) for x in (26.3, 39.2)
], TAPE)

# Larger input magnetic part, with a light tape band over the bobbin.
add(primary, "FerriteFeet", "初级磁芯骨架", [
    box(12.3, 50, TOP, 32.4, 24.8, 2.0, 0.6),
    box(12.3, 50, 6.6, 3.2, 24.8, 25.3, 0.4),
    box(41.5, 50, 6.6, 3.2, 24.8, 25.3, 0.4),
], BLACK)
add(primary, "TransformerCore", "初级黑色磁芯与上盖", [
    box(15.5, 50, 6.6, 26, 24.8, 2.6),
    box(15.5, 50, 29.1, 26.0, 24.8, 2.8),
    box(15.5, 60.1, 9.2, 26.0, 4.6, 19.9),
], CORE)
add(primary, "TransformerTurns", "初级绕组  ·  铜箔层", [
    ring(28.5, 50.8+j*0.86, 19.15, 9.35, 6.8, 0.77, Y)
    for j in range(27) if j<10 or j>16
], COPPER)
add(primary, "TransformerTape", "淡黄色绝缘胶带与边沿", [
    box(12.25, 56.1, 31.9, 32.5, 12.6, 0.45, 0.2),
    box(11.8, 56.1, 6.75, 0.45, 12.6, 25.6),
    box(44.75, 56.1, 6.75, 0.45, 12.6, 25.6),
    box(13.4, 49.65, 8.5, 28.2, 0.35, 18.9),
    box(13.4, 74.8, 8.5, 28.2, 0.35, 18.9),
], TAPE)

# Main electrolytic can is laid on its side as in the third-angle drawing.
add(bulk, "BulkCan", "卧式电解电容  ·  绝缘套管", cyl(71.44, 41.4, 20.65, 7.93, 33.6, Y), NAVY)
add(bulk, "SleeveStripe", "极性条及方向标志", [
    box(69.25, 42.3, 28.58, 4.38, 31.8, 0.06, 0.15)
], STEEL)
add(bulk, "Polarity", "负极标记", [
    box(71.15, y, 28.64, 0.55, 3.25, 0.04) for y in (45, 53, 61, 69)
], BLACK)
add(bulk, "EndPlate", "防爆刻痕端盖与套管边", [
    cyl(71.44, 40.86, 20.65, 7.1, 0.54, Y),
    ring(71.44, 40.65, 20.65, 7.94, 7.1, 0.75, Y),
    ring(71.44, 75, 20.65, 7.94, 7.35, 0.45, Y)
], TIN)
add(bulk, "BulkSeat", "电解电容鞍座", [
    box(64, y, TOP, 14.9, 2.0, 12).cut(cyl(71.44, y-0.2, 20.65, 8, 2.4, Y))
    for y in (44.2, 70.8)
], CORE)
for i, (x, y, w, d, h, colour) in enumerate([
    (46.3, 1.0, 12.3, 16, 23.8, TAPE), (46.3, 18.8, 12.3, 12.4, 21, NAVY),
    (45.7, 36.3, 13.0, 11.5, 21, CORE), (46.8, 53.3, 11.6, 15.6, 23.6, BLACK),
    (65.5, 1.0, 7, 18.6, 20.2, NAVY), (65.1, 22, 8.5, 11.5, 16.7, RED),
    (80.3, 47.5, 4.9, 12.6, 16.4, TAPE), (82.2, 60.9, 7.2, 9.6, 17, BLACK)
]):
    add(bulk, "FilmBlock", "封装器件 %02d" % (i+1), box(x, y, TOP, w, d, h, 0.45), colour)
    add(bulk, "BlockCap", "绝缘封盖 %02d" % (i+1), box(x+0.25, y+0.25, TOP+h, w-0.5, d-0.5, 0.42, 0.25), CORE)

# Layered output transformer with visible winding loops and amber insulating wrap.
add(power, "OutputFormer", "输出变压器骨架", [
    box(76.6, 1.3, TOP, 20.0, 34.2, 2.6, 0.8),
    box(76.6, 1.3, 7.2, 20.0, 4.7, 26.2, 0.4),
    box(76.6, 30.8, 7.2, 20.0, 4.7, 26.2, 0.4),
    box(76.6, 6, 7.2, 20, 24.8, 1.96),
], CORE)
add(power, "OutputWindings", "次级多层宽铜绕组", [
    ring(77.82 + i*2.12, 18.4, 21.1, 11.8, 8.0, 1.76, X) for i in range(9)
], COPPER)
add(power, "Insulation", "层间白色绝缘纸", [
    ring(79.58 + i*2.12, 18.4, 21.1, 11.92, 7.97, 0.36, X) for i in range(8)
], IVORY)
add(power, "OutputSpine", "输出铁芯与绝缘垫", [
    cyl(76.85, 18.4, 21.1, 7.85, 19.6, X),
    box(77, 1.6, 33.4, 19.2, 4.15, 0.45, 0.2),
    box(77, 31.0, 33.4, 19.2, 4.15, 0.45, 0.2),
], PCB)
add(power, "OutputWrap", "金色绝缘胶带  ·  两端包边及窗口", [
    box(76.15, 1.0, 6.0, 0.45, 34.8, 27.6),
    box(96.6, 1.0, 6.0, 0.45, 34.8, 27.6),
    box(76.6, 0.6, 6.0, 20, 0.7, 27.8), box(76.6, 35.5, 6, 20, 0.55, 27.8),
    box(76.15, 0.6, 33.85, 20.9, 35.45, 0.28, 0.45).cut(
        box(78.3, 5.0, 33.6, 16.6, 26.55, 0.8, 0.55)),
], AMBER)
add(power, "OutputTape", "变压器外侧胶带折线", [
    box(76.9, 0.55, z, 19.4, 0.05, 0.30) for z in (8.1, 10.5, 28.9, 31.3)
], TAPE)

# Third-angle projection. The upper plug on the daughtercard faces +X.
add(ctrl, "DaughterPCB", "直立信号板  ·  CN6", box(81.3, 73.4, TOP, 33.2, 0.95, 33.9, 0.55, Y), PCB)
add(ctrl, "DividerPCB", "输出侧驱动板", box(85.55, 44.5, TOP, 0.85, 14.9, 28.9, 0.25, X), PCB)
add(ctrl, "DividerPads", "驱动板过孔及焊盘", [
    ring(85.49, y, z, 0.87, 0.42, 0.06, X)
    for y in (46.8, 56.9) for z in (23.4, 29.9)
], TIN)
add(ctrl, "ControlBus", "子板金属焊盘与排针", [
    box(82.1 + i*2.0, 73.32, 5.1, 0.96, 0.08, 2.5) for i in range(16)
] + [box(82.4+i*2, 72.84, TOP, 0.53, 0.48, 2.15) for i in range(16)], TIN)
for i, (x, z, w, h) in enumerate([(84.1, 25.5, 5.5, 4.0), (93, 17.5, 6.3, 5.4), (103.1, 21.8, 4.0, 4.2)]):
    add(ctrl, "DriverIC", "子板控制芯片 %d" % (i+1), box(x, 71.91, z, w, 1.49, h, 0.15, Y), BLACK)
    add(ctrl, "DriverICLegs", "鸥翼引脚 %d" % (i+1), [
        box(x + (j+0.5)*w/4, 72.78, sz, 0.36, 0.62, 1.15)
        for j in range(4) for sz in (z-1.15, z+h)
    ], TIN)
add(ctrl, "SMD", "子板贴片电阻与电容", [
    box(x, 72.82, z, 1.7, 0.58, 0.75) for x in (82.7, 86.0, 90.0, 95.6, 99.1)
    for z in (10.9, 13.1, 31.6, 34.1)
], AMBER)
add(ctrl, "SMDPads", "控制板元件焊端", [
    box(x+dx, 72.77, z, 0.51, 0.63, 0.75) for x in (82.7, 86.0, 90.0, 95.6, 99.1)
    for z in (10.9, 13.1, 31.6, 34.1) for dx in (-0.51, 1.7)
], TIN)
add(ctrl, "CN6Housing", "CN6  ·  待机与 PS_ON  ·  2 × 2 针", [
    box(107.5, 66.85, 31.4, 7, 6.55, 6.65, 0.15, X).cut(
        box(108.4, 67.5, 32.05, 6.5, 5.25, 5.35, 0.12, X)),
    box(110, 68.75, 38.05, 3.9, 2.8, 0.45),
], IVORY)
add(ctrl, "CN6Pins", "CN6  ·  2.00 mm 针距与弯脚", [
    box(108.4, 69.875+dy, 34.475+dz, 5.4, 0.5, 0.5)
    for dy in (-1, 1) for dz in (-1, 1)
] + [box(106.8, 66.9+j*2, 32.1, 0.7, 0.5, 5.3) for j in range(4)], TIN)
for name, x, y, rows, pitch, w, d in [
        ("CN2", 123.3, 52.7, 2, 2.0, 5.7, 6.15), ("CN5", 123.1, 14.95, 1, 2.5, 5.8, 5.5)]:
    shell = box(x-w/2, y-d/2, TOP, w, d, 7, 0.2)
    shell = shell.cut(box(x-w/2+0.54, y-d/2+0.54, 6, w-1.08, d-1.08, 6, 0.15))
    shell = shell.cut(box(x-w/2-0.1, y-0.74, 8.6, 1, 1.48, 3.4))
    add(ctrl, name+"Housing", name+"  ·  带定位缺口的插座", shell, IVORY)
    add(ctrl, name+"Pins", name+"  ·  %.2f mm 针距" % pitch, [
        box(x+(i-(rows-1)/2)*pitch-0.25, y+j*pitch/2-0.25, 6, 0.50, 0.50, 4.95)
        for i in range(rows) for j in (-1, 1)
    ], TIN)
add(ctrl, "Adjust", "ADJ  ·  输出调节器", [
    box(119.35, 57.32, TOP, 6.8, 5.66, 6.8, 0.4),
    box(119.4, 57.8, 11.4, 5.5, 4.7, 0.6, 0.15)
], BLUE)
trim = screw(0, 0, 0, 2.1, 0.8)
trim.rotate(V(), Y, 90)
trim.translate(V(126.15, 60.15, 8.0))
add(ctrl, "TrimScrew", "ADJ  ·  侧向十字槽", trim, TIN)

for key, y, label in (("Pos", 23.5, "+Vo"), ("Neg", 44.9, "−Vo")):
    cage = box(114.1, y-4.5, TOP, 12.4, 9, 10.75, 0.53, X)
    cage = cage.cut(box(117.7, y-3.28, 6.4, 9.2, 6.56, 5.55, 0.35, X))
    cage = cage.cut(cyl(122.15, y, 11.8, 2.0, 4.0))
    add(dc, key+"Terminal", "M4 输出端子  ·  "+label, cage, STEEL)
    add(dc, key+"Clamp", "端子压片与导电触点  ·  "+label, [
        box(118.4, y-3.12, 6.52, 7.83, 6.24, 0.72),
        box(118.2, y-3.13, 10.8, 7.3, 6.26, 1.0),
    ], COPPER)
    add(dc, key+"Screw", "M4 组合螺钉  ·  "+label, [
        cyl(122.15, y, 11.8, 1.98, 4.1),
        ring(122.15, y, 15.35, 3.75, 2, 0.55),
        screw(122.15, y, 15.9, 3.2, 1.8),
    ], TIN)
add(dc, "FilterCan", "输出滤波电容  ·  套管与顶盖", cyl(121.5, 34.1, TOP, 5.05, 17.7), NAVY)
vent = cyl(121.5, 34.1, 22.3, 4.55, 0.55)
for angle in range(0, 360, 120):
    slot = box(121.4, 33.99, 22.65, 4.31, 0.22, 0.4)
    slot.rotate(V(121.5, 34.1, 0), Z, angle)
    vent = vent.cut(slot)
add(dc, "YVent", "输出电容  ·  Y 形防爆刻痕", vent, TIN)
add(dc, "PowerPackages", "次级功率器件及绝缘垫", [
    box(101.9, y, TOP, 5.1, 9.8, 19.65, 0.3, X) for y in (1.1, 11.9, 22.5, 33.1, 43.7, 54.3)
], BLACK)
add(dc, "ThermalPads", "功率管导热垫", [
    box(107.0, y, 8.1, 0.55, 9.8, 16.15) for y in (1.1, 11.9, 22.5, 33.1, 43.7, 54.3)
], IVORY)
for i, y in enumerate((5.4, 16.2, 27.0, 37.8, 48.6, 59.3)):
    package = box(97.65, y-4.0, TOP, 3.95, 8, 13.2, 0.35)
    add(dc, "OutputPackage", "输出侧封装 %d" % (i+1), package, NAVY)
    add(dc, "OutputContact", "输出侧金属固定片 %d" % (i+1), [
        box(100.5, y-3.95, 17.8, 1.1, 7.9, 3.2, 0.25, X).cut(cyl(100.3, y, 19.4, 1.05, 1.5, X)),
        box(101.6, y-3.95, 10.3, 0.3, 7.9, 10.7)
    ], STEEL)

# Flat patterns follow the B/9 top view. The narrow U slots are through cuts.
outline_a = [
    (0.4, 32.0), (9.7, 32.0), (9.7, 0.8), (20.6, 0.8), (20.6, 16.8),
    (47.4, 16.8), (47.4, 0.8), (64.8, 0.8), (64.8, 30.6), (61.3, 30.6),
    (61.3, 75.1), (47.0, 75.1), (47.0, 43.75), (11.6, 43.75), (11.6, 65.1), (0.4, 65.1),
]
plate_a = panel(outline_a, 35.55, 1.32)
a_screws = [(3.05, 41.3), (15.65, 12.5), (53.3, 2.72), (53.9, 39.75), (54.8, 72.2)]
plate_a = plate_a.cut(Part.makeCompound([
    box(19.55, cy-1.03, 35.1, 24.25, 2.06, 2.4, 1.015) for cy in (22.8, 29.7, 36.8)
] + [cyl(x, y, 35, 1.18, 2.5) for x, y in a_screws+[(54.8, 67.3), (3.2, 44.1), (24.8, 46.5)]]))
plate_a = plate_a.cut(Part.makeCompound([
    cyl(x, y, 36.16, 1.91, 0.95) for x, y in a_screws
]))
add(sink_a, "PrimarySheet", "黑化散热片  ·  双窗口、三条槽孔", plate_a, PLATE)
add(sink_a, "PrimaryReturns", "折边与直立导热壁", [
    box(9.7, 0.45, 26.7, 10.9, 1.35, 8.85, 0.42, X),
    box(0.2, 43.2, 26.7, 1.35, 21.9, 8.85, 0.42, Y),
    box(9.7, 31.98, TOP, 1.35, 8.8, 30.95),
    box(60, 0.8, TOP, 1.3, 74.3, 30.95),
    box(47.5, 0.8, 29.7, 12.5, 1.32, 5.85),
    box(47.5, 73.8, 29.7, 12.5, 1.3, 5.85),
], PLATE)
add(sink_a, "Retention", "压紧螺钉  ·  初级散热片", [screw(x, y, 36.16, 1.85, 0.69) for x, y in a_screws], BLACK)
add(sink_a, "ACLetters", "交流输入标记", [
    print_text("L", 2.2, (15.5, 28.0, 36.87), -Y, X),
    print_text("N", 2.2, (15.5, 19.6, 36.87), -Y, X)
], BLACK)

# The output heat spreader has an offset ear, a spring clip and a folded return.
plate_b = panel([(89.9,39.5), (103.25,39.5), (103.25,0.55), (118.9,0.55),
                 (118.9,59.35), (89.9,59.35)], 34.6, 1.4)
b_screws = [(113.45, cy) for cy in (15.35, 33.15, 51.1)]
plate_b = plate_b.cut(Part.makeCompound([
    box(x-3.65, y-1.05, 34.2, 7.3, 2.1, 2.5, 1.03) for x, y in b_screws
] + [cyl(100.15, y, 34, 0.87, 2.5) for y in (43.9, 56.45)]
  + [cyl(94.5, y, 34, 0.73, 2.5) for y in (41.1, 57.2)]))
add(sink_b, "SecondarySheet", "次级散热片  ·  台阶与长孔", plate_b, PLATE)
add(sink_b, "SecondaryFold", "直立散热壁与折边", [
    box(107.55, 0.55, TOP, 1.4, 58.8, 30.0),
    box(108.95, 0.55, 31.55, 9.95, 58.8, 1.20),
    box(117.55, 0.55, 32.75, 1.35, 58.8, 1.85),
    box(89.9, 39.5, 27.55, 1.1, 19.85, 7.05),
], PLATE)
add(sink_b, "SlotScrews", "槽内定位螺钉", [screw(x+1.3, y, 32.75, 1.0, 1.45) for x,y in b_screws], STEEL)
clip = box(89.75, 48.7, 36, 13.95, 6.15, 0.62, 0.4)
clip = clip.cut(cyl(101.63, 51.77, 35.7, 0.95, 1.5))
add(sink_b, "Clip", "银色折弯压片与定位孔", [clip, box(89.13, 48.7, 32.4, 0.62, 6.15, 4.22)], TIN)
add(sink_b, "OutputMarks", "直流端正负标记", [
    print_text("+Vo", 1.75, (115.43, 23.5, 36), -Y, X),
    print_text("-Vo", 1.75, (115.43, 44.9, 36), -Y, X)
], BLACK)

# The label uses the 20B12 row and omits approvals that appear only in the family photo.
add(sink_a, "Nameplate", "型号铭牌  ·  12 V 版", box(47.7, 2.0, 36.87, 11.7, 62.0, 0.11, 0.28), IVORY)
add(sink_a, "BrandBand", "蓝色厂牌条", box(55.97, 2.1, 36.98, 3.34, 61.8, 0.04), (0.015, 0.43, 0.72))
add(sink_a, "Brand", "MORNSUN", print_text("MORNSUN", 2.05, (57.65, 33, 37.02), -Y, X), IVORY)
add(sink_a, "Rating", "型号与额定值", [
    print_text("LOF450-20B12", 1.55, (54.39, 51.65, 36.98), -Y, X),
    print_text("AC 90-264 V", 1.05, (52.1, 52.31, 36.98), -Y, X),
    print_text("DC 12 V   33.3 A", 1.02, (50.15, 50.93, 36.98), -Y, X),
    print_text("400 W", 2.13, (52.14, 29.3, 36.98), -Y, X),
    print_text("25 CFM", 0.92, (49.68, 29.3, 36.98), -Y, X),
    print_text("12 V", 2.75, (52.6, 11.15, 36.98), -Y, X),
], BLACK)

# Project the visible lead groups to the solder face. The B/9 drawing only
# establishes the underside limit: the SMD population is representative.
joints = [(5.85, 19.74), (5.85, 27.66), (5.35, 11.75)]
joints += [(x, y) for x in (24.5, 30.8, 35.2, 41.0) for y in (3.3, 11.35)]
joints += [(x, y) for x in (15.8, 21.7, 28.3, 34.1, 40.4) for y in (52.4, 71.5)]
joints += [(x, y) for x in (78.7, 82.7, 86.7, 90.7, 94.7) for y in (3.9, 33.5)]
joints += [(x, y) for x in (122.3, 124.3) for y in (51.7, 53.7)]
joints += [(123.1, 13.7), (123.1, 16.2), (119.4, 34.1), (123.6, 34.1)]
joints += [(63, y) for y in range(5, 74, 5)]
add(solder, "SolderPads", "通孔器件焊盘", [cyl(x, y, 2.93, 0.98, 0.07) for x, y in joints], TIN)
add(solder, "SolderFillets", "焊锡圆台", [
    Part.makeCone(0.49, 0.96, 0.92, V(x, y, 2.01)) for x, y in joints
], STEEL)
add(solder, "ThroughPins", "焊脚  ·  板下最大 3 mm", [
    cyl(x, y, 0, 0.35, 2.01) for x, y in joints
], TIN)
smd_positions = [(x, y) for x in (11, 16, 45, 49, 53, 69, 73, 99, 103, 108, 112)
                 for y in (18.6, 23.6, 38.6, 43.6, 60.3)]
add(solder, "ChipArray", "板背贴片器件  ·  示意", [
    box(x, y, 2.14, 1.52, 1.23, 0.86) for x, y in smd_positions
], CORE)
add(solder, "ChipEnds", "贴片焊端", [
    box(x+dx, y, 2.1, 0.5, 1.23, 0.9) for x, y in smd_positions for dx in (-0.5, 1.52)
], TIN)
doc.recompute()


def validate(document):
    features = [o for o in document.Objects if o.TypeId == "Part::Feature"]
    invalid = [o.Name for o in features if o.Shape.isNull() or not o.Shape.isValid() or o.Shape.Volume <= 0]
    bounds = Part.makeCompound([o.Shape for o in features]).BoundBox
    limits = [round(v, 5) for v in (bounds.XMin, bounds.YMin, bounds.ZMin,
                                    bounds.XMax, bounds.YMax, bounds.ZMax)]
    holes = [document.PCB.Shape.common(cyl(x,y,2.9,1.745,1.8)).Volume for x,y in MOUNTS]
    if invalid or limits != [0, 0, 0, 127, 76.2, 38.5] or max(holes)>1e-7:
        raise ValueError(f"Check geometry: invalid={invalid}, bounds={limits}, bore blockage={holes}")
    return {
        "document": NAME,
        "feature_count": len(features),
        "solids": sum(len(o.Shape.Solids) for o in features),
        "invalid": invalid,
        "bounds_mm": limits,
        "PCB_thickness_mm": round(document.PCB.Shape.BoundBox.ZLength, 4),
        "mounting_centers_mm": MOUNTS,
        "bore_gauge_diameter_mm": 3.49,
        "bore_blockage_mm3": holes,
        "groups": [g.Name for g in document.getObject("PSU_Group_Folders").Group],
    }


def check_intersections(document):
    bodies = [(obj.Name, solid, solid.BoundBox) for obj in document.Objects
              if obj.TypeId == "Part::Feature" for solid in obj.Shape.Solids]
    overlaps = []
    candidates = 0
    for (first, solid, a), (second, other, b) in combinations(bodies, 2):
        if (min(a.XMax, b.XMax) - max(a.XMin, b.XMin) <= 1e-5
                or min(a.YMax, b.YMax) - max(a.YMin, b.YMin) <= 1e-5
                or min(a.ZMax, b.ZMax) - max(a.ZMin, b.ZMin) <= 1e-5):
            continue
        candidates += 1
        volume = solid.common(other).Volume
        if volume > 1e-5:
            overlaps.append((first, second, round(volume, 6)))
    if overlaps:
        raise ValueError(f"Solid intersections in mm³: {overlaps}")
    return {"candidate_pairs": candidates, "overlaps_mm3": overlaps, "threshold_mm3": 1e-5}


def orient(view, direction):
    outward = V(*direction)
    horizontal = Z.cross(outward)
    rotation = App.Rotation(horizontal, outward.cross(horizontal), outward, "ZXY")
    view.setCameraOrientation(rotation)
    view.fitAll()
    view.redraw()


def snapshot(view, name, w=1800, h=1400):
    view.fitAll()
    view.redraw()
    view.saveImage(str(PREVIEW / (name + ".png")), w, h, "Transparent")


report = validate(doc)
interference = check_intersections(doc)
print(report)
Gui.updateGui()
view = Gui.getDocument(doc.Name).activeView()
orient(view, (-1.3, -1, 1.25))
snapshot(view, "isometric")
orient(view, (1.3, -1, 0.85))
snapshot(view, "terminals")
view.setCamera("#Inventor V2.1 ascii\nOrthographicCamera { orientation 0 0 1 0 }")
snapshot(view, "top", 2000, 1400)
for plate in (sink_a, sink_b):
    plate.Visibility = False
orient(view, (-1.3, -1, 1.5))
snapshot(view, "magnetics")
for plate in (sink_a, sink_b):
    plate.Visibility = True
orient(view, (-1.3, -1, 1.25))
doc.saveAs(str(OUT))
App.closeDocument(doc.Name)
reopened = App.openDocument(str(OUT))
if validate(reopened) != report:
    raise RuntimeError("Geometry changed on reopen")
report["reopened"] = True
report["interference"] = interference
(REF / "validation.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
orient(Gui.getDocument(reopened.Name).activeView(), (-1.3, -1, 1.25))
print(OUT)
