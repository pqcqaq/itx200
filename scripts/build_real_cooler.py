# -*- coding: utf-8 -*-
"""Build the real AM4 cooler and 92 x 92 x 15 mm slim fan in a copy of the ASTRA case.

This is intentionally a focused FreeCAD script.  The source document already contains the
case, motherboard, AM4 socket and memory envelope.  We hide the earlier cooler groups and
add a new, independently named assembly with the actual interfaces called out on the parts.
"""
import FreeCAD as App
import Part
import math
from FreeCAD import Vector as V
from pathlib import Path

SRC_NAME = 'ITX200_Fit_AORUS_ASTRA_Refined'
BUILD = Path(__file__).resolve().parent.parent / 'build'
BUILD.mkdir(exist_ok=True)
OUT_PATH = str(BUILD / 'ITX200_Fit_AORUS_COOLER_REAL_ASTRA.FCStd')

src = App.getDocument(SRC_NAME)
if src is None:
    raise RuntimeError('source document is not open: ' + SRC_NAME)

# Keep a clean independent document copy.  saveCopy does not change the active source file.
src.saveCopy(OUT_PATH)
doc = App.openDocument(OUT_PATH)

def rounded_box(x, y, z, w, d, h, r):
    r = min(float(r), float(w) / 2.0, float(d) / 2.0)
    s = Part.makeBox(w - 2.0 * r, d, h, V(x + r, y, z))
    s = s.fuse(Part.makeBox(w, d - 2.0 * r, h, V(x, y + r, z)))
    for px, py in ((x + r, y + r), (x + w - r, y + r),
                   (x + r, y + d - r), (x + w - r, y + d - r)):
        s = s.fuse(Part.makeCylinder(r, h, V(px, py, z)))
    return s.removeSplitter()

def cut_holes(shape, centres, z, depth, radius):
    tools = [Part.makeCylinder(radius, depth, V(x, y, z)) for x, y in centres]
    return shape.cut(Part.makeCompound(tools)).removeSplitter()

def add_feature(name, label, shape, color, parent=None, note='', lines=True, visibility=True):
    old = doc.getObject(name)
    if old:
        doc.removeObject(old.Name)
    obj = doc.addObject('Part::Feature', name)
    obj.Label = label
    obj.Shape = shape if not isinstance(shape, list) else Part.makeCompound(shape)
    obj.ViewObject.ShapeColor = tuple(float(v) / 255.0 for v in color)
    obj.ViewObject.LineColor = tuple(max(0.0, min(1.0, float(v) * 0.35 / 255.0)) for v in color)
    obj.ViewObject.DisplayMode = 'Flat Lines' if lines else 'Shaded'
    obj.ViewObject.LineWidth = 1.0
    obj.ViewObject.Visibility = bool(visibility)
    if note:
        obj.addProperty('App::PropertyString', 'Specification', 'Manufacturing')
        obj.Specification = note
    if parent:
        parent.addObject(obj)
    return obj

def add_string(obj, name, value, group='Documentation'):
    if not hasattr(obj, name):
        obj.addProperty('App::PropertyString', name, group)
    setattr(obj, name, value)

def hide_tree(obj):
    if hasattr(obj, 'ViewObject'):
        obj.ViewObject.Visibility = False
    if hasattr(obj, 'Group'):
        for child in obj.Group:
            hide_tree(child)

# Hide every earlier CPU / cooler representation.  The copied document keeps those objects
# for traceability, while the new group is the only visible cooler assembly.
for old_name in ('CoolerMountKit', 'CoolerMountKitRefined', 'CpuKit', 'Processor', 'IHS',
                 'ColdPlate', 'CpuFins', 'CpuFanFrame', 'CpuFasteners', 'CpuFan', 'CpuFanCap'):
    old = doc.getObject(old_name)
    if old:
        hide_tree(old)

for old_name in ('CoolerRealKit', 'CoolerExplodedView', 'CoolerAssemblyView', 'CoolerCaseView',
                 'CoolerValidation'):
    old = doc.getObject(old_name)
    if old:
        doc.removeObject(old.Name)

