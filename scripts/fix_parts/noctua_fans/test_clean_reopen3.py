import sys
sys.dont_write_bytecode = True

import os
import json
import time
import traceback

import FreeCAD as App
import Part

WORK_DIR = r"C:/Users/pqcmm/AppData/Local/Temp/noctua_work"
OUT_JSON = os.path.join(WORK_DIR, "test_clean_reopen3_result.json")
FCSTD = os.path.join(WORK_DIR, "test_noctua3.FCStd")


def bb_dict(bb):
    return {
        "XMin": round(bb.XMin, 6), "XMax": round(bb.XMax, 6), "XLength": round(bb.XLength, 6),
        "YMin": round(bb.YMin, 6), "YMax": round(bb.YMax, 6), "YLength": round(bb.YLength, 6),
        "ZMin": round(bb.ZMin, 6), "ZMax": round(bb.ZMax, 6), "ZLength": round(bb.ZLength, 6),
    }


def common_vol(a, b):
    c = a.common(b)
    if c.isNull():
        return 0.0
    return round(sum(s.Volume for s in c.Solids), 6)


def hole_info(frame_shape, cy, cz):
    cyls = {}
    for f in frame_shape.Faces:
        s = f.Surface
        if isinstance(s, Part.Cylinder) and abs(s.Axis.x) > 0.99 and 1.8 < s.Radius < 2.8:
            key = (round(s.Center.y, 5), round(s.Center.z, 5))
            cyls.setdefault(key, []).append(round(s.Radius, 5))
    res = []
    for (y, z), rs in sorted(cyls.items()):
        if abs(abs(y - cy) - 35.75) < 0.2 and abs(abs(z - cz) - 35.75) < 0.2:
            res.append({"Y": y, "Z": z, "r_min": min(rs), "r_max": max(rs), "n_faces": len(rs),
                        "offset_from_center": [round(y - cy, 5), round(z - cz, 5)]})
    return res


def pitches(bores):
    pts = [(b["Y"], b["Z"]) for b in bores]
    return sorted([round(((pts[i][0] - pts[j][0]) ** 2 + (pts[i][1] - pts[j][1]) ** 2) ** 0.5, 5)
                   for i in range(len(pts)) for j in range(i + 1, len(pts))])


