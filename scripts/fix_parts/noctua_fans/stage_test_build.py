import sys
sys.dont_write_bytecode = True

import os
import json
import time
import math
import traceback
from collections import Counter

import FreeCAD as App
import Part

WORK_DIR = r"C:/Users/pqcmm/AppData/Local/Temp/noctua_work"
OUT_JSON = os.path.join(WORK_DIR, "stage_test_build_result.json")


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


def make_matrix(center_y, center_z):
    k = 15.0 / 25.0
    m = App.Matrix()
    m.A11, m.A12, m.A13, m.A14 = 0.0, 0.0, k, 3.0 + 19.0 * k
    m.A21, m.A22, m.A23, m.A24 = 1.0, 0.0, 0.0, center_y
    m.A31, m.A32, m.A33, m.A34 = 0.0, 1.0, 0.0, center_z
    m.A41, m.A42, m.A43, m.A44 = 0.0, 0.0, 0.0, 1.0
    return m


def scale_frame(frame_trim, cy, cz):
    s = frame_trim.transformGeometry(make_matrix(cy, cz))
    return s


def scale_impeller(imp_shell, cy, cz, sew_tol=0.0001):
    m = make_matrix(cy, cz)
    tsh = imp_shell.transformGeometry(m)
    tsh.sewShape(sew_tol)
    sol = Part.Solid(tsh)
    return sol


def make_screw(y, z):
    head = Part.makeCylinder(3.0, 1.8, App.Vector(-1.8, y, z), App.Vector(1, 0, 0))
    shank = Part.makeCylinder(1.65, 17.2 + 0.5, App.Vector(-0.5, y, z), App.Vector(1, 0, 0))
    body = head.fuse(shank)
    slot1 = Part.makeBox(0.55, 3.8, 0.55, App.Vector(-1.85, y - 1.9, z - 0.275))
    slot2 = Part.makeBox(0.55, 0.55, 3.8, App.Vector(-1.85, y - 0.275, z - 1.9))
    s = body.cut(slot1.fuse(slot2))
    s = s.removeSplitter()
    return s


def common_vol(a, b):
    c = a.common(b)
    if c.isNull():
        return 0.0
    return round(sum(s.Volume for s in c.Solids), 6)