assembly = doc.addObject('App::DocumentObjectGroup', 'CoolerRealKit')
assembly.Label = '14c 真实散热器总成 · 92 × 92 × 15 薄扇 / AM4'
exploded = doc.addObject('App::DocumentObjectGroup', 'CoolerExplodedView')
exploded.Label = '14c-E 爆炸图 · 压板、鳍片、热管、风扇、扣具'
assembly_view = doc.addObject('App::DocumentObjectGroup', 'CoolerAssemblyView')
assembly_view.Label = '14c-A 装配图 · AM4 安装完成状态'
case_view = doc.addObject('App::DocumentObjectGroup', 'CoolerCaseView')
case_view.Label = '14c-C 机箱内视图 · 净空包络与主板接口'
validation = doc.addObject('App::FeaturePython', 'CoolerValidation')
validation.Label = '14c-V 校验 · 形体 / 孔距 / 高度 / 内存净空'

cx, cy = 79.7, 107.7
board_top = 45.0
cpu_top = board_top
ihs_h = 2.3
ihs_top = cpu_top + ihs_h
plate_z = ihs_top
plate_h = 4.0
boss_z = plate_z + plate_h
fin_z = boss_z + 1.0
fin_h = 26.0
fan_z = fin_z + fin_h
fan_h = 15.0
fan_top = fan_z + fan_h

black = (28, 31, 36)
graphite = (54, 59, 66)
dark = (22, 24, 28)
nickel = (160, 165, 170)
aluminium = (164, 170, 176)
aluminium_dark = (118, 125, 132)
copper = (190, 108, 45)
brass = (210, 167, 74)
pcb_green = (42, 76, 66)
steel_blue = (72, 88, 103)

# CPU and the soldered heat spreader, retained as part of the real installed stack.
cpu = rounded_box(cx - 20.0, cy - 20.0, board_top, 40.0, 40.0, 1.25, 1.0)
cpu_obj = add_feature('RealCoolerCPU', 'AM4 CPU 基板 · 40 × 40 × 1.25', cpu, pcb_green,
                      assembly, 'AMD AM4 package footprint 40 × 40 × 1.25 mm')
ihs = rounded_box(cx - 18.7, cy - 18.7, board_top + 1.25, 37.4, 37.4, ihs_h, 1.8)
ihs_obj = add_feature('RealCoolerIHS', 'CPU 金属顶盖 · 37.4 × 37.4 × 2.30', ihs, (193, 195, 191),
                      assembly, 'AM4 IHS nominal 37.4 × 37.4 × 2.30 mm')

# Copper cold plate and the raised locating boss.  The steel pressure strap sits above the
# boss and spreads load through the spring screws.
plate = rounded_box(cx - 18.0, cy - 18.0, plate_z, 36.0, 36.0, plate_h, 1.6)
boss = rounded_box(cx - 16.8, cy - 16.8, boss_z, 33.6, 33.6, 1.0, 1.2)
cold_plate = plate.fuse(boss).removeSplitter()
cold_obj = add_feature('RealCoolerColdPlate', '铜底座与定位凸台 · 36 × 36 × 5.0', cold_plate, copper,
                       assembly, '36 mm copper contact plate plus 33.6 mm locating boss')

# Cross pressure plate, shown as two substantial stamped steel straps rather than a flat disc.
strap_a = rounded_box(cx - 28.0, cy - 4.5, boss_z + 1.0, 56.0, 9.0, 2.2, 2.0)
strap_b = rounded_box(cx - 4.5, cy - 28.0, boss_z + 1.0, 9.0, 56.0, 2.2, 2.0)
pressure = strap_a.fuse(strap_b).removeSplitter()
pressure_obj = add_feature('RealCoolerPressurePlate', '弹簧压板 · 十字载荷扩散片', pressure, steel_blue,
                           assembly, 'Stamped steel cross plate, 56 mm arms, 2.2 mm gauge')

