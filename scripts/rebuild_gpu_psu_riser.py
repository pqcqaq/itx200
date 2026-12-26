# -*- coding: utf-8 -*-
"""Build independent GPU, FLEX PSU and PCIe riser modules.

The modules are rebuilt from simple native Part solids. Dimensions from the
project's source records are kept in document metadata. Photo-derived details
are named in the metadata so they can be changed without touching the preserved
assembly.
"""
from pathlib import Path
import math, json
import FreeCAD as App
import Part
from FreeCAD import Vector as V

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "cad/components/rebuilt"
PRE = ROOT / "previews/rebuild"
OUT.mkdir(parents=True, exist_ok=True)
PRE.mkdir(parents=True, exist_ok=True)

COLORS = {
    "black": (0.045,0.05,0.06), "graphite": (0.12,0.14,0.17),
    "dark": (0.025,0.03,0.035),
    "silver": (0.65,0.68,0.7), "copper": (0.65,0.32,0.12),
    "pcb": (0.04,0.22,0.11), "brass": (0.72,0.48,0.12),
    "blue": (0.04,0.18,0.68), "red": (0.75,0.08,0.05),
    "yellow": (0.88,0.62,0.08), "white": (0.83,0.84,0.80),
}

def close_doc(name):
    try:
        d = App.getDocument(name)
    except Exception:
        d = None
    if d: App.closeDocument(name)

def box(x,y,z,dx,dy,dz): return Part.makeBox(dx,dy,dz,V(x,y,z))
def cyl(x,y,z,r,h,axis=V(0,0,1)): return Part.makeCylinder(r,h,V(x,y,z),axis)
def rounded_box(x,y,z,dx,dy,dz,r):
    s=box(x+r,y,z,dx-2*r,dy,dz).fuse(box(x,y+r,z,dx,dy-2*r,dz))
    for px in (x+r,x+dx-r):
        for py in (y+r,y+dy-r): s=s.fuse(cyl(px,py,z,r,dz))
    return s.removeSplitter()
def ring(x,y,z,ro,ri,h,axis=V(0,0,1)):
    return cyl(x,y,z,ro,h,axis).cut(cyl(x,y,z,ri,h+.2,axis))
def add(doc,parent,name,label,shape,color="black",note=""):
    o=doc.addObject("Part::Feature",name); o.Label=label; o.Shape=shape
    o.ViewObject.ShapeColor=COLORS[color]; o.ViewObject.LineColor=(.08,.08,.08)
    if note:
        o.addProperty("App::PropertyString","ModelBasis","Reference"); o.ModelBasis=note
    parent.addObject(o); return o
def group(doc,name,label,parent=None):
    g=doc.addObject("App::DocumentObjectGroup",name); g.Label=label
    if parent: parent.addObject(g)
    return g
def meta(doc, title, source, assumptions, nominal):
    n=doc.addObject("App::FeaturePython","ModelNotes"); n.Label="READ ME | "+title
    for k,v in {"OfficialSources":source,"Assumptions":assumptions,"NominalEnvelope":nominal}.items():
        n.addProperty("App::PropertyString",k,"Reference"); setattr(n,k,v)
    return n
def valid_report(doc,path,nominal):
    feats=[o for o in doc.Objects if o.TypeId=="Part::Feature" and hasattr(o,"Shape") and not o.Shape.isNull()]
    invalid=[o.Name for o in feats if not o.Shape.isValid() or o.Shape.Volume<=0]
    bb=Part.makeCompound([o.Shape for o in feats]).BoundBox if feats else None
    data={"document":doc.Name,"features":len(feats),"invalid":invalid,
          "bounds":None if bb is None else [bb.XMin,bb.YMin,bb.ZMin,bb.XMax,bb.YMax,bb.ZMax],
          "nominal":nominal}
    path.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding="utf-8")
    return data
def save_preview(doc,path):
    try:
        import FreeCADGui as Gui
        Gui.activeDocument().activeView().viewAxonometric(); Gui.activeDocument().activeView().fitAll(); Gui.activeDocument().activeView().saveImage(str(path),1200,850,"Current")
    except Exception: pass

