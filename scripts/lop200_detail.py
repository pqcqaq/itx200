"""Mean Well LOP-200-24 reference model.

Nominal envelope: 101.6 x 50.8 x 25.4 mm (4 x 2 in).
The model is intended as a dimensioned assembly reference for the ITX case.
"""
import FreeCAD as App
import Part
from FreeCAD import Vector as V
from pathlib import Path

NAME = "MeanWell_LOP200_24"
BUILD = Path(__file__).resolve().parent.parent / "build"
OUT = BUILD / "MeanWell_LOP200_24.FCStd"
PREVIEW = BUILD / "previews" / "MeanWell_LOP200_24.png"
PREVIEW.parent.mkdir(parents=True, exist_ok=True)

try:
    if App.getDocument(NAME):
        App.closeDocument(NAME)
except Exception:
    pass

doc = App.newDocument(NAME)
root = doc.addObject("App::DocumentObjectGroup", "LOP200_24")
root.Label = "Mean Well LOP-200-24 · 200 W / 24 V"

def add(name, label, shape, color, group=root, transparency=0):
    obj = doc.addObject("Part::Feature", name)
    obj.Label = label
    obj.Shape = shape
    obj.ViewObject.ShapeColor = color
    obj.ViewObject.LineColor = (0.12, 0.12, 0.12)
    obj.ViewObject.Transparency = transparency
    if group is not None:
        group.addObject(obj)
    return obj

def box(x, y, z, dx, dy, dz):
    return Part.makeBox(dx, dy, dz, V(x, y, z))

def cyl(x, y, z, r, h):
    return Part.makeCylinder(r, h, V(x, y, z), V(0, 0, 1))

def ring(x, y, z, ro, ri, h):
    return cyl(x, y, z, ro, h).cut(cyl(x, y, z - 0.05, ri, h + 0.1))

def screw_head(x, y, z, r=2.0, h=0.65):
    head = cyl(x, y, z, r, h)
    slot = box(x-r*0.62, y-r*0.12, z+h*0.45, r*1.24, r*0.24, h)
    slot = slot.fuse(box(x-r*0.12, y-r*0.62, z+h*0.45, r*0.24, r*1.24, h))
    return head.cut(slot)

black = (0.08, 0.09, 0.10)
graphite = (0.16, 0.18, 0.20)
pcb_green = (0.06, 0.22, 0.12)
silk = (0.82, 0.84, 0.80)
nickel = (0.64, 0.66, 0.68)
brass = (0.78, 0.55, 0.18)
transformer_brown = (0.20, 0.11, 0.07)
transformer_tape = (0.55, 0.33, 0.12)
electro = (0.10, 0.12, 0.13)
electro_top = (0.66, 0.68, 0.66)
terminal_green = (0.12, 0.34, 0.23)
terminal_gray = (0.30, 0.32, 0.34)
red = (0.72, 0.10, 0.06)

spec = doc.addObject("App::FeaturePython", "Specifications")
spec.Label = "LOP-200-24 · 标称尺寸与接口"
for name, value in (
    ("Model", "Mean Well LOP-200-24"),
    ("Power", "200 W"),
    ("Output", "24 V DC"),
    ("Envelope", "101.6 x 50.8 x 25.4 mm"),
    ("Mounting", "4 x M3 nominal, corner pattern"),
    ("Note", "Reference model, verify purchased revision before fabrication"),
):
    spec.addProperty("App::PropertyString", name, "Reference")
    setattr(spec, name, value)
root.addObject(spec)

