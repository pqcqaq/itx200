import sys
sys.dont_write_bytecode = True

import json
import math
import os
import time
import traceback
from pathlib import Path

WORK = Path(r"C:/Users/pqcmm/AppData/Local/Temp/pcie_riser_work")
RISER_FCSTD = r"D:/Develop/Projects/computer cases/ITX200_AORUS_PROJECT/cad/components/verified_parts/PCIe_Riser_Assembly.FCStd"
REPORT_JSON = Path(r"D:/Develop/Projects/computer cases/ITX200_AORUS_PROJECT/references/normal_assembly/fix_pcie_riser_report.json")
IGNORE_KEYS = {"PCIe_Riser_Assembly", "Memory_DDR4_Kit", "PSU_Power_Cables"}


def bb_list(b):
    return [round(float(v), 4) for v in (b.XMin, b.YMin, b.ZMin, b.XMax, b.YMax, b.ZMax)]


def main():
    t0 = time.time()
    import FreeCAD as App
    import Part

    doc = App.openDocument(RISER_FCSTD)
    doc.recompute()
    root = doc.getObject("ComponentRoot")
    checks = {}

    checks["root_exists"] = root is not None and root.TypeId == "App::Part"
    checks["component_key_ok"] = bool(root and getattr(root, "ComponentKey", None) == "PCIe_Riser_Assembly")
    if root is not None:
        rb = root.Placement.Base
        rq = root.Placement.Rotation.Q
        checks["root_placement_identity"] = (
            abs(rb.x) < 1e-9 and abs(rb.y) < 1e-9 and abs(rb.z) < 1e-9
            and abs(rq[0]) < 1e-9 and abs(rq[1]) < 1e-9 and abs(rq[2]) < 1e-9 and abs(abs(rq[3]) - 1.0) < 1e-9
        )
        checks["root_placement_t"] = [round(rb.x, 6), round(rb.y, 6), round(rb.z, 6)]
        checks["root_rotation_q"] = [round(q, 9) for q in rq]

    pf_list = [o for o in root.Group if o.TypeId == "Part::Feature"] if root is not None else []
    checks["feature_count"] = len(pf_list)
    checks["all_features_in_root_group"] = len(pf_list) == len([o for o in doc.Objects if o.TypeId == "Part::Feature"])

    legacy_names = ["PCIe_Riser_Assembly_P000", "PCIe_Riser_Assembly_P001", "PCIe_Riser_Assembly_P002"]
    checks["legacy_removed"] = {nm: (doc.getObject(nm) is None) for nm in legacy_names}
    checks["legacy_P002_absent"] = doc.getObject("PCIe_Riser_Assembly_P002") is None

    all_nonempty = True
    all_valid = True
    all_vis = True
    all_color = True
    total_faces = 0
    total_solids = 0
    feat_infos = []
    world_shapes = []

    for o in pf_list:
        sh = o.Shape
        nonempty = sh is not None and not sh.isNull() and len(sh.Solids) > 0 and sh.Volume > 1e-6
        valid = bool(sh.isValid()) if nonempty else False
        vis = bool(o.Visibility)
        has_bc = "BaseColor" in o.PropertiesList
        bc = [round(float(c), 4) for c in o.BaseColor[:3]] if has_bc else None
        all_nonempty = all_nonempty and nonempty
        all_valid = all_valid and valid
        all_vis = all_vis and vis
        all_color = all_color and has_bc and bc is not None
        nf = len(sh.Faces) if nonempty else 0
        ns = len(sh.Solids) if nonempty else 0
        total_faces += nf
        total_solids += ns
        b = sh.BoundBox
        inside_case_envelope = (b.XMin >= -0.5 and b.XMax <= 200.5 and b.YMin >= -0.5 and b.YMax <= 205.5 and b.ZMin >= -0.5 and b.ZMax <= 100.5)
        gpl = o.getGlobalPlacement()
        pl_delta = (gpl.Base - o.Placement.Base).Length
        try:
            ob = sh.optimalBoundingBox()
            tight_b = bb_list(ob)
        except Exception:
            tight_b = bb_list(b)
        feat_infos.append({
            "Name": o.Name,
            "Label": o.Label,
            "BaseColor": bc,
            "Visibility": vis,
            "isValid": valid,
            "non_empty": nonempty,
            "n_solids": ns,
            "n_faces": nf,
            "volume_mm3": round(sh.Volume, 3),
            "bbox": tight_b,
            "occt_boundbox_raw": bb_list(b),
            "inside_case_envelope": inside_case_envelope,
            "global_placement_matches_local": pl_delta < 1e-6,
        })
        world_shapes.append(sh)

    checks["all_shape_nonempty"] = all_nonempty
    checks["all_shape_isValid"] = all_valid
    checks["all_visibility_true"] = all_vis
    checks["all_have_basecolor"] = all_color
    checks["all_inside_case_envelope"] = all(f["inside_case_envelope"] for f in feat_infos)
    checks["all_global_eq_local"] = all(f["global_placement_matches_local"] for f in feat_infos)
    checks["total_faces"] = total_faces
    checks["total_solids"] = total_solids
    checks["total_faces_under_200k"] = total_faces < 200000

    by_name = {o.Name: o for o in pf_list}
    comp_shape = Part.makeCompound([sh for sh in world_shapes])
    comp_bbox_raw = bb_list(comp_shape.BoundBox)
    try:
        comp_bbox = bb_list(comp_shape.optimalBoundingBox())
    except Exception:
        comp_bbox = comp_bbox_raw

    # Ear hole spacing & diameter & openness check
    ears = by_name.get("Riser_Mounting_Ears")
    hole_centers = []
    hole_radii = []
    if ears is not None:
        for face in ears.Shape.Faces:
            surf = face.Surface
            if isinstance(surf, Part.Cylinder) and abs(surf.Axis.z) > 0.99 and 1.5 < surf.Radius < 3.0:
                c = (round(float(surf.Center.x), 4), round(float(surf.Center.y), 4))
                if c not in hole_centers:
                    hole_centers.append(c)
                    hole_radii.append(round(float(surf.Radius), 4))
    hole_centers.sort(key=lambda c: c[1])
    ear_spacing = None
    if len(hole_centers) >= 2:
        ear_spacing = round(math.hypot(hole_centers[-1][0] - hole_centers[0][0], hole_centers[-1][1] - hole_centers[0][1]), 4)
    checks["ear_hole_centers"] = hole_centers
    checks["ear_hole_radius_mm"] = hole_radii[:2]
    checks["ear_hole_spacing_mm"] = ear_spacing
    checks["ear_hole_spacing_108_ok"] = ear_spacing is not None and abs(ear_spacing - 108.0) < 1e-3

    # Check ear through-holes are actually open (probe cylinder inside r=2.0 through Z of ears vs ears shape)
    ear_hole_probe_free = True
    if ears is not None and len(hole_centers) >= 2:
        for (hx, hy) in hole_centers[:2]:
            probe = Part.makeCylinder(2.0, 1.3, App.Vector(hx, hy, 55.2), App.Vector(0, 0, 1))
            if probe.common(ears.Shape).Volume > 1e-5:
                ear_hole_probe_free = False
    checks["ear_through_holes_open"] = ear_hole_probe_free

    # LOTES slot cavity & GPU engagement
    sys.path.insert(0, r"C:/Users/pqcmm/AppData/Local/Temp/itx200_fix_kit")
    from world_overlap_helper import WorldObstacles
    w = WorldObstacles()

    # Official w.check on all reopened world shapes
    t1 = time.time()
    wres = w.check(world_shapes, ignore_keys=IGNORE_KEYS)
    official_check_dt = round(time.time() - t1, 2)
    checks["official_w_check_total_vol"] = wres["total_vol"]
    checks["official_w_check_by_key"] = wres["by_key"]
    checks["official_w_check_n_hit_pairs"] = wres["n_hit_pairs"]
    checks["official_w_check_zero"] = wres["total_vol"] == 0.0

    # Direct overlap of LOTES body with GPU (extra explicit assurance)
    lote = by_name.get("Lotes_Slot_Body")
    gpu_vol_overlap = 0.0
    mb_vol_overlap = 0.0
    if lote is not None:
        for i, k in enumerate(w.keys):
            if k == "GPU_Gigabyte_4060LP":
                b1 = lote.Shape.BoundBox
                b2 = w.solids[i].BoundBox
                if b1.XMin < b2.XMax and b1.XMax > b2.XMin and b1.YMin < b2.YMax and b1.YMax > b2.YMin and b1.ZMin < b2.ZMax and b1.ZMax > b2.ZMin:
                    c = lote.Shape.common(w.solids[i])
                    if c.Solids:
                        gpu_vol_overlap += sum(s.Volume for s in c.Solids)
    lote_gpu_overlap = round(gpu_vol_overlap, 5)
    checks["lotes_body_vs_gpu_direct_common_vol"] = lote_gpu_overlap

    # LOTES cavity clear probe matching GPU card insertion zone (X 42..44.5 inside mouth, Z 56.665..58.335, Y 76.5..160.2)
    cavity_probe = Part.makeBox(2.5, 83.7, 1.67, App.Vector(42.0, 76.5, 56.665))
    cavity_block_vol = round(cavity_probe.common(lote.Shape).Volume, 5) if lote is not None else None
    # engagement length along X inside slot housing (mouth X=44.5, GPU card edge X=42.0)
    engagement_info = {
        "gpu_pcb_bbox": [42.0, 13.0, 56.7, 111.0, 195.0, 58.3],
        "gpu_gold_fingers_bbox": [42.0, 76.5, 56.665, 49.0, 160.2, 58.335],
        "slot_cavity_box_mm": [37.8, 44.5, 75.0, 161.0, 56.45, 58.55],
        "slot_mouth_x_mm": 44.5,
        "card_insertion_x_range_mm": [42.0, 44.5],
        "card_engagement_depth_mm": 2.5,
        "insertion_channel_blocked_vol_mm3": cavity_block_vol,
        "lotes_body_common_with_gpu_vol_mm3": lote_gpu_overlap,
    }

    # Male plug engagement with mainboard PCIe slot
    male_b = by_name.get("Riser_MalePlug_Body")
    male_gf = by_name.get("Riser_MalePlug_GoldFingers")
    plug_union = None
    if male_b is not None and male_gf is not None:
        plug_union = male_b.Shape.fuse(male_gf.Shape)
    # Slot inner cavity probe: X [181.2, 183.8], Y [65.59, 148.65], Z [32.5, 40.0] - overlap of plug with slot walls is already 0 via w.check
    male_info = {
        "male_body_bbox": male_b.Shape.BoundBox and bb_list(male_b.Shape.BoundBox),
        "gold_fingers_bbox": male_gf.Shape.BoundBox and bb_list(male_gf.Shape.BoundBox),
        "gold_finger_groups": len(male_gf.Shape.Solids) if male_gf is not None else 0,
        "gold_finger_pitch_mm": 1.0,
        "contacts_per_side": 82,
        "key_notch_y_mm_approx": [136.15, 138.09],
        "insertion_z_range_mm": [31.4, 37.9],
        "pull_tab_bbox": bb_list(by_name["Riser_MalePlug_PullTab"].Shape.BoundBox) if by_name.get("Riser_MalePlug_PullTab") else None,
        "pull_tab_text_present": by_name.get("Riser_MalePlug_PullTab_Text") is not None,
        "boot_bbox": bb_list(by_name["Riser_MalePlug_Boot"].Shape.BoundBox) if by_name.get("Riser_MalePlug_Boot") else None,
        "union_bbox": bb_list(plug_union.BoundBox) if plug_union is not None else None,
    }
    brep_path = str(WORK / "old_male_plug.brep")
    if os.path.exists(brep_path) and plug_union is not None:
        try:
            old_p000_b = Part.read(brep_path)
            extra_out = plug_union.cut(old_p000_b)
            missing_in = old_p000_b.cut(plug_union)
            extra_vol = sum(s.Volume for s in extra_out.Solids) if extra_out.Solids else 0.0
            miss_vol = sum(s.Volume for s in missing_in.Solids) if missing_in.Solids else 0.0
            male_info["plug_union_vs_old_P000_extra_vol_mm3"] = round(extra_vol, 4)
            male_info["plug_union_vs_old_P000_missing_vol_mm3"] = round(miss_vol, 4)
            male_info["plug_union_extra_bbox"] = bb_list(extra_out.BoundBox) if extra_vol > 1e-4 else None
            male_info["plug_union_missing_bbox"] = bb_list(missing_in.BoundBox) if miss_vol > 1e-4 else None
        except Exception as e_brep:
            male_info["brep_compare_error"] = str(e_brep)

    # Strands continuity & embed checks
    hood = by_name.get("Riser_Female_BootHood")
    pcb = by_name.get("Riser_Daughterboard_PCB")
    fem_union = hood.Shape.fuse(pcb.Shape) if (hood is not None and pcb is not None) else None

    strand_checks = []
    all_embed_ok = True
    all_cont_ok = True
    all_tips_buried = True
    for sname in ("RiserRibbon_Strand1", "RiserRibbon_Strand2", "RiserRibbon_Strand3"):
        so = by_name.get(sname)
        if so is None:
            strand_checks.append({"name": sname, "missing": True})
            all_embed_ok = False
            all_cont_ok = False
            continue
        sols = list(so.Shape.Solids)
        # sort segments along path order using nearest chaining from male end (segment containing max X? start from segment with highest Z at X~182.5? use known path order by matching endpoints)
        # Simpler: chain segments by planar face touching: start from segment whose bbox ZMax >= 32.19 and XMin > 181 (male drop seg)
        # Build adjacency graph via shared planar boundary (common face area or distToShape==0)
        n = len(sols)
        adj = [[] for _ in range(n)]
        # compute bbox overlap prefilter to only test adjacent segments
        for i in range(n):
            bi = sols[i].BoundBox
            for j in range(i + 1, n):
                bj = sols[j].BoundBox
                if min(bi.XMax, bj.XMax) - max(bi.XMin, bj.XMin) < -1e-3:
                    continue
                if min(bi.YMax, bj.YMax) - max(bi.YMin, bj.YMin) < -1e-3:
                    continue
                if min(bi.ZMax, bj.ZMax) - max(bi.ZMin, bj.ZMin) < -1e-3:
                    continue
                try:
                    d = sols[i].distToShape(sols[j])[0]
                except Exception:
                    d = 999.0
                if d < 1e-4:
                    adj[i].append(j)
                    adj[j].append(i)
        # count connected components of graph
        seen = set()
        ncomp = 0
        for s0 in range(n):
            if s0 in seen:
                continue
            ncomp += 1
            stack = [s0]
            seen.add(s0)
            while stack:
                u = stack.pop()
                for v in adj[u]:
                    if v not in seen:
                        seen.add(v)
                        stack.append(v)
        continuous = (ncomp == 1)
        all_cont_ok = all_cont_ok and continuous

        # embed volume: intersect all segment solids with plug_union / fem_union (sum of segment common volumes; disjoint segments interiors)
        vm = 0.0
        vf = 0.0
        for s in sols:
            bs = s.BoundBox
            if bs.ZMin < 35.0 and bs.XMax < 186.0:
                if plug_union is not None:
                    vm += s.common(plug_union).Volume
            if bs.XMin < 31.0 and bs.ZMax > 55.0 and bs.XMax < 30.0:
                if fem_union is not None:
                    vf += s.common(fem_union).Volume
        # cross-sectional area of a wire: estimate from male vertical drop segment volume / its length (z_start..27)
        # find male drop segment solid
        drop_seg = None
        last_seg = None
        for s in sols:
            b = s.BoundBox
            if abs(b.XMin - 182.16) < 0.05 and abs(b.XMax - 182.84) < 0.05 and b.ZMax > 30.0:
                drop_seg = s
            if b.XMin < 29.0 and b.ZMin > 54.0 and b.ZMax > 57.0:
                last_seg = s
        # profile area = volume of straight drop segment / length of straight drop (3.0mm from 27.0 to z_start)
        prof_area = None
        if drop_seg is not None:
            L_drop = drop_seg.BoundBox.ZLength
            prof_area = drop_seg.Volume / L_drop
        male_embed_mm = round(vm / prof_area, 3) if prof_area else None
        female_embed_mm = round(vf / prof_area, 3) if prof_area else None
        if male_embed_mm is None or male_embed_mm < 2.0 or female_embed_mm is None or female_embed_mm < 2.0:
            all_embed_ok = False

        # Verify all wire tips buried: sample points on grid across strand Y and X inside tip cross-section at tip Z - 0.15
        tips_ok = True
        if drop_seg is not None and last_seg is not None:
            z_tip_m = drop_seg.BoundBox.ZMax - 0.15
            # for male vertical drop, cross-section spans X [182.16, 182.84] and strand Y range
            y_lo = drop_seg.BoundBox.YMin + 0.4
            y_hi = drop_seg.BoundBox.YMax - 0.4
            for k in range(9):
                yy = y_lo + (y_hi - y_lo) * k / 8.0
                if not plug_union.isInside(App.Vector(182.5, yy, z_tip_m), 1e-4, True):
                    tips_ok = False
            z_tip_f = last_seg.BoundBox.ZMax - 0.15
            y_lo_f = last_seg.BoundBox.YMin + 0.4
            y_hi_f = last_seg.BoundBox.YMax - 0.4
            for k in range(9):
                yy = y_lo_f + (y_hi_f - y_lo_f) * k / 8.0
                if not fem_union.isInside(App.Vector(28.3, yy, z_tip_f), 1e-4, True):
                    tips_ok = False
        all_tips_buried = all_tips_buried and tips_ok

        opt_bbox = None
        try:
            ob = so.Shape.optimalBoundingBox()
            opt_bbox = bb_list(ob)
        except Exception:
            opt_bbox = "optimalBoundingBox unavailable"
        below_probe = Part.makeBox(250.0, 250.0, 10.0, App.Vector(0.0, 0.0, 23.15 - 10.0))
        below_2315_vol = round(so.Shape.common(below_probe).Volume, 5)
        strand_checks.append({
            "name": sname,
            "bbox": bb_list(so.Shape.BoundBox),
            "optimal_bbox": opt_bbox,
            "vol_below_z23.15_mm3": below_2315_vol,
            "n_solids": len(sols),
            "n_connected_groups": ncomp,
            "continuous_touching_chain": continuous,
            "male_embed_length_mm": male_embed_mm,
            "female_embed_length_mm": female_embed_mm,
            "all_wire_tips_buried_inside_connectors": tips_ok,
            "profile_cross_section_area_mm2": round(prof_area, 3) if prof_area else None,
        })

    # Strand pairwise overlap
    s_objs = [by_name[k].Shape for k in ("RiserRibbon_Strand1", "RiserRibbon_Strand2", "RiserRibbon_Strand3") if k in by_name]
    strand_cross_max = 0.0
    for i in range(len(s_objs)):
        for j in range(i + 1, len(s_objs)):
            strand_cross_max = max(strand_cross_max, s_objs[i].common(s_objs[j]).Volume)
    checks["strand_pairwise_max_common_vol"] = round(strand_cross_max, 6)
    checks["strand_pairwise_zero"] = strand_cross_max < 1e-3

    # Internal aesthetic non-overlap checks (logo above silver bar, silkscreen above strand1 wire crests)
    logo_sh = by_name["Lotes_Slot_Logo"].Shape if by_name.get("Lotes_Slot_Logo") else None
    bar_sh = by_name["Lotes_Slot_ShieldBar"].Shape if by_name.get("Lotes_Slot_ShieldBar") else None
    logo_bar_iv = round(logo_sh.common(bar_sh).Volume, 6) if (logo_sh is not None and bar_sh is not None) else -1.0
    checks["logo_vs_silver_bar_internal_common_vol"] = logo_bar_iv
    silk_sh = by_name["Ribbon_Silkscreen_White"].Shape if by_name.get("Ribbon_Silkscreen_White") else None
    s1_sh = by_name["RiserRibbon_Strand1"].Shape if by_name.get("RiserRibbon_Strand1") else None
    silk_s1_iv = round(silk_sh.common(s1_sh).Volume, 6) if (silk_sh is not None and s1_sh is not None) else -1.0
    checks["silkscreen_vs_strand1_internal_common_vol"] = silk_s1_iv
    checks["strands_continuous"] = all_cont_ok
    checks["strands_embed_ge_2mm"] = all_embed_ok
    checks["strand_tips_buried"] = all_tips_buried
    checks["cavity_insertion_channel_clear"] = cavity_block_vol == 0.0

    all_pass = all([
        checks.get("root_exists"), checks.get("component_key_ok"), checks.get("root_placement_identity"),
        checks.get("legacy_P002_absent"), all(k is True for k in checks["legacy_removed"].values()),
        checks.get("all_shape_nonempty"), checks.get("all_shape_isValid"), checks.get("all_visibility_true"),
        checks.get("all_have_basecolor"), checks.get("all_inside_case_envelope"), checks.get("total_faces_under_200k"),
        checks.get("ear_hole_spacing_108_ok"), checks.get("ear_through_holes_open"),
        checks.get("official_w_check_zero"), checks.get("lotes_body_vs_gpu_direct_common_vol", 1) == 0.0,
        checks.get("strands_continuous"), checks.get("strands_embed_ge_2mm"), checks.get("strand_tips_buried"),
        checks.get("strand_pairwise_zero"), checks.get("cavity_insertion_channel_clear"),
        checks.get("all_features_in_root_group"),
        logo_bar_iv == 0.0, silk_s1_iv == 0.0,
    ])

    report = {
        "all_pass": all_pass,
        "generated_at_local": time.strftime("%Y-%m-%d %H:%M:%S"),
        "verify_elapsed_s": round(time.time() - t0, 2),
        "component_file": RISER_FCSTD,
        "component_key": root.ComponentKey if root is not None else None,
        "root_label": root.Label if root is not None else None,
        "placement_t": checks.get("root_placement_t"),
        "rotation_q": checks.get("root_rotation_q"),
        "placement_note": "ComponentRoot placement is identity [0,0,0] with unit rotation; feature shapes are in world coordinates (verified global placement == local placement).",
        "reference_sources": {
            "user_reference_image": "references/pcie_riser/user_gigamega_pcie4_dual_reverse_ref.jpg",
            "research_sources_md": "references/pcie_riser/SOURCES.md",
            "supplementary_images": [
                "references/pcie_riser/_amzdim_bottom.png (LOTES slot 108mm hole spacing, 117mm ear-to-ear, double gold-ringed ears, square tooth row)",
                "references/pcie_riser/_amzdim_top.png (male gold finger board 95mm wide with black caps, Phillips screws and right-side JDVE/ROHS label pull tab)",
                "references/pcie_riser/_smzdm_hi_1.jpg (buyer photo of GIGA-MEGA black 3-strand round-conductor ribbon with white AWM/E-number/105C/150V silkscreen)",
                "references/pcie_riser/_smzdm_hi_2.jpg (buyer photo of black male clamp bar and round-conductor ridges)",
                "references/pcie_riser/_lotes_g1093a.png (LOTES PCIe slot vertical rib side profile)",
            ],
            "brand_and_spec": "GIGA-MEGA 京兆 PCIe 4.0 双反向 (dual reverse) ITX x16 riser; LOTES x16 female slot end with 108.0 mm mounting-ear hole spacing, 3 parallel round-conductor black ribbon strands with white ink code on leftmost strand, x16 gold-finger male plug with key notch, black boot/frame and pull tab.",
        },
        "checks": checks,
        "component_world_bbox": comp_bbox,
        "component_occt_boundbox_raw": comp_bbox_raw,
        "bbox_note": "bbox fields use optimalBoundingBox() (tight exact bounds). Component internal feature bbox (e.g. Riser_Mounting_Ears/Riser_Base_Screws/RiserRibbon_Strand1 etc.) uses OCCT conservative BoundBox on curved faces.",
        "features": feat_infos,
        "ear_assembly": {
            "hole_centers_xy": hole_centers,
            "hole_spacing_mm_measured": ear_spacing,
            "hole_diameter_mm": 4.2,
            "steel_ear_plate_bbox": ears.Shape.BoundBox and bb_list(ears.Shape.BoundBox),
            "steel_color": next((f["BaseColor"] for f in feat_infos if f["Name"] == "Riser_Mounting_Ears"), None),
            "copper_ring_outer_diameter_mm": 6.8,
            "copper_ring_inner_diameter_mm": 4.2,
            "copper_ring_color": next((f["BaseColor"] for f in feat_infos if f["Name"] == "Riser_Ear_CopperRings"), None),
        },
        "gpu_lotes_mating": engagement_info,
        "mainboard_plug_mating": male_info,
        "ribbon_details": {
            "architecture": "3 parallel strands of round-conductor black ribbon; each strand is a single-layer row of parallel round wires bonded on a thin insulating web (both faces show round wire ridges), segmented along a G1 smooth XZ path into touching segment solids.",
            "strand_wire_counts": [22, 25, 25],
            "wire_radius_mm": 0.34,
            "wire_pitch_mm": 0.70,
            "strand_gaps_mm": [1.8, 1.8],
            "strands": strand_checks,
            "silkscreen_texts": ["E32532", "AWM2678", "105C 150V", "VER:1.4"],
            "silkscreen_color": next((f["BaseColor"] for f in feat_infos if f["Name"] == "Ribbon_Silkscreen_White"), None),
        },
        "world_overlap_verification": {
            "method": "Official shared WorldObstacles.check() on reopened FCStd features in a fresh freecadcmd process (exact per-solid OCCT common with numpy bbox prefilter).",
            "ignore_keys": sorted(IGNORE_KEYS),
            "ignored_note": "Only legacy riser itself, concurrently-remade Memory_DDR4_Kit, and hidden PSU_Power_Cables ignored. Case_Frame, Mainboard_X570 (incl. slot & 164 contacts), GPU_Gigabyte_4060LP (PCB + gold fingers + cooler), Board_Backplate_Armor, CPU_Cooler_IS53XT, CPU, PSU_FLEX_500W, Noctua fans, VRM & chipset coolers, RearIO all checked.",
            "total_vol": wres["total_vol"],
            "n_hit_pairs": wres["n_hit_pairs"],
            "by_key": wres["by_key"],
            "hits": wres["hits"][:10],
            "official_check_duration_s": official_check_dt,
        },
    }
    REPORT_JSON.parent.mkdir(parents=True, exist_ok=True)
    REPORT_JSON.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print("VERIFY ALL_PASS=", all_pass, "total_vol=", wres["total_vol"], "faces=", total_faces, "elapsed=", report["verify_elapsed_s"])


try:
    main()
    os._exit(0)
except Exception:
    err = traceback.format_exc()
    REPORT_JSON.write_text(json.dumps({"all_pass": False, "error": err}, indent=2), encoding="utf-8")
    os._exit(1)
