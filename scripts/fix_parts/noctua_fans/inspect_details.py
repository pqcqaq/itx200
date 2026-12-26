import sys
sys.dont_write_bytecode = True

import os
import json
import time
import traceback

import FreeCAD as App
import Part

WORK_DIR = r"C:/Users/pqcmm/AppData/Local/Temp/noctua_work"
OUT_JSON = os.path.join(WORK_DIR, "inspect_details_result.json")


def bb_dict(bb):
    return {
        "XMin": round(bb.XMin, 5), "XMax": round(bb.XMax, 5), "XLength": round(bb.XLength, 5),
        "YMin": round(bb.YMin, 5), "YMax": round(bb.YMax, 5), "YLength": round(bb.YLength, 5),
        "ZMin": round(bb.ZMin, 5), "ZMax": round(bb.ZMax, 5), "ZLength": round(bb.ZLength, 5),
    }


def load_brep(name):
    s = Part.Shape()
    s.importBrep(os.path.join(WORK_DIR, name))
    return s


def common_vol(a, b):
    try:
        c = a.common(b)
        if c.isNull():
            return 0.0, 0
        v = sum(s.Volume for s in c.Solids) if c.Solids else abs(c.Volume)
        return round(v, 5), len(c.Solids)
    except Exception as e:
        return str(e), -1