def build_gpu():
    name="ITX200_GPU_REBUILT"
    close_doc(name); d=App.newDocument(name); root=group(d,"GPU_Assembly","GPU rebuilt | low-profile triple fan")
    pcbg=group(d,"PCB","PCB and backplate",root); heats=group(d,"Heatsink","Copper plate and fin stack",root); fan=group(d,"FanShroud","Shroud and three fan modules",root); mount=group(d,"Bracket","Low-profile bracket and ports",root); hw=group(d,"Hardware","Screws and auxiliary power",root)
    # 182 x 69 x 40 mm official envelope. Local axes are X width, Y length, Z height.
    add(d,pcbg,"GPU_PCB","PCB 182 x 66 x 1.6",rounded_box(1.5,1.0,1.5,66,181,1.6,1.2),"pcb","Official size basis https://www.gigabyte.com/Graphics-Card/GV-N4060OC-8GL/sp")
    add(d,pcbg,"GPU_Backplate","Slotted backplate",rounded_box(1.0,.5,.4,67,182,.8,1.3),"graphite","Photo-derived slots")
    slots=[box(8,y,.1,49,4,.9) for y in range(20,176,13)]
    d.getObject("GPU_Backplate").Shape=d.getObject("GPU_Backplate").Shape.cut(Part.makeCompound(slots))
    add(d,heats,"GPU_Base","Aluminium heatsink base",rounded_box(3,5,3.1,61,173,3,1.2),"silver")
    fins=[]
    for i in range(34): fins.append(box(59.2,8+i*4.9,6,3.6,2.7,27))
    add(d,heats,"GPU_SideFins","34 individual fin plates",Part.makeCompound(fins),"silver","Photo-derived 34-fins")
    add(d,heats,"GPU_FinRails","Fin end rails",Part.makeCompound([box(58.5,7,6,4,174,1.4),box(58.5,7,32.8,4,174,1.4)]),"graphite")
    shroud=rounded_box(0,0,34,69,182,3,4); openings=[]
    centers=(31,91,151)
    for cy in centers: openings.append(cyl(34.5,cy,33.5,22,4))
    shroud=shroud.cut(Part.makeCompound(openings)); add(d,fan,"GPU_Shroud","Angular triple-fan shroud",shroud,"black")
    for k,cy in enumerate(centers,1):
        fg=group(d,f"Fan{k}",f"Fan {k}",fan)
        add(d,fg,f"Fan{k}_Frame",f"92? thin card fan frame",ring(34.5,cy,34,22,19.7,2.8),"graphite","Photo-derived 42 mm fan diameter")
        blades=[]
        for i in range(9):
            a=2*math.pi*i/9; r1=5; r2=18.5
            p=[V(34.5+r1*math.cos(a-.25),cy+r1*math.sin(a-.25),36.8),V(34.5+r2*math.cos(a+.05),cy+r2*math.sin(a+.05),36.8),V(34.5+r2*math.cos(a+.42),cy+r2*math.sin(a+.42),36.8),V(34.5+r1*math.cos(a+.2),cy+r1*math.sin(a+.2),36.8)]
            w=Part.makePolygon(p+[p[0]]); blades.append(Part.Face(w).extrude(V(0,0,.7)))
        add(d,fg,f"Fan{k}_Blades",f"Fan {k} swept nine blades",Part.makeCompound(blades),"black")
        add(d,fg,f"Fan{k}_Hub",f"Fan {k} hub",cyl(34.5,cy,36.8,5,1),"graphite")
        add(d,fg,f"Fan{k}_Badge",f"Fan {k} badge",cyl(34.5,cy,37.8,2.8,.15),"blue")
    bracket=box(0,179,4,69,2.4,35).cut(Part.makeCompound([box(10,178,12,12,4,6),box(29,178,12,12,4,6),box(48,178,12,12,4,6)]))
    add(d,mount,"GPU_LowProfileBracket","Half-height slot bracket",bracket,"silver","Official low-profile bracket accessory")
    for i,x in enumerate((11,30,49),1): add(d,mount,f"GPU_Port{i}",f"Display connector {i}",rounded_box(x,181.4,13,11,2.2,6,.5),"dark")
    add(d,hw,"GPU_AuxPower","8-pin auxiliary socket",rounded_box(8,8,6,12,4,4,.8),"black")
    meta(d,"GPU rebuilt","Official: https://www.gigabyte.com/Graphics-Card/GV-N4060OC-8GL/sp (182 x 69 x 40 mm, low-profile bracket); construction reference: https://www.gigabyte.com/Graphics-Card/GV-N2070GAMING-OC-8GC","Photo-derived only where public specification is missing: 42 mm fan diameter, blade count, guard rings, fin pitch, exact port layout and auxiliary socket placement.","69 x 182 x 40 mm")
    d.recompute(); report=valid_report(d,ROOT/"references/rebuild/gpu_validation.json","69 x 182 x 40 mm"); d.saveAs(str(OUT/"ITX200_GPU_REBUILT.FCStd")); save_preview(d,PRE/"gpu_rebuilt.png"); return d,report

