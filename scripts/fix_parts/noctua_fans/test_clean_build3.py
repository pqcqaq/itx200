import sys
sys.dont_write_bytecode = True

import os
import json
import time
import math
import traceback

import FreeCAD as App
import Part

WORK_DIR = r"C:/Users/pqcmm/AppData/Local/Temp/noctua_work"
OUT_JSON = os.path.join(WORK_DIR, "test_clean_build3_result.json")


def bb_dict(bb):
    return {
        "XMin": round(bb.XMin, 6), "XMax": round(bb.XMax, 6), "XLength": round(bb.XLength, 6),
        "YMin": round(bb.YMin, 6), "YMax": round(bb.YMax, 6), "YLength": round(bb.YLength, 6),
        "ZMin": round(bb.ZMin, 6), "ZMax": round(bb.ZMax, 6), "ZLength": round(bb.ZLength, 6),
    }


def load_brep(name):
    s = Part.Shape()
    s.importBrep(os.path.join(WORK_DIR, name))
    return s


def common_vol(a, b):
    c = a.common(b)
    if c.isNull():
        return 0.0
    return round(sum(s.Volume for s in c.Solids), 6)


def make_screw(y, z):
    head = Part.makeCylinder(3.0, 1.8, App.Vector(-1.8, y, z), App.Vector(1, 0, 0))
    shank = Part.makeCylinder(1.65, 17.2 + 0.5, App.Vector(-0.5, y, z), App.Vector(1, 0, 0))
    body = head.fuse(shank)
    slot1 = Part.makeBox(0.55, 3.8, 0.55, App.Vector(-1.85, y - 1.9, z - 0.275))
    slot2 = Part.makeBox(0.55, 0.55, 3.8, App.Vector(-1.85, y - 0.275, z - 1.9))
    return body.cut(slot1.fuse(slot2)).removeSplitter()


