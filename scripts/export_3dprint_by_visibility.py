# -*- coding: utf-8 -*-
"""Export visible 3D-printable case parts from AC_DC_Full_Hight_GPU.FCStd by visibility.

Input:  cad/final/AC_DC_Full_Hight_GPU.FCStd
Output: cad/3dprint/
          *.stl              binary STL per unique printable component (for slicer)
          step/*.step        STEP per unique component (for CAD / STEP slicing)
          print_bom.json     manifest with quantities, source .FCStd, dimensions, volumes, skipped list
          print_bom.csv      Excel-friendly UTF-8 BOM summary

Selection rules (visibility-driven):
- Uses link `Visibility` (and `ViewObject.Visibility` too when run in FreeCAD GUI). Hidden variant links
  (e.g. unselected left/right/top panel variants) are skipped automatically. Variant folder groups act
  as tree organizers in this project, so only each link's own visibility flag is checked (not parent folder).
- Case panel / midplate links: names starting with `Case_Panel_` or `Case_Midplate_`.
- Extra custom printed case hardware prefixes: GPU_PCIe_Retainer_Block, PSU_Mid_Mount_Plate, PSU_Mid_Spacer.
- Excluded even if visible: metal fastener sets (Case_Fasteners_*), case fans (Case_Fans_*),
  off-the-shelf electronics/PSU/GPU/coolers/cables/switches/connectors.
- Multiple visible links referencing the same component .FCStd are deduplicated into ONE exported part file
  with quantity = number of visible instances (e.g. 4 spacer links -> 1 STL/STEP + quantity 4).
- Re-running clears previous .stl/.step/BOM outputs in the export folder so hidden parts never linger.

Usage:
  Headless:
    "D:/Software/FreeCAD 26.3/bin/freecadcmd.exe" "D:/Develop/Projects/computer cases/ITX200_AORUS_PROJECT/scripts/export_3dprint_by_visibility.py"
  In FreeCAD GUI Python console (uses live open document and App+ViewObject visibility):
    exec(compile(open(r"<repo>/scripts/export_3dprint_by_visibility.py", "rb").read(), "export_3dprint_by_visibility", "exec"), {"__name__": "__main__"})
"""

import csv
import json
import os
import sys
import time

import FreeCAD as App
import Part

BASE = os.path.abspath(os.path.join(os.path.dirname(__file__), "..")) if "__file__" in globals() else r"D:/Develop/Projects/computer cases/ITX200_AORUS_PROJECT"
if not os.path.isdir(os.path.join(BASE, "cad")):
    BASE = r"D:/Develop/Projects/computer cases/ITX200_AORUS_PROJECT"

MASTER_FCSTD = os.path.join(BASE, "cad", "final", "AC_DC_Full_Hight_GPU.FCStd")
OUT_DIR = os.path.join(BASE, "cad", "3dprint")

PRINTABLE_LINK_PREFIXES = ("Case_Panel_", "Case_Midplate_")
CUSTOM_PRINTABLE_LINK_PREFIXES = (
    "GPU_PCIe_Retainer_Block",
    "PSU_Mid_Mount_Plate",
    "PSU_Mid_Spacer",
)
NON_PRINTABLE_LINK_PREFIXES = ("Case_Fasteners_", "Case_Fans_")

MESH_LINEAR_DEFLECTION = 0.08
MESH_ANGULAR_DEFLECTION = 0.35
EXPORT_STEP = True


def is_link_visible(lnk):
    try:
        if not bool(lnk.Visibility):
            return False
    except Exception:
        return False
    try:
        if App.GuiUp and lnk.ViewObject is not None:
            return bool(lnk.ViewObject.Visibility)
    except Exception:
        pass
    return True


