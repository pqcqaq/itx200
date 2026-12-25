# -*- coding: utf-8 -*-
"""Standalone COLORFUL GTX 1650 SUPER Lingdongsha LE 4G reconstruction.

Exact SKU sources and image evidence live in references/gpu/colorful-gtx-1650-super-lingdongsha-le-4g.
Official values used here are 180 mm card length and 90 mm fan diameter. Width,
height, fin pitch, connector dimensions and component positions are photo-scaled
estimates because the exact SKU page exposes no dimensioned mechanical drawing.
"""
from pathlib import Path
import json
import math
import FreeCAD as App
import FreeCADGui as Gui
import Part
from FreeCAD import Vector as V

ROOT = Path(__file__).resolve().parents[1]
NAME = "COLORFUL_GTX1650_SUPER_LINGDONGSHA_LE_4G_ASTRA"
OUT = ROOT / "cad/components/rebuilt" / (NAME + ".FCStd")
REF = ROOT / "references/gpu/colorful-gtx-1650-super-lingdongsha-le-4g"
PRE = ROOT / "previews/gpu/colorful-gtx-1650-super-lingdongsha-le-4g"
OUT.parent.mkdir(parents=True, exist_ok=True)
PRE.mkdir(parents=True, exist_ok=True)

try:
    if App.getDocument(NAME):
        App.closeDocument(NAME)
except Exception:
    pass
doc = App.newDocument(NAME)
doc.Label = "COLORFUL GeForce GTX 1650 SUPER 灵动鲨 LE 4G | standalone"

root = doc.addObject("App::Part", "ColorfulGTX1650S")
root.Label = "七彩虹 GTX 1650 SUPER 灵动鲨 LE 4G | 180 mm | single 90 mm fan"
meta = {
    "OfficialSKU": "Colorful GeForce GTX 1650 SUPER 灵动鲨 LE 4G",
    "OfficialPage": "https://www.colorful.cn/home/product?id=1740&mid=102",
    "OfficialCardLength": "180 mm",
    "OfficialFanDiameter": "90 mm",
    "GPU": "NVIDIA GeForce GTX 1650 SUPER, TU116, 4 GB GDDR6, 128 bit",
    "Outputs": "1 x DisplayPort, 1 x HDMI, 1 x DVI-D",
    "Power": "1 x 6-pin PCIe auxiliary power",
    "Estimated": "Card width 121 mm, overall height 42 mm, PCB outline, fin pitch, connector dimensions and component locations scaled from exact SKU photos",
    "Datum": "PCB bottom Z=0, gold fingers run along X, rear I/O bracket at Y=180, fan axis (60.5, 95.5, 40.0)",
    "Scope": "Standalone alternative GPU, never integrated into existing ITX assembly",
}
for k,v in meta.items():
    root.addProperty("App::PropertyString", k, "Evidence")
    setattr(root,k,v)

COLORS = {
    "pcb": (0.035,0.045,0.055), "black": (0.055,0.06,0.075),
    "shroud": (0.075,0.08,0.095), "edge": (0.15,0.16,0.18),
    "metal": (0.56,0.58,0.60), "silver": (0.76,0.78,0.79),
    "gold": (0.78,0.54,0.16), "copper": (0.72,0.30,0.10),
    "red": (0.68,0.08,0.05), "white": (0.92,0.93,0.94),
    "gray": (0.28,0.30,0.32), "blue": (0.05,0.15,0.35),
}

def group(name, label):
    g = doc.addObject("App::DocumentObjectGroup", name)
    g.Label = label
    root.addObject(g)
    return g

def add(g,name,label,shape,color,mode="Flat Lines"):
    o = doc.addObject("Part::Feature",name)
    o.Label = label
    o.Shape = shape if not isinstance(shape,list) else Part.makeCompound(shape)
    o.ViewObject.ShapeColor = color
    o.ViewObject.DisplayMode = mode
    o.ViewObject.LineWidth = 1.0
    g.addObject(o)
    return o

def box(x,y,z,dx,dy,dz,r=0):
    s=Part.makeBox(dx,dy,dz,V(x,y,z))
    if r:
        edges=[e for e in s.Edges if len(e.Vertexes)>1]
        try:s=s.makeFillet(r,edges)
        except:pass
    return s

