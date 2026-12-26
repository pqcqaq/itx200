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
OUT_JSON = os.path.join(WORK_DIR, "test_impeller_valid_result.json")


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


def mesh_volume(shape, tol=0.05):
    pts, tris = shape.tessellate(tol)
    v = 0.0
    for a, b, c in tris:
        p0, p1, p2 = pts[a], pts[b], pts[c]
        v += p0.dot(p1.cross(p2)) / 6.0
    return abs(v)


def bop_check(shape):
    try:
        shape.check(True)
        return True, "ok"
    except Exception as e:
        return False, str(e)[:400]


def common_vol(a, b):
    c = a.common(b)
    if c.isNull():
        return 0.0
    return round(sum(s.Volume for s in c.Solids), 6)


def make_matrix(center_y, center_z):
    # X_new = 0.6*z_src + (center_x_min + 19*0.6); for center_x_min=3: offset=14.4
    k = 15.0 / 25.0
    m = App.Matrix()
    m.A11, m.A12, m.A13, m.A14 = 0.0, 0.0, k, 3.0 + 19.0 * k
    m.A21, m.A22, m.A23, m.A24 = 1.0, 0.0, 0.0, center_y
    m.A31, m.A32, m.A33, m.A34 = 0.0, 1.0, 0.0, center_z
    m.A41, m.A42, m.A43, m.A44 = 0.0, 0.0, 0.0, 1.0
    return m


def make_screw(y, z):
    head = Part.makeCylinder(3.0, 1.8, App.Vector(-1.8, y, z), App.Vector(1, 0, 0))
    shank = Part.makeCylinder(1.65, 17.2 + 0.5, App.Vector(-0.5, y, z), App.Vector(1, 0, 0))
    body = head.fuse(shank)
    # Phillips cross slot on outer head face X in [-1.8, -1.3]
    slot1 = Part.makeBox(0.55, 3.8, 0.55, App.Vector(-1.85, y - 1.9, z - 0.275))
    slot2 = Part.makeBox(0.55, 0.55, 3.8, App.Vector(-1.85, y - 0.275, z - 1.9))
    s = body.cut(slot1.fuse(slot2))
    s = s.removeSplitter()
    return s