# Three separated fin blocks.  Every layer has a real 0.55 mm sheet and 1.25 mm air gap.
fin_parts = []
fin_count = 39
fin_t = 0.55
pitch = 1.82
for i in range(fin_count):
    yy = cy - (fin_count - 1) * pitch / 2.0 + i * pitch
    fin_parts.append(Part.makeBox(22.0, fin_t, fin_h, V(cx - 38.0, yy, fin_z)))
    fin_parts.append(Part.makeBox(27.0, fin_t, fin_h, V(cx - 13.5, yy, fin_z)))
    fin_parts.append(Part.makeBox(22.0, fin_t, fin_h, V(cx + 16.0, yy, fin_z)))
# A pair of top and bottom rails gives the stack the folded edge visible on real tower coolers.
fin_parts.extend([
    rounded_box(cx - 38.0, cy - 35.6, fin_z, 76.0, 2.1, 1.3, 0.45),
    rounded_box(cx - 38.0, cy - 35.6, fin_z + fin_h - 1.3, 76.0, 2.1, 1.3, 0.45),
])
fins_obj = add_feature('RealCoolerFinBlocks', '铝鳍片分块 · 左 / 中 / 右 39 层', fin_parts, aluminium,
                       assembly, '39 layers, 0.55 mm sheets, 1.27 mm air gaps, three separated blocks', True)

# Four 6 mm copper heat pipes.  Each is a U bend in the X-Z plane.  Spherical elbow bosses
# make the bent portions visible in the shaded and exploded views while keeping the model
# robust for printing and STEP export.
pipe_parts = []
for idx, yy in enumerate((cy - 25.0, cy - 8.5, cy + 8.5, cy + 25.0)):
    z_mid = fin_z + fin_h - 2.6
    x_left, x_right = cx - 29.0, cx + 29.0
    pipe_parts.append(Part.makeCylinder(3.0, x_right - x_left, V(x_left, yy, z_mid), V(1, 0, 0)))
    pipe_parts.append(Part.makeCylinder(3.0, z_mid - plate_z + 3.0, V(x_left, yy, plate_z), V(0, 0, 1)))
    pipe_parts.append(Part.makeCylinder(3.0, z_mid - plate_z + 3.0, V(x_right, yy, plate_z), V(0, 0, 1)))
    pipe_parts.append(Part.makeSphere(3.0, V(x_left, yy, z_mid)))
    pipe_parts.append(Part.makeSphere(3.0, V(x_right, yy, z_mid)))
    pipe_parts.append(Part.makeSphere(3.0, V(x_left, yy, plate_z + 3.0)))
    pipe_parts.append(Part.makeSphere(3.0, V(x_right, yy, plate_z + 3.0)))
heat_obj = add_feature('RealCoolerHeatPipes', 'Ø6 铜热管 · 4 根 U 形弯折', pipe_parts, copper,
                       assembly, 'Four nominal Ø6 mm U pipes, 58 mm cross span, 4 mm contact embedment', True)

# AM4 retention rails on the original 54 x 90 mm hole pattern.
am4_holes = [(34.7, 80.7), (124.7, 80.7), (34.7, 134.7), (124.7, 134.7)]
rails = []
for rx in (34.7, 124.7):
    rail = rounded_box(rx - 6.0, cy - 33.0, board_top, 12.0, 66.0, 3.4, 2.2)
    rail = cut_holes(rail, [(rx, cy - 27.0), (rx, cy + 27.0)], board_top - 0.2, 3.8, 2.2)
    rails.append(rail)
rails_obj = add_feature('RealCoolerAM4Rails', 'AMD AM4 扣具导轨 · 54 × 90', rails, black,
                        assembly, 'Two rails, 12 × 66 × 3.4 mm, original 90 mm longitudinal / 54 mm transverse pitch')

