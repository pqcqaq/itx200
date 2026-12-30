# -*- coding: utf-8 -*-
"""Export visible 3D-printable case parts from AC_DC_Full_Hight_GPU.FCStd by visibility.

Input:  cad/final/AC_DC_Full_Hight_GPU.FCStd
Output: cad/3dprint/
          *.stl                 binary STL per unique printable component, LAID FLAT on the bed (zmin=0)
          step/*.step           STEP per unique component (same flat orientation)
          print_bom.json        manifest with quantities, source .FCStd, dimensions, plates, skipped list
          print_bom.csv         Excel-friendly UTF-8 BOM summary
        cad/3dprint/print_ready/  <-- FINAL FILES FOR THE SLICER, one plate = one print job
          plate_NN.stl          STL per print plate: all pieces that fit one bed, already positioned
          plate_NN.step         STEP per print plate
          plate_NN.json         manifest for one plate: part placements (x/y/rotation) on the bed
        cad/3dprint/jlc_order/    <-- upload to JLC (嘉立创) 3D printing: ONE SOLID PER FILE
          <part>.step           single-solid flat STEP per part (plate files are multi-solid and
                                get rejected as "装配体，需进行拆分")
          jlc_order.csv         part name, quantity to order, file to upload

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
- Re-running clears previous .stl/.step/BOM/plate outputs in the export folder so hidden parts never linger.

Print orientation + plate packing:
- Every part is laid flat: the largest planar bed face (found among the 6 bounding-box extreme faces) is
  rotated to face -Z, the part is translated so its lowest point is z=0 and its XY min is (0,0).
  Parts already flat stay flat; vertical parts (e.g. PSU_Mid_Mount_Plate) are rotated onto their broad face.
- Pieces are packed onto plates of BED_X x BED_Y (default 210x210, common bed size) with BED_MARGIN and
  PART_GAP using a greedy MaxRects packer, 90-degree rotation allowed per piece. Parts larger than the
  usable bed area get their own plate.

Usage:
  Headless:
    "D:/Software/FreeCAD 26.3/bin/freecadcmd.exe" "D:/Develop/Projects/computer cases/ITX200_AORUS_PROJECT/scripts/export_3dprint_by_visibility.py"
  Optional bed override (e.g. A1 mini 180x180, or 220x220):
    ".../freecadcmd.exe" ".../scripts/export_3dprint_by_visibility.py" --bed=220x220 --margin=6 --gap=4
  In FreeCAD GUI Python console (uses live open document and App+ViewObject visibility):
    exec(compile(open(r"<repo>/scripts/export_3dprint_by_visibility.py", "rb").read(), "export_3dprint_by_visibility", "exec"), {"__name__": "__main__"})
"""

import csv
import json
import math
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
READY_DIR_NAME = "print_ready"
JLC_DIR_NAME = "jlc_order"  # one-solid-per-file upload folder for JLC (嘉立创) 3D printing (multi-solid plate files are rejected as assemblies)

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

# Print bed for plate packing (mm). Override with --bed=WxH, --margin=, --gap=.
BED_X = 210.0
BED_Y = 210.0
BED_MARGIN = 6.0
PART_GAP = 4.0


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


def _rot_to_down(normal):
    """Rotation that maps direction `normal` onto (0,0,-1)."""
    d = App.Vector(normal)
    d.normalize()
    down = App.Vector(0,0,-1)
    if d.z < -0.9999:
        return App.Rotation()
    if d.z > 0.9999:
        return App.Rotation(App.Vector(1,0,0), 180.0)
    # App.Rotation(axis, angle) takes DEGREES in FreeCAD; Vector.getAngle returns radians.
    return App.Rotation(d.cross(down), math.degrees(d.getAngle(down)))


def _apply_rot_bake(shape, rot):
    """Rotate shape (baked into geometry) and move its bbox min corner to the origin."""
    s = shape.copy()
    s.transformShape(App.Placement(App.Vector(0,0,0), rot).toMatrix())
    bb = s.BoundBox
    s.translate(App.Vector(-bb.XMin, -bb.YMin, -bb.ZMin))
    return s


