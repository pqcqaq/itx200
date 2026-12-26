import sys
sys.dont_write_bytecode = True

import os
import json
import time
import traceback
from collections import Counter

import FreeCAD as App
import Part

WORK_DIR = r"C:/Users/pqcmm/AppData/Local/Temp/noctua_work"
OUT_JSON = os.path.join(WORK_DIR, "test_scale_order_result.json")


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


def reimport_clean(shape, tag):
    bp = os.path.join(WORK_DIR, f"tmp_clean_{tag}.brep")
    shape.exportBrep(bp)
    s2 = Part.Shape()
    s2.importBrep(bp)
    return s2


def bbs_all(shape):
    return {
        "plainBB": bb_dict(shape.BoundBox),
        "optBB_def": bb_dict(shape.optimalBoundingBox()),
        "optBB_notri": bb_dict(shape.optimalBoundingBox(False, False)),
        "isValid": bool(shape.isValid()),
        "Solids": len(shape.Solids),
        "Faces": len(shape.Faces),
        "surf_types": dict(Counter(type(f.Surface).__name__ for f in shape.Faces)),
    }


def main():
    t0 = time.time()
    report = {}
    k = 15.0 / 25.0

    frame = load_brep("orig_Part__Feature007_NF-A8_frame-public-2.brep")
    imp_shell = load_brep("orig_Part__Feature001_NF-A8_impeller-public001.brep")
    frame_trim = frame.cut(Part.makeBox(10, 120, 120, App.Vector(40.0, -60, -60)))

    # Pure diagonal axial scale in source Z, then rigid rotation mapping (X_src,Y_src,Z_src) -> (Y_world, Z_world, X_world)
    mz = App.Matrix()
    mz.A11, mz.A22, mz.A33, mz.A44 = 1.0, 1.0, k, 1.0

    t1 = time.time()
    fr_z = frame_trim.transformGeometry(mz)
    report["t_fr_z_s"] = round(time.time() - t1, 2)
    report["fr_z_local"] = bbs_all(reimport_clean(fr_z, "fr_z_local"))

    # Rigid rotation via Placement
    rot = App.Rotation(App.Vector(0, 1, 0), App.Vector(0, 0, 1), App.Vector(1, 0, 0))
    report["rot_check_Z_to"] = list(rot.multVec(App.Vector(0, 0, 1)))
    report["rot_check_X_to"] = list(rot.multVec(App.Vector(1, 0, 0)))
    report["rot_check_Y_to"] = list(rot.multVec(App.Vector(0, 1, 0)))

    # In local scaled coords, z_new_local = k * z_src; z_src=-19 -> -11.4, z_src=6 -> 3.6.
    # After rot: local X = k*z_src. Want world X = 3.0 at z_src=-19 -> world X = local X + 14.4.
    # Y_world = x_src + 59.5 (since local Y = x_src) -> dy = 59.5.
    # Z_world = y_src + 55.0 (since local Z = y_src) -> dz = 55.0.
    frA_rigid = fr_z.copy()
    frA_rigid.Placement = App.Placement(App.Vector(14.4, 59.5, 55.0), rot)
    frA_clean = reimport_clean(frA_rigid, "frA_rigid")
    report["frA_rigid_clean"] = bbs_all(frA_clean)

    # Per-face plainBB outliers on frA_clean
    outliers = []
    for i, f in enumerate(frA_clean.Faces):
        bb = f.BoundBox
        if bb.XMax > 18.02 or bb.XMin < 2.98 or bb.YMax > 99.52 or bb.YMin < 19.48 or bb.ZMax > 95.02 or bb.ZMin < 14.98:
            outliers.append({
                "idx": i, "surf": type(f.Surface).__name__, "Area": round(f.Area, 4),
                "BB": bb_dict(bb),
                "optBB_notri": bb_dict(f.optimalBoundingBox(False, False)),
            })
    report["frA_rigid_face_BB_outliers"] = outliers

    # Also impeller with pure diag scale + rigid rotation
    imp_z = imp_shell.transformGeometry(mz)
    imp_z.sewShape(0.0001)
    imp_sol_z = Part.Solid(imp_z)
    impA_rigid = imp_sol_z.copy()
    impA_rigid.Placement = App.Placement(App.Vector(14.4, 59.5, 55.0), rot)
    impA_clean = reimport_clean(impA_rigid, "impA_rigid")
    report["impA_rigid_clean"] = bbs_all(impA_clean)
    report["impA_vs_frA_common"] = round(sum(s.Volume for s in impA_clean.common(frA_clean).Solids), 6)

    # Export reference single-fan STEP to temp to check STEP roundtrip bbox
    step_tmp = os.path.join(WORK_DIR, "test_single_fan.step")
    Part.export([frA_clean, impA_clean], step_tmp)
    s_read = Part.read(step_tmp)
    report["single_fan_step_roundtrip"] = {
        "Solids": len(s_read.Solids), "isValid": bool(s_read.isValid()),
        "BB": bb_dict(s_read.BoundBox),
        "sol_BBs": [bb_dict(s.BoundBox) for s in s_read.Solids],
    }

    # Test SaveShapeTriangulation=True on FCStd (in-memory param, restored right after save)
    p = App.ParamGet("User parameter:BaseApp/Preferences/Mod/Part")
    orig_save_tri = p.GetBool("SaveShapeTriangulation", False)
    p.SetBool("SaveShapeTriangulation", True)
    doc = App.newDocument("TestTri")
    root = doc.addObject("App::Part", "ComponentRoot")
    frA_t = frA_clean.copy()
    frA_t.tessellate(0.02)
    f1 = doc.addObject("Part::Feature", "NF_A8_Official_Frame_A")
    f1.Shape = frA_t
    root.addObject(f1)
    doc.recompute()
    fc_t = os.path.join(WORK_DIR, "test_tri.FCStd")
    doc.saveAs(fc_t)
    p.SetBool("SaveShapeTriangulation", orig_save_tri)
    App.closeDocument(doc.Name)
    report["test_tri_fcstd_size_MB"] = round(os.path.getsize(fc_t) / 1e6, 3)
    report["test_tri_fcstd_path"] = fc_t

    # Also export frA_rigid with analytic-check cylinders?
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
