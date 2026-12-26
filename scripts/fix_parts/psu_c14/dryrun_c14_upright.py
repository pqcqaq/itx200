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
OUT = os.path.join(HERE, "dryrun_upright_result.json")
IGNORE_BBOXES = [
    [168.4, 195.19, 59.2, 191.6, 199.41, 88.8],
    [174.9, 196.79, 65.9, 184.5, 199.2, 81.6],
]


def bbox_list(s):
    b = s.BoundBox
    return [round(b.XMin, 5), round(b.YMin, 5), round(b.ZMin, 5), round(b.XMax, 5), round(b.YMax, 5), round(b.ZMax, 5)]


def is_identity(pl):
    return pl.Base.Length < 1e-8 and abs(pl.Rotation.Angle) < 1e-8


def common_vol(a, b):
    c = a.common(b)
    if c.isNull() or not c.Solids:
        return 0.0
    return sum(sol.Volume for sol in c.Solids if sol.Volume > 1e-9)


def main():
    import FreeCAD as App
    import Part
    from c14_model import build_c14_upright
    from world_overlap_helper import WorldObstacles

    with open(os.path.join(HERE, "before_snapshot.json"), encoding="utf-8") as f:
        snap = json.load(f)
    p000_orig_info = next(d for d in snap["features"] if d["Name"] == "PSU_FLEX_500W_P000")

    # Recover pristine original P000 from read-only flat_world snapshot
    wdoc = App.openDocument(r"C:/Users/pqcmm/AppData/Local/Temp/itx200_normal_overlap/flat_world.FCStd")
    orig_p000_shape = None
    for o in wdoc.Objects:
        if o.TypeId == "Part::Feature" and getattr(o, "ComponentKey", None) == "PSU_FLEX_500W":
            s = o.Shape
            if s and not s.isNull() and abs(s.Volume - p000_orig_info["Volume"]) < 1e-4 and abs(s.Area - p000_orig_info["Area"]) < 1e-3:
                orig_p000_shape = s.copy()
                orig_p000_placement = App.Placement(o.Placement)
                break
    assert orig_p000_shape is not None
    # Bake placement into a copy with identity placement via common with huge identity box? Instead check placement:
    res_root = {"orig_p000_shape_placement_base": [orig_p000_shape.Placement.Base.x, orig_p000_shape.Placement.Base.y, orig_p000_shape.Placement.Base.z],
                "orig_p000_shape_placement_angle": orig_p000_shape.Placement.Rotation.Angle,
                "orig_p000_placement_base": [orig_p000_placement.Base.x, orig_p000_placement.Base.y, orig_p000_placement.Base.z]}

    doc = App.openDocument(FCSTD)
    root = doc.getObject("ComponentRoot")
    p000 = doc.getObject("PSU_FLEX_500W_P000")

    w = WorldObstacles()
    cf_solids = [w.solids[i] for i, k in enumerate(w.keys) if k == "Case_Frame"]

    candidates = []
    chosen = None
    for xc in (180.0, 179.7, 179.5):
        model = build_c14_upright({"x_c": xc})
        body = model["body"]
        blades_d = model["blades_dict"]
        blades_comp = model["blades_compound"]
        new_parts = [body] + model["blades"]
        p000_new = orig_p000_shape.cut(model["mount_cut"]).removeSplitter()

        cand = {
            "x_c": xc,
            "body_valid": bool(body.isValid()),
            "body_solids": len(body.Solids),
            "body_bbox": bbox_list(body),
            "body_vol": body.Volume,
            "blades_bbox": {r: bbox_list(s) for r, s in blades_d.items()},
            "blades_vol": {r: s.Volume for r, s in blades_d.items()},
            "p000_new_valid": bool(p000_new.isValid()),
            "p000_new_solids": len(p000_new.Solids),
            "p000_new_bbox": bbox_list(p000_new),
            "p000_new_vol": float(p000_new.Volume),
            "p000_removed_vol": float(orig_p000_shape.Volume - p000_new.Volume),
            "mount_cut_placement_base": [model["mount_cut"].Placement.Base.x, model["mount_cut"].Placement.Base.y, model["mount_cut"].Placement.Base.z],
            "p000_new_placement_base": [p000_new.Placement.Base.x, p000_new.Placement.Base.y, p000_new.Placement.Base.z],
            "all_ymax": max(s.BoundBox.YMax for s in new_parts),
        }

        # Pairwise overlaps among new C14 parts and distances blade->body
        pair_ov = 0.0
        for i in range(len(new_parts)):
            for j in range(i + 1, len(new_parts)):
                pair_ov += common_vol(new_parts[i], new_parts[j])
        cand["internal_overlap_vol"] = pair_ov
        cand["blade_body_dist"] = {r: round(s.distToShape(body)[0], 6) for r, s in blades_d.items()}

        # Direct Case_Frame common (no ignores)
        cf_ov = 0.0
        cf_hit_bboxes = []
        for sol in cf_solids:
            b2 = sol.BoundBox
            for si, ns in enumerate(new_parts):
                b1 = ns.BoundBox
                if b1.XMax <= b2.XMin or b2.XMax <= b1.XMin or b1.YMax <= b2.YMin or b2.YMax <= b1.YMin or b1.ZMax <= b2.ZMin or b2.ZMax <= b1.ZMin:
                    continue
                v = common_vol(ns, sol)
                if v > 1e-6:
                    cf_ov += v
                    cb = ns.common(sol).BoundBox
                    cf_hit_bboxes.append({"new_idx": si, "vol": round(v, 4), "hit_bbox": bbox_list(ns.common(sol))})
        cand["direct_case_frame_vol"] = round(cf_ov, 5)
        cand["case_frame_hits_detail"] = cf_hit_bboxes[:10]

        # Direct P000 and other PSU common (using p000_new)
        p000_ov = sum(common_vol(ns, p000_new) for ns in new_parts)
        cand["direct_p000_vol"] = round(p000_ov, 5)

        other_psu_shapes = []
        for o in root.Group:
            if o.Name in ("IEC_C14_Shroud_Body", "IEC_C14_Blades_3"):
                continue
            if o.Name == "PSU_FLEX_500W_P000":
                other_psu_shapes.append(p000_new)
            elif o.TypeId == "Part::Feature" and o.Shape and not o.Shape.isNull():
                other_psu_shapes.append(o.Shape)

        w_res = w.check(
            [body, blades_comp],
            ignore_keys={"PSU_Power_Cables", "PSU_FLEX_500W"},
            ignore_bboxes=IGNORE_BBOXES,
            extra_solids={"OTHER_PSU_PARTS": other_psu_shapes},
        )
        cand["w_check_total_vol"] = w_res["total_vol"]
        cand["w_check_by_key"] = w_res["by_key"]
        cand["w_check_hits_top"] = w_res["hits"][:5]

        ok = (
            cand["body_valid"] and cand["body_solids"] == 1
            and cand["p000_new_valid"] and cand["p000_new_solids"] == 1
            and cand["internal_overlap_vol"] < 1e-5
            and cand["direct_case_frame_vol"] == 0.0
            and cand["direct_p000_vol"] == 0.0
            and cand["w_check_total_vol"] == 0.0
            and "Case_Frame" not in cand["w_check_by_key"]
            and cand["all_ymax"] <= 195.15
        )
        cand["pass"] = bool(ok)
        candidates.append(cand)
        if ok and chosen is None:
            chosen = xc

    out = {"p000_orig_info": res_root, "candidates": candidates, "chosen_x_c": chosen}
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2, ensure_ascii=False)
    os._exit(0 if chosen is not None else 2)


try:
    main()
except Exception:
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump({"error": traceback.format_exc()}, f, indent=2)
    os._exit(1)