def cyl(x,y,z,r,h,axis=V(0,0,1)):
    return Part.makeCylinder(r,h,V(x,y,z),axis)

def ring(x,y,z,ro,ri,h,axis=V(0,0,1)):
    return cyl(x,y,z,ro,h,axis).cut(cyl(x,y,z-0.05,ri,h+0.1,axis))

def prism(points,z,h):
    wire=Part.makePolygon([V(x,y,z) for x,y in points]+[V(points[0][0],points[0][1],z)])
    return Part.Face(wire).extrude(V(0,0,h))

def phillips(x,y,z,r=2,h=1):
    s=cyl(x,y,z,r,h)
    a=box(x-r*.65,y-r*.13,z+h*.35,r*1.3,r*.26,h)
    b=box(x-r*.13,y-r*.65,z+h*.35,r*.26,r*1.3,h)
    return s.cut(a.fuse(b))

def torus(x,y,z,major,minor):
    return Part.makeTorus(major,minor,V(x,y,z))

pcb_group=group("PCB","01 PCB | 180 mm sharp outline, edge connector and mounting")
gpu_group=group("GPUCore","02 GPU core, VRAM and power components")
sink_group=group("Heatsink","03 aluminum fin stack, heat spreader and heatpipes")
fan_group=group("Fan","04 one 90 mm fan | frame, guard, hub and nine blades")
shroud_group=group("Shroud","05 Lingdongsha angular shroud and graphics")
bracket_group=group("Bracket","06 rear I/O bracket | DP, HDMI, DVI-D and vent lattice")
power_group=group("Power","07 six-pin PCIe auxiliary power")
back_group=group("Backside","08 back PCB populated details and mounting screws")

# Coordinate assumptions constrained by official 180 mm length and 90 mm fan.
L,W,H = 180.0,121.0,42.0
PCB_Z = 2.0
# Cut angular corners from a 180 x 112 PCB envelope.
pcb_shape=box(0,0,PCB_Z,112,180,1.6)
pcb_shape=pcb_shape.cut(prism([(0,0),(8,0),(0,8)],PCB_Z-0.1,2))
pcb_shape=pcb_shape.cut(prism([(112,180),(104,180),(112,172)],PCB_Z-0.1,2))
pcb_shape=pcb_shape.cut(box(0,178.3,PCB_Z-0.1,112,2.0,2.1))
add(pcb_group,"PCB","Black PCB | 180 x 112 x 1.6 mm, photo-scaled outline",pcb_shape,COLORS["pcb"])

# Gold fingers on the lower edge, with the visible notch arrangement.
fingers=[]
for i in range(64):
    x=9.5+i*1.42
    fingers.append(box(x,-0.35,PCB_Z-0.04,0.82,6.9,0.40,0.08))
fingers += [box(4.2,-0.35,PCB_Z-0.04,2.1,6.9,0.40,0.08)]
add(pcb_group,"GoldFingers","PCIe x16 gold fingers | 64 contacts and notched key",fingers,COLORS["gold"])

# PCB rear edge copper and mounting ring.
for x,y in [(7.8,7.5),(104.5,7.5),(8.0,165.0),(105.0,165.0),(63.5,95.0)]:
    add(pcb_group,"MountPad","Copper mounting pad",ring(x,y,PCB_Z+1.6,3.0,1.7,0.08),COLORS["copper"])
for i,(x,y) in enumerate([(7.8,7.5),(104.5,7.5),(8.0,165.0),(105.0,165.0)]):
    add(pcb_group,"BoardScrew","PCB mounting screw %d"%(i+1),phillips(x,y,PCB_Z+1.62,2.1,0.7),COLORS["silver"])

