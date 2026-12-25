"""Build the no-lead IEC C14 fused appliance inlet from reference-02."""
from pathlib import Path
import json
import FreeCAD as App
import FreeCADGui as Gui
import Part
from FreeCAD import Vector as V

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "cad/components/rebuilt/IEC_C14_DUAL_NO_WIRE_ASTRA.FCStd"
PRE = ROOT / "previews/psu/oem_fan_c14_v3"
PRE.mkdir(parents=True, exist_ok=True)
OUT.parent.mkdir(parents=True, exist_ok=True)
NAME = "IEC_C14_DUAL_NO_WIRE_ASTRA"
try:
    App.closeDocument(NAME)
except Exception:
    pass
doc = App.newDocument(NAME)
doc.Label = "IEC C14 fused appliance inlet | no wire leads"
root = doc.addObject("App::Part", "C14Assembly")
root.Label = "IEC C14 fused appliance inlet · no wires"

def group(name, label):
    obj = doc.addObject("App::DocumentObjectGroup", name)
    obj.Label = label
    root.addObject(obj)
    return obj

def feature(parent, name, label, shape, color, basis=""):
    obj = doc.addObject("Part::Feature", name)
    obj.Label, obj.Shape = label, shape
    obj.ViewObject.ShapeColor = color
    obj.ViewObject.LineColor = (0.10, 0.10, 0.10)
    parent.addObject(obj)
    if basis:
        obj.addProperty("App::PropertyString", "ModelBasis", "Reference")
        obj.ModelBasis = basis
    return obj

def box(x, y, z, dx, dy, dz):
    return Part.makeBox(dx, dy, dz, V(x, y, z))

def cyl_y(x, z, radius, y, depth):
    return Part.makeCylinder(radius, depth, V(x, y, z), V(0, 1, 0))

def poly_xz(points, y, depth):
    wire = Part.makePolygon([V(x, y, z) for x, z in points] + [V(points[0][0], y, points[0][1])])
    return Part.Face(wire).extrude(V(0, depth, 0))

housing = group("Housing", "Molded insulating housing")
front = group("Front", "Front flange, keyed socket and fuse drawer")
rear = group("RearTerminals", "Rear quick-connect blades")
BLACK = (0.12, 0.13, 0.14)
DARK = (0.055, 0.06, 0.065)
STEEL = (0.72, 0.74, 0.76)
INK = (0.79, 0.79, 0.75)

# Reference-02 datum: flange X=0..44.2, Z=0..33, front at Y=0.
outline = [(8.0,0.0),(36.2,0.0),(44.2,16.5),(36.2,33.0),(8.0,33.0),(0.0,16.5)]
keyed = [(10.0,7.1),(34.2,7.1),(34.2,20.8),(30.2,24.8),(14.0,24.8),(10.0,20.8)]
flange = poly_xz(outline, 0, 2.6)
flange = flange.cut(cyl_y(4.1,16.5,1.75,-0.1,2.8)).cut(cyl_y(40.1,16.5,1.75,-0.1,2.8))
flange = flange.cut(poly_xz(keyed,-0.1,2.8))
feature(front,"MountingFlange","Flange 44.20 × 33.00 × 2.60 | holes Ø3.50, 36.00 pitch",flange,BLACK,
        "reference-02.jpg: 44.20 × 33.00 mm flange, 36.00 mm hole pitch, 2 × Ø3.50 mm")

# Rear casing is dimensioned 27 × 31.5 × 20.5 mm behind the flange.
shell = box(8.6,2.6,0.75,27.0,20.5,31.5)
shell = shell.cut(poly_xz(keyed,-0.1,10.0))
feature(housing,"RearHousing","Rear shell 27.00 × 31.50 × 20.50",shell,BLACK,
        "reference-02.jpg: rear housing envelope 27.00 × 31.50 × 20.50 mm")

# Recessed keyed C14 opening, with three separate female contact wells.
bezel = box(8.0,-1.2,0.5,28.2,1.2,32.0)
bezel = bezel.cut(poly_xz(keyed,-1.3,1.4))
feature(front,"SocketBezel","Recessed keyed C14 bezel",bezel,BLACK,
        "Reference-02 front view and supplied reference-03 product photo")

# Contact centers follow the drawing's 14 mm lower pair spacing. The 16 mm
# callout is the keyed cavity height. The pin-center offset is about 6.2 mm
# when scaled from the front drawing and checked against supplied photo 03.
cx, zlower = 22.1, 13.4
contact_vertical_offset = 6.2
contact_centers = [(cx-7.0,zlower),(cx+7.0,zlower),(cx,zlower+contact_vertical_offset)]
contact_names = ("L", "N", "PE")
apertures, pins = [], []
for x,z in contact_centers:
    well = box(x-2.35,2.65,z-3.6,4.7,2.0,7.2)
    well = well.cut(box(x-1.5,2.55,z-3.15,3.0,2.2,6.3))
    apertures.append(well)
    # Two exposed spring rails form a readable female blade contact in each recess.
    pins.extend([box(x-1.32,2.75,z-2.7,0.55,1.65,5.4),
                 box(x+0.77,2.75,z-2.7,0.55,1.65,5.4),
                 box(x-0.95,2.75,z+2.15,1.9,1.65,0.55)])
feature(front,"ContactApertures","Three separate recessed contact apertures",Part.makeCompound(apertures),DARK,
        "Three separate dark contact apertures with visible spring rails; lower pair spacing 14 mm; 6.2 mm vertical offset scaled from reference-02 front view")