def main():
    t0 = time.time()
    report = {}
    frame = load_brep("orig_Part__Feature007_NF-A8_frame-public-2.brep")
    imp_shell = load_brep("orig_Part__Feature001_NF-A8_impeller-public001.brep")
    ring = load_brep("orig_Part__Feature_NF-A8_impeller-public.brep")
    label = load_brep("orig_Part__Feature011_Fan-Label-D29mm-Regular.brep")
    imp_solid = load_brep("impeller_solid_4.brep")

    report["optimalBB_doc"] = str(frame.optimalBoundingBox.__doc__)
    report["imp_solid"] = {
        "Solids": len(imp_solid.Solids), "isValid": bool(imp_solid.isValid()),
        "Volume": round(imp_solid.Volume, 3), "ShapeType": imp_solid.ShapeType,
        "BoundBox": bb_dict(imp_solid.BoundBox),
        "tightBB": bb_dict(imp_solid.optimalBoundingBox()),
        "Placement": list(imp_solid.Placement.Base),
    }

    # Inspect frame protruding faces
    protruding = []
    for i, f in enumerate(frame.Faces):
        ob = f.optimalBoundingBox()
        if ob.XMax > 40.001 or ob.XMin < -40.001 or ob.YMax > 40.001 or ob.YMin < -40.001 or ob.ZMax > 6.001 or ob.ZMin < -19.001:
            vxs = [[round(v.X, 4), round(v.Y, 4), round(v.Z, 4)] for v in f.Vertexes]
            vmax = [round(max(v.X for v in f.Vertexes), 4), round(max(v.Y for v in f.Vertexes), 4), round(max(v.Z for v in f.Vertexes), 4)]
            vmin = [round(min(v.X for v in f.Vertexes), 4), round(min(v.Y for v in f.Vertexes), 4), round(min(v.Z for v in f.Vertexes), 4)]
            protruding.append({
                "idx": i, "surf": type(f.Surface).__name__, "Area": round(f.Area, 4),
                "optBB": bb_dict(ob), "plainBB": bb_dict(f.BoundBox),
                "vmax": vmax, "vmin": vmin, "n_verts": len(vxs),
            })
    report["frame_protruding_faces"] = protruding
    report["frame_vertex_extrema"] = {
        "XMin": min(v.X for v in frame.Vertexes), "XMax": max(v.X for v in frame.Vertexes),
        "YMin": min(v.Y for v in frame.Vertexes), "YMax": max(v.Y for v in frame.Vertexes),
        "ZMin": min(v.Z for v in frame.Vertexes), "ZMax": max(v.Z for v in frame.Vertexes),
    }

    # Overlaps with solidified impeller
    report["overlaps_with_imp_solid"] = {
        "imp_vs_frame": common_vol(imp_solid, frame),
        "imp_vs_ring": common_vol(imp_solid, ring),
        "imp_vs_label": common_vol(imp_solid, label),
        "ring_vs_frame": common_vol(ring, frame),
        "ring_vs_label": common_vol(ring, label),
        "label_vs_frame": common_vol(label, frame),
    }
    # Impeller vs frame distance (min distance)
    try:
        d, pts, info = imp_solid.distToShape(frame)
        report["imp_to_frame_mindist"] = round(d, 4)
    except Exception as e:
        report["imp_to_frame_mindist"] = str(e)

    # If ring overlaps imp_solid, try fuse speed/validity
    t1 = time.time()
    if isinstance(report["overlaps_with_imp_solid"]["imp_vs_ring"], tuple) and report["overlaps_with_imp_solid"]["imp_vs_ring"][0] > 0.01:
        fused = imp_solid.fuse(ring)
        report["imp_fuse_ring"] = {
            "Solids": len(fused.Solids), "isValid": bool(fused.isValid()),
            "Volume": round(fused.Volume, 3), "time_s": round(time.time() - t1, 2),
        }
        if fused.isValid():
            fused.exportBrep(os.path.join(WORK_DIR, "impeller_with_ring_fused.brep"))

    # Case_Frame near fans from flat_world snapshot
    sys.path.insert(0, r"C:/Users/pqcmm/AppData/Local/Temp/itx200_fix_kit")
    from world_overlap_helper import WorldObstacles
    w = WorldObstacles()
    report["world_keys"] = sorted(set(str(k) for k in w.keys))
    cf_indices = [i for i, k in enumerate(w.keys) if str(k) == "Case_Frame"]
    region = Part.makeBox(30.0, 180.0, 110.0, App.Vector(-5.0, 10.0, 0.0))
    near_cf = []
    for i in cf_indices:
        sol = w.solids[i]
        b = sol.BoundBox
        if b.XMin > 20 or b.XMax < -5 or b.YMin > 190 or b.YMax < 10 or b.ZMin > 110 or b.ZMax < 0:
            continue
        c = sol.common(region)
        if not c.isNull() and c.Volume > 1e-6:
            near_cf.append({
                "label": w.labels[i], "obj": w.objnames[i], "bbox": bb_dict(b),
                "vol_in_region": round(c.Volume, 2),
                "bbox_in_region": bb_dict(c.BoundBox),
            })
    report["case_frame_near_fans"] = near_cf

    # Measure Case_Frame hole centers and radii at X in [0,3] near expected 8 hole coords
    expected = []
    for cy, cz in [(59.5, 55.0), (140.5, 55.0)]:
        for dy in (-35.75, 35.75):
            for dz in (-35.75, 35.75):
                expected.append((cy + dy, cz + dz))
    cf_solids = [w.solids[i] for i in cf_indices]
    hole_check = []
    for (hy, hz) in expected:
        # Probe clear radius along X in [-0.01, 3.01] centered at (hy, hz) parallel to X
        lo, hi = 0.2, 3.5
        for _ in range(14):
            mid = 0.5 * (lo + hi)
            cyl = Part.makeCylinder(mid, 3.04, App.Vector(-0.02, hy, hz), App.Vector(1, 0, 0))
            ov = 0.0
            for cs in cf_solids:
                cb = cs.BoundBox
                if cb.XMax < -0.02 or cb.XMin > 3.02 or cb.YMax < hy - 4 or cb.YMin > hy + 4 or cb.ZMax < hz - 4 or cb.ZMin > hz + 4:
                    continue
                cc = cs.common(cyl)
                if not cc.isNull() and cc.Solids:
                    ov += cc.Volume
            if ov < 1e-3:
                lo = mid
            else:
                hi = mid
        # Also find minimum X of frame material inside radius 4 around hole
        probe = Part.makeCylinder(4.0, 3.2, App.Vector(-0.1, hy, hz), App.Vector(1, 0, 0))
        xs = []
        for cs in cf_solids:
            cb = cs.BoundBox
            if cb.XMax < -0.1 or cb.XMin > 3.1 or cb.YMax < hy - 5 or cb.YMin > hy + 5 or cb.ZMax < hz - 5 or cb.ZMin > hz + 5:
                continue
            cc = cs.common(probe)
            if not cc.isNull() and cc.Solids:
                xs.extend([(round(cc.BoundBox.XMin, 4), round(cc.BoundBox.XMax, 4))])
        hole_check.append({"Y": round(hy, 3), "Z": round(hz, 3), "clear_radius_along_X_-0.02_to_3.02": round(lo, 4), "frame_material_X_spans_within_R4": xs})
    report["case_frame_hole_checks"] = hole_check

    report["total_s"] = round(time.time() - t0, 2)
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
    print("WROTE", OUT_JSON)


try:
    main()
    os._exit(0)
except Exception as e:
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump({"error": str(e), "traceback": traceback.format_exc()}, f, indent=2, ensure_ascii=False)
    os._exit(1)