# GPU package, four GDDR6 packages, VRM inductors and capacitors.
add(gpu_group,"GPUCore","TU116 GPU package | sharp square package",[
    box(42,75,3.65,36,36,2.1),
    box(45,78,5.74,30,30,0.26),
],COLORS["silver"])
for i,(x,y) in enumerate([(30,72),(30,111),(74,72),(74,111)]):
    add(gpu_group,"GDDR6","GDDR6 memory package %d"%(i+1),box(x,y,3.72,16,10,1.2,0.6),COLORS["black"])
    add(gpu_group,"MemoryTop","Memory top pad %d"%(i+1),box(x+0.6,y+0.6,4.93,14.8,8.8,0.08,0.2),COLORS["silver"])
for i in range(5):
    x=15+i*6.5
    add(gpu_group,"VRMChoke","VRM ferrite choke %d"%(i+1),box(x,28,3.7,4.8,10.2,5.4,0.35),COLORS["gray"])
    add(gpu_group,"VRMCap","VRM capacitor %d"%(i+1),cyl(x+2.4,43,3.7,2.0,5.2),COLORS["black"])
for i in range(8):
    x=12+i*5.8
    add(gpu_group,"Decoupling","SMD capacitor cluster %d"%(i+1),box(x,54,3.67,2.8,4.2,0.95,0.15),COLORS["silver"])

# Heatsink copper contact plate and many individual aluminum fins.
base=box(8,18,6.1,96,140,3.0,1.5)
# Broad base notches echo the photo's stepped fin perimeter.
base=base.cut(box(8,18,5.9,17,21,3.5,1.5)).cut(box(87,18,5.9,17,21,3.5,1.5))
add(sink_group,"Heatspreader","Aluminum heat spreader plate | photo-scaled",base,COLORS["silver"])
add(sink_group,"CopperContact","GPU copper contact plate",box(40,72,5.95,40,40,0.30,1.0),COLORS["copper"])
# Dense vertical fin array, split around the central heat path.
for i in range(42):
    x=11+i*2.28
    add(sink_group,"Fin","Individual aluminum fin %02d"%(i+1),box(x,22,9.0,0.72,126,19.5,0.12),COLORS["metal"])
# Side fins and top rails make the stack readable in side views.
for i in range(9):
    y=25+i*13.8
    add(sink_group,"SideFin","Perimeter fin %02d"%(i+1),box(8,y,9.0,4.0,0.72,18.8,0.12),COLORS["metal"])
    add(sink_group,"SideFin","Perimeter fin %02d"%(i+1),box(100,y,9.0,4.0,0.72,18.8,0.12),COLORS["metal"])
# two continuous curved heatpipes.
for x in (43,72):
    path=Part.makePolygon([V(x,24,11),V(x,40,11),V(x,56,18),V(x,85,18),V(x,120,23),V(x,153,23)])
    try:
        pipe=Part.Wire(path.Edges).makePipeShell([Part.Wire(Part.makeCircle(2.4,V(x,24,11),V(0,1,0)))],True,False)
    except:
        pipe=cyl(x,24,11,2.4,128,V(0,1,0))
    add(sink_group,"Heatpipe","Copper heatpipe %s"%(x),pipe,COLORS["copper"])

# Fan frame centered on x=60.5, y=95.5, z=36, diameter 90.
cx,cy=60.5,95.5
frame=box(15.5,50.5,34.5,90,90,4.5)
fan_cut=cyl(cx,cy,34.0,45.0,6)
frame=frame.cut(fan_cut)
add(fan_group,"FanFrame","90 mm single fan frame",frame,COLORS["black"])
add(fan_group,"FanGuard","Raised circular guard ring",ring(cx,cy,38.7,44.7,42.5,1.2),COLORS["edge"])
# 9 curved blades made from tapered polygon solids with hub connection.
add(fan_group,"FanHub","Fan hub and Colorful medallion",[
    cyl(cx,cy,38.9,13.5,4.2), ring(cx,cy,43.0,12.4,10.7,0.45)
],COLORS["black"])
blade_shapes=[]
for i in range(9):
    angle=math.radians(i*40)
    def p(r,a,z):
        return (cx+r*math.cos(angle+a), cy+r*math.sin(angle+a), z)
    pts=[p(10,-0.28,39.2),p(41,-0.10,39.0),p(42,0.22,39.0),p(17,0.45,39.4)]
    blade_shapes.append(prism([(x,y) for x,y,z in pts],39.1,1.7))
