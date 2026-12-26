"""Headless FreeCAD geometric verification for AM4 Ryzen 7 5800X package parameters.
Run only with freecadcmd.exe. Pure in-memory Part shapes (no .FCStd writes, no FreeCADGui).
Writes geometry_verification.json and exits via os._exit(0) or os._exit(1).
"""
import os
import json
import math
import traceback

OUT_JSON = os.path.join(os.path.dirname(os.path.abspath(__file__)), "geometry_verification.json")


def rounded_prism(w, h, z0, z1, r, cx=0.0, cy=0.0):
    import Part
    from FreeCAD import Vector as V
    x0 = cx - w / 2
    y0 = cy - h / 2
    r = min(r, w / 2 - 1e-6, h / 2 - 1e-6)
    s = Part.makeBox(w - 2 * r, h, z1 - z0, V(x0 + r, y0, z0)).fuse(
        Part.makeBox(w, h - 2 * r, z1 - z0, V(x0, y0 + r, z0)))
    for px, py in ((x0 + r, y0 + r), (x0 + w - r, y0 + r), (x0 + r, y0 + h - r), (x0 + w - r, y0 + h - r)):
        s = s.fuse(Part.makeCylinder(r, z1 - z0, V(px, py, z0)))
    return s.removeSplitter()


def main():
    import FreeCAD as App
    import Part
    from FreeCAD import Vector as V

    results = {"tool": "freecadcmd headless", "checks": {}, "numbers": {}, "ok": True}

    def check(name, cond, detail):
        results["checks"][name] = {"pass": bool(cond), "detail": detail}
        if not cond:
            results["ok"] = False

    # Package parameters (mm)
    sub_w = 40.0                 # Foxconn AM4 drawing: 19.00 + 1.00 = 20.00 half-width -> 40.00 x 40.00 mm
    sub_t = 1.2                  # photo-measured ~1.15-1.25 mm substrate thickness -> model 1.2 mm
    ihs_w = 37.8                 # photo-measured IHS outer straight-side span 37.76-37.86 mm -> model 37.8 mm
    ihs_r = 4.1                  # photo-measured IHS corner radius ~4.0-4.2 mm -> model R4.1 mm
    ihs_h_above_pcb = 2.93       # photo-measured IHS height above substrate top ~2.93 mm
    pin_len = 1.95               # photo-measured PGA pin protrusion ~1.8-2.1 mm -> model 1.95 mm nominal mid

    # Z=0 is substrate bottom (pin-side face / seating plane); IHS is above at +Z, pins below at -Z.
    substrate = rounded_prism(sub_w, sub_w, 0.0, sub_t, 0.2)
    ihs = rounded_prism(ihs_w, ihs_w, sub_t, sub_t + ihs_h_above_pcb, ihs_r)

    check("shapes_valid", substrate.isValid() and ihs.isValid() and substrate.Volume > 0 and ihs.Volume > 0,
          {"substrate_vol_mm3": round(substrate.Volume, 2), "ihs_vol_mm3": round(ihs.Volume, 2)})

    # Substrate corners: all 4 near-corner points must be INSIDE substrate (proves no 2-3 mm 45-deg corner chamfer)
    corner_pts = {"TR(+19.85,+19.85)": (19.85, 19.85), "TL(-19.85,+19.85)": (-19.85, 19.85),
                  "BL(-19.85,-19.85)": (-19.85, -19.85), "BR(+19.85,-19.85)": (19.85, -19.85)}
    corner_inside = {k: substrate.isInside(V(x, y, sub_t / 2), 1e-6, True) for k, (x, y) in corner_pts.items()}
    results["numbers"]["substrate_near_corner_points_inside"] = corner_inside
    check("all_4_substrate_corners_square_90deg_no_big_chamfer", all(corner_inside.values()), corner_inside)

    # Height stack
    bb_sub = substrate.BoundBox
    bb_ihs = ihs.BoundBox
    h_bare = bb_ihs.ZMax - bb_sub.ZMin
    h_total_with_pins = h_bare + pin_len
    margin_xy = (sub_w - ihs_w) / 2
    results["numbers"]["height_stack_mm"] = {
        "substrate_thickness": round(bb_sub.ZLength, 4),
        "ihs_height_above_substrate_top": round(bb_ihs.ZLength, 4),
        "bare_package_height_substrate_bottom_to_ihs_top": round(h_bare, 4),
        "pin_protrusion_below_substrate_bottom": pin_len,
        "total_height_including_pins": round(h_total_with_pins, 4),
        "ihs_footprint_mm": round(ihs_w, 3),
        "green_margin_per_side_marginal_min": round(margin_xy, 3),
    }
    check("bare_package_height_in_4p0_to_4p3_range", 4.0 <= h_bare <= 4.3, results["numbers"]["height_stack_mm"])
    check("total_height_with_pins_in_5p9_to_6p3_range", 5.9 <= h_total_with_pins <= 6.3, results["numbers"]["height_stack_mm"])
    check("ihs_inside_substrate_with_margin", margin_xy >= 1.0 and ihs.common(substrate).Volume < 1e-6 and substrate.distToShape(ihs)[0] < 1e-6,
          {"margin_mm": margin_xy, "overlap_vol": ihs.common(substrate).Volume, "contact_dist": substrate.distToShape(ihs)[0]})

    # Pin pitch and outer margin from Foxconn drawing: pitch 1.00 mm, outer pad centers at +-19.00 mm, span 38.00 mm
    grid_vals = [round(-19.0 + i * 1.0, 6) for i in range(39)]  # 39 positions -> 39x39=1521 grid minus keying = 1331 pins
    pitch_mm = (grid_vals[-1] - grid_vals[0]) / (len(grid_vals) - 1)
    outer_margin = sub_w / 2 - abs(grid_vals[0])
    results["numbers"]["pin_grid_mm"] = {
        "grid_positions_per_axis": len(grid_vals),
        "pitch_mm": pitch_mm,
        "pin_field_span_mm": grid_vals[-1] - grid_vals[0],
        "outer_pin_center_margin_to_substrate_edge_mm": outer_margin,
        "nominal_pin_count_total": 1331,
    }
    check("pin_pitch_1mm_and_38mm_span_and_1mm_edge_margin",
          abs(pitch_mm - 1.0) < 1e-9 and abs((grid_vals[-1] - grid_vals[0]) - 38.0) < 1e-9 and abs(outer_margin - 1.0) < 1e-9,
          results["numbers"]["pin_grid_mm"])

    # Back pin-1 gold triangle: right isosceles triangle, legs 2.0 mm, right-angle vertex inset 0.5 mm from both edges.
    # Back view (flipped around vertical axis from upright front): pin-1 corner at bottom-right (+X, -Y).
    legs = 2.0
    inset = 0.5
    xr = sub_w / 2 - inset   # 19.5
    yb = -sub_w / 2 + inset  # -19.5
    tri_pts = [(xr, yb), (xr - legs, yb), (xr, yb + legs)]
    z_tri = 0.0
    tri_wire = Part.makePolygon([V(x, y, z_tri) for x, y in tri_pts] + [V(tri_pts[0][0], tri_pts[0][1], z_tri)])
    tri_solid = Part.Face(tri_wire).extrude(V(0, 0, 0.02))
    outside_vol = tri_solid.cut(substrate).Volume
    tri_area = Part.Face(tri_wire).Area
    hyp = math.hypot(legs, legs)
    tri_info = {
        "legs_mm": legs,
        "hypotenuse_mm": round(hyp, 4),
        "area_mm2": round(tri_area, 4),
        "right_angle_vertex_xy_mm": [xr, yb],
        "margin_to_right_edge_mm": round(sub_w / 2 - xr, 3),
        "margin_to_bottom_edge_mm": round(yb - (-sub_w / 2), 3),
        "volume_outside_substrate_mm3": round(outside_vol, 8),
    }
    results["numbers"]["back_pin1_gold_triangle"] = tri_info
    check("gold_triangle_right_iso_2mm_inside_substrate_with_0p5mm_margins",
          abs(tri_area - 2.0) < 1e-6 and abs(hyp - 2.0 * math.sqrt(2)) < 1e-6 and outside_vol < 1e-8
          and abs(tri_info["margin_to_right_edge_mm"] - 0.5) < 1e-6 and abs(tri_info["margin_to_bottom_edge_mm"] - 0.5) < 1e-6,
          tri_info)

    # Foxconn socket seating plane cross-check: seating plane 2.90 +- 0.20 mm above motherboard PCB top (after soldering)
    # Motherboard PCB top at z_mb = -2.90; substrate bottom at Z=0 sits on seating plane.
    z_mb_top = -2.90
    pin_tip_z = -pin_len
    clearance_above_mb_pcb = pin_tip_z - z_mb_top  # pins end inside socket, above motherboard PCB
    ihs_top_above_mb_pcb = bb_ihs.ZMax - z_mb_top
    ihs_top_range = [round(2.70 + 4.10, 3), round(3.10 + 4.20, 3)]
    mb_info = {
        "foxconn_socket_seating_plane_above_mb_pcb_mm": [2.90 - 0.20, 2.90 + 0.20],
        "pin_tip_z_mm": pin_tip_z,
        "pin_tip_height_above_motherboard_pcb_mm": round(clearance_above_mb_pcb, 4),
        "ihs_top_height_above_motherboard_pcb_nominal_mm": round(ihs_top_above_mb_pcb, 3),
        "ihs_top_height_above_motherboard_pcb_estimated_range_mm": ihs_top_range,
    }
    results["numbers"]["socket_seating_cross_check_mm"] = mb_info
    check("pins_stay_above_motherboard_pcb_in_socket", clearance_above_mb_pcb > 0.5, mb_info)

    # Exposed SMD count check (documented parameter used for modeling)
    results["numbers"]["exposed_smd_caps"] = {
        "front_outside_ihs_count": 0,
        "back_count": 0,
        "note": "SMD capacitors are under IHS around CCD/IOD dies (delidded view only), not exposed on exterior substrate or back",
        "under_ihs_cap_footprint_incl_solder_ends_mm": [1.9, 1.0],
        "under_ihs_cap_estimated_package": "mainly 0603 (1.6x0.8 mm body) with some smaller 0402 (1.0x0.5 mm), pitch ~2.7 mm",
    }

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
