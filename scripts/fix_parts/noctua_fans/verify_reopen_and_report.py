import sys
sys.dont_write_bytecode = True

import os
import json
import time
import math
import traceback

import FreeCAD as App
import Part

REPO = r"D:/Develop/Projects/computer cases/ITX200_AORUS_PROJECT"
WORK_DIR = r"C:/Users/pqcmm/AppData/Local/Temp/noctua_work"
TARGET_FCSTD = os.path.join(REPO, "cad", "components", "verified_parts", "Case_Fans_Noctua_8015.FCStd")
DERIVED_STEP = os.path.join(REPO, "cad", "components", "Noctua_NF_A8_15mm_from_official.STEP")
BUILD_PART_JSON = os.path.join(WORK_DIR, "build_report_part.json")
FINAL_REPORT_JSON = os.path.join(REPO, "references", "normal_assembly", "fix_noctua_fans_report.json")

ROOT_LABEL = "机箱双 80×15 猫扇风扇（Noctua 官方 NF-A8 STEP 轴向缩放 15mm）"
COMPONENT_KEY = "Case_Fans_Noctua_8015"
IGNORE_KEYS = {"Case_Fans_Noctua_8015", "PCIe_Riser_Assembly", "PSU_Power_Cables", "Memory_DDR4_Kit"}
EXPECTED_FEATURE_NAMES = [
    "NF_A8_Official_Frame_A",
    "NF_A8_Official_Frame_B",
    "NF_A8_Official_Impeller_A",
    "NF_A8_Official_Impeller_B",
    "NF_A8_Mount_Screws",
]
R_SHANK = 1.65
CASE_HOLES_YZ = [
    (23.75, 19.25), (95.25, 19.25), (23.75, 90.75), (95.25, 90.75),
    (104.75, 19.25), (176.25, 19.25), (104.75, 90.75), (176.25, 90.75),
]


def bb_dict(bb):
    return {
        "XMin": round(bb.XMin, 6), "XMax": round(bb.XMax, 6), "XLength": round(bb.XLength, 6),
        "YMin": round(bb.YMin, 6), "YMax": round(bb.YMax, 6), "YLength": round(bb.YLength, 6),
        "ZMin": round(bb.ZMin, 6), "ZMax": round(bb.ZMax, 6), "ZLength": round(bb.ZLength, 6),
    }


def mesh_bounds(shape, tol=0.02):
    pts, _ = shape.tessellate(tol)
    xs = [p.x for p in pts]; ys = [p.y for p in pts]; zs = [p.z for p in pts]
    return {
        "XMin": round(min(xs), 5), "XMax": round(max(xs), 5), "XLength": round(max(xs) - min(xs), 5),
        "YMin": round(min(ys), 5), "YMax": round(max(ys), 5), "YLength": round(max(ys) - min(ys), 5),
        "ZMin": round(min(zs), 5), "ZMax": round(max(zs), 5), "ZLength": round(max(zs) - min(zs), 5),
        "tessellate_deflection_mm": tol, "n_points": len(pts),
    }


def vol_of(s):
    if s is None or s.isNull():
        return 0.0
    if s.Solids:
        return round(sum(x.Volume for x in s.Solids), 6)
    return round(s.Volume, 6)


def common_vol(a, b):
    c = a.common(b)
    if c.isNull():
        return 0.0
    return round(sum(s.Volume for s in c.Solids), 6)


def pairwise_dists_yz(holes):
    pts = [(h["Y"], h["Z"]) for h in holes]
    return sorted([round(math.hypot(pts[i][0] - pts[j][0], pts[i][1] - pts[j][1]), 5)
                   for i in range(len(pts)) for j in range(i + 1, len(pts))])


def find_bores(frame_shape, cy, cz):
    groups = {}
    for f in frame_shape.Faces:
        s = f.Surface
        if isinstance(s, Part.Cylinder) and abs(s.Axis.x) > 0.999 and 2.0 < s.Radius < 2.5:
            key = (round(s.Center.y, 4), round(s.Center.z, 4))
            groups.setdefault(key, []).append(round(s.Radius, 5))
    out = []
    for (y, z), rs in sorted(groups.items()):
        if abs(abs(y - cy) - 35.75) < 0.3 and abs(abs(z - cz) - 35.75) < 0.3:
            out.append({
                "Y": y, "Z": z, "radius_mm": min(rs), "r_min": min(rs), "r_max": max(rs),
                "offset_from_center_YZ": [round(y - cy, 5), round(z - cz, 5)],
                "n_cyl_faces": len(rs),
            })
    return out