add(fan_group,"FanBlades","Nine swept fan blades",blade_shapes,COLORS["black"])
add(fan_group,"FanBadge","Colorful hub badge",cyl(cx,cy,43.2,9.7,0.38),COLORS["silver"])

# Angular shroud with raised side rails and the characteristic central cover.
shroud_outline=[(4,16),(26,16),(36,27),(86,27),(111,16),(117,20),(117,161),(111,168),(100,168),(92,160),(28,160),(20,168),(8,168),(4,160)]
shroud=prism(shroud_outline,29.0,6.0)
# Open large circular fan window.
shroud=shroud.cut(cyl(cx,cy,28.5,44.6,7.5))
add(shroud_group,"ShroudMain","Angular black Lingdongsha shroud",shroud,COLORS["shroud"])
add(shroud_group,"ShroudRails","Raised angular perimeter rails",[
    box(4,16,35.0,5,152,4.0,1.0),box(112,20,35.0,5,144,4.0,1.0),
    prism([(20,18),(32,18),(41,28),(34,34),(20,24)],35,3.0),
    prism([(101,18),(112,18),(111,34),(97,29)],35,3.0)
],COLORS["edge"])
# Photo-derived side honeycomb / hex ventilation perforation as ring openings.
vents=[]
for row in range(4):
    for col in range(8):
        x=11+col*5.6+(row%2)*2.8
        y=22+row*4.4
        verts=[(x+2.2*math.cos(k*math.pi/3),y+2.2*math.sin(k*math.pi/3)) for k in range(6)]
        vents.append(prism(verts,35.0,0.5))
add(shroud_group,"VentDetail","Hex ventilation accent pads",vents,COLORS["black"])
# White stripes and COLORFUL mark approximated from exact SKU image.
stripe_shapes=[]
for y in (34,43,52):
    stripe_shapes.append(box(19,y,35.2,29,0.75,0.15,0.35))
add(shroud_group,"Graphics","White shroud graphics lines",stripe_shapes,COLORS["white"])
font="C:/Windows/Fonts/arialbd.ttf"
chars=Part.makeWireString("COLORFUL",font,4.8,0)
solid=Part.makeCompound([Part.makeFace(w,"Part::FaceMakerBullseye").extrude(V(0,0,0.18)) for w in chars if w])
bb=solid.BoundBox;solid.translate(V(-bb.Center.x,-bb.Center.y,-bb.ZMin));solid.translate(V(29,72,35.15))
add(shroud_group,"Logo","COLORFUL shroud logo",solid,COLORS["red"])

# Rear bracket plate with exact SKU visible output arrangement.
bracket=box(0,177.5,0.8,121,2.0,40.0,0.5)
# large triangular lattice holes in upper half.
for row in range(3):
    for col in range(12):
        x=7+col*8.7+(row%2)*4.35
        z=21+row*5.5
        pts=[(x+2.2*math.cos(k*math.pi/3),177.2,z+2.2*math.sin(k*math.pi/3)) for k in range(6)]
        hole=Part.Face(Part.makePolygon([V(a,b,c) for a,b,c in pts]+[V(pts[0][0],pts[0][1],pts[0][2])])).extrude(V(0,3,0))
        bracket=bracket.cut(hole)
add(bracket_group,"BracketPlate","Rear I/O steel bracket with triangular vent lattice",bracket,COLORS["metal"])
# Port shells on the rear plate, left-to-right DP, HDMI, DVI-D.
ports=[("DisplayPort",19,11,15,7),("HDMI",39,11,14,7),("DVI-D",74,8,27,15)]
for name,x,z,w,h in ports:
    outer=box(x,177.1,z,w,3.0,h,1)
    inner=box(x+1.5,176.9,z+1.5,w-3,3.4,h-3,0.6)
    add(bracket_group,name,name+" metal shell",outer.cut(inner),COLORS["silver"])
    add(bracket_group,name+"Insert",name+" black insert",inner,COLORS["black"])
# bracket mounting ears and fasteners.
for z in (7,34):
    add(bracket_group,"BracketScrew","Rear bracket Phillips screw",phillips(4.5,176.8,z,2.6,0.8),COLORS["silver"])
