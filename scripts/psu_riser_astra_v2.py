# -*- coding: utf-8 -*-
"""Build standalone FLEX PSU and GIGA-MEGA PCIe riser Astra v2 models.

Run in FreeCAD's Python console with exec(open(path, encoding='utf-8').read()).
All dimensions are in millimetres. ``RISER_L_MODEL_MM`` is an editable starting
estimate because the controlling product image labels L but gives no value.
"""
from pathlib import Path
import json
import math
import FreeCAD as App
import Part
from FreeCAD import Vector as V

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "cad/components/rebuilt"
PRE = ROOT / "previews/rebuild"
OEM_PRE = ROOT / "previews/psu/oem_fan_c14_v3"
OEM_PRE.mkdir(parents=True, exist_ok=True)
REF = ROOT / "references/rebuild"
for p in (OUT, PRE, REF):
    p.mkdir(parents=True, exist_ok=True)

# Explicit editable model input. It is not a confirmed product dimension.
RISER_L_MODEL_MM = 200.0

C = {
    "black": (0.045, 0.052, 0.062), "graphite": (0.13, 0.15, 0.18),
    "dark": (0.025, 0.03, 0.038), "steel": (0.48, 0.5, 0.53),
    "silver": (0.7, 0.71, 0.7), "green": (0.04, 0.22, 0.11),
    "copper": (0.65, 0.32, 0.12), "brass": (0.72, 0.48, 0.12),
    "white": (0.84, 0.85, 0.82), "red": (0.76, 0.08, 0.05),
    "yellow": (0.88, 0.64, 0.1), "blue": (0.08, 0.22, 0.72),
}

def box(x, y, z, dx, dy, dz):
    return Part.makeBox(dx, dy, dz, V(x, y, z))

def cyl(x, y, z, r, h, axis=V(0, 0, 1)):
    return Part.makeCylinder(r, h, V(x, y, z), axis)

def group(doc, name, label, parent=None):
    obj = doc.addObject("App::DocumentObjectGroup", name)
    obj.Label = label
    if parent:
        parent.addObject(obj)
    return obj

def feature(doc, parent, name, label, shape, color, basis=""):
    obj = doc.addObject("Part::Feature", name)
    obj.Label, obj.Shape = label, shape
    obj.ViewObject.ShapeColor = C[color]
    obj.ViewObject.LineColor = (0.08, 0.08, 0.08)
    if basis:
        obj.addProperty("App::PropertyString", "ModelBasis", "Reference")
        obj.ModelBasis = basis
    parent.addObject(obj)
    return obj

def notes(doc, label, sources, assumptions):
    o = doc.addObject("App::FeaturePython", "ModelNotes")
    o.Label = "READ ME | " + label
    o.addProperty("App::PropertyString", "Sources", "Reference")
    o.addProperty("App::PropertyString", "Assumptions", "Reference")
    o.Sources, o.Assumptions = sources, assumptions
    return o

def report(doc, path, nominal):
    objs = [o for o in doc.Objects if o.TypeId == "Part::Feature" and not o.Shape.isNull()]
    invalid = [o.Name for o in objs if not o.Shape.isValid() or o.Shape.Volume <= 0]
    bb = Part.makeCompound([o.Shape for o in objs]).BoundBox
    d = {"document": doc.Name, "features": len(objs), "invalid": invalid,
         "bounds_mm": [bb.XMin, bb.YMin, bb.ZMin, bb.XMax, bb.YMax, bb.ZMax],
         "nominal": nominal}
    path.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")
    return d

def close_doc(name):
    try:
        App.closeDocument(name)
    except Exception:
        pass

def save_views(doc, prefix):
    import FreeCADGui as Gui
    Gui.activeDocument().activeView().viewAxonometric()
    Gui.activeDocument().activeView().fitAll()
    Gui.activeDocument().activeView().saveImage(str(PRE / (prefix + "_iso.png")), 1300, 950, "Current")
    for view, suffix in (("Front", "front"), ("Top", "top"), ("Right", "side")):
        getattr(Gui.activeDocument().activeView(), "view" + view)()
        Gui.activeDocument().activeView().fitAll()
        Gui.activeDocument().activeView().saveImage(str(PRE / (prefix + "_" + suffix + ".png")), 1300, 950, "Current")
    Gui.activeDocument().activeView().viewAxonometric()
    Gui.activeDocument().activeView().fitAll()

