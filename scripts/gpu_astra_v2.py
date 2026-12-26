"""Standalone visual fit model for GIGABYTE GV-N4060OC-8GL.

Coordinates use X=card width, Y=card length toward the bracket, Z=height.
The envelope is 69 x 182 x 40 mm from the official specification. Fine
mechanical details are photo-scaled visual estimates and are not manufacturing
dimensions. Run inside FreeCAD Python.
"""
import math
from pathlib import Path
import FreeCAD as App
import Part
from FreeCAD import Vector as V

OUT = Path(__file__).resolve().parents[1] / "cad/components/rebuilt/ITX200_GPU_ASTRA_V2.FCStd"

def box(x, y, z, dx, dy, dz):
    return Part.makeBox(dx, dy, dz, V(x, y, z))

def rounded_xz(x, y, z, dx, dy, dz, r):
    s = box(x+r, y, z, dx-2*r, dy, dz).fuse(box(x, y, z+r, dx, dy, dz-2*r))
    for xx in (x+r, x+dx-r):
        for zz in (z+r, z+dz-r):
            s = s.fuse(Part.makeCylinder(r, dy, V(xx,y,zz), V(0,1,0)))
    return s.removeSplitter()

def prism(points, z, h):
    w = Part.makePolygon([V(x,y,z) for x,y in points] + [V(points[0][0],points[0][1],z)])
    return Part.Face(w).extrude(V(0,0,h))

def add(doc, group, name, label, shape, color):
    o = doc.addObject("Part::Feature", name); o.Label = label; o.Shape = shape
    o.ViewObject.ShapeColor = color; o.ViewObject.LineColor = (0.08,0.08,0.09); group.addObject(o)
    return o

if "ITX200_GPU_ASTRA_V2" in App.listDocuments():
    App.closeDocument("ITX200_GPU_ASTRA_V2")
doc = App.newDocument("ITX200_GPU_ASTRA_V2")
gpu = doc.addObject("App::DocumentObjectGroup", "GVN4060OC8GL")
gpu.Label = "GIGABYTE GV-N4060OC-8GL · standalone visual fit model"
gpu.addProperty("App::PropertyString", "OfficialEnvelope", "Reference")
gpu.OfficialEnvelope = "182 x 69 x 40 mm (L x W x H), GIGABYTE specification"
gpu.addProperty("App::PropertyString", "Datum", "Reference")
gpu.Datum = "Origin at PCB lower/front corner. X=width, Y=length toward rear I/O bracket, Z=height. Card envelope X0..69, Y0..182, Z0..40 mm."
gpu.addProperty("App::PropertyString", "EstimateNote", "Reference")
gpu.EstimateNote = "Fan, PCB, connector, fin and fastener positions are photo-scaled visual estimates. Bracket openings follow the exact SKU's 2 DisplayPort + 2 HDMI output specification."
black=(.035,.045,.055); graphite=(.12,.14,.17); silver=(.59,.63,.67); aluminum=(.40,.45,.49); pcb=(.035,.16,.09); brass=(.72,.52,.20); blue=(.10,.24,.72)
# Main envelope parts fit the exact official bounding box. The PCIe x16 edge
# runs along the PCB long side, opposite the fan/shroud edge. The I/O bracket
# remains at Y=182. Model the 82 mm contact bank on both PCB faces.
pcb_shape=box(2,0,2,65,182,1.6)
# Key relief at the middle of the long edge, with the two contact banks.
pcb_shape=pcb_shape.cut(box(1.9,89.4,1.9,3.2,3.2,1.8))
add(doc,gpu,"PCB","PCB · 1.6 mm edge · PCIe x16 gold edge opposite fan side",pcb_shape,pcb)
gold_pads=[]
for i in range(82):
    y=50.5+i
    if y+0.62 <= 89.4 or y >= 92.6:
        gold_pads.append(box(2.1,y,3.6,7.0,.62,.12))
        gold_pads.append(box(2.1,y,1.88,7.0,.62,.12))
fingers=add(doc,gpu,"GoldFingers","PCIe 4.0 x16 gold fingers · 82 contact stations per face · 1 mm pitch",Part.makeCompound(gold_pads),brass)
fingers.addProperty("App::PropertyString","MatingDatum","Connector")
fingers.MatingDatum="Insertion edge X=2.0 mm, PCB mid-plane Z=2.8 mm; card-axis span Y=50.5..132.1 mm. Male edge runs parallel to +Y, opposite the fan face. Key relief is Y=89.4..92.6 mm."
fingers.addProperty("App::PropertyString","ContactLayout","Connector")
fingers.ContactLayout="82 x 1.0 mm pitch stations per face across the 82 mm x16 contact bank; keyed relief removes four mechanical stations from the pad solids, leaving 78 visible pads per face. Top pad Z=3.60..3.72 mm; reverse pad Z=1.88..2.00 mm."
bp=box(1.5,1,0,66,180,0.8)
for xx in (4,65):
    for yy in (4,178): bp=bp.cut(Part.makeCylinder(1.35,1.2,V(xx,yy,-.1)))
