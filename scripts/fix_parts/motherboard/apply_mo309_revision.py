import sys
sys.dont_write_bytecode = True

import os
import json
import traceback
from pathlib import Path

REPO_ROOT = Path(r"D:/Develop/Projects/computer cases/ITX200_AORUS_PROJECT")
FCSTD_PATH = REPO_ROOT / "cad/components/verified_parts/Mainboard_X570.FCStd"
TMP_OUT = Path(r"C:/Users/pqcmm/AppData/Local/Temp/mb_mo309_apply.json")

T_VEC = (20.5, 23.9, 43.4)
IDX_LIST = list(range(0, 77)) + list(range(83, 150))
X_BASE = 31.675
PITCH = 0.85
CONTACT_WX = 0.45
CONTACT_TY = 0.22
CONTACT_Z0 = 33.5
CONTACT_Z1 = 37.8

ROW_Y = {
    1: [(43.08, 43.30), (45.30, 45.52)],
    2: [(51.68, 51.90), (53.90, 54.12)],
}
SLOT_FEATURE_NAMES = {1: "DIMM_Contacts_Slot1", 2: "DIMM_Contacts_Slot2"}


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
        return 0.0, 0, 0.0
    arr_b = np.array([[s.BoundBox.XMin, s.BoundBox.YMin, s.BoundBox.ZMin,
                      s.BoundBox.XMax, s.BoundBox.YMax, s.BoundBox.ZMax] for s in sols_b], dtype=np.float64)
    total_all = 0.0
    total_gt_1e6 = 0.0
    n_pairs = 0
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
                vs = [sol.Volume for sol in c.Solids if sol.Volume > 0.0]
                if vs:
                    n_pairs += 1
                    sv = sum(vs)
                    total_all += sv
                    total_gt_1e6 += sum(v for v in vs if v > 1e-6)
    return total_all, n_pairs, total_gt_1e6


def build_contact_comp_local(slot_num, tx, ty, tz):
    import FreeCAD as App
    import Part
    boxes = []
    for i in IDX_LIST:
        xc_w = X_BASE + PITCH * i
        x0_l = (xc_w - CONTACT_WX * 0.5) - tx
        z0_l = CONTACT_Z0 - tz
        for (y0_w, _y1_w) in ROW_Y[slot_num]:
            y0_l = y0_w - ty
            boxes.append(Part.makeBox(CONTACT_WX, CONTACT_TY, CONTACT_Z1 - CONTACT_Z0,
                                      App.Vector(x0_l, y0_l, z0_l)))
    assert len(boxes) == 288
    return Part.makeCompound(boxes)


def build_key_comp_local(latches_local, y_shrink, tx, ty, tz):
    import FreeCAD as App
    import Part
    y_spans_w = [(43.0 + y_shrink, 45.6 - y_shrink), (51.6 + y_shrink, 54.2 - y_shrink)]
    shapes_local = list(latches_local)
    for (y0_w, y1_w) in y_spans_w:
        x0_l = 99.975 - tx
        y0_l = y0_w - ty
        z0_l = 34.65 - tz
        box = Part.makeBox(101.175 - 99.975, y1_w - y0_w, 40.80 - 34.65,
                           App.Vector(x0_l, y0_l, z0_l))
        shapes_local.append(box)
    return Part.makeCompound(shapes_local)


def build_virtual_memory_world():
    import FreeCAD as App
    import Part
    sticks = []
    for cy in (44.3, 52.9):
        y0 = cy - 0.675
        pcb = Part.makeBox(161.675 - 28.325, 1.35, 38.5 - 7.25, App.Vector(28.325, y0, 7.25))
        notch = Part.makeBox(101.325 - 99.825, 3.0, 39.50 - 34.50, App.Vector(99.825, cy - 1.5, 34.50))
        pcb_cut = pcb.cut(notch)
        assert pcb_cut.isValid() and len(pcb_cut.Solids) == 1
        gfs = []
        for i in IDX_LIST:
            xc = X_BASE + PITCH * i
            x0 = xc - 0.30
            gfs.append(Part.makeBox(0.60, 0.035, 38.50 - 34.50, App.Vector(x0, y0 - 0.035, 34.50)))
            gfs.append(Part.makeBox(0.60, 0.035, 38.50 - 34.50, App.Vector(x0, y0 + 1.35, 34.50)))
        assert len(gfs) == 288
        gf_comp = Part.makeCompound(gfs)
        sticks.append({"pcb": pcb_cut, "gf_comp": gf_comp, "all_shapes": [pcb_cut, gf_comp]})
    return sticks