def main():
    t0 = time.time()
    report = {}
    App.ParamGet("User parameter:BaseApp/Preferences/Document").SetBool("CreateBackupFiles", False)

    frame = load_brep("orig_Part__Feature007_NF-A8_frame-public-2.brep")
    imp_shell = load_brep("orig_Part__Feature001_NF-A8_impeller-public001.brep")

    # Rebuild clean source frame f2 (arrow + 3 UV overshoot tiny rim fillets trimmed)
    f1 = frame.cut(Part.makeBox(10, 120, 120, App.Vector(40.0, -60, -60)))
    f2 = f1
    for i, f in enumerate(f1.Faces):
        ob = f.optimalBoundingBox(False, False)
        if ob.ZMax > 6.01 or ob.ZMin < -19.01 or ob.XMax > 40.01 or ob.XMin < -40.01 or ob.YMax > 40.01 or ob.YMin < -40.01:
            pts, _ = f1.Faces[i].tessellate(0.02)
            x0, x1 = min(p.x for p in pts) - 0.15, max(p.x for p in pts) + 0.15
            y0, y1 = min(p.y for p in pts) - 0.15, max(p.y for p in pts) + 0.15
            f2 = f2.cut(Part.makeBox(x1 - x0, y1 - y0, 7.0 - 5.4, App.Vector(x0, y0, 5.4)))
    report["f2_valid"] = bool(f2.isValid())

    # Fan A in world/local coords: X_new = 0.6*z_src + 14.4, Y_new = x_src + 59.5, Z_new = y_src + 55.0
    mA = App.Matrix()
    mA.A11, mA.A12, mA.A13, mA.A14 = 0.0, 0.0, 0.6, 14.4
    mA.A21, mA.A22, mA.A23, mA.A24 = 1.0, 0.0, 0.0, 59.5
    mA.A31, mA.A32, mA.A33, mA.A34 = 0.0, 1.0, 0.0, 55.0
    mA.A41, mA.A42, mA.A43, mA.A44 = 0.0, 0.0, 0.0, 1.0

    frA_scaled = f2.transformGeometry(mA)
    report["frA_scaled_valid"] = bool(frA_scaled.isValid())
    # Cut analytic mounting bore cylinders r=2.20 (into solid wall 0.05mm around original 2.1514 bore)
    frA = frA_scaled
    for dy in (-35.75, 35.75):
        for dz in (-35.75, 35.75):
            cyl = Part.makeCylinder(2.20, 16.0, App.Vector(2.5, 59.5 + dy, 55.0 + dz), App.Vector(1, 0, 0))
            frA = frA.cut(cyl)
    report["frA_after_bore_cut"] = {"isValid": bool(frA.isValid()), "Solids": len(frA.Solids), "Faces": len(frA.Faces)}
    # If cut made invalid, try fix small
    if not frA.isValid():
        frA.fix(1e-4, 1e-5, 0.01)
        report["frA_fix_result_valid"] = bool(frA.isValid())

    # Fan B: rigid translate by +81.0 in Y from Fan A
    frB = frA.copy()
    frB.translate(App.Vector(0.0, 81.0, 0.0))

    # Impeller A: scale official shell, sew, make solid; Impeller B: rigid translate
    tsh = imp_shell.transformGeometry(mA)
    tsh.sewShape(0.0001)
    impA = Part.Solid(tsh)
    impB = impA.copy()
    impB.translate(App.Vector(0.0, 81.0, 0.0))

    holesA = [(round(59.5 + dy, 5), round(55.0 + dz, 5)) for dy in (-35.75, 35.75) for dz in (-35.75, 35.75)]
    holesB = [(round(140.5 + dy, 5), round(55.0 + dz, 5)) for dy in (-35.75, 35.75) for dz in (-35.75, 35.75)]
    screws_list = [make_screw(y, z) for (y, z) in holesA + holesB]
    screws = Part.makeCompound(screws_list)

    tpath = os.path.join(WORK_DIR, "test_noctua3.FCStd")
    doc = App.newDocument("Case_Fans_Noctua_8015")
    root = doc.addObject("App::Part", "ComponentRoot")
    root.addProperty("App::PropertyString", "ComponentKey", "Spec")
    root.ComponentKey = "Case_Fans_Noctua_8015"
    specs = [
        ("NF_A8_Official_Frame_A", "Frame A", frA, (0.82, 0.78, 0.62)),
        ("NF_A8_Official_Frame_B", "Frame B", frB, (0.82, 0.78, 0.62)),
        ("NF_A8_Official_Impeller_A", "Imp A", impA, (0.32, 0.18, 0.11)),
        ("NF_A8_Official_Impeller_B", "Imp B", impB, (0.32, 0.18, 0.11)),
        ("NF_A8_Mount_Screws", "Screws", screws, (0.72, 0.74, 0.78)),
    ]
    for nm, lab, sh, col in specs:
        f = doc.addObject("Part::Feature", nm)
        f.Label = lab
        f.Shape = sh
        f.addProperty("App::PropertyColor", "BaseColor", "Style")
        f.BaseColor = col
        f.Visibility = True
        root.addObject(f)
    doc.recompute()
    report["saved_shapes_summary"] = {}
    for nm, _, _, _ in specs:
        o = doc.getObject(nm)
        report["saved_shapes_summary"][nm] = {
            "isValid": bool(o.Shape.isValid()), "Solids": len(o.Shape.Solids),
            "Shells": len(o.Shape.Shells), "Faces": len(o.Shape.Faces),
            "Placement": list(o.Placement.Base),
            "optBB": bb_dict(o.Shape.optimalBoundingBox()),
            "plainBB": bb_dict(o.Shape.BoundBox),
            "Vol": round(o.Shape.Volume, 3),
        }
    doc.saveAs(tpath)
    App.closeDocument(doc.Name)
    report["time_s"] = round(time.time() - t0, 2)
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