def bore_clear_radius(frame_shape, hy, hz):
    lo, hi = 1.0, 3.0
    for _ in range(12):
        mid = 0.5 * (lo + hi)
        c = Part.makeCylinder(mid, 15.0, App.Vector(3.0, hy, hz), App.Vector(1, 0, 0))
        if common_vol(frame_shape, c) < 1e-4:
            lo = mid
        else:
            hi = mid
    return round(lo, 4)


def main():
    t0 = time.time()
    App.ParamGet("User parameter:BaseApp/Preferences/Document").SetBool("CreateBackupFiles", False)

    build_part = {}
    if os.path.exists(BUILD_PART_JSON):
        with open(BUILD_PART_JSON, "r", encoding="utf-8") as f:
            build_part = json.load(f)

    checks = {}
    reopen = {}

    doc = App.openDocument(TARGET_FCSTD)
    root = doc.getObject("ComponentRoot")
    checks["root_exists"] = root is not None and root.TypeId == "App::Part"
    checks["component_key_preserved"] = bool(root and root.ComponentKey == COMPONENT_KEY)
    checks["root_label_exact"] = bool(root and root.Label == ROOT_LABEL)
    root_pl_base = [round(float(v), 9) for v in root.Placement.Base] if root else []
    root_pl_rot = [round(float(v), 8) for v in root.Placement.Rotation.Q] if root else []
    checks["root_placement_identity"] = (root_pl_base == [0.0, 0.0, 0.0] and all(abs(a - b) < 1e-7 for a, b in zip(root_pl_rot, [0.0, 0.0, 0.0, 1.0])))

    root_group_part_features = [o.Name for o in root.Group if o.TypeId == "Part::Feature"] if root else []
    all_part_features = [o for o in doc.Objects if o.TypeId == "Part::Feature"]
    reopen["root_Group_PartFeature_names"] = root_group_part_features
    reopen["root_Group_all_names_and_types"] = [(o.Name, o.TypeId) for o in root.Group] if root else []
    reopen["doc_all_PartFeature_count"] = len(all_part_features)
    old_remaining = [o.Name for o in all_part_features if o.Name.startswith("Case_Fans_Noctua_8015_P")]
    reopen["old_features_remaining"] = old_remaining
    checks["old_P000_to_P007_all_deleted"] = (len(old_remaining) == 0)
    checks["feature_count_and_names_exact_5"] = (
        sorted(o.Name for o in all_part_features) == sorted(EXPECTED_FEATURE_NAMES)
        and sorted(root_group_part_features) == sorted(EXPECTED_FEATURE_NAMES)
    )

    fmap_world = {}
    fmap_feat = {}
    mesh_bounds_cache = {}
    optbb_before_tess_cache = {}
    optbb_notri_before_tess_cache = {}
    reopen["features"] = {}
    all_feat_valid_solids = True
    all_vis_color_ok = True

    for o in all_part_features:
        sh = o.Shape
        ws = sh.copy()
        parent = o.getParentGeoFeatureGroup()
        gp_parent = parent.getGlobalPlacement() if parent else App.Placement()
        ws.Placement = gp_parent.multiply(ws.Placement)
        # Capture optimalBoundingBox BEFORE any tessellation populates triangulation on the shape
        ob_local_clean = sh.optimalBoundingBox()
        ob_world_clean = ws.optimalBoundingBox()
        ob_world_notri = ws.optimalBoundingBox(False, False)
        optbb_before_tess_cache[o.Name] = ob_world_clean
        optbb_notri_before_tess_cache[o.Name] = ob_world_notri
        mb = mesh_bounds(ws, 0.02)
        mesh_bounds_cache[o.Name] = mb
        fmap_world[o.Name] = ws
        fmap_feat[o.Name] = o
        sol_count = len(sh.Solids)
        valid = bool(sh.isValid())
        non_empty = (not sh.isNull()) and len(sh.Faces) > 0 and sol_count >= 1
        if not (valid and non_empty):
            all_feat_valid_solids = False
        col = [round(float(v), 4) for v in o.BaseColor] if "BaseColor" in o.PropertiesList else None
        vis = bool(o.Visibility)
        if col is None or not vis:
            all_vis_color_ok = False
        reopen["features"][o.Name] = {
            "Label": o.Label, "ShapeType": sh.ShapeType,
            "isValid": valid, "non_null": not sh.isNull(), "Solids": sol_count, "Shells": len(sh.Shells), "Faces": len(sh.Faces),
            "Visibility": vis, "BaseColor": col,
            "Placement_Base": [round(float(v), 6) for v in o.Placement.Base],
            "Placement_Rot": [round(float(v), 8) for v in o.Placement.Rotation.Q],
            "Volume_mm3": round(sh.Volume, 3),
            "optBB_local_before_tess": bb_dict(ob_local_clean),
            "world_optBB_before_tess": bb_dict(ob_world_clean),
            "world_optBB_useTriangulationFalse": bb_dict(ob_world_notri),
            "world_tessellated_bounds": mb,
        }

    checks["all_features_valid_and_Solids_ge_1_no_open_shells"] = all_feat_valid_solids
    checks["all_features_visible_with_BaseColor"] = all_vis_color_ok
    checks["no_Solids0_features_remaining"] = all(len(fmap_feat[n].Shape.Solids) > 0 for n in EXPECTED_FEATURE_NAMES if n in fmap_feat) and len(fmap_feat) == 5

    # Frame thickness / plane dims / impeller containment / holes
    frame_thickness_results = {}
    impeller_containment = {}
    holes_results = {}
    hole_max_dev_all = 0.0
    all_frame_dims_ok = True
    all_imp_contained_ok = True
    all_holes_ok = True
    bore_clear_radii = {}

    for tag, fr_name, imp_name, (cy, cz) in [
        ("A", "NF_A8_Official_Frame_A", "NF_A8_Official_Impeller_A", (59.5, 55.0)),
        ("B", "NF_A8_Official_Frame_B", "NF_A8_Official_Impeller_B", (140.5, 55.0)),
    ]:
        fr_ws = fmap_world[fr_name]
        imp_ws = fmap_world[imp_name]
        ob = optbb_before_tess_cache[fr_name]
        ob_notri = optbb_notri_before_tess_cache[fr_name]
        mesh_b = mesh_bounds_cache[fr_name]
        vol_above_18 = vol_of(fr_ws.common(Part.makeBox(20.0, 200.0, 200.0, App.Vector(18.00001, -50.0, -50.0))))
        vol_below_3 = vol_of(fr_ws.common(Part.makeBox(20.0, 200.0, 200.0, App.Vector(-17.0, -50.0, -50.0))))
        fr_dims_ok = (
            abs(ob.XMin - 3.0) < 0.02 and abs(ob.XMax - 18.0) < 0.02 and abs(ob.XLength - 15.0) < 0.02
            and abs(ob.YLength - 80.0) < 0.05 and abs(ob.ZLength - 80.0) < 0.05
            and abs(mesh_b["XLength"] - 15.0) < 0.02 and abs(mesh_b["YLength"] - 80.0) < 0.05 and abs(mesh_b["ZLength"] - 80.0) < 0.05
            and vol_above_18 < 1e-3 and vol_below_3 < 1e-3
        )
        if not fr_dims_ok:
            all_frame_dims_ok = False
        frame_thickness_results[tag] = {
            "optBB_before_tess": bb_dict(ob), "optBB_useTriangulationFalse": bb_dict(ob_notri),
            "optBB": bb_dict(ob), "tessellated_bounds": mesh_b,
            "thickness_mm_optBB": ob.XLength, "thickness_err_from_15_mm": round(ob.XLength - 15.0, 6),
            "plane_Y_length_mm": ob.YLength, "plane_Z_length_mm": ob.ZLength,
            "real_solid_volume_outside_X_3_18_mm3": {"X_gt_18": vol_above_18, "X_lt_3": vol_below_3},
            "pass": fr_dims_ok,
        }

        iob = optbb_before_tess_cache[imp_name]
        imesh = mesh_bounds_cache[imp_name]
        imp_vs_fr_common = common_vol(imp_ws, fr_ws)
        imp_cont_ok = (
            len(imp_ws.Solids) >= 1 and bool(imp_ws.Shells[0].isClosed())
            and iob.XMin > 3.0 and iob.XMax < 18.0 and imesh["XMin"] > 3.0 and imesh["XMax"] < 18.0
            and iob.YMin >= cy - 40.0 - 1e-3 and iob.YMax <= cy + 40.0 + 1e-3
            and iob.ZMin >= cz - 40.0 - 1e-3 and iob.ZMax <= cz + 40.0 + 1e-3
            and imp_vs_fr_common == 0.0
        )
        if not imp_cont_ok:
            all_imp_contained_ok = False
        impeller_containment[tag] = {
            "Solids": len(imp_ws.Solids), "isValid": bool(imp_ws.isValid()),
            "shell_isClosed": bool(imp_ws.Shells[0].isClosed()) if imp_ws.Shells else None,
            "optBB_X_range": [iob.XMin, iob.XMax], "plainBB_X_range": [round(imp_ws.BoundBox.XMin, 5), round(imp_ws.BoundBox.XMax, 5)],
            "tessellated_X_range": [imesh["XMin"], imesh["XMax"]],
            "inside_frame_X_3_18_and_plane": imp_cont_ok,
            "common_with_frame_mm3": imp_vs_fr_common,
        }

        bores = find_bores(fr_ws, cy, cz)
        dists = pairwise_dists_yz(bores)
        expected_4 = sorted([(round(cy + dy, 5), round(cz + dz, 5)) for dy in (-35.75, 35.75) for dz in (-35.75, 35.75)])
        got_4 = sorted([(b["Y"], b["Z"]) for b in bores])
        max_dev = max([abs(a - b) for p, q in zip(got_4, expected_4) for a, b in zip(p, q)] + [0.0])
        hole_max_dev_all = max(hole_max_dev_all, max_dev)
        side_dists = [d for d in dists if abs(d - 71.5) < 5.0]
        pitch_ok = (
            len(bores) == 4 and len(side_dists) == 4
            and max(abs(d - 71.5) for d in side_dists) < 0.1 and max_dev < 0.1
        )
        clear_rs = {}
        for (hy, hz) in expected_4:
            cr = bore_clear_radius(fr_ws, hy, hz)
            bore_clear_radii[f"{hy},{hz}"] = cr
            clear_rs[f"{hy},{hz}"] = cr
            if cr - R_SHANK < 0.1:
                pitch_ok = False
        if not pitch_ok:
            all_holes_ok = False
        holes_results[tag] = {
            "bores_cylinders": bores,
            "hole_centers_YZ": got_4,
            "expected_case_hole_centers_YZ": expected_4,
            "max_deviation_from_case_holes_mm": round(max_dev, 6),
            "pairwise_distances_mm": dists,
            "four_side_pitches_mm": side_dists,
            "hole_spacing_71_5_pass": max(abs(d - 71.5) for d in side_dists) < 0.1 if side_dists else False,
            "bore_clear_radii_mm": clear_rs,
            "shank_r1_65_min_clearance_margin_to_bore_mm": round(min(clear_rs.values()) - R_SHANK, 4) if clear_rs else None,
            "pass": pitch_ok,
        }

    reopen["frame_thickness_and_dims"] = frame_thickness_results
    reopen["impeller_containment_and_solids"] = impeller_containment
    reopen["mounting_holes_verification"] = holes_results
    reopen["overall_max_hole_center_deviation_mm"] = hole_max_dev_all
    reopen["case_8_holes_reference_YZ"] = CASE_HOLES_YZ
    reopen["pre_vs_post_plane_holes_comparison"] = build_part.get("plane_hole_positions_unchanged_check")

    checks["frames_thickness_15_and_plane_80_within_tol"] = all_frame_dims_ok
    checks["impellers_solid_closed_inside_frame_zero_overlap"] = all_imp_contained_ok
    checks["hole_pitch_71_5_and_exact_8_case_hole_alignment"] = all_holes_ok
    checks["plane_holes_unchanged_from_scaling_pre_vs_post"] = bool(build_part.get("plane_hole_positions_unchanged_check", {}).get("plane_scale_factor_1_so_identical", True))

    # Screws checks on reopened features
    sc_ws = fmap_world["NF_A8_Mount_Screws"]
    screw_details = []
    screws_pos_ok = True
    screws_span_ok = True
    for i, s in enumerate(sc_ws.Solids):
        ob = s.optimalBoundingBox()
        cx_y = 0.5 * (ob.YMin + ob.YMax)
        cx_z = 0.5 * (ob.ZMin + ob.ZMax)
        # nearest expected hole position
        best = min(CASE_HOLES_YZ, key=lambda p: math.hypot(p[0] - cx_y, p[1] - cx_z))
        center_dev = math.hypot(best[0] - cx_y, best[1] - cx_z)
        # shank and head cylinder faces
        shank_xs = []
        head_xs = []
        for f in s.Faces:
            sf = f.Surface
            if isinstance(sf, Part.Cylinder) and abs(sf.Axis.x) > 0.999:
                if abs(sf.Radius - R_SHANK) < 0.02:
                    fb = f.optimalBoundingBox()
                    shank_xs.extend([fb.XMin, fb.XMax])
                if abs(sf.Radius - 3.0) < 0.02:
                    fb = f.optimalBoundingBox()
                    head_xs.extend([fb.XMin, fb.XMax])
        shank_x_range = [round(min(shank_xs), 4), round(max(shank_xs), 4)] if shank_xs else None
        head_x_range = [round(min(head_xs), 4), round(max(head_xs), 4)] if head_xs else None
        pos_ok_i = bool(s.isValid()) and center_dev < 0.01
        span_ok_i = (
            shank_x_range is not None and abs(shank_x_range[0] - 0.0) < 0.02 and abs(shank_x_range[1] - 17.2) < 0.02
            and head_x_range is not None and abs(head_x_range[0] - (-1.8)) < 0.02 and abs(head_x_range[1] - 0.0) < 0.02
        )
        if not pos_ok_i:
            screws_pos_ok = False
        if not span_ok_i:
            screws_span_ok = False
        screw_details.append({
            "solid_idx": i, "isValid": bool(s.isValid()),
            "nearest_case_hole_YZ": list(best), "axis_YZ_center_from_bbox": [round(cx_y, 4), round(cx_z, 4)],
            "axis_center_deviation_mm": round(center_dev, 5),
            "shank_cyl_face_X_range_mm": shank_x_range, "head_cyl_face_X_range_mm": head_x_range,
            "optBB": bb_dict(ob), "Volume_mm3": round(s.Volume, 3),
        })

    frA_ws = fmap_world["NF_A8_Official_Frame_A"]
    frB_ws = fmap_world["NF_A8_Official_Frame_B"]
    impA_ws = fmap_world["NF_A8_Official_Impeller_A"]
    impB_ws = fmap_world["NF_A8_Official_Impeller_B"]
    internal_commons = {
        "impellerA_vs_frameA_mm3": common_vol(impA_ws, frA_ws),
        "impellerB_vs_frameB_mm3": common_vol(impB_ws, frB_ws),
        "screws_vs_frameA_mm3": common_vol(sc_ws, frA_ws),
        "screws_vs_frameB_mm3": common_vol(sc_ws, frB_ws),
        "screws_vs_impellerA_mm3": common_vol(sc_ws, impA_ws),
        "screws_vs_impellerB_mm3": common_vol(sc_ws, impB_ws),
    }
    reopen["screws_verification"] = {
        "total_Solids": len(sc_ws.Solids), "isValid": bool(sc_ws.isValid()),
        "per_screw": screw_details,
        "positions_all_8_at_case_holes_pass": screws_pos_ok,
        "head_X_m1p8_to_0_shank_exposed_0_to_17p2_pass": screws_span_ok,
        "no_L_brackets_Solids_exactly_8": len(sc_ws.Solids) == 8,
    }
    reopen["internal_common_volumes_world"] = internal_commons
    checks["screws_8_valid_at_exact_positions_no_head_embed"] = screws_pos_ok and screws_span_ok and len(sc_ws.Solids) == 8 and bool(sc_ws.isValid())
    checks["internal_commons_all_zero"] = all(v == 0.0 for v in internal_commons.values())

    # World obstacle checks (Case_Frame, motherboard, cooler etc all included except allowed ignore_keys)
    sys.path.insert(0, r"C:/Users/pqcmm/AppData/Local/Temp/itx200_fix_kit")
    from world_overlap_helper import WorldObstacles
    w = WorldObstacles()
    world_shapes_all = [fmap_world[n] for n in EXPECTED_FEATURE_NAMES if n in fmap_world]
    w_all = w.check(world_shapes_all, ignore_keys=set(IGNORE_KEYS))
    w_screws = w.check([sc_ws], ignore_keys=set(IGNORE_KEYS))
    w_frames = w.check([frA_ws, frB_ws], ignore_keys=set(IGNORE_KEYS))
    w_impellers = w.check([impA_ws, impB_ws], ignore_keys=set(IGNORE_KEYS))
    reopen["world_overlap_check"] = {
        "ignore_keys": sorted(IGNORE_KEYS),
        "all_fan_component_shapes": w_all,
        "screws_only": w_screws,
        "frames_only": w_frames,
        "impellers_only": w_impellers,
    }
    checks["w_check_total_vol_zero_all"] = (w_all["total_vol"] == 0.0)
    checks["w_check_Case_Frame_overlap_zero_frames_screws_impellers"] = (
        w_screws["total_vol"] == 0.0 and w_frames["total_vol"] == 0.0 and w_impellers["total_vol"] == 0.0
        and all("Case_Frame" not in r["by_key"] for r in (w_all, w_screws, w_frames, w_impellers))
    )

    App.closeDocument(doc.Name)

    # Derived reference STEP reopen check via Part.read
    derived_check = {}
    if os.path.exists(DERIVED_STEP):
        s_step = Part.read(DERIVED_STEP)
        per_sol = []
        all_s_valid = True
        for sol in s_step.Solids:
            v_ok = bool(sol.isValid()) and sol.Volume > 100.0
            if not v_ok:
                all_s_valid = False
            per_sol.append({"isValid": bool(sol.isValid()), "Volume_mm3": round(sol.Volume, 3), "optBB": bb_dict(sol.optimalBoundingBox())})
        derived_check = {
            "path": DERIVED_STEP, "exists": True, "size_bytes": os.path.getsize(DERIVED_STEP),
            "Solids_count": len(s_step.Solids), "Shape_isValid": bool(s_step.isValid()),
            "all_solids_valid": all_s_valid, "per_solid": per_sol,
        }
        checks["derived_STEP_4_valid_solids"] = (len(s_step.Solids) == 4 and all_s_valid)
    else:
        derived_check = {"path": DERIVED_STEP, "exists": False}
        checks["derived_STEP_4_valid_solids"] = False

    all_passed = all(bool(v) for v in checks.values())

    final_report = {
        "passed": all_passed,
        "checks": checks,
        "summary": {
            "official_step": build_part.get("official_source", {}).get("local_step_path"),
            "scale_factor_axial_25_to_15": build_part.get("scaling", {}).get("scale_factor_axial"),
            "scale_factors_plane": build_part.get("scaling", {}).get("scale_factors_plane"),
            "frame_A_X_range_optBB_mm": frame_thickness_results["A"]["optBB"] and [frame_thickness_results["A"]["optBB"]["XMin"], frame_thickness_results["A"]["optBB"]["XMax"]],
            "frame_B_X_range_optBB_mm": [frame_thickness_results["B"]["optBB"]["XMin"], frame_thickness_results["B"]["optBB"]["XMax"]],
            "frame_plane_dims_mm": [frame_thickness_results["A"]["plane_Y_length_mm"], frame_thickness_results["A"]["plane_Z_length_mm"]],
            "impellers_solids_counts": [impeller_containment["A"]["Solids"], impeller_containment["B"]["Solids"]],
            "impeller_A_X_range_optBB_mm": impeller_containment["A"]["optBB_X_range"],
            "impeller_B_X_range_optBB_mm": impeller_containment["B"]["optBB_X_range"],
            "fan_A_center_YZ": [59.5, 55.0], "fan_B_center_YZ": [140.5, 55.0],
            "screw_positions_YZ": CASE_HOLES_YZ,
            "w_check_total_vol": w_all["total_vol"],
            "w_check_by_key": w_all["by_key"],
            "output_fcstd": TARGET_FCSTD,
            "derived_step": DERIVED_STEP,
        },
        "build": build_part,
        "reopen_fresh_process": reopen,
        "derived_step_reopen_check": derived_check,
        "reopen_and_verify_time_s": round(time.time() - t0, 2),
    }

    os.makedirs(os.path.dirname(FINAL_REPORT_JSON), exist_ok=True)
    with open(FINAL_REPORT_JSON, "w", encoding="utf-8") as f:
        json.dump(final_report, f, indent=2, ensure_ascii=False)
    print("FINAL REPORT WROTE, passed =", all_passed, "->", FINAL_REPORT_JSON)


try:
    main()
    with open(FINAL_REPORT_JSON, "r", encoding="utf-8") as f:
        _res = json.load(f)
    os._exit(0 if _res.get("passed") else 1)
except Exception as e:
    tb = traceback.format_exc()
    err_report = {"passed": False, "fatal_error": str(e), "traceback": tb}
    try:
        with open(FINAL_REPORT_JSON, "w", encoding="utf-8") as f:
            json.dump(err_report, f, indent=2, ensure_ascii=False)
    except Exception:
        pass
    os._exit(1)
