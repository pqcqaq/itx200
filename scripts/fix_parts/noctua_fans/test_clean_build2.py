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
OUT_JSON = os.path.join(WORK_DIR, "test_clean_build2_result.json")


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


def reimport_clean(shape, tag):
    bp = os.path.join(WORK_DIR, f"cb2_{tag}.brep")
    shape.exportBrep(bp)
    s2 = Part.Shape()
    s2.importBrep(bp)
    return s2


def make_matrix(cy, cz):
    k = 15.0 / 25.0
    m = App.Matrix()
    m.A11, m.A12, m.A13, m.A14 = 0.0, 0.0, k, 3.0 + 19.0 * k
    m.A21, m.A22, m.A23, m.A24 = 1.0, 0.0, 0.0, cy
    m.A31, m.A32, m.A33, m.A34 = 0.0, 1.0, 0.0, cz
    m.A41, m.A42, m.A43, m.A44 = 0.0, 0.0, 0.0, 1.0
    return m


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


def find_bore_cylinders(frame_shape, cy, cz):
    found = {}
    for f in frame_shape.Faces:
        s = f.Surface
        if isinstance(s, Part.Cylinder) and abs(s.Axis.x) > 0.99 and 1.5 < s.Radius < 3.0:
            key = (round(s.Center.y, 4), round(s.Center.z, 4))
            found.setdefault(key, []).append(round(s.Radius, 5))
    out = []
    for (y, z), rs in sorted(found.items()):
        if abs(abs(y - cy) - 35.75) < 0.2 and abs(abs(z - cz) - 35.75) < 0.2:
            out.append({"Y": y, "Z": z, "r_min": min(rs), "r_max": max(rs), "faces": len(rs)})
    return out


