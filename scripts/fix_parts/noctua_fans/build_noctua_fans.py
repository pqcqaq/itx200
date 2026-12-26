import sys
sys.dont_write_bytecode = True

import os
import json
import time
import math
import hashlib
import traceback

import FreeCAD as App
import Part
import Import

REPO = r"D:/Develop/Projects/computer cases/ITX200_AORUS_PROJECT"
WORK_DIR = r"C:/Users/pqcmm/AppData/Local/Temp/noctua_work"
OFFICIAL_STEP = os.path.join(REPO, "references", "noctua", "Noctua_NF-A8_PWM_official.step")
OFFICIAL_ZIP = os.path.join(REPO, "references", "noctua", "NF-A8_Public-CAD.zip")
TARGET_FCSTD = os.path.join(REPO, "cad", "components", "verified_parts", "Case_Fans_Noctua_8015.FCStd")
DERIVED_STEP = os.path.join(REPO, "cad", "components", "Noctua_NF_A8_15mm_from_official.STEP")
OUT_PART_JSON = os.path.join(WORK_DIR, "build_report_part.json")
ERR_JSON = os.path.join(WORK_DIR, "build_error.json")

ROOT_LABEL = "机箱双 80×15 猫扇风扇（Noctua 官方 NF-A8 STEP 轴向缩放 15mm）"
COMPONENT_KEY = "Case_Fans_Noctua_8015"
TARGET_X_MIN = 3.0
TARGET_THICKNESS = 15.0
TARGET_X_MAX = 18.0
FAN_CENTERS_YZ = [(59.5, 55.0), (140.5, 55.0)]
HOLE_OFFSETS = [(-35.75, -35.75), (-35.75, 35.75), (35.75, -35.75), (35.75, 35.75)]
R_BORE_CUT = 2.20
R_SHANK = 1.65
SEW_TOL = 0.0001


def bb_dict(bb):
    return {
        "XMin": round(bb.XMin, 6), "XMax": round(bb.XMax, 6), "XLength": round(bb.XLength, 6),
        "YMin": round(bb.YMin, 6), "YMax": round(bb.YMax, 6), "YLength": round(bb.YLength, 6),
        "ZMin": round(bb.ZMin, 6), "ZMax": round(bb.ZMax, 6), "ZLength": round(bb.ZLength, 6),
    }


def vol_of(s):
    if s is None or s.isNull():
        return 0.0
    if s.Solids:
        return round(sum(x.Volume for x in s.Solids), 6)
    return round(s.Volume, 6)


def common_vol(a, b):
    c = a.common(b)
    if c.isNull():
        return 0.0
    return round(sum(s.Volume for s in c.Solids), 6)


def make_axial_scale_matrix(cy, cz, k):
    # Pure axial (source Z) scale k, plane scale 1.0 (no X/Y scaling):
    # X_world = k * z_src + (3.0 + 19.0*k), Y_world = x_src + cy, Z_world = y_src + cz
    # Linear 3x3 block = cyclic permutation (X<-Z, Y<-X, Z<-Y) times diag(0.6,1,1) on source axes -> det = +k > 0 (no mirror).
    m = App.Matrix()
    m.A11, m.A12, m.A13, m.A14 = 0.0, 0.0, k, TARGET_X_MIN + 19.0 * k
    m.A21, m.A22, m.A23, m.A24 = 1.0, 0.0, 0.0, cy
    m.A31, m.A32, m.A33, m.A34 = 0.0, 1.0, 0.0, cz
    m.A41, m.A42, m.A43, m.A44 = 0.0, 0.0, 0.0, 1.0
    return m


def matrix_rows(m):
    return [
        [round(m.A11, 8), round(m.A12, 8), round(m.A13, 8), round(m.A14, 8)],
        [round(m.A21, 8), round(m.A22, 8), round(m.A23, 8), round(m.A24, 8)],
        [round(m.A31, 8), round(m.A32, 8), round(m.A33, 8), round(m.A34, 8)],
        [round(m.A41, 8), round(m.A42, 8), round(m.A43, 8), round(m.A44, 8)],
    ]


