# -*- coding: utf-8 -*-
"""Add a printable AM4 cooler and mounting hardware to ITX200_Fit_AORUS."""
import FreeCAD as App, Part, math
from FreeCAD import Vector as V
from pathlib import Path

SRC = 'ITX200_Fit_AORUS'
BUILD = Path(__file__).resolve().parent.parent / 'build'
BUILD.mkdir(exist_ok=True)
OUT = str(BUILD / 'ITX200_Fit_AORUS_Cooler.FCStd')
doc = App.getDocument(SRC)

def rounded_box(x, y, z, w, d, h, r):
    r = min(r, w/2.0, d/2.0)
    s = Part.makeBox(w-2*r, d, h, V(x+r,y,z)).fuse(Part.makeBox(w, d-2*r, h, V(x,y+r,z)))
    for cx, cy in ((x+r,y+r),(x+w-r,y+r),(x+r,y+d-r),(x+w-r,y+d-r)):
        s = s.fuse(Part.makeCylinder(r,h,V(cx,cy,z)))
    return s.removeSplitter()

def obj(name, label, shape, color, lines=False):
    old = doc.getObject(name)
    if old: doc.removeObject(name)
    o = doc.addObject('Part::Feature', name)
    if isinstance(shape, list):
        shape = Part.makeCompound(shape)
    o.Label, o.Shape = label, shape
    o.ViewObject.ShapeColor = tuple(float(v)/255.0 for v in color)
    o.ViewObject.LineColor = tuple(float(v)*.35/255.0 for v in color)
    o.ViewObject.DisplayMode = 'Flat Lines' if lines else 'Shaded'
    o.ViewObject.LineWidth = 1.0
    o.ViewObject.Visibility = True
    return o

def add_note(o, text):
    o.addProperty('App::PropertyString','Specification','Manufacturing')
    o.Specification = text

def cut_holes(shape, centres, z, depth, radius):
    return shape.cut(Part.makeCompound([Part.makeCylinder(radius,depth,V(x,y,z)) for x,y in centres]))

cx, cy = 79.7, 107.7
board_z, top = 43.4, 45.0
mounts = [(34.7,80.7),(124.7,80.7),(34.7,134.7),(124.7,134.7)]
black=(30,33,38); graphite=(52,56,63); nickel=(150,155,158)
aluminium=(157,163,168); copper=(194,116,53); brass=(216,173,80)
pcb=(42,74,66); dark=(22,24,28)

for n in ('CpuKit','Processor','IHS','ColdPlate','CpuFins','CpuFanFrame','CpuFasteners','CpuFan','CpuFanCap'):
    o=doc.getObject(n)
    if o: o.ViewObject.Visibility=False
group = doc.getObject('CoolerMountKit')
if group: doc.removeObject(group.Name)
group = doc.addObject('App::DocumentObjectGroup','CoolerMountKit')
group.Label = '14b   安装散热器   ·   AM4 54 × 90 / 92 mm 风扇'

def add(name, label, shape, color, note, lines=False):
    o=obj(name,label,shape,color,lines); add_note(o,note); group.addObject(o); return o

cpu = rounded_box(cx-20,cy-20,top,40,40,1.25,.95)
add('CoolerCPU','AM4 CPU 基板 · 40 × 40 × 1.25',cpu,pcb,'AM4 package footprint 40 × 40 × 1.25 mm')
ihs = rounded_box(cx-18.7,cy-18.7,top+1.25,37.4,37.4,2.3,1.8)
add('CoolerIHS','CPU 金属顶盖 · 37.4 × 37.4 × 2.3',ihs,(192,194,190),'AM4 IHS nominal 37.4 × 37.4 × 2.3 mm')
plate = rounded_box(cx-18,cy-18,top+3.55,36,36,4.0,1.6).fuse(rounded_box(cx-16.8,cy-16.8,top+7.55,33.6,33.6,.8,1.2))
add('CoolerColdplate','铜底座 · 36 × 36 × 4.8',plate,copper,'36 × 36 mm copper base, 4.0 mm plate + 0.8 mm raised locating boss',True)

pipes=[]
for i in range(6):
    py, pz = cy-23.5+i*9.4, top+9.0+i*.65
    pipes.extend([Part.makeCylinder(1.5,76,V(cx-38,py,pz),V(1,0,0)),Part.makeCylinder(1.5,24,V(cx-38,py,pz),V(0,0,1)),Part.makeCylinder(1.5,24,V(cx+38,py,pz),V(0,0,1)),Part.makeSphere(1.5,V(cx-38,py,pz+24)),Part.makeSphere(1.5,V(cx+38,py,pz+24))])
add('CoolerHeatpipes','6 根 3 mm U 形热管',Part.makeCompound(pipes),(52,55,59),'Six nominal Ø3 mm heat pipes with 76 mm span and 24 mm risers',True)

