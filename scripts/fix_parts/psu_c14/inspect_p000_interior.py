import sys
sys.dont_write_bytecode = True
import os
import json
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "inspect_p000_interior_result.json")


def bbox_list(s):
    b = s.BoundBox
    return [round(b.XMin, 4), round(b.YMin, 4), round(b.ZMin, 4), round(b.XMax, 4), round(b.YMax, 4), round(b.ZMax, 4)]


def main():
    import FreeCAD as App
    import Part

    with open(os.path.join(HERE, "before_snapshot.json"), encoding="utf-8") as f:
        snap = json.load(f)
    p000_orig_info = next(d for d in snap["features"] if d["Name"] == "PSU_FLEX_500W_P000")

    wdoc = App.openDocument(r"C:/Users/pqcmm/AppData/Local/Temp/itx200_normal_overlap/flat_world.FCStd")
    p000_orig = None
    psu_objs = []
    cf_objs = []
    for o in wdoc.Objects:
        if o.TypeId != "Part::Feature" or "ComponentKey" not in o.PropertiesList:
            continue
        ck = o.ComponentKey
        if ck == "PSU_FLEX_500W":
            psu_objs.append(o)
            b = o.Shape.BoundBox if o.Shape and not o.Shape.isNull() else None
            if b and abs(b.XMin - 112.0) < 1e-3 and abs(b.XMax - 193.5) < 1e-3 and abs(b.YMin - 45.2) < 1e-3 and abs(b.YMax - 195.2) < 1e-3 and abs(o.Shape.Volume - p000_orig_info["Volume"]) < 0.5:
                p000_orig = o
        elif ck == "Case_Frame":
            cf_objs.append(o)

    res = {"found_p000_orig": p000_orig is not None}
    if p000_orig is not None:
        s = p000_orig.Shape
        res["p000_name_label"] = [p000_orig.Name, p000_orig.Label]
        res["p000_vol"] = float(s.Volume)
        res["p000_vol_matches_snapshot"] = abs(s.Volume - p000_orig_info["Volume"]) < 1e-4
        res["p000_area"] = float(s.Area)
        res["p000_area_matches_snapshot"] = abs(s.Area - p000_orig_info["Area"]) < 1e-3
        res["p000_bbox"] = bbox_list(s)
        res["p000_bbox_matches_snapshot"] = max(abs(a - b) for a, b in zip(bbox_list(s), p000_orig_info["bbox"])) < 1e-4
        res["p000_faces_count_matches"] = len(s.Faces) == p000_orig_info["Faces"]
        res["p000_solids"] = len(s.Solids)
        res["p000_isValid"] = bool(s.isValid())

        # Planar faces perpendicular to X or Y near rear right region
        planes_x = []
        planes_y = []
        for i, f in enumerate(s.Faces):
            if isinstance(f.Surface, Part.Plane):
                n = f.Surface.Axis
                b = f.BoundBox
                if abs(abs(n.x) - 1.0) < 1e-6 and b.XMin > 185.0 and b.YMax > 170.0:
                    planes_x.append({"i": i, "x": round(b.XMin, 4), "bbox": bbox_list(f), "area": round(f.Area, 2)})
                if abs(abs(n.y) - 1.0) < 1e-6 and b.YMin > 170.0:
                    planes_y.append({"i": i, "y": round(b.YMin, 4), "bbox": bbox_list(f), "area": round(f.Area, 2)})
        res["planes_x_near_right_rear"] = planes_x
        res["planes_y_near_rear"] = planes_y

        # Point-in-solid probe along line at Z=74, Y=188 to find inner X right wall
        probes = []
        for x10 in range(1880, 1936, 2):
            x = x10 / 10.0
            inside = s.isInside(App.Vector(x, 188.0, 74.0), 1e-6, True)
            probes.append((x, bool(inside)))
        res["p000_isInside_along_X_at_Y188_Z74"] = probes

        # Probe along Y at X=180, Z=74 to find rear wall inner face
        yprobes = []
        for y10 in range(19200, 19540, 10):
            y = y10 / 10.0
            yprobes.append((y, bool(s.isInside(App.Vector(180.0, y, 74.0), 1e-6, True))))
        res["p000_isInside_along_Y_at_X180_Z74"] = yprobes

    # Other PSU features overlapping region X[155,196], Y[170,196], Z[55,95]
    reg = Part.makeBox(41.0, 26.0, 40.0, App.Vector(155.0, 170.0, 55.0))
    near_psu = []
    for o in psu_objs:
        if o == p000_orig or o.Name.endswith("_P003") or o.Name.endswith("_P004"):
            continue
        if o.Shape and not o.Shape.isNull():
            c = o.Shape.common(reg)
            if not c.isNull() and c.Solids:
                near_psu.append({"name": o.Name, "label": o.Label, "vol_in_region": sum(x.Volume for x in c.Solids), "bbox": bbox_list(o.Shape)})
    res["other_psu_near_region"] = near_psu

    # Case_Frame solids near X[160,200], Y[170,202], Z[55,92]
    creg = Part.makeBox(40.0, 32.0, 37.0, App.Vector(160.0, 170.0, 55.0))
    near_cf = []
    for o in cf_objs:
        if o.Shape and not o.Shape.isNull():
            for i, sol in enumerate(o.Shape.Solids):
                b = sol.BoundBox
                if b.XMax < 160 or b.XMin > 200 or b.YMax < 170 or b.YMin > 202 or b.ZMax < 55 or b.ZMin > 92:
                    continue
                c = sol.common(creg)
                v = sum(x.Volume for x in c.Solids) if not c.isNull() else 0.0
                near_cf.append({"name": o.Name, "sol": i, "bbox": bbox_list(sol), "vol_in_reg": round(v, 2)})
    res["case_frame_near_region"] = near_cf

    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(res, f, indent=2, ensure_ascii=False)
    os._exit(0)


try:
    main()
except Exception:
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump({"error": traceback.format_exc()}, f, indent=2)
    os._exit(1)
