import FreeCAD as App, Part
from FreeCAD import Vector as V
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / 'build' / 'AMD_Ryzen7_5800X_AM4.FCStd'
OUT.parent.mkdir(exist_ok=True)

def rounded(x,y,z,w,d,h,r):
    r=min(r,w/2,d/2)
    s=Part.makeBox(w-2*r,d,h,V(x+r,y,z)).fuse(Part.makeBox(w,d-2*r,h,V(x,y+r,z)))
    for px,py in ((x+r,y+r),(x+w-r,y+r),(x+r,y+d-r),(x+w-r,y+d-r)):
        s=s.fuse(Part.makeCylinder(r,h,V(px,py,z)))
    return s.removeSplitter()

doc=App.newDocument('AMD_Ryzen7_5800X_AM4')
pcb=doc.addObject('Part::Feature','PCB'); pcb.Shape=rounded(0,0,0,40,40,1.1,1.4)
ihs=doc.addObject('Part::Feature','IHS'); ihs.Shape=rounded(.2,.2,1.1,39.6,39.6,2.6,2)
pins=[]
for i in range(-19,20):
    for j in range(-19,20):
        if max(abs(i),abs(j))<=6 or abs(i)+abs(j)>36 or (j in (-10,10) and i in (-4,-3,3,4)): continue
        pins.append(Part.makeCylinder(.32,.18,V(20+j,20+i,-.18)))
pga=doc.addObject('Part::Feature','AM4_PGA_1331'); pga.Shape=Part.makeCompound(pins)
pads=[Part.makeCylinder(.42,.08,V(20+j,20+i,-.08)) for i in range(-15,16,2) for j in range(-15,16,2)]
rear=doc.addObject('Part::Feature','RearContacts'); rear.Shape=Part.makeCompound(pads)
doc.recompute(); doc.saveAs(str(OUT))
