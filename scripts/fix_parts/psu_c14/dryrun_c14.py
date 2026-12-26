import sys
sys.dont_write_bytecode = True
import os
import json
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, r"C:/Users/pqcmm/AppData/Local/Temp/itx200_fix_kit")

OUT = os.path.join(HERE, "dryrun_result.json")


def bbox_list(s):
    b = s.BoundBox
    return [round(b.XMin, 4), round(b.YMin, 4), round(b.ZMin, 4), round(b.XMax, 4), round(b.YMax, 4), round(b.ZMax, 4)]


def main():
    import FreeCAD as App
    import Part
    from c14_model import build_c14, PARAMS
    from world_overlap_helper import WorldObstacles

    repo = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
    fcstd = os.path.join(repo, "cad", "components", "verified_parts", "PSU_FLEX_500W.FCStd")
    doc = App.openDocument(fcstd)

    root = doc.getObject("ComponentRoot")
    p000 = doc.getObject("PSU_FLEX_500W_P000")
    p015 = doc.getObject("PSU_FLEX_500W_P015")

    model = build_c14()
    body = model["body"]
    blades = model["blades"]
    blades_comp = model["blades_compound"]
    mount_cut = model["mount_cut"]

    res = {
        "params": model["params_used"],
        "y_floor": model["y_floor"],
        "y_front": model["y_front"],
        "pin_centers_world": model["pin_centers_world"],
        "pin_tips_y": model["pin_tips_y"],
        "body_valid": body.isValid(),
        "body_solids": len(body.Solids),
        "body_vol": body.Volume,
        "body_bbox": bbox_list(body),
        "blades_info": [{"valid": b.isValid(), "solids": len(b.Solids), "vol": b.Volume, "bbox": bbox_list(b)} for b in blades],
    }

    # Pairwise overlap among new C14 shapes
    internal_hits = []
    new_all = [body] + blades
    for i in range(len(new_all)):
        for j in range(i + 1, len(new_all)):
            c = new_all[i].common(new_all[j])
            v = sum(s.Volume for s in c.Solids) if not c.isNull() else 0.0
            if v > 1e-6:
                internal_hits.append({"i": i, "j": j, "vol": v})
    res["new_internal_overlap_vol"] = sum(h["vol"] for h in internal_hits)
    res["new_internal_hits"] = internal_hits

    # Cut P000 rear wall hole
    p000_new_shape = p000.Shape.cut(mount_cut).removeSplitter()
    res["p000_new_valid"] = p000_new_shape.isValid()
    res["p000_new_solids"] = len(p000_new_shape.Solids)
    res["p000_new_vol"] = p000_new_shape.Volume
    res["p000_old_vol"] = p000.Shape.Volume
    res["p000_bbox_after"] = bbox_list(p000_new_shape)
    res["p000_orig_props"] = list(p000.PropertiesList)
    res["p000_basecolor_type"] = p000.getTypeIdOfProperty("BaseColor") if "BaseColor" in p000.PropertiesList else None
    res["p000_shapematerial"] = str(getattr(p000, "ShapeMaterial", None))
    if "ShapeMaterial" in p000.PropertiesList:
        res["p000_shapematerial_type"] = p000.getTypeIdOfProperty("ShapeMaterial")
        sm = p000.ShapeMaterial
        try:
            res["p000_shapematerial_attrs"] = {k: str(getattr(sm, k)) for k in dir(sm) if not k.startswith("_") and k in ("DiffuseColor", "AmbientColor", "SpecularColor", "EmissiveColor", "Transparency", "Shininess")}
        except Exception as e:
            res["p000_shapematerial_err"] = str(e)
    p004 = doc.getObject("PSU_FLEX_500W_P004")
    if p004 is not None:
        res["p004_shapematerial"] = str(getattr(p004, "ShapeMaterial", None))
        try:
            sm4 = p004.ShapeMaterial
            res["p004_diffuse"] = [list(c) for c in sm4.DiffuseColor] if isinstance(sm4.DiffuseColor, list) else str(sm4.DiffuseColor)
        except Exception as e:
            res["p004_sm_err"] = str(e)

    # Temporarily assign shapes in doc to test world overlaps exactly as final (no save!)
    orig_p000_shape = p000.Shape.copy()
    p000.Shape = p000_new_shape
    # keep placement untouched

    other_psu_shapes = []
    for o in root.Group:
        if o.Name in ("PSU_FLEX_500W_P003", "PSU_FLEX_500W_P004"):
            continue
        if o.TypeId == "Part::Feature" and o.Shape and not o.Shape.isNull():
            other_psu_shapes.append(o.Shape)

    w = WorldObstacles()
    check_res = w.check(
        [body, blades_comp],
        ignore_keys={"PSU_Power_Cables", "PSU_FLEX_500W"},
        ignore_bboxes=[[168.4, 195.19, 59.2, 191.6, 199.41, 88.8], [174.9, 196.79, 65.9, 184.5, 199.2, 81.6]],
        extra_solids={"OTHER_PSU_PARTS": other_psu_shapes},
    )
    res["w_check"] = check_res

    # Explicit direct Case_Frame check without ignore_bboxes
    cf_hits = []
    for i, k in enumerate(w.keys):
        if k == "Case_Frame":
            for ni, ns in enumerate(new_all):
                # quick bbox filter
                b1 = ns.BoundBox
                b2 = w.solids[i].BoundBox
                if b1.XMax < b2.XMin or b2.XMax < b1.XMin or b1.YMax < b2.YMin or b2.YMax < b1.YMin or b1.ZMax < b2.ZMin or b2.ZMax < b1.ZMin:
                    continue
                c = ns.common(w.solids[i])
                v = sum(s.Volume for s in c.Solids) if not c.isNull() else 0.0
                if v > 1e-6:
                    cf_hits.append({"new_idx": ni, "vol": v, "other_bbox": bbox_list(w.solids[i])})
    res["direct_case_frame_hits"] = cf_hits

    # Direct P000 and P015 overlap per new solid (using updated p000.Shape and original P015)
    p000_hits = []
    for ni, ns in enumerate(new_all):
        c = ns.common(p000.Shape)
        v = sum(s.Volume for s in c.Solids) if not c.isNull() else 0.0
        if v > 1e-6:
            p000_hits.append({"new_idx": ni, "vol": v})
    res["direct_p000_hits"] = p000_hits

    p015_hits = []
    for sol in p015.Shape.Solids:
        for ni, ns in enumerate(new_all):
            c = ns.common(sol)
            v = sum(s.Volume for s in c.Solids) if not c.isNull() else 0.0
            if v > 1e-6:
                p015_hits.append({"new_idx": ni, "vol": v, "screw_bbox": bbox_list(sol)})
    res["direct_p015_hits"] = p015_hits

    # Restore p000 in memory (we do not save anyway, but be tidy)
    p000.Shape = orig_p000_shape

    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(res, f, indent=2, ensure_ascii=False)
    os._exit(0)


try:
    main()
except Exception:
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump({"error": traceback.format_exc()}, f, indent=2)
    os._exit(1)