def _bed_contact_area(shape, tol=0.05):
    """Area of planar faces with outward normal -Z lying on the zmin plane (actual bed contact)."""
    bb = shape.BoundBox
    area = 0.0
    for f in shape.Faces:
        if not isinstance(f.Surface, Part.Plane):
            continue
        n = f.normalAt(0,0)
        if n.z > -0.999:
            continue
        if abs(f.CenterOfMass.z - bb.ZMin) < tol:
            area += f.Area
    return area


def _extreme_faces(shape, tol=0.05):
    """Largest planar face per outward axis direction that sits on the bounding-box extreme plane."""
    bb = shape.BoundBox
    ext = {
        (1,0,0): bb.XMax, (-1,0,0): -bb.XMin,
        (0,1,0): bb.YMax, (0,-1,0): -bb.YMin,
        (0,0,1): bb.ZMax, (0,0,-1): -bb.ZMin,
    }
    best = {}
    for f in shape.Faces:
        if not isinstance(f.Surface, Part.Plane):
            continue
        n = f.normalAt(0,0)
        key = None
        for u in ext:
            if n.x*u[0] + n.y*u[1] + n.z*u[2] > 0.999:
                key = u
                break
        if key is None:
            continue
        c = f.CenterOfMass
        val = c.x*key[0] + c.y*key[1] + c.z*key[2]
        if abs(val - ext[key]) > tol:
            continue
        if key not in best or f.Area > best[key].Area:
            best[key] = f
    return best


def orient_for_print(shape):
    """Lay part flat for printing.

    Candidate orientations are the 6 extreme faces; the face's outward normal is rotated to -Z so the
    face rests on the bed. Picks the orientation with the largest real bed-contact area (ties: lowest
    height, then smallest footprint). Returns (flat_shape_at_origin, info).
    """
    best = None
    for key, face in _extreme_faces(shape).items():
        n = face.normalAt(0,0)
        rot = _rot_to_down(n)
        flat = _apply_rot_bake(shape, rot)
        bb = flat.BoundBox
        contact = _bed_contact_area(flat)
        info = {
            "contact_area_mm2": round(contact, 1),
            "face_area_mm2": round(face.Area, 1),
            "height_mm": round(bb.ZLength, 2),
            "footprint_mm": [round(bb.XLength, 2), round(bb.YLength, 2)],
            "bed_normal": [round(n.x, 3), round(n.y, 3), round(n.z, 3)],
        }
        score = (round(contact, 1), -round(bb.ZLength, 2), -round(bb.XLength*bb.YLength, 1))
        if best is None or score > best[0]:
            best = (score, flat, info)
    if best is None:
        flat = _apply_rot_bake(shape, App.Rotation())
        bb = flat.BoundBox
        info = {"contact_area_mm2": 0.0, "face_area_mm2": 0.0,
                "height_mm": round(bb.ZLength, 2),
                "footprint_mm": [round(bb.XLength, 2), round(bb.YLength, 2)],
                "bed_normal": [0.0, 0.0, -1.0]}
        return flat, info
    return best[1], best[2]


def _rects_overlap(a, b):
    return not (a[0] + a[2] <= b[0] or b[0] + b[2] <= a[0] or
                a[1] + a[3] <= b[1] or b[1] + b[3] <= a[1])


def _prune_free(rects, eps=1e-6):
    out = []
    for i, a in enumerate(rects):
        contained = False
        for j, b in enumerate(rects):
            if i != j and a[0] >= b[0]-eps and a[1] >= b[1]-eps and \
               a[0]+a[2] <= b[0]+b[2]+eps and a[1]+a[3] <= b[1]+b[3]+eps:
                contained = True
                break
        if not contained:
            out.append(a)
    return out