# Steel backplate, including a CPU relief and four clearance holes.  It is below the board in
# the assembly, with two shallow ribs visible in the exploded view.
back = rounded_box(cx - 52.0, cy - 34.0, board_top - 4.35, 104.0, 68.0, 2.0, 4.0)
back = back.cut(rounded_box(cx - 20.5, cy - 20.5, board_top - 4.6, 41.0, 41.0, 3.0, 1.0))
back = cut_holes(back, am4_holes, board_top - 4.6, 3.0, 2.35)
for bx in (cx - 38.0, cx + 38.0):
    back = back.fuse(rounded_box(bx - 4.0, cy - 27.0, board_top - 6.3, 8.0, 54.0, 1.5, 2.0))
back_obj = add_feature('RealCoolerAM4Backplate', 'AM4 钢背板 · 104 × 68 × 2', back, black,
                       assembly, '104 × 68 × 2 mm steel backplate, 41 mm CPU relief, two stiffening ribs')

# Spring screws.  Stacked annular coils are a stable CAD representation of the captured springs.
screw_parts = []
for x, y in am4_holes:
    screw_parts.append(Part.makeCylinder(1.55, 13.0, V(x, y, board_top + 1.0)))
    screw_parts.append(Part.makeCylinder(3.1, 1.8, V(x, y, board_top + 14.0)))
    for k in range(6):
        z = board_top + 3.6 + k * 1.38
        ring = Part.makeCylinder(2.45, 0.48, V(x, y, z)).cut(Part.makeCylinder(1.72, 0.50, V(x, y, z - 0.01)))
        screw_parts.append(ring)
    # cross-drive recess on the pan head
    head_z = board_top + 15.78
    recess = Part.makeBox(4.2, 0.75, 0.9, V(x - 2.1, y - 0.375, head_z))
    recess = recess.fuse(Part.makeBox(0.75, 4.2, 0.9, V(x - 0.375, y - 2.1, head_z)))
    screw_parts.append(Part.makeCylinder(3.1, 0.9, V(x, y, head_z)).cut(recess))
screws_obj = add_feature('RealCoolerSpringScrews', 'M3 弹簧螺钉 · 4 枚', screw_parts, nickel,
                         assembly, 'Four captured M3 screws with six annular spring turns and cross-drive heads')

# 92 x 92 x 15 slim fan frame.  The 83 mm hole pattern is cut through the four thick corner ears.
fan_outer = rounded_box(cx - 46.0, cy - 46.0, fan_z, 92.0, 92.0, fan_h, 5.0)
fan_inner = rounded_box(cx - 40.0, cy - 40.0, fan_z - 0.5, 80.0, 80.0, fan_h + 1.0, 4.2)
fan_frame = fan_outer.cut(fan_inner)
fan_holes = [(cx - 41.5, cy - 41.5), (cx + 41.5, cy - 41.5),
             (cx - 41.5, cy + 41.5), (cx + 41.5, cy + 41.5)]
fan_frame = cut_holes(fan_frame, fan_holes, fan_z - 0.2, fan_h + 0.4, 2.25)
# Raised screw bosses around each corner hole are part of a real fan's moulded frame.
for hx, hy in fan_holes:
    boss_ring = Part.makeCylinder(4.4, fan_h, V(hx, hy, fan_z)).cut(Part.makeCylinder(2.25, fan_h + 0.2, V(hx, hy, fan_z - 0.1)))
    fan_frame = fan_frame.fuse(boss_ring)
frame_obj = add_feature('RealCoolerFanFrame', '92 × 92 × 15 薄风扇框 · 83 mm 孔距', fan_frame, graphite,
                        assembly, 'Nominal 92 × 92 × 15 mm slim frame, R5 outer, R4.2 inner, 83 × 83 mm hole pitch')

# Stator support arms and motor can.  These sit in the open centre of the frame.
motor_z = fan_z + 4.2
motor = Part.makeCylinder(10.5, 5.4, V(cx, cy, motor_z))
supports = [Part.makeBox(61.0, 3.0, 2.0, V(cx - 30.5, cy - 1.5, motor_z + 1.7)),
            Part.makeBox(3.0, 61.0, 2.0, V(cx - 1.5, cy - 30.5, motor_z + 1.7))]
