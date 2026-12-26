import sys
sys.dont_write_bytecode = True

import os
import json
import traceback
from pathlib import Path

REPO_ROOT = Path(r"D:/Develop/Projects/computer cases/ITX200_AORUS_PROJECT")
FCSTD_PATH = REPO_ROOT / "cad/components/verified_parts/Mainboard_X570.FCStd"
REPORT_PATH = REPO_ROOT / "references/normal_assembly/fix_motherboard_report.json"
HELPER_DIR = r"C:/Users/pqcmm/AppData/Local/Temp/itx200_fix_kit"
TMP_APPLY = Path(r"C:/Users/pqcmm/AppData/Local/Temp/mb_mo309_apply.json")
TMP_REOPEN = Path(r"C:/Users/pqcmm/AppData/Local/Temp/mb_mo309_reopen.json")
TMP_WORLD = Path(r"C:/Users/pqcmm/AppData/Local/Temp/mb_mo309_world.json")


def main():
    import FreeCAD as App
    import Part

    App.ParamGet("User parameter:BaseApp/Preferences/Document").SetBool("CreateBackupFiles", False)

    with open(str(TMP_APPLY), "r", encoding="utf-8") as f:
        apply_res = json.load(f)
    with open(str(TMP_REOPEN), "r", encoding="utf-8") as f:
        reopen_res = json.load(f)

    world_pl = App.Placement(App.Vector(20.5, 23.9, 43.4), App.Rotation(0, 0, 0, 1))

    def to_world(sh):
        c = sh.copy()
        c.Placement = world_pl.multiply(c.Placement)
        return c

    doc = App.openDocument(str(FCSTD_PATH))
    check_names = [
        "Mainboard_X570_P000",
        "Mainboard_X570_P038",
        "Mainboard_X570_P035",
        "DIMM_Contacts_Slot1",
        "DIMM_Contacts_Slot2",
    ]
    world_shapes = []
    n_solids_total = 0
    for n in check_names:
        o = doc.getObject(n)
        assert o is not None
        sw = to_world(o.Shape)
        assert sw.isValid()
        n_solids_total += len(sw.Solids)
        world_shapes.append(sw)

    if HELPER_DIR not in sys.path:
        sys.path.insert(0, HELPER_DIR)
    from world_overlap_helper import WorldObstacles

    w = WorldObstacles()
    w_res = w.check(world_shapes, ignore_keys={"Mainboard_X570", "Memory_DDR4_Kit"})

    with open(str(REPORT_PATH), "r", encoding="utf-8") as f:
        prev_report = json.load(f)

    world_pass = abs(w_res["total_vol"]) < 1e-9 and w_res["n_hit_pairs"] == 0
    all_passed = bool(apply_res.get("ok") and reopen_res.get("ok") and world_pass)

    world_section = {
        "ignore_keys": ["Mainboard_X570", "Memory_DDR4_Kit"],
        "checked_components_shapes": check_names,
        "total_solids_tested": n_solids_total,
        "total_vol": w_res["total_vol"],
        "n_hit_pairs": w_res["n_hit_pairs"],
        "by_key": w_res["by_key"],
        "hits": w_res["hits"],
        "pass": world_pass,
    }

    mo309_section = {
        "all_passed": all_passed,
        "x_center_rule": apply_res["x_rule"],
        "contact_cross_section_and_yz": {
            "x_width_mm": 0.45,
            "y_thickness_mm": 0.22,
            "z_range_world_mm": [33.5, 37.8],
            "row_y_intervals_world_mm": {
                "slot1_left": [43.08, 43.30],
                "slot1_right": [45.30, 45.52],
                "slot2_left": [51.68, 51.90],
                "slot2_right": [53.90, 54.12],
            },
            "contacts_per_feature": 288,
            "total_contacts": 576,
            "base_color_setting": [0.88, 0.68, 0.24],
        },
        "p035_key_revision": {
            "old_key_world_bboxes_replaced": apply_res["p35_old_key_world_bboxes"],
            "kept_end_latch_world_bboxes_unchanged": apply_res["p35_kept_latch_world_bboxes"],
            "key_x_interval_world_mm": [99.975, 101.175],
            "key_x_center_world_mm": 100.575,
            "key_x_width_mm": 1.20,
            "key_z_interval_world_mm": [34.65, 40.80],
            "key_y_intervals_world_mm": apply_res["p35_new_key_y_intervals_world_mm"],
            "key_y_shrink_applied_mm": apply_res["p35_key_y_shrink_mm"],
            "solids_count_after": 4,
            "base_color_preserved": True,
        },
        "fresh_freecadcmd_reopen_verification": reopen_res,
        "internal_self_check": {
            "performed_in_fresh_reopen_process": True,
            "overlaps_mm3": reopen_res["internal_overlap_reopen_mm3"],
            "contacts_vs_other_motherboard_nonzero_mm3": reopen_res["contacts_vs_other_motherboard_nonzero_mm3"],
            "all_zero": reopen_res["internal_all_zero"],
        },
        "virtual_memory_insertion_dry_run": {
            "performed_in_fresh_reopen_process": True,
            "spec": reopen_res["virtual_memory_spec"],
            "nonzero_overlaps_by_motherboard_feature_mm3": reopen_res["virtual_memory_insertion_nonzero_by_feature_mm3"],
            "all_zero_against_all_72_motherboard_features": reopen_res["virtual_memory_all_zero"],
        },
        "world_obstacles_check": world_section,
    }

    updated_report = {
        "all_passed": all_passed,
        "revision": "JEDEC_MO-309 group X + P035 key relocation follow-up",
        "fcstd_file": str(FCSTD_PATH),
        "world_translation_t": [20.5, 23.9, 43.4],
        "task_5_pcb_fillet": prev_report.get("task_5_pcb_fillet"),
        "task_1_ddr4_contacts": {
            "total_contacts": 576,
            "slot_count": 2,
            "contacts_per_slot": 288,
            "rows_per_slot": 2,
            "positions_per_row": 144,
            "mo309_grouping": "left 77 (i=0..76) + right 67 (i=83..149), skip i=77..82",
            "pitch_mm": 0.85,
            "x_center_formula_world_mm": "31.675 + 0.85 * i",
            "x_first_center_world_mm": 31.675,
            "x_last_center_world_mm": 158.325,
            "contact_size_mm": {"x_width": 0.45, "y_thickness": 0.22, "z_height": 4.3},
            "contact_z_range_world_mm": [33.5, 37.8],
            "row_y_intervals_world_mm": {
                "slot1_left": [43.08, 43.30],
                "slot1_right": [45.30, 45.52],
                "slot2_left": [51.68, 51.90],
                "slot2_right": [53.90, 54.12],
            },
            "base_color": [0.88, 0.68, 0.24],
            "features": reopen_res["contact_features"],
            "p038_pcie_contacts": prev_report.get("task_1_ddr4_contacts", {}).get("p038_pcie_contacts"),
        },
        "reopen_verification": {
            "fresh_freecadcmd_process": True,
            "root_group_count": reopen_res["root_group_count"],
            "root_group_matches_expected_72": reopen_res["root_group_matches_expected_72"],
            "part_features_outside_root_group": reopen_res["part_features_outside_root_group"],
            "hidden_features_in_root_group": reopen_res["hidden_features_in_root_group"],
            "feature_check_failures": reopen_res["feature_check_failures"],
            "all_features_valid_nonempty_visible_with_basecolor": reopen_res["all_72_features_valid_visible_basecolor"],
            "component_key_info": reopen_res["component_key_info"],
            "p035_reopen": reopen_res["p035_reopen"],
            "p000_reopen_ok": reopen_res["p000_reopen_ok"],
        },
        "internal_motherboard_overlap": {
            "overlaps_mm3": reopen_res["internal_overlap_reopen_mm3"],
            "contacts_vs_other_motherboard_nonzero_mm3": reopen_res["contacts_vs_other_motherboard_nonzero_mm3"],
            "all_zero": reopen_res["internal_all_zero"],
        },
        "world_obstacles_check": world_section,
        "mo309_revision": mo309_section,
        "previous_revision_report_snapshot": prev_report,
    }

    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(str(REPORT_PATH), "w", encoding="utf-8") as f:
        json.dump(updated_report, f, ensure_ascii=False, indent=2)

    with open(str(TMP_WORLD), "w", encoding="utf-8") as f:
        json.dump({"ok": world_pass, "world_obstacles": world_section, "all_passed": all_passed}, f, ensure_ascii=False, indent=2)

    try:
        App.closeDocument(w.doc.Name)
    except Exception:
        pass
    App.closeDocument(doc.Name)

    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(0 if all_passed else 1)


try:
    main()
except Exception:
    err = traceback.format_exc()
    try:
        with open(str(TMP_WORLD), "w", encoding="utf-8") as f:
            json.dump({"ok": False, "all_passed": False, "error": err}, f, ensure_ascii=False, indent=2)
        with open(str(REPORT_PATH), "w", encoding="utf-8") as f:
            json.dump({"all_passed": False, "error": err}, f, ensure_ascii=False, indent=2)
    except Exception:
        pass
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(1)