def main():
    t0 = time.time()
    report = {}
    App.ParamGet("User parameter:BaseApp/Preferences/Document").SetBool("CreateBackupFiles", False)

    frame = load_brep("orig_Part__Feature007_NF-A8_frame-public-2.brep")
    imp_shell = load_brep("orig_Part__Feature001_NF-A8_impeller-public001.brep")

    # Step 1: remove 0.1mm embossed arrow on side X>40 and the 3 tiny UV-overshooting patches at Z_src>6.0 UV box
    f1 = frame.cut(Part.makeBox(10, 120, 120, App.Vector(40.0, -60, -60)))
    v1 = f1.Volume
    # Find faces whose analytic UV-box optBB exceeds Z=6.01 or X/Y beyond 40.001
    bad_faces = []
    for i, f in enumerate(f1.Faces):
        ob = f.optimalBoundingBox(False, False)
        if ob.ZMax > 6.01 or ob.ZMin < -19.01 or ob.XMax > 40.01 or ob.XMin < -40.01 or ob.YMax > 40.01 or ob.YMin < -40.01:
            bad_faces.append((i, f.BoundBox, ob, round(f.Area, 4)))
    report["bad_uv_faces_before_box_trim"] = [
        {"idx": i, "BB": bb_dict(bb), "optBB": bb_dict(ob), "Area": a} for (i, bb, ob, a) in bad_faces
    ]

    # Cut small boxes around bad UV faces in their true X/Y bbox region, Z from 5.4 to 7.0
    f2 = f1
    cut_boxes_info = []
    for (i, bb, ob, a) in bad_faces:
        # true solid BB of face from tessellation to place box tightly around actual patch footprint
        pts, _ = f1.Faces[i].tessellate(0.02)
        xs = [p.x for p in pts]; ys = [p.y for p in pts]
        x0, x1 = min(xs) - 0.15, max(xs) + 0.15
        y0, y1 = min(ys) - 0.15, max(ys) + 0.15
        bx = Part.makeBox(x1 - x0, y1 - y0, 7.0 - 5.4, App.Vector(x0, y0, 5.4))
        before_v = f2.Volume
        f2 = f2.cut(bx)
        cut_boxes_info.append({
            "src_box": [round(x0, 3), round(x1, 3), round(y0, 3), round(y1, 3), 5.4, 7.0],
            "vol_removed": round(before_v - f2.Volume, 5),
        })
    report["uv_patch_cut_boxes"] = cut_boxes_info
    report["frame_after_uv_cuts"] = {
        "isValid": bool(f2.isValid()), "Solids": len(f2.Solids), "Faces": len(f2.Faces),
        "vol_removed_total": round(v1 - f2.Volume, 5),
        "optBB_notri": bb_dict(f2.optimalBoundingBox(False, False)),
    }
    # Re-check any remaining face with optBB_notri outside Z<=6.001
    rem_bad = []
    for i, f in enumerate(f2.Faces):
        ob = f.optimalBoundingBox(False, False)
        if ob.ZMax > 6.002 or ob.ZMin < -19.002:
            rem_bad.append({"idx": i, "optBB": bb_dict(ob), "Area": round(f.Area, 4)})
    report["remaining_bad_optBB_faces"] = rem_bad

    # Step 2: scale frame & impeller for Fan A and Fan B
    frA0 = f2.transformGeometry(make_matrix(59.5, 55.0))
    frB0 = f2.transformGeometry(make_matrix(140.5, 55.0))

    # Cut analytic bore cylinders r=2.10 through mounting ears along X
    def cut_bores(fr, cy, cz):
        holes = [(cy + dy, cz + dz) for dy in (-35.75, 35.75) for dz in (-35.75, 35.75)]
        for (hy, hz) in holes:
            cyl = Part.makeCylinder(2.10, 16.0, App.Vector(2.5, hy, hz), App.Vector(1, 0, 0))
            fr = fr.cut(cyl)
        return fr

    frA = cut_bores(frA0, 59.5, 55.0)
    frB = cut_bores(frB0, 140.5, 55.0)

    # Impeller: scale shell, sew, make solid
    def scale_imp(cy, cz):
        tsh = imp_shell.transformGeometry(make_matrix(cy, cz))
        tsh.sewShape(0.0001)
        return Part.Solid(tsh)

    impA = scale_imp(59.5, 55.0)
    impB = scale_imp(140.5, 55.0)

    # Clean brep roundtrip check (no triangulation)
    shapes = {
        "frA": reimport_clean(frA, "frA"),
        "frB": reimport_clean(frB, "frB"),
        "impA": reimport_clean(impA, "impA"),
        "impB": reimport_clean(impB, "impB"),
    }
    holesA = [(59.5 + dy, 55.0 + dz) for dy in (-35.75, 35.75) for dz in (-35.75, 35.75)]
    holesB = [(140.5 + dy, 55.0 + dz) for dy in (-35.75, 35.75) for dz in (-35.75, 35.75)]
    screw_comp = Part.makeCompound([make_screw(y, z) for (y, z) in holesA + holesB])
    shapes["screws"] = reimport_clean(screw_comp, "screws")

    report["clean_shapes_check"] = {}
    for k, s in shapes.items():
        report["clean_shapes_check"][k] = {
            "isValid": bool(s.isValid()), "Solids": len(s.Solids), "Shells": len(s.Shells),
            "Faces": len(s.Faces), "Volume": round(s.Volume, 3),
            "plainBB_no_tess": bb_dict(s.BoundBox),
            "optBB_default_no_tess": bb_dict(s.optimalBoundingBox()),
            "optBB_notri_no_tess": bb_dict(s.optimalBoundingBox(False, False)),
            "surf_types": dict(Counter(type(f.Surface).__name__ for f in s.Faces)),
        }
    report["bore_cylinders_frA"] = find_bore_cylinders(shapes["frA"], 59.5, 55.0)
    report["bore_cylinders_frB"] = find_bore_cylinders(shapes["frB"], 140.5, 55.0)

    # Plane-hole pitch pairwise distances from bore_cylinders
    def pitches(bores):
        pts = [(b["Y"], b["Z"]) for b in bores]
        ds = []
        for i in range(len(pts)):
            for j in range(i + 1, len(pts)):
                ds.append(round(((pts[i][0] - pts[j][0]) ** 2 + (pts[i][1] - pts[j][1]) ** 2) ** 0.5, 5))
        return ds
    report["frA_bore_pairwise_distances"] = pitches(report["bore_cylinders_frA"])
    report["frB_bore_pairwise_distances"] = pitches(report["bore_cylinders_frB"])

    # Volume probes above X=18 and below X=3
    for k in ("frA", "frB"):
        s = shapes[k]
        report[k + "_real_volume_outside_X_3_18"] = {
            "above_18": round(sum(x.Volume for x in s.common(Part.makeBox(10, 200, 200, App.Vector(18.00001, -50, -50))).Solids), 6),
            "below_3": round(sum(x.Volume for x in s.common(Part.makeBox(10, 200, 200, App.Vector(-7, -50, -50))).Solids), 6),
        }

    # Save test FCStd with full structure and proper BaseColor & Visibility
    tpath = os.path.join(WORK_DIR, "test_noctua2.FCStd")
    doc = App.newDocument("Case_Fans_Noctua_8015")
    doc.Label = "机箱双 80×15 猫扇风扇（Noctua 官方 NF-A8 STEP 轴向缩放 15mm）"
    root = doc.addObject("App::Part", "ComponentRoot")
    root.Label = "机箱双 80×15 猫扇风扇（Noctua 官方 NF-A8 STEP 轴向缩放 15mm）"
    root.addProperty("App::PropertyString", "ComponentKey", "Spec")
    root.ComponentKey = "Case_Fans_Noctua_8015"
    root.Placement = App.Placement()
    feats_spec = [
        ("NF_A8_Official_Frame_A", "Noctua 官方 NF-A8 外框 A（轴向缩放 15mm）", shapes["frA"], (0.82, 0.78, 0.62)),
        ("NF_A8_Official_Impeller_A", "Noctua 官方 NF-A8 叶轮 A（缩放封口实体）", shapes["impA"], (0.32, 0.18, 0.11)),
        ("NF_A8_Official_Frame_B", "Noctua 官方 NF-A8 外框 B（轴向缩放 15mm）", shapes["frB"], (0.82, 0.78, 0.62)),
        ("NF_A8_Official_Impeller_B", "Noctua 官方 NF-A8 叶轮 B（缩放封口实体）", shapes["impB"], (0.32, 0.18, 0.11)),
        ("NF_A8_Mount_Screws", "猫扇安装自攻钢螺丝 8 颗（71.5mm 孔距，无减振支架）", shapes["screws"], (0.72, 0.74, 0.78)),
    ]
    for nm, lab, sh, col in feats_spec:
        f = doc.addObject("Part::Feature", nm)
        f.Label = lab
        f.Shape = sh
        if "BaseColor" not in f.PropertiesList:
            f.addProperty("App::PropertyColor", "BaseColor", "Style")
        f.BaseColor = col
        f.Visibility = True
        root.addObject(f)
    doc.recompute()
    doc.saveAs(tpath)
    App.closeDocument(doc.Name)
    report["test_fcstd"] = tpath
    report["test_fcstd_size_MB"] = round(os.path.getsize(tpath) / 1e6, 3)

    # World check on staged shapes
    sys.path.insert(0, r"C:/Users/pqcmm/AppData/Local/Temp/itx200_fix_kit")
    from world_overlap_helper import WorldObstacles
    w = WorldObstacles()
    report["w_check_staged"] = w.check(
        [shapes[k] for k in ("frA", "impA", "frB", "impB", "screws")],
        ignore_keys={"Case_Fans_Noctua_8015", "PCIe_Riser_Assembly", "PSU_Power_Cables", "Memory_DDR4_Kit"},
    )
    report["internal_commons"] = {
        "impA_vs_frA": common_vol(shapes["impA"], shapes["frA"]),
        "impB_vs_frB": common_vol(shapes["impB"], shapes["frB"]),
        "screws_vs_frA": common_vol(shapes["screws"], shapes["frA"]),
        "screws_vs_frB": common_vol(shapes["screws"], shapes["frB"]),
        "screws_vs_impA": common_vol(shapes["screws"], shapes["impA"]),
        "screws_vs_impB": common_vol(shapes["screws"], shapes["impB"]),
    }

    # Export derived STEP via Import.export on temp features to test STEP export reliability
    import Import
    doc2 = App.openDocument(tpath)
    exp_objs = [o for o in doc2.getObject("ComponentRoot").Group if o.TypeId == "Part::Feature" and "Screws" not in o.Name]
    stp_out = os.path.join(WORK_DIR, "test_derived.step")
    Import.export(exp_objs, stp_out)
    s_stp = Part.read(stp_out)
    report["derived_step_roundtrip"] = {
        "file_size_MB": round(os.path.getsize(stp_out) / 1e6, 3),
        "Solids": len(s_stp.Solids), "isValid": bool(s_stp.isValid()),
        "per_solid": [{"valid": bool(s.isValid()), "Vol": round(s.Volume, 2), "optBB": bb_dict(s.optimalBoundingBox())} for s in s_stp.Solids],
    }
    App.closeDocument(doc2.Name)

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
