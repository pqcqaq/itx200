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
SNAP = os.path.join(HERE, "before_snapshot.json")
META_JSON = os.path.join(HERE, "report_meta_upright.json")
SOURCES_MD = os.path.join(REPO, "references", "iec_c14", "SOURCES.md")
REPORT_OUT = os.path.join(REPO, "references", "normal_assembly", "fix_psu_c14_report.json")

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
    import numpy as np
    from c14_model import build_c14_upright
    from world_overlap_helper import WorldObstacles

    with open(SNAP, encoding="utf-8") as f:
        snap = json.load(f)
    with open(META_JSON, encoding="utf-8") as f:
        meta = json.load(f)

    doc = App.openDocument(FCSTD)
    root = doc.getObject("ComponentRoot")

    report = {"revision": meta["revision"], "revision_note": meta["revision_note"]}
    failures = []

    def check(name, cond, detail=None):
        ok = bool(cond)
        if not ok:
            failures.append({"check": name, "detail": detail})
        return ok

    check("ComponentRoot_exists", root is not None)
    check("ComponentKey_preserved", root.ComponentKey == "PSU_FLEX_500W", root.ComponentKey)
    check("ComponentRoot_placement_identity", is_identity(root.Placement))

    group_names = [o.Name for o in root.Group]
    check("P003_removed", doc.getObject("PSU_FLEX_500W_P003") is None and "PSU_FLEX_500W_P003" not in group_names)
    check("P004_removed", doc.getObject("PSU_FLEX_500W_P004") is None and "PSU_FLEX_500W_P004" not in group_names)

    before_map = {d["Name"]: d for d in snap["features"]}
    expected_orig_kept = set(n for n in before_map if n not in ("PSU_FLEX_500W_P003", "PSU_FLEX_500W_P004"))
    expected_new = {"IEC_C14_Shroud_Body", "IEC_C14_Blades_3"}
    group_pf_names = set(o.Name for o in root.Group if o.TypeId == "Part::Feature")
    check("group_feature_names_exact", group_pf_names == (expected_orig_kept | expected_new), sorted(group_pf_names ^ (expected_orig_kept | expected_new)))

    preserved_checks = {}
    for name in sorted(expected_orig_kept):
        b = before_map[name]
        o = doc.getObject(name)
        entry = {"exists": o is not None}
        if o is None:
            preserved_checks[name] = entry
            check(f"preserved_exists_{name}", False)
            continue
        entry["in_root_group"] = o in root.Group
        entry["isValid"] = bool(o.Shape.isValid()) if o.Shape and not o.Shape.isNull() else False
        entry["Visibility"] = bool(o.Visibility)
        entry["has_BaseColor"] = "BaseColor" in o.PropertiesList
        entry["Label_same"] = o.Label == b["Label"]
        entry["Label_readback_utf8"] = json.dumps(o.Label, ensure_ascii=True)
        entry["Placement_same"] = is_identity(o.Placement) == is_identity(App.Placement()) if False else (
            (o.Placement.Base - App.Vector(*b["Placement_Base"])).Length < 1e-7
            and abs(abs(sum(a * c for a, c in zip(list(o.Placement.Rotation.Q), b["Placement_Q"]))) - 1.0) < 1e-7
        )
        entry["BaseColor_same"] = True
        if b["BaseColor"] is not None and "BaseColor" in o.PropertiesList:
            ac = [float(x) for x in o.BaseColor]
            entry["BaseColor_same"] = max(abs(x - y) for x, y in zip(ac, b["BaseColor"])) < 1e-5
        entry["bbox_now"] = bbox_list(o.Shape)
        entry["bbox_diff_max"] = round(max(abs(a - c) for a, c in zip(entry["bbox_now"], b["bbox"])), 6)
        entry["volume_before"] = round(b["Volume"], 4)
        entry["volume_after"] = round(float(o.Shape.Volume), 4)
        entry["solids_after"] = len(o.Shape.Solids)
        common_ok = (
            entry["in_root_group"] and entry["isValid"] and entry["Visibility"]
            and entry["has_BaseColor"] and entry["Label_same"] and entry["Placement_same"]
            and entry["BaseColor_same"] and entry["bbox_diff_max"] < 1e-4
        )
        if name == "PSU_FLEX_500W_P000":
            entry["solids_1"] = entry["solids_after"] == 1
            entry["pass"] = bool(common_ok and entry["solids_1"])
        else:
            entry["area_diff"] = round(abs(float(o.Shape.Area) - b["Area"]), 5)
            entry["volume_diff"] = round(abs(float(o.Shape.Volume) - b["Volume"]), 5)
            entry["faces_same"] = len(o.Shape.Faces) == b["Faces"]
            entry["pass"] = bool(common_ok and entry["area_diff"] < 1e-3 and entry["volume_diff"] < 1e-4 and entry["faces_same"] and entry["solids_after"] == b["Solids"])
        preserved_checks[name] = entry
        check(f"preserved_{name}", entry["pass"], entry if not entry["pass"] else None)

    # Exact P000 restoration check: P000 == original_P000_from_flatworld - v2_mount_cut (symmetric diff ~ 0)
    wdoc_tmp = App.openDocument(r"C:/Users/pqcmm/AppData/Local/Temp/itx200_normal_overlap/flat_world.FCStd")
    orig_p000_ref = None
    p000_info = before_map["PSU_FLEX_500W_P000"]
    for o in wdoc_tmp.Objects:
        if o.TypeId == "Part::Feature" and getattr(o, "ComponentKey", None) == "PSU_FLEX_500W":
            s = o.Shape
            if s and not s.isNull() and abs(s.Volume - p000_info["Volume"]) < 1e-4 and abs(s.Area - p000_info["Area"]) < 1e-3:
                orig_p000_ref = s.copy()
                break
    assert orig_p000_ref is not None
    model_ref = build_c14_upright({"x_c": 180.0})
    p000_expected = orig_p000_ref.cut(model_ref["mount_cut"]).removeSplitter()
    p000_actual = doc.getObject("PSU_FLEX_500W_P000").Shape
    # Symmetric difference volume via cut volumes:
    sd1 = p000_actual.cut(p000_expected)
    sd2 = p000_expected.cut(p000_actual)
    sd_vol = (sum(s.Volume for s in sd1.Solids) if not sd1.isNull() else 0.0) + (sum(s.Volume for s in sd2.Solids) if not sd2.isNull() else 0.0)
    report["p000_restore_and_new_hole_check"] = {
        "symmetric_diff_volume_mm3": round(sd_vol, 6),
        "original_volume_mm3": round(orig_p000_ref.Volume, 4),
        "current_volume_mm3": round(p000_actual.Volume, 4),
        "removed_from_original_mm3": round(orig_p000_ref.Volume - p000_actual.Volume, 4),
        "old_v1_hole_fully_restored": sd_vol < 1e-3,
    }
    check("p000_equals_original_minus_only_new_hole", sd_vol < 1e-3, report["p000_restore_and_new_hole_check"])

    fb = doc.getObject("IEC_C14_Shroud_Body")
    fbl = doc.getObject("IEC_C14_Blades_3")
    check("new_body_exists_in_root", fb is not None and fb in root.Group)
    check("new_blades_exists_in_root", fbl is not None and fbl in root.Group)

    new_feats_check = {}
    for key, o, exp_col, exp_solids, exp_label in [
        ("IEC_C14_Shroud_Body", fb, (0.10, 0.10, 0.11), 1, "IEC 60320 C14 \u6807\u51c6\u54c1\u5b57\u63d2\u5ea7\u62a4\u6846"),
        ("IEC_C14_Blades_3", fbl, (0.78, 0.79, 0.82), 3, "IEC C14 \u6807\u51c6\u4e09\u63d2\u811a\uff08L/N/E\uff09"),
    ]:
        col_raw = [float(x) for x in o.BaseColor[:3]] if "BaseColor" in o.PropertiesList else None
        col = [round(x, 5) for x in col_raw] if col_raw is not None else None
        col_ok = col_raw is not None and max(abs(a - b) for a, b in zip(col_raw, exp_col)) <= (1.0 / 255.0 + 1e-6)
        d = {
            "Name": o.Name,
            "Label": o.Label,
            "Label_expected": exp_label,
            "Label_matches_expected": o.Label == exp_label,
            "Label_readback_utf8": json.dumps(o.Label, ensure_ascii=True),
            "Visibility": bool(o.Visibility),
            "BaseColor_target_nominal": list(exp_col),
            "BaseColor": col,
            "BaseColor_full": [float(x) for x in o.BaseColor] if "BaseColor" in o.PropertiesList else None,
            "Placement_identity": is_identity(o.Placement),
            "isValid": bool(o.Shape.isValid()),
            "all_solids_valid": all(s.isValid() for s in o.Shape.Solids),
            "Solids": len(o.Shape.Solids),
            "Volume_mm3": round(float(o.Shape.Volume), 4),
            "bbox": bbox_list(o.Shape),
            "YMax_le_195_15": o.Shape.BoundBox.YMax <= 195.15,
            "in_ComponentRoot_Group": o in root.Group,
        }
        d["pass"] = bool(
            d["Label_matches_expected"] and d["Visibility"] and col_ok and d["isValid"] and d["all_solids_valid"]
            and d["Solids"] == exp_solids and d["in_ComponentRoot_Group"] and d["Placement_identity"] and d["YMax_le_195_15"]
        )
        new_feats_check[key] = d
        check(f"new_feature_{key}", d["pass"], d if not d["pass"] else None)

    all_pf = [o for o in doc.Objects if o.TypeId == "Part::Feature"]
    outside_root = [o.Name for o in all_pf if o not in root.Group]
    hidden_feats = [o.Name for o in root.Group if o.TypeId == "Part::Feature" and not bool(o.Visibility)]
    all_valid_all = all(o.Shape is not None and not o.Shape.isNull() and o.Shape.isValid() for o in root.Group if o.TypeId == "Part::Feature")
    all_bc = all("BaseColor" in o.PropertiesList for o in root.Group if o.TypeId == "Part::Feature")
    report["component_overall_check"] = {
        "part_feature_count_total": len(all_pf),
        "group_feature_count": sum(1 for o in root.Group if o.TypeId == "Part::Feature"),
        "part_features_outside_root": outside_root,
        "hidden_group_features": hidden_feats,
        "all_group_shapes_valid": bool(all_valid_all),
        "all_group_have_BaseColor": bool(all_bc),
    }
    check("no_part_features_outside_root", len(outside_root) == 0)
    check("no_hidden_group_features", len(hidden_feats) == 0)
    check("all_group_shapes_valid", all_valid_all)
    check("all_group_have_BaseColor", all_bc)
    check("all_C14_YMax_le_195_15", max(fb.Shape.BoundBox.YMax, fbl.Shape.BoundBox.YMax) <= 195.15)

    # Pin identification by position: E has highest Z CoM (75.95); N lower X (173.0), L higher X (187.0)
    sols = list(fbl.Shape.Solids)
    e_sol = max(sols, key=lambda s: s.CenterOfMass.z)
    rest = [s for s in sols if s is not e_sol]
    rest = sorted(sols, key=lambda s: (round(s.CenterOfMass.z, 3), s.CenterOfMass.x))
    ln_pair = [s for s in sols if abs(s.CenterOfMass.z - 71.95) < 1.0]
    ln_pair = sorted(ln_pair, key=lambda s: s.CenterOfMass.x)
    n_sol, l_sol = ln_pair[0], ln_pair[1]

    def pin_info(sol, role):
        com = sol.CenterOfMass
        b = sol.BoundBox
        ws = sol.slice(App.Vector(0, 1, 0), 185.0)
        cb = Part.Compound(ws).BoundBox if ws else b
        return {
            "role": role,
            "center_of_mass": [round(com.x, 5), round(com.y, 5), round(com.z, 5)],
            "bbox": bbox_list(sol),
            "cross_section_at_Y185_mm": {"thickness_along_X": round(cb.XLength, 5), "height_along_Z": round(cb.ZLength, 5)},
            "axial_length_from_floor_mm": round(b.YLength, 5),
            "y_min": round(b.YMin, 5),
            "tip_y": round(b.YMax, 5),
            "isValid": bool(sol.isValid()),
        }

    pins_meas = {"N": pin_info(n_sol, "N"), "L": pin_info(l_sol, "L"), "E": pin_info(e_sol, "E")}
    ln_pitch_x = abs(l_sol.CenterOfMass.x - n_sol.CenterOfMass.x)
    ln_same_z_diff = abs(l_sol.CenterOfMass.z - n_sol.CenterOfMass.z)
    ln_mid_x = 0.5 * (l_sol.CenterOfMass.x + n_sol.CenterOfMass.x)
    ln_line_z = 0.5 * (l_sol.CenterOfMass.z + n_sol.CenterOfMass.z)
    e_vert_off_z = e_sol.CenterOfMass.z - ln_line_z
    e_x_minus_ln_mid_x = abs(e_sol.CenterOfMass.x - ln_mid_x)

    geom_checks = {
        "orientation": "upright pin (1 above, 2 below): E top-center, N bottom-left, L bottom-right; u->+X, v->+Z, w->+Y",
        "ln_pitch_along_X_measured_mm": round(ln_pitch_x, 5),
        "ln_same_z_diff_mm": round(ln_same_z_diff, 5),
        "earth_offset_from_LN_line_along_Z_measured_mm": round(e_vert_off_z, 5),
        "earth_X_minus_LN_mid_X_mm": round(e_x_minus_ln_mid_x, 5),
        "pins": pins_meas,
        "shroud_mouth_Y_lip_measured_mm": round(fb.Shape.BoundBox.YMax, 5),
        "shroud_body_YMin_mm": round(fb.Shape.BoundBox.YMin, 5),
        "max_YMax_over_all_C14_features_mm": round(max(fb.Shape.BoundBox.YMax, fbl.Shape.BoundBox.YMax), 5),
    }
    check("pin_cross_section_X2_Z4", all(
        abs(p["cross_section_at_Y185_mm"]["thickness_along_X"] - 2.0) < 1e-3 and abs(p["cross_section_at_Y185_mm"]["height_along_Z"] - 4.0) < 1e-3
        for p in pins_meas.values()
    ), pins_meas)
    check("ln_pitch_X_14mm", abs(ln_pitch_x - 14.0) < 1e-3 and ln_same_z_diff < 1e-3, [ln_pitch_x, ln_same_z_diff])
    check("earth_offset_Z_4mm_and_X_centered", abs(e_vert_off_z - 4.0) < 1e-3 and e_x_minus_ln_mid_x < 1e-3, [e_vert_off_z, e_x_minus_ln_mid_x])
    check("pin_lengths_12_12_15", abs(pins_meas["N"]["axial_length_from_floor_mm"] - 12.0) < 1e-3 and abs(pins_meas["L"]["axial_length_from_floor_mm"] - 12.0) < 1e-3 and abs(pins_meas["E"]["axial_length_from_floor_mm"] - 15.0) < 1e-3)
    check("pins_positions_exact", abs(n_sol.CenterOfMass.x - 173.0) < 1e-3 and abs(l_sol.CenterOfMass.x - 187.0) < 1e-3 and abs(e_sol.CenterOfMass.x - 180.0) < 1e-3 and abs(n_sol.CenterOfMass.z - 71.95) < 1e-3 and abs(e_sol.CenterOfMass.z - 75.95) < 1e-3)

    # Inner cavity opening cross-section at Y=194.0 (straight wall below mouth funnel)
    wires = fb.Shape.slice(App.Vector(0, 1, 0), 194.0)
    wire_areas = []
    for w in wires:
        try:
            wire_areas.append((Part.Face(w).Area, w))
        except Exception:
            pass
    wire_areas.sort(key=lambda t: t[0])
    inner_wire = wire_areas[0][1]
    ib = inner_wire.BoundBox
    opening = {
        "bbox": [round(ib.XMin, 4), round(ib.YMin, 4), round(ib.ZMin, 4), round(ib.XMax, 4), round(ib.YMax, 4), round(ib.ZMax, 4)],
        "width_X_mm": round(ib.XLength, 4),
        "height_Z_mm": round(ib.ZLength, 4),
        "window_X": [167.75, 192.25],
        "window_Z": [58.2, 89.7],
        "margin_to_window_X_min_mm": round(ib.XMin - 167.75, 4),
        "margin_to_window_X_max_mm": round(192.25 - ib.XMax, 4),
        "margin_to_window_Z_min_mm": round(ib.ZMin - 58.2, 4),
        "margin_to_window_Z_max_mm": round(89.7 - ib.ZMax, 4),
    }
    opening["fully_inside_case_window"] = (
        opening["margin_to_window_X_min_mm"] > 0 and opening["margin_to_window_X_max_mm"] > 0
        and opening["margin_to_window_Z_min_mm"] > 0 and opening["margin_to_window_Z_max_mm"] > 0
    )

    # Sight-line prism from inner cavity opening at Y=194 out through PSU hole and case window to Y=201
    sight_prism = Part.Face(inner_wire).extrude(App.Vector(0.0, 7.0, 0.0))
    w_tmp = WorldObstacles()
    cf_sight_block = 0.0
    for i, k in enumerate(w_tmp.keys):
        if k == "Case_Frame":
            cf_sight_block += common_vol(sight_prism, w_tmp.solids[i])
    p000_sight_block = common_vol(sight_prism, doc.getObject("PSU_FLEX_500W_P000").Shape)
    body_sight_block = common_vol(sight_prism, fb.Shape)
    opening["sightline_prism_Y_194_to_201_block_vol_mm3"] = {
        "Case_Frame": round(cf_sight_block, 6),
        "P000_psu_rear_wall": round(p000_sight_block, 6),
        "C14_shroud_body": round(body_sight_block, 6),
    }
    geom_checks["inner_cavity_opening_and_window_visibility"] = opening
    check("inner_opening_24x16_exact", abs(ib.XLength - 24.0) < 1e-3 and abs(ib.ZLength - 16.0) < 1e-3, opening)
    check("inner_opening_fully_inside_window_no_clip", opening["fully_inside_case_window"], opening)
    check("sightline_through_window_unobstructed", cf_sight_block < 1e-5 and p000_sight_block < 1e-5 and body_sight_block < 1e-5, opening["sightline_prism_Y_194_to_201_block_vol_mm3"])

    # Cavity depth 17 mm floor probe at point away from pins: X=180, Z=68.0 (inner cavity bottom flat 65.95, N pin bottom 69.95 -> Z=68.0 clear of pins)
    y_floor_exp = 178.10
    b_below = Part.makeBox(0.4, 0.1, 0.4, App.Vector(180.0 - 0.2, y_floor_exp - 0.25, 68.0 - 0.2))
    b_above = Part.makeBox(0.4, 0.1, 0.4, App.Vector(180.0 - 0.2, y_floor_exp + 0.15, 68.0 - 0.2))
    v_below = common_vol(fb.Shape, b_below)
    v_above = common_vol(fb.Shape, b_above)
    geom_checks["cavity_floor_17mm_probe"] = {
        "expected_floor_y": y_floor_exp,
        "probe_at_xz": [180.0, 68.0],
        "solid_vol_below_floor": round(v_below, 5),
        "solid_vol_above_floor_in_cavity": round(v_above, 5),
    }
    check("cavity_depth_17mm_floor_verified", abs(v_below - 0.016) < 1e-4 and v_above < 1e-6, [v_below, v_above])

    report["measured_standard_geometry"] = geom_checks

    # Overlap verification (w.check + direct OCCT common without ignores)
    other_psu_world = [o.Shape for o in root.Group if o not in (fb, fbl) and o.TypeId == "Part::Feature"]
    w = w_tmp
    w_combined = w.check(
        [fb.Shape, fbl.Shape],
        ignore_keys={"PSU_Power_Cables", "PSU_FLEX_500W"},
        ignore_bboxes=IGNORE_BBOXES,
        extra_solids={"OTHER_PSU_PARTS": other_psu_world},
    )
    new_solids_all = list(fb.Shape.Solids) + list(fbl.Shape.Solids)
    cf_direct = 0.0
    for i, k in enumerate(w.keys):
        if k == "Case_Frame":
            for ns in new_solids_all:
                cf_direct += common_vol(ns, w.solids[i])
    other_psu_direct = 0.0
    other_psu_hits = []
    for o in root.Group:
        if o.Name in ("IEC_C14_Shroud_Body", "IEC_C14_Blades_3") or o.TypeId != "Part::Feature":
            continue
        for sol in o.Shape.Solids:
            for si, ns in enumerate(new_solids_all):
                v = common_vol(ns, sol)
                if v > 1e-6:
                    other_psu_direct += v
                    other_psu_hits.append({"other": o.Name, "new_idx": si, "vol": round(v, 5)})

    body_blades_ov = common_vol(fb.Shape, fbl.Shape)
    blades_pair_ov = 0.0
    bsols = list(fbl.Shape.Solids)
    for i in range(len(bsols)):
        for j in range(i + 1, len(bsols)):
            blades_pair_ov += common_vol(bsols[i], bsols[j])
    dists = {}
    for label_s, sol in (("N", n_sol), ("L", l_sol), ("E", e_sol)):
        dists[label_s] = round(sol.distToShape(fb.Shape)[0], 6)

    arr_o = w.arr
    omask_ig = np.ones(len(w.solids), dtype=bool)
    for ib_ in IGNORE_BBOXES:
        x0, y0, z0, x1, y1, z1 = ib_
        inside = (
            (arr_o[:, 0] >= x0 - 0.5) & (arr_o[:, 3] <= x1 + 0.5)
            & (arr_o[:, 1] >= y0 - 0.5) & (arr_o[:, 4] <= y1 + 0.5)
            & (arr_o[:, 2] >= z0 - 0.5) & (arr_o[:, 5] <= z1 + 0.5)
        )
        omask_ig &= ~inside
    masked_indices = [{"key": str(w.keys[i]), "label_ascii": w.labels[i].encode("unicode_escape").decode("ascii"), "bbox": [round(float(v), 3) for v in arr_o[i]]} for i in np.nonzero(~omask_ig)[0].tolist()]

    report["overlap_verification"] = {
        "w_check_combined": w_combined,
        "by_key_has_Case_Frame": "Case_Frame" in w_combined["by_key"],
        "direct_case_frame_overlap_vol_no_ignores": round(cf_direct, 6),
        "direct_other_psu_overlap_vol_no_ignores": round(other_psu_direct, 6),
        "direct_other_psu_hits": other_psu_hits,
        "blades_vs_shroud_body_common_vol": round(body_blades_ov, 6),
        "blades_pairwise_common_vol": round(blades_pair_ov, 6),
        "blade_to_shroud_body_distToShape_mm": dists,
        "ignore_bboxes_masked_flat_world_solids": masked_indices,
        "ignore_keys_used": ["PSU_Power_Cables", "PSU_FLEX_500W"],
        "ignore_bboxes_used": IGNORE_BBOXES,
    }
    check("w_check_total_vol_zero", w_combined["total_vol"] == 0.0, w_combined)
    check("Case_Frame_not_in_by_key", "Case_Frame" not in w_combined["by_key"])
    check("direct_case_frame_zero", cf_direct == 0.0)
    check("direct_other_psu_zero", other_psu_direct == 0.0, other_psu_hits)
    check("blades_vs_body_common_zero", body_blades_ov < 1e-6 and blades_pair_ov < 1e-6, [body_blades_ov, blades_pair_ov])
    check("blades_touching_floor_dist0", all(v < 1e-5 for v in dists.values()), dists)
    check("ignore_bboxes_mask_no_Case_Frame", all(m["key"] != "Case_Frame" for m in masked_indices), masked_indices)

    p015 = doc.getObject("PSU_FLEX_500W_P015")
    report["p015_screw_solids_bbox"] = [bbox_list(s) for s in p015.Shape.Solids] if p015 else []

    sources_text = None
    if os.path.exists(SOURCES_MD):
        with open(SOURCES_MD, encoding="utf-8") as f:
            sources_text = f.read()
    report["iec_standard_reference"] = {
        "adopted_dimensions": meta["adopted_dimensions"],
        "source_urls": meta["source_urls"],
        "local_reference_files": meta["local_reference_files"],
        "sources_md_present": sources_text is not None,
        "sources_md_consistency_notes": meta["sources_md_consistency_notes"],
        "sources_md_excerpt": sources_text[:12000] if sources_text else None,
    }
    report["orientation"] = {
        "rotation_about_Y_deg": 0.0,
        "rotation_description": meta["rotation_description"],
        "pin_centers_world_mm": meta["pin_centers_world_mm"],
        "pin_labels_world": meta["pin_labels_world"],
    }
    report["mounting_fit"] = {
        "case_rear_wall_Y": [195.2, 200.0],
        "case_window_X": [167.75, 192.25],
        "case_window_Z": [58.2, 89.7],
        "shroud_mouth_Y_lip": 195.10,
        "shroud_cavity_floor_Y": 178.10,
        "body_back_Y": 174.0,
        "c14_outer_shroud_XZ_bbox": [166.0, 63.95, 194.0, 83.95],
        "c14_all_YMax_limit": 195.15,
        "c14_actual_max_YMax": round(max(fb.Shape.BoundBox.YMax, fbl.Shape.BoundBox.YMax), 4),
        "p000_cutout_note": meta["p000_cutout_note"],
    }
    report["shroud_body_bbox_world"] = bbox_list(fb.Shape)
    report["blades_compound_bbox_world"] = bbox_list(fbl.Shape)
    report["preserved_features_check"] = preserved_checks
    report["new_features_check"] = new_feats_check
    report["pass"] = len(failures) == 0
    report["failures"] = failures

    os.makedirs(os.path.dirname(REPORT_OUT), exist_ok=True)
    with open(REPORT_OUT, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
    os._exit(0 if report["pass"] else 1)


try:
    main()
except Exception:
    err = {"pass": False, "error": traceback.format_exc()}
    os.makedirs(os.path.dirname(REPORT_OUT), exist_ok=True)
    with open(REPORT_OUT, "w", encoding="utf-8") as f:
        json.dump(err, f, indent=2)
    os._exit(1)
