import sys
sys.dont_write_bytecode = True

import os
import json
import traceback
from pathlib import Path

REPO_ROOT = Path(r"D:/Develop/Projects/computer cases/ITX200_AORUS_PROJECT")
FCSTD_PATH = REPO_ROOT / "cad/components/verified_parts/Mainboard_X570.FCStd"
TMP_IN = Path(r"C:/Users/pqcmm/AppData/Local/Temp/mb_mo309_apply.json")
TMP_OUT = Path(r"C:/Users/pqcmm/AppData/Local/Temp/mb_mo309_reopen.json")

T_VEC = (20.5, 23.9, 43.4)
IDX_LIST = list(range(0, 77)) + list(range(83, 150))
X_BASE = 31.675
PITCH = 0.85


def bb_list(bb):
    return [round(bb.XMin, 6), round(bb.YMin, 6), round(bb.ZMin, 6),
            round(bb.XMax, 6), round(bb.YMax, 6), round(bb.ZMax, 6)]


def bb_close(bb, expected, tol=1e-5):
    exp = [expected.XMin, expected.YMin, expected.ZMin, expected.XMax, expected.YMax, expected.ZMax] if hasattr(expected, "XMin") else list(expected)
    vals = [bb.XMin, bb.YMin, bb.ZMin, bb.XMax, bb.YMax, bb.ZMax]
    return all(abs(a - b) <= tol for a, b in zip(vals, exp))


def overlap_stats(shapes_a, shapes_b):
    import numpy as np
    sols_a = []
    for s in shapes_a:
        if s is None or s.isNull():
            continue
        sols_a.extend(list(s.Solids) if s.Solids else ([s] if s.Volume > 1e-12 else []))
    sols_b = []
    for s in shapes_b:
        if s is None or s.isNull():
            continue
        sols_b.extend(list(s.Solids) if s.Solids else ([s] if s.Volume > 1e-12 else []))
    if not sols_a or not sols_b:
        return 0.0
    arr_b = np.array([[s.BoundBox.XMin, s.BoundBox.YMin, s.BoundBox.ZMin,
                      s.BoundBox.XMax, s.BoundBox.YMax, s.BoundBox.ZMax] for s in sols_b], dtype=np.float64)
    total_all = 0.0
    for sa in sols_a:
        ba = sa.BoundBox
        cand = np.nonzero(
            (np.minimum(arr_b[:, 3], ba.XMax) - np.maximum(arr_b[:, 0], ba.XMin) > 1e-6)
            & (np.minimum(arr_b[:, 4], ba.YMax) - np.maximum(arr_b[:, 1], ba.YMin) > 1e-6)
            & (np.minimum(arr_b[:, 5], ba.ZMax) - np.maximum(arr_b[:, 2], ba.ZMin) > 1e-6)
        )[0]
        for ci in cand.tolist():
            c = sa.common(sols_b[ci])
            if c is not None and not c.isNull() and c.Solids:
                total_all += sum(sol.Volume for sol in c.Solids if sol.Volume > 0.0)
    return total_all


def build_virtual_memory_world():
    import FreeCAD as App
    import Part
    vmem_shapes = []
    sticks_info = []
    for cy in (44.3, 52.9):
        y0 = cy - 0.675
        pcb = Part.makeBox(161.675 - 28.325, 1.35, 38.5 - 7.25, App.Vector(28.325, y0, 7.25))
        notch = Part.makeBox(101.325 - 99.825, 3.0, 39.50 - 34.50, App.Vector(99.825, cy - 1.5, 34.50))
        pcb_cut = pcb.cut(notch)
        gfs = []
        for i in IDX_LIST:
            xc = X_BASE + PITCH * i
            x0 = xc - 0.30
            gfs.append(Part.makeBox(0.60, 0.035, 4.0, App.Vector(x0, y0 - 0.035, 34.50)))
            gfs.append(Part.makeBox(0.60, 0.035, 4.0, App.Vector(x0, y0 + 1.35, 34.50)))
        gf_comp = Part.makeCompound(gfs)
        vmem_shapes.extend([pcb_cut, gf_comp])
        sticks_info.append({
            "pcb_center_y": cy,
            "pcb_y_interval_world": [round(y0, 6), round(y0 + 1.35, 6)],
            "pcb_x_interval_world": [28.325, 161.675],
            "pcb_z_interval_world": [7.25, 38.5],
            "notch_x_interval_world": [99.825, 101.325],
            "notch_z_cut_interval_world": [34.50, 39.50],
            "pcb_solids_after_notch": len(pcb_cut.Solids),
            "gold_finger_solids": len(gf_comp.Solids),
        })
    return vmem_shapes, sticks_info