# Black metal/plastic tray. Four genuine through-holes are cut into the tray.
mount_xy = [(4.0, 4.0), (97.6, 4.0), (4.0, 46.8), (97.6, 46.8)]
holes = Part.makeCompound([cyl(x, y, -0.2, 1.65, 3.5) for x, y in mount_xy])
tray = box(0, 0, 0, 101.6, 50.8, 3.0).cut(holes)
tray = tray.fuse(box(0, 0, 0, 101.6, 1.5, 6.2))
tray = tray.fuse(box(0, 49.3, 0, 101.6, 1.5, 6.2))
tray = tray.fuse(box(0, 0, 0, 1.5, 50.8, 6.2))
tray = tray.fuse(box(100.1, 0, 0, 1.5, 50.8, 6.2))
base_group = doc.addObject("App::DocumentObjectGroup", "BaseAssembly")
base_group.Label = "黑色底座与安装孔"
root.addObject(base_group)
add("BaseTray", "黑色金属/塑料底座 · 101.6 × 50.8 × 6.2", tray, black, base_group)
add("MountingRings", "四角安装孔 · Ø3.3 通孔", Part.makeCompound([ring(x, y, 2.9, 3.0, 1.65, 2.7) for x, y in mount_xy]), brass, base_group)
add("MountingScrews", "四角 M3 盘头螺钉", Part.makeCompound([screw_head(x, y, 5.55, 2.25, 0.7) for x, y in mount_xy]), nickel, base_group)

# PCB with the same nominal envelope and real through-holes.
pcb = box(0, 0, 3.0, 101.6, 50.8, 1.6).cut(holes)
pcb_group = doc.addObject("App::DocumentObjectGroup", "PCBAssembly")
pcb_group.Label = "LOP-200-24 PCB 与丝印"
root.addObject(pcb_group)
add("PCB", "PCB · 101.6 × 50.8 × 1.6", pcb, pcb_green, pcb_group)
add("PCBEdge", "PCB 边缘阻焊层", box(1.0, 1.0, 4.60, 99.6, 0.25, 0.035).fuse(box(1.0, 49.55, 4.60, 99.6, 0.25, 0.035)), silk, pcb_group)
add("PCBMountPads", "四角镀锡安装焊盘", Part.makeCompound([ring(x, y, 4.61, 2.65, 1.7, 0.05) for x, y in mount_xy]), brass, pcb_group)

# Transformer block, including tape bands and mounting foot.
power_group = doc.addObject("App::DocumentObjectGroup", "PowerComponents")
power_group.Label = "功率器件 · 变压器与电容"
root.addObject(power_group)
transformer = box(34.5, 8.0, 4.65, 30.0, 23.0, 16.6)
transformer = transformer.fuse(box(32.8, 9.5, 4.65, 1.7, 20.0, 3.0))
transformer = transformer.fuse(box(64.5, 9.5, 4.65, 1.7, 20.0, 3.0))
add("Transformer", "高频变压器 · 约 30 × 23 × 19", transformer, transformer_brown, power_group)
bands = [box(38.2 + 8.6*i, 7.75, 5.0, 1.2, 23.5, 16.0) for i in range(3)]
add("TransformerTape", "变压器绝缘胶带", Part.makeCompound(bands), transformer_tape, power_group)
add("TransformerFoot", "变压器底部固定脚", box(35.5, 12.0, 4.55, 28.0, 15.0, 0.25), nickel, power_group)

caps = []
for x, y, r, h in [(16.0, 14.0, 5.4, 15.2), (27.0, 14.0, 5.0, 13.8), (19.0, 37.0, 4.2, 11.0)]:
    caps.append(cyl(x, y, 4.6, r, h))
add("ElectrolyticCaps", "电解电容 · 105 °C", Part.makeCompound(caps), electro, power_group)
tops = [cyl(x, y, 4.6+h, r-0.18, 0.18) for x, y, r, h in [(16.0,14.0,5.4,15.2),(27.0,14.0,5.0,13.8),(19.0,37.0,4.2,11.0)]]
add("CapTops", "电解电容顶盖与泄压纹", Part.makeCompound(tops), electro_top, power_group)
add("CapStripe", "电容极性标识", Part.makeCompound([box(x-r-0.05, y-0.3, 5.0, 0.45, 0.6, h-0.4) for x,y,r,h in [(16.0,14.0,5.4,15.2),(27.0,14.0,5.0,13.8),(19.0,37.0,4.2,11.0)]]), silk, power_group)

# Heat sink and switching devices.
heatsink = box(5.5, 25.5, 4.6, 25.5, 16.0, 3.0)
for i in range(8):
    heatsink = heatsink.fuse(box(6.2+i*3.0, 25.3, 7.6, 1.15, 16.4, 5.4))
add("PrimaryHeatsink", "一次侧铝散热片", heatsink, nickel, power_group)
add("SwitchingDevices", "开关管与整流器", Part.makeCompound([box(33+i*4.5, 35.5, 4.6, 3.2, 5.5, 4.5) for i in range(4)]), graphite, power_group)

