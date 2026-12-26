import sys
sys.dont_write_bytecode = True

import os
import json
import time
import traceback

import FreeCAD as App
import Part

WORK_DIR = r"C:/Users/pqcmm/AppData/Local/Temp/noctua_work"
REPO = r"D:/Develop/Projects/computer cases/ITX200_AORUS_PROJECT"
STEP_PATH = os.path.join(REPO, "references", "noctua", "Noctua_NF-A8_PWM_official.step")
FCSTD_PATH = os.path.join(REPO, "cad", "components", "verified_parts", "Case_Fans_Noctua_8015.FCStd")
OUT_JSON = os.path.join(WORK_DIR, "inspect_official_result.json")
os.makedirs(WORK_DIR, exist_ok=True)


def bb_dict(bb):
    return {
        "XMin": round(bb.XMin, 5), "XMax": round(bb.XMax, 5), "XLength": round(bb.XLength, 5),
        "YMin": round(bb.YMin, 5), "YMax": round(bb.YMax, 5), "YLength": round(bb.YLength, 5),
        "ZMin": round(bb.ZMin, 5), "ZMax": round(bb.ZMax, 5), "ZLength": round(bb.ZLength, 5),
    }


def tight_bb(shape):
    try:
        return bb_dict(shape.optimalBoundingBox())
    except Exception as e:
        return {"error": str(e), "bbox": bb_dict(shape.BoundBox)}


def mesh_bb(shape, tol=0.05):
    pts, _ = shape.tessellate(tol)
    if not pts:
        return None
    xs = [p.x for p in pts]
    ys = [p.y for p in pts]
    zs = [p.z for p in pts]
    return {
        "XMin": round(min(xs), 4), "XMax": round(max(xs), 4),
        "YMin": round(min(ys), 4), "YMax": round(max(ys), 4),
        "ZMin": round(min(zs), 4), "ZMax": round(max(zs), 4),
    }


def bore_clear_radius(solid, cx, cy, z0, z1):
    lo, hi = 0.5, 4.0
    for _ in range(14):
        mid = 0.5 * (lo + hi)
        cyl = Part.makeCylinder(mid, z1 - z0, App.Vector(cx, cy, z0))
        c = solid.common(cyl)
        v = 0.0 if c.isNull() else c.Volume
        if v < 1e-4:
            lo = mid
        else:
            hi = mid
    return round(lo, 4)