def main():
    import FreeCAD as App
    import Part

    App.ParamGet("User parameter:BaseApp/Preferences/Document").SetBool("CreateBackupFiles", False)

    with open(str(TMP_IN), "r", encoding="utf-8") as f:
        apply_res = json.load(f)
    assert apply_res.get("ok") and apply_res.get("saved")

    tx, ty, tz = T_VEC
    world_pl = App.Placement(App.Vector(tx, ty, tz), App.Rotation(0, 0, 0, 1))

    def to_world(sh):
        c = sh.copy()
        c.Placement = world_pl.multiply(c.Placement)
        return c

    doc = App.openDocument(str(FCSTD_PATH))
    root = doc.getObject("ComponentRoot")
    group = list(root.Group)
    group_names = [o.Name for o in group]

    expected_p = {f"Mainboard_X570_P{i:03d}" for i in range(70)}
    expected_group = expected_p | {"DIMM_Contacts_Slot1", "DIMM_Contacts_Slot2"}

    part_features_outside_root = [o.Name for o in doc.Objects if o.TypeId == "Part::Feature" and o not in group]
    hidden_in_group = [o.Name for o in group if not bool(o.Visibility)]

    feature_failures = []
    for o in group:
        reasons = []
        if o.TypeId != "Part::Feature":
            reasons.append(f"TypeId={o.TypeId}")
        if o.Shape is None or o.Shape.isNull():
            reasons.append("null_shape")
        else:
            if not o.Shape.isValid():
                reasons.append("isValid=False")
            if len(o.Shape.Faces) <= 0:
                reasons.append("no_faces")
        if not bool(o.Visibility):
            reasons.append("Visibility=False")
        if "BaseColor" not in o.PropertiesList:
            reasons.append("no_BaseColor")
        if reasons:
            feature_failures.append({"Name": o.Name, "reasons": reasons})

    comp_key_now = str(root.ComponentKey) if "ComponentKey" in root.PropertiesList else None
    component_key_unchanged = (
        ("ComponentKey" in root.PropertiesList) == apply_res["pre_component_key_info"]["root_has_ComponentKey"]
        and comp_key_now == apply_res["pre_component_key_info"]["root_ComponentKey"]
        and root.Label == apply_res["pre_component_key_info"]["root_Label"]
    )

    # Contact position & count checks on reopened shapes
    contact_reopen = []
    contact_pos_ok = True
    for slot_num in (1, 2):
        fname = f"DIMM_Contacts_Slot1" if slot_num == 1 else "DIMM_Contacts_Slot2"
        feat = doc.getObject(fname)
        n_s = len(feat.Shape.Solids)
        # Compute world solids and verify X centers & Y/Z boxes per expected row/i
        w_solids = [to_world(s) for s in feat.Shape.Solids]
        expected_boxes = []
        for (y0_w, _y1_w) in [(43.08, 43.30), (45.30, 45.52)] if slot_num == 1 else [(51.68, 51.90), (53.90, 54.12)]:
            for i in IDX_LIST:
                xc = X_BASE + PITCH * i
                expected_boxes.append([xc - 0.225, y0_w, 33.5, xc + 0.225, y0_w + 0.22, 37.8])
        unmatched = 0
        for eb in expected_boxes:
            found = any(bb_close(ws.BoundBox, eb, 1e-5) for ws in w_solids)
            if not found:
                unmatched += 1
        sw_all = to_world(feat.Shape)
        exp_y = [43.08, 45.52] if slot_num == 1 else [51.68, 54.12]
        exp_world_bb = [X_BASE - 0.225, exp_y[0], 33.5, X_BASE + PITCH * 149 + 0.225, exp_y[1], 37.8]
        bb_ok = bb_close(sw_all.BoundBox, exp_world_bb, 1e-5)
        bc = [round(v, 6) for v in feat.BaseColor[:3]]
        ok = (n_s == 288 and unmatched == 0 and bb_ok and feat.Shape.isValid() and feat.Visibility
              and bc == [0.878431, 0.678431, 0.239216])
        if not ok:
            contact_pos_ok = False
        contact_reopen.append({
            "name": fname,
            "label": feat.Label,
            "solids": n_s,
            "unmatched_expected_boxes": unmatched,
            "world_bbox": bb_list(sw_all.BoundBox),
            "world_bbox_expected": [round(v, 6) for v in exp_world_bb],
            "world_bbox_ok": bb_ok,
            "base_color": bc,
            "pass": ok,
        })

    # P035 reopen checks
    p35 = doc.getObject("Mainboard_X570_P035")
    p35_w = to_world(p35.Shape)
    p35_solid_bbs = [bb_list(s.BoundBox) for s in p35_w.Solids]
    p35_bc = list(p35.BaseColor[:3]) if "BaseColor" in p35.PropertiesList else None
    latches_expected = sorted([sorted(lb) for lb in apply_res["p35_kept_latch_world_bboxes"]])
    # match latch bboxes by sorting tuples
    latch_bbs_found = []
    for s in p35_w.Solids:
        if s.BoundBox.XMax < 30.0:
            latch_bbs_found.append(bb_list(s.BoundBox))
    latches_preserved = (len(latch_bbs_found) == 2 and
                         sorted(tuple(round(x, 4) for x in b) for b in latch_bbs_found) ==
                         sorted(tuple(round(x, 4) for x in b) for b in apply_res["p35_kept_latch_world_bboxes"]))

    ys = apply_res["p35_key_y_shrink_mm"]
    key1_exp = [99.975, 43.0 + ys, 34.65, 101.175, 45.6 - ys, 40.80]
    key2_exp = [99.975, 51.6 + ys, 34.65, 101.175, 54.2 - ys, 40.80]
    keys_ok = any(bb_close(s.BoundBox, key1_exp, 1e-5) for s in p35_w.Solids) and any(bb_close(s.BoundBox, key2_exp, 1e-5) for s in p35_w.Solids)
    p35_color_ok = p35_bc is not None and all(abs(a - b) < 1e-6 for a, b in zip(p35_bc, apply_res["p35_base_color_before"]))

    # P000 reopen world bbox unchanged too
    p0 = doc.getObject("Mainboard_X570_P000")
    p0_wb = to_world(p0.Shape).BoundBox
    p0_ok = p0.Shape.isValid() and len(p0.Shape.Solids) == 1 and bb_close(p0_wb, [20.5, 23.9, 43.4, 190.5, 193.9, 45.0], 1e-5)

    # C.1 internal overlap self-check on reopened shapes
    c1_w = to_world(doc.getObject("DIMM_Contacts_Slot1").Shape)
    c2_w = to_world(doc.getObject("DIMM_Contacts_Slot2").Shape)
    p33_w = to_world(doc.getObject("Mainboard_X570_P033").Shape)
    p34_w = to_world(doc.getObject("Mainboard_X570_P034").Shape)
    p35_w = to_world(p35.Shape)

    internal_mm3 = {
        "slot1_vs_slot2_contacts": round(overlap_stats([c1_w], [c2_w]), 8),
        "slot1_contacts_vs_P033": round(overlap_stats([c1_w], [p33_w]), 8),
        "slot1_contacts_vs_P034": round(overlap_stats([c1_w], [p34_w]), 8),
        "slot1_contacts_vs_P035": round(overlap_stats([c1_w], [p35_w]), 8),
        "slot2_contacts_vs_P033": round(overlap_stats([c2_w], [p33_w]), 8),
        "slot2_contacts_vs_P034": round(overlap_stats([c2_w], [p34_w]), 8),
        "slot2_contacts_vs_P035": round(overlap_stats([c2_w], [p35_w]), 8),
        "P035_vs_P033": round(overlap_stats([p35_w], [p33_w]), 8),
    }
    other_mb_nonzero = {}
    for o in group:
        if o.Name in ("DIMM_Contacts_Slot1", "DIMM_Contacts_Slot2"):
            continue
        v = overlap_stats([c1_w, c2_w], [to_world(o.Shape)])
        if round(v, 6) != 0.0:
            other_mb_nonzero[o.Name] = round(v, 8)

    # C.2 virtual memory insertion dry-run on reopened shapes
    vmem_shapes, sticks_info = build_virtual_memory_world()
    vmem_nonzero = {}
    for o in group:
        v = overlap_stats(vmem_shapes, [to_world(o.Shape)])
        if round(v, 6) != 0.0:
            vmem_nonzero[o.Name] = round(v, 8)

    internal_all_zero = all(v == 0.0 for v in internal_mm3.values()) and not other_mb_nonzero
    vmem_all_zero = not vmem_nonzero

    reopen_ok = (
        len(group) == 72
        and set(group_names) == expected_group
        and not part_features_outside_root
        and not hidden_in_group
        and not feature_failures
        and component_key_unchanged
        and contact_pos_ok
        and len(p35.Shape.Solids) == 4
        and latches_preserved
        and keys_ok
        and p35_color_ok
        and p0_ok
        and internal_all_zero
        and vmem_all_zero
    )

    out = {
        "ok": bool(reopen_ok),
        "reopened_fresh_process": True,
        "root_group_count": len(group),
        "root_group_matches_expected_72": set(group_names) == expected_group,
        "part_features_outside_root_group": part_features_outside_root,
        "hidden_features_in_root_group": hidden_in_group,
        "feature_check_failures": feature_failures,
        "all_72_features_valid_visible_basecolor": not feature_failures and len(group) == 72,
        "component_key_info": {
            "root_ComponentKey_before": apply_res["pre_component_key_info"]["root_ComponentKey"],
            "root_ComponentKey_after": comp_key_now,
            "unchanged": component_key_unchanged,
        },
        "contact_features": contact_reopen,
        "p035_reopen": {
            "solids": len(p35.Shape.Solids),
            "world_bbox": bb_list(p35_w.BoundBox),
            "solid_world_bboxes": p35_solid_bbs,
            "kept_end_latches_unchanged": latches_preserved,
            "new_keys_match_expected": keys_ok,
            "base_color_unchanged": p35_color_ok,
            "base_color": [round(v, 6) for v in p35_bc] if p35_bc else None,
        },
        "p000_reopen_ok": p0_ok,
        "internal_overlap_reopen_mm3": internal_mm3,
        "contacts_vs_other_motherboard_nonzero_mm3": other_mb_nonzero,
        "internal_all_zero": internal_all_zero,
        "virtual_memory_spec": {
            "pcb_thickness_mm": 1.35,
            "gold_fingers_per_stick": 288,
            "gold_finger_size_mm": {"x": 0.60, "y": 0.035, "z": 4.0},
            "gold_finger_z_world": [34.50, 38.50],
            "sticks": sticks_info,
        },
        "virtual_memory_insertion_nonzero_by_feature_mm3": vmem_nonzero,
        "virtual_memory_all_zero": vmem_all_zero,
    }
    with open(str(TMP_OUT), "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)

    App.closeDocument(doc.Name)
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(0 if reopen_ok else 1)


try:
    main()
except Exception:
    err = traceback.format_exc()
    try:
        with open(str(TMP_OUT), "w", encoding="utf-8") as f:
            json.dump({"ok": False, "error": err}, f, ensure_ascii=False, indent=2)
    except Exception:
        pass
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(1)
