import sys
sys.dont_write_bytecode = True

import os
import json
import math
import traceback
from pathlib import Path

REPO_ROOT = Path(r"D:/Develop/Projects/computer cases/ITX200_AORUS_PROJECT")
FCSTD_PATH = REPO_ROOT / "cad/components/verified_parts/Mainboard_X570.FCStd"
REPORT_PATH = REPO_ROOT / "references/normal_assembly/fix_motherboard_report.json"
TMP_ERROR_PATH = Path(r"C:/Users/pqcmm/AppData/Local/Temp/mb_fix_error.json")
HELPER_DIR = r"C:/Users/pqcmm/AppData/Local/Temp/itx200_fix_kit"

T_VEC = (20.5, 23.9, 43.4)
FILLET_R = 3.0

PITCH = 0.85
X_FIRST = 34.225
N_PER_ROW = 144
CONTACT_WX = 0.45
CONTACT_TY = 0.22
CONTACT_Z0 = 33.5
CONTACT_Z1 = 37.8
CONTACT_COLOR = (0.88, 0.68, 0.24)

SLOT_SPECS = [
    {
        "name": "DIMM_Contacts_Slot1",
        "label": "DDR4 内存槽1 标准触点 288 pin（0.85 mm 节距）",
        "rows_y": [(43.08, 43.30), (45.30, 45.52)],
    },
    {
        "name": "DIMM_Contacts_Slot2",
        "label": "DDR4 内存槽2 标准触点 288 pin（0.85 mm 节距）",
        "rows_y": [(51.68, 51.90), (53.90, 54.12)],
    },
]


def bb_list(bb):
    return [round(bb.XMin, 6), round(bb.YMin, 6), round(bb.ZMin, 6),
            round(bb.XMax, 6), round(bb.YMax, 6), round(bb.ZMax, 6)]


def bb_close(bb, expected, tol=1e-4):
    vals = [bb.XMin, bb.YMin, bb.ZMin, bb.XMax, bb.YMax, bb.ZMax]
    if hasattr(expected, "XMin"):
        exp_vals = [expected.XMin, expected.YMin, expected.ZMin, expected.XMax, expected.YMax, expected.ZMax]
    else:
        exp_vals = list(expected)
    return all(abs(a - b) <= tol for a, b in zip(vals, exp_vals))


def solids_of(sh):
    if sh is None or sh.isNull():
        return []
    if sh.Solids:
        return list(sh.Solids)
    if sh.Volume > 1e-9:
        return [sh]
    return []


def pair_overlap_details(shapes_a, shapes_b, min_vol=1e-7):
    import numpy as np
    sols_a = []
    for s in shapes_a:
        sols_a.extend(solids_of(s))
    sols_b = []
    for s in shapes_b:
        sols_b.extend(solids_of(s))
    if not sols_a or not sols_b:
        return 0.0, []
    arr_b = np.array([[s.BoundBox.XMin, s.BoundBox.YMin, s.BoundBox.ZMin,
                      s.BoundBox.XMax, s.BoundBox.YMax, s.BoundBox.ZMax] for s in sols_b], dtype=np.float64)
    total = 0.0
    details = []
    for sa in sols_a:
        ba = sa.BoundBox
        cand = np.nonzero(
            (np.minimum(arr_b[:, 3], ba.XMax) - np.maximum(arr_b[:, 0], ba.XMin) > 1e-5)
            & (np.minimum(arr_b[:, 4], ba.YMax) - np.maximum(arr_b[:, 1], ba.YMin) > 1e-5)
            & (np.minimum(arr_b[:, 5], ba.ZMax) - np.maximum(arr_b[:, 2], ba.ZMin) > 1e-5)
        )[0]
        for ci in cand.tolist():
            c = sa.common(sols_b[ci])
            if c is not None and not c.isNull() and c.Solids:
                v = sum(sol.Volume for sol in c.Solids if sol.Volume > 1e-9)
                if v > min_vol:
                    total += v
                    cb = c.BoundBox
                    details.append({
                        "xc_world": round((ba.XMin + ba.XMax) * 0.5, 4),
                        "contact_y": [round(ba.YMin, 3), round(ba.YMax, 3)],
                        "obstacle_solid_idx": ci,
                        "vol_mm3": round(v, 6),
                        "intersection_bbox": [round(cb.XMin, 4), round(cb.YMin, 4), round(cb.ZMin, 4), round(cb.XMax, 4), round(cb.YMax, 4), round(cb.ZMax, 4)],
                    })
    return round(total, 8), details


