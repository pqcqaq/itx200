import sys
sys.dont_write_bytecode = True

import os
import json
import time
import traceback

import FreeCAD as App
import Part

WORK_DIR = r"C:/Users/pqcmm/AppData/Local/Temp/noctua_work"
OUT_JSON = os.path.join(WORK_DIR, "check_frame_clearance_result.json")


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


def vol_of(s):
    if s.isNull():
        return 0.0
    return round(sum(x.Volume for x in s.Solids), 5)


def main():
    t0 = time.time()
    report = {}
    frame = load_brep("orig_Part__Feature007_NF-A8_frame-public-2.brep")
    imp_solid = load_brep("impeller_solid_4.brep")

    # Volume probes on frame
    b_above_6 = Part.makeBox(120, 120, 10, App.Vector(-60, -60, 6.00001))
    b_above_6_fine = Part.makeBox(120, 120, 10, App.Vector(-60, -60, 6.001))
    b_below_m19 = Part.makeBox(120, 120, 10, App.Vector(-60, -60, -30))
    report["vol_frame_Z_above_6.00001"] = vol_of(frame.common(b_above_6))
    report["vol_frame_Z_above_6.001"] = vol_of(frame.common(b_above_6_fine))
    report["vol_frame_Z_below_-19"] = vol_of(frame.common(b_below_m19))
    report["vol_frame_X_gt_40.0005"] = vol_of(frame.common(Part.makeBox(10, 120, 120, App.Vector(40.0005, -60, -60))))
    report["vol_frame_X_lt_-40.0005"] = vol_of(frame.common(Part.makeBox(10, 120, 120, App.Vector(-50, -60, -60))))
    report["vol_frame_Y_gt_40.0005"] = vol_of(frame.common(Part.makeBox(120, 10, 120, App.Vector(-60, 40.0005, -60))))
    report["vol_frame_Y_lt_-40.0005"] = vol_of(frame.common(Part.makeBox(120, 10, 120, App.Vector(-60, -50, -60))))

    # opt BB without triangulation on faces 590, 640, 648
    f_info = []
    for idx in (590, 640, 648):
        f = frame.Faces[idx]
        pts, _ = f.tessellate(0.005)
        maxz = max(p.z for p in pts) if pts else None
        f_info.append({
            "idx": idx,
            "optBB_no_tri": bb_dict(f.optimalBoundingBox(False, False)),
            "optBB_tri": bb_dict(f.optimalBoundingBox(True, False)),
            "mesh_zmax": maxz,
        })
    report["patch_optBB"] = f_info

    # Trim 0.1mm arrow at X>40 (and any microscopic >40.0005 on Y / Z>6 if real) -> planar box intersection? Use cut boxes.
    t1 = time.time()
    frame_trim = frame.cut(
        Part.makeBox(10, 120, 120, App.Vector(40.0, -60, -60)),
        0.0
    ) if False else frame.cut(Part.makeBox(10, 120, 120, App.Vector(40.0, -60, -60)))
    report["trim_cut_s"] = round(time.time() - t1, 2)
    report["frame_trim"] = {
        "isValid": bool(frame_trim.isValid()), "Solids": len(frame_trim.Solids),
        "Volume": round(frame_trim.Volume, 3),
        "optBB": bb_dict(frame_trim.optimalBoundingBox()),
        "optBB_no_tri": bb_dict(frame_trim.optimalBoundingBox(False, False)),
        "plainBB": bb_dict(frame_trim.BoundBox),
    }
    if report["vol_frame_Z_above_6.001"] > 1e-4:
        frame_trim = frame_trim.cut(Part.makeBox(120, 120, 10, App.Vector(-60, -60, 6.0)))
        report["frame_trim_also_Z6"] = {
            "isValid": bool(frame_trim.isValid()), "Solids": len(frame_trim.Solids),
            "optBB": bb_dict(frame_trim.optimalBoundingBox()),
            "optBB_no_tri": bb_dict(frame_trim.optimalBoundingBox(False, False)),
        }

    # Build pure axial scale matrix about Z=0: Z -> k*Z, then translate
    # Map Z_src=-19 -> X_world=3, Z_src=6 -> X_world=18.
    # If we rotate Z axis to X axis first, easier to do scale in Z then rotate -90 about Y? Let's do directly in matrix!
    # Want X_new = 3 + (z_src + 19)*k = 3 + 19*k + k*z_src, Y_new = y_src + cy, Z_new = z_src? No: plane axes map:
    # Choose mapping: X_world (fan axial) <- Z_src; Y_world <- X_src; Z_world <- Y_src. Then check right-handedness:
    # det [[0,0,1],[1,0,0],[0,1,0]] = +1 (cyclic permutation X<-Z, Y<-X, Z<-Y is cyclic: (X,Y,Z)->(Z,X,Y) is even permutation, det=+1!). Pure rotation + scale, no mirror!
    k = 15.0 / 25.0
    # X_new = k*z_src + (3.0 + 19.0*k) = 0.6*z_src + 14.4 (since -19*k + 3 = -11.4 + 3 = -8.4? compute: 3 - (-19)*0.6 = 3 + 11.4 = 14.4. Check: z_src=-19 -> -11.4 + 14.4 = 3.0. z_src=6 -> 3.6 + 14.4 = 18.0. Correct!)
    mA = App.Matrix()
    mA.A11, mA.A12, mA.A13, mA.A14 = 0.0, 0.0, k, 3.0 + 19.0 * k
    mA.A21, mA.A22, mA.A23, mA.A24 = 1.0, 0.0, 0.0, 59.5  # Y_world = x_src + 59.5
    mA.A31, mA.A32, mA.A33, mA.A34 = 0.0, 1.0, 0.0, 55.0  # Z_world = y_src + 55.0
    mA.A41, mA.A42, mA.A43, mA.A44 = 0.0, 0.0, 0.0, 1.0

    t2 = time.time()
    frA = frame_trim.transformGeometry(mA)
    report["transform_frame_s"] = round(time.time() - t2, 2)
    impA = imp_solid.transformGeometry(mA)
    report["transform_frame_and_imp_total_s"] = round(time.time() - t2, 2)

    report["frA"] = {
        "isValid": bool(frA.isValid()), "Solids": len(frA.Solids), "Shells": len(frA.Shells),
        "Faces": len(frA.Faces), "Volume": round(frA.Volume, 2),
        "Placement": list(frA.Placement.Base),
        "plainBB_before_tess": bb_dict(frA.BoundBox),
        "optBB": bb_dict(frA.optimalBoundingBox()),
        "optBB_no_tri": bb_dict(frA.optimalBoundingBox(False, False)),
    }
    frA.tessellate(0.05)
    report["frA"]["plainBB_after_tess"] = bb_dict(frA.BoundBox)

    report["impA"] = {
        "isValid": bool(impA.isValid()), "Solids": len(impA.Solids),
        "Faces": len(impA.Faces), "Volume": round(impA.Volume, 2),
        "Placement": list(impA.Placement.Base),
        "plainBB": bb_dict(impA.BoundBox),
        "optBB": bb_dict(impA.optimalBoundingBox()),
        "optBB_no_tri": bb_dict(impA.optimalBoundingBox(False, False)),
    }
    report["vol_ratio_frame"] = round(frA.Volume / frame_trim.Volume, 6)
    report["vol_ratio_imp"] = round(impA.Volume / imp_solid.Volume, 6)

    # Save scaled frame & impeller in Fan A world coords for reuse
    frA.exportBrep(os.path.join(WORK_DIR, "fanA_frame_test.brep"))
    impA.exportBrep(os.path.join(WORK_DIR, "fanA_impeller_test.brep"))

    # Check mounting holes on frA (cylinders with axis parallel to X)
    holesA = []
    for f in frA.Faces:
        surf = f.Surface
        if isinstance(surf, Part.Cylinder):
            ax = surf.Axis
            if abs(ax.x) > 0.99:
                c = surf.Center
                if 1.5 < surf.Radius < 3.0:
                    holesA.append({
                        "r": round(surf.Radius, 5),
                        "Y": round(c.y, 5), "Z": round(c.z, 5),
                        "XMin": round(f.BoundBox.XMin, 4), "XMax": round(f.BoundBox.XMax, 4),
                    })
    # group by rounded (Y,Z)
    hg = {}
    for h in holesA:
        key = (round(h["Y"], 2), round(h["Z"], 2))
        hg.setdefault(key, []).append(h)
    report["frA_mounting_holes_grouped"] = [
        {"Y": k[0], "Z": k[1], "r_min": min(x["r"] for x in v), "r_max": max(x["r"] for x in v), "n_faces": len(v),
         "XMin": min(x["XMin"] for x in v), "XMax": max(x["XMax"] for x in v)}
        for k, v in sorted(hg.items())
    ]

    # Bore clear radius in scaled frame along X from 3.001 to 17.999
    cyl = Part.makeCylinder(2.15, 15.0, App.Vector(3.0, 59.5 + 35.75, 55.0 + 35.75), App.Vector(1, 0, 0))
    report["frA_bore_clear_r_2.15_overlap_vol"] = vol_of(frA.common(cyl))

    # Case_Frame overlap with simple full fan boxes X[3,18]
    sys.path.insert(0, r"C:/Users/pqcmm/AppData/Local/Temp/itx200_fix_kit")
    from world_overlap_helper import WorldObstacles
    w = WorldObstacles()
    cf_solids = [w.solids[i] for i, k in enumerate(w.keys) if str(k) == "Case_Frame"]
    for tag, y0 in (("FanA_rect", 19.5), ("FanB_rect", 100.5)):
        box = Part.makeBox(15.0, 80.0, 80.0, App.Vector(3.0, y0, 15.0))
        tot = 0.0
        boxes = []
        for cs in cf_solids:
            cb = cs.BoundBox
            if cb.XMax <= 3.0 or cb.XMin >= 18.0 or cb.YMax <= y0 or cb.YMin >= y0 + 80 or cb.ZMax <= 15 or cb.ZMin >= 95:
                continue
            cc = cs.common(box)
            if not cc.isNull() and cc.Solids:
                v = sum(s.Volume for s in cc.Solids)
                if v > 1e-4:
                    tot += v
                    boxes.append({"vol": round(v, 3), "bbox": bb_dict(cc.BoundBox), "full_sol_bbox": bb_dict(cb)})
        report[tag + "_CaseFrame_overlap_in_X3_18"] = {"total_vol": round(tot, 4), "parts": boxes}

    # Also check Case_Frame overlap with our actual frA and impA for Fan A
    w_res = w.check([frA, impA], ignore_keys={"Case_Fans_Noctua_8015", "PCIe_Riser_Assembly", "PSU_Power_Cables", "Memory_DDR4_Kit"})
    report["w_check_frA_impA_no_screws"] = w_res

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