def main():
    import FreeCAD as App
    import Part
    import Import

    t0 = time.time()
    report = {"timings": {}}

    App.ParamGet("User parameter:BaseApp/Preferences/Document").SetBool("CreateBackupFiles", False)

    # 1. Inspect existing fan FCStd read-only
    old_doc = App.openDocument(FCSTD_PATH)
    old_info = {"Name": old_doc.Name, "Label": old_doc.Label, "objects": []}
    for o in old_doc.Objects:
        d = {
            "Name": o.Name, "Label": o.Label, "TypeId": o.TypeId,
            "Properties": list(o.PropertiesList),
        }
        if hasattr(o, "ComponentKey"):
            d["ComponentKey"] = o.ComponentKey
        if hasattr(o, "Placement"):
            d["Placement_Base"] = list(o.Placement.Base)
            d["Placement_Rot"] = list(o.Placement.Rotation.Q)
        if hasattr(o, "Visibility"):
            d["Visibility"] = bool(o.Visibility)
        if "BaseColor" in o.PropertiesList:
            d["BaseColor"] = [round(float(v), 4) for v in o.BaseColor]
        if o.TypeId == "App::Part":
            d["Group"] = [ch.Name for ch in o.Group]
        if hasattr(o, "Shape") and o.TypeId != "App::Part" and o.Shape and not o.Shape.isNull():
            d["Shape"] = {
                "Solids": len(o.Shape.Solids), "Shells": len(o.Shape.Shells),
                "isValid": bool(o.Shape.isValid()), "Volume": round(o.Shape.Volume, 2),
                "BoundBox": bb_dict(o.Shape.BoundBox), "tightBB": tight_bb(o.Shape),
            }
        old_info["objects"].append(d)
    App.closeDocument(old_doc.Name)
    report["old_fcstd"] = old_info

    # 2. Import official STEP via Import.insert
    doc = App.newDocument("OfficialInspect")
    Import.insert(STEP_PATH, doc.Name)
    doc.recompute()
    report["timings"]["import_s"] = round(time.time() - t0, 2)

    objs_info = []
    world_parts = {}
    for obj in doc.Objects:
        info = {
            "Name": obj.Name, "Label": obj.Label, "TypeId": obj.TypeId,
            "InList": [p.Name for p in obj.InList],
            "GlobalPlacement_Base": list(obj.getGlobalPlacement().Base) if hasattr(obj, "getGlobalPlacement") else None,
        }
        if obj.TypeId == "Part::Feature" and hasattr(obj, "Shape") and obj.Shape and not obj.Shape.isNull():
            s_local = obj.Shape.copy()
            s_local.Placement = App.Placement()
            ws = s_local.copy()
            ws.Placement = obj.getGlobalPlacement()
            safe_key = f"{obj.Name}_{obj.Label}".replace("/", "_").replace(" ", "_")
            bpath = os.path.join(WORK_DIR, f"orig_{safe_key}.brep")
            ws.exportBrep(bpath)
            world_parts[obj.Label] = (obj.Name, bpath, ws)

            info.update({
                "ShapeType": ws.ShapeType,
                "Solids": len(ws.Solids), "Shells": len(ws.Shells), "Faces": len(ws.Faces),
                "isValid": bool(ws.isValid()), "Volume": round(ws.Volume, 3),
                "Placement": list(ws.Placement.Base),
                "BoundBox": bb_dict(ws.BoundBox),
                "tightBB": tight_bb(ws),
                "meshBB": mesh_bb(ws, 0.1) if len(ws.Faces) <= 900 else None,
            })
            if ws.Shells and not ws.Solids:
                sh = ws.Shells[0]
                free_edges = 0
                for e in sh.Edges:
                    try:
                        nf = len(sh.ancestorsOfType(e, Part.Face))
                    except Exception:
                        nf = -1
                    if nf != 2:
                        free_edges += 1
                info["shell_isClosed"] = bool(sh.isClosed())
                info["shell_free_or_nonmanifold_edges"] = free_edges
                info["sew_methods_available"] = [m for m in dir(sh) if "sew" in m.lower()]
                info["part_sew_available"] = [m for m in dir(Part) if "sew" in m.lower()]
                attempts = []
                for sew_tol in ("direct", 1e-4, 1e-3, 1e-2):
                    try:
                        t1 = time.time()
                        if sew_tol == "direct":
                            cand = Part.Shell(sh.Faces)
                            method = "Part.Shell(faces)"
                        elif "sewShape" in info["sew_methods_available"]:
                            sc = sh.copy()
                            sc.sewShape(float(sew_tol))
                            cand = sc
                            method = f"sh.sewShape({sew_tol})"
                        else:
                            continue
                        solids_cand = []
                        try:
                            m = cand.makeSolid()
                            solids_cand.append(("makeSolid", m))
                        except Exception as em:
                            attempts.append({"method": method + " -> makeSolid err", "err": str(em)})
                        try:
                            s2 = Part.Solid(cand)
                            solids_cand.append(("Part.Solid(shell)", s2))
                        except Exception as es:
                            attempts.append({"method": method + " -> Part.Solid err", "err": str(es)})
                        for tag, sol in solids_cand:
                            # sol may be solid with shell inside
                            for i, sdd in enumerate(sol.Solids if sol.Solids else [sol]):
                                ok = bool(sdd.isValid())
                                vol = float(sdd.Volume)
                                attempts.append({
                                    "method": f"{method} [{tag}] solid#{i}",
                                    "isValid": ok, "Volume": round(vol, 3),
                                    "isClosed": bool(sdd.Shells[0].isClosed()) if sdd.Shells else None,
                                    "time_s": round(time.time() - t1, 2),
                                })
                                if ok and vol > 5000 and "brep_saved" not in info:
                                    spath = os.path.join(WORK_DIR, f"impeller_solid_{len(attempts)}.brep")
                                    sdd.exportBrep(spath)
                                    info.setdefault("solid_candidates_brep", []).append(spath)
                    except Exception as e2:
                        attempts.append({"method": method, "err": str(e2), "tb": traceback.format_exc()[-400:]})
                info["solidify_attempts"] = attempts
        objs_info.append(info)
    report["step_objects"] = objs_info
    App.closeDocument(doc.Name)
    report["timings"]["inspect_step_s"] = round(time.time() - t0, 2)

    # 3. Load key parts back from brep and analyze geometry + overlaps
    loaded = {}
    for label, (nm, bpath, ws0) in world_parts.items():
        loaded[label] = Part.Shape()
        loaded[label].importBrep(bpath)

    frame = loaded["NF-A8_frame-public-2"]
    report["frame_analysis"] = {
        "tightBB": tight_bb(frame),
        "optimalBB_err_or_val": tight_bb(frame),
    }
    # Mounting hole cylinders and cones near corners
    hole_feats = []
    for f in frame.Faces:
        surf = f.Surface
        if isinstance(surf, (Part.Cylinder, Part.Cone)):
            c = surf.Center
            ax = surf.Axis
            if abs(ax.z) > 0.99 and abs(abs(c.x) - 35.75) < 2.5 and abs(abs(c.y) - 35.75) < 2.5:
                hole_feats.append({
                    "type": type(surf).__name__,
                    "center": [round(c.x, 4), round(c.y, 4), round(c.z, 4)],
                    "radius": round(surf.Radius, 4) if hasattr(surf, "Radius") else None,
                    "semiangle_deg": round(float(surf.SemiAngle) * 57.295779513, 3) if isinstance(surf, Part.Cone) else None,
                    "ZMin": round(f.BoundBox.ZMin, 4), "ZMax": round(f.BoundBox.ZMax, 4),
                    "Area": round(f.Area, 3),
                })
    report["frame_hole_faces"] = hole_feats
    report["frame_bore_clear_radius_mm"] = bore_clear_radius(frame, 35.75, 35.75, -18.99, 5.99)

    # Outer dimensions at mid-plane Z=-6.5 slice extents
    slices = {}
    for z in (-18.9, -16.0, -6.5, 2.0, 5.5):
        sec = frame.slice(App.Vector(0, 0, 1), z)
        if sec:
            comp = Part.makeCompound(sec)
            slices[str(z)] = bb_dict(comp.BoundBox)
    report["frame_slices_bbox"] = slices

    # Pairwise overlaps among non-NA-AVP parts
    core_labels = [k for k in loaded if not k.startswith("NA-AVP")]
    overlaps = []
    for i in range(len(core_labels)):
        for j in range(i + 1, len(core_labels)):
            a, b = loaded[core_labels[i]], loaded[core_labels[j]]
            ba, bb = a.BoundBox, b.BoundBox
            if min(ba.XMax, bb.XMax) - max(ba.XMin, bb.XMin) <= 0 or min(ba.YMax, bb.YMax) - max(ba.YMin, bb.YMin) <= 0 or min(ba.ZMax, bb.ZMax) - max(ba.ZMin, bb.ZMin) <= 0:
                overlaps.append({"a": core_labels[i], "b": core_labels[j], "bbox_disjoint": True})
                continue
            try:
                c = a.common(b)
                overlaps.append({
                    "a": core_labels[i], "b": core_labels[j],
                    "common_vol": round(c.Volume, 4) if not c.isNull() else 0.0,
                    "common_solids": len(c.Solids) if not c.isNull() else 0,
                    "common_faces": len(c.Faces) if not c.isNull() else 0,
                })
            except Exception as e:
                overlaps.append({"a": core_labels[i], "b": core_labels[j], "err": str(e)})
    report["core_pairwise_overlaps"] = overlaps
    report["timings"]["total_s"] = round(time.time() - t0, 2)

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