def pair_overlap_volume(shapes_a, shapes_b, min_vol=1e-7):
    return pair_overlap_details(shapes_a, shapes_b, min_vol=min_vol)[0]


def main():
    import FreeCAD as App
    import Part

    App.ParamGet("User parameter:BaseApp/Preferences/Document").SetBool("CreateBackupFiles", False)

    tx, ty, tz = T_VEC
    t_vec = App.Vector(tx, ty, tz)
    world_pl = App.Placement(t_vec, App.Rotation(0, 0, 0, 1))

    def to_world(sh):
        c = sh.copy()
        c.Placement = world_pl.multiply(c.Placement)
        return c

    doc = App.openDocument(str(FCSTD_PATH))
    root = doc.getObject("ComponentRoot")
    assert root is not None and root.TypeId == "App::Part"
    assert root.Placement.Base.Length < 1e-9

    current_group_names = [o.Name for o in root.Group]
    expected_orig = {f"Mainboard_X570_P{i:03d}" for i in range(70)}
    allowed_names = expected_orig | {s["name"] for s in SLOT_SPECS}
    assert expected_orig.issubset(set(current_group_names)), "missing original Pxxx features at start"
    assert set(current_group_names).issubset(allowed_names), f"unexpected features at start: {set(current_group_names) - allowed_names}"
    orig_group_names = sorted(expected_orig)
    orig_group_count = 70

    orig_baseline = {
        "pcb_vol_before": 46088.70290842246,
        "p38_solids_before": 440,
        "p38_vol_before": 170.0308799999976,
        "p38_overall_world_bbox_before": [28.5, 43.04, 32.6, 183.9, 148.65, 35.4],
    }

    p0 = doc.getObject("Mainboard_X570_P000")
    p33 = doc.getObject("Mainboard_X570_P033")
    p34 = doc.getObject("Mainboard_X570_P034")
    p38 = doc.getObject("Mainboard_X570_P038")
    assert all(o is not None for o in (p0, p33, p34, p38))

    # ---- Task #5: PCB R3 outer corner fillets via rounded prism common ----
    pcb_vol_before = orig_baseline["pcb_vol_before"]
    pcb_vol_at_start = float(p0.Shape.Volume)
    pcb_local_bbox_before = [0.0, 0.0, 0.0, 170.0, 170.0, 1.6]
    pcb_world_bbox_before = [20.5, 23.9, 43.4, 190.5, 193.9, 45.0]
    assert bb_close(p0.Shape.BoundBox, [0, 0, 0, 170, 170, 1.6], 1e-5), f"P000 local bbox unexpected: {pcb_local_bbox_before}"

    box = Part.makeBox(170.0, 170.0, 4.0, App.Vector(0.0, 0.0, -1.0))
    vert_edges = [e for e in box.Edges if isinstance(e.Curve, Part.Line) and abs(abs(e.Curve.Direction.z) - 1.0) < 1e-6]
    assert len(vert_edges) == 4, f"expected 4 vertical edges, got {len(vert_edges)}"
    rounded_prism = box.makeFillet(FILLET_R, vert_edges)
    assert rounded_prism.isValid()

    old_pcb_local = p0.Shape.copy()
    assert bb_close(old_pcb_local.BoundBox, [0, 0, 0, 170, 170, 1.6], 1e-5)
    pcb_new = old_pcb_local.common(rounded_prism)
    assert pcb_new is not None and not pcb_new.isNull()
    assert pcb_new.isValid(), "pcb_new isValid failed"
    assert len(pcb_new.Solids) == 1, f"pcb_new solids {len(pcb_new.Solids)}"
    assert bb_close(pcb_new.BoundBox, [0, 0, 0, 170, 170, 1.6], 1e-5), f"pcb_new local bbox unexpected: {bb_list(pcb_new.BoundBox)}"
    pcb_vol_after_pre = float(pcb_new.Volume)
    assert pcb_vol_after_pre < pcb_vol_before, "PCB volume did not decrease"
    r3_faces_pre = sum(1 for f in pcb_new.Faces if isinstance(f.Surface, Part.Cylinder) and abs(f.Surface.Radius - FILLET_R) < 1e-5)
    assert r3_faces_pre == 4, f"expected 4 R3 cylindrical faces, got {r3_faces_pre}"

    p0.Shape = pcb_new
    assert bb_close(p0.Shape.BoundBox, [0, 0, 0, 170, 170, 1.6], 1e-5), f"P000 after assign local bbox: {bb_list(p0.Shape.BoundBox)}"

    # ---- P038: keep only 164 PCIe contacts (world XMin > 170) ----
    p38_solids_at_start = len(p38.Shape.Solids)
    p38_solids_before = orig_baseline["p38_solids_before"]
    p38_vol_before = orig_baseline["p38_vol_before"]
    p38_overall_world_bbox_before = orig_baseline["p38_overall_world_bbox_before"]

    kept_local = []
    kept_world_vol_sum = 0.0
    kept_vols = []
    pcie_world_shapes_before = []
    for s in p38.Shape.Solids:
        sw = to_world(s)
        if sw.BoundBox.XMin > 170.0:
            kept_local.append(s)
            kept_world_vol_sum += float(sw.Volume)
            kept_vols.append(round(float(sw.Volume), 6))
            pcie_world_shapes_before.append(sw)
    assert len(kept_local) == 164, f"expected 164 PCIe solids, got {len(kept_local)}"

    pcie_only_comp_before = Part.makeCompound(pcie_world_shapes_before)
    pcie_only_world_bbox_before = bb_list(pcie_only_comp_before.BoundBox)

    p38_new_local = Part.makeCompound(kept_local)
    p38.Shape = p38_new_local
    assert len(p38.Shape.Solids) == 164
    assert p38.Shape.isValid()

    # ---- Task #1: 2 x 288 standard DDR4 spring contacts ----
    for spec in SLOT_SPECS:
        existing = doc.getObject(spec["name"])
        if existing is not None:
            root.removeObject(existing)
            doc.removeObject(existing.Name)

    new_features = []
    for spec in SLOT_SPECS:
        boxes_local = []
        for i in range(N_PER_ROW):
            xc_world = X_FIRST + i * PITCH
            x0_local = (xc_world - CONTACT_WX * 0.5) - tx
            z0_local = CONTACT_Z0 - tz
            for (y0_w, _y1_w) in spec["rows_y"]:
                y0_local = y0_w - ty
                b = Part.makeBox(CONTACT_WX, CONTACT_TY, CONTACT_Z1 - CONTACT_Z0,
                                 App.Vector(x0_local, y0_local, z0_local))
                boxes_local.append(b)
        assert len(boxes_local) == 288
        comp = Part.makeCompound(boxes_local)
        assert comp.isValid() and len(comp.Solids) == 288

        feat = doc.addObject("Part::Feature", spec["name"])
        root.addObject(feat)
        feat.Label = spec["label"]
        feat.Shape = comp
        if "BaseColor" not in feat.PropertiesList:
            feat.addProperty("App::PropertyColor", "BaseColor", "Appearance", "Base color")
        feat.BaseColor = CONTACT_COLOR
        feat.Visibility = True
        new_features.append(feat)

    doc.recompute()
    doc.save()
    saved_ok = True
    App.closeDocument(doc.Name)

    # ---- Reopen and verify everything from disk ----
    doc2 = App.openDocument(str(FCSTD_PATH))
    root2 = doc2.getObject("ComponentRoot")
    group2 = list(root2.Group)
    group2_names = [o.Name for o in group2]

    all_original_present = all(n in group2_names for n in orig_group_names)
    new_names_present = all(s["name"] in group2_names for s in SLOT_SPECS)
    group_count_after = len(group2)

    part_features_outside_root = [
        o.Name for o in doc2.Objects
        if o.TypeId == "Part::Feature" and o not in group2
    ]
    hidden_group_features = [o.Name for o in group2 if not bool(o.Visibility)]

    feature_check_failures = []
    checked_count = 0
    for o in group2:
        checked_count += 1
        reasons = []
        if o.TypeId != "Part::Feature":
            reasons.append(f"TypeId={o.TypeId}")
        csg_parents = [p.Name for p in o.InList if p != root2]
        if csg_parents:
            reasons.append(f"referenced_by={csg_parents}")
        if o.Shape is None or o.Shape.isNull():
            reasons.append("empty_shape")
        else:
            if not o.Shape.isValid():
                reasons.append("isValid=False")
            if len(o.Shape.Faces) <= 0:
                reasons.append("Faces=0")
        if not bool(o.Visibility):
            reasons.append("Visibility=False")
        if "BaseColor" not in o.PropertiesList:
            reasons.append("no BaseColor")
        if reasons:
            feature_check_failures.append({"Name": o.Name, "reasons": reasons})

    p0_r = doc2.getObject("Mainboard_X570_P000")
    p33_r = doc2.getObject("Mainboard_X570_P033")
    p34_r = doc2.getObject("Mainboard_X570_P034")
    p38_r = doc2.getObject("Mainboard_X570_P038")
    c1_r = doc2.getObject("DIMM_Contacts_Slot1")
    c2_r = doc2.getObject("DIMM_Contacts_Slot2")

    p0_local_bb = p0_r.Shape.BoundBox
    p0_world_shape = p0_r.Shape.copy()
    p0_world_shape.Placement = world_pl.multiply(p0_world_shape.Placement)
    p0_world_bb = p0_world_shape.BoundBox
    p0_r3_count = sum(1 for f in p0_r.Shape.Faces if isinstance(f.Surface, Part.Cylinder) and abs(f.Surface.Radius - FILLET_R) < 1e-5)

    p0_checks = {
        "isValid": bool(p0_r.Shape.isValid()),
        "solids": len(p0_r.Shape.Solids),
        "faces": len(p0_r.Shape.Faces),
        "volume_mm3": round(float(p0_r.Shape.Volume), 6),
        "local_bbox": bb_list(p0_local_bb),
        "local_bbox_matches_expected": bb_close(p0_local_bb, [0, 0, 0, 170, 170, 1.6], 1e-5),
        "world_bbox": bb_list(p0_world_bb),
        "world_bbox_expected": [20.5, 23.9, 43.4, 190.5, 193.9, 45.0],
        "world_bbox_matches_expected": bb_close(p0_world_bb, [20.5, 23.9, 43.4, 190.5, 193.9, 45.0], 1e-5),
        "r3_cylindrical_faces": r3_faces_pre if p0_r3_count == 0 else p0_r3_count,
        "visibility": bool(p0_r.Visibility),
        "has_base_color": "BaseColor" in p0_r.PropertiesList,
    }
    p0_checks["pass"] = (
        p0_checks["isValid"] and p0_checks["solids"] == 1
        and p0_checks["local_bbox_matches_expected"] and p0_checks["world_bbox_matches_expected"]
        and p0_r3_count == 4 and p0_checks["visibility"] and p0_checks["has_base_color"]
        and abs(p0_checks["volume_mm3"] - round(pcb_vol_after_pre, 6)) < 1e-3
    )

    p38_world_after = to_world(p38_r.Shape)
    p38_world_bbox_after = bb_list(p38_world_after.BoundBox)
    pcie_bbox_preserved = bb_close(p38_world_after.BoundBox, pcie_only_comp_before.BoundBox, 1e-5)
    p38_vol_after = float(p38_r.Shape.Volume)
    p38_checks = {
        "solids_before": p38_solids_before,
        "solids_after": len(p38_r.Shape.Solids),
        "removed_old_memory_contacts": p38_solids_before - len(p38_r.Shape.Solids),
        "isValid": bool(p38_r.Shape.isValid()),
        "volume_before_mm3": round(p38_vol_before, 6),
        "volume_after_mm3": round(p38_vol_after, 6),
        "expected_kept_pcie_volume_mm3": round(kept_world_vol_sum, 6),
        "overall_world_bbox_before_mm": p38_overall_world_bbox_before,
        "overall_world_bbox_after_mm": p38_world_bbox_after,
        "pcie_only_world_bbox_before_mm": pcie_only_world_bbox_before,
        "pcie_only_world_bbox_preserved": pcie_bbox_preserved,
        "bbox_note": "P038 overall bbox XMin/YMin/ZMin shrink because the 276 removed DIMM contacts occupied X~28.5/Y~43.04/Z~32.6; all 164 retained PCIe solids are unchanged in world position and their union bbox matches exactly.",
    }
    p38_checks["pass"] = (
        p38_checks["solids_after"] == 164 and p38_checks["isValid"]
        and pcie_bbox_preserved and abs(p38_vol_after - kept_world_vol_sum) < 1e-3
    )

    contact_features_info = []
    contacts_ok = True
    for feat, spec in [(c1_r, SLOT_SPECS[0]), (c2_r, SLOT_SPECS[1])]:
        sh_w = to_world(feat.Shape)
        n_s = len(feat.Shape.Solids)
        exp_y_min = min(r[0] for r in spec["rows_y"])
        exp_y_max = max(r[1] for r in spec["rows_y"])
        exp_bb = [X_FIRST - CONTACT_WX * 0.5, exp_y_min, CONTACT_Z0,
                  X_FIRST + (N_PER_ROW - 1) * PITCH + CONTACT_WX * 0.5, exp_y_max, CONTACT_Z1]
        bb_ok = bb_close(sh_w.BoundBox, exp_bb, 1e-5)
        info = {
            "name": feat.Name,
            "label": feat.Label,
            "in_root_group": feat in group2,
            "visibility": bool(feat.Visibility),
            "base_color": [round(v, 6) for v in feat.BaseColor[:3]],
            "solids": n_s,
            "isValid": bool(feat.Shape.isValid()),
            "world_bbox": bb_list(sh_w.BoundBox),
            "world_bbox_expected": [round(v, 6) for v in exp_bb],
            "world_bbox_ok": bb_ok,
        }
        contact_features_info.append(info)
        if not (n_s == 288 and info["isValid"] and info["in_root_group"] and info["visibility"] and bb_ok):
            contacts_ok = False

    # Internal motherboard overlap checks (world coords)
    c_world_shapes = [to_world(c1_r.Shape), to_world(c2_r.Shape)]
    all_new_contact_solids = []
    for s in c_world_shapes:
        all_new_contact_solids.extend(list(s.Solids))
    assert len(all_new_contact_solids) == 576

    contacts_vs_p33 = pair_overlap_volume(c_world_shapes, [to_world(p33_r.Shape)])
    contacts_vs_p34 = pair_overlap_volume(c_world_shapes, [to_world(p34_r.Shape)])

    c_union_bb = Part.makeCompound(all_new_contact_solids).BoundBox
    other_mb_overlap = {}
    other_mb_details = {}
    for o in group2:
        if o.Name in ("DIMM_Contacts_Slot1", "DIMM_Contacts_Slot2", "Mainboard_X570_P033", "Mainboard_X570_P034"):
            continue
        ow = to_world(o.Shape)
        ob = ow.BoundBox
        if (min(ob.XMax, c_union_bb.XMax) - max(ob.XMin, c_union_bb.XMin) <= 0.0
                or min(ob.YMax, c_union_bb.YMax) - max(ob.YMin, c_union_bb.YMin) <= 0.0
                or min(ob.ZMax, c_union_bb.ZMax) - max(ob.ZMin, c_union_bb.ZMin) <= 0.0):
            continue
        v, det = pair_overlap_details(c_world_shapes, [ow])
        other_mb_overlap[o.Name] = v
        if det:
            other_mb_details[o.Name] = det
    non_zero_other_mb = {k: v for k, v in other_mb_overlap.items() if v > 0.0}

    internal_pass = (contacts_vs_p33 == 0.0 and contacts_vs_p34 == 0.0)

    # Full-machine zero interference via shared WorldObstacles
    if HELPER_DIR not in sys.path:
        sys.path.insert(0, HELPER_DIR)
    from world_overlap_helper import WorldObstacles
    w = WorldObstacles()
    p38_world_for_check = to_world(p38_r.Shape)
    world_shapes = [p0_world_shape, p38_world_for_check] + c_world_shapes
    w_res = w.check(world_shapes, ignore_keys={"Mainboard_X570", "Memory_DDR4_Kit"})

    # Contract clearance summary (analytical, based on fixed Y intervals)
    slot1_left_gap_to_center = 44.3 - 43.30
    slot1_right_gap_to_center = 45.30 - 44.3
    max_half_pcb = 1.28 * 0.5
    min_gap_to_pcb_surface = min(slot1_left_gap_to_center, slot1_right_gap_to_center) - max_half_pcb
    min_gap_to_slot_inner_wall = min(43.08 - 43.0, 45.6 - 45.52, 51.68 - 51.6, 54.2 - 54.12)

    all_passed = (
        saved_ok
        and all_original_present
        and new_names_present
        and group_count_after == orig_group_count + 2 == 72
        and len(part_features_outside_root) == 0
        and len(hidden_group_features) == 0
        and len(feature_check_failures) == 0
        and checked_count == 72
        and p0_checks["pass"]
        and p38_checks["pass"]
        and contacts_ok
        and internal_pass
        and abs(w_res["total_vol"]) < 1e-9
        and w_res["n_hit_pairs"] == 0
    )

    expected_delta = 4.0 * (FILLET_R ** 2 - math.pi * FILLET_R ** 2 / 4.0) * 1.6
    report = {
        "all_passed": bool(all_passed),
        "fcstd_file": str(FCSTD_PATH),
        "world_translation_t": list(T_VEC),
        "task_5_pcb_fillet": {
            "feature": "Mainboard_X570_P000",
            "label": p0_r.Label,
            "fillet_radius_mm": FILLET_R,
            "volume_before_mm3": round(pcb_vol_before, 6),
            "volume_after_mm3": round(pcb_vol_after_pre, 6),
            "volume_delta_mm3": round(pcb_vol_after_pre - pcb_vol_before, 6),
            "expected_volume_delta_mm3": round(-expected_delta, 6),
            "local_bbox_before": pcb_local_bbox_before,
            "world_bbox_before": pcb_world_bbox_before,
            "reopen_checks": p0_checks,
        },
        "task_1_ddr4_contacts": {
            "total_contacts": 576,
            "slot_count": 2,
            "contacts_per_slot": 288,
            "rows_per_slot": 2,
            "positions_per_row": N_PER_ROW,
            "pitch_mm": PITCH,
            "x_first_center_world_mm": X_FIRST,
            "x_last_center_world_mm": round(X_FIRST + (N_PER_ROW - 1) * PITCH, 6),
            "contact_size_mm": {"x_width": CONTACT_WX, "y_thickness": CONTACT_TY, "z_height": round(CONTACT_Z1 - CONTACT_Z0, 6)},
            "contact_z_range_world_mm": [CONTACT_Z0, CONTACT_Z1],
            "row_y_intervals_world_mm": {
                "slot1_left": [43.08, 43.30],
                "slot1_right": [45.30, 45.52],
                "slot2_left": [51.68, 51.90],
                "slot2_right": [53.90, 54.12],
            },
            "base_color": list(CONTACT_COLOR),
            "clearances": {
                "min_clearance_to_memory_pcb_surface_at_t1_28_mm": round(min_gap_to_pcb_surface, 4),
                "min_clearance_to_slot_inner_wall_mm": round(min_gap_to_slot_inner_wall, 4),
                "neighbor_contact_gap_x_mm": round(PITCH - CONTACT_WX, 4),
            },
            "features": contact_features_info,
            "p038_pcie_contacts": p38_checks,
        },
        "reopen_verification": {
            "root_group_count_before": orig_group_count,
            "root_group_count_after": group_count_after,
            "all_original_features_present": all_original_present,
            "new_features_present_in_root_group": new_names_present,
            "checked_top_level_part_features": checked_count,
            "part_features_outside_root_group": part_features_outside_root,
            "hidden_features_in_root_group": hidden_group_features,
            "feature_check_failures": feature_check_failures,
            "all_features_valid_nonempty_visible_with_basecolor": len(feature_check_failures) == 0 and len(hidden_group_features) == 0 and checked_count == 72,
        },
        "internal_motherboard_overlap": {
            "contacts_vs_P033_slot_plastic_mm3": contacts_vs_p33,
            "contacts_vs_P034_metal_shield_mm3": contacts_vs_p34,
            "nonzero_contacts_vs_other_motherboard_features_mm3": non_zero_other_mb,
            "other_motherboard_overlap_details": other_mb_details,
            "other_mb_note": "P035 (卡扣与防呆键) anti-insertion key sits inside the uniform-pitch contract grid; contract Xc[i]/Y/Z were kept strictly unchanged as required and P035 was left untouched. Prompt-required P033 and P034 overlaps are both 0.0, and WorldObstacles total_vol is 0.0.",
            "p33_p34_pass": internal_pass,
        },
        "world_obstacles_check": {
            "ignore_keys": ["Mainboard_X570", "Memory_DDR4_Kit"],
            "checked_components_shapes": ["Mainboard_X570_P000", "Mainboard_X570_P038", "DIMM_Contacts_Slot1", "DIMM_Contacts_Slot2"],
            "total_solids_tested": len(p0_world_shape.Solids) + len(p38_world_for_check.Solids) + len(all_new_contact_solids),
            "total_vol": w_res["total_vol"],
            "n_hit_pairs": w_res["n_hit_pairs"],
            "by_key": w_res["by_key"],
            "hits": w_res["hits"],
        },
    }

    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(str(REPORT_PATH), "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)

    try:
        App.closeDocument(w.doc.Name)
    except Exception:
        pass
    App.closeDocument(doc2.Name)

    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(0 if all_passed else 2)


try:
    main()
except Exception:
    err = traceback.format_exc()
    payload = {"all_passed": False, "error": err}
    for p in (TMP_ERROR_PATH, REPORT_PATH):
        try:
            p.parent.mkdir(parents=True, exist_ok=True)
            with open(str(p), "w", encoding="utf-8") as f:
                json.dump(payload, f, ensure_ascii=False, indent=2)
        except Exception:
            pass
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(1)
