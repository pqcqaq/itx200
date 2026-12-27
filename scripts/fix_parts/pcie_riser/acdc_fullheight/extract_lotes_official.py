# -*- coding: utf-8 -*-
# Runs in a separate no-window freecadcmd process. Imports ADT official STEP once,
# extracts the female-end LOTES x16 slot + contacts + surrounding PCB/bracket parts
# (deduplicated, with original colors) into a small FCStd package.
import os, json, time, traceback
import FreeCAD as App
import Part
import Import

STEP_PATH = r"D:/Develop/Projects/computer cases/ITX200_AORUS_PROJECT/references/pcie_riser/_adt_3d_tmp/M33JK-TS 20250109.step"
OUT_FCSTD = r"D:/Develop/Projects/computer cases/ITX200_AORUS_PROJECT/references/pcie_riser/lotes_official_parts.FCStd"
OUT_JSON = r"D:/Develop/Projects/computer cases/ITX200_AORUS_PROJECT/references/pcie_riser/lotes_official_extract_report.json"


def main():
    t0 = time.time()
    doc = App.newDocument("tmp_adt_ts")
    Import.insert(STEP_PATH, doc.Name)
    doc.recompute()

    leaves = []
    for obj in doc.Objects:
        if obj.TypeId in ("App::Part", "App::Link"):
            continue
        if not hasattr(obj, "Shape"):
            continue
        s = obj.Shape
        if s.isNull() or not s.Solids or s.Volume < 1e-3:
            continue
        leaves.append((obj, s, s.BoundBox))

    # Locate female LOTES housing bodies: label has AAA-PCI and bbox ~89 x 11.15 x 8.78
    housings = []
    for obj, s, b in leaves:
        dims = sorted([b.XLength, b.YLength, b.ZLength])
        if abs(dims[0] - 8.78) < 0.25 and abs(dims[1] - 11.15) < 0.25 and abs(dims[2] - 89.0) < 0.4:
            housings.append((obj, s, b))

    seen = set()
    uniq_housings = []
    for obj, s, b in housings:
        key = (round(s.Volume, 3), round(b.XMin, 2), round(b.YMin, 2), round(b.ZMin, 2))
        if key not in seen:
            seen.add(key)
            uniq_housings.append((obj, s, b))

    brep_dir = os.path.join(os.path.dirname(OUT_FCSTD), "lotes_official_breps")
    os.makedirs(brep_dir, exist_ok=True)
    report = {"housing_count": len(uniq_housings), "items": [], "elapsed_import_s": round(time.time() - t0, 2)}

    if not uniq_housings:
        raise RuntimeError("LOTES housing not found")

    best_h = None
    best_cnt = -1
    for h in uniq_housings:
        hb = h[2]
        cnt = 0
        for obj, s, b in leaves:
            if s.Volume < 50 and b.XMax > hb.XMin - 2 and b.XMin < hb.XMax + 2 and b.YMax > hb.YMin - 2 and b.YMin < hb.YMax + 2 and b.ZMax > hb.ZMin - 5 and b.ZMin < hb.ZMax + 5:
                cnt += 1
        if cnt > best_cnt:
            best_cnt = cnt
            best_h = h

    hb = best_h[2]
    hcenter = hb.Center
    report["chosen_housing"] = {"bbox_min": [hb.XMin, hb.YMin, hb.ZMin], "bbox_max": [hb.XMax, hb.YMax, hb.ZMax], "volume": best_h[1].Volume, "nsolids": len(best_h[1].Solids), "nfaces": len(best_h[1].Faces)}

    unique_near = []
    seen_near = set()
    for obj, s, b in leaves:
        c = b.Center
        if abs(c.x - hcenter.x) > 32 or abs(c.y - hcenter.y) > 32 or abs(c.z - hcenter.z) > 30:
            continue
        if b.XMax < hb.XMin - 16 or b.XMin > hb.XMax + 16 or b.YMax < hb.YMin - 18 or b.YMin > hb.YMax + 18 or b.ZMax < hb.ZMin - 18 or b.ZMin > hb.ZMax + 22:
            continue
        key = (round(s.Volume, 2), round(b.XMin, 2), round(b.YMin, 2), round(b.ZMin, 2), round(b.XLength, 2), round(b.YLength, 2), round(b.ZLength, 2))
        if key in seen_near:
            continue
        seen_near.add(key)
        unique_near.append((obj, s, b))

    contact_shapes = []
    other_items = []
    for obj, s, b in unique_near:
        if "AAA-PCI" in obj.Label and s.Volume < 50:
            contact_shapes.append(s.copy())
        else:
            b2 = s.BoundBox
            if abs(b2.XMin - hb.XMin) < 0.01 and abs(b2.XMax - hb.XMax) < 0.01 and abs(b2.YMin - hb.YMin) < 0.01 and abs(b2.YMax - hb.YMax) < 0.01:
                continue
            other_items.append((obj.Name, obj.Label, s.copy()))

    housing_shape = best_h[1].copy()
    housing_shape.exportBrep(os.path.join(brep_dir, "housing.brep"))

    if contact_shapes:
        Part.makeCompound(contact_shapes).exportBrep(os.path.join(brep_dir, "contacts.brep"))
    report["contact_count"] = len(contact_shapes)

    for idx2, (oname, lbl, sh) in enumerate(other_items):
        fname = "near_%02d.brep" % idx2
        sh.exportBrep(os.path.join(brep_dir, fname))
        b2 = sh.BoundBox
        report["items"].append({
            "file": fname,
            "orig_name": oname,
            "label_ascii": lbl.encode("ascii", "backslashreplace").decode()[:90],
            "min": [round(b2.XMin,3), round(b2.YMin,3), round(b2.ZMin,3)],
            "max": [round(b2.XMax,3), round(b2.YMax,3), round(b2.ZMax,3)],
            "dims": [round(b2.XLength,3), round(b2.YLength,3), round(b2.ZLength,3)],
            "volume": round(sh.Volume, 2),
            "nsolids": len(sh.Solids),
            "nfaces": len(sh.Faces),
        })

    report["elapsed_total_s"] = round(time.time() - t0, 2)
    with open(os.path.join(brep_dir, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=True)
    print("EXTRACT_LOTES_OK total_s=%.1f contacts=%d others=%d" % (report["elapsed_total_s"], len(contact_shapes), len(other_items)), flush=True)


try:
    main()
except Exception:
    traceback.print_exc()
    raise
