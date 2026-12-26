import os
import json
import traceback

BASE = os.path.dirname(os.path.abspath(__file__))
SRC_STEP = os.path.join(BASE, "Noctua_NF-A8_PWM_official.step")
OUT_STEP = os.path.join(BASE, "Noctua_NF-A8_scaled_15mm.step")
REPORT_JSON = os.path.join(BASE, "noctua_step_report.json")

def bb_dict(bb):
    return {
        "XMin": round(bb.XMin, 6), "XMax": round(bb.XMax, 6), "XLength": round(bb.XLength, 6),
        "YMin": round(bb.YMin, 6), "YMax": round(bb.YMax, 6), "YLength": round(bb.YLength, 6),
        "ZMin": round(bb.ZMin, 6), "ZMax": round(bb.ZMax, 6), "ZLength": round(bb.ZLength, 6),
    }

def tess_bounds(sh, tol=0.02):
    import FreeCAD as App
    pts = []
    for f in sh.Faces:
        try:
            vs, _ = f.tessellate(tol)
            pts.extend(vs)
        except Exception:
            pts.extend([v.Point for v in f.Vertexes])
    if not pts:
        pts = [v.Point for v in sh.Vertexes]
    xmin = min(p.x for p in pts); xmax = max(p.x for p in pts)
    ymin = min(p.y for p in pts); ymax = max(p.y for p in pts)
    zmin = min(p.z for p in pts); zmax = max(p.z for p in pts)
    return {
        "XMin": round(xmin, 6), "XMax": round(xmax, 6), "XLength": round(xmax - xmin, 6),
        "YMin": round(ymin, 6), "YMax": round(ymax, 6), "YLength": round(ymax - ymin, 6),
        "ZMin": round(zmin, 6), "ZMax": round(zmax, 6), "ZLength": round(zmax - zmin, 6),
        "tolerance_mm": tol,
    }

def vertex_bounds(sh):
    pts = [v.Point for v in sh.Vertexes]
    return {
        "XMin": round(min(p.x for p in pts), 6), "XMax": round(max(p.x for p in pts), 6),
        "XLength": round(max(p.x for p in pts) - min(p.x for p in pts), 6),
        "YMin": round(min(p.y for p in pts), 6), "YMax": round(max(p.y for p in pts), 6),
        "YLength": round(max(p.y for p in pts) - min(p.y for p in pts), 6),
        "ZMin": round(min(p.z for p in pts), 6), "ZMax": round(max(p.z for p in pts), 6),
        "ZLength": round(max(p.z for p in pts) - min(p.z for p in pts), 6),
    }

def world_shape(obj):
    s = obj.Shape.copy()
    s.Placement = obj.getGlobalPlacement()
    return s

def find_corner_holes_at_z(sh, z):
    wires = sh.slice(__import__("FreeCAD").Vector(0, 0, 1), z)
    found = []
    for w in wires:
        pts = w.discretize(80)
        xs = [p.x for p in pts]; ys = [p.y for p in pts]
        dx = max(xs) - min(xs); dy = max(ys) - min(ys)
        if dx > 6.0 or dy > 6.0:
            continue
        cx = 0.5 * (max(xs) + min(xs)); cy = 0.5 * (max(ys) + min(ys))
        for ex in (-35.75, 35.75):
            for ey in (-35.75, 35.75):
                # Main mounting hole bore at (+-35.75, +-35.75) with diameter ~4.3 mm
                if abs(cx - ex) < 0.4 and abs(cy - ey) < 0.4 and 4.0 < dx < 4.6 and 4.0 < dy < 4.6:
                    found.append({
                        "center_x_mm": round(cx, 5), "center_y_mm": round(cy, 5),
                        "diam_x_mm": round(dx, 5), "diam_y_mm": round(dy, 5),
                    })
    uniq = []
    for h in found:
        if not any(abs(h["center_x_mm"] - u["center_x_mm"]) < 0.02 and abs(h["center_y_mm"] - u["center_y_mm"]) < 0.02 for u in uniq):
            uniq.append(h)
    return uniq

def get_hole_report_at_z(sh, z):
    holes = find_corner_holes_at_z(sh, z)
    out = {"slice_z_mm": z, "hole_count_found_at_slice": len(holes), "holes": holes}
    if len(holes) == 4:
        xs = sorted(h["center_x_mm"] for h in holes)
        ys = sorted(h["center_y_mm"] for h in holes)
        out["spacing_x_mm"] = round(max(xs) - min(xs), 6)
        out["spacing_y_mm"] = round(max(ys) - min(ys), 6)
    return out