fins=[Part.makeBox(77,.55,28,V(cx-38.5,cy-38.5+i*1.84,top+8.35)) for i in range(43)]
add('CoolerFins','43 片铝鳍片 · 77 × 79 × 28',Part.makeCompound(fins),aluminium,'43 fins, 0.55 mm thick, 1.29 mm air gap, 28 mm fin height',True)

fan_outer=rounded_box(cx-46,cy-46,top+36.35,92,92,15,5)
fan_inner=rounded_box(cx-40,cy-40,top+36.0,80,80,16,4)
fanframe=fan_outer.cut(fan_inner)
fanholes=[(cx-41.25,cy-41.25),(cx+41.25,cy-41.25),(cx-41.25,cy+41.25),(cx+41.25,cy+41.25)]
fanframe=cut_holes(fanframe,fanholes,top+36.0,16,2.1)
add('CoolerFanFrame','92 × 92 × 15 风扇框 · 圆角打印件',fanframe,graphite,'92 × 92 × 15 mm frame, R5 outer / R4 inner, 83 mm mounting pitch',True)

hub=Part.makeCylinder(8.2,3.0,V(cx,cy,top+41.7)); blades=[]
for i in range(7):
    a=2*math.pi*i/7.0
    def pt(r,da,z): return V(cx+r*math.cos(a+da),cy+r*math.sin(a+da),z)
    wire=Part.makePolygon([pt(8,-.34,top+41.75),pt(37,-.13,top+41.75),pt(39,.30,top+41.75),pt(11,.20,top+41.75),pt(8,-.34,top+41.75)])
    blade=Part.Face(wire).extrude(V(0,0,2.1)); blade.rotate(V(cx,cy,top+42.8),V(0,0,1),11); blades.append(blade)
add('CoolerFanRotor','7 叶风扇叶轮 · 92 mm',Part.makeCompound([hub]+blades),dark,'Seven swept blades, 39 mm tip radius, 2.1 mm printable thickness',True)
add('CoolerFanHub','风扇轴心盖 · Ø16.4',Part.makeCylinder(8.2,1.0,V(cx,cy,top+44.7)),(88,92,98),'Separate Ø16.4 × 1 mm hub cap for printing')

rails=[]
for rx in (34.7,124.7):
    rail=rounded_box(rx-6,cy-33,top,12,66,3.4,2.2)
    rail=cut_holes(rail,[(rx,cy-27),(rx,cy+27)],top-.1,3.7,2.15)
    rail=rail.cut(Part.makeCompound([Part.makeCylinder(3.6,1.0,V(rx,yy,top+2.6)) for yy in (cy-27,cy+27)])); rails.append(rail)
add('CoolerAM4Rails','AMD 平台扣具 · 双侧导轨 54 × 90',rails,black,'Two printable rails, 12 × 66 × 3.4 mm, AM4 hole pitch 54 × 90 mm, Ø4.2 clearance',True)

posts=[]; screws=[]
for x,y in mounts:
    posts.append(Part.makeCylinder(3.0,6.5,V(x,y,board_z-2.2)).cut(Part.makeCylinder(1.7,6.8,V(x,y,board_z-2.3))))
    shaft=Part.makeCylinder(1.55,11.0,V(x,y,top+1.0)); head=Part.makeCylinder(3.0,1.8,V(x,y,top+11.0))
    slot=Part.makeBox(4.1,.75,.9,V(x-2.05,y-.375,top+11.9)).fuse(Part.makeBox(.75,4.1,.9,V(x-.375,y-2.05,top+11.9)))
    screws.append(shaft.fuse(head.cut(slot)))
add('CoolerAM4Posts','AM4 扣具螺柱 · 4 × Ø6',posts,brass,'Four Ø6 mm stand-offs, 6.5 mm height, M3 / Ø3.4 mm pilot bore',True)
add('CoolerAM4Screws','M3 弹簧螺钉 · 4 枚',screws,nickel,'Four M3 clearance screws, 11 mm shaft, cross-drive pan head',True)

back=rounded_box(cx-52,cy-34,board_z-2.35,104,68,2.0,4)
back=back.cut(rounded_box(cx-20.5,cy-20.5,board_z-2.6,41,41,3,.9)); back=cut_holes(back,mounts,board_z-2.6,3.0,2.2)
for bx in (cx-38,cx+38): back=back.fuse(rounded_box(bx-4,cy-27,board_z-4.3,8,54,1.5,2))
add('CoolerAM4Backplate','AM4 钢背板 · 104 × 68 × 2',back,black,'104 × 68 × 2 mm backplate, 41 × 41 CPU relief, two stiffening ribs',True)

group.addProperty('App::PropertyString','MountingPitch','Documentation'); group.MountingPitch='AM4 54 × 90 mm'
group.addProperty('App::PropertyString','PrintGuidance','Documentation'); group.PrintGuidance='Flat rails, Ø4.2 clearance holes, 0.55 mm fins, 3 mm heatpipes'
doc.recompute(); doc.saveAs(OUT)
print('saved',OUT,'objects',len(doc.Objects))