def main():
    t0 = time.time()
    report = {}
    mA = make_matrix(59.5, 55.0)

    frame = load_brep("orig_Part__Feature007_NF-A8_frame-public-2.brep")
    imp_solid = load_brep("impeller_solid_4.brep")
    imp_shell = load_brep("orig_Part__Feature001_NF-A8_impeller-public001.brep")
    frame_trim = frame.cut(Part.makeBox(10, 120, 120, App.Vector(40.0, -60, -60)))

    # Explain frame vol ratio: identity transformGeometry
    idm = App.Matrix()
    frame_id = frame_trim.transformGeometry(idm)
    report["frame_identity_transformGeometry"] = {
        "vol_orig": round(frame_trim.Volume, 3),
        "vol_id": round(frame_id.Volume, 3),
        "mesh_vol_orig": round(mesh_volume(frame_trim, 0.05), 2),
        "mesh_vol_id": round(mesh_volume(frame_id, 0.05), 2),
        "bop_ok_orig": bop_check(frame_trim)[0],
        "bop_ok_id": bop_check(frame_id)[0],
    }

    frA = frame_trim.transformGeometry(mA)
    frA.tessellate(0.05)
    frA_bop_ok, frA_bop_msg = bop_check(frA)
    report["frA"] = {
        "isValid": bool(frA.isValid()), "bop_ok": frA_bop_ok, "bop_msg": frA_bop_msg,
        "optBB_after_tess": bb_dict(frA.optimalBoundingBox()),
        "optBB_notri_after_tess": bb_dict(frA.optimalBoundingBox(False, False)),
        "plainBB": bb_dict(frA.BoundBox),
        "mesh_vol_ratio": round(mesh_volume(frA, 0.05) / mesh_volume(frame_trim, 0.05), 6),
        "Placement": list(frA.Placement.Base),
    }

    # Slice at X=10.5 to find mounting hole circles
    wires = frA.slice(App.Vector(1, 0, 0), 10.5)
    hole_circles = []
    for w in wires:
        pts = w.discretize(60)
        n = len(pts)
        if n < 8:
            continue
        # Solve linear system A x = b for [yc, zc, c] via Cramer's rule on shifted coords
        ybar = sum(p.y for p in pts) / n
        zbar = sum(p.z for p in pts) / n
        u = [p.y - ybar for p in pts]
        v = [p.z - zbar for p in pts]
        r2 = [uu * uu + vv * vv for uu, vv in zip(u, v)]
        # u*A + v*B = r2 (then yc = ybar + A/2, zc = zbar + B/2)
        Suu = sum(uu * uu for uu in u); Svv = sum(vv * vv for vv in v)
        Suv = sum(uu * vv for uu, vv in zip(u, v))
        Sur2 = sum(uu * rr for uu, rr in zip(u, r2))
        Svr2 = sum(vv * rr for vv, rr in zip(v, r2))
        det = Suu * Svv - Suv * Suv
        if abs(det) < 1e-9:
            continue
        A = (Sur2 * Svv - Suv * Svr2) / det
        B = (Suu * Svr2 - Sur2 * Suv) / det
        yc = ybar + 0.5 * A
        zc = zbar + 0.5 * B
        rs = [math.hypot(p.y - yc, p.z - zc) for p in pts]
        rmean = sum(rs) / len(rs)
        rstd = math.sqrt(sum((r - rmean) ** 2 for r in rs) / len(rs))
        hole_circles.append({"Y": round(yc, 4), "Z": round(zc, 4), "r_mean": round(rmean, 4), "r_std": round(rstd, 4), "n_pts": n, "w_closed": bool(w.isClosed())})
    report["frA_slice_X10.5_circle_candidates"] = [
        h for h in hole_circles if 1.5 < h["r_mean"] < 3.0 and h["r_std"] < 0.02
    ]

    # Impeller strategies
    strategies = []

    def record(name, fn):
        ts = time.time()
        try:
            sh = fn()
            ok = bool(sh.isValid())
            bok, bmsg = bop_check(sh)
            entry = {
                "name": name, "isValid": ok, "bop_ok": bok, "bop_msg": bmsg if not bok else "ok",
                "Solids": len(sh.Solids), "Shells": len(sh.Shells), "Faces": len(sh.Faces),
                "Volume": round(sh.Volume, 3), "time_s": round(time.time() - ts, 2),
                "optBB": bb_dict(sh.optimalBoundingBox()),
                "common_with_frA": common_vol(sh, frA) if sh.Solids else None,
            }
            strategies.append(entry)
            print("STRATEGY", name, "valid=", ok, "bop=", bok, "solids=", len(sh.Solids), "vol=", round(sh.Volume, 1))
            if ok and bok and len(sh.Solids) >= 1:
                sp = os.path.join(WORK_DIR, f"imp_good_{len(strategies)}.brep")
                sh.exportBrep(sp)
                strategies[-1]["brep"] = sp
        except Exception as e:
            strategies.append({"name": name, "exception": str(e), "tb": traceback.format_exc()[-500:]})
            print("STRATEGY ERR", name, str(e))

    # A: transformGeometry then fix various tolerances
    for tols in [(0.01, 0.01, 0.1), (0.001, 0.0001, 0.05), (0.005, 0.0005, 0.05), (0.02, 0.002, 0.2)]:
        def f_imp(tols=tols):
            s = imp_solid.transformGeometry(mA)
            s.fix(*tols)
            return s
        record(f"impSolid.transformGeometry -> fix{tols}", f_imp)

    # B: transform shell first, sew with tolerance, then make solid
    for sew_tol in [1e-4, 1e-3, 5e-3, 1e-2]:
        def f_sh(sew_tol=sew_tol):
            tsh = imp_shell.transformGeometry(mA)
            tsh.sewShape(sew_tol)
            return Part.Solid(tsh)
        record(f"impShell.transformGeometry -> sewShape({sew_tol}) -> Part.Solid", f_sh)

    # C: normalize to local origin first (shift Z center -6.5 to 0, X/Y already centered), transformGeometry, translate to world
    def f_local():
        s = imp_solid.copy()
        s.translate(App.Vector(0, 0, 6.5))  # center hub Z to 0
        # scale about Z=0 only, with X/Y centered at 0 -> clean local matrix
        ml = App.Matrix()
        ml.A11 = 0.0; ml.A12 = 0.0; ml.A13 = 0.6; ml.A14 = 0.0
        ml.A21 = 1.0; ml.A22 = 0.0; ml.A23 = 0.0; ml.A24 = 0.0
        ml.A31 = 0.0; ml.A32 = 1.0; ml.A33 = 0.0; ml.A34 = 0.0
        ml.A41 = 0.0; ml.A42 = 0.0; ml.A43 = 0.0; ml.A44 = 1.0
        s2 = s.transformGeometry(ml)
        # translate so X center: source z=-6.5 -> local z=0 -> after scale local X=0 -> target X = 3 + (z_orig+19)*0.6 - ... compute exact translate:
        # original z_orig = z_local_pre - 6.5 = z_local_pre - 6.5. Want X_new = 0.6*z_orig + 14.4 = 0.6*(z_local_pre - 6.5) + 14.4 = 0.6*z_local_pre + 10.5.
        s2.translate(App.Vector(10.5, 59.5, 55.0))
        return s2
    record("impSolid local-origin transformGeometry then translate (no fix)", f_local)

    # D: local-origin + fix + sew
    for tols in [(0.01, 0.01, 0.1), (0.001, 0.0001, 0.05)]:
        def f_ld(tols=tols):
            sh = f_local()
            sh.fix(*tols)
            return sh
        record(f"impSolid local-origin -> fix{tols}", f_ld)

    # E: local-origin shell transformGeometry then sew then solid
    for sew_tol in [1e-4, 1e-3, 5e-3]:
        def f_lsew(sew_tol=sew_tol):
            sh0 = imp_shell.copy()
            sh0.translate(App.Vector(0, 0, 6.5))
            ml = App.Matrix()
            ml.A11 = 0.0; ml.A12 = 0.0; ml.A13 = 0.6; ml.A14 = 0.0
            ml.A21 = 1.0; ml.A22 = 0.0; ml.A23 = 0.0; ml.A24 = 0.0
            ml.A31 = 0.0; ml.A32 = 1.0; ml.A33 = 0.0; ml.A34 = 0.0
            ml.A41 = 0.0; ml.A42 = 0.0; ml.A43 = 0.0; ml.A44 = 1.0
            tsh = sh0.transformGeometry(ml)
            tsh.sewShape(sew_tol)
            sol = Part.Solid(tsh)
            sol.translate(App.Vector(10.5, 59.5, 55.0))
            return sol
        record(f"impShell local-origin transformGeometry -> sew({sew_tol}) -> Solid -> translate", f_lsew)

    report["impeller_strategies"] = strategies

    # Screws test
    ts_s = time.time()
    holesA = [(59.5 + dy, 55.0 + dz) for dy in (-35.75, 35.75) for dz in (-35.75, 35.75)]
    holesB = [(140.5 + dy, 55.0 + dz) for dy in (-35.75, 35.75) for dz in (-35.75, 35.75)]
    screws = [make_screw(y, z) for (y, z) in holesA + holesB]
    screw_comp = Part.makeCompound(screws)
    report["screws"] = {
        "n": len(screws), "all_valid": all(s.isValid() for s in screws),
        "all_bop_ok": all(bop_check(s)[0] for s in screws),
        "solids_per_screw": [len(s.Solids) for s in screws],
        "comp_solids": len(screw_comp.Solids),
        "bbox": bb_dict(screw_comp.BoundBox),
        "time_s": round(time.time() - ts_s, 2),
        "common_with_frA": common_vol(screw_comp, frA),
    }

    # Fan B frame & impeller preview
    mB = make_matrix(140.5, 55.0)
    frB = frame_trim.transformGeometry(mB)
    frB.tessellate(0.05)
    report["frB"] = {
        "isValid": bool(frB.isValid()), "bop_ok": bop_check(frB)[0],
        "optBB": bb_dict(frB.optimalBoundingBox()),
        "plainBB": bb_dict(frB.BoundBox),
        "common_screws": common_vol(frB, screw_comp),
    }

    # World check with best valid impeller found
    good_imp = next((Part.Shape() for s in strategies if "brep" in s for _ in [0]), None)
    good_list = [s for s in strategies if "brep" in s]
    best_imp = None
    if good_list:
        best_imp = Part.Shape()
        best_imp.importBrep(good_list[0]["brep"])
        impB = Part.Shape()
        impB.importBrep(good_list[0]["brep"])
        impB.translate(App.Vector(0, 81.0, 0.0))  # Fan A -> Fan B Y offset = 140.5 - 59.5 = 81.0
        sys.path.insert(0, r"C:/Users/pqcmm/AppData/Local/Temp/itx200_fix_kit")
        from world_overlap_helper import WorldObstacles
        w = WorldObstacles()
        report["w_check_all_candidates"] = w.check(
            [frA, frB, best_imp, impB, screw_comp],
            ignore_keys={"Case_Fans_Noctua_8015", "PCIe_Riser_Assembly", "PSU_Power_Cables", "Memory_DDR4_Kit"},
        )
        # Bore clear radius measurement on frA for min hole radius at corners
        bore_radii = {}
        for (hy, hz) in holesA:
            lo, hi = 0.5, 3.0
            for _ in range(12):
                mid = 0.5 * (lo + hi)
                cyl = Part.makeCylinder(mid, 15.0, App.Vector(3.0, hy, hz), App.Vector(1, 0, 0))
                if common_vol(frA, cyl) < 1e-4:
                    lo = mid
                else:
                    hi = mid
            bore_radii[f"{hy},{hz}"] = round(lo, 4)
        report["frA_bore_clear_radii_all4"] = bore_radii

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