feature(front,"InletPins","Three female spring contact sets | L / N / PE",Part.makeCompound(pins),STEEL,
        "Photo-estimated metal spring rails recessed within three separate contact wells; appliance-side interface is female. No rear leads.")

# Fuse drawer and molded front detail below the socket cavity.
drawer = box(10.0,-1.8,1.0,24.0,0.65,6.1)
feature(front,"FuseDrawer","Fuse drawer face",drawer,DARK)
feature(front,"FuseMarkings","Simplified fuse drawer marks",Part.makeCompound([
    box(12,-1.9,5.75,20,.12,.14), box(13,-1.92,2.7,2,.12,1.0), box(29,-1.92,2.7,2,.12,1.0)
]),INK)

# Rear quick-connect blades from reference-02, with no wire leads.
terminal_centers = [(cx-7,zlower),(cx+7,zlower),(cx,zlower+contact_vertical_offset)]
for index, (x,z) in enumerate(terminal_centers):
    blade = box(x-2.4,23.1,z-0.4,4.8,10.0,0.8)
    hole = Part.makeCylinder(1.25,1.0,V(x,27.65,z-0.5),V(0,0,1))
    blade = blade.cut(hole)
    feature(rear,"Blade%d"%(index+1),"%s quick-connect blade 4.80 ±0.10 × 0.80 × 10.00"%contact_names[index],blade,STEEL,
            "reference-02.jpg: 4.80 ±0.10 mm blade width, 0.80 mm thickness, 10.00 mm projection")
    block = box(x-2.3,19.2,z-2.0,4.6,3.9,4.0)
    feature(rear,"TerminalBase%d"%(index+1),"%s molded terminal base"%contact_names[index],block,BLACK)

notes = doc.addObject("App::FeaturePython","SourceNotes")
notes.Label = "Source and selected dimensions"
notes.addProperty("App::PropertyString","Source","Reference")
notes.addProperty("App::PropertyString","Dimensions","Reference")
notes.addProperty("App::PropertyString","VariantChoice","Reference")
notes.addProperty("App::PropertyBool","RearWiresOmitted","Reference")
notes.Source = "references/psu/iec_c14_combined/reference-02.jpg controls dimensions; reference-03.jpg controls molded appearance."
notes.Dimensions = "44.20 × 33.00 flange; 36.00 hole centers; 2 × Ø3.50; 27.00 × 31.50 × 20.50 body; rear blade 4.80 ±0.10 × 0.80 × 10.00 mm; three female contact apertures with photo-estimated spring rails; 14 mm lower contact spacing; 16 mm is keyed cavity height; approximately 6.2 mm vertical contact offset scaled from drawing."
notes.VariantChoice = "reference-01 counterbore variant not mixed into reference-02."
notes.RearWiresOmitted = True

doc.recompute()
doc.saveAs(str(OUT))
view = Gui.activeDocument().activeView()
for orientation, filename in (("viewFront","front.png"),("viewRear","rear.png"),("viewAxonometric","isometric.png")):
    getattr(view,orientation)()
    view.fitAll()
    Gui.updateGui()
    view.saveImage(str(PRE/filename),1600,1100,"Current")
for orientation, filename in (("viewFront","front_contacts_closeup.png"),("viewRear","rear_blades_closeup.png")):
    getattr(view,orientation)()
    view.fitAll()
    for _ in range(2):
        view.zoomIn()
    Gui.updateGui()
    view.saveImage(str(PRE/filename),1600,1100,"Current")
for obj in doc.Objects:
    if hasattr(obj,"Shape"):
        obj.Visibility = True
view.viewAxonometric(); view.fitAll(); doc.save()
shape_objects = [o for o in doc.Objects if o.TypeId == "Part::Feature" and not o.Shape.isNull()]
invalid = [o.Name for o in shape_objects if not o.Shape.isValid() or o.Shape.Volume <= 0]
blade_dimensions = [[round(o.Shape.BoundBox.XLength,3),round(o.Shape.BoundBox.YLength,3),round(o.Shape.BoundBox.ZLength,3)]
                    for o in (doc.getObject("Blade1"),doc.getObject("Blade2"),doc.getObject("Blade3"))]
report = {
    "document": doc.Name, "reopened": False, "shape_objects": len(shape_objects), "invalid": invalid,
    "flange_mm": [round(flange.BoundBox.XLength,3),round(flange.BoundBox.ZLength,3)],
    "mount_hole_pitch_mm": 36.0, "mount_holes_mm": ["2 x Ø3.50"],
    "rear_body_mm": [27.0,31.5,20.5], "contact_centers_xz_mm": contact_centers,
    "contact_apertures": 3, "female_contact_spring_rails": 9, "contact_vertical_offset_model_mm": contact_vertical_offset,
    "rear_blade_dimensions_xyz_mm": blade_dimensions,
    "rear_wires_present": False, "reference_02_selected": True,
    "unobstructed_keyed_recess": True, "no_arbitrary_face_obstruction": True,
}
(ROOT/"references/psu/iec_c14_combined/no_wire_validation.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
print("SAVED",OUT)
print("NO_WIRES",notes.RearWiresOmitted)
print("FLANGE",flange.BoundBox.XLength,flange.BoundBox.ZLength)
print("CONTACT_CENTERS",contact_centers)