def pack_plates(pieces, bed_x=BED_X, bed_y=BED_Y, margin=BED_MARGIN, gap=PART_GAP):
    """Greedy MaxRects rectangle packing.

    pieces: list of dicts {"part_name", "w", "h", "height"}; one entry per physical piece.
    Returns (plates, usable_w, usable_h); each plate is
    {"placements": [{"part_name","x","y","w","h","rotated_90","height"}], "free": [...]} where x/y
    are the piece's lower-left corner on the bed (mm, bed origin at 0,0) and w/h are the piece's
    actual footprint dims after rotation.
    """
    usable_w = bed_x - 2.0 * margin
    usable_h = bed_y - 2.0 * margin
    plates = []
    order = sorted(pieces, key=lambda p: (max(p["w"], p["h"]), p["w"]*p["h"]), reverse=True)
    for p in order:
        pw = p["w"] + gap
        ph = p["h"] + gap
        placed = False
        for plate in plates:
            best = None
            for fr in plate["free"]:
                for w, h, rot in ((pw, ph, 0), (ph, pw, 90)):
                    if w <= fr[2] + 1e-6 and h <= fr[3] + 1e-6:
                        score = (min(fr[2]-w, fr[3]-h), max(fr[2]-w, fr[3]-h))
                        if best is None or score < best[0]:
                            best = (score, fr, w, h, rot)
            if best is None:
                continue
            _, fr, w, h, rot = best
            rect = (fr[0], fr[1], w, h)
            plate["placements"].append({
                "part_name": p["part_name"],
                "x": round(fr[0] + margin, 2),
                "y": round(fr[1] + margin, 2),
                "w": p["h"] if rot else p["w"],
                "h": p["w"] if rot else p["h"],
                "rotated_90": bool(rot),
                "height": p["height"],
            })
            new_free = []
            for rr in plate["free"]:
                if not _rects_overlap(rr, rect):
                    new_free.append(rr)
                    continue
                if rect[0] > rr[0]:
                    new_free.append((rr[0], rr[1], rect[0]-rr[0], rr[3]))
                if rect[0]+rect[2] < rr[0]+rr[2]:
                    new_free.append((rect[0]+rect[2], rr[1], rr[0]+rr[2]-rect[0]-rect[2], rr[3]))
                if rect[1] > rr[1]:
                    new_free.append((rr[0], rr[1], rr[2], rect[1]-rr[1]))
                if rect[1]+rect[3] < rr[1]+rr[3]:
                    new_free.append((rr[0], rect[1]+rect[3], rr[2], rr[1]+rr[3]-rect[1]-rect[3]))
            plate["free"] = _prune_free(new_free)
            placed = True
            break
        if not placed:
            rect = (0, 0, pw, ph)
            plate = {"placements": [{
                "part_name": p["part_name"],
                "x": round(margin, 2),
                "y": round(margin, 2),
                "w": p["w"],
                "h": p["h"],
                "rotated_90": False,
                "height": p["height"],
            }], "free": []}
            free = []
            if usable_w - pw > 0:
                free.append((pw, 0, usable_w - pw, usable_h))
            if usable_h - ph > 0:
                free.append((0, ph, pw, usable_h - ph))
            plate["free"] = _prune_free(free)
            plates.append(plate)
    return plates, usable_w, usable_h


def _place_on_plate(flat_shape, x, y, rotated_90):
    """Copy of a flat part (zmin=0) rotated 90 deg about Z if asked, bbox min moved to (x, y, 0)."""
    s = flat_shape.copy()
    if rotated_90:
        s.transformShape(App.Placement(
            App.Vector(0,0,0), App.Rotation(App.Vector(0,0,1), 90.0)).toMatrix())
        bb = s.BoundBox
        s.translate(App.Vector(-bb.XMin, -bb.YMin, -bb.ZMin))
    bb = s.BoundBox
    s.translate(App.Vector(x - bb.XMin, y - bb.YMin, -bb.ZMin))
    return s