def main():
    import FreeCAD as App
    import Part
    import Import

    doc = App.newDocument("FinalOrig")
    Import.insert(SRC_STEP, doc.Name)
    doc.recompute()

    part_features = []
    container_parts = []
    datum_count = 0
    for obj in doc.Objects:
        if obj.TypeId in ("App::Line", "App::Plane", "App::Point", "App::Origin"):
            datum_count += 1
        elif obj.TypeId == "App::Part":
            container_parts.append({"Name": obj.Name, "Label": obj.Label, "TypeId": obj.TypeId})
        elif obj.TypeId == "Part::Feature" and not obj.Shape.isNull():
            ws = world_shape(obj)
            part_features.append((obj, ws))

    objects_report = []
    for (obj, ws) in part_features:
        objects_report.append({
            "Name": obj.Name,
            "Label": obj.Label,
            "TypeId": obj.TypeId,
            "ShapeType": ws.ShapeType,
            "isSolid": ws.ShapeType == "Solid",
            "Solids": len(ws.Solids),
            "Shells": len(ws.Shells),
            "Faces": len(ws.Faces),
            "isValid": bool(ws.isValid()),
            "Volume_mm3": round(ws.Volume, 4),
            "world_bound_box_loose": bb_dict(ws.BoundBox),
            "world_optimal_bound_box_occt": bb_dict(ws.optimalBoundingBox()),
            "world_tessellated_bounds": tess_bounds(ws, 0.02),
            "world_vertex_bounds": vertex_bounds(ws),
            "role": (
                "fan_frame" if obj.Label.startswith("NF-A8_frame") else
                "impeller_part" if "impeller" in obj.Label.lower() else
                "anti_vibration_mount_accessory" if obj.Label.upper().startswith("NA-AVP") else
                "hub_sticker_label" if obj.Label.startswith("Fan-Label") else "other"
            ),
        })

    frame_ws = [ws for (o, ws) in part_features if o.Label.startswith("NF-A8_frame")][0]
    impeller_list = [(o, ws) for (o, ws) in part_features if "impeller" in o.Label.lower()]
    avp_list = [(o, ws) for (o, ws) in part_features if o.Label.upper().startswith("NA-AVP")]
    label_list = [(o, ws) for (o, ws) in part_features if o.Label.startswith("Fan-Label")]

    # Original mounting holes: slice inside bottom bore segment Z=-17.75 (well inside Z=-19..-14 bore)
    orig_holes_z = get_hole_report_at_z(frame_ws, -17.75)
    orig_holes_top_z = get_hole_report_at_z(frame_ws, 4.75)

    # Frame planar side walls positions and main top/bottom planar Z faces
    px_planes = sorted(set(round(f.Vertexes[0].Point.x, 4) for f in frame_ws.Faces if isinstance(f.Surface, Part.Plane) and abs(f.Surface.Axis.x) > 0.999 and f.Area > 20))
    py_planes = sorted(set(round(f.Vertexes[0].Point.y, 4) for f in frame_ws.Faces if isinstance(f.Surface, Part.Plane) and abs(f.Surface.Axis.y) > 0.999 and f.Area > 20))

    # Retained objects for 15 mm scaled STEP: frame + impeller objects (all scaled together in Z by 0.6)
    retained = [(o, ws) for (o, ws) in part_features if o.Label.startswith("NF-A8_frame") or "impeller" in o.Label.lower()]
    excluded = [(o, ws) for (o, ws) in part_features if (o, ws) not in retained]

    orig_z_min, orig_z_max = -19.0, 6.0
    orig_body_thickness = 25.0
    target_thickness = 15.0
    sz = target_thickness / orig_body_thickness  # 0.6
    offset_z = -sz * orig_z_min  # +11.4

    # Read in-memory already exported file or regenerate to guarantee match: recompute from source and export fresh to ensure full consistency
    M = App.Matrix()
    M.A11 = 1.0; M.A22 = 1.0; M.A33 = sz; M.A34 = offset_z
    M.A14 = 0.0; M.A24 = 0.0; M.A31 = 0.0; M.A32 = 0.0
    M.A41 = 0.0; M.A42 = 0.0; M.A43 = 0.0; M.A44 = 1.0

    sdoc = App.newDocument("FinalScaledBuild")
    scaled_objs = []
    per_obj = []
    for (o, ws) in retained:
        sh_s = ws.transformGeometry(M)
        no = sdoc.addObject("Part::Feature", o.Name)
        no.Label = o.Label
        no.Shape = sh_s
        scaled_objs.append(no)
        per_obj.append({
            "Label": o.Label,
            "ShapeType_before": ws.ShapeType, "ShapeType_after": sh_s.ShapeType,
            "isValid_before": bool(ws.isValid()), "isValid_after_in_memory": bool(sh_s.isValid()),
            "Solids_before": len(ws.Solids), "Solids_after_in_memory": len(sh_s.Solids),
            "Shells_before": len(ws.Shells), "Shells_after_in_memory": len(sh_s.Shells),
            "solids_count_preserved": len(ws.Solids) == len(sh_s.Solids),
            "z_bounds_tessellated_before": tess_bounds(ws, 0.03)["ZMin"] if False else None,
        })
    # Add tessellated z bounds into per_obj cleanly
    for i, (o, ws) in enumerate(retained):
        tb_before = tess_bounds(ws, 0.02)
        tb_after = tess_bounds(scaled_objs[i].Shape, 0.02)
        per_obj[i]["z_range_tessellated_before_mm"] = [tb_before["ZMin"], tb_before["ZMax"]]
        per_obj[i]["z_range_tessellated_after_mm"] = [tb_after["ZMin"], tb_after["ZMax"]]
        per_obj[i]["x_range_tessellated_before_mm"] = [tb_before["XMin"], tb_before["XMax"]]
        per_obj[i]["x_range_tessellated_after_mm"] = [tb_after["XMin"], tb_after["XMax"]]
        per_obj[i]["y_range_tessellated_before_mm"] = [tb_before["YMin"], tb_before["YMax"]]
        per_obj[i]["y_range_tessellated_after_mm"] = [tb_after["YMin"], tb_after["YMax"]]

    sdoc.recompute()
    Import.export(scaled_objs, OUT_STEP)

    # Re-import the exported STEP and verify on the delivered file itself
    rdoc = App.newDocument("FinalReimport")
    Import.insert(OUT_STEP, rdoc.Name)
    rdoc.recompute()

    re_parts = []
    for o in rdoc.Objects:
        if o.TypeId == "Part::Feature" and not o.Shape.isNull():
            ws = world_shape(o)
            if ws.Faces and ws.BoundBox.XLength < 1e50:
                re_parts.append((o, ws))

    re_frame_ws = [ws for (o, ws) in re_parts if "frame" in o.Label.lower()][0]
    # Slices inside scaled bore segments: original z=-17.75 -> scaled z = 0.6*(-17.75)+11.4 = 0.75; orig z=4.75 -> scaled z = 14.25
    re_holes_bottom = get_hole_report_at_z(re_frame_ws, 0.75)
    re_holes_top = get_hole_report_at_z(re_frame_ws, 14.25)

    all_re_shapes = [ws for (_, ws) in re_parts]
    comp = Part.makeCompound(all_re_shapes)
    comp_tess = tess_bounds(comp, 0.02)
    comp_vert = vertex_bounds(comp)

    # Pairwise solid common volume among re-imported solids (interference check)
    re_solid_list = []
    for (o, ws) in re_parts:
        for sol in ws.Solids:
            re_solid_list.append((o.Label, sol))
    re_common = []
    for i in range(len(re_solid_list)):
        for j in range(i + 1, len(re_solid_list)):
            na, sa = re_solid_list[i]; nb, sb = re_solid_list[j]
            re_common.append({
                "a": na, "b": nb,
                "common_volume_mm3": round(sa.common(sb).Volume, 6),
            })

    # Original solids interference for comparison
    orig_solid_list = []
    for (o, ws) in retained:
        for sol in ws.Solids:
            orig_solid_list.append((o.Label, sol))
    orig_common = []
    for i in range(len(orig_solid_list)):
        for j in range(i + 1, len(orig_solid_list)):
            na, sa = orig_solid_list[i]; nb, sb = orig_solid_list[j]
            orig_common.append({
                "a": na, "b": nb,
                "common_volume_mm3": round(sa.common(sb).Volume, 6),
            })

    # Check X/Y bbox of frame side walls: compute distance of points or check planar wall positions before/after via slice bbox at mid hole level
    # Frame outer X/Y extents at main side walls from tess bounds (note tiny local feature to X=40.1 exists on original frame too, unchanged)
    f_tb_before = tess_bounds(frame_ws, 0.02)
    f_tb_after = tess_bounds(re_frame_ws, 0.02)

    report = {
        "source_step_file": os.path.basename(SRC_STEP),
        "source_step_size_bytes": os.path.getsize(SRC_STEP),
        "freecad_version": App.Version(),
        "objects_summary": {
            "total_part_feature_objects": len(part_features),
            "app_part_containers": container_parts,
            "datum_helper_objects_excluded_count": datum_count,
            "total_solids_across_all_part_features": sum(len(ws.Solids) for (_, ws) in part_features),
            "total_shells_top_level_objects": sum(len(ws.Shells) for (_, ws) in part_features),
        },
        "axial_axis": "Z",
        "axial_direction_explanation": "Fan thickness/rotation axis is Z; fan face plane is X-Y.",
        "frame_dimensions": {
            "nominal_outer_mm": "80.0 x 80.0 x 25.0",
            "x_length_mm": 80.0,
            "y_length_mm": 80.0,
            "z_thickness_mm": 25.0,
            "x_side_wall_planes_mm": [-40.0, 40.0],
            "y_side_wall_planes_mm": [-40.0, 40.0],
            "z_bottom_main_face_mm": -19.0,
            "z_top_main_face_mm": 6.0,
            "tessellated_frame_bounds_mm": f_tb_before,
            "small_feature_note": "Main frame side planes are at X=-40 and +40, Y=-40 and +40, Z=-19 and +6 (80x80x25 mm). A tiny local detail on +X side reaches X=40.1 mm (present identically before and after scaling).",
        },
        "naive_bbox_caveat": "OCCT default Shape.BoundBox is loose on this STEP's BSpline surfaces (reports ~88.26 mm X/Y span on original frame). Tessellated point bounds (tolerance 0.02 mm) and planar face positions confirm exact 80x80x25 mm fan body. Including the 8 NA-AVP silicone mounts, raw assembly spans Z=-20..+7 = 27 mm.",
        "overall_original_assembly_tessellated_bounds_all_solids": tess_bounds(Part.makeCompound([ws for (_, ws) in part_features if ws.Solids]), 0.05),
        "impeller": {
            "separate_from_frame_object": True,
            "is_single_solid": False,
            "structure": "One small hub-disc solid object (NF-A8_impeller-public, ShapeType=Solid, 1 Solid, Z=-15.1..-14.0 mm) and one open impeller blade Shell object (NF-A8_impeller-public001, ShapeType=Shell, 0 Solids, 1 Shell, tessellated Z about -16.0..+1.4 mm).",
            "object_labels": [o.Label for (o, _) in impeller_list],
        },
        "frame_and_impeller_relationship": "Frame and impeller are separate imported objects; impeller parts are not fused into frame solid.",
        "mounting_holes_original": {
            "count": 4,
            "hole_centers_xy_mm": [[-35.75, -35.75], [-35.75, 35.75], [35.75, -35.75], [35.75, 35.75]],
            "hole_diameter_mm": 4.3,
            "hole_radius_mm": 2.15,
            "hole_spacing_x_mm": 71.5,
            "hole_spacing_y_mm": 71.5,
            "bore_geometry_note": "r=2.15 mm cylindrical bore segments sit in end mounting flanges (bottom flange bores Z=-19..-14 mm; top flange bores near top up to Z=+6 mm), with wider relief around NA-AVP silicone mounts in the middle. Sectioning at mid-fan Z=-6.5 therefore does not intersect the Ø4.3 bores.",
            "verified_by_slice_at_z_minus17_75": orig_holes_z,
            "verified_by_slice_at_z_plus4_75": orig_holes_top_z,
        },
        "extra_objects_and_accessories": {
            "anti_vibration_silicone_mounts": {
                "count": len(avp_list),
                "labels": [o.Label for (o, _) in avp_list],
                "effect": "Four NA-AVP solids span Z=-20..-7 mm and four span Z=-6..+7 mm, extending beyond the 25 mm fan body and enlarging assembly Z envelope to 27 mm.",
            },
            "hub_label_sticker": {
                "count": len(label_list),
                "labels": [o.Label for (o, _) in label_list],
                "effect": "D29 mm disc of 0.5 mm thickness at Z=5.9..6.4 mm, protruding 0.4 mm above main Z=6.0 top face.",
            },
            "screws": "No screw hardware objects present.",
        },
        "all_objects": objects_report,
        "scaled_15mm": {
            "output_step_file": os.path.basename(OUT_STEP),
            "output_step_size_bytes": os.path.getsize(OUT_STEP),
            "method": "Part.Shape.transformGeometry(matrix) (non-uniform affine transform converts surfaces to BSpline while keeping topology). Scale matrix has Sx=1.0, Sy=1.0, Sz=0.6 and Z translation +11.4 mm.",
            "scale_factor_x": 1.0,
            "scale_factor_y": 1.0,
            "scale_factor_z": round(sz, 6),
            "z_mapping_formula": "z_new = 0.6 * z_old + 11.4 (original body Z=[-19, +6] maps to Z=[0, 15])",
            "retained_objects_scaled": [o.Label for (o, _) in retained],
            "excluded_objects_and_why": {
                "labels": [o.Label for (o, _) in excluded],
                "reason": "8 NA-AVP silicone anti-vibration mount accessories (extend to Z=-20 and +7 beyond the 25 mm body) and the D29 sticker disc (protrudes to Z=6.4). Excluding these mounting accessories yields the clean 80x80x15 mm fan body. Scaling all retained body/impeller parts with the same matrix preserves their relative axial positions.",
            },
            "per_object_verification_in_memory": per_obj,
            "reimported_from_exported_step": {
                "objects": [
                    {
                        "Label": o.Label,
                        "ShapeType": ws.ShapeType,
                        "isValid": bool(ws.isValid()),
                        "Solids": len(ws.Solids),
                        "Shells": len(ws.Shells),
                        "tessellated_bounds_mm": tess_bounds(ws, 0.02),
                    }
                    for (o, ws) in re_parts
                ],
                "all_shapes_isValid": all(bool(ws.isValid()) for (_, ws) in re_parts),
                "combined_tessellated_bounds_mm": comp_tess,
                "combined_vertex_bounds_mm": comp_vert,
            },
            "verification": {
                "every_shape_isValid": all(bool(ws.isValid()) for (_, ws) in re_parts),
                "solids_counts_match_per_object": all(p["solids_count_preserved"] for p in per_obj),
                "solids_total_before": sum(len(ws.Solids) for (_, ws) in retained),
                "solids_total_after_reimported": sum(len(ws.Solids) for (_, ws) in re_parts),
                "shells_total_before_on_retained_objects": sum(len(ws.Shells) for (_, ws) in retained),
                "shells_total_after_reimported": sum(len(ws.Shells) for (_, ws) in re_parts),
                "thickness_z_mm_tessellated": comp_tess["ZLength"],
                "thickness_z_mm_vertex_bounds": comp_vert["ZLength"],
                "thickness_exactly_15mm": abs(comp_tess["ZLength"] - 15.0) < 1e-3 and abs(comp_vert["ZLength"] - 15.0) < 1e-4,
                "frame_x_y_size_unchanged": abs(f_tb_after["YLength"] - f_tb_before["YLength"]) < 1e-3 and abs(f_tb_after["XMin"] - f_tb_before["XMin"]) < 1e-3 and abs(f_tb_after["XMax"] - f_tb_before["XMax"]) < 1e-3,
                "mounting_holes_slice_bottom_flange": re_holes_bottom,
                "mounting_holes_slice_top_flange": re_holes_top,
                "mounting_hole_spacing_x_mm": re_holes_bottom.get("spacing_x_mm"),
                "mounting_hole_spacing_y_mm": re_holes_bottom.get("spacing_y_mm"),
                "mounting_hole_spacing_still_71_5": bool(re_holes_bottom.get("spacing_x_mm") and abs(re_holes_bottom["spacing_x_mm"] - 71.5) < 1e-3 and abs(re_holes_bottom["spacing_y_mm"] - 71.5) < 1e-3),
                "hole_diameter_unchanged_mm": re_holes_bottom["holes"][0]["diam_x_mm"] if re_holes_bottom["holes"] else None,
                "pairwise_solid_interference_before": orig_common,
                "pairwise_solid_interference_after_reimported": re_common,
            },
        },
    }

    with open(REPORT_JSON, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
    print("FINAL REPORT OK")
    print("verification:", json.dumps(report["scaled_15mm"]["verification"], indent=2)[:2000])

try:
    main()
    os._exit(0)
except Exception as e:
    with open(REPORT_JSON, "w", encoding="utf-8") as f:
        json.dump({"error": str(e), "traceback": traceback.format_exc()}, f, indent=2)
    os._exit(1)
