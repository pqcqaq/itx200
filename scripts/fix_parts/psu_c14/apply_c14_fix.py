import sys
sys.dont_write_bytecode = True
import os
import json
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, r"C:/Users/pqcmm/AppData/Local/Temp/itx200_fix_kit")

REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
FCSTD = os.path.join(REPO, "cad", "components", "verified_parts", "PSU_FLEX_500W.FCStd")
SNAP_OUT = os.path.join(HERE, "before_snapshot.json")
OUT = os.path.join(HERE, "apply_result.json")


def bbox_list(s):
    b = s.BoundBox
    return [round(b.XMin, 5), round(b.YMin, 5), round(b.ZMin, 5), round(b.XMax, 5), round(b.YMax, 5), round(b.ZMax, 5)]


def is_identity(pl):
    return pl.Base.Length < 1e-8 and abs(pl.Rotation.Angle) < 1e-8


def main():
    import FreeCAD as App
    import Part
    from c14_model import build_c14
    from world_overlap_helper import WorldObstacles

    App.ParamGet("User parameter:BaseApp/Preferences/Document").SetBool("CreateBackupFiles", False)

    doc = App.openDocument(FCSTD)
    root = doc.getObject("ComponentRoot")
    assert root is not None and root.TypeId == "App::Part"
    assert root.ComponentKey == "PSU_FLEX_500W", root.ComponentKey
    assert is_identity(root.Placement), str(root.Placement)

    p000 = doc.getObject("PSU_FLEX_500W_P000")
    p003 = doc.getObject("PSU_FLEX_500W_P003")
    p004 = doc.getObject("PSU_FLEX_500W_P004")
    assert p000 is not None and p003 is not None and p004 is not None
    assert is_identity(p000.Placement) and is_identity(p003.Placement) and is_identity(p004.Placement)

    before_features = []
    for o in root.Group:
        d = {
            "Name": o.Name,
            "Label": o.Label,
            "TypeId": o.TypeId,
            "Visibility": bool(o.Visibility),
            "BaseColor": [float(x) for x in o.BaseColor] if "BaseColor" in o.PropertiesList else None,
            "Placement_Base": [o.Placement.Base.x, o.Placement.Base.y, o.Placement.Base.z],
            "Placement_Q": list(o.Placement.Rotation.Q),
        }
        if o.TypeId == "Part::Feature" and o.Shape and not o.Shape.isNull():
            d["bbox"] = bbox_list(o.Shape)
            d["Volume"] = float(o.Shape.Volume)
            d["Area"] = float(o.Shape.Area)
            d["Solids"] = len(o.Shape.Solids)
            d["Faces"] = len(o.Shape.Faces)
        before_features.append(d)
    with open(SNAP_OUT, "w", encoding="utf-8") as f:
        json.dump({"ComponentKey": root.ComponentKey, "features": before_features}, f, indent=2, ensure_ascii=False)

    # Build geometry in world/component coords
    model = build_c14()
    body_s = model["body"]
    blades_comp = model["blades_compound"]
    mount_cut = model["mount_cut"]

    p000_orig_shape = p000.Shape.copy()
    p000_new_shape = p000_orig_shape.cut(mount_cut).removeSplitter()

    pre = {
        "body_valid": bool(body_s.isValid()),
        "body_solids": len(body_s.Solids),
        "blades_solids": len(blades_comp.Solids),
        "blades_valid": bool(blades_comp.isValid()),
        "p000_new_valid": bool(p000_new_shape.isValid()),
        "p000_new_solids": len(p000_new_shape.Solids),
        "p000_old_vol": float(p000_orig_shape.Volume),
        "p000_new_vol": float(p000_new_shape.Volume),
    }
    if not (pre["body_valid"] and pre["body_solids"] == 1 and pre["blades_solids"] == 3 and pre["blades_valid"] and pre["p000_new_valid"] and pre["p000_new_solids"] == 1):
        with open(OUT, "w", encoding="utf-8") as f:
            json.dump({"saved": False, "stage": "pre_geometry", "pre": pre}, f, indent=2, ensure_ascii=False)
        os._exit(1)

    # Build other_psu_shapes without mutating doc yet
    other_psu_shapes = []
    for o in root.Group:
        if o.Name in ("PSU_FLEX_500W_P003", "PSU_FLEX_500W_P004"):
            continue
        if o.Name == "PSU_FLEX_500W_P000":
            other_psu_shapes.append(p000_new_shape)
        elif o.TypeId == "Part::Feature" and o.Shape and not o.Shape.isNull():
            other_psu_shapes.append(o.Shape)

    w = WorldObstacles()
    pre_w = w.check(
        [body_s, blades_comp],
        ignore_keys={"PSU_Power_Cables", "PSU_FLEX_500W"},
        ignore_bboxes=[[168.4, 195.19, 59.2, 191.6, 199.41, 88.8], [174.9, 196.79, 65.9, 184.5, 199.2, 81.6]],
        extra_solids={"OTHER_PSU_PARTS": other_psu_shapes},
    )
    pre["w_check_total_vol"] = pre_w["total_vol"]
    pre["w_check_by_key"] = pre_w["by_key"]

    # Internal pairwise overlap among body and 3 blades
    new_all = [body_s] + list(model["blades"])
    internal_ov = 0.0
    for i in range(len(new_all)):
        for j in range(i + 1, len(new_all)):
            c = new_all[i].common(new_all[j])
            if not c.isNull() and c.Solids:
                internal_ov += sum(sol.Volume for sol in c.Solids if sol.Volume > 1e-9)
    pre["internal_overlap_vol"] = internal_ov

    if pre_w["total_vol"] > 0.0 or internal_ov > 1e-6 or "Case_Frame" in pre_w["by_key"]:
        with open(OUT, "w", encoding="utf-8") as f:
            json.dump({"saved": False, "stage": "pre_w_check", "pre": pre, "w_check": pre_w}, f, indent=2, ensure_ascii=False)
        os._exit(1)

    # Apply changes to document
    p000.Shape = p000_new_shape
    assert is_identity(p000.Placement)

    removed = []
    for obj in (p003, p004):
        nm = obj.Name
        for parent in list(obj.InList):
            if hasattr(parent, "Group") and obj in parent.Group:
                parent.removeObject(obj)
        if obj in root.Group:
            root.Group = [x for x in root.Group if x != obj]
        doc.removeObject(nm)
        removed.append(nm)

    bc_group = p000.getGroupOfProperty("BaseColor") if "BaseColor" in p000.PropertiesList else "Appearance"

    def add_feat(name, label, shape, color):
        feat = doc.addObject("Part::Feature", name)
        root.addObject(feat)
        feat.Label = label
        feat.Shape = shape
        if "BaseColor" not in feat.PropertiesList:
            feat.addProperty("App::PropertyColor", "BaseColor", bc_group, "Base color")
        feat.BaseColor = color
        feat.Visibility = True
        assert is_identity(feat.Placement)
        return feat

    f_body = add_feat("IEC_C14_Shroud_Body", "IEC 60320 C14 \u6807\u51c6\u54c1\u5b57\u63d2\u5ea7\u62a4\u6846", body_s, (0.10, 0.10, 0.11))
    f_blades = add_feat("IEC_C14_Blades_3", "IEC C14 \u6807\u51c6\u4e09\u63d2\u811a\uff08L/N/E\uff09", blades_comp, (0.78, 0.79, 0.82))

    doc.recompute()

    # Post check on doc objects
    other_after = [o.Shape for o in root.Group if o not in (f_body, f_blades) and o.TypeId == "Part::Feature"]
    post_w = w.check(
        [f_body.Shape, f_blades.Shape],
        ignore_keys={"PSU_Power_Cables", "PSU_FLEX_500W"},
        ignore_bboxes=[[168.4, 195.19, 59.2, 191.6, 199.41, 88.8], [174.9, 196.79, 65.9, 184.5, 199.2, 81.6]],
        extra_solids={"OTHER_PSU_PARTS": other_after},
    )
    post_checks = {
        "removed_absent_in_doc": all(doc.getObject(nm) is None for nm in removed),
        "removed_absent_in_group": all(nm not in [o.Name for o in root.Group] for nm in removed),
        "new_in_group": f_body in root.Group and f_blades in root.Group,
        "group_feature_count": sum(1 for o in root.Group if o.TypeId == "Part::Feature"),
        "p000_valid_1solid": p000.Shape.isValid() and len(p000.Shape.Solids) == 1,
        "post_w_total_vol": post_w["total_vol"],
    }
    if not (post_checks["removed_absent_in_doc"] and post_checks["removed_absent_in_group"] and post_checks["new_in_group"] and post_checks["p000_valid_1solid"] and post_w["total_vol"] == 0.0):
        with open(OUT, "w", encoding="utf-8") as f:
            json.dump({"saved": False, "stage": "post_check", "post": post_checks, "post_w": post_w}, f, indent=2, ensure_ascii=False)
        os._exit(1)

    App.ParamGet("User parameter:BaseApp/Preferences/Document").SetBool("CreateBackupFiles", False)
    doc.save()
    saved_ok = True
    App.closeDocument(doc.Name)

    with open(OUT, "w", encoding="utf-8") as f:
        json.dump({
            "saved": saved_ok,
            "fcstd": FCSTD,
            "removed": removed,
            "new_features": ["IEC_C14_Shroud_Body", "IEC_C14_Blades_3"],
            "pre": pre,
            "post_checks": post_checks,
            "post_w_check": post_w,
            "model_info": {
                "pin_centers_world": model["pin_centers_world"],
                "pin_tips_y": model["pin_tips_y"],
                "y_floor": model["y_floor"],
                "y_front": model["y_front"],
                "params": model["params_used"],
            },
        }, f, indent=2, ensure_ascii=False)
    os._exit(0)


try:
    main()
except Exception:
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump({"saved": False, "error": traceback.format_exc()}, f, indent=2)
    os._exit(1)
