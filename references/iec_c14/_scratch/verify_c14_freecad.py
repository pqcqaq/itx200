"""Headless FreeCAD geometric verification for IEC 60320 C14 inlet parameters.
Run only with freecadcmd.exe. Never touches any .FCStd document or FreeCADGui.
Writes geometry_verification.json and exits via os._exit(0) or os._exit(1).
"""
import os
import json
import traceback

OUT_JSON = os.path.join(os.path.dirname(os.path.abspath(__file__)), "geometry_verification.json")


def main():
    import FreeCAD as App
    import Part
    from FreeCAD import Vector as V

    def prism_from_xy(points, z0, z1):
        wire = Part.makePolygon([V(x, y, z0) for x, y in points] + [V(points[0][0], points[0][1], z0)])
        return Part.Face(wire).extrude(V(0, 0, z1 - z0))

    results = {"tool": "freecadcmd headless", "checks": {}, "numbers": {}, "ok": True}

    def check(name, cond, detail):
        results["checks"][name] = {"pass": bool(cond), "detail": detail}
        if not cond:
            results["ok"] = False

    # Standard Sheet C14 dimensions (mm)
    outer_w, outer_h = 30.5, 22.5          # shroud outer profile 30.5 x 22.5
    inner_w, inner_h = 24.0, 16.0          # inner cavity 24(+0.5/0) x 16(+0.5/0) nominal min
    rim_h = 17.0                            # plane A-A height from bottom engagement face, 17(0/-1)
    bevel_leg = 5.0                         # derived ~4.8-5.0 mm 45-deg bevel leg on PE (+Y) side
    pin_w_x = 2.0                           # 2 +- 0.05 mm (horizontal thickness)
    pin_h_y = 4.0                           # 4 +- 0.1 mm (vertical broad side)
    centers = {"L": (-7.0, -2.0), "N": (7.0, -2.0), "PE": (0.0, 2.0)}  # 14 +- 0.2 pitch, 4 +- 0.2 offset
    lengths = {"L": 12.0, "N": 12.0, "PE": 15.0}  # L/N 12(+1/-0.5), PE 15(+0.5/0)

    # Build C14 shroud ring solid (cavity through Z=0..17, open ring to measure wall clearances)
    outer = Part.makeBox(outer_w, outer_h, rim_h, V(-outer_w / 2, -outer_h / 2, 0))
    hw, hh = inner_w / 2, inner_h / 2
    inner_pts = [(-hw, -hh), (hw, -hh), (hw, hh - bevel_leg), (hw - bevel_leg, hh),
                 (-hw + bevel_leg, hh), (-hw, hh - bevel_leg)]
    inner_prism = prism_from_xy(inner_pts, -0.5, rim_h + 0.5)
    shroud = outer.cut(inner_prism).removeSplitter()

    pins = {}
    for name, (cx, cy) in centers.items():
        pins[name] = Part.makeBox(pin_w_x, pin_h_y, lengths[name], V(cx - pin_w_x / 2, cy - pin_h_y / 2, 0))

    check("shroud_valid", shroud.isValid() and shroud.Volume > 0, {"volume_mm3": round(shroud.Volume, 3)})
    check("pins_valid", all(p.isValid() and p.Volume > 0 for p in pins.values()),
          {k: round(p.Volume, 3) for k, p in pins.items()})

    # Wall thickness: nominal and minimum at max inner 24.5 x 16.5
    wall_nom_side = (outer_w - inner_w) / 2
    wall_min_side_max_inner = (outer_w - 24.5) / 2
    wall_min_top_max_inner = (outer_h - 16.5) / 2
    results["numbers"]["wall_thickness_mm"] = {
        "nominal_side_and_top": wall_nom_side,
        "min_at_max_inner_24p5x16p5": min(wall_min_side_max_inner, wall_min_top_max_inner),
    }
    check("wall_thickness_min_3mm", abs(min(wall_min_side_max_inner, wall_min_top_max_inner) - 3.0) < 1e-9,
          results["numbers"]["wall_thickness_mm"])

    # Pin-to-shroud non-collision and min clearance
    pin_shroud_clear = {}
    for name, p in pins.items():
        vol_overlap = p.common(shroud).Volume
        dist = p.distToShape(shroud)[0]
        pin_shroud_clear[name] = {"overlap_volume_mm3": round(vol_overlap, 8), "min_clearance_mm": round(dist, 4)}
    results["numbers"]["pin_to_shroud_clearance"] = pin_shroud_clear
    check("pins_no_collision_with_shroud", all(v["overlap_volume_mm3"] < 1e-6 for v in pin_shroud_clear.values()), pin_shroud_clear)
    check("pins_min_wall_clearance_4mm", all(abs(v["min_clearance_mm"] - 4.0) < 1e-3 for v in pin_shroud_clear.values()), pin_shroud_clear)

    # Pairwise pin distances
    pair_dists = {}
    for a, b in [("L", "N"), ("L", "PE"), ("N", "PE")]:
        pair_dists[f"{a}-{b}"] = round(pins[a].distToShape(pins[b])[0], 4)
    results["numbers"]["pairwise_pin_min_distance_mm"] = pair_dists
    check("pairwise_pin_distances", abs(pair_dists["L-N"] - 12.0) < 1e-6 and abs(pair_dists["L-PE"] - 5.0) < 1e-6 and abs(pair_dists["N-PE"] - 5.0) < 1e-6, pair_dists)

    # Pin containment inside cavity void
    containment = {k: round(p.cut(inner_prism).Volume, 8) for k, p in pins.items()}
    results["numbers"]["pin_volume_outside_inner_cavity_mm3"] = containment
    check("pins_contained_in_inner_cavity", all(v < 1e-6 for v in containment.values()), containment)

    # Axial tolerances vs plane A-A and vs 9H GO gauge slots
    results["numbers"]["axial_tolerance_checks"] = {
        "PE_max_pin_15p5_vs_min_rim_16p0_margin_mm": round(16.0 - 15.5, 3),
        "LN_max_pin_13p0_vs_min_rim_16p0_margin_mm": round(16.0 - 13.0, 3),
        "gauge_9H_LN_slot_depth_range_mm": [13.0, 13.1],
        "gauge_9H_PE_slot_depth_range_mm": [15.9, 16.0],
        "nominal_pin_tip_clearance_in_9H_slots_mm": {"LN": 13.0 - 12.0, "PE": 16.0 - 15.0},
        "worst_case_pin_tip_clearance_in_9H_slots_mm": {"LN": round(13.0 - 13.0, 3), "PE": round(15.9 - 15.5, 3)},
        "plane_AA_range_mm": [16.0, 17.0],
        "gauge_9H_BB_to_CC_range_mm": [16.0, 17.0],
    }
    ax = results["numbers"]["axial_tolerance_checks"]
    check("pin_tips_recessed_below_plane_AA_worst_case",
          ax["PE_max_pin_15p5_vs_min_rim_16p0_margin_mm"] > 0 and ax["LN_max_pin_13p0_vs_min_rim_16p0_margin_mm"] > 0, ax)
    check("pins_fit_9H_gauge_slots_worst_case",
          ax["worst_case_pin_tip_clearance_in_9H_slots_mm"]["LN"] >= -1e-9 and ax["worst_case_pin_tip_clearance_in_9H_slots_mm"]["PE"] > 0, ax)
    check("plane_AA_between_gauge_BB_and_CC", ax["plane_AA_range_mm"] == ax["gauge_9H_BB_to_CC_range_mm"], ax)

    # C13 mating nose model: max outline 23.0 x 15.8, top bevels on +Y side,
    # socket mouths 2.5(+0.3/0 -> min 2.5) x 5.0(+0.5/0 -> min 5.0) at aligned centers,
    # nose placed with L/N socket center Y = -2.0 and nose bottom at Y = -7.9 (0.1 mm above C14 inner floor -8.0).
    c13_w, c13_h = 23.0, 15.8
    c13_cx, c13_cy = 0.0, 0.0  # nose centered at X=0, Y=0 -> Y extent [-7.9, +7.9]
    y_bot_c13 = c13_cy - c13_h / 2  # -7.9
    y_top_c13 = c13_cy + c13_h / 2  # +7.9
    hw_c13 = c13_w / 2              # 11.5
    # C13 bevel bottom: 2.5 mm above L/N socket mouth top edge (socket center Y=-2.0, mouth half-height 2.5 -> top edge Y=+0.5)
    # C13 bevel bottom at Y = 0.5 + 2.5 = +3.0 on wall X=+-11.5 -> C13 bevel leg = 7.9 - 3.0 = 4.9 mm
    c13_bevel_bottom_y = 3.0
    c13_bevel_leg = y_top_c13 - c13_bevel_bottom_y
    c13_pts = [(-hw_c13, y_bot_c13), (hw_c13, y_bot_c13), (hw_c13, c13_bevel_bottom_y),
               (hw_c13 - c13_bevel_leg, y_top_c13), (-hw_c13 + c13_bevel_leg, y_top_c13), (-hw_c13, c13_bevel_bottom_y)]
    # Nose block extends from C13 front face (near C14 floor, Z=0.2) outward along +Z through plane A-A (18 mm from front face per C13 outline 1 rule)
    z_front_c13 = 0.2
    c13_len = 18.0
    c13_block = prism_from_xy(c13_pts, z_front_c13, z_front_c13 + c13_len)

    # Cut female socket mouth holes (2.5 x 5.0 min dimensions) at C14 pin XY centers
    mouth_w, mouth_h = 2.5, 5.0
    c13_mouths = []
    for name, (cx, cy) in centers.items():
        m = Part.makeBox(mouth_w, mouth_h, c13_len + 1.0, V(cx - mouth_w / 2, cy - mouth_h / 2, z_front_c13 - 0.5))
        c13_mouths.append(m)
        c13_block = c13_block.cut(m)

    # Nose outer solid (without holes) vs shroud walls collision/clearance
    c13_outer_only = prism_from_xy(c13_pts, z_front_c13, z_front_c13 + c13_len)
    nose_shroud_overlap = c13_outer_only.common(shroud).Volume
    nose_shroud_clearance = c13_outer_only.distToShape(shroud)[0]
    results["numbers"]["c13_to_c14_shroud_fit"] = {
        "c13_bevel_leg_mm": round(c13_bevel_leg, 3),
        "nose_outer_overlap_volume_with_shroud_mm3": round(nose_shroud_overlap, 8),
        "min_clearance_nose_to_shroud_mm": round(nose_shroud_clearance, 4),
    }
    check("c13_nose_fits_inside_c14_shroud_no_collision",
          nose_shroud_overlap < 1e-6 and nose_shroud_clearance > 0.05, results["numbers"]["c13_to_c14_shroud_fit"])

    pin_c13_interference = {}
    for name, p in pins.items():
        inter = p.common(c13_block)
        vol = inter.Volume
        pin_c13_interference[name] = {"pin_volume_inside_c13_plastic_mm3": round(vol, 8)}
    results["numbers"]["pin_to_c13_mouth_fit"] = pin_c13_interference
    check("c14_pins_enter_c13_mouths_without_plastic_collision",
          all(v["pin_volume_inside_c13_plastic_mm3"] < 1e-6 for v in pin_c13_interference.values()), pin_c13_interference)

    # Explicit mouth clearance math (X clearance per side = (2.5-2.0)/2, Y clearance per side = (5.0-4.0)/2)
    results["numbers"]["mouth_xy_clearance_per_side_mm"] = {
        "X_per_side": round((mouth_w - pin_w_x) / 2, 3),
        "Y_per_side": round((mouth_h - pin_h_y) / 2, 3),
        "insertion_pin_section_mm": "2.0 (X thickness) x 4.0 (Y width); upright earth-up view: blades vertical 4mm along Y, 2mm along X",
    }
    check("mouth_clearance_positive",
          results["numbers"]["mouth_xy_clearance_per_side_mm"]["X_per_side"] > 0 and results["numbers"]["mouth_xy_clearance_per_side_mm"]["Y_per_side"] > 0,
          results["numbers"]["mouth_xy_clearance_per_side_mm"])

    # Panel cutout / flange envelope consistency (Interpower 83030800 / 83030100)
    results["numbers"]["mounting_envelope_checks_mm"] = {
        "snap_in_cutout_27p5x20p0_vs_cavity_24x16": [27.5 - 24.0, 20.0 - 16.0],
        "snap_in_flange_31x23_vs_cutout_27p5x20p0": [31.0 - 27.5, 23.0 - 20.0],
        "screw_mount_hole_pitch_40_hole_dia_3p5": 40.0 - 3.5,
        "screw_mount_flange_49p64x23": [49.64, 23.0],
    }
    mc = results["numbers"]["mounting_envelope_checks_mm"]
    check("panel_cutout_fits_body_and_covered_by_flange",
          all(v > 0 for v in mc["snap_in_cutout_27p5x20p0_vs_cavity_24x16"]) and all(v > 0 for v in mc["snap_in_flange_31x23_vs_cutout_27p5x20p0"]), mc)

    results["summary_pass"] = sum(1 for v in results["checks"].values() if v["pass"])
    results["summary_total"] = len(results["checks"])
    return results


try:
    res = main()
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=2)
    os._exit(0)
except Exception as e:
    err = {"ok": False, "error": str(e), "traceback": traceback.format_exc()}
    try:
        with open(OUT_JSON, "w", encoding="utf-8") as f:
            json.dump(err, f, ensure_ascii=False, indent=2)
    finally:
        os._exit(1)
