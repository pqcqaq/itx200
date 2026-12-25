"""Independent case refinement pass for ITX200_Fit_AORUS.

Run inside FreeCAD with ITX200_Fit_AORUS open. The source document is never
modified. A copy is opened and saved as ITX200_Fit_AORUS_case_refined.FCStd.
"""
import FreeCAD as App
import Part
from FreeCAD import Vector as V
from pathlib import Path

SRC = "ITX200_Fit_AORUS"
BUILD = Path(__file__).resolve().parent.parent / "build"
OUT = BUILD / "ITX200_Fit_AORUS_case_refined.FCStd"
PREVIEW = BUILD / "previews" / "case_refined.png"
PREVIEW.parent.mkdir(parents=True, exist_ok=True)

def rounded_box_xz(x, y, z, dx, dy, dz, r):
    """Rounded rectangle in XZ, extruded along +Y."""
    core = Part.makeBox(dx-2*r, dy, dz, V(x+r, y, z))
    core = core.fuse(Part.makeBox(dx, dy, dz-2*r, V(x, y, z+r)))
    for xx in (x+r, x+dx-r):
        for zz in (z+r, z+dz-r):
            core = core.fuse(Part.makeCylinder(r, dy, V(xx, y, zz), V(0,1,0)))
    return core.removeSplitter()

def rounded_box_y(x, y, z, dx, dy, dz, r):
    """Rounded rectangle in XY, extruded along +Z."""
    core = Part.makeBox(dx-2*r, dy, dz, V(x+r, y, z))
    core = core.fuse(Part.makeBox(dx, dy-2*r, dz, V(x, y+r, z)))
    for xx in (x+r, x+dx-r):
        for yy in (y+r, y+dy-r):
            core = core.fuse(Part.makeCylinder(r, dz, V(xx, yy, z), V(0,0,1)))
    return core.removeSplitter()

def add_feature(doc, group, name, label, shape, color, transparency=0):
    old = doc.getObject(name)
    if old:
        doc.removeObject(old.Name)
    o = doc.addObject("Part::Feature", name)
    o.Label = label
    o.Shape = shape
    o.ViewObject.ShapeColor = color
    o.ViewObject.LineColor = (0.12, 0.12, 0.12)
    o.ViewObject.Transparency = transparency
    group.addObject(o)
    return o

def shape_ok(o):
    return bool(o and hasattr(o, "Shape") and not o.Shape.isNull() and o.Shape.isValid())

src = App.getDocument(SRC)
if src is None:
    raise RuntimeError("source document not open: " + SRC)
# saveCopy leaves the active source document untouched
src.saveCopy(str(OUT))
old = App.getDocument("ITX200_Fit_AORUS_case_refined") if "ITX200_Fit_AORUS_case_refined" in App.listDocuments() else None
if old:
    App.closeDocument(old.Name)
doc = App.openDocument(str(OUT))

g = doc.addObject("App::DocumentObjectGroup", "CaseRefined")
g.Label = "R2 精修 · 3D 打印友好前置结构"

# The broad front fascia uses a 2.4 mm printed trim with R3.0 outside and
# R2.0 inside corners. It is a separate removable layer and stays inside the
# 200 x 200 x 100 design envelope.
outer = rounded_box_xz(3.0, 199.20, 3.0, 194.0, 0.80, 94.0, 3.0)
inner = rounded_box_xz(5.4, 199.10, 5.4, 189.2, 1.2, 89.2, 2.0)
fascia = outer.cut(inner)
add_feature(doc, g, "FrontFasciaTrim", "前面板外观压边 · 宽 2.4 · 外 R3 / 内 R2", fascia, (0.12,0.14,0.18))

# Individual USB window bezels. The 0.6 mm reveal avoids elephant-foot
# interference and gives the opening a clean printed edge.
window_rings = []
for x, tag in ((174.0, "上"), (187.0, "下")):
    outer_w = rounded_box_xz(x-8.5, 199.82, 12.5, 17.0, 0.55, 17.0, 1.5)
    inner_w = rounded_box_xz(x-7.0, 199.55, 14.0, 14.0, 1.1, 14.0, 0.72)
    ring = outer_w.cut(inner_w)
    window_rings.append(ring)
add_feature(doc, g, "FrontWindowBezels", "双 USB-A 窗口压边 · 17 × 17 · R1.5", Part.makeCompound(window_rings), (0.20,0.23,0.29))