for yy in range(18,174,12): bp=bp.cut(box(15,yy,-.1,39,3,1.1))
add(doc,gpu,"Backplate","Rear backplate · slots and corner holes",bp,graphite)
add(doc,gpu,"Base","Aluminium heat spreader",box(4,5,4,58,171,4),aluminum)
# Dense photo-inspired side fin bank, contained within 69 mm card width.
fins=[]
for i in range(35):
    yy=8+i*4.75
    fins.append(prism([(59,yy),(68.4,yy),(68.4,yy+1.7),(64,yy+1.7),(62,yy+1.2),(59,yy+1.2)],5.5,28))
add(doc,gpu,"Fins","35 aluminium cooler fins",Part.makeCompound(fins),silver)
add(doc,gpu,"Heatpipes","Copper heat pipe bends",Part.makeCompound([Part.makeCylinder(1.5,158,V(30,12,9),V(0,1,0)),Part.makeCylinder(1.5,158,V(36,12,9),V(0,1,0)),Part.makeCylinder(1.5,158,V(42,12,9),V(0,1,0))]),brass)
# Three low-profile GIGABYTE style axial fans and angular shroud, axes run along Z.
outline=[(1,5),(4,1),(64,1),(68,5),(68,177),(64,181),(4,181),(1,177)]
sh=prism(outline,29.6,3.0)
centers=[(34.5,32),(34.5,91),(34.5,150)]
fan_diameter=42.0
for x,y in centers: sh=sh.cut(Part.makeCylinder(fan_diameter/2,3.2,V(x,y,29.5)))
add(doc,gpu,"Shroud","Clipped three-fan shroud",sh,black)
fan_black=(.045,.052,.061); fan_graphite=(.12,.14,.16); logo_blue=(.08,.25,.72)
frames=[]; blades=[]; hubs=[]; hub_marks=[]; pads=[]; screws=[]; supports=[]; rings=[]
for fi,(x,y) in enumerate(centers):
    frame=box(x-22,y-22,29.8,44,44,5.0)
    frame=frame.cut(Part.makeCylinder(20.3,5.2,V(x,y,29.7)))
    for dx in (-18.5,18.5):
        for dy in (-18.5,18.5):
            frame=frame.cut(Part.makeCylinder(1.45,5.2,V(x+dx,y+dy,29.7)))
            pads.append(Part.makeCylinder(2.3,.7,V(x+dx,y+dy,34.2)))
            screws.append(Part.makeCylinder(.85,.8,V(x+dx,y+dy,34.1)))
    frames.append(frame)
    # Nine curved swept blades, lofted through changing radial sections to give
    # the impeller real thickness and a shallow axial twist.
    for k in range(9):
        angle=math.radians(k*360/9+fi*7)
        sections=[]
        for radius,center_offset,width,level in ((5.4,-13,15,35.0),(9,-10,17,35.35),(14,-4,16,35.65),(18,4,12,35.85)):
            theta=angle+math.radians(center_offset)
            points=[]
            for side in (-.5,.5):
                t=theta+math.radians(width*side)
                points.append(V(x+radius*math.cos(t),y+radius*math.sin(t),level))
            for side in (.5,-.5):
                t=theta+math.radians(width*side)
                points.append(V(x+radius*math.cos(t),y+radius*math.sin(t),level+1.15))
            sections.append(Part.Wire(Part.makePolygon(points+[points[0]]).Edges))
        blades.append(Part.makeLoft(sections,True,False))
    hubs.append(Part.makeCylinder(6.2,3.2,V(x,y,34.5)))
    hubs.append(Part.makeCylinder(4.8,.6,V(x,y,37.7)))
    mark=Part.makeCylinder(1.75,.12,V(x,y,38.31)).cut(Part.makeCylinder(1.15,.14,V(x,y,38.30)))
    mark=mark.cut(box(x+.95,y-.8,38.29,1.0,1.6,.16))
    mark=mark.fuse(box(x+.05,y-.24,38.31,1.55,.48,.12))
    hub_marks.append(mark)
    # Four tapered motor stays sit behind the rotating blade plane.
    for k in range(4):
        a=math.radians(k*90+22)
        inner=(x+5.2*math.cos(a),y+5.2*math.sin(a))
        outer=(x+19.4*math.cos(a),y+19.4*math.sin(a))
        supports.append(prism([inner,(inner[0]-1.1*math.sin(a),inner[1]+1.1*math.cos(a)),
                               (outer[0]-1.5*math.sin(a),outer[1]+1.5*math.cos(a)),outer],34.4,1.0))
    rings.append(Part.makeCylinder(20.8,1.2,V(x,y,34.8)).cut(Part.makeCylinder(20.1,1.4,V(x,y,34.7))))
