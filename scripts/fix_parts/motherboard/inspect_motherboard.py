import sys
import os
import json
import traceback

sys.dont_write_bytecode = True

OUT_PATH = r"C:/Users/pqcmm/AppData/Local/Temp/mb_inspect.json"
FCSTD_PATH = r"D:/Develop/Projects/computer cases/ITX200_AORUS_PROJECT/cad/components/verified_parts/Mainboard_X570.FCStd"


def bb_dict(bb):
    return {
        "XMin": round(bb.XMin, 6), "YMin": round(bb.YMin, 6), "ZMin": round(bb.ZMin, 6),
        "XMax": round(bb.XMax, 6), "YMax": round(bb.YMax, 6), "ZMax": round(bb.ZMax, 6),
    }


def pl_dict(pl):
    return {
        "base": [round(v, 6) for v in (pl.Base.x, pl.Base.y, pl.Base.z)],
        "rot": [round(v, 6) for v in (pl.Rotation.Q[0], pl.Rotation.Q[1], pl.Rotation.Q[2], pl.Rotation.Q[3])],
    }


def main():
    import FreeCAD as App
    import Part

    doc = App.openDocument(FCSTD_PATH)
    root = doc.getObject("ComponentRoot")
    t = App.Vector(20.5, 23.9, 43.4)
    world_pl = App.Placement(t, App.Rotation(0, 0, 0, 1))

    info = {"objects_count": len(doc.Objects), "objects": [], "focus": {}}
    for o in doc.Objects:
        entry = {
            "Name": o.Name,
            "Label": o.Label,
            "TypeId": o.TypeId,
            "Visibility": bool(o.Visibility) if "Visibility" in o.PropertiesList else None,
            "Placement": pl_dict(o.Placement) if "Placement" in o.PropertiesList else None,
            "InList": [x.Name for x in o.InList],
        }
        if o.TypeId == "App::Part":
            entry["Group"] = [x.Name for x in o.Group]
        if hasattr(o, "Shape") and o.Shape is not None and not o.Shape.isNull():
            entry["bbox"] = bb_dict(o.Shape.BoundBox)
            entry["solids"] = len(o.Shape.Solids)
        if "BaseColor" in o.PropertiesList:
            entry["BaseColor"] = list(o.BaseColor[:3])
        info["objects"].append(entry)

    for name in ["Mainboard_X570_P000", "Mainboard_X570_P033", "Mainboard_X570_P034", "Mainboard_X570_P038"]:
        o = doc.getObject(name)
        sh = o.Shape.copy()
        sh_w = o.Shape.copy()
        sh_w.Placement = world_pl.multiply(sh_w.Placement)
        d = {
            "Label": o.Label,
            "Placement": pl_dict(o.Placement),
            "ShapePlacement": pl_dict(o.Shape.Placement),
            "local_bbox": bb_dict(o.Shape.BoundBox),
            "world_bbox": bb_dict(sh_w.BoundBox),
            "Volume": o.Shape.Volume,
            "n_solids": len(o.Shape.Solids),
            "n_faces": len(o.Shape.Faces),
            "isValid": o.Shape.isValid(),
            "BaseColor": list(o.BaseColor[:3]) if "BaseColor" in o.PropertiesList else None,
            "PropertiesList": list(o.PropertiesList),
            "Visibility": bool(o.Visibility),
        }
        if name == "Mainboard_X570_P000":
            v0 = o.Shape.Vertexes[0].Point
            d["first_vertex_local"] = [round(v0.x, 6), round(v0.y, 6), round(v0.z, 6)]
            radii = []
            for f in o.Shape.Faces:
                surf = f.Surface
                if isinstance(surf, Part.Cylinder):
                    radii.append(round(surf.Radius, 4))
            d["cyl_radii_sample"] = sorted(set(radii))[:30]
        if name == "Mainboard_X570_P038":
            n_pcie = 0
            n_mem = 0
            other = []
            pcie_union = None
            pcie_boxes = []
            for s in o.Shape.Solids:
                sw = s.copy()
                sw.Placement = world_pl.multiply(sw.Placement)
                b = sw.BoundBox
                if b.XMin > 170.0:
                    n_pcie += 1
                    pcie_boxes.append([round(b.XMin, 3), round(b.YMin, 3), round(b.ZMin, 3), round(b.XMax, 3), round(b.YMax, 3), round(b.ZMax, 3)])
                elif 20.0 < b.XMin < 170.0 and 35.0 < b.YMin < 60.0:
                    n_mem += 1
                else:
                    other.append([round(b.XMin, 3), round(b.YMin, 3), round(b.ZMin, 3), round(b.XMax, 3), round(b.YMax, 3), round(b.ZMax, 3)])
            d["pcie_count"] = n_pcie
            d["mem_count"] = n_mem
            d["other_count"] = len(other)
            d["other_sample"] = other[:10]
            d["pcie_bbox_samples"] = pcie_boxes[:3]
        info["focus"][name] = d

    with open(OUT_PATH, "w", encoding="utf-8") as f:
        json.dump(info, f, ensure_ascii=False, indent=2)
    App.closeDocument(doc.Name)
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(0)


try:
    main()
except Exception:
    err = traceback.format_exc()
    with open(OUT_PATH, "w", encoding="utf-8") as f:
        json.dump({"error": err}, f, ensure_ascii=False, indent=2)
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(1)