def clean_output_dir(out_dir, step_dir, ready_dir, jlc_dir=None):
    os.makedirs(out_dir, exist_ok=True)
    os.makedirs(ready_dir, exist_ok=True)
    if jlc_dir:
        os.makedirs(jlc_dir, exist_ok=True)
    if EXPORT_STEP:
        os.makedirs(step_dir, exist_ok=True)
    removed = 0
    # keep plate_* ONLY in ready_dir; also delete stale plate_* left in old locations
    old_plate_dirs = [out_dir, step_dir]
    for d in ([out_dir, step_dir] if EXPORT_STEP else [out_dir]):
        if not os.path.isdir(d):
            continue
        for fn in os.listdir(d):
            low = fn.lower()
            if low.endswith(".stl") or low.endswith(".step") or low in ("print_bom.json", "print_bom.csv") \
               or (low.startswith("plate_") and low.endswith(".json")):
                p = os.path.join(d, fn)
                if os.path.isfile(p):
                    os.remove(p)
                    removed += 1
    for fn in os.listdir(ready_dir):
        low = fn.lower()
        if low.startswith("plate_") and (low.endswith(".stl") or low.endswith(".step") or low.endswith(".json")):
            p = os.path.join(ready_dir, fn)
            if os.path.isfile(p):
                os.remove(p)
                removed += 1
    if jlc_dir and os.path.isdir(jlc_dir):
        for fn in os.listdir(jlc_dir):
            p = os.path.join(jlc_dir, fn)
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
    bed_x, bed_y, bed_margin, part_gap = BED_X, BED_Y, BED_MARGIN, PART_GAP
    for a in sys.argv[1:]:
        low = str(a).lower()
        if low.startswith("--bed="):
            w, _, h = low.split("=", 1)[1].partition("x")
            try:
                bed_x, bed_y = float(w), float(h)
            except ValueError:
                pass
        elif low.startswith("--margin="):
            try:
                bed_margin = float(str(a).split("=", 1)[1])
            except ValueError:
                pass
        elif low.startswith("--gap="):
            try:
                part_gap = float(str(a).split("=", 1)[1])
            except ValueError:
                pass
        elif low.endswith(".fcstd") and os.path.isfile(str(a)):
            master_path = os.path.abspath(str(a))
        elif os.path.isdir(str(a)) and not low.endswith(".py"):
            out_dir = os.path.abspath(str(a))

    doc_name = os.path.splitext(os.path.basename(master_path))[0]
    if doc_name in App.listDocuments() and os.path.normcase(App.getDocument(doc_name).FileName or "") == os.path.normcase(master_path):
        m = App.getDocument(doc_name)
    else:
        m = App.openDocument(master_path)

    step_dir = os.path.join(out_dir, "step")
    ready_dir = os.path.join(out_dir, READY_DIR_NAME)
    jlc_dir = os.path.join(out_dir, JLC_DIR_NAME)
    removed_count = clean_output_dir(out_dir, step_dir, ready_dir, jlc_dir)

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
    flat_shapes = {}
    flat_infos = {}
    for g in sorted(groups.values(), key=lambda x: x["part_name"]):
        stem = g["part_name"]
        try:
            lnk0 = g["links"][0]
            shape, _ = component_local_shape(lnk0)
            if not shape.isValid():
                errors.append({"part_name": stem, "error": "shape.isValid() is False"})
                continue

            flat, orient_info = orient_for_print(shape)
            if not flat.isValid():
                errors.append({"part_name": stem, "error": "flat oriented shape.isValid() is False"})
                continue
            flat_shapes[stem] = flat
            flat_infos[stem] = orient_info

            stl_path = os.path.join(out_dir, stem + ".stl")
            mesh = MeshPart.meshFromShape(Shape=flat)
            mesh.removeDuplicatedPoints()
            mesh.harmonizeNormals()
            mesh.write(stl_path)

            mcheck = Mesh.Mesh(stl_path)
            stl_facets = int(mcheck.CountFacets)
            mvol = abs(float(mcheck.Volume))
            svol = float(flat.Volume)
            rel_err = abs(mvol - svol) / svol if svol > 0 else 0.0

            step_path = ""
            if EXPORT_STEP:
                step_path = os.path.join(step_dir, stem + ".step")
                flat.exportStep(step_path)

            bb = flat.BoundBox
            dims = sorted([round(bb.XLength, 2), round(bb.YLength, 2), round(bb.ZLength, 2)])
            obb = shape.BoundBox
            orig_dims = sorted([round(obb.XLength, 2), round(obb.YLength, 2), round(obb.ZLength, 2)])
            qty = len(g["links"])
            exported.append({
                "part_name": stem,
                "quantity": qty,
                "stl_file": stem + ".stl",
                "step_file": ("step/" + stem + ".step") if step_path else "",
                "source_fcstd": g["source_fcstd"],
                "selection_reason": g["reason"],
                "dims_sorted_mm": dims,
                "dims_original_mm": orig_dims,
                "print_orientation": orient_info,
                "solid_count": len(flat.Solids),
                "volume_mm3": round(svol, 1),
                "stl_facets": stl_facets,
                "stl_is_closed_solid": bool(mcheck.isSolid()),
                "mesh_volume_rel_error": round(rel_err, 5),
                "instance_link_names": [l.Name for l in g["links"]],
            })
            print("EXPORTED %s qty=%d solids=%d facets=%d closed=%s vol_err=%.5f flat=%s contact=%.0fmm2" % (
                stem, qty, len(flat.Solids), stl_facets, mcheck.isSolid(), rel_err,
                orient_info["footprint_mm"], orient_info["contact_area_mm2"]), flush=True)
        except Exception as e:
            errors.append({"part_name": stem, "error": str(e)})

    # ---- plate packing -------------------------------------------------
    pieces = []
    for e in exported:
        stem = e["part_name"]
        fp = flat_infos[stem]["footprint_mm"]
        for _ in range(int(e["quantity"])):
            pieces.append({"part_name": stem, "w": fp[0], "h": fp[1],
                           "height": flat_infos[stem]["height_mm"]})
    plates, usable_w, usable_h = pack_plates(pieces, bed_x, bed_y, bed_margin, part_gap)

    plate_manifests = []
    part_plates = {}
    for idx, plate in enumerate(plates, 1):
        plate_name = "plate_%02d" % idx
        parts_on_plate = []
        shapes = []
        for pl in plate["placements"]:
            stem = pl["part_name"]
            s = _place_on_plate(flat_shapes[stem], pl["x"], pl["y"], pl["rotated_90"])
            shapes.append(s)
            part_plates.setdefault(stem, []).append(plate_name)
            parts_on_plate.append({
                "part_name": stem,
                "x_mm": pl["x"], "y_mm": pl["y"],
                "footprint_mm": [pl["w"], pl["h"]],
                "height_mm": pl["height"],
                "rotated_90": pl["rotated_90"],
            })
        compound = Part.makeCompound(shapes)
        pstl = os.path.join(ready_dir, plate_name + ".stl")
        pmesh = MeshPart.meshFromShape(Shape=compound)
        pmesh.removeDuplicatedPoints()
        pmesh.harmonizeNormals()
        pmesh.write(pstl)
        pstep = ""
        if EXPORT_STEP:
            pstep = os.path.join(ready_dir, plate_name + ".step")
            compound.exportStep(pstep)
        pbb = compound.BoundBox
        pm = Mesh.Mesh(pstl)
        pvol = abs(float(pm.Volume))
        svol = float(compound.Volume)
        perr = abs(pvol - svol) / svol if svol > 0 else 0.0
        pjson = {
            "plate": plate_name,
            "bed_mm": [bed_x, bed_y],
            "bed_margin_mm": bed_margin,
            "part_gap_mm": part_gap,
            "stl_file": READY_DIR_NAME + "/" + plate_name + ".stl",
            "step_file": (READY_DIR_NAME + "/" + plate_name + ".step") if pstep else "",
            "bbox_mm": [round(pbb.XLength, 2), round(pbb.YLength, 2), round(pbb.ZLength, 2)],
            "pieces": len(parts_on_plate),
            "stl_facets": int(pm.CountFacets),
            "mesh_volume_rel_error": round(perr, 5),
            "parts": parts_on_plate,
        }
        with open(os.path.join(ready_dir, plate_name + ".json"), "w", encoding="utf-8") as f:
            json.dump(pjson, f, indent=2, ensure_ascii=False)
        plate_manifests.append({
            "plate": plate_name,
            "stl_file": pjson["stl_file"],
            "step_file": pjson["step_file"],
            "json_file": READY_DIR_NAME + "/" + plate_name + ".json",
            "pieces": len(parts_on_plate),
            "bbox_mm": pjson["bbox_mm"],
            "parts": parts_on_plate,
        })
        print("PLATE %s pieces=%d bbox=%s parts=%s" % (
            plate_name, len(parts_on_plate), pjson["bbox_mm"],
            [p["part_name"] for p in parts_on_plate]), flush=True)

    # ---- JLC (嘉立创) upload folder: one solid per file -----------------
    # The plate files are compounds of several solids, which JLC's model check
    # flags as an assembly ("装配体，需进行拆分"). Its direct 3D-print upload
    # therefore gets the single-solid per-part STEP files plus a quantities CSV.
    for e in exported:
        e["plates"] = sorted(set(part_plates.get(e["part_name"], [])))
    import shutil
    jlc_rows = []
    for e in exported:
        stem = e["part_name"]
        src = os.path.join(step_dir, stem + ".step")
        if EXPORT_STEP and os.path.isfile(src):
            shutil.copyfile(src, os.path.join(jlc_dir, stem + ".step"))
        jlc_rows.append([stem, e["quantity"], stem + ".step"])
    jlc_csv = os.path.join(jlc_dir, "jlc_order.csv")
    with open(jlc_csv, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["零件名称", "下单数量", "上传文件"])
        for r in jlc_rows:
            w.writerow(r)
    print("JLC_ORDER dir=%s files=%d csv=%s" % (jlc_dir, len(jlc_rows), os.path.basename(jlc_csv)), flush=True)

    skipped.sort(key=lambda x: x["link_name"])
    manifest = {
        "input_master": os.path.relpath(master_path, BASE).replace("\\", "/"),
        "output_dir": out_dir,
        "print_ready_dir": os.path.relpath(ready_dir, out_dir).replace("\\", "/"),
        "jlc_order_dir": os.path.relpath(jlc_dir, out_dir).replace("\\", "/"),
        "visibility_source": "GUI live (App+ViewObject)" if App.GuiUp else "saved FCStd Visibility",
        "removed_previous_files": removed_count,
        "bed_mm": [bed_x, bed_y],
        "bed_margin_mm": bed_margin,
        "part_gap_mm": part_gap,
        "plate_count": len(plate_manifests),
        "plates": plate_manifests,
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
        w.writerow(["零件名称", "打印数量", "STL文件", "STEP文件", "平躺尺寸mm(排序)", "原始尺寸mm(排序)",
                    "体积cm3", "所在打印盘", "来源FCStd", "来源链接"])
        for e in exported:
            w.writerow([
                e["part_name"], e["quantity"], e["stl_file"], e["step_file"],
                " x ".join(str(v) for v in e["dims_sorted_mm"]),
                " x ".join(str(v) for v in e["dims_original_mm"]),
                round(e["volume_mm3"] / 1000.0, 2),
                " / ".join(e["plates"]),
                e["source_fcstd"],
                " / ".join(e["instance_link_names"]),
            ])

    print("EXPORT_3DPRINT_SUMMARY " + json.dumps({
        "types": len(exported), "pieces": sum(e["quantity"] for e in exported),
        "plates": len(plate_manifests), "bed_mm": [bed_x, bed_y],
        "plate_pieces": [p["pieces"] for p in plate_manifests],
        "errors": len(errors), "out_dir": out_dir, "print_ready_dir": ready_dir, "elapsed_s": manifest["elapsed_s"],
    }, ensure_ascii=True), flush=True)


_invoked_by_freecadcmd = any(str(a).lower().endswith("export_3dprint_by_visibility.py") for a in sys.argv[1:])
if __name__ == "__main__" or _invoked_by_freecadcmd:
    main()