add(doc,gpu,"OEMFanFrames","GIGABYTE low-profile fan frames · photo-scaled 44 mm square",Part.makeCompound(frames),fan_black)
add(doc,gpu,"OEMFanImpellers","Three nine-blade swept black impellers · curved lofted blades",Part.makeCompound(blades),fan_graphite)
hub_obj=add(doc,gpu,"OEMFanHubs","Rounded motor hubs and GIGABYTE-style center caps",Part.makeCompound(hubs),fan_black)
hub_obj.addProperty("App::PropertyString","HubGraphic","Reference")
hub_obj.HubGraphic="Three compact G-style center emblems are visual interpretations of the exact-SKU hub graphic."
add(doc,gpu,"OEMFanHubMarks","Small G-style center hub emblems",Part.makeCompound(hub_marks),(.70,.73,.76))
add(doc,gpu,"OEMFanMotorStays","Four rear motor support stays per fan",Part.makeCompound(supports),black)
add(doc,gpu,"OEMFanGuardRings","Stepped black fan aperture lips",Part.makeCompound(rings),fan_black)
add(doc,gpu,"OEMFanMountPads","Dark corner mounting pads · 12",Part.makeCompound(pads),fan_graphite)
add(doc,gpu,"OEMFanMountScrews","Recessed fan mounting screws · 12",Part.makeCompound(screws),silver)
# 8-pin power connector on the card's outer edge.
power=box(8,12,5.5,13,9,6.8).cut(box(10,11.8,7,9,9.4,3.8))
for ix in range(4):
    for iz in range(2): power=power.fuse(box(10.4+ix*2,12,7.4+iz*2,1,1,1))
add(doc,gpu,"PowerSocket","8-pin auxiliary power socket",power,black)
# Low profile bracket, four real output positions, and flange attachment details.
br=rounded_xz(0,179.8,1,69,2.2,39,1.1)
ports=[(7,2,9.5),(21,2,9.5),(38,2,9.5),(52,2,9.5)]
for x,_,w in ports: br=br.cut(box(x,179.5,9.0,w,2.8,8.6))
add(doc,gpu,"Bracket","Low-profile slot bracket · four connector openings",br,silver)
shells=[]
for index,(x,_,w) in enumerate(ports):
    # Alternate DisplayPort and HDMI; shape conveys connector shell and tongue.
    h=7.4 if index in (0,2) else 6.9
    outer=rounded_xz(x,180.0,9.6,w,2.0,h,.7)
    inner=rounded_xz(x+.7,179.8,10.2,w-1.4,2.5,h-1.2,.45)
    shells.append(outer.cut(inner))
    add(doc,gpu,"ConnectorTongue%d"%(index+1),("DisplayPort" if index in (0,2) else "HDMI")+" connector tongue",box(x+1,180.8,12.5,w-2,1.2,.7),blue)
add(doc,gpu,"ConnectorShells","2 DisplayPort + 2 HDMI metal shells",Part.makeCompound(shells),graphite)
add(doc,gpu,"BracketScrews","Bracket attachment screws",Part.makeCompound([Part.makeCylinder(1.4,1.1,V(3,180.8,3),V(0,1,0)),Part.makeCylinder(1.4,1.1,V(66,180.8,3),V(0,1,0))]),brass)
add(doc,gpu,"BracketFlange","Bracket upper and lower folded edges",Part.makeCompound([box(0,178.6,1,69,1.2,2.1),box(0,178.6,37.8,69,1.2,2.2)]),aluminum)
doc.recompute()
bb=Part.makeCompound([o.Shape for o in gpu.Group if hasattr(o,"Shape")]).BoundBox
assert all(o.Shape.isValid() for o in gpu.Group if hasattr(o,"Shape"))
assert abs(bb.XLength-69)<0.01 and abs(bb.YLength-182)<0.01 and abs(bb.ZLength-40)<0.01, (bb.XLength,bb.YLength,bb.ZLength)
OUT.parent.mkdir(parents=True,exist_ok=True)
doc.recompute(); doc.saveAs(str(OUT))
print("SAVED",OUT)
print("BOUNDING_BOX",bb.XMin,bb.XMax,bb.YMin,bb.YMax,bb.ZMin,bb.ZMax)
print("OBJECTS",len(gpu.Group))