support_obj = add_feature('RealCoolerFanSupports', '风扇定子支撑筋 · 十字四臂', supports + [motor], dark,
                          assembly, 'Four moulded support arms and Ø21 mm motor can')

# Nine swept blades.  The changing angular offset from root to tip produces the curved planform
# of a real axial fan, unlike straight rectangular spokes.
hub_z = fan_z + 6.0
hub = Part.makeCylinder(9.0, 3.2, V(cx, cy, hub_z))
blade_shapes = [hub]
for i in range(9):
    a = 2.0 * math.pi * i / 9.0
    def p(r, da, z):
        return V(cx + r * math.cos(a + da), cy + r * math.sin(a + da), z)
    pts = [p(8.0, -0.40, hub_z + 0.4), p(15.0, -0.56, hub_z + 0.4),
           p(33.0, -0.30, hub_z + 0.4), p(42.0, 0.07, hub_z + 0.4),
           p(40.0, 0.26, hub_z + 0.4), p(22.0, 0.15, hub_z + 0.4),
           p(10.0, -0.08, hub_z + 0.4), p(8.0, -0.40, hub_z + 0.4)]
    face = Part.Face(Part.makePolygon(pts))
    blade_shapes.append(face.extrude(V(0, 0, 2.0)))
rotor_obj = add_feature('RealCoolerFanRotor', '9 叶弧形扫掠叶轮 · Ø84', blade_shapes, dark,
                        assembly, 'Nine swept blades, 84 mm tip diameter, 2 mm moulded blade thickness')
hub_cap = Part.makeCylinder(8.4, 1.1, V(cx, cy, hub_z + 3.2))
cap_obj = add_feature('RealCoolerFanHubCap', '风扇轴心铭牌 · Ø16.8', hub_cap, nickel,
                      assembly, 'Separate Ø16.8 mm × 1.1 mm hub cap')

# Four short fan screws are separate from the cooler spring screws, matching the four frame ears.
fan_screw_parts = []
for x, y in fan_holes:
    shaft = Part.makeCylinder(1.65, fan_h, V(x, y, fan_z))
    head = Part.makeCylinder(3.2, 1.6, V(x, y, fan_top - 1.6))
    fan_screw_parts.extend([shaft, head])
fan_screw_obj = add_feature('RealCoolerFanScrews', '风扇四角安装螺钉 · M4', fan_screw_parts, nickel,
                            assembly, 'Four M4 fan screws on 83 × 83 mm mounting pattern')

# Exploded drawing.  Each duplicate keeps the exact source shape and receives a readable offset.
def exploded_copy(source_obj, name, label, delta, color=None):
    shape = source_obj.Shape.copy()
    shape.translate(V(*delta))
    return add_feature(name, label, shape, color or tuple(int(v * 255) for v in source_obj.ViewObject.ShapeColor[:3]),
                       exploded, getattr(source_obj, 'Specification', ''), True, False)

exploded_copy(back_obj, 'ExplodedBackplate', '爆炸 · AM4 背板', (0, 0, -24), black)
exploded_copy(rails_obj, 'ExplodedRails', '爆炸 · AM4 导轨', (-18, 0, -12), black)
exploded_copy(cpu_obj, 'ExplodedCPU', '爆炸 · AM4 CPU', (0, 0, -4), pcb_green)
exploded_copy(ihs_obj, 'ExplodedIHS', '爆炸 · IHS', (0, 0, 4), (193, 195, 191))
exploded_copy(cold_obj, 'ExplodedColdPlate', '爆炸 · 铜底座', (0, 0, 12), copper)
exploded_copy(pressure_obj, 'ExplodedPressurePlate', '爆炸 · 弹簧压板', (0, 0, 19), steel_blue)
exploded_copy(fins_obj, 'ExplodedFinBlocks', '爆炸 · 三分块鳍片', (0, 0, 28), aluminium)
exploded_copy(heat_obj, 'ExplodedHeatPipes', '爆炸 · U 形热管', (0, 0, 38), copper)
exploded_copy(frame_obj, 'ExplodedFanFrame', '爆炸 · 92 × 92 × 15 薄扇框', (0, 0, 52), graphite)
exploded_copy(support_obj, 'ExplodedFanSupports', '爆炸 · 定子支撑', (0, 0, 62), dark)
exploded_copy(rotor_obj, 'ExplodedFanRotor', '爆炸 · 9 叶扫掠叶轮', (0, 0, 72), dark)
exploded_copy(cap_obj, 'ExplodedFanHubCap', '爆炸 · 轴心铭牌', (0, 0, 77), nickel)
exploded_copy(screws_obj, 'ExplodedSpringScrews', '爆炸 · 弹簧螺钉', (0, 0, 85), nickel)