def classify_printable(lnk):
    name = lnk.Name
    for pref in NON_PRINTABLE_LINK_PREFIXES:
        if name.startswith(pref):
            return False, "non-print hardware/fastener or COTS fan prefix " + pref
    for pref in CUSTOM_PRINTABLE_LINK_PREFIXES:
        if name.startswith(pref):
            return True, "custom case printed hardware"
    for pref in PRINTABLE_LINK_PREFIXES:
        if name.startswith(pref):
            return True, "case panel/midplate"
    return False, "COTS component/cable/switch/connector"


def component_local_shape(lnk):
    """Shape in component local coordinates (independent of master LinkPlacement)."""
    tdoc = lnk.LinkedObject.Document
    root = lnk.LinkedObject
    bodies = []
    for o in tdoc.Objects:
        if o.TypeId == "Part::Feature" and hasattr(o, "Shape") and not o.Shape.isNull() and o.Shape.Solids:
            if root is None or o in root.OutListRecursive:
                bodies.append(o)
    if not bodies:
        raise RuntimeError("No solid body in component " + str(tdoc.FileName))
    root_inv = root.Placement.inverse() if (root is not None and hasattr(root, "Placement")) else App.Placement()
    local_shapes = []
    for b in bodies:
        s = b.Shape.copy()
        s.Placement = root_inv.multiply(b.Placement)
        local_shapes.append(s)
    shape = Part.makeCompound(local_shapes)
    return shape, bodies


def clean_output_dir(out_dir, step_dir):
    os.makedirs(out_dir, exist_ok=True)
    if EXPORT_STEP:
        os.makedirs(step_dir, exist_ok=True)
    removed = 0
    for d in ([out_dir, step_dir] if EXPORT_STEP else [out_dir]):
        if not os.path.isdir(d):
            continue
        for fn in os.listdir(d):
            low = fn.lower()
            if low.endswith(".stl") or low.endswith(".step") or low in ("print_bom.json", "print_bom.csv"):
                p = os.path.join(d, fn)
                if os.path.isfile(p):
                    os.remove(p)
                    removed += 1
    return removed