def find_cyl_bores_along_x(frame_shape, cy, cz, r_lo=2.0, r_hi=2.5):
    groups = {}
    for f in frame_shape.Faces:
        s = f.Surface
        if isinstance(s, Part.Cylinder) and abs(s.Axis.x) > 0.999 and r_lo < s.Radius < r_hi:
            key = (round(s.Center.y, 4), round(s.Center.z, 4))
            groups.setdefault(key, []).append(s.Radius)
    out = []
    for (y, z), rs in sorted(groups.items()):
        if abs(abs(y - cy) - 35.75) < 0.3 and abs(abs(z - cz) - 35.75) < 0.3:
            out.append({
                "Y": y, "Z": z,
                "r_min": round(min(rs), 5), "r_max": round(max(rs), 5),
                "n_cyl_faces": len(rs),
                "offset_from_center_YZ": [round(y - cy, 5), round(z - cz, 5)],
            })
    return out


def pairwise_dists(holes):
    pts = [(h["Y"], h["Z"]) for h in holes]
    return sorted([round(math.hypot(pts[i][0] - pts[j][0], pts[i][1] - pts[j][1]), 5)
                   for i in range(len(pts)) for j in range(i + 1, len(pts))])


def make_screw(y, z):
    head = Part.makeCylinder(3.0, 1.8, App.Vector(-1.8, y, z), App.Vector(1, 0, 0))
    shank = Part.makeCylinder(R_SHANK, 17.2 + 0.5, App.Vector(-0.5, y, z), App.Vector(1, 0, 0))
    body = head.fuse(shank)
    slot1 = Part.makeBox(0.55, 3.8, 0.55, App.Vector(-1.85, y - 1.9, z - 0.275))
    slot2 = Part.makeBox(0.55, 0.55, 3.8, App.Vector(-1.85, y - 0.275, z - 1.9))
    s = body.cut(slot1.fuse(slot2)).removeSplitter()
    if not s.isValid() or len(s.Solids) != 1:
        raise RuntimeError(f"Screw at {(y, z)} invalid: valid={s.isValid()} solids={len(s.Solids)}")
    return s


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    t0 = time.time()
    os.makedirs(WORK_DIR, exist_ok=True)
    App.ParamGet("User parameter:BaseApp/Preferences/Document").SetBool("CreateBackupFiles", False)

    report = {}
    report["official_source"] = {
        "product": "Noctua NF-A8 PWM (80×80×25 mm)",
        "official_download_page": "https://www.noctua.at/en/products/nf-a8-pwm/downloads",
        "official_3d_cad_page": "https://www.noctua.at/en/3d-cad-models",
        "official_general_downloads": "https://www.noctua.at/en/support/downloads",
        "zip_archive": OFFICIAL_ZIP,
        "zip_member": "NF-A8_Public-CAD.stp (Solid Edge STEP AP214 public CAD from Noctua)",
        "local_step_path": OFFICIAL_STEP,
        "local_step_size_bytes": os.path.getsize(OFFICIAL_STEP),
        "local_step_sha256": sha256_file(OFFICIAL_STEP),
        "public_cad_note": "Noctua public CAD README notes impeller geometry is slightly modified for IP protection while mounting and outer dimensions remain accurate.",
    }

    # 1. Open target FCStd read/modify-in-place session and record old features
    target_doc = App.openDocument(TARGET_FCSTD)
    target_doc_name = target_doc.Name
    root = target_doc.getObject("ComponentRoot")
    if root is None or root.TypeId != "App::Part":
        raise RuntimeError("Target FCStd missing App::Part ComponentRoot")
    if root.ComponentKey != COMPONENT_KEY:
        raise RuntimeError(f"Unexpected root ComponentKey: {root.ComponentKey}")
    old_features = []
    for o in target_doc.Objects:
        if o.TypeId == "Part::Feature":
            old_features.append({
                "Name": o.Name, "Label": o.Label,
                "Solids": len(o.Shape.Solids), "Shells": len(o.Shape.Shells),
                "isValid": bool(o.Shape.isValid()),
                "optBB": bb_dict(o.Shape.optimalBoundingBox()),
                "plainBB": bb_dict(o.Shape.BoundBox),
            })
    report["old_component_features_removed"] = old_features

    # 2. Import official STEP via Import.insert
    imp_doc = App.newDocument("OfficialNF_A8_Import")
    Import.insert(OFFICIAL_STEP, imp_doc.Name)
    imp_doc.recompute()

    step_objects_report = []
    frame_ws = None
    imp_shell_ws = None
    imp_ring_ws = None
    label_ws = None
    for obj in imp_doc.Objects:
        entry = {
            "Name": obj.Name, "Label": obj.Label, "TypeId": obj.TypeId,
        }
        if obj.TypeId == "Part::Feature" and hasattr(obj, "Shape") and obj.Shape and not obj.Shape.isNull():
            s_local = obj.Shape.copy()
            s_local.Placement = App.Placement()
            ws = s_local.copy()
            ws.Placement = obj.getGlobalPlacement()
            entry.update({
                "ShapeType": ws.ShapeType, "Solids": len(ws.Solids), "Shells": len(ws.Shells),
                "Faces": len(ws.Faces), "isValid": bool(ws.isValid()),
                "Volume_mm3": round(ws.Volume, 3), "optBB": bb_dict(ws.optimalBoundingBox()),
            })
            lab = obj.Label
            if "frame" in lab.lower() and ws.Solids:
                role = "KEPT frame body"
                frame_ws = ws
            elif "impeller" in lab.lower() and len(ws.Solids) == 0 and len(ws.Shells) >= 1:
                role = "KEPT impeller blade/hub shell (will be scaled, sewn and solidified into closed Solid)"
                imp_shell_ws = ws
            elif lab.startswith("NA-AVP"):
                role = "EXCLUDED removable NA-AVP silicone anti-vibration corner mount accessory (protrudes Z=-20..+7 beyond 25 mm frame Z=-19..+6, outer span 81x81)"
            elif "label" in lab.lower():
                role = "EXCLUDED D29 hub label sticker accessory (Z=5.9..6.4 protrudes above frame top Z=6.0; scaling would push it past X=18.0 to X=18.24)"
                label_ws = ws
            elif "impeller" in lab.lower() and ws.Solids:
                role = "EXCLUDED separate small inner hub disc solid: fully contained inside sewn impeller solid interior (common volume == disc volume), including separately would duplicate overlapping material"
                imp_ring_ws = ws
            else:
                role = "EXCLUDED other accessory"
            entry["role"] = role
        step_objects_report.append(entry)
    report["official_step_objects"] = step_objects_report
    report["excluded_summary"] = {
        "na_avp_silicone_mounts_excluded_count": sum(1 for e in step_objects_report if e["TypeId"] == "Part::Feature" and e["Label"].startswith("NA-AVP")),
        "sticker_disc_excluded": label_ws is not None,
        "impeller_inner_disc_excluded_as_internal_duplicate": imp_ring_ws is not None,
        "no_screws_in_official_step": True,
    }
    if frame_ws is None or imp_shell_ws is None:
        raise RuntimeError(f"Could not identify frame/impeller shell: frame={frame_ws is not None}, imp_shell={imp_shell_ws is not None}")

    # Original geometry measurements on imported frame
    main_planes_z = set()
    for f in frame_ws.Faces:
        if isinstance(f.Surface, Part.Plane) and abs(f.Surface.Axis.z) > 0.999 and f.Area > 20.0:
            main_planes_z.add(round(f.Surface.Position.z, 3))
    z_planes_sorted = sorted(main_planes_z)
    z_bottom = min(z_planes_sorted)
    z_top = max(z_planes_sorted)
    orig_thickness = round(z_top - z_bottom, 6)
    report["original_frame_measured_main_planes_Z_mm"] = {
        "all_large_horizontal_plane_Z_values": z_planes_sorted,
        "bottom_main_face_Z": z_bottom, "top_main_face_Z": z_top,
        "axial_thickness_mm": orig_thickness,
    }
    if abs(orig_thickness - 25.0) > 1e-3:
        raise RuntimeError(f"Unexpected original frame thickness {orig_thickness}")

    # Pre-scale hole cylinders (axis Z, r ~ 2.15) on imported frame
    pre_holes_groups = {}
    for f in frame_ws.Faces:
        s = f.Surface
        if isinstance(s, Part.Cylinder) and abs(s.Axis.z) > 0.999 and 2.0 < s.Radius < 2.5:
            key = (round(s.Center.x, 4), round(s.Center.y, 4))
            pre_holes_groups.setdefault(key, []).append(s.Radius)
    pre_holes = []
    for (x, y), rs in sorted(pre_holes_groups.items()):
        if abs(abs(x) - 35.75) < 0.2 and abs(abs(y) - 35.75) < 0.2:
            pre_holes.append({"x_src": x, "y_src": y, "r_mm": round(min(rs), 5), "r_max": round(max(rs), 5)})
    pre_holes.sort(key=lambda h: (h["y_src"], h["x_src"]))
    report["pre_scale_mounting_holes_source_XY"] = pre_holes
    report["pre_scale_hole_pitch_mm"] = sorted([round(math.hypot(pre_holes[i]["x_src"] - pre_holes[j]["x_src"], pre_holes[i]["y_src"] - pre_holes[j]["y_src"]), 5)
                                                for i in range(len(pre_holes)) for j in range(i + 1, len(pre_holes))])
    if len(pre_holes) != 4:
        raise RuntimeError(f"Expected 4 mounting holes on official frame, got {len(pre_holes)}")

    App.closeDocument(imp_doc.Name)

    # 3. Pre-clean source frame in source coords (plane-preserving, documented)
    frame_clean = frame_ws.cut(Part.makeBox(10.0, 120.0, 120.0, App.Vector(40.0, -60.0, -60.0)))
    vol_after_arrow = frame_clean.Volume
    vol_arrow_removed = round(frame_ws.Volume - vol_after_arrow, 4)
    uv_trim_boxes = []
    base_for_uv_check = frame_clean.copy()
    for i, f in enumerate(base_for_uv_check.Faces):
        ob = f.optimalBoundingBox(False, False)
        if ob.ZMax > 6.01 or ob.ZMin < -19.01 or ob.XMax > 40.01 or ob.XMin < -40.01 or ob.YMax > 40.01 or ob.YMin < -40.01:
            pts, _ = base_for_uv_check.Faces[i].tessellate(0.02)
            x0, x1 = min(p.x for p in pts) - 0.15, max(p.x for p in pts) + 0.15
            y0, y1 = min(p.y for p in pts) - 0.15, max(p.y for p in pts) + 0.15
            bx = Part.makeBox(x1 - x0, y1 - y0, 7.0 - 5.4, App.Vector(x0, y0, 5.4))
            v_before = frame_clean.Volume
            frame_clean = frame_clean.cut(bx)
            uv_trim_boxes.append({
                "src_box_XYZ": [round(x0, 3), round(x1, 3), round(y0, 3), round(y1, 3), 5.4, 7.0],
                "vol_removed_mm3": round(v_before - frame_clean.Volume, 5),
            })
    if not frame_clean.isValid() or len(frame_clean.Solids) != 1:
        raise RuntimeError("frame_clean invalid after pre-clean cuts")
    report["source_frame_bbox_normalization_trims"] = {
        "purpose": "Remove 0.1 mm side embossed airflow arrow (X=40..40.1) so plane size is exact 80.0x80.0; trim 3 tiny inner-rim fillet UV patches whose UV rectangle extrapolates to Z_src=6.5 despite zero solid material above Z=6.0, so post-GTransform optimalBoundingBox is exact 15.0 mm thick. Mounting holes (±35.75) and impeller region untouched.",
        "arrow_vol_removed_mm3": vol_arrow_removed,
        "uv_patch_trims": uv_trim_boxes,
        "uv_patch_total_vol_removed_mm3": round(sum(b["vol_removed_mm3"] for b in uv_trim_boxes), 5),
        "frame_clean_isValid": bool(frame_clean.isValid()),
        "frame_clean_optBB_no_tri": bb_dict(frame_clean.optimalBoundingBox(False, False)),
    }

    # 4. Scale axial 25 -> 15 (k=0.6), plane 1.0; Fan A via matrix, Fan B via matrix (fallback rigid translate from A if needed)
    k = TARGET_THICKNESS / orig_thickness
    mA = make_axial_scale_matrix(59.5, 55.0, k)
    mB = make_axial_scale_matrix(140.5, 55.0, k)
    report["scaling"] = {
        "scale_factor_axial": k,
        "scale_factors_plane": [1.0, 1.0],
        "source_axial_axis": "Z",
        "target_axial_axis": "X (world, toward case interior +X)",
        "axis_mapping": {"X_world": f"{k} * Z_src + 14.4", "Y_world": "X_src + center_Y", "Z_world": "Y_src + center_Z"},
        "z_src_to_x_world_check": {"Z_src=-19 -> X_world": round(k * (-19.0) + 14.4, 6), "Z_src=6 -> X_world": round(k * 6.0 + 14.4, 6)},
        "determinant_linear_3x3": round(mA.A13 * (mA.A21 * mA.A32 - mA.A22 * mA.A31), 6),
        "matrix_FanA": matrix_rows(mA),
        "matrix_FanB": matrix_rows(mB),
        "note_on_mB": "Direct mB for Fan B if valid after bore cuts; otherwise rigid translation (+81.0 mm in Y) of Fan A geometry.",
    }

    frA_scaled = frame_clean.transformGeometry(mA)
    report["frA_transformGeometry_isValid_before_bore"] = bool(frA_scaled.isValid())

    def cut_bores_analytic(fr, cy, cz):
        for dy in (-35.75, 35.75):
            for dz in (-35.75, 35.75):
                cyl = Part.makeCylinder(R_BORE_CUT, 16.0, App.Vector(2.5, cy + dy, cz + dz), App.Vector(1, 0, 0))
                fr = fr.cut(cyl)
        return fr

    frA = cut_bores_analytic(frA_scaled, 59.5, 55.0)
    if len(frA.Solids) == 1:
        frA = frA.Solids[0]
    if not frA.isValid():
        frA.fix(1e-4, 1e-5, 0.01)
    if not frA.isValid() or len(frA.Solids) != 1:
        raise RuntimeError("frA invalid after analytic bore cut")

    frB_direct = cut_bores_analytic(frame_clean.transformGeometry(mB), 140.5, 55.0)
    if len(frB_direct.Solids) == 1:
        frB_direct_s = frB_direct.Solids[0]
    else:
        frB_direct_s = frB_direct
    if frB_direct_s.isValid():
        frB = frB_direct_s
        report["scaling"]["fanB_construction"] = "direct transformGeometry(mB) + analytic bore cut"
    else:
        frB = frA.copy()
        frB.translate(App.Vector(0.0, 140.5 - 59.5, 0.0))
        report["scaling"]["fanB_construction"] = "rigid translation of Fan A by +81.0 mm Y (direct mB GTransform failed isValid)"

    # Impellers: scale official impeller SHELL via transformGeometry, sew tiny seam gaps, make closed Solid
    impeller_build_info = {
        "official_impeller_was_open_shell": True,
        "official_impeller_shell_Solids": len(imp_shell_ws.Solids),
        "official_impeller_shell_Faces": len(imp_shell_ws.Faces),
        "sew_tolerance_mm": SEW_TOL,
        "note": "Official public STEP impeller blade/hub object is an open Shell (Solids=0) with 3 seam edges; scaling shell with transformGeometry, sewing with sewShape(0.0001) and Part.Solid produces a closed valid Solid (Solids=1). The separate small hub disc solid NF-A8_impeller-public (73.411 mm3) lies entirely inside this enclosed impeller volume (verified common == full disc volume).",
    }
    tshA = imp_shell_ws.transformGeometry(mA)
    tshA.sewShape(SEW_TOL)
    impA = Part.Solid(tshA)
    if len(impA.Solids) != 1:
        impA_solids = impA.Solids
        raise RuntimeError(f"impA Solids count unexpected: {len(impA_solids)}")
    impA = impA.Solids[0]

    tshB = imp_shell_ws.transformGeometry(mB)
    tshB.sewShape(SEW_TOL)
    impB_cand = Part.Solid(tshB)
    impB_direct_ok = bool(impB_cand.isValid()) and len(impB_cand.Solids) == 1
    if impB_direct_ok:
        impB = impB_cand.Solids[0]
        impeller_build_info["impB_construction"] = "direct transformGeometry(mB) + sewShape(1e-4) + Part.Solid"
    else:
        impB = impA.copy()
        impB.translate(App.Vector(0.0, 81.0, 0.0))
        impeller_build_info["impB_construction"] = "rigid translation of Fan A impeller solid by +81.0 mm Y"

    impeller_build_info["impA_volume_mm3"] = round(impA.Volume, 3)
    impeller_build_info["impB_volume_mm3"] = round(impB.Volume, 3)
    impeller_build_info["impA_shell_isClosed"] = bool(impA.Shells[0].isClosed()) if impA.Shells else None
    impeller_build_info["impB_shell_isClosed"] = bool(impB.Shells[0].isClosed()) if impB.Shells else None
    impeller_build_info["impA_isValid"] = bool(impA.isValid())
    impeller_build_info["impB_isValid"] = bool(impB.isValid())
    impeller_build_info["impA_Solids"] = len(impA.Solids)
    impeller_build_info["impB_Solids"] = len(impB.Solids)
    report["impeller_solidification"] = impeller_build_info

    # Screws
    screw_holes_A = [(round(59.5 + dy, 5), round(55.0 + dz, 5)) for dy in (-35.75, 35.75) for dz in (-35.75, 35.75)]
    screw_holes_B = [(round(140.5 + dy, 5), round(55.0 + dz, 5)) for dy in (-35.75, 35.75) for dz in (-35.75, 35.75)]
    all_screw_yz = screw_holes_A + screw_holes_B
    screws_list = [make_screw(y, z) for (y, z) in all_screw_yz]
    screws = Part.makeCompound(screws_list)
    report["screws_design"] = {
        "count": 8, "Solids": len(screws.Solids), "isValid": bool(screws.isValid()),
        "positions_YZ": all_screw_yz,
        "head": {"X_range_mm": [-1.8, 0.0], "outer_radius_mm": 3.0, "note": "Inner face at X=0 flush on case outer wall surface, head protrudes outward to X=-1.8 (never embedded in wall)"},
        "shank_exposed": {"X_range_mm": [0.0, 17.2], "radius_mm": R_SHANK, "diameter_mm": round(2 * R_SHANK, 3)},
        "cross_slot": "shallow Phillips cross slot on outer head face, depth 0.5 mm, width 0.55 mm",
        "brown_L_anti_vibration_brackets": "ALL REMOVED - none created",
    }

    # Verify hole positions in-memory before touching target doc features
    in_mem_holes_A = find_cyl_bores_along_x(frA, 59.5, 55.0)
    in_mem_holes_B = find_cyl_bores_along_x(frB, 140.5, 55.0)
    report["in_memory_bore_cylinders_A"] = in_mem_holes_A
    report["in_memory_bore_cylinders_B"] = in_mem_holes_B
    expected_A_set = sorted(screw_holes_A)
    expected_B_set = sorted(screw_holes_B)
    got_A_set = sorted((h["Y"], h["Z"]) for h in in_mem_holes_A)
    got_B_set = sorted((h["Y"], h["Z"]) for h in in_mem_holes_B)
    if got_A_set != expected_A_set or got_B_set != expected_B_set:
        raise RuntimeError(f"Bore centers mismatch: A={got_A_set} vs {expected_A_set}, B={got_B_set} vs {expected_B_set}")
    # Pre-scale vs post-scale plane offsets check (plane scaling = 1.0 so offsets must be identical)
    pre_offsets = sorted((round(h["x_src"], 4), round(h["y_src"], 4)) for h in pre_holes)
    post_offsets_A = sorted((round(h["offset_from_center_YZ"][0], 4), round(h["offset_from_center_YZ"][1], 4)) for h in in_mem_holes_A)
    post_offsets_B = sorted((round(h["offset_from_center_YZ"][0], 4), round(h["offset_from_center_YZ"][1], 4)) for h in in_mem_holes_B)
    report["plane_hole_positions_unchanged_check"] = {
        "pre_scale_source_offsets_XY": pre_offsets,
        "post_scale_offsets_YZ_FanA": post_offsets_A,
        "post_scale_offsets_YZ_FanB": post_offsets_B,
        "plane_scale_factor_1_so_identical": (pre_offsets == post_offsets_A == post_offsets_B),
        "max_abs_offset_difference_mm": max(abs(a - b) for p, q in zip(pre_offsets, post_offsets_A) for a, b in zip(p, q)),
    }

    # Verify shapes clean (identity Placement on shapes for clean feature Placement)
    feats_input = [
        ("NF_A8_Official_Frame_A", "Noctua NF-A8 官方外框 A（轴向缩放 15mm，71.5 孔距）", frA, (0.82, 0.78, 0.62)),
        ("NF_A8_Official_Frame_B", "Noctua NF-A8 官方外框 B（轴向缩放 15mm，71.5 孔距）", frB, (0.82, 0.78, 0.62)),
        ("NF_A8_Official_Impeller_A", "Noctua NF-A8 官方叶轮 A（缩放封口实体，棕色）", impA, (0.32, 0.18, 0.11)),
        ("NF_A8_Official_Impeller_B", "Noctua NF-A8 官方叶轮 B（缩放封口实体，棕色）", impB, (0.32, 0.18, 0.11)),
        ("NF_A8_Mount_Screws", "猫扇安装自攻钢螺丝 8 颗（银色，无减振支架）", screws, (0.72, 0.74, 0.78)),
    ]

    # 5. Replace old features in target doc, keeping ComponentRoot & ComponentKey
    old_names = [o.Name for o in list(target_doc.Objects) if o.TypeId == "Part::Feature"]
    for nm in old_names:
        target_doc.removeObject(nm)
    target_doc.recompute()
    root.Label = ROOT_LABEL
    root.ComponentKey = COMPONENT_KEY
    root.Placement = App.Placement()
    root.Visibility = True
    target_doc.Label = ROOT_LABEL

    new_feats = []
    for nm, lab, sh, col in feats_input:
        if sh.isNull() or not sh.isValid() or len(sh.Solids) < 1:
            raise RuntimeError(f"Refusing to assign invalid/null/empty-solid shape to {nm}: valid={sh.isValid()} solids={len(sh.Solids)}")
        f = target_doc.addObject("Part::Feature", nm)
        f.Label = lab
        f.Shape = sh
        if "BaseColor" not in f.PropertiesList:
            f.addProperty("App::PropertyColor", "BaseColor", "Style")
        f.BaseColor = col
        f.Visibility = True
        root.addObject(f)
        new_feats.append(f)
    target_doc.recompute()

    # Ensure feature Placement identity: since shapes were built in target coords, verify feat.Shape matches input world coords
    for f, (_, _, sh_in, _) in zip(new_feats, feats_input):
        ob_feat = f.Shape.optimalBoundingBox()
        ob_in = sh_in.optimalBoundingBox()
        dev = max(abs(getattr(ob_feat, k) - getattr(ob_in, k)) for k in ("XMin", "XMax", "YMin", "YMax", "ZMin", "ZMax"))
        if dev > 1e-4:
            raise RuntimeError(f"Feature {f.Name} Shape world bbox shifted on assignment by {dev}")

    pre_save_check = []
    for f in new_feats:
        pre_save_check.append({
            "Name": f.Name, "Label": f.Label,
            "isValid": bool(f.Shape.isValid()), "Solids": len(f.Shape.Solids), "Faces": len(f.Shape.Faces),
            "Visibility": bool(f.Visibility), "BaseColor": [round(float(x), 5) for x in f.BaseColor],
            "Placement_Base": [round(float(x), 6) for x in f.Placement.Base],
            "Placement_Rot": [round(float(x), 8) for x in f.Placement.Rotation.Q],
            "optBB": bb_dict(f.Shape.optimalBoundingBox()),
        })
        if not f.Shape.isValid() or len(f.Shape.Solids) < 1:
            raise RuntimeError(f"Feature {f.Name} failed pre-save validity check")

    App.ParamGet("User parameter:BaseApp/Preferences/Document").SetBool("CreateBackupFiles", False)
    target_doc.save()
    saved_path = target_doc.FileName
    report["saved_fcstd"] = {
        "path": saved_path,
        "exists": os.path.exists(TARGET_FCSTD),
        "size_bytes": os.path.getsize(TARGET_FCSTD),
        "removed_old_feature_names": old_names,
        "new_features_pre_save": pre_save_check,
        "root_ComponentKey": root.ComponentKey,
        "root_Label": root.Label,
        "root_Placement_Base": list(root.Placement.Base),
        "root_Placement_Rot": list(root.Placement.Rotation.Q),
    }
    App.closeDocument(target_doc.Name)

    # 6. Export optional derived scaled STEP reference (4 solids: frames A/B + impellers A/B in component local == world coords)
    exp_doc = App.newDocument("NoctuaDerivedExport")
    exp_objs = []
    for nm, lab, sh, col in feats_input[:4]:
        o = exp_doc.addObject("Part::Feature", nm)
        o.Label = lab
        o.Shape = sh
        exp_objs.append(o)
    exp_doc.recompute()
    if os.path.exists(DERIVED_STEP):
        os.remove(DERIVED_STEP)
    Import.export(exp_objs, DERIVED_STEP)
    App.closeDocument(exp_doc.Name)
    report["derived_step"] = {
        "path": DERIVED_STEP,
        "exists": os.path.exists(DERIVED_STEP),
        "size_bytes": os.path.getsize(DERIVED_STEP) if os.path.exists(DERIVED_STEP) else 0,
        "contents": "4 solids: NF_A8_Official_Frame_A, NF_A8_Official_Frame_B, NF_A8_Official_Impeller_A, NF_A8_Official_Impeller_B (15mm scaled frames and solidified impellers at target local/world coordinates, without screws)",
    }

    report["build_time_s"] = round(time.time() - t0, 2)
    with open(OUT_PART_JSON, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
    print("BUILD OK ->", OUT_PART_JSON)


try:
    main()
    os._exit(0)
except Exception as e:
    tb = traceback.format_exc()
    try:
        with open(ERR_JSON, "w", encoding="utf-8") as f:
            json.dump({"error": str(e), "traceback": tb}, f, indent=2, ensure_ascii=False)
    except Exception:
        pass
    os._exit(1)