def build_psu():
    name="ITX200_PSU_REBUILT"; close_doc(name); d=App.newDocument(name); root=group(d,"PSU_Assembly","FLEX-ATX PSU rebuilt")
    shell=group(d,"Housing","150 x 81.5 x 40.5 shell",root); fan=group(d,"RearFan","40 mm fan and guard",root); conn=group(d,"Connectors","IEC and DC output",root); wire=group(d,"Wiring","ATX24 EPS8 PCIe8 wiring",root)
    x,y,z=0,0,0; W,D,H=81.5,150,40.5
    panels=[box(x,y,z,W,D,1.2),box(x,y,z+H-1.2,W,D,1.2),box(x,y,z,1.2,D,H),box(x+W-1.2,y,z,1.2,D,H),box(x,y,z,W,1.2,H),box(x,y+D-1.2,z,W,1.2,H)]
    add(d,shell,"PSU_Shell","Folded six-panel shell",Part.makeCompound(panels),"black","Official class envelope and local PSU records")
    vents=[box(8+i*5.5,78,z+H-1,3,13,1.4) for i in range(12)]; add(d,shell,"PSU_TopVents","Pressed top vent slots",Part.makeCompound(vents),"silver")
    cx,cy,cz=40.75,149,20.25
    add(d,fan,"PSU_FanDisk","40 mm fan rotor disk",cyl(cx,cy,cz,17.5,.3,V(0,1,0)),"black")
    rings=[ring(cx,cy,cz,18.5,17.6,.7,V(0,1,0)),ring(cx,cy,cz,14.8,14,.7,V(0,1,0)),ring(cx,cy,cz,10.4,9.6,.7,V(0,1,0))]
    spokes=[box(cx-.5,cy,cz-17,1,0.7,34),box(cx-17,cy,cz-.5,34,0.7,1)]
    add(d,fan,"PSU_FanGuard","40 mm fan wire guard",Part.makeCompound(rings+spokes),"silver")
    bezel=rounded_box(54,148.5,4,24,2.3,31,.8).cut(box(56,148,6,20,3,25)); add(d,conn,"PSU_IEC_C14","IEC C14 inlet bezel",bezel,"graphite","IEC 60320 C14 outline")
    add(d,conn,"PSU_IEC_Contacts","L N PE contacts",Part.makeCompound([box(59+i*6.5,148,13,1.5,2,5) for i in range(3)]),"silver")
    add(d,conn,"PSU_Rocker","AC rocker switch",rounded_box(47,148.5,18,6,2,11,.7),"black")
    for idx,(label,start,end,color) in enumerate([("ATX24",(15,0,28),(30,-35,10),"red"),("EPS8",(64,0,31),(72,-40,18),"yellow"),("PCIe8",(43,0,26),(50,-62,20),"yellow")],1):
        sx,sy,sz=start; ex,ey,ez=end
        conduct=[]
        for j in range(8 if label!="ATX24" else 12):
            off=(j-(11 if label=="ATX24" else 7)/2)*.8
            pts=[(sx+off,sy,sz),(sx+off,sy-8,sz+1),(ex+off*.4,ey+4,ez),(ex+off*.2,ey,ez)]
            conduct.append(Part.makeCompound([Part.makeCylinder(.38,(V(*b)-V(*a)).Length,V(*a),V(*b)-V(*a)) for a,b in zip(pts,pts[1:])]))
        plug=rounded_box(ex-3,ey-2,ez-2,6,4,4,.5); add(d,wire,f"PSU_{label}",label+" harness",Part.makeCompound(conduct+[plug]),color,"Photo-derived path, connector count matches required topology")
    meta(d,"PSU rebuilt","Official references: https://www.fsp-group.com/en/product/FlexGURU500W.html; https://www.silverstonetek.com/en/product/info/power-supplies/FX500/; IEC C14: https://www.schurter.com/en/datasheet/6100.3200. Project envelope record: 150 x 81.5 x 40.5 mm.","Explicit topology is ATX24 + CPU EPS8 + GPU PCIe8. Photo-derived only where public specification is missing: internal PCB, fan blade profile, cable gauge, connector keying and exact gland offsets.","81.5 x 150 x 40.5 mm shell")
    d.recompute(); report=valid_report(d,ROOT/"references/rebuild/psu_validation.json","81.5 x 150 x 40.5 mm"); d.saveAs(str(OUT/"ITX200_PSU_REBUILT.FCStd")); save_preview(d,PRE/"psu_rebuilt.png"); return d,report