def main():
    t0 = time.time()
    import MeshPart
    import Mesh

    master_path = MASTER_FCSTD
    out_dir = OUT_DIR
    for a in sys.argv[1:]:
        if str(a).lower().endswith(".fcstd") and os.path.isfile(str(a)):
            master_path = os.path.abspath(str(a))
        elif not str(a).lower().endswith(".py") and os.path.isdir(str(a)):
            out_dir = os.path.abspath(str(a))

    doc_name = os.path.splitext(os.path.basename(master_path))[0]
    if doc_name in App.listDocuments() and os.path.normcase(App.getDocument(doc_name).FileName or "") == os.path.normcase(master_path):
        m = App.getDocument(doc_name)
    else:
        m = App.openDocument(master_path)

    step_dir = os.path.join(out_dir, "step")
    removed_count = clean_output_dir(out_dir, step_dir)

    groups = {}
    skipped = []
    invisible_case_candidates = []

    for o in m.Objects:
        if o.TypeId != "App::Link" or not o.LinkedObject or o.LinkedObject.Document is None:
            continue
        ok_print, reason = classify_printable(o)
        vis = is_link_visible(o)
        src_file = os.path.abspath(o.LinkedObject.Document.FileName or "")
        if not vis:
            if o.Name.startswith("Case_") or o.Name.startswith(CUSTOM_PRINTABLE_LINK_PREFIXES):
                invisible_case_candidates.append(o.Name)
            continue
        if not ok_print:
            skipped.append({"link_name": o.Name, "source_file": os.path.basename(src_file), "reason": reason})
            continue

        key = os.path.normcase(src_file)
        if key not in groups:
            groups[key] = {
                "source_fcstd": os.path.relpath(src_file, BASE).replace("\\", "/"),
                "part_name": os.path.splitext(os.path.basename(src_file))[0],
                "reason": reason,
                "links": [],
            }
        groups[key]["links"].append(o)

    exported = []
    errors = []
    for g in sorted(groups.values(), key=lambda x: x["part_name"]):
        stem = g["part_name"]
        try:
            lnk0 = g["links"][0]
            shape, _ = component_local_shape(lnk0)
            if not shape.isValid():
                errors.append({"part_name": stem, "error": "shape.isValid() is False"})
                continue

            stl_path = os.path.join(out_dir, stem + ".stl")
            mesh = MeshPart.meshFromShape(Shape=shape)
            mesh.removeDuplicatedPoints()
            mesh.harmonizeNormals()
            mesh.write(stl_path)

            mcheck = Mesh.Mesh(stl_path)
            stl_facets = int(mcheck.CountFacets)
            mvol = abs(float(mcheck.Volume))
            svol = float(shape.Volume)
            rel_err = abs(mvol - svol) / svol if svol > 0 else 0.0

            step_path = ""
            if EXPORT_STEP:
                step_path = os.path.join(step_dir, stem + ".step")
                shape.exportStep(step_path)

            bb = shape.BoundBox
            dims = sorted([round(bb.XLength, 2), round(bb.YLength, 2), round(bb.ZLength, 2)])
            qty = len(g["links"])
            exported.append({
                "part_name": stem,
                "quantity": qty,
                "stl_file": stem + ".stl",
                "step_file": ("step/" + stem + ".step") if step_path else "",
                "source_fcstd": g["source_fcstd"],
                "selection_reason": g["reason"],
                "dims_sorted_mm": dims,
                "solid_count": len(shape.Solids),
                "volume_mm3": round(svol, 1),
                "stl_facets": stl_facets,
                "stl_is_closed_solid": bool(mcheck.isSolid()),
                "mesh_volume_rel_error": round(rel_err, 5),
                "instance_link_names": [l.Name for l in g["links"]],
            })
            print("EXPORTED %s qty=%d solids=%d facets=%d closed=%s vol_err=%.5f" % (stem, qty, len(shape.Solids), stl_facets, mcheck.isSolid(), rel_err), flush=True)
        except Exception as e:
            errors.append({"part_name": stem, "error": str(e)})

    skipped.sort(key=lambda x: x["link_name"])
    manifest = {
        "input_master": os.path.relpath(master_path, BASE).replace("\\", "/"),
        "output_dir": out_dir,
        "visibility_source": "GUI live (App+ViewObject)" if App.GuiUp else "saved FCStd Visibility",
        "removed_previous_files": removed_count,
        "exported_part_types_count": len(exported),
        "exported_total_piece_count": sum(e["quantity"] for e in exported),
        "exported_parts": exported,
        "skipped_visible_non_print_links": skipped,
        "skipped_invisible_case_variant_or_extra_links": sorted(set(invisible_case_candidates)),
        "errors": errors,
        "elapsed_s": round(time.time() - t0, 2),
    }
    with open(os.path.join(out_dir, "print_bom.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2, ensure_ascii=False)

    with open(os.path.join(out_dir, "print_bom.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["零件名称", "打印数量", "STL文件", "STEP文件", "尺寸mm(排序)", "体积cm3", "来源FCStd", "来源链接"])
        for e in exported:
            w.writerow([
                e["part_name"], e["quantity"], e["stl_file"], e["step_file"],
                " x ".join(str(v) for v in e["dims_sorted_mm"]),
                round(e["volume_mm3"] / 1000.0, 2),
                e["source_fcstd"],
                " / ".join(e["instance_link_names"]),
            ])

    print("EXPORT_3DPRINT_SUMMARY " + json.dumps({
        "types": len(exported), "pieces": sum(e["quantity"] for e in exported),
        "errors": len(errors), "out_dir": out_dir, "elapsed_s": manifest["elapsed_s"],
    }, ensure_ascii=True), flush=True)


_invoked_by_freecadcmd = any(str(a).lower().endswith("export_3dprint_by_visibility.py") for a in sys.argv[1:])
if __name__ == "__main__" or _invoked_by_freecadcmd:
    main()