def main():
    import FreeCAD as App
    import Part

    App.ParamGet("User parameter:BaseApp/Preferences/Document").SetBool("CreateBackupFiles", False)

    tx, ty, tz = T_VEC
    world_pl = App.Placement(App.Vector(tx, ty, tz), App.Rotation(0, 0, 0, 1))

    def to_world(sh):
        c = sh.copy()
        c.Placement = world_pl.multiply(c.Placement)
        return c

    doc = App.openDocument(str(FCSTD_PATH))
    root = doc.getObject("ComponentRoot")
    assert root is not None and root.Placement.Base.Length < 1e-9

    p33 = doc.getObject("Mainboard_X570_P033")
    p35 = doc.getObject("Mainboard_X570_P035")
    c1 = doc.getObject("DIMM_Contacts_Slot1")
    c2 = doc.getObject("DIMM_Contacts_Slot2")
    assert all(o is not None for o in (p33, p35, c1, c2))
    assert len(root.Group) == 72

    pre_component_key_info = {
        "root_has_ComponentKey": "ComponentKey" in root.PropertiesList,
        "root_ComponentKey": str(root.ComponentKey) if "ComponentKey" in root.PropertiesList else None,
        "root_Label": root.Label,
        "any_features_with_ComponentKey": sum(1 for o in root.Group if "ComponentKey" in o.PropertiesList),
    }
    p35_base_color_before = list(p35.BaseColor[:3]) if "BaseColor" in p35.PropertiesList else None

    p35_world_solids = [to_world(s) for s in p35.Shape.Solids]
    assert len(p35_world_solids) == 4
    latches_world = []
    latches_local = []
    old_keys_world = []
    p35_local_solids = list(p35.Shape.Solids)
    for s_loc, s_w in zip(p35_local_solids, p35_world_solids):
        b = s_w.BoundBox
        if b.XMin < 30.0:
            latches_world.append(bb_list(b))
            latches_local.append(s_loc)
        elif 93.0 < b.XMin < 94.0 and 95.0 < b.XMax < 96.0:
            old_keys_world.append(bb_list(b))
        else:
            raise AssertionError(f"Unexpected P035 solid bbox: {bb_list(b)}")
    assert len(latches_world) == 2 and len(old_keys_world) == 2

    # A. Update X centers of the 2 contact features
    c1.Shape = build_contact_comp_local(1, tx, ty, tz)
    c2.Shape = build_contact_comp_local(2, tx, ty, tz)
    c1.Visibility = True
    c2.Visibility = True
    assert "BaseColor" in c1.PropertiesList and "BaseColor" in c2.PropertiesList

    # B. Replace P035 keys with MO-309 key position/size (fallback Y shrink if noise > 0.001)
    p35.Shape = build_key_comp_local(latches_local, 0.0, tx, ty, tz)
    p35.Visibility = True
    y_shrink_used = 0.0
    raw_v_key_plastic, _, _ = overlap_stats([p35.Shape], [p33.Shape])
    if raw_v_key_plastic > 0.001:
        y_shrink_used = 0.02
        p35.Shape = build_key_comp_local(latches_local, y_shrink_used, tx, ty, tz)
        raw_v_key_plastic, _, _ = overlap_stats([p35.Shape], [p33.Shape])

    doc.recompute()
    assert p35.Shape.isValid() and len(p35.Shape.Solids) == 4

    # Pre-save internal checks
    c1_w = to_world(c1.Shape)
    c2_w = to_world(c2.Shape)
    p33_w = to_world(p33.Shape)
    p34_w = to_world(doc.getObject("Mainboard_X570_P034").Shape)
    p35_w = to_world(p35.Shape)

    int_c1_c2 = overlap_stats([c1_w], [c2_w])[0]
    int_c1_p33 = overlap_stats([c1_w], [p33_w])[0]
    int_c1_p34 = overlap_stats([c1_w], [p34_w])[0]
    int_c1_p35 = overlap_stats([c1_w], [p35_w])[0]
    int_c2_p33 = overlap_stats([c2_w], [p33_w])[0]
    int_c2_p34 = overlap_stats([c2_w], [p34_w])[0]
    int_c2_p35 = overlap_stats([c2_w], [p35_w])[0]
    int_p35_p33 = overlap_stats([p35_w], [p33_w])[0]

    # Contacts vs all other motherboard features
    contacts_vs_other_mb = {}
    for o in root.Group:
        if o.Name in ("DIMM_Contacts_Slot1", "DIMM_Contacts_Slot2", "Mainboard_X570_P033", "Mainboard_X570_P034", "Mainboard_X570_P035"):
            continue
        v = overlap_stats([c1_w, c2_w], [to_world(o.Shape)])[0]
        if round(v, 6) != 0.0:
            contacts_vs_other_mb[o.Name] = v

    # Virtual memory dry run pre-save
    sticks = build_virtual_memory_world()
    vmem_shapes = []
    for st in sticks:
        vmem_shapes.extend(st["all_shapes"])
    vmem_vs_mb = {}
    for o in root.Group:
        v, n_pairs, _ = overlap_stats(vmem_shapes, [to_world(o.Shape)])
        if round(v, 6) != 0.0:
            vmem_vs_mb[o.Name] = round(v, 8)

    pre_internal_all_zero = all(round(v, 6) == 0.0 for v in (
        int_c1_c2, int_c1_p33, int_c1_p34, int_c1_p35,
        int_c2_p33, int_c2_p34, int_c2_p35, int_p35_p33,
    )) and not contacts_vs_other_mb

    assert len(c1.Shape.Solids) == 288 and len(c2.Shape.Solids) == 288
    assert len(p35.Shape.Solids) == 4
    assert pre_internal_all_zero, f"pre-save internal overlaps nonzero: p35p33={int_p35_p33}, contacts_other={contacts_vs_other_mb}, c_p35={int_c1_p35},{int_c2_p35}"
    assert not vmem_vs_mb, f"pre-save virtual memory overlaps nonzero: {vmem_vs_mb}"

    doc.save()
    App.closeDocument(doc.Name)

    result = {
        "ok": True,
        "saved": True,
        "x_rule": {
            "idx_list_formula": "list(range(0, 77)) + list(range(83, 150))",
            "idx_count": len(IDX_LIST),
            "left_group": {"i_range": [0, 76], "count": 77, "first_x": X_BASE, "last_x": round(X_BASE + PITCH * 76, 6)},
            "right_group": {"i_range": [83, 149], "count": 67, "first_x": round(X_BASE + PITCH * 83, 6), "last_x": round(X_BASE + PITCH * 149, 6)},
            "skipped_grid_indices": list(range(77, 83)),
            "x_center_formula": "31.675 + 0.85 * i",
            "pitch_mm": PITCH,
        },
        "p35_old_key_world_bboxes": old_keys_world,
        "p35_kept_latch_world_bboxes": latches_world,
        "p35_key_y_shrink_mm": y_shrink_used,
        "p35_new_key_y_intervals_world_mm": [[43.0 + y_shrink_used, 45.6 - y_shrink_used], [51.6 + y_shrink_used, 54.2 - y_shrink_used]],
        "p35_base_color_before": p35_base_color_before,
        "pre_component_key_info": pre_component_key_info,
        "pre_save_checks": {
            "internal_overlaps_mm3": {
                "slot1_vs_slot2_contacts": round(int_c1_c2, 8),
                "slot1_contacts_vs_P033": round(int_c1_p33, 8),
                "slot1_contacts_vs_P034": round(int_c1_p34, 8),
                "slot1_contacts_vs_P035": round(int_c1_p35, 8),
                "slot2_contacts_vs_P033": round(int_c2_p33, 8),
                "slot2_contacts_vs_P034": round(int_c2_p34, 8),
                "slot2_contacts_vs_P035": round(int_c2_p35, 8),
                "P035_vs_P033": round(int_p35_p33, 8),
                "contacts_vs_all_other_motherboard_features": contacts_vs_other_mb,
            },
            "virtual_memory_overlaps_by_feature_mm3": vmem_vs_mb,
        },
    }
    TMP_OUT.parent.mkdir(parents=True, exist_ok=True)
    with open(str(TMP_OUT), "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)

    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(0)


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