def save_closeup(doc, names, filename):
    import FreeCADGui as Gui
    visible={o.Name:o.Visibility for o in doc.Objects}
    keep=set(names)
    for o in doc.Objects:
        if hasattr(o,"Shape"):
            o.Visibility=o.Name in keep
    Gui.activeDocument().activeView().fitAll()
    Gui.activeDocument().activeView().saveImage(str(PRE / filename), 1300, 950, "Current")
    for o in doc.Objects:
        if o.Name in visible:
            o.Visibility=visible[o.Name]
    Gui.activeDocument().activeView().viewAxonometric()
    Gui.activeDocument().activeView().fitAll()

def build_psu():
    name = "ITX200_PSU_ASTRA_V2"
    close_doc(name)
    d = App.newDocument(name)
    root = group(d, "PSU_Assembly", "FLEX-ATX 500 W | Astra v2")
    shell = group(d, "Housing", "外壳、风扇、输入接口与通风", root)
    inside = group(d, "Internals", "可见 PCB、磁件与散热件", root)
    output = group(d, "OutputConnectors", "ATX / EPS / PCIe 输出接口", root)
    W, D, H, t = 81.5, 150.0, 40.5, 1.2
    # Shell is represented as individually editable folded sheet panels.
    panels = [box(0,0,0,W,D,t), box(0,0,H-t,W,D,t), box(0,0,0,t,D,H),
              box(W-t,0,0,t,D,H), box(0,0,0,W,t,H), box(0,D-t,0,W,t,H)]
    top = panels[1]
    slots = [box(8+i*5.5,78,H-1.5,3,13,2) for i in range(12)]
    panels[1] = top.cut(Part.makeCompound(slots))
    for cx in (24.0, 58.0):
        panels[4] = panels[4].cut(cyl(cx, -.4, 20.0, 6.0, 2.0, V(0,1,0)))
    fanx, fanz = 23.5, 20.5
    # 40 mm class rear aperture matches the photographed OEM-style fan envelope.
    panels[5] = panels[5].cut(box(fanx-20,D-t-.4,fanz-20,40,2,40))
    fan_holes = Part.makeCompound([cyl(fanx+dx,D-t-.5,fanz+dz,2.15,2,V(0,1,0))
                                   for dx,dz in ((-16,-16),(16,-16),(-16,16),(16,16))])
    panels[5] = panels[5].cut(fan_holes)
    panels[5] = panels[5].cut(box(45.4,D-t-.4,4.5,27,2,31.5))
    feature(d,shell,"PSU_ShellPanels","FLEX 钢壳底板与侧壁 | 150 × 81.5 × 40.5",Part.makeCompound([panels[i] for i in (0,2,3,4,5)]),"black","项目尺寸表及装配包络，外观参考 FLEX-ATX 500 W 商品照片")
    lid=feature(d,shell,"PSU_TopCover","Removable top cover with vent slots",panels[1],"black","Top panel is removable for internal inspection")
    # Photo-estimated OEM 40 mm fan, with harness and loose accessories omitted.
    fan_y = D-11
    fan_frame = box(fanx-20,fan_y,fanz-20,40,10,40)
    fan_frame = fan_frame.cut(cyl(fanx,fan_y-.1,fanz,17.2,10.3,V(0,1,0)))
    fan_frame = fan_frame.cut(Part.makeCompound([cyl(fanx+dx,fan_y-.1,fanz+dz,2.15,10.3,V(0,1,0))
                                                  for dx,dz in ((-16,-16),(16,-16),(-16,16),(16,16))]))
    feature(d,shell,"PSU_FanFrame","FLEX-ATX OEM fan frame | 40 × 40 × 10",fan_frame,"black",
            "Photo-estimated 40 mm class OEM frame. SKU is not established. 32 × 32 mm mounting pitch and Ø4.3 mm holes are retained as the current mechanical fit assumption.")
    intake_ring = cyl(fanx,D-1.2,fanz,17.2,.7,V(0,1,0)).cut(cyl(fanx,D-1.3,fanz,16.2,.9,V(0,1,0)))
    feature(d,shell,"PSU_FanInletRing","OEM fan inlet lip",intake_ring,"graphite","Photo-estimated molded inlet edge")
    fanparts=[]
    for i in range(7):
        a=2*math.pi*i/7
        pts=[]
        for radius,angle in ((5.0,a-.20),(8.0,a-.14),(12.0,a-.06),(15.6,a+.12),
                             (16.1,a+.25),(14.4,a+.31),(10.4,a+.18),(7.0,a+.04),(5.0,a+.02)):
            pts.append(V(fanx+radius*math.cos(angle),D-4.0,fanz+radius*math.sin(angle)))
        face=Part.Face(Part.makePolygon(pts+[pts[0]]))
        fanparts.append(face.extrude(V(0,1.0,0)))
    feature(d,shell,"PSU_FanBlades","OEM curved seven-blade impeller | photo-estimated",Part.makeCompound(fanparts),"graphite",
            "Seven swept blades are a photo-based estimate. Exact OEM SKU and internal fan detail are not established.")
    feature(d,shell,"PSU_FanHub","OEM rotor hub | photo-estimated",cyl(fanx,D-4.2,fanz,5.1,1.4,V(0,1,0)),"black","Photo-estimated hub diameter and depth")
    pads=[]
    for dx,dz in ((-16,-16),(16,-16),(-16,16),(16,16)):
        pad=box(fanx+dx-4,D-11,fanz+dz-4,8,1,8)
        pad=pad.cut(cyl(fanx+dx,D-11.1,fanz+dz,2.15,1.2,V(0,1,0)))
        pads.append(pad)
    pads=Part.makeCompound(pads)
    feature(d,shell,"PSU_FanPads","OEM fan corner pads | photo-estimated",pads,"black",
            "Dark corner pads are photo-estimated; frame envelope is 40 × 40 × 10 mm")
    # Fan guard rings, four fasteners, visible through a real rear aperture.
    guards=[]
    for ro,ri in ((18.4,17.55),(14.8,14.0)):
        guards.append(cyl(fanx,D+.1,fanz,ro,.65,V(0,1,0)).cut(cyl(fanx,D-.1,fanz,ri,1,V(0,1,0))))
    guards += [cyl(fanx+dx,D+.05,fanz+dz,1.15,.9,V(0,1,0)) for dx,dz in ((-16,-16),(16,-16),(-16,16),(16,16))]
    feature(d,shell,"PSU_FanGuard","Rear fan wire guard",Part.makeCompound(guards),"silver")
    c14_path=OUT/"IEC_C14_DUAL_NO_WIRE_ASTRA.FCStd"
    try:
        c14_doc=App.getDocument("IEC_C14_DUAL_NO_WIRE_ASTRA")
        opened_c14=False
    except Exception:
        c14_doc=App.openDocument(str(c14_path))
        opened_c14=True
    c14_names=("MountingFlange","RearHousing","SocketBezel","ContactApertures","InletPins",
               "FuseDrawer","FuseMarkings","Blade1","Blade2","Blade3",
               "TerminalBase1","TerminalBase2","TerminalBase3")
    for source_name in c14_names:
        source_obj=c14_doc.getObject(source_name)
        shape=source_obj.Shape.copy()
        shape.rotate(V(0,0,0),V(1,0,0),180)
        shape.translate(V(36.8,D+2.6,36.75))
        target=d.addObject("Part::Feature","PSU_C14_"+source_name)
        target.Label="Installed C14 | "+source_obj.Label
        target.Shape=shape
        target.ViewObject.ShapeColor=source_obj.ViewObject.ShapeColor
        target.ViewObject.LineColor=(0.08,0.08,0.08)
        shell.addObject(target)
        target.addProperty("App::PropertyString","ModelBasis","Reference")
        target.ModelBasis="Mounted reference-02 C14 model; no leads; front face at PSU rear panel"
    if opened_c14:
        App.closeDocument(c14_doc.Name)
    # Mounting bosses are kept separate and readable.
    bosses=[cyl(x,y,z,3,2,V(0,1,0)) for x,y,z in ((7,D-2,5),(74.5,D-2,5),(7,D-2,35.5))]
    feature(d,shell,"PSU_MountBosses","Three M3 mounting bosses",Part.makeCompound(bosses),"steel","Diameter 6 mm per project dimension table; centers estimated from rear-panel reference")
    collars=Part.makeCompound([cyl(cx,-1.1,20,6,1.2,V(0,1,0)).cut(cyl(cx,-1.2,20,4.8,1.4,V(0,1,0))) for cx in (24.0,58.0)])
    feature(d,shell,"PSU_OutputGlands","Two output strain relief collars",collars,"graphite","12 mm nominal collar diameter from project dimension table")
    # Representative visible internal assembly, intentionally labelled estimates.
    feature(d,inside,"PSU_PCB","Internal PCB",box(4,13,2.5,73.5,119,1.6),"green","Approximate internal layout, photo-derived; shell fit envelope is authoritative")
    feature(d,inside,"PSU_Heatsinks","Primary and secondary heatsink fins",Part.makeCompound([box(8+i*2.3,30,4.2,1.3,45,19) for i in range(8)]+[box(61+i*2.0,83,4.2,1.2,33,16) for i in range(6)]),"steel","Photo-estimated position and fin pitch")
    feature(d,inside,"PSU_Magnetics","Transformer and choke blocks",Part.makeCompound([box(31,39,4.1,25,27,23),box(10,85,4.1,18,17,18),box(53,63,4.1,12,13,14)]),"copper","Simplified visible magnetic components; photo-based dimensions")
    feature(d,inside,"PSU_Capacitors","Electrolytic capacitors",Part.makeCompound([cyl(x,y,4,4.3,h) for x,y,h in ((12,38,20),(22,38,17),(68,40,18),(70,111,13))]),"dark","Photo-estimated component locations")
    # Board-side connector sockets use the recognizable 12x2 / 4x2 contact grids.
    socket_specs=[("ATX24",5.0,6.5,33.5,9.5,11.0,12,"red"),
                  ("EPS8",42.0,6.5,12.8,9.5,9.2,4,"yellow"),
                  ("PCIe8",58.0,6.5,12.8,9.5,9.2,4,"yellow")]
    for label,x,y,nx,ny,nz,cols,color in socket_specs:
        pitch=2.54
        gridw=(cols-1)*pitch+1.4
        gridz=2.54+1.4
        gx=x+(nx-gridw)/2
        gz=5+(nz-gridz)/2
        housing=box(x,y,5,nx,ny,nz).cut(box(x+1,y-.05,6,nx-2,ny-ny*.46,nz-2))
        feature(d,output,"PSU_"+label+"_Socket",label+" PCB-side socket shell",housing,color,"Socket shell layout follows standard 2-row form; exact keying and manufacturer shell remain unverified")
        contacts=[]
        for row in range(2):
            for col in range(cols):
                px=gx+col*pitch
                pz=gz+row*2.54
                contacts.append(box(px,y+ny-2.1,pz,.9,1.8,1.2))
        feature(d,output,"PSU_"+label+"_Contacts",label+" PCB-side contacts | 2 × %d"%cols,Part.makeCompound(contacts),"brass","2.54 mm pitch visual contact grid; no pinout assignment")

    notes(d,"FLEX PSU Astra v2",
          "Project: references/psu/flex_atx_key_dimensions.csv and USER_IMAGE_EVIDENCE.md. OEM fan appearance: supplied FLEX-500W user photos in references/psu/USER_IMAGE_EVIDENCE.md. Public comparison sources: FSP FlexGURU500W, SilverStone FX500, Enhance ENP-7660B. IEC inlet proportions: Schurter 6100.3200.",
          "Project shell envelope: 150 × 81.5 × 40.5 mm. Fan is represented as a photo-estimated black OEM 40 mm class unit, with a 40 × 40 × 10 mm frame, 32 × 32 mm mounting pitch, Ø4.3 mm mounting holes and seven curved blades. Exact PSU SKU and internal fan details are not established. Fan wires and loose accessories are omitted. Interior PCB/component positions, boss centers, C14 terminal positions and connector keying are estimates. Connector grids use representative 2.54 mm pitch with 2 × 12 ATX24 and 2 × 4 EPS8/PCIe8 contacts. PSU DC leads and internal harnesses are omitted. Mechanical review only, with no verified pinout claim.")
    d.recompute()
    path=OUT/"ITX200_PSU_ASTRA_V2.FCStd"
    d.saveAs(str(path))
    r=report(d,REF/"psu_astra_v2_validation.json","81.5 × 150 × 40.5 mm")
    shellbox=Part.makeCompound([d.getObject("PSU_ShellPanels").Shape,d.getObject("PSU_TopCover").Shape]).BoundBox
    contact_counts={label:len(d.getObject("PSU_"+label+"_Contacts").Shape.Solids) for label in ("ATX24","EPS8","PCIe8")}
    contact_fit={}
    for label in ("ATX24","EPS8","PCIe8"):
        sb=d.getObject("PSU_"+label+"_Socket").Shape.BoundBox
        cb=d.getObject("PSU_"+label+"_Contacts").Shape.BoundBox
        contact_fit[label]=(sb.XMin<=cb.XMin and sb.XMax>=cb.XMax and sb.YMin<=cb.YMin and sb.YMax>=cb.YMax and sb.ZMin<=cb.ZMin and sb.ZMax>=cb.ZMax)
    r.update({"shell_bounds_mm":[shellbox.XLength,shellbox.YLength,shellbox.ZLength],"wire_harnesses_present":False,"contact_counts":contact_counts,"contacts_within_housings":contact_fit})
    fan_shape=d.getObject("PSU_FanFrame").Shape
    r.update({"fan_model":"OEM FLEX-ATX fan appearance, photo-estimated; exact SKU unestablished",
              "fan_frame_size_mm":[fan_shape.BoundBox.XLength,fan_shape.BoundBox.YLength,fan_shape.BoundBox.ZLength],
              "fan_hole_pitch_mm":[32.0,32.0],"fan_hole_diameter_mm":4.3,
              "fan_blade_count":len(d.getObject("PSU_FanBlades").Shape.Solids),
              "fan_cable_present":False,"c14_installed":True,"c14_flange_offset_xyz_mm":[36.8,152.6,36.75],"fan_frame_material":"photo-estimated black OEM frame",
              "fan_impeller_color":"dark graphite", "fan_pads_color":"black"})
    (REF/"psu_astra_v2_validation.json").write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding="utf-8")
    save_views(d,"psu_astra_v2")
    lid.Visibility=False
    import FreeCADGui as Gui
    Gui.activeDocument().activeView().viewAxonometric(); Gui.activeDocument().activeView().fitAll()
    Gui.activeDocument().activeView().saveImage(str(PRE/"psu_astra_v2_internals.png"),1300,950,"Current")
    lid.Visibility=True
    Gui.activeDocument().activeView().viewRear(); Gui.activeDocument().activeView().fitAll()
    Gui.activeDocument().activeView().saveImage(str(PRE/"psu_astra_v2_rear.png"),1300,950,"Current")
    Gui.activeDocument().activeView().viewAxonometric(); Gui.activeDocument().activeView().fitAll()
    d.save()
    save_closeup(d,["PSU_C14_MountingFlange","PSU_C14_SocketBezel","PSU_C14_ContactApertures","PSU_C14_InletPins","PSU_C14_FuseDrawer","PSU_C14_FuseMarkings","PSU_C14_RearHousing","PSU_ShellPanels"],"psu_astra_v2_c14_closeup.png")
    save_closeup(d,["PSU_C14_MountingFlange","PSU_C14_SocketBezel","PSU_C14_ContactApertures","PSU_C14_InletPins","PSU_C14_FuseDrawer","PSU_C14_FuseMarkings","PSU_C14_RearHousing","PSU_ShellPanels"],"psu_c14_installed_context.png")
    save_closeup(d,["PSU_ATX24_Socket","PSU_ATX24_Contacts","PSU_EPS8_Socket","PSU_EPS8_Contacts","PSU_PCIe8_Socket","PSU_PCIe8_Contacts"],"psu_astra_v2_outputs_closeup.png")
    save_closeup(d,["PSU_FanFrame","PSU_FanInletRing","PSU_FanBlades","PSU_FanHub","PSU_FanPads","PSU_FanGuard"],"psu_astra_v2_fan_closeup.png")
    fan_keep={"PSU_FanFrame","PSU_FanInletRing","PSU_FanBlades","PSU_FanHub","PSU_FanPads","PSU_FanGuard"}
    visible={o.Name:o.Visibility for o in d.Objects}
    for o in d.Objects:
        if hasattr(o,"Shape"):
            o.Visibility=o.Name in fan_keep
    view=Gui.activeDocument().activeView()
    view.viewRear(); view.fitAll(); view.saveImage(str(OEM_PRE/"psu_fan_rear_closeup.png"),1600,1100,"Current")
    view.viewRight(); view.fitAll(); view.saveImage(str(OEM_PRE/"psu_fan_side_closeup.png"),1600,1100,"Current")
    for o in d.Objects:
        if o.Name in visible: o.Visibility=visible[o.Name]
    view.viewAxonometric(); view.fitAll()
    noctua_pre=ROOT/"previews/fans/noctua/psu"
    noctua_pre.mkdir(parents=True,exist_ok=True)
    fan_names={"PSU_FanFrame","PSU_FanInletRing","PSU_FanBlades","PSU_FanHub","PSU_FanPads"}
    visible={o.Name:o.Visibility for o in d.Objects}
    for o in d.Objects:
        if hasattr(o,"Shape"):
            o.Visibility=o.Name in fan_names
    view=Gui.activeDocument().activeView()
    for method,suffix in (("viewRear","front"),("viewFront","rear"),("viewAxonometric","isometric")):
        getattr(view,method)(); view.fitAll()
        view.saveImage(str(noctua_pre/("nf_a4x10_"+suffix+".png")),1600,1100,"Current")
    for o in d.Objects:
        if o.Name in visible:
            o.Visibility=visible[o.Name]
    context_names={"PSU_ShellPanels","PSU_FanFrame","PSU_FanInletRing","PSU_FanBlades","PSU_FanHub","PSU_FanPads","PSU_FanGuard"}
    context_names.update(o.Name for o in d.Objects if o.Name.startswith("PSU_C14_"))
    for o in d.Objects:
        if hasattr(o,"Shape"):
            o.Visibility=o.Name in context_names
    view.viewRear(); view.fitAll(); Gui.updateGui()
    view.saveImage(str(OEM_PRE/"psu_c14_installed_context.png"),1800,1200,"Current")
    for o in d.Objects:
        if o.Name in visible:
            o.Visibility=visible[o.Name]
    view.viewAxonometric(); view.fitAll(); d.save()
    return d,r