# Input and DC output terminal blocks with visible screw heads.
io_group = doc.addObject("App::DocumentObjectGroup", "Terminals")
io_group.Label = "输入输出端子与接线"
root.addObject(io_group)
input_block = box(77.0, 5.0, 4.6, 20.0, 10.0, 8.5)
output_block = box(77.0, 35.0, 4.6, 20.0, 10.0, 9.5)
for i in range(3):
    input_block = input_block.fuse(box(77.0 + i*6.2, 4.65, 5.2, 5.5, 0.7, 7.4))
    output_block = output_block.fuse(box(77.0 + i*6.2, 34.65, 5.2, 5.5, 0.7, 8.2))
add("ACInputTerminal", "AC 输入端子 · L / N / PE", input_block, terminal_gray, io_group)
add("DCOutputTerminal", "DC 输出端子 · V+ / V−", output_block, terminal_green, io_group)
add("ACScrews", "输入端子螺钉", Part.makeCompound([screw_head(80.0+i*6.2, 9.9, 12.45, 1.7, .6) for i in range(3)]), nickel, io_group)
add("DCScrews", "输出端子螺钉", Part.makeCompound([screw_head(80.0+i*6.2, 39.9, 13.25, 1.7, .6) for i in range(3)]), nickel, io_group)
add("TerminalLabels", "端子分隔标记", Part.makeCompound([box(76.8, 15.4, 4.7, 20.5, .35, 6.0), box(76.8, 30.0, 4.7, 20.5, .35, 6.0)]), silk, io_group)

# Rectifier, fuse, and small control components.
small = []
small.append(box(6.0, 6.0, 4.6, 8.0, 5.0, 3.2))
small.append(box(6.0, 42.0, 4.6, 14.0, 4.0, 2.8))
small.extend(box(28.0+i*5.0, 39.5, 4.6, 3.2, 3.0, 2.4) for i in range(5))
add("ControlComponents", "保险丝、整流桥与控制器件", Part.makeCompound(small), graphite, power_group)

# Dark nameplate with a red power stripe and dimensional reference marks.
label_group = doc.addObject("App::DocumentObjectGroup", "Nameplate")
label_group.Label = "铭牌 · LOP-200-24"
root.addObject(label_group)
plate = box(57.0, 17.0, 4.66, 17.0, 28.0, 0.16)
add("Nameplate", "铭牌 · MEAN WELL LOP-200-24", plate, (0.10,0.11,0.12), label_group)
add("NameplateStripe", "铭牌红色识别条", box(57.15, 39.0, 4.83, 16.7, 1.0, 0.08), red, label_group)
rules = [box(58.2, 20.5+i*3.0, 4.83, 14.5, .20, .07) for i in range(5)]
add("NameplateRules", "铭牌规格线", Part.makeCompound(rules), silk, label_group)

# Low profile output wiring stubs for assembly clearance inspection.
wires = []
for i, color in enumerate(((0.85,0.12,0.08),(0.12,0.12,0.12),(0.90,0.72,0.18))):
    path = Part.Wire([Part.makeLine(V(81+i*6.2, 45.0, 8.8), V(81+i*6.2, 49.5, 8.8))])
    profile = Part.Wire([Part.makeCircle(0.8, V(81+i*6.2,45.0,8.8), V(0,1,0))])
    wires.append((path.makePipeShell([profile], True, False), color))
for i, (shape, color) in enumerate(wires):
    add("OutputWire%02d" % i, "DC 输出线束预留 %d" % (i+1), shape, color, io_group)

doc.recompute()
doc.saveAs(str(OUT))

try:
    import FreeCADGui as Gui
    Gui.activeDocument().activeView().viewAxonometric()
    Gui.activeDocument().activeView().fitAll()
    Gui.activeDocument().activeView().saveImage(str(PREVIEW), 1100, 760, 'Current')
except Exception as exc:
    print("PREVIEW_WARNING", exc)

print("SAVED", OUT)
print("OBJECTS", len(doc.Objects))
print("BOUNDING", doc.getObject("BaseTray").Shape.BoundBox)