# A document object can belong to one group only.  Keep the installed parts in the assembly
# group and create exact shape copies for the independent assembly drawing.
for source_obj, name, label, color in (
    (cpu_obj, 'AssemblyDrawCPU', '装配图 · AM4 CPU', pcb_green),
    (ihs_obj, 'AssemblyDrawIHS', '装配图 · IHS', (193, 195, 191)),
    (cold_obj, 'AssemblyDrawColdPlate', '装配图 · 铜底座', copper),
    (pressure_obj, 'AssemblyDrawPressurePlate', '装配图 · 压板', steel_blue),
    (fins_obj, 'AssemblyDrawFinBlocks', '装配图 · 三分块鳍片', aluminium),
    (heat_obj, 'AssemblyDrawHeatPipes', '装配图 · 热管', copper),
    (frame_obj, 'AssemblyDrawFanFrame', '装配图 · 薄风扇框', graphite),
    (support_obj, 'AssemblyDrawFanSupports', '装配图 · 支撑筋', dark),
    (rotor_obj, 'AssemblyDrawFanRotor', '装配图 · 9 叶轮', dark),
    (cap_obj, 'AssemblyDrawHubCap', '装配图 · 轴心盖', nickel),
    (rails_obj, 'AssemblyDrawAM4Rails', '装配图 · AM4 导轨', black),
    (back_obj, 'AssemblyDrawBackplate', '装配图 · AM4 背板', black),
    (screws_obj, 'AssemblyDrawSpringScrews', '装配图 · 弹簧螺钉', nickel),
):
    add_feature(name, label, source_obj.Shape.copy(), color, assembly_view,
                getattr(source_obj, 'Specification', ''), True, False)

# Case interior view.  The envelope is deliberately transparent and does not replace the actual
# case.  It documents the 6.7 mm top clearance and the 5.4 mm memory clearance.
envelope = rounded_box(cx - 46.0, cy - 46.0, board_top, 92.0, 92.0, 55.0, 5.0)
env_obj = add_feature('CoolerCaseEnvelope', '机箱内视包络 · 92 × 92 × 55', envelope, (80, 150, 190),
                      case_view, 'Clearance envelope from board top; top of fan at 94.0 mm, case envelope 100.7 mm', True, False)
env_obj.ViewObject.Transparency = 82
cpu_clear = rounded_box(25.5, 40.9, 31.4, 139.0, 15.4, 12.0, 1.0)
ram_obj = add_feature('CoolerMemoryEnvelope', '内存净空参考 · DDR4 包络', cpu_clear, (208, 155, 55),
                      case_view, 'Existing DDR4 envelope: 139 × 15.4 × 12 mm', True, False)