def main():
    t0 = time.time()
    res = {"fcstd_path": FCSTD}
    doc = App.openDocument(FCSTD)
    root = doc.getObject("ComponentRoot")
    res["root"] = {
        "exists": root is not None,
        "Label": root.Label,
        "ComponentKey": root.ComponentKey,
        "Placement_Base": list(root.Placement.Base),
        "Placement_Rot": list(root.Placement.Rotation.Q),
        "Group_names": [o.Name for o in root.Group],
    }
    feats = [o for o in root.Group if o.TypeId == "Part::Feature"]
    res["n_features_in_root_group"] = len(feats)
    all_feats = [o for o in doc.Objects if o.TypeId == "Part::Feature"]
    res["n_all_Part_features_in_doc"] = len(all_feats)
    old_left = [o.Name for o in all_feats if o.Name.startswith("Case_Fans_Noctua_8015_P")]
    res["old_features_remaining"] = old_left

    fmap = {}
    res["features"] = {}
    world_shapes = []
    for f in feats:
        sh = f.Shape
        # world shape: root placement identity; compute via getGlobalPlacement to be exact
        ws = sh.copy()
        pl = f.getGlobalPlacement()
        local_pl = f.Placement
        # sh already includes f.Placement; for direct child of root with root placement identity, sh world placement == f.getGlobalPlacement
        ws.Placement = pl
        fmap[f.Name] = ws
        res["features"][f.Name] = {
            "Label": f.Label,
            "Shape_not_null": not sh.isNull(),
            "isValid": bool(sh.isValid()),
            "Solids": len(sh.Solids), "Shells": len(sh.Shells), "Faces": len(sh.Faces),
            "Visibility": bool(f.Visibility),
            "BaseColor": [round(float(x), 4) for x in f.BaseColor] if "BaseColor" in f.PropertiesList else None,
            "Placement_Base": list(f.Placement.Base),
            "Placement_Rot": list(f.Placement.Rotation.Q),
            "Volume": round(sh.Volume, 3),
            "optBB": bb_dict(sh.optimalBoundingBox()),
            "plainBB_untriangulated": bb_dict(sh.BoundBox),
        }
        world_shapes.append(ws)

    fa = fmap["NF_A8_Official_Frame_A"]
    fb = fmap["NF_A8_Official_Frame_B"]
    ia = fmap["NF_A8_Official_Impeller_A"]
    ib = fmap["NF_A8_Official_Impeller_B"]
    sc = fmap["NF_A8_Mount_Screws"]

    ba = hole_info(fa, 59.5, 55.0)
    bb = hole_info(fb, 140.5, 55.0)
    res["holes_A_cylinders"] = ba
    res["holes_B_cylinders"] = bb
    res["holes_A_pairwise_distances"] = pitches(ba)
    res["holes_B_pairwise_distances"] = pitches(bb)

    expected_A = sorted([(round(59.5 + dy, 5), round(55.0 + dz, 5)) for dy in (-35.75, 35.75) for dz in (-35.75, 35.75)])
    expected_B = sorted([(round(140.5 + dy, 5), round(55.0 + dz, 5)) for dy in (-35.75, 35.75) for dz in (-35.75, 35.75)])
    got_A = sorted([(b["Y"], b["Z"]) for b in ba])
    got_B = sorted([(b["Y"], b["Z"]) for b in bb])
    res["holes_A_match_case_exact"] = (got_A == expected_A)
    res["holes_B_match_case_exact"] = (got_B == expected_B)
    res["max_hole_center_deviation_mm"] = max(
        [abs(g[0] - e[0]) for g, e in zip(got_A, expected_A)] +
        [abs(g[1] - e[1]) for g, e in zip(got_A, expected_A)] +
        [abs(g[0] - e[0]) for g, e in zip(got_B, expected_B)] +
        [abs(g[1] - e[1]) for g, e in zip(got_B, expected_B)] + [0.0]
    )

    # Clearance radius binary search per hole in reopened frames
    clear_r = {}
    for tag, fr, hlist in (("A", fa, expected_A), ("B", fb, expected_B)):
        for (hy, hz) in hlist:
            lo, hi = 1.0, 3.0
            for _ in range(12):
                mid = 0.5 * (lo + hi)
                c = Part.makeCylinder(mid, 15.0, App.Vector(3.0, hy, hz), App.Vector(1, 0, 0))
                if common_vol(fr, c) < 1e-4:
                    lo = mid
                else:
                    hi = mid
            clear_r[f"{tag}:{hy},{hz}"] = round(lo, 4)
    res["bore_clear_radii_reopened"] = clear_r

    # Screw checks
    res["screw_solids_bboxes"] = []
    for i, s in enumerate(sc.Solids):
        res["screw_solids_bboxes"].append({
            "idx": i, "isValid": bool(s.isValid()),
            "optBB": bb_dict(s.optimalBoundingBox()),
            "BB": bb_dict(s.BoundBox),
        })
    res["common_volumes_reopened"] = {
        "impA_vs_frA": common_vol(ia, fa),
        "impB_vs_frB": common_vol(ib, fb),
        "screws_vs_frA": common_vol(sc, fa),
        "screws_vs_frB": common_vol(sc, fb),
        "screws_vs_impA": common_vol(sc, ia),
        "screws_vs_impB": common_vol(sc, ib),
        "shanks_vs_frameA_min_clear_margin_mm": round(min(clear_r.values()) - 1.65, 4),
    }

    sys.path.insert(0, r"C:/Users/pqcmm/AppData/Local/Temp/itx200_fix_kit")
    from world_overlap_helper import WorldObstacles
    w = WorldObstacles()
    res["w_check_reopened_all"] = w.check(
        world_shapes,
        ignore_keys={"Case_Fans_Noctua_8015", "PCIe_Riser_Assembly", "PSU_Power_Cables", "Memory_DDR4_Kit"},
    )
    # Also check w.check on screws alone to verify Case_Frame overlap 0 explicitly
    res["w_check_reopened_screws_only"] = w.check(
        [sc],
        ignore_keys={"Case_Fans_Noctua_8015", "PCIe_Riser_Assembly", "PSU_Power_Cables", "Memory_DDR4_Kit"},
    )
    App.closeDocument(doc.Name)
    res["time_s"] = round(time.time() - t0, 2)

    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(res, f, indent=2, ensure_ascii=False)
    print("WROTE", OUT_JSON)


try:
    main()
    os._exit(0)
except Exception as e:
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump({"error": str(e), "traceback": traceback.format_exc()}, f, indent=2, ensure_ascii=False)
    os._exit(1)
