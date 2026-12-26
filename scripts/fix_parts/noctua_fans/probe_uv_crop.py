import sys
sys.dont_write_bytecode = True

import os
import json
import time
import traceback

import FreeCAD as App
import Part

WORK_DIR = r"C:/Users/pqcmm/AppData/Local/Temp/noctua_work"
OUT_JSON = os.path.join(WORK_DIR, "probe_uv_crop_result.json")


def bb_dict(bb):
    return {
        "XMin": round(bb.XMin, 5), "XMax": round(bb.XMax, 5), "XLength": round(bb.XLength, 5),
        "YMin": round(bb.YMin, 5), "YMax": round(bb.YMax, 5), "YLength": round(bb.YLength, 5),
        "ZMin": round(bb.ZMin, 5), "ZMax": round(bb.ZMax, 5), "ZLength": round(bb.ZLength, 5),
    }


def main():
    t0 = time.time()
    report = {}
    report["Part_Face_doc"] = str(Part.Face.__doc__)

    frame = Part.Shape()
    frame.importBrep(os.path.join(WORK_DIR, "orig_Part__Feature007_NF-A8_frame-public-2.brep"))
    frame_trim = frame.cut(Part.makeBox(10, 120, 120, App.Vector(40.0, -60, -60)))

    m = App.Matrix()
    m.A11, m.A12, m.A13, m.A14 = 0.0, 0.0, 0.6, 14.4
    m.A21, m.A22, m.A23, m.A24 = 1.0, 0.0, 0.0, 59.5
    m.A31, m.A32, m.A33, m.A34 = 0.0, 1.0, 0.0, 55.0
    m.A41, m.A42, m.A43, m.A44 = 0.0, 0.0, 0.0, 1.0

    frA = frame_trim.transformGeometry(m)  # clean, unmutated input
    report["frA_clean"] = {
        "isValid": bool(frA.isValid()), "Solids": len(frA.Solids), "Faces": len(frA.Faces),
        "BB": bb_dict(frA.BoundBox), "optBB_notri": bb_dict(frA.optimalBoundingBox(False, False)),
        "Volume": round(frA.Volume, 3),
    }

    stp = os.path.join(WORK_DIR, "clean_frA.step")
    frA.exportStep(stp)
    s_back = Part.read(stp)
    report["clean_STEP_roundtrip"] = {
        "isValid": bool(s_back.isValid()), "Solids": len(s_back.Solids),
        "BB": bb_dict(s_back.BoundBox), "optBB_notri": bb_dict(s_back.optimalBoundingBox(False, False)),
        "Volume": round(s_back.Volume, 3),
    }

    report["BSplineSurface_methods"] = [m for m in dir(Part.BSplineSurface) if not m.startswith("_")]
    report["Face_methods_surface_related"] = [m for m in dir(Part.Face) if any(k in m.lower() for k in ("surf", "wire", "par", "cut", "trim", "fix", "build"))]

    # Test segment + Part.Face construction on sample faces (143, 626, 142, and a hole-adjacent face)
    tests = []
    for idx in (143, 626, 142, 147, 453):
        f = frA.Faces[idx]
        u0, u1, v0, v1 = f.ParameterRange
        entry = {
            "idx": idx, "Area_orig": round(f.Area, 5), "nWires": len(f.Wires),
            "orig_BB": bb_dict(f.BoundBox), "orig_optBB_notri": bb_dict(f.optimalBoundingBox(False, False)),
            "ParamRange": [round(u0, 5), round(u1, 5), round(v0, 5), round(v1, 5)],
        }
        try:
            surf = f.Surface.copy()
            surf.segment(u0, u1, v0, v1)
            # Try Part.Face(surf) natural bounds first (just to see surface bbox after segment)
            f_nat = Part.Face(surf)
            entry["after_segment_naturalFace_BB"] = bb_dict(f_nat.BoundBox)
            entry["after_segment_naturalFace_optBB"] = bb_dict(f_nat.optimalBoundingBox(False, False))
            # Try building with wires
            for ctor_name, ctor in [
                ("Face(surf, OuterWire)", lambda: Part.Face(surf, f.OuterWire)),
                ("Face(wires)", lambda: Part.Face(f.Wires)),
            ]:
                try:
                    if ctor_name == "Face(wires)":
                        continue
                    nf = ctor()
                    entry[ctor_name] = {
                        "Area": round(nf.Area, 5), "Area_ratio": round(nf.Area / f.Area, 6) if f.Area else None,
                        "isValid": bool(nf.isValid()), "nWires": len(nf.Wires),
                        "BB": bb_dict(nf.BoundBox), "optBB_notri": bb_dict(nf.optimalBoundingBox(False, False)),
                    }
                except Exception as e:
                    entry[ctor_name + "_err"] = str(e)
        except Exception as e:
            entry["segment_err"] = str(e) + " | " + traceback.format_exc()[-300:]
        tests.append(entry)
    report["segment_face_tests"] = tests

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
