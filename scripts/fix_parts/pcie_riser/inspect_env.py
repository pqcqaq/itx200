import sys
sys.dont_write_bytecode = True

import json
import os
import traceback
from pathlib import Path

WORK = Path(r"C:/Users/pqcmm/AppData/Local/Temp/pcie_riser_work")
WORK.mkdir(parents=True, exist_ok=True)
OUT_JSON = WORK / "inspect_env.json"
RISER_FCSTD = r"D:/Develop/Projects/computer cases/ITX200_AORUS_PROJECT/cad/components/verified_parts/PCIe_Riser_Assembly.FCStd"


def main():
    import FreeCAD as App
    import Part

    doc = App.openDocument(RISER_FCSTD)
    info = {"objects": [], "root": None}
    for o in doc.Objects:
        d = {
            "Name": o.Name,
            "Label": o.Label,
            "TypeId": o.TypeId,
            "Properties": list(o.PropertiesList),
            "Placement": str(o.Placement) if hasattr(o, "Placement") else None,
        }
        if hasattr(o, "ComponentKey"):
            d["ComponentKey"] = o.ComponentKey
        if hasattr(o, "Group"):
            d["Group"] = [g.Name for g in o.Group]
        if hasattr(o, "BaseColor"):
            d["BaseColor"] = list(o.BaseColor)
        if o.TypeId == "Part::Feature" and o.Shape and not o.Shape.isNull():
            b = o.Shape.BoundBox
            d["bbox"] = [round(v, 3) for v in (b.XMin, b.YMin, b.ZMin, b.XMax, b.YMax, b.ZMax)]
            d["nsolids"] = len(o.Shape.Solids)
            d["nfaces"] = len(o.Shape.Faces)
            d["Volume"] = round(o.Shape.Volume, 3)
            d["Visibility"] = bool(o.Visibility)
            bpath = None
            if o.Name.endswith("_P000"):
                bpath = WORK / "old_male_plug.brep"
            elif o.Name.endswith("_P001"):
                bpath = WORK / "old_female.brep"
            elif o.Name.endswith("_P002"):
                bpath = WORK / "old_ribbon.brep"
            if bpath is not None:
                if hasattr(o.Shape, "exportBrep"):
                    o.Shape.exportBrep(str(bpath))
                elif hasattr(o.Shape, "saveBrep"):
                    o.Shape.saveBrep(str(bpath))
                else:
                    Part.export([o], str(bpath))
        info["objects"].append(d)
    root = doc.getObject("ComponentRoot")
    if root is not None:
        info["root"] = {
            "Name": root.Name,
            "Label": root.Label,
            "Placement": str(root.Placement),
            "Group": [g.Name for g in root.Group],
            "ComponentKey": getattr(root, "ComponentKey", None),
        }
    App.closeDocument(doc.Name)

    sys.path.insert(0, r"C:/Users/pqcmm/AppData/Local/Temp/itx200_fix_kit")
    from world_overlap_helper import WorldObstacles
    w = WorldObstacles()

    # Summarize all component keys and their overall world bboxes
    comp_bboxes = {}
    for i, k in enumerate(w.keys):
        b = w.solids[i].BoundBox
        vals = [b.XMin, b.YMin, b.ZMin, b.XMax, b.YMax, b.ZMax]
        if k not in comp_bboxes:
            comp_bboxes[k] = vals[:]
        else:
            cb = comp_bboxes[k]
            for j in range(3):
                cb[j] = min(cb[j], vals[j])
                cb[3 + j] = max(cb[3 + j], vals[3 + j])
    info["comp_bboxes"] = {k: [round(v, 2) for v in vb] for k, vb in sorted(comp_bboxes.items())}

    # Slice obstacles at key Z levels to find open channels (shelf openings etc.)
    def slice_boxes(z0, z1, x0=0, x1=200, y0=0, y1=205):
        slab = Part.makeBox(x1 - x0, y1 - y0, z1 - z0, App.Vector(x0, y0, z0))
        out = []
        for i, sol in enumerate(w.solids):
            k = w.keys[i]
            if k in ("PCIe_Riser_Assembly", "PSU_Power_Cables", "Memory_DDR4_Kit"):
                continue
            b = w.solids[i].BoundBox
            if b.ZMax < z0 or b.ZMin > z1 or b.XMax < x0 or b.XMin > x1 or b.YMax < y0 or b.YMin > y1:
                continue
            try:
                c = sol.common(slab)
            except Exception:
                continue
            if c.isNull() or not c.Solids:
                continue
            for s in c.Solids:
                if s.Volume < 0.05:
                    continue
                sb = s.BoundBox
                out.append({
                    "key": str(k),
                    "label": w.labels[i],
                    "bbox": [round(v, 2) for v in (sb.XMin, sb.YMin, sb.ZMin, sb.XMax, sb.YMax, sb.ZMax)],
                })
        return out

    info["slice_Z_24_29"] = slice_boxes(24.0, 29.0)
    info["slice_Z_48_50"] = slice_boxes(48.0, 50.0)
    info["slice_Z_55_57"] = slice_boxes(55.0, 57.0)
    info["slice_Z_57_63"] = slice_boxes(57.0, 63.0)
    info["slice_Z_63_80"] = slice_boxes(63.0, 80.0)

    # Slice at X stations to see YZ cross sections along the horizontal run
    def slice_x(xc, half=0.5):
        slab = Part.makeBox(2 * half, 205, 100, App.Vector(xc - half, 0, 0))
        out = []
        for i, sol in enumerate(w.solids):
            k = w.keys[i]
            if k in ("PCIe_Riser_Assembly", "PSU_Power_Cables", "Memory_DDR4_Kit"):
                continue
            b = w.solids[i].BoundBox
            if b.XMax < xc - half or b.XMin > xc + half:
                continue
            try:
                c = sol.common(slab)
            except Exception:
                continue
            if c.isNull() or not c.Solids:
                continue
            for s in c.Solids:
                if s.Volume < 0.05:
                    continue
                sb = s.BoundBox
                out.append({
                    "key": str(k),
                    "bbox": [round(v, 2) for v in (sb.XMin, sb.YMin, sb.ZMin, sb.XMax, sb.YMax, sb.ZMax)],
                })
        return out

    info["slices_X"] = {str(x): slice_x(x) for x in (28, 32, 38, 50, 75, 100, 125, 150, 175, 188, 194)}

    OUT_JSON.write_text(json.dumps(info, indent=2, ensure_ascii=False), encoding="utf-8")


try:
    main()
    os._exit(0)
except Exception:
    OUT_JSON.write_text(json.dumps({"error": traceback.format_exc()}, indent=2), encoding="utf-8")
    os._exit(1)