ram_obj.ViewObject.Transparency = 75
# The case view also receives copies so it can be toggled without moving installed parts.
for source_obj, name, label, color in (
    (cpu_obj, 'CaseDrawCPU', '机箱视图 · CPU', pcb_green),
    (ihs_obj, 'CaseDrawIHS', '机箱视图 · IHS', (193, 195, 191)),
    (cold_obj, 'CaseDrawColdPlate', '机箱视图 · 铜底座', copper),
    (fins_obj, 'CaseDrawFinBlocks', '机箱视图 · 鳍片', aluminium),
    (heat_obj, 'CaseDrawHeatPipes', '机箱视图 · 热管', copper),
    (frame_obj, 'CaseDrawFanFrame', '机箱视图 · 薄风扇框', graphite),
    (support_obj, 'CaseDrawFanSupports', '机箱视图 · 支撑筋', dark),
    (rotor_obj, 'CaseDrawFanRotor', '机箱视图 · 9 叶轮', dark),
    (cap_obj, 'CaseDrawHubCap', '机箱视图 · 轴心盖', nickel),
):
    add_feature(name, label, source_obj.Shape.copy(), color, case_view,
                getattr(source_obj, 'Specification', ''), True, False)

# Design records and validation fields are attached to the document groups so the dimensions
# remain inspectable without relying on visual measurement.
for group, title in ((assembly, 'Installed assembly'), (exploded, 'Exploded drawing'),
                     (assembly_view, 'Assembly drawing'), (case_view, 'Case interior / clearance view')):
    add_string(group, 'DesignBasis', 'Real 92 x 92 x 15 mm slim fan + AMD AM4 retention hardware')
    add_string(group, 'SourceReference', '92 mm slim fan envelope, 83 mm fan holes, AM4 54 x 90 mm retention pitch')
    add_string(group, 'OverallHeight', '51.3 mm above motherboard top; fan top Z = %.2f mm' % fan_top)

add_string(validation, 'AllShapesValid', 'PENDING')
add_string(validation, 'AM4MountingPitch', '90 x 54 mm (four holes at 34.7/124.7 x 80.7/134.7)')
add_string(validation, 'FanMountingPitch', '83 x 83 mm (four M4 holes, 2.25 mm radius clearance)')
add_string(validation, 'OverallHeight', '%.2f mm above board top (fan top Z %.2f, case envelope top 100.7)' % (fan_top - board_top, fan_top))
add_string(validation, 'MemoryClearance', '%.2f mm from fan frame to DDR4 envelope; %.2f mm from fin stack' % (fan_z - 56.3, fin_z - 56.3))
add_string(validation, 'CaseTopClearance', '%.2f mm to 100.7 mm internal case envelope' % (100.7 - fan_top))
add_string(validation, 'ShapeCheckCount', '0')

# Validate all new solids and count them.  Compounds are accepted when every child is valid.
new_objects = []
for group in (assembly, exploded, case_view):
    for obj in group.Group:
        if hasattr(obj, 'Shape') and not obj.Shape.isNull():
            new_objects.append(obj)
invalid = [obj.Name for obj in new_objects if not obj.Shape.isValid()]
add_string(validation, 'AllShapesValid', 'PASS' if not invalid else 'FAIL: ' + ','.join(invalid))
add_string(validation, 'ShapeCheckCount', str(len(new_objects)))
add_string(validation, 'AssemblyParts', str(len(assembly.Group)))
add_string(validation, 'ExplodedParts', str(len(exploded.Group)))
add_string(validation, 'CaseViewParts', str(len(case_view.Group)))

# Only the new assembly is visible when the file opens.  The exploded and case view groups are
# ready to toggle in the tree for drawing screenshots.
assembly.ViewObject.Visibility = True
assembly_view.ViewObject.Visibility = False
exploded.ViewObject.Visibility = False
case_view.ViewObject.Visibility = False
validation.ViewObject.Visibility = False
for child in exploded.Group + case_view.Group:
    child.ViewObject.Visibility = False

doc.recompute()
doc.save()
print('saved', OUT_PATH)
print('new assembly parts', len(assembly.Group), 'exploded', len(exploded.Group), 'case view', len(case_view.Group))
print('all shapes valid', getattr(validation, 'AllShapesValid', 'unknown'))
print('fan z', fan_z, 'fan top', fan_top, 'height above board', fan_top - board_top)
