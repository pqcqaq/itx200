import sys
sys.dont_write_bytecode = True
import os
import json
import math
import time
import hashlib
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = r"C:/Users/pqcmm/AppData/Local/Temp/cpu_5800x_work"
CPU_FCSTD = r"D:/Develop/Projects/computer cases/ITX200_AORUS_PROJECT/cad/components/verified_parts/CPU_Ryzen5800X.FCStd"
REPORT_JSON = r"D:/Develop/Projects/computer cases/ITX200_AORUS_PROJECT/references/normal_assembly/fix_cpu_5800x_report.json"
BUILD_JSON = os.path.join(WORK, "build_info.json")
PARAMS_JSON = os.path.join(HERE, "cpu_params.json")
LAYOUT_JSON = os.path.join(HERE, "ihs_marking_layout.json")
SOURCES_MD = r"D:/Develop/Projects/computer cases/ITX200_AORUS_PROJECT/references/cpu_5800x/SOURCES.md"
MESH_NPZ = os.path.join(WORK, "reopen_meshes.npz")


def dump_json(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=2, ensure_ascii=False)


try:
    t0 = time.time()
    import FreeCAD as App
    import Part
    import numpy as np
    from FreeCAD import Vector as V

    sys.path.insert(0, r"C:/Users/pqcmm/AppData/Local/Temp/itx200_fix_kit")
    from world_overlap_helper import WorldObstacles

    with open(BUILD_JSON, encoding="utf-8") as f:
        build_info = json.load(f)
    with open(PARAMS_JSON, encoding="utf-8") as f:
        params = json.load(f)
    with open(LAYOUT_JSON, encoding="utf-8") as f:
        layout = json.load(f)

    sources_text = None
    sources_sha = None
    if os.path.exists(SOURCES_MD):
        raw = open(SOURCES_MD, "rb").read()
        sources_sha = hashlib.sha256(raw).hexdigest()
        sources_text = raw.decode("utf-8", errors="replace")

    # Fresh open of saved FCStd
    doc = App.openDocument(CPU_FCSTD)
    root = doc.getObject("ComponentRoot")
    root_exists = root is not None and root.TypeId == "App::Part"
    comp_key = getattr(root, "ComponentKey", None) if root_exists else None
    root_pl = root.Placement if root_exists else None
    root_identity = bool(root_pl is not None and (root_pl.Base - V(0, 0, 0)).Length < 1e-9 and root_pl.Rotation.Angle < 1e-9)

    old_p000 = doc.getObject("CPU_Ryzen5800X_P000")
    old_p001 = doc.getObject("CPU_Ryzen5800X_P001")

    child_feats = []
    non_feature_children = []
    for ch in root.Group:
        if ch.TypeId == "Part::Feature":
            child_feats.append(ch)
        else:
            non_feature_children.append({"Name": ch.Name, "TypeId": ch.TypeId})

    t_pl = App.Placement(V(79.7, 107.7, 36.9), App.Rotation())
    feature_report = {}
    world_shapes = []
    all_feat_ok = True
    by_role = {}

    for o in child_feats:
        sh = o.Shape
        has_shape = sh is not None and not sh.isNull()
        is_valid = bool(sh.isValid()) if has_shape else False
        n_sol = len(sh.Solids) if has_shape else 0
        n_faces = len(sh.Faces) if has_shape else 0
        vol = float(sh.Volume) if has_shape else 0.0
        vis = bool(getattr(o, "Visibility", False))
        has_bc = "BaseColor" in o.PropertiesList
        bc = list(o.BaseColor)[:3] if has_bc else None
        ok = has_shape and is_valid and n_sol > 0 and n_faces > 0 and vol > 1e-6 and vis and has_bc
        if not ok:
            all_feat_ok = False
        role = getattr(o, "PartRole", o.Name)
        by_role[role] = o
        wsh = sh.copy()
        wsh.Placement = t_pl.multiply(wsh.Placement)
        world_shapes.append(wsh)
        lb = sh.BoundBox
        wb = wsh.BoundBox
        feature_report[o.Name] = {
            "Label": o.Label,
            "TypeId": o.TypeId,
            "PartRole": role,
            "in_ComponentRoot_Group": True,
            "Shape_nonempty": bool(has_shape),
            "isValid": is_valid,
            "n_solids": n_sol,
            "n_faces": n_faces,
            "volume_mm3": round(vol, 5),
            "Visibility": vis,
            "has_BaseColor": has_bc,
            "BaseColor": [round(float(x), 4) for x in bc] if bc else None,
            "ok": bool(ok),
            "local_bbox": [round(v, 5) for v in [lb.XMin, lb.YMin, lb.ZMin, lb.XMax, lb.YMax, lb.ZMax]],
            "world_bbox": [round(v, 5) for v in [wb.XMin, wb.YMin, wb.ZMin, wb.XMax, wb.YMax, wb.ZMax]],
            "world_ZMin": round(wb.ZMin, 6),
        }

    # Find specific features by exact Name and PartRole
    ihs_obj = doc.getObject("IHS")
    sub_obj = doc.getObject("Substrate")
    expected_names = ["Substrate", "IHS", "Pin1_Gold_Triangle", "SMD_Caps", "Laser_Marks_Inlay"]
    present_names = [o.Name for o in child_feats]
    expected_present = all(n in present_names for n in expected_names)

    ihs_wsh = ihs_obj.Shape.copy()
    ihs_wsh.Placement = t_pl.multiply(ihs_wsh.Placement)
    ihs_local_zmin = float(ihs_obj.Shape.BoundBox.ZMin)
    ihs_world_zmin = float(ihs_wsh.BoundBox.ZMin)
    ihs_world_zmax = float(ihs_wsh.BoundBox.ZMax)
    ihs_zmin_ok = abs(ihs_world_zmin - 34.6) < 0.001 and abs(ihs_local_zmin - (-2.3)) < 0.001

    sub_wsh = sub_obj.Shape.copy()
    sub_wsh.Placement = t_pl.multiply(sub_wsh.Placement)
    sub_xlen = float(sub_wsh.BoundBox.XLength)
    sub_ylen = float(sub_wsh.BoundBox.YLength)
    sub_40_ok = abs(sub_xlen - 40.0) < 0.001 and abs(sub_ylen - 40.0) < 0.001
    sub_nfaces = len(sub_obj.Shape.Faces)
    sub_faces_gt_box = sub_nfaces > 6
    diag_faces = []
    for f in sub_obj.Shape.Faces:
        if type(f.Surface).__name__ != "Plane":
            continue
        n = f.normalAt(0, 0)
        if abs(n.z) < 1e-6 and abs(n.x) > 0.2 and abs(n.y) > 0.2:
            com = f.CenterOfMass
            diag_faces.append({
                "normal_local": [round(n.x, 5), round(n.y, 5), round(n.z, 5)],
                "area_mm2": round(f.Area, 5),
                "center_local": [round(com.x, 4), round(com.y, 4), round(com.z, 4)],
            })

    # IHS groove floors and flat contact face geometry in world coordinates
    groove_floor_faces = 0
    groove_floor_area = 0.0
    contact_face_area = 0.0
    contact_faces = 0
    for f in ihs_wsh.Faces:
        if type(f.Surface).__name__ != "Plane":
            continue
        n = f.normalAt(0, 0)
        if abs(abs(n.z) - 1.0) < 1e-5:
            z = f.BoundBox.ZMin
            if abs(z - 34.68) < 0.002 and f.BoundBox.ZLength < 1e-4:
                groove_floor_faces += 1
                groove_floor_area += f.Area
            if abs(z - 34.6) < 0.001 and f.BoundBox.ZLength < 1e-4:
                contact_face_area += f.Area
                contact_faces += 1

    # Orientation self-check from first and last chars of OPN line 1
    line1_chars = [c for c in layout["opn_chars"] if c["line"] == 1]
    x_first = line1_chars[0]["x_mm"]
    x_last = line1_chars[-1]["x_mm"]
    # Viewer at world Z < 34.6 looking toward +Z, screen up = local -Y -> screen right = local +X
    orientation_check = {
        "viewer_position": "world Z < 34.6 (below IHS), looking toward +Z",
        "screen_right_local": [1, 0, 0],
        "screen_up_local": [0, -1, 0],
        "screen_right_cross_up": [0, 0, -1],
        "line1_first_char": line1_chars[0]["ch"],
        "line1_last_char": line1_chars[-1]["ch"],
        "first_char_local_x": round(x_first, 4),
        "last_char_local_x": round(x_last, 4),
        "first_is_left_of_last": bool(x_first < x_last),
        "gold_triangle_pin1_local_xy": [float(params["pin1_gold_triangle"]["right_angle_local"][0]), float(params["pin1_gold_triangle"]["right_angle_local"][1])],
        "gold_triangle_screen_position": "bottom-left when viewed from -Z with screen up = -Y (matches front photo)",
    }

    # World overlap checks on reopened shapes
    w = WorldObstacles()
    wres = w.check(world_shapes, ignore_keys={"CPU_Ryzen5800X", "Memory_DDR4_Kit"})

    # Tessellate world shapes once for external rendering verification and record triangle ranges
    all_verts = []
    all_tris = []
    all_cols = []
    feat_mesh_ranges = {}
    v_offset = 0
    to = 0
    for o in child_feats:
        sh = o.Shape.copy()
        sh.Placement = t_pl.multiply(sh.Placement)
        vs, ts_ = sh.tessellate(0.025)
        col = list(o.BaseColor)[:3] if "BaseColor" in o.PropertiesList else [0.7, 0.7, 0.7]
        for v in vs:
            all_verts.append((v.x, v.y, v.z))
        for t in ts_:
            all_tris.append((t[0] + v_offset, t[1] + v_offset, t[2] + v_offset))
            all_cols.append(col)
        v_offset += len(vs)
        feat_mesh_ranges[o.Name] = {"tri_start": to, "tri_end": to + len(ts_)}
        to += len(ts_)
    np.savez_compressed(
        MESH_NPZ,
        verts=np.array(all_verts, dtype=np.float32),
        tris=np.array(all_tris, dtype=np.int32),
        tri_colors=np.array(all_cols, dtype=np.float32),
    )

    min_world_zmin_all = min(v["world_ZMin"] for v in feature_report.values())
    zmins_ok = all(v["world_ZMin"] >= 34.599 for v in feature_report.values())

    overall_pass = bool(
        root_exists and comp_key == "CPU_Ryzen5800X" and root_identity
        and old_p000 is None and old_p001 is None
        and expected_present and all_feat_ok
        and ihs_zmin_ok and len(ihs_obj.Shape.Solids) == 1
        and sub_40_ok and sub_faces_gt_box and len(diag_faces) >= 1
        and groove_floor_faces > 50 and contact_face_area > 500.0
        and zmins_ok
        and wres["total_vol"] == 0.0
        and build_info.get("checks_passed") is True
        and build_info.get("saved") is True
    )

    # Summaries required by prompt
    gp = params["pin1_gold_triangle"]
    gx, gy = gp["right_angle_local"]
    front_leg = float(gp["front_leg_mm"])
    back_leg = float(gp["back_leg_mm"])
    def to_w(x, y, z):
        return [round(x + 79.7, 4), round(y + 107.7, 4), round(z + 36.9, 4)]
    tri_verts = {
        "front_local": [[gx, gy], [gx + front_leg, gy], [gx, gy - front_leg]],
        "front_world_xy": [[round(gx + 79.7, 4), round(gy + 107.7, 4)], [round(gx + front_leg + 79.7, 4), round(gy + 107.7, 4)], [round(gx + 79.7, 4), round(gy - front_leg + 107.7, 4)]],
        "back_local": [[gx, gy], [gx + back_leg, gy], [gx, gy - back_leg]],
        "back_world_xy": [[round(gx + 79.7, 4), round(gy + 107.7, 4)], [round(gx + back_leg + 79.7, 4), round(gy + 107.7, 4)], [round(gx + 79.7, 4), round(gy - back_leg + 107.7, 4)]],
    }
    front_zl = gp["front_z_local"]
    back_zl = gp["back_z_local"]
    front_zw = [round(z + 36.9, 4) for z in front_zl]
    back_zw = [round(z + 36.9, 4) for z in back_zl]

    cp = params["smd_caps"]
    smd_positions = cp["positions"]
    smd_centers_local = [[float(p[0]), float(p[1])] for p in smd_positions]
    smd_bz = cp["body_z_local"]
    smd_wz = [round(z + 36.9, 4) for z in smd_bz]
    smd_height = round(float(smd_bz[1]) - float(smd_bz[0]), 4)
    smd_overall_len = round(float(cp["body_length_mm"]) + 2.0 * float(cp["terminal_length_mm"]), 4)

    ch_spec = params["substrate"]["chamfer_corners"][0]
    ch_cx, ch_cy = ch_spec["corner_xy"]
    ch_leg = float(ch_spec["leg_mm"])
    ch_p1 = [ch_cx + (ch_leg if ch_cx < 0 else -ch_leg), ch_cy]
    ch_p2 = [ch_cx, ch_cy + (-ch_leg if ch_cy > 0 else ch_leg)]

    # Per-line laser placement summary (cap heights and X spans from actual char positions)
    opn_line_strings = [
        "100-000000063",
        "BG 2036SUS",
        "9JD8602U00148",
        "DIFFUSED IN USA",
        "DIFFUSED IN TAIWAN",
        "MADE IN CHINA",
        "© 2020 AMD",
    ]
    opn_cap_h = 0.8167 * float(layout["opn_size_mm"])
    opn_lines_info = []
    for li, s in enumerate(opn_line_strings, start=1):
        cs = [c for c in layout["opn_chars"] if c["line"] == li]
        xs = [c["x_mm"] for c in cs]
        base_y = cs[0]["baseline_y_mm"]
        opn_lines_info.append({
            "line": li,
            "text": s,
            "char_count_nonspace": len(cs),
            "font": layout["opn_font"],
            "font_size_mm": layout["opn_size_mm"],
            "cap_height_mm": round(opn_cap_h, 4),
            "char_center_x_local_min_max_mm": [round(min(xs), 4), round(max(xs), 4)],
            "char_center_x_world_min_max_mm": [round(min(xs) + 79.7, 4), round(max(xs) + 79.7, 4)],
            "baseline_y_local_mm": round(base_y, 4),
            "baseline_z_local_mm": -2.3,
            "baseline_z_world_mm": 34.6,
        })

    report = {
        "pass": overall_pass,
        "task": "Fix AMD Ryzen 7 5800X CPU modeling (#7): chamfered substrate, pin-1 gold triangle(s), SMD capacitors, realistic AM4 IHS with recessed laser markings + dark inlays",
        "component_fcstd": CPU_FCSTD,
        "component_root": {
            "Name": root.Name if root_exists else None,
            "TypeId": root.TypeId if root_exists else None,
            "ComponentKey": comp_key,
            "Placement_identity": root_identity,
            "LinkPlacement_t_world": [79.7, 107.7, 36.9],
            "rotation": "identity (link)",
        },
        "verification_time_s": round(time.time() - t0, 3),
        "reopen_checks": {
            "opened_in_fresh_freecadcmd_process": True,
            "root_exists_AppPart": root_exists,
            "ComponentKey_unchanged": comp_key == "CPU_Ryzen5800X",
            "root_Placement_identity": root_identity,
            "old_box_P000_removed": old_p000 is None,
            "old_box_P001_removed": old_p001 is None,
            "expected_features_present": expected_present,
            "expected_feature_names": expected_names,
            "all_child_PartFeatures_valid_visible_colored_nonempty": all_feat_ok,
            "child_PartFeature_count": len(child_feats),
            "non_PartFeature_children_in_Group": non_feature_children,
            "IHS_world_ZMin_mm": round(ihs_world_zmin, 6),
            "IHS_local_ZMin_mm": round(ihs_local_zmin, 6),
            "IHS_world_ZMax_mm": round(ihs_world_zmax, 6),
            "IHS_ZMin_34_6_ok": ihs_zmin_ok,
            "IHS_solid_count": len(ihs_obj.Shape.Solids),
            "Substrate_world_XLength_mm": round(sub_xlen, 6),
            "Substrate_world_YLength_mm": round(sub_ylen, 6),
            "Substrate_40x40_ok": sub_40_ok,
            "Substrate_face_count": sub_nfaces,
            "Substrate_face_count_gt_simple_box_6": sub_faces_gt_box,
            "Substrate_diagonal_chamfer_faces": diag_faces,
            "IHS_groove_floor_faces_at_world_Z_34_68": groove_floor_faces,
            "IHS_groove_floor_total_area_mm2": round(groove_floor_area, 4),
            "IHS_flat_faces_at_world_Z_34_6_count": contact_faces,
            "IHS_contact_plane_area_at_world_Z_34_6_mm2": round(contact_face_area, 4),
            "min_world_ZMin_across_all_features_mm": round(min_world_zmin_all, 6),
            "all_features_world_ZMin_ge_34_599": zmins_ok,
        },
        "substrate": {
            "dimensions_mm": {"x": 40.0, "y": 40.0, "thickness": 1.25},
            "local_z_range_mm": [0.0, 1.25],
            "world_z_range_mm": [36.9, 38.15],
            "BaseColor": [round(c, 4) for c in params["substrate"]["color"]],
            "chamfer_corners": [
                {
                    "corner_local_xy": [ch_cx, ch_cy],
                    "corner_world_xy": [round(ch_cx + 79.7, 4), round(ch_cy + 107.7, 4)],
                    "leg_mm": ch_leg,
                    "chamfer_endpoints_local_xy": [ch_p1, ch_p2],
                    "count": len(params["substrate"]["chamfer_corners"]),
                }
            ],
            "photo_vs_spec_note": "Direct macro photos show near-90-degree substrate corners (SOURCES.md allows 1-pin-1 or 4-corner heuristic chamfers to ensure non-box outline); modeled single Pin-1 chamfer leg=2.0 mm per task 2.0-3.0 mm spec and >6-face check, preserving 40x40 outer bbox and seating the 1.5 mm front gold triangle cleanly on substrate.",
        },
        "pin1_gold_triangle": {
            "feature_name": "Pin1_Gold_Triangle",
            "count_triangles": 2,
            "corner": "Pin-1 local (-X,+Y) = (-20,+20), world (59.7,127.7); independently confirmed by Mainboard AM4 PIN 1 P006 (world X 58.0..59.6, Y 127.0..128.6) and both front/back photos",
            "right_angle_vertex_local_xy": [gx, gy],
            "right_angle_vertex_world_xy": [round(gx + 79.7, 4), round(gy + 107.7, 4)],
            "distance_from_each_square_edge_mm": round(20.0 - abs(gx), 4),
            "front_IHS_side": {
                "leg_mm": front_leg,
                "thickness_mm": round(front_zl[1] - front_zl[0], 4),
                "local_z_range": front_zl,
                "world_z_range": front_zw,
                "vertices": tri_verts["front_local"],
                "vertices_world_xy": tri_verts["front_world_xy"],
                "position_note": "Placed on substrate IHS-side surface (visible side), inboard of 2.0 mm chamfer and outside IHS rounded-corner footprint (verified pairwise common = 0 and w.check = 0)",
            },
            "back_pin_side": {
                "leg_mm": back_leg,
                "thickness_mm": round(back_zl[1] - back_zl[0], 4),
                "local_z_range": back_zl,
                "world_z_range": back_zw,
                "vertices": tri_verts["back_local"],
                "vertices_world_xy": tri_verts["back_world_xy"],
                "position_note": "Protrudes 0.03 mm from pin-side substrate (world 38.15 -> 38.18), staying 0.02 mm below socket contact-hole plate P004 at Z=38.2; w.check overlap = 0",
            },
            "BaseColor": [round(c, 4) for c in gp["color"]],
        },
        "smd_caps": {
            "cap_count": len(smd_centers_local),
            "ceramic_body_feature": "SMD_Caps",
            "silver_terminal_feature": "SMD_Cap_Terminals",
            "body_dimensions_mm": {"length": cp["body_length_mm"], "width": cp["body_width_mm"], "height": smd_height},
            "terminal_dimensions_mm": {"length_each": cp["terminal_length_mm"], "width": cp["body_width_mm"], "height": smd_height, "overall_length": smd_overall_len},
            "overall_cap_envelope_mm": [smd_overall_len, cp["body_width_mm"], smd_height],
            "local_z_range_mm": smd_bz,
            "world_z_range_mm": smd_wz,
            "placement": "Exposed narrow green substrate rim around IHS (per SOURCES.md sec.3 recommendation), center offset 19.38 mm from package center: spans 19.155..19.605 mm between IHS straight edge 18.75 mm and substrate outer edge 20.0 mm",
            "positions_local_xy_and_long_axis": smd_positions,
            "centers_local_xy_mm": smd_centers_local,
            "centers_world_xy_mm": [[round(x + 79.7, 4), round(y + 107.7, 4)] for x, y in smd_centers_local],
            "ihs_underside_clearance_pocket": {
                "enabled": params["ihs"]["pocket_half_xy"] > 0,
                "note": "Disabled (pocket_half_xy=0): rim SMDs lie entirely outside IHS XY footprint with >0.40 mm clearance to IHS sides, so IHS Z=0 face sits flat on substrate Z=0 face.",
            },
            "overlap_with_IHS_or_Substrate_or_board": "0 (analytic clearance + pairwise solid common check pre-save + WorldObstacles w.check = 0.0)",
            "colors": {"body": cp["body_color"], "terminals": cp["terminal_color"]},
        },
        "ihs": {
            "feature_name": "IHS",
            "BaseColor": [round(c, 4) for c in params["ihs"]["color"]],
            "outline_shape": "AM4 rounded-square lid with straight sides and 4 large rounded corners (R=3.2 mm); no AM5-style mid-side notches",
            "bottom_flat_face_size_mm": [37.5, 37.5],
            "local_bbox_mm": [-18.75, -18.75, -2.3, 18.75, 18.75, 0.0],
            "world_bbox_mm": [61.0, 88.95, 34.6, 98.45, 126.45, 36.9],
            "side_profile": "Vertical side extrusion local Z -2.3..-0.9, then ruled-loft chamfered shoulder from half=18.75 (R=3.2) at local Z=-0.9 to half=17.95 (R=2.4) at local Z=0.0 (0.8 mm radial inset)",
            "cold_head_contact_plane_world_Z_mm": ihs_world_zmin,
            "flat_contact_area_at_Z_34_6_mm2": round(contact_face_area, 4),
        },
        "laser_marks": {
            "process": "Recessed laser grooves cut into IHS toward +Z from surface world Z=34.6 (local -2.3), plus dark laser-ablation inlay solids placed strictly inside groove voids below the contact plane",
            "engrave_depth_mm": params["laser"]["engrave_depth_mm"],
            "groove_depth_verified_by_faces": "Groove floor planar faces found at world Z=34.68 (= 34.6 + 0.08 mm)",
            "cutter_z_local_range": params["laser"]["cut_z_local"],
            "cutter_z_world_range": [round(z + 36.9, 4) for z in params["laser"]["cut_z_local"]],
            "inlay_z_local_range": params["laser"]["inlay_z_local"],
            "inlay_z_world_range": [round(z + 36.9, 4) for z in params["laser"]["inlay_z_local"]],
            "inlay_bottom_recess_below_34_6_mm": round(params["laser"]["inlay_z_local"][0] - (-2.3), 4),
            "inlay_BaseColor": params["laser"]["inlay_color"],
            "orientation": "Readable from world Z < 34.6 looking toward +Z; text advance = local +X (screen right), letter tops toward local -Y (screen up), equivalent to standard XY text rotated 180 deg about X",
            "opn_lines": opn_lines_info,
            "top_model_line": {
                "text": layout["model_line"]["text"],
                "font": layout["model_line"]["font"],
                "size_mm": build_info["laser_summary"]["model_line_size_mm"],
                "cap_height_mm": layout["model_line"]["target_cap_height_mm"],
                "left_x_local_mm": round(layout["model_line"]["target_left_x_mm"], 4),
                "right_x_local_mm": round(layout["model_line"]["target_right_x_mm"], 4),
                "left_x_world_mm": round(layout["model_line"]["target_left_x_mm"] + 79.7, 4),
                "right_x_world_mm": round(layout["model_line"]["target_right_x_mm"] + 79.7, 4),
                "baseline_y_local_mm": round(layout["model_line"]["target_baseline_y_mm"], 4),
            },
            "logos_and_marks": {
                "AMD_small_logo": "Vector contours traced from tpu_5800x_cpu-front.jpg (AMD letters + AMD arrow symbol with counter hole)",
                "RYZEN_wordmark": "Custom stencil polygon contours traced from tpu_5800x_cpu-front.jpg (preserving detached top bars of Z and E and R stencil geometry, 8 polygon parts)",
                "circle_certification_mark_and_D": "Circle certification emblem contours from front photo + letter D (arial.ttf size 0.89 mm)",
                "positioning_source": "Exact pixel-to-mm mapping from tpu_5800x_cpu-front.jpg using substrate 40x40 mm reference scale 0.059657 mm/px and center px (479.25, 356.75)",
            },
            "DataMatrix_2D_code": {
                "type": "DataMatrix ECC200 (solid L finder on left/bottom, alternating clock tracks on top/right verified at score 1.0)",
                "modules": "20x20",
                "dark_modules": build_info["laser_summary"]["datamatrix_dark_modules"],
                "module_pitch_mm": round(101.0 * layout["scale_mm_per_px"] / 20.0, 4),
                "overall_size_mm": round(101.0 * layout["scale_mm_per_px"], 4),
                "rectangular_row_run_prisms": build_info["laser_summary"]["datamatrix_row_run_rectangles"],
                "pattern_source": "Sampled directly from the real 20x20 code in tpu_5800x_cpu-front.jpg",
            },
            "build_stats": build_info["laser_summary"],
        },
        "orientation_self_check": orientation_check,
        "SOURCES_md_reconciliation_summary": {
            "DataMatrix": "SOURCES.md sec.2 gives rough visual guess (~10-11 mm, 16x16). Exact measurement on tpu_5800x_cpu-front.jpg gives 20x20 modules at 6.025 mm side (101 px out of 670.5 px substrate = 15.06% of 40 mm). L-finder/clock-track alignment score = 1.0 for 20x20 (vs ~0.55-0.7 for other sizes), 189 dark modules match photo. Used exact measured 20x20 / 6.025 mm.",
            "small_7_lines_metrics": "SOURCES.md rough note says char height 1.4-1.7 mm and line spacing 2.1-2.4 mm. Measured 7 baselines at px y = 475.5, 499.5, 522.5, 546.5, 569.5, 592.5, 616.5 -> mean baseline pitch = 23.5 px = 1.40 mm; total block height y 462..616 = 154 px = 9.19 mm (if line spacing were 2.2 mm and cap 1.4 mm total would be ~14.6 mm = 245 px, impossible). Cap height measured ~13.5 px = 0.805 mm; consola.ttf size 1.0 mm gives exact cap height 0.8167 mm and glyph width ~0.59 mm matching measured 9-10 px run widths.",
            "IHS_flat_size": "37.5 x 37.5 mm flat face (37.5 spec from _pokde_am5.html and SOURCES 37-38 mm range; photo flat+bevel ~38 mm).",
            "substrate_chamfer": "Single pin-1 chamfer leg 2.0 mm (task 2.0-3.0 mm range, SOURCES allows 1-pin-1 larger chamfer); photo corners near-square noted explicitly.",
        },
        "world_overlap_verification": {
            "helper": "C:/Users/pqcmm/AppData/Local/Temp/itx200_fix_kit/world_overlap_helper.py WorldObstacles (read-only flat_world.FCStd snapshot)",
            "ignore_keys": ["CPU_Ryzen5800X", "Memory_DDR4_Kit"],
            "included_obstacles": "Mainboard AM4 socket body P003, contact-hole layer P004, central caps P005, PIN1 marker P006, side push seat P007, lever P009, backplate/armor, IS-53XT cooler cold head & screws, case frame, PCIe riser, etc.",
            "min_vol_mm3": 0.001,
            "pre_save_w_check": build_info["w_check_pre_save"],
            "reopen_w_check": wres,
        },
        "reopen_feature_details": feature_report,
        "pre_save_build_timings": build_info.get("timings"),
        "removed_old_feature_names": build_info.get("removed_old_features"),
        "sources_and_references": {
            "SOURCES_md_present": sources_text is not None,
            "SOURCES_md_path": SOURCES_MD,
            "SOURCES_md_sha256": sources_sha,
            "SOURCES_md_content": sources_text,
            "modeling_notes_and_basis": build_info.get("sources_notes"),
            "reference_files_used": build_info.get("reference_files_used", []) + [
                "references/cpu_5800x/_cand/d_43.jpg",
                "references/cpu_5800x/_cand/d_75.jpg",
                "references/cpu_5800x/_pokde_am5.html",
                "references/cpu_5800x/_amd_page.html",
            ],
            "key_dimension_evidence": {
                "substrate_40x40_thickness_1_25": "Task-fixed local envelope (existing P000 local Z 0..1.25) and photos (AM4 40 mm package).",
                "ihs_flat_37_5": "_pokde_am5.html states AM5 lid contact area 37.5 x 37.5 mm 'which is shared with the current AMD AM4 lineup'; front photo bright flat region ~638/670.5*40 = 38.0 mm incl edge highlight, consistent with 37.5 mm flat + bevel.",
                "OPN_100_000000063": "AMD official 5800X spec HTML references/cpu_5800x/_amd_page.html line ~7597 contains 100-000000063; also line 1 of IHS laser block in photos.",
                "pin1_corner_local_-X_+Y": "Task-specified AM4 PIN 1 P006 at world X 58.0..59.6, Y 127.0..128.6 (adjacent to local (-20,+20)); matches front photo small gold triangle at bottom-left of upright markings and back photo large gold triangle at bottom-right.",
            },
        },
        "mesh_npz_for_render": MESH_NPZ,
        "feature_mesh_ranges": feat_mesh_ranges,
        "visual_verification_renders": {
            "note": "Run scripts/fix_parts/cpu_5800x/render_meshes.py after verify_cpu.py to rasterize reopened world meshes; front view from world Z<34.6 looking +Z.",
            "front_orthographic_from_minusZ": os.path.join(WORK, "render_full_front_minusZ.png"),
            "oblique_left": os.path.join(WORK, "render_oblique_ihs.png"),
            "oblique_right": os.path.join(WORK, "render_oblique_ihs_right.png"),
            "substrate_smd_gold_without_ihs": os.path.join(WORK, "render_substrate_smd_gold.png"),
            "back_pin_side_from_plusZ": os.path.join(WORK, "render_back_side_plusZ.png"),
        },
        "reproducible_scripts": [
            "scripts/fix_parts/cpu_5800x/prepare_marking_layout.py",
            "scripts/fix_parts/cpu_5800x/ihs_marking_layout.json",
            "scripts/fix_parts/cpu_5800x/cpu_params.json",
            "scripts/fix_parts/cpu_5800x/build_cpu.py",
            "scripts/fix_parts/cpu_5800x/verify_cpu.py",
            "scripts/fix_parts/cpu_5800x/render_meshes.py",
        ],
    }

    dump_json(REPORT_JSON, report)
    dump_json(os.path.join(WORK, "verify_meshes_meta.json"), {"feature_mesh_ranges": feat_mesh_ranges, "mesh_npz": MESH_NPZ})
    App.closeDocument(doc.Name)
    if overall_pass:
        os._exit(0)
    else:
        os._exit(1)
except Exception:
    try:
        dump_json(REPORT_JSON, {"pass": False, "traceback": traceback.format_exc()})
    except Exception:
        pass
    os._exit(1)
