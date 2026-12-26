import sys
sys.dont_write_bytecode = True
import os
import json
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, r"C:/Users/pqcmm/AppData/Local/Temp/itx200_fix_kit")

REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
FCSTD = os.path.join(REPO, "cad", "components", "verified_parts", "PSU_FLEX_500W.FCStd")
SNAP = os.path.join(HERE, "before_snapshot.json")
META_JSON = os.path.join(HERE, "report_meta.json")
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
    from world_overlap_helper import WorldObstacles

    with open(SNAP, encoding="utf-8") as f:
        snap = json.load(f)

    doc = App.openDocument(FCSTD)
    root = doc.getObject("ComponentRoot")

    report = {}
    failures = []

    def check(name, cond, detail=None):
        ok = bool(cond)
        if not ok:
            failures.append({"check": name, "detail": detail})
        return ok

    check("ComponentRoot_exists", root is not None)
    check("ComponentKey_preserved", root.ComponentKey == "PSU_FLEX_500W", root.ComponentKey)
    check("ComponentRoot_placement_identity", is_identity(root.Placement), str(root.Placement))

    group_names = [o.Name for o in root.Group]
    check("P003_removed", doc.getObject("PSU_FLEX_500W_P003") is None and "PSU_FLEX_500W_P003" not in group_names)
    check("P004_removed", doc.getObject("PSU_FLEX_500W_P004") is None and "PSU_FLEX_500W_P004" not in group_names)

    # Snapshot comparison for all preserved features
    before_map = {d["Name"]: d for d in snap["features"]}
    preserved_checks = {}
    for name, b in before_map.items():
        if name in ("PSU_FLEX_500W_P003", "PSU_FLEX_500W_P004"):
            continue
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
        entry["TypeId_same"] = o.TypeId == b["TypeId"]
        q_dot = abs(sum(a * c for a, c in zip(list(o.Placement.Rotation.Q), b["Placement_Q"])))
        entry["Placement_same"] = (
            (o.Placement.Base - App.Vector(*b["Placement_Base"])).Length < 1e-7
            and (abs(o.Placement.Rotation.Angle) < 1e-7 or abs(q_dot - 1.0) < 1e-7)
        )
        entry["BaseColor_same"] = True
        if b["BaseColor"] is not None and "BaseColor" in o.PropertiesList:
            ac = [float(x) for x in o.BaseColor]
            entry["BaseColor_same"] = max(abs(x - y) for x, y in zip(ac, b["BaseColor"])) < 1e-5
        entry["bbox_now"] = bbox_list(o.Shape)
        entry["bbox_diff_max"] = round(max(abs(a - c) for a, c in zip(entry["bbox_now"], b["bbox"])), 6)
        entry["volume_before"] = round(b["Volume"], 4)
        entry["volume_after"] = round(float(o.Shape.Volume), 4)
        entry["solids_before"] = b["Solids"]
        entry["solids_after"] = len(o.Shape.Solids)
        entry["faces_before"] = b["Faces"]
        entry["faces_after"] = len(o.Shape.Faces)

        common_ok = (
            entry["in_root_group"] and entry["isValid"] and entry["Visibility"]
            and entry["has_BaseColor"] and entry["Label_same"] and entry["TypeId_same"]
            and entry["Placement_same"] and entry["BaseColor_same"]
            and entry["bbox_diff_max"] < 1e-4 and entry["solids_before"] == entry["solids_after"]
        )
        if name == "PSU_FLEX_500W_P000":
            entry["expected_mod"] = "rear wall mounting hole cut for C14 pass-through (explicitly allowed)"
            entry["volume_removed_mm3"] = round(b["Volume"] - float(o.Shape.Volume), 4)
            entry["pass"] = bool(common_ok and entry["solids_after"] == 1 and entry["volume_removed_mm3"] > 100.0)
        else:
            entry["expected_mod"] = "unchanged"
            entry["area_diff"] = round(abs(float(o.Shape.Area) - b["Area"]), 5)
            entry["volume_diff"] = round(abs(float(o.Shape.Volume) - b["Volume"]), 5)
            entry["pass"] = bool(common_ok and entry["area_diff"] < 1e-3 and entry["volume_diff"] < 1e-4 and entry["faces_before"] == entry["faces_after"])
        preserved_checks[name] = entry
        check(f"preserved_{name}", entry["pass"], {k: v for k, v in entry.items() if k != "pass"} if not entry["pass"] else None)

    # New features checks
    fb = doc.getObject("IEC_C14_Shroud_Body")
    fbl = doc.getObject("IEC_C14_Blades_3")
    check("new_body_exists_in_root", fb is not None and fb in root.Group)
    check("new_blades_exists_in_root", fbl is not None and fbl in root.Group)
    if fb is None or fbl is None:
        report["failures"] = failures
        report["pass"] = False
        os.makedirs(os.path.dirname(REPORT_OUT), exist_ok=True)
        with open(REPORT_OUT, "w", encoding="utf-8") as f:
            json.dump(report, f, indent=2, ensure_ascii=False)
        os._exit(1)

    new_feats_check = {}
    for key, o, exp_col, exp_solids, exp_label in [
        ("IEC_C14_Shroud_Body", fb, (0.10, 0.10, 0.11), 1, "IEC 60320 C14 \u6807\u51c6\u54c1\u5b57\u63d2\u5ea7\u62a4\u6846"),
        ("IEC_C14_Blades_3", fbl, (0.78, 0.79, 0.82), 3, "IEC C14 \u6807\u51c6\u4e09\u63d2\u811a\uff08L/N/E\uff09"),
    ]:
        col_raw = [float(x) for x in o.BaseColor[:3]] if "BaseColor" in o.PropertiesList else None
        col = [round(x, 5) for x in col_raw] if col_raw is not None else None
        # App::PropertyColor serializes at 8-bit per channel on document save (value -> round(v*255)/255)
        col_ok = col_raw is not None and max(abs(a - b) for a, b in zip(col_raw, exp_col)) <= (1.0 / 255.0 + 1e-6)
        d = {
            "Name": o.Name,
            "Label": o.Label,
            "Label_expected": exp_label,
            "Label_matches_expected": o.Label == exp_label,
            "Visibility": bool(o.Visibility),
            "BaseColor_target_nominal": list(exp_col),
            "BaseColor": col,
            "BaseColor_full": [float(x) for x in o.BaseColor] if "BaseColor" in o.PropertiesList else None,
            "BaseColor_8bit_quantized_matches_target": col_ok,
            "Placement_identity": is_identity(o.Placement),
            "isValid": bool(o.Shape.isValid()),
            "Solids": len(o.Shape.Solids),
            "Volume_mm3": round(float(o.Shape.Volume), 4),
            "bbox": bbox_list(o.Shape),
            "in_ComponentRoot_Group": o in root.Group,
        }
        d["pass"] = bool(
            d["Label"] == exp_label and d["Visibility"] and col_ok and d["isValid"]
            and d["Solids"] == exp_solids and d["in_ComponentRoot_Group"] and d["Placement_identity"]
        )
        new_feats_check[key] = d
        check(f"new_feature_{key}", d["pass"], d if not d["pass"] else None)

    # All Part::Feature inside root group, none outside/hidden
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
    check("no_part_features_outside_root", len(outside_root) == 0, outside_root)
    check("no_hidden_group_features", len(hidden_feats) == 0, hidden_feats)
    check("all_group_shapes_valid", all_valid_all)
    check("all_group_have_BaseColor", all_bc)

    # Geometric standard measurements on reloaded shapes
    sols = list(fbl.Shape.Solids)
    for s in sols:
        pass
    # Earth pin has X center ~178 (smallest X CoM); L and N share X ~182
    sols_sorted_x = sorted(sols, key=lambda s: s.CenterOfMass.x)
    e_sol = sols_sorted_x[0]
    ln_sols = sorted(sols_sorted_x[1:], key=lambda s: s.CenterOfMass.z)
    l_sol, n_sol = ln_sols[0], ln_sols[1]

    def pin_info(sol, role):
        com = sol.CenterOfMass
        b = sol.BoundBox
        ws = sol.slice(App.Vector(0, 1, 0), 190.0)
        cb = Part.Compound(ws).BoundBox if ws else b
        return {
            "role": role,
            "center_of_mass": [round(com.x, 5), round(com.y, 5), round(com.z, 5)],
            "bbox": bbox_list(sol),
            "cross_section_at_Y190_mm": {"along_X": round(cb.XLength, 5), "along_Z": round(cb.ZLength, 5)},
            "axial_length_from_floor_mm": round(b.YLength, 5),
            "y_min": round(b.YMin, 5),
            "tip_y": round(b.YMax, 5),
            "isValid": bool(sol.isValid()),
        }

    pins_meas = {
        "L": pin_info(l_sol, "L"),
        "N": pin_info(n_sol, "N"),
        "E": pin_info(e_sol, "E"),
    }
    ln_pitch_meas = abs(n_sol.CenterOfMass.z - l_sol.CenterOfMass.z)
    ln_mid_x = 0.5 * (l_sol.CenterOfMass.x + n_sol.CenterOfMass.x)
    ln_mid_z = 0.5 * (l_sol.CenterOfMass.z + n_sol.CenterOfMass.z)
    earth_perp_off = abs(ln_mid_x - e_sol.CenterOfMass.x)
    earth_along_off = abs(ln_mid_z - e_sol.CenterOfMass.z)
    y_front = fb.Shape.BoundBox.YMax

    geom_checks = {
        "pin_cross_section_target": {"along_X_mm": 4.0, "along_Z_mm": 2.0, "note": "4.0 mm along earth-offset direction (world X here), 2.0 mm along L-N direction (world Z here); all 3 blades parallel"},
        "ln_pitch_measured_mm": round(ln_pitch_meas, 5),
        "earth_perp_offset_from_LN_line_measured_mm": round(earth_perp_off, 5),
        "earth_offset_along_LN_from_midpoint_measured_mm": round(earth_along_off, 5),
        "pins": pins_meas,
        "shroud_front_y_measured_mm": round(y_front, 5),
        "ln_pin_recess_from_front_mm": round(y_front - pins_meas["L"]["tip_y"], 5),
        "earth_pin_recess_from_front_mm": round(y_front - pins_meas["E"]["tip_y"], 5),
    }
    check("pin_cross_sections_4x2", all(
        abs(p["cross_section_at_Y190_mm"]["along_X"] - 4.0) < 1e-3 and abs(p["cross_section_at_Y190_mm"]["along_Z"] - 2.0) < 1e-3
        for p in pins_meas.values()
    ), pins_meas)
    check("ln_pitch_14mm", abs(ln_pitch_meas - 14.0) < 1e-3, ln_pitch_meas)
    check("earth_offset_4mm", abs(earth_perp_off - 4.0) < 1e-3 and earth_along_off < 1e-3, [earth_perp_off, earth_along_off])
    check("ln_pin_length_12mm", abs(pins_meas["L"]["axial_length_from_floor_mm"] - 12.0) < 1e-3 and abs(pins_meas["N"]["axial_length_from_floor_mm"] - 12.0) < 1e-3)
    check("earth_pin_length_15mm", abs(pins_meas["E"]["axial_length_from_floor_mm"] - 15.0) < 1e-3)
    check("shroud_front_y_200_5", abs(y_front - 200.5) < 1e-4, y_front)

    # Verify cavity floor depth = 17.0 mm via material probes inside cavity away from pins (point X=185.5, Z=73.95)
    y_floor_expected = y_front - 17.0
    probe_xy_x, probe_z = 185.5, 73.95
    b_below = Part.makeBox(0.4, 0.1, 0.4, App.Vector(probe_xy_x - 0.2, y_floor_expected - 0.25, probe_z - 0.2))
    b_above = Part.makeBox(0.4, 0.1, 0.4, App.Vector(probe_xy_x - 0.2, y_floor_expected + 0.15, probe_z - 0.2))
    v_below = common_vol(fb.Shape, b_below)
    v_above = common_vol(fb.Shape, b_above)
    geom_checks["cavity_floor_depth_check"] = {
        "expected_depth_mm": 17.0,
        "expected_floor_y": y_floor_expected,
        "probe_point_xz": [probe_xy_x, probe_z],
        "solid_vol_below_floor_probe": round(v_below, 5),
        "solid_vol_above_floor_probe": round(v_above, 5),
    }
    check("cavity_depth_17mm_floor_verified", abs(v_below - 0.016) < 1e-4 and v_above < 1e-6, [v_below, v_above])

    # Window pass-through check for Y in [195.2, 200.0]
    slab = Part.makeBox(200.0, 4.8, 200.0, App.Vector(100.0, 195.2, 0.0))
    pass_shapes = []
    for sh in [fb.Shape, fbl.Shape]:
        c = sh.common(slab)
        if not c.isNull() and c.Solids:
            pass_shapes.extend(list(c.Solids))
    pb = Part.Compound(pass_shapes).BoundBox
    win_clear = {
        "window_x": [167.75, 192.25],
        "window_z": [58.2, 89.7],
        "passthrough_bbox_y_195_2_to_200": bbox_list(Part.Compound(pass_shapes)),
        "margin_to_window_x_min_mm": round(pb.XMin - 167.75, 4),
        "margin_to_window_x_max_mm": round(192.25 - pb.XMax, 4),
        "margin_to_window_z_min_mm": round(pb.ZMin - 58.2, 4),
        "margin_to_window_z_max_mm": round(89.7 - pb.ZMax, 4),
    }
    geom_checks["case_window_fit"] = win_clear
    check("window_clearance_ge_0_3mm", min(win_clear["margin_to_window_x_min_mm"], win_clear["margin_to_window_x_max_mm"], win_clear["margin_to_window_z_min_mm"], win_clear["margin_to_window_z_max_mm"]) >= 0.3, win_clear)

    report["measured_standard_geometry"] = geom_checks

    # World overlap checks with shared helper
    other_psu_world = []
    for o in root.Group:
        if o.Name in ("IEC_C14_Shroud_Body", "IEC_C14_Blades_3"):
            continue
        if o.TypeId == "Part::Feature" and o.Shape and not o.Shape.isNull():
            other_psu_world.append(o.Shape)

    w = WorldObstacles()
    w_combined = w.check(
        [fb.Shape, fbl.Shape],
        ignore_keys={"PSU_Power_Cables", "PSU_FLEX_500W"},
        ignore_bboxes=IGNORE_BBOXES,
        extra_solids={"OTHER_PSU_PARTS": other_psu_world},
    )
    w_body_only = w.check(
        [fb.Shape],
        ignore_keys={"PSU_Power_Cables", "PSU_FLEX_500W"},
        ignore_bboxes=IGNORE_BBOXES,
        extra_solids={"OTHER_PSU_PARTS": other_psu_world},
    )
    w_blades_only = w.check(
        [fbl.Shape],
        ignore_keys={"PSU_Power_Cables", "PSU_FLEX_500W"},
        ignore_bboxes=IGNORE_BBOXES,
        extra_solids={"OTHER_PSU_PARTS": other_psu_world},
    )

    # Audit which flat_world solids were excluded by ignore_bboxes (sanity check P015 / Case_Frame not relied upon)
    import numpy as np
    arr_o = w.arr
    masked_indices = []
    omask_ig = np.ones(len(w.solids), dtype=bool)
    for ib in IGNORE_BBOXES:
        x0, y0, z0, x1, y1, z1 = ib
        inside = (
            (arr_o[:, 0] >= x0 - 0.5) & (arr_o[:, 3] <= x1 + 0.5)
            & (arr_o[:, 1] >= y0 - 0.5) & (arr_o[:, 4] <= y1 + 0.5)
            & (arr_o[:, 2] >= z0 - 0.5) & (arr_o[:, 5] <= z1 + 0.5)
        )
        omask_ig &= ~inside
    for i in np.nonzero(~omask_ig)[0].tolist():
        masked_indices.append({"key": str(w.keys[i]), "label": w.labels[i], "bbox": [round(float(v), 3) for v in arr_o[i]]})

    # Direct exact checks without any ignore_bboxes/ignore_keys
    new_solids_all = list(fb.Shape.Solids) + list(fbl.Shape.Solids)
    case_frame_direct_vol = 0.0
    case_frame_direct_pairs = []
    for i, k in enumerate(w.keys):
        if k == "Case_Frame":
            for si, ns in enumerate(new_solids_all):
                b1, b2 = ns.BoundBox, w.solids[i].BoundBox
                if b1.XMax <= b2.XMin or b2.XMax <= b1.XMin or b1.YMax <= b2.YMin or b2.YMax <= b1.YMin or b1.ZMax <= b2.ZMin or b2.ZMax <= b1.ZMin:
                    continue
                v = common_vol(ns, w.solids[i])
                if v > 1e-6:
                    case_frame_direct_vol += v
                    case_frame_direct_pairs.append({"new_idx": si, "vol": round(v, 5), "other_bbox": bbox_list(w.solids[i])})

    other_psu_direct_vol = 0.0
    other_psu_direct_hits = []
    for o in root.Group:
        if o.Name in ("IEC_C14_Shroud_Body", "IEC_C14_Blades_3"):
            continue
        if o.TypeId == "Part::Feature" and o.Shape and not o.Shape.isNull():
            for sol in o.Shape.Solids:
                for si, ns in enumerate(new_solids_all):
                    v = common_vol(ns, sol)
                    if v > 1e-6:
                        other_psu_direct_vol += v
                        other_psu_direct_hits.append({"other": o.Name, "new_idx": si, "vol": round(v, 5)})

    # Pairwise among new C14 solids themselves
    new_self_ov = 0.0
    for i in range(len(new_solids_all)):
        for j in range(i + 1, len(new_solids_all)):
            new_self_ov += common_vol(new_solids_all[i], new_solids_all[j])

    report["overlap_verification"] = {
        "w_check_combined": w_combined,
        "w_check_body_only_total_vol": w_body_only["total_vol"],
        "w_check_blades_only_total_vol": w_blades_only["total_vol"],
        "by_key_has_Case_Frame": "Case_Frame" in w_combined["by_key"],
        "direct_case_frame_overlap_vol_no_ignores": round(case_frame_direct_vol, 6),
        "direct_case_frame_pairs": case_frame_direct_pairs,
        "direct_other_psu_overlap_vol": round(other_psu_direct_vol, 6),
        "direct_other_psu_hits": other_psu_direct_hits,
        "new_c14_self_pairwise_overlap_vol": round(new_self_ov, 6),
        "ignore_bboxes_masked_flat_world_solids": masked_indices,
        "ignore_keys_used": ["PSU_Power_Cables", "PSU_FLEX_500W"],
        "ignore_bboxes_used": IGNORE_BBOXES,
    }

    check("w_check_total_vol_zero", w_combined["total_vol"] == 0.0, w_combined)
    check("Case_Frame_not_in_by_key", "Case_Frame" not in w_combined["by_key"])
    check("direct_case_frame_zero", case_frame_direct_vol == 0.0, case_frame_direct_pairs)
    check("direct_other_psu_zero", other_psu_direct_vol == 0.0, other_psu_direct_hits)
    check("new_c14_self_overlap_zero", new_self_ov < 1e-5, new_self_ov)
    check("ignore_bboxes_mask_no_Case_Frame", all(m["key"] != "Case_Frame" for m in masked_indices), masked_indices)

    # P015 detailed solid info from reloaded doc
    p015 = doc.getObject("PSU_FLEX_500W_P015")
    p015_sols = []
    if p015 is not None:
        for i, s in enumerate(p015.Shape.Solids):
            p015_sols.append({"i": i, "bbox": bbox_list(s)})
    report["p015_screw_solids_bbox"] = p015_sols

    # SOURCES.md and metadata
    sources_text = None
    if os.path.exists(SOURCES_MD):
        with open(SOURCES_MD, encoding="utf-8") as f:
            sources_text = f.read()
    meta = {}
    if os.path.exists(META_JSON):
        with open(META_JSON, encoding="utf-8") as f:
            meta = json.load(f)

    report["iec_standard_reference"] = {
        "adopted_dimensions": meta.get("adopted_dimensions"),
        "source_urls": meta.get("source_urls"),
        "local_reference_files": meta.get("local_reference_files"),
        "sources_md_present": sources_text is not None,
        "sources_md_consistency_notes": meta.get("sources_md_consistency_notes"),
        "sources_md_excerpt": sources_text[:12000] if sources_text else None,
    }

    report["orientation"] = {
        "rotation_about_Y_deg": -90.0,
        "rotation_description": meta.get("rotation_description"),
        "pin_centers_world_mm": meta.get("pin_centers_world_mm"),
        "pin_labels_world": meta.get("pin_labels_world"),
    }
    report["mounting_fit"] = {
        "case_rear_wall_Y": [195.2, 200.0],
        "case_window_X": [167.75, 192.25],
        "case_window_Z": [58.2, 89.7],
        "psu_rear_wall_outer_Y": 195.2,
        "shroud_front_rim_Y": 200.5,
        "shroud_cavity_floor_Y": 183.5,
        "body_back_Y": 178.5,
        "bezel_Y": [200.10, 200.50],
        "bezel_outer_XZ": {"X": [167.4, 192.6], "Z": [58.70, 89.20], "fillet_r": 2.0},
        "p000_cutout_note": meta.get("p000_cutout_note"),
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