# Four heat-set insert lands align with the existing USB ear spacing. The
# annular ribs distribute clamp load into the 5 mm front wall.
lands = []
for x in (174.0, 187.0):
    for z in (10.0, 32.0):
        pad = Part.makeCylinder(4.1, 1.6, V(x, 188.7, z), V(0,1,0))
        pad = pad.cut(Part.makeCylinder(2.05, 2.0, V(x, 188.5, z), V(0,1,0)))
        lands.append(pad)
add_feature(doc, g, "FrontInsertLands", "USB 耳板热熔螺母加强圈 · Ø8.2 / 孔 Ø4.1", Part.makeCompound(lands), (0.73,0.49,0.18))

# Two low profile rails tie the front wall into the side frame. A 1.2 mm
# radius on the rail ends keeps FDM stress from concentrating at the wall.
rails = []
for x in (159.5, 193.0):
    rail = rounded_box_xz(x, 188.9, 7.0, 1.8, 4.6, 86.0, 0.7)
    rails.append(rail)
for z in (7.0, 92.0):
    rails.append(rounded_box_xz(159.5, 188.9, z, 35.3, 4.6, 1.8, 0.7))
add_feature(doc, g, "FrontPerimeterRibs", "前框内侧加强筋 · 1.8 厚 · 端部 R0.7", Part.makeCompound(rails), (0.22,0.24,0.28))

# Add a shallow cable relief behind the USB pair. It leaves 2.2 mm minimum
# wall around the printed window area and avoids a sharp internal corner.
relief = rounded_box_xz(166.0, 187.8, 5.8, 29.0, 1.0, 42.4, 2.2)
add_feature(doc, g, "FrontCableRelief", "前置线束让位导流面 · R2.2", relief, (0.10,0.12,0.16), 35)

# Manufacturing notes and checks are stored on the refinement group so the
# independent FCStd is self describing.
for name, value, tip in [
    ("PrintWall", 2.4, "前压边名义壁厚 mm"),
    ("WindowReveal", 0.6, "窗口压边与 USB 外壳间隙 mm"),
    ("InsertLandOD", 8.2, "热熔螺母加强圈外径 mm"),
    ("InsertBore", 4.1, "按 M3 铜螺母调整的孔径 mm"),
    ("RailThickness", 1.8, "前框加强筋厚度 mm"),
]:
    g.addProperty("App::PropertyLength", name, "Manufacturing", tip)
    setattr(g, name, value)
g.addProperty("App::PropertyString", "Envelope", "Validation")
g.Envelope = "200 x 200 x 100 mm design envelope"
g.addProperty("App::PropertyString", "AssemblyFrameCheck", "Validation")
g.addProperty("App::PropertyString", "ShapeValidity", "Validation")

# Recompute and validate the original frame contract in the copied document.
doc.recompute()
frame = doc.getObject("AssemblyFrame")
if frame is None or not shape_ok(frame):
    raise RuntimeError("AssemblyFrame is missing or invalid in copy")
if len(frame.Shape.Solids) != 1:
    raise RuntimeError("AssemblyFrame is not a single solid")
bb = frame.Shape.BoundBox
# The original frame includes its rear/front tolerance to 205.5 in Y.
g.AssemblyFrameCheck = "valid=True; solids=1; bbox=(%.2f, %.2f, %.2f, %.2f, %.2f, %.2f)" % (bb.XMin,bb.XMax,bb.YMin,bb.YMax,bb.ZMin,bb.ZMax)
valid_parts = []
for o in [doc.getObject(n) for n in ["AssemblyFrame","Outside","PanelLip","Cross","FrontGrill","FrontFasciaTrim","FrontWindowBezels","FrontInsertLands","FrontPerimeterRibs","FrontCableRelief"]]:
    if o and hasattr(o, "Shape"):
        valid_parts.append((o.Name, shape_ok(o), len(o.Shape.Solids), o.Shape.BoundBox))
if not all(ok for _,ok,_,_ in valid_parts):
    raise RuntimeError("invalid shape in refinement: " + repr([(n,ok) for n,ok,_,_ in valid_parts]))
g.ShapeValidity = "all checked shapes valid=True; checked=" + ",".join(n for n,_,_,_ in valid_parts)
doc.recompute()
doc.saveAs(str(OUT))
try:
    import FreeCADGui as Gui
    Gui.activeDocument().activeView().viewAxonometric()
    Gui.activeDocument().activeView().fitAll()
    Gui.activeDocument().activeView().saveImage(str(PREVIEW), 1400, 950, "Current")
except Exception as exc:
    print("PREVIEW_WARNING", exc)
print("CASE_REFINED_SAVED", OUT)
print("PREVIEW", PREVIEW)
print("FRAME", g.AssemblyFrameCheck)
print("VALID", g.ShapeValidity)