def main():
    t0 = time.time()
    report = {}
    App.ParamGet("User parameter:BaseApp/Preferences/Document").SetBool("CreateBackupFiles", False)
    report["SaveShapeTriangulation_pref"] = App.ParamGet("User parameter:BaseApp/Preferences/Mod/Part").GetBool("SaveShapeTriangulation", False)

    frame = load_brep("orig_Part__Feature007_NF-A8_frame-public-2.brep")
    imp_shell = load_brep("orig_Part__Feature001_NF-A8_impeller-public001.brep")
    report["orig_frame_bop_check_False"] = (lambda: (frame.check(False), True)[1])()
    report["orig_frame_surf_types"] = dict(Counter(type(f.Surface).__name__ for f in frame.Faces))

    frame_trim = frame.cut(Part.makeBox(10, 120, 120, App.Vector(40.0, -60, -60)))
    vol_before_zcut = frame_trim.Volume
    frame_trim_z = frame_trim.cut(Part.makeBox(120, 120, 10, App.Vector(-60, -60, 6.0)))
    report["zcut_check"] = {
        "vol_before": round(vol_before_zcut, 5), "vol_after": round(frame_trim_z.Volume, 5),
        "isValid": bool(frame_trim_z.isValid()), "Solids": len(frame_trim_z.Solids),
        "optBB_notri": bb_dict(frame_trim_z.optimalBoundingBox(False, False)),
    }

    frA = scale_frame(frame_trim_z, 59.5, 55.0)
    frB = scale_frame(frame_trim_z, 140.5, 55.0)
    impA = scale_impeller(imp_shell, 59.5, 55.0)
    impB = scale_impeller(imp_shell, 140.5, 55.0)

    report["impA_raw"] = {
        "isValid": bool(impA.isValid()), "Solids": len(impA.Solids), "Shells": len(impA.Shells),
        "shell_closed": bool(impA.Shells[0].isClosed()) if impA.Shells else None,
        "Volume": round(impA.Volume, 3), "common_frA": common_vol(impA, frA),
        "optBB_notri": bb_dict(impA.optimalBoundingBox(False, False)),
        "plainBB_no_tess": bb_dict(impA.BoundBox),
    }
    report["frA_surf_types"] = dict(Counter(type(f.Surface).__name__ for f in frA.Faces))

    # Export breps and reimport to check triangulation-free BoundBox
    shapes_world = {
        "frA": frA, "frB": frB, "impA": impA, "impB": impB,
    }
    holesA = [(59.5 + dy, 55.0 + dz) for dy in (-35.75, 35.75) for dz in (-35.75, 35.75)]
    holesB = [(140.5 + dy, 55.0 + dz) for dy in (-35.75, 35.75) for dz in (-35.75, 35.75)]
    screw_comp = Part.makeCompound([make_screw(y, z) for (y, z) in holesA + holesB])
    shapes_world["screws"] = screw_comp

    report["reimported_brep_no_tess_BB"] = {}
    for k, s in shapes_world.items():
        bp = os.path.join(WORK_DIR, f"staged_{k}.brep")
        s.exportBrep(bp)
        s2 = Part.Shape()
        s2.importBrep(bp)
        report["reimported_brep_no_tess_BB"][k] = {
            "plainBB": bb_dict(s2.BoundBox),
            "optBB_default": bb_dict(s2.optimalBoundingBox()),
            "optBB_notri": bb_dict(s2.optimalBoundingBox(False, False)),
        }

    # Build temp FCStd mirroring target structure
    tpath = os.path.join(WORK_DIR, "test_noctua.FCStd")
    doc = App.newDocument("TestNoctua")
    root = doc.addObject("App::Part", "ComponentRoot")
    root.addProperty("App::PropertyString", "ComponentKey", "Spec")
    root.ComponentKey = "Case_Fans_Noctua_8015"
    specs = [
        ("NF_A8_Official_Frame_A", "官方框 A", frA, (0.82, 0.78, 0.62)),
        ("NF_A8_Official_Impeller_A", "官方叶轮 A", impA, (0.32, 0.18, 0.11)),
        ("NF_A8_Official_Frame_B", "官方框 B", frB, (0.82, 0.78, 0.62)),
        ("NF_A8_Official_Impeller_B", "官方叶轮 B", impB, (0.32, 0.18, 0.11)),
        ("NF_A8_Mount_Screws", "8 颗钢螺丝", screw_comp, (0.72, 0.74, 0.78)),
    ]
    for nm, lab, sh, col in specs:
        f = doc.addObject("Part::Feature", nm)
        f.Label = lab
        f.Shape = sh
        f.addProperty("App::PropertyColor", "BaseColor", "Style")
        f.BaseColor = col
        f.Visibility = True
        root.addObject(f)
        # Note after f.Shape = sh, check f.Placement and f.Shape.BoundBox
        report.setdefault("feat_right_after_assign", {})[nm] = {
            "Placement_Base": list(f.Placement.Base),
            "Shape_Pl_Base": list(f.Shape.Placement.Base),
            "BB": bb_dict(f.Shape.BoundBox),
        }
    doc.recompute()
    doc.saveAs(tpath)
    App.closeDocument(doc.Name)
    report["temp_fcstd"] = tpath

    # Also do quick w.check now using staged shapes (before reopen)
    sys.path.insert(0, r"C:/Users/pqcmm/AppData/Local/Temp/itx200_fix_kit")
    from world_overlap_helper import WorldObstacles
    w = WorldObstacles()
    report["w_check_staged_all"] = w.check(
        list(shapes_world.values()),
        ignore_keys={"Case_Fans_Noctua_8015", "PCIe_Riser_Assembly", "PSU_Power_Cables", "Memory_DDR4_Kit"},
    )

    # Internal impeller vs frame common (both fans) and screws vs frame
    report["internal_common"] = {
        "impA_vs_frA": common_vol(impA, frA),
        "impB_vs_frB": common_vol(impB, frB),
        "impA_vs_frB": common_vol(impA, frB),
        "screws_vs_frA": common_vol(screw_comp, frA),
        "screws_vs_frB": common_vol(screw_comp, frB),
    }
    # Min clearance from screw shank surface to bore wall: compute common with slightly larger shank r to find max non-overlapping r at each hole
    max_shank_r = {}
    for idx, (hy, hz) in enumerate(holesA + holesB):
        fframe = frA if idx < 4 else frB
        lo, hi = 1.0, 3.0
        for _ in range(12):
            mid = 0.5 * (lo + hi)
            c = Part.makeCylinder(mid, 15.2, App.Vector(2.9, hy, hz), App.Vector(1, 0, 0))
            if common_vol(fframe, c) < 1e-4:
                lo = mid
            else:
                hi = mid
        max_shank_r[f"{hy},{hz}"] = round(lo, 4)
    report["max_clear_cyl_radius_in_bores"] = max_shank_r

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