def build_riser():
    name="ITX200_RISER_REBUILT"; close_doc(name); d=App.newDocument(name); root=group(d,"Riser_Assembly","PCIe 4.0 dual reverse riser")
    c1=group(d,"FemaleConnector","GPU-side female connector",root); c2=group(d,"MaleConnector","Motherboard-side male connector",root); ribbons=group(d,"ThreeFlatRibbons","Three independent flat ribbon groups",root); hw=group(d,"Hardware","strain relief and mounting ears",root)
    add(d,c1,"Riser_FemaleHousing","Female PCIe socket housing",rounded_box(0,0,0,18,14,6,1),"black")
    add(d,c2,"Riser_MaleHousing","Male PCIe edge connector housing",rounded_box(0,186,0,18,14,6,1),"black")
    for g,y in ((c1,0),(c2,186)): add(d,g,"Riser_Pins_"+str(y),"PCIe contacts",Part.makeCompound([box(2+i*.7,y+.5,6 if y==0 else -.4,.35,12,.4) for i in range(24)]),"brass")
    for i,x in enumerate((4.2,8.7,13.2),1): add(d,ribbons,f"Ribbon{i}",f"Flat ribbon group {i}",box(x,12,1.2,3.1,160,0.65),"black","Three separate ribbon groups")
    add(d,hw,"Riser_StrainReliefA","Female strain relief",rounded_box(1,10,0,16,4,7,1),"graphite")
    add(d,hw,"Riser_StrainReliefB","Male strain relief",rounded_box(1,182,0,16,4,7,1),"graphite")
    add(d,hw,"Riser_MountEars","Mounting ears 108 mm pitch",Part.makeCompound([cyl(2,3,0,2,2),cyl(16,3,0,2,2),cyl(2,195,0,2,2),cyl(16,195,0,2,2)]),"silver")
    meta(d,"PCIe riser rebuilt","Project source record: references/riser/DETAILED_SPEC.md and product-image evidence. Recorded values: dual-reverse PCIe 4.0, 108 mm connector mounting pitch and 200 mm cable path.","No manufacturer dimensioned engineering drawing was present in the source archive. Connector shell dimensions, pin pitch, ribbon width, strain relief and bend radius are photo-derived and marked for review.","200 mm path, 108 mm mounting pitch")
    d.recompute(); report=valid_report(d,ROOT/"references/rebuild/riser_validation.json","204 x 200 x 7 mm"); d.saveAs(str(OUT/"ITX200_RISER_REBUILT.FCStd")); save_preview(d,PRE/"riser_rebuilt.png"); return d,report

gpu,gr=build_gpu(); psu,pr=build_psu(); riser,rr=build_riser()
print(json.dumps({"gpu":gr,"psu":pr,"riser":rr},ensure_ascii=False))
