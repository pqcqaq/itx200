import sys
sys.dont_write_bytecode = True
import os
import json
import traceback

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "inspect_psu_result.json")

def main():
    import FreeCAD as App
    import Part
    repo = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
    path = os.path.join(repo, "cad", "components", "verified_parts", "PSU_FLEX_500W.FCStd")
    doc = App.openDocument(path)
    info = {"objects": [], "roots": []}
    for o in doc.Objects:
        d = {
            "Name": o.Name,
            "Label": o.Label,
            "TypeId": o.TypeId,
            "InList": [x.Name for x in o.InList],
            "OutList": [x.Name for x in o.OutList],
            "Visibility": getattr(o, "Visibility", None),
        }
        if "ComponentKey" in o.PropertiesList:
            d["ComponentKey"] = o.ComponentKey
        if hasattr(o, "Placement"):
            p = o.Placement
            d["Placement"] = {
                "Base": [p.Base.x, p.Base.y, p.Base.z],
                "Rotation_axis": [p.Rotation.Axis.x, p.Rotation.Axis.y, p.Rotation.Axis.z],
                "Rotation_angle_deg": p.Rotation.Angle * 180.0 / 3.141592653589793,
            }
        if hasattr(o, "Group"):
            d["Group"] = [x.Name for x in o.Group]
        if o.TypeId == "Part::Feature" and o.Shape and not o.Shape.isNull():
            s = o.Shape
            b = s.BoundBox
            d["bbox"] = [round(b.XMin, 3), round(b.YMin, 3), round(b.ZMin, 3), round(b.XMax, 3), round(b.YMax, 3), round(b.ZMax, 3)]
            d["n_solids"] = len(s.Solids)
            d["isValid"] = s.isValid()
            d["Volume"] = round(s.Volume, 3)
            if o.ViewObject is not None:
                try:
                    d["ShapeColor"] = list(o.ViewObject.ShapeColor)
                except Exception:
                    pass
            if "BaseColor" in o.PropertiesList:
                d["BaseColor_prop"] = str(o.getPropertyByName("BaseColor"))
            sols = []
            for i, sol in enumerate(s.Solids):
                sb = sol.BoundBox
                sols.append({"i": i, "bbox": [round(sb.XMin, 3), round(sb.YMin, 3), round(sb.ZMin, 3), round(sb.XMax, 3), round(sb.YMax, 3), round(sb.ZMax, 3)], "vol": round(sol.Volume, 2)})
            d["solids"] = sols
        info["objects"].append(d)
    # Inspect P000 rear wall faces near Y=195.2
    p000 = doc.getObject("PSU_FLEX_500W_P000")
    if p000 is None:
        for o in doc.Objects:
            if o.Name.endswith("_P000"):
                p000 = o
                break
    if p000 is not None:
        faces_y = []
        for i, f in enumerate(p000.Shape.Faces):
            b = f.BoundBox
            if b.YMax > 194.5:
                faces_y.append({
                    "i": i,
                    "type": type(f.Surface).__name__,
                    "bbox": [round(b.XMin, 3), round(b.YMin, 3), round(b.ZMin, 3), round(b.XMax, 3), round(b.YMax, 3), round(b.ZMax, 3)],
                    "area": round(f.Area, 2),
                })
        info["P000_faces_near_rear"] = faces_y
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(info, f, indent=2, ensure_ascii=False)
    os._exit(0)

try:
    main()
except Exception:
    tb = traceback.format_exc()
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump({"error": tb}, f, indent=2)
    os._exit(1)
