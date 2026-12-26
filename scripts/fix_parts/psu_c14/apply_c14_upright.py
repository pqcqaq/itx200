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
OUT = os.path.join(HERE, "apply_upright_result.json")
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


def load_orig_p000():
    import FreeCAD as App
    with open(os.path.join(HERE, "before_snapshot.json"), encoding="utf-8") as f:
        snap = json.load(f)
    info = next(d for d in snap["features"] if d["Name"] == "PSU_FLEX_500W_P000")
    wdoc = App.openDocument(r"C:/Users/pqcmm/AppData/Local/Temp/itx200_normal_overlap/flat_world.FCStd")
    for o in wdoc.Objects:
        if o.TypeId == "Part::Feature" and getattr(o, "ComponentKey", None) == "PSU_FLEX_500W":
            s = o.Shape
            if s and not s.isNull() and abs(s.Volume - info["Volume"]) < 1e-4 and abs(s.Area - info["Area"]) < 1e-3:
                c = s.copy()
                assert is_identity(c.Placement), str(c.Placement)
                assert len(c.Solids) == 1 and c.isValid()
                return c, wdoc.Name
    raise RuntimeError("original P000 not found in flat_world")


def main():
    import FreeCAD as App
    import Part
    from c14_model import build_c14_upright
    from world_overlap_helper import WorldObstacles

    App.ParamGet("User parameter:BaseApp/Preferences/Document").SetBool("CreateBackupFiles", False)

    orig_p000, flat_doc_name = load_orig_p000()

    doc = App.openDocument(FCSTD)
    root = doc.getObject("ComponentRoot")
    assert root is not None and root.ComponentKey == "PSU_FLEX_500W" and is_identity(root.Placement)
    p000 = doc.getObject("PSU_FLEX_500W_P000")
    assert p000 is not None

    w_tmp = WorldObstacles()
    cf_solids = [w_tmp.solids[i] for i, k in enumerate(w_tmp.keys) if k == "Case_Frame"]

    chosen = None
    cand_summaries = []
    for xc in (180.0, 179.7, 179.5):
        model = build_c14_upright({"x_c": xc})
        body = model["body"]
        bcomp = model["blades_compound"]
        new_all = [body] + model["blades"]
        p000_new = orig_p000.cut(model["mount_cut"]).removeSplitter()

        other_psu_tmp = []
        for o in root.Group:
            if o.Name in ("IEC_C14_Shroud_Body", "IEC_C14_Blades_3"):
                continue
            if o.Name == "PSU_FLEX_500W_P000":
                other_psu_tmp.append(p000_new)
            elif o.TypeId == "Part::Feature" and o.Shape and not o.Shape.isNull():
                other_psu_tmp.append(o.Shape)

        w_res = w_tmp.check(
            [body, bcomp],
            ignore_keys={"PSU_Power_Cables", "PSU_FLEX_500W"},
            ignore_bboxes=IGNORE_BBOXES,
            extra_solids={"OTHER_PSU_PARTS": other_psu_tmp},
        )
        cf_direct = sum(common_vol(ns, cs) for ns in new_all for cs in cf_solids)
        p000_direct = sum(common_vol(ns, p000_new) for ns in new_all)
        cand_summaries.append({"x_c": xc, "w_total": w_res["total_vol"], "cf_direct": round(cf_direct, 5), "p000_direct": round(p000_direct, 5)})
        ok = (
            w_res["total_vol"] == 0.0 and "Case_Frame" not in w_res["by_key"]
            and cf_direct == 0.0 and p000_direct == 0.0
            and body.isValid() and len(body.Solids) == 1
            and bcomp.isValid() and len(bcomp.Solids) == 3
            and p000_new.isValid() and len(p000_new.Solids) == 1
        )
        if ok and chosen is None:
            chosen = (xc, model, p000_new)

    if chosen is None:
        with open(OUT, "w", encoding="utf-8") as f:
            json.dump({"saved": False, "stage": "candidate_select", "candidates": cand_summaries}, f, indent=2, ensure_ascii=False)
        os._exit(1)

    xc, model, p000_new = chosen
    body_s = model["body"]
    bcomp = model["blades_compound"]

    # Apply to existing features in place (do NOT touch Placement)
    p000.Shape = p000_new
    assert is_identity(p000.Placement)
    assert max(abs(a - b) for a, b in zip(bbox_list(p000.Shape), bbox_list(orig_p000))) < 1e-4

    fb = doc.getObject("IEC_C14_Shroud_Body")
    fbl = doc.getObject("IEC_C14_Blades_3")
    assert fb is not None and fbl is not None
    fb.Shape = body_s
    fbl.Shape = bcomp
    assert is_identity(fb.Placement) and is_identity(fbl.Placement)

    exp_l1 = "IEC 60320 C14 \u6807\u51c6\u54c1\u5b57\u63d2\u5ea7\u62a4\u6846"
    exp_l2 = "IEC C14 \u6807\u51c6\u4e09\u63d2\u811a\uff08L/N/E\uff09"
    if fb.Label != exp_l1:
        fb.Label = exp_l1
    if fbl.Label != exp_l2:
        fbl.Label = exp_l2
    fb.BaseColor = (0.10, 0.10, 0.11)
    fbl.BaseColor = (0.78, 0.79, 0.82)
    fb.Visibility = True
    fbl.Visibility = True
    if fb not in root.Group:
        root.addObject(fb)
    if fbl not in root.Group:
        root.addObject(fbl)

    doc.recompute()

    other_psu_shapes = [o.Shape for o in root.Group if o not in (fb, fbl) and o.TypeId == "Part::Feature"]
    w_post = w_tmp.check(
        [fb.Shape, fbl.Shape],
        ignore_keys={"PSU_Power_Cables", "PSU_FLEX_500W"},
        ignore_bboxes=IGNORE_BBOXES,
        extra_solids={"OTHER_PSU_PARTS": other_psu_shapes},
    )

    cf_direct2 = sum(common_vol(ns, cs) for ns in list(fb.Shape.Solids) + list(fbl.Shape.Solids) for cs in cf_solids)
    p000_direct2 = sum(common_vol(ns, p000.Shape) for ns in list(fb.Shape.Solids) + list(fbl.Shape.Solids))
    self_ov = common_vol(fb.Shape, fbl.Shape)

    pre_save_checks = {
        "chosen_x_c": xc,
        "candidates": cand_summaries,
        "w_total_vol": w_post["total_vol"],
        "w_by_key": w_post["by_key"],
        "direct_case_frame_vol": cf_direct2,
        "direct_p000_vol": p000_direct2,
        "body_blades_overlap_vol": self_ov,
        "max_ymax_all_c14": max(fb.Shape.BoundBox.YMax, fbl.Shape.BoundBox.YMax),
        "body_valid_1solid": fb.Shape.isValid() and len(fb.Shape.Solids) == 1,
        "blades_valid_3solids": fbl.Shape.isValid() and len(fbl.Shape.Solids) == 3,
        "p000_valid_1solid": p000.Shape.isValid() and len(p000.Shape.Solids) == 1,
        "P003_absent": doc.getObject("PSU_FLEX_500W_P003") is None,
        "P004_absent": doc.getObject("PSU_FLEX_500W_P004") is None,
        "group_feature_count": sum(1 for o in root.Group if o.TypeId == "Part::Feature"),
    }
    ok = (
        pre_save_checks["w_total_vol"] == 0.0 and cf_direct2 == 0.0 and p000_direct2 == 0.0 and self_ov == 0.0
        and pre_save_checks["max_ymax_all_c14"] <= 195.15
        and pre_save_checks["body_valid_1solid"] and pre_save_checks["blades_valid_3solids"] and pre_save_checks["p000_valid_1solid"]
        and pre_save_checks["P003_absent"] and pre_save_checks["P004_absent"]
        and pre_save_checks["group_feature_count"] == 17
    )
    if not ok:
        with open(OUT, "w", encoding="utf-8") as f:
            json.dump({"saved": False, "pre_save_checks": pre_save_checks, "w_post": w_post}, f, indent=2, ensure_ascii=False)
        os._exit(1)

    App.ParamGet("User parameter:BaseApp/Preferences/Document").SetBool("CreateBackupFiles", False)
    doc.save()
    App.closeDocument(doc.Name)

    with open(OUT, "w", encoding="utf-8") as f:
        json.dump({
            "saved": True,
            "chosen_x_c": xc,
            "pre_save_checks": pre_save_checks,
            "p000_removed_from_orig_mm3": orig_p000.Volume - p000_new.Volume,
        }, f, indent=2, ensure_ascii=False)
    os._exit(0)


try:
    main()
except Exception:
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump({"saved": False, "error": traceback.format_exc()}, f, indent=2)
    os._exit(1)