# 6-pin side power connector, visible at front lower edge.
power_shell=box(20,10,3.7,15,9,8,0.8)
for i in range(6):
    x=22.4+(i%3)*3.8
    y=12.1+(i//3)*3.8
    add(power_group,"PowerContact","6-pin power terminal %d"%(i+1),cyl(x,y,3.6,0.65,3.4),COLORS["gold"])
add(power_group,"PowerSocket","PCIe 6-pin socket housing",power_shell,COLORS["black"])

# Back-side visual model from exact SKU rear photo.
back_plate=box(3,8,0,103,160,0.55,1.4)
add(back_group,"BackPCB","Backside PCB plane",back_plate,COLORS["pcb"])
for i,(x,y) in enumerate([(14,23),(42,58),(74,112),(93,139),(53,151)]):
    add(back_group,"BackScrew","Backside screw %d"%(i+1),phillips(x,y,0.58,2.3,0.7),COLORS["silver"])
for i in range(18):
    x=10+(i%9)*8.8
    y=18+(i//9)*10
    add(back_group,"BackSMD","Backside SMD pair %d"%(i+1),box(x,y,0.58,2.8,5.1,0.8,0.15),COLORS["gray"])

doc.recompute()
def validate(document):
    features=[o for o in document.Objects if o.TypeId=="Part::Feature"]
    invalid=[o.Name for o in features if o.Shape.isNull() or not o.Shape.isValid() or o.Shape.Volume<=0]
    # Use the full physical card including edge connector and bracket.
    shape=Part.makeCompound([o.Shape for o in features])
    bb=shape.BoundBox
    limits=[round(bb.XMin,3),round(bb.YMin,3),round(bb.ZMin,3),round(bb.XMax,3),round(bb.YMax,3),round(bb.ZMax,3)]
    return {
        "document": NAME,
        "features": len(features),
        "invalid": invalid,
        "bounds_mm": limits,
        "overall_size_mm": [round(bb.XLength,3),round(bb.YLength,3),round(bb.ZLength,3)],
        "official_length_mm": 180.0,
        "official_fan_diameter_mm": 90.0,
        "estimated_card_width_mm": 121.0,
        "estimated_height_mm": 42.0,
        "fan_blade_count": 9,
        "display_ports": ["DisplayPort","HDMI","DVI-D"],
        "power_connector": "6-pin PCIe",
        "groups": [o.Name for o in document.Objects if o.TypeId=="App::DocumentObjectGroup"],
    }

def save_view(name, view_name):
    if view_name=="top": view.viewTop()
    elif view_name=="front": view.viewFront()
    elif view_name=="rear": view.viewRear()
    else: view.viewAxonometric()
    view.fitAll(); view.redraw()
    view.saveImage(str(PRE/(name+".png")),1500,1050,"Current")

doc.recompute()
report=validate(doc)
if report["invalid"]:
    raise RuntimeError(report)
Gui.showMainWindow(); Gui.updateGui()
view=Gui.activeDocument().activeView()
save_view("isometric","iso")
save_view("top","top")
save_view("rear","rear")
# Show heatsink and PCB details by hiding the main shroud only.
shroud_group.Visibility=False
save_view("internals","iso")
shroud_group.Visibility=True
doc.saveAs(str(OUT))
App.closeDocument(doc.Name)
reopened=App.openDocument(str(OUT))
reopened_report=validate(reopened)
if reopened_report["invalid"] or reopened_report["features"] != report["features"]:
    raise RuntimeError({"before":report,"after":reopened_report})
(REF/"validation.json").write_text(json.dumps({"before_reopen":report,"after_reopen":reopened_report,"reopened":True},ensure_ascii=False,indent=2),encoding="utf-8")
# Restore isometric view in the opened file.
Gui.getDocument(reopened.Name).activeView().viewAxonometric()
Gui.getDocument(reopened.Name).activeView().fitAll()
Gui.getDocument(reopened.Name).activeView().redraw()
print(json.dumps({"output":str(OUT),"report":reopened_report},ensure_ascii=False))