def build_riser():
    name="ITX200_RISER_ASTRA_V2"
    close_doc(name)
    d=App.newDocument(name)
    root=group(d,"RiserAssembly","GIGA-MEGA PCIe 4.0 dual reverse | Astra v2")
    top=group(d,"MaleEdgeCard","显卡端反向 PCIe 公头边缘卡",root)
    bottom=group(d,"FemaleSlot","主板端 PCIe x16 母座与安装耳",root)
    ribbons=group(d,"RibbonGroups","三束独立扁平排线 | 一窄两宽",root)
    L=RISER_L_MODEL_MM
    # Local datum: x across connectors, y along cable span, z connector depth.
    # Female slot center line is y=0, male card center line is y=L.
    slot_w=132.0
    # Female x16 socket housing and top/latch edge with a visible contact aperture.
    housing=box(-66,-8,0,132,15,10).cut(box(-54,-8.2,3,108,15.4,4))
    feature(d,bottom,"Riser_FemaleHousing","PCIe x16 female slot body",housing,"black","Photo-based housing profile, 108 mm mounting hole centers are explicitly dimensioned")
    feature(d,bottom,"Riser_FemaleLatch","Slot latch and end blocks",Part.makeCompound([box(-58,-7,10,10,12,3),box(48,-7,10,10,12,3),box(-66,-7,8,8,13,5),box(58,-7,8,8,13,5)]),"graphite")
    # Contact pins inside the open slot, 82 representative contacts per side.
    contacts=[]
    for i in range(82):
        x=-52+i*(104/81)
        contacts += [box(x,-6.2,3.1,.42,11.5,.65),box(x,-6.2,6.25,.42,11.5,.65)]
    feature(d,bottom,"Riser_FemaleContacts","PCIe x16 dual-side contact springs",Part.makeCompound(contacts),"brass","Contact pattern is visual detail; count and pitch are estimates from x16 form factor")
    # Two ears with the exact 108 mm center spacing and traversing holes.
    ears=[]
    for x in (-54,54):
        ear=box(x-10,-5,0,20,8,4).cut(cyl(x,-5.2,2,2.1,8,V(0,1,0)))
        ears.append(ear)
    feature(d,bottom,"Riser_MountEars","Mounting ears | hole centers 108 mm",Part.makeCompound(ears),"steel","Exact 108 mm centers taken from product image label 10.8 cm")
    # Reversed male edge PCB and gold contact fingers. Top at y=L.
    pcb=box(-59,L-8,0,118,8,1.6)
    feature(d,top,"Riser_MalePCB","Reversed x16 edge card PCB",pcb,"green","Reversed orientation and x16 edge card appearance from controlling product image")
    fingers=[]
    for i in range(82):
        x=-51.5+i*(103/81)
        fingers += [box(x,L-7.6,1.62,.65,5.7,.08),box(x,L-7.6,1.74,.65,5.7,.08)]
    feature(d,top,"Riser_MaleContacts","Gold plated edge fingers | both faces",Part.makeCompound(fingers),"brass","Visual x16 contact pattern; pitch is representative")
    feature(d,top,"Riser_MaleEndComponents","Small card edge components",Part.makeCompound([box(-56,L-7,1.6,3,4,1.2),box(53,L-7,1.6,3,4,1.2)]),"dark","Photo-derived small components")
    # Ribbon shapes individually selectable. Bands are aligned along y and
    # have rounded edge representations plus fine raised conductor ribs.
    for idx,(center,width) in enumerate(((-39,8.5),(0,31),(39,31)),1):
        body=box(center-width/2,6,2.0,width,max(1,L-12),1.15)
        ribs=[]
        pitch=1.3 if width < 10 else 1.35
        count=max(4,int(width/pitch))
        for j in range(count):
            x=center-width/2+.55+j*((width-1.1)/max(1,count-1))
            ribs.append(box(x,6,3.16,.24,max(1,L-12),.18))
        feature(d,ribbons,"Riser_Ribbon%d"%idx,"Flat ribbon group %d | %s"%(idx,"narrow" if idx==1 else "wide"),Part.makeCompound([body]+ribs),"graphite","Separate flat cable group; width visually estimated from product image")
    # Separate connector termination clamp blocks and two datum markers.
    feature(d,ribbons,"Riser_FemaleStrainRelief","Female-end ribbon clamp",box(-62,7,2,124,5,3),"black","Approximate strain relief")
    feature(d,ribbons,"Riser_MaleStrainRelief","Male-end ribbon clamp",box(-62,L-12,2,124,5,3),"black","Approximate strain relief")
    notes(d,"GIGA-MEGA PCIe 4.0 dual reverse riser",
          "Controlling reference: references/riser/giga-mega-pcie4-double-reverse/user-reference.jpg. Supporting project record: references/riser/USER_IMAGE_EVIDENCE.md and DETAILED_SPEC.md. Product image explicitly marks 10.8 cm hole spacing and labels longitudinal dimension L without a value.",
          "Hole centers are exactly 108 mm. L is not specified in the image. The editable script parameter RISER_L_MODEL_MM currently starts at 200 mm solely as a clearly marked model estimate and is not asserted as the purchased cable length. Housing dimensions, contact pitch/count, ribbon widths, latch, materials and clamp forms are visually estimated. Local datum uses x across slot, y between connector centerlines and z through connector thickness.")
    # Store key parameters in native document properties for review.
    param=d.addObject("App::FeaturePython","RiserParameters")
    param.Label="Editable model parameters and placement convention"
    param.addProperty("App::PropertyLength","LModelEstimate","Parameters")
    param.addProperty("App::PropertyLength","MountHolePitch","Parameters")
    param.addProperty("App::PropertyString","PlacementConvention","Parameters")
    param.LModelEstimate=L; param.MountHolePitch=108
    param.PlacementConvention="Local origin: female slot centerline at y=0, male edge-card centerline at y=L, x across connector width, z through thickness. Place by mating female slot datum to motherboard-side endpoint and male edge-card datum to GPU-side endpoint. LModelEstimate is adjustable and unconfirmed."
    d.recompute()
    path=OUT/"ITX200_RISER_ASTRA_V2.FCStd"
    d.saveAs(str(path))
    r=report(d,REF/"riser_astra_v2_validation.json","108 mm mount hole centers; L model estimate %.1f mm (unconfirmed)"%L)
    save_views(d,"riser_astra_v2")
    save_closeup(d,["Riser_FemaleHousing","Riser_FemaleLatch","Riser_FemaleContacts","Riser_MountEars"],"riser_astra_v2_female_closeup.png")
    save_closeup(d,["Riser_MalePCB","Riser_MaleContacts","Riser_MaleEndComponents"],"riser_astra_v2_male_closeup.png")
    return d,r

psu,psu_report=build_psu()
print(json.dumps({"psu":psu_report},ensure_ascii=False,indent=2))



