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
OUT_JSON = os.path.join(WORK_DIR, "probe_transform_methods_result.json")


def bb_dict(bb):
    return {
        "XMin": round(bb.XMin, 5), "XMax": round(bb.XMax, 5), "XLength": round(bb.XLength, 5),
        "YMin": round(bb.YMin, 5), "YMax": round(bb.YMax, 5), "YLength": round(bb.YLength, 5),
        "ZMin": round(bb.ZMin, 5), "ZMax": round(bb.ZMax, 5), "ZLength": round(bb.ZLength, 5),
    }


def main():
    t0 = time.time()
    report = {}
    methods = [m for m in dir(Part.Shape) if not m.startswith("_")]
    report["interesting_shape_methods"] = [
        m for m in methods if any(k in m.lower() for k in ("transform", "scale", "canon", "analy", "simpl", "nurb", "convert", "matrix", "fix", "clean", "sew", "solid"))
    ]
    report["Part_module_funcs"] = [m for m in dir(Part) if any(k in m.lower() for k in ("canon", "analy", "sew", "shell", "solid", "make"))][:80]

    frame = Part.Shape()
    frame.importBrep(os.path.join(WORK_DIR, "orig_Part__Feature007_NF-A8_frame-public-2.brep"))
    frame_trim = frame.cut(Part.makeBox(10, 120, 120, App.Vector(40.0, -60, -60)))
    report["frame_trim_faces"] = len(frame_trim.Faces)

    m = App.Matrix()
    m.A11, m.A12, m.A13, m.A14 = 0.0, 0.0, 0.6, 14.4
    m.A21, m.A22, m.A23, m.A24 = 1.0, 0.0, 0.0, 59.5
    m.A31, m.A32, m.A33, m.A34 = 0.0, 1.0, 0.0, 55.0
    m.A41, m.A42, m.A43, m.A44 = 0.0, 0.0, 0.0, 1.0

    for name, fn in [
        ("transformShape_copyTrue_checkTrue", lambda: frame_trim.transformShape(m, True, True)),
        ("transformShape_copyTrue_checkFalse", lambda: frame_trim.transformShape(m, True, False)),
    ]:
        try:
            s = fn()
            report[name] = {
                "isValid": bool(s.isValid()), "Solids": len(s.Solids), "Faces": len(s.Faces),
                "surf_types": dict(Counter(type(f.Surface).__name__ for f in s.Faces)),
                "BB": bb_dict(s.BoundBox), "optBB": bb_dict(s.optimalBoundingBox(False, False)),
                "Volume": round(s.Volume, 3),
            }
        except Exception as e:
            report[name] = {"error": str(e), "tb": traceback.format_exc()[-300:]}

    # transformGeometry and exportStep roundtrip via Shape.exportStep
    fr = frame_trim.transformGeometry(m)
    report["transformGeometry_method_doc"] = str(fr.transformGeometry.__doc__)
    report["transformShape_method_doc"] = str(fr.transformShape.__doc__)

    stp = os.path.join(WORK_DIR, "probe_fr_exportStep.step")
    fr.exportStep(stp)
    s_back = Part.read(stp)
    report["exportStep_roundtrip"] = {
        "file_size": os.path.getsize(stp),
        "isValid": bool(s_back.isValid()), "Solids": len(s_back.Solids), "Faces": len(s_back.Faces),
        "surf_types": dict(Counter(type(f.Surface).__name__ for f in s_back.Faces)),
        "BB": bb_dict(s_back.BoundBox),
        "optBB_notri": bb_dict(s_back.optimalBoundingBox(False, False)),
        "Volume": round(s_back.Volume, 3),
    }

    # Match outlier faces 626, 143 etc back to original frame_trim faces by area ratio & proximity
    for idx in (626, 694, 143, 147, 142):
        if idx >= len(fr.Faces):
            continue
        fa = fr.Faces[idx]
        pts, _ = fa.tessellate(0.005)
        xs = [p.x for p in pts] if pts else []
        # find original face with nearest center of mass & expected area ratio ~0.6
        com = fa.CenterOfMass
        best = None
        best_d = 1e9
        for j, f0 in enumerate(frame_trim.Faces):
            # inverse transform point approx: x_orig = (x-14.4)/0.6, y_orig = y-59.5, z_orig = z-55
            pass
        # Direct inverse transform fr face center to original coords:
        inv_m = m.inverse()
        p_orig = inv_m.multVec(com)
        for j, f0 in enumerate(frame_trim.Faces):
            c0 = f0.CenterOfMass
            d = (c0 - p_orig).Length
            if d < best_d:
                best_d = d
                best = (j, f0)
        j, f0 = best
        report[f"frA_face_{idx}_origin"] = {
            "orig_idx": j, "orig_surf": type(f0.Surface).__name__,
            "orig_BB": bb_dict(f0.BoundBox), "orig_optBB_notri": bb_dict(f0.optimalBoundingBox(False, False)),
            "orig_Area": round(f0.Area, 4), "orig_Volume_of_surf_kind_info": str(f0.Surface)[:120],
            "fr_mesh_X_minmax": [round(min(xs), 5), round(max(xs), 5)] if xs else None,
            "fr_face_optBB_notri": bb_dict(fa.optimalBoundingBox(False, False)),
            "fr_face_BB": bb_dict(fa.BoundBox),
        }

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
