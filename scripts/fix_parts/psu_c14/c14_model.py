import sys
sys.dont_write_bytecode = True
import math

import FreeCAD as App
import Part


PARAMS = {
    "source_sheet": "IS/IEC 60320-1:2001 STANDARD SHEET C14 (page 58, PDF page 64), Fig. 9H GO gauge (page 89, PDF page 95)",
    "pin_width_v": 4.0,
    "pin_thickness_u": 2.0,
    "pin_thickness_tol": "+/-0.05",
    "pin_width_tol": "+/-0.1",
    "ln_pitch_u": 14.0,
    "ln_pitch_tol": "+/-0.2",
    "earth_offset_v": 4.0,
    "earth_offset_tol": "+0.2/0",
    "cavity_width_u": 24.0,
    "cavity_width_tol": "+0.5/0",
    "cavity_height_v": 16.0,
    "cavity_height_tol": "+0.5/0",
    "cavity_depth_from_front": 17.0,
    "cavity_depth_tol": "-1/0",
    "ln_pin_length_from_floor": 12.0,
    "ln_pin_length_tol": "+1/-0.5",
    "earth_pin_length_from_floor": 15.0,
    "earth_pin_length_tol": "+0.5/0",
    "top_chamfer_angle_deg": 45.0,
    "top_chamfer_leg": 5.0,
    "cavity_bottom_fillet_r": 2.0,
    "cavity_chamfer_fillet_r": 1.0,
    "shroud_wall_thickness": 2.0,
    "tip_chamfer_axial": 0.5,
    "tip_chamfer_flat_thickness": 1.0,
    "funnel_radial": 0.5,
    "funnel_axial": 0.7,
    "y_front": 200.5,
    "body_back_y": 178.5,
    "mount_hole_clearance": 0.25,
    "bezel_outer_x": [167.4, 192.6],
    "bezel_outer_z": [58.70, 89.20],
    "bezel_y": [200.10, 200.50],
    "bezel_fillet_r": 2.0,
    "bezel_inner_wall_offset_t": 1.4,
    "rotation_y_deg": -90.0,
    "ln_midpoint_world_x": 182.0,
    "cavity_u_mid_world_z": 73.95,
}


def _v2_sub(a, b):
    return (a[0] - b[0], a[1] - b[1])


def _v2_add(a, b):
    return (a[0] + b[0], a[1] + b[1])


def _v2_mul(a, s):
    return (a[0] * s, a[1] * s)


def _v2_norm(a):
    l = math.hypot(a[0], a[1])
    return (a[0] / l, a[1] / l)


def _p3(u, v_off, y):
    return App.Vector(u, y, v_off)


def rounded_poly_wire_uv(pts, radii, y):
    n = len(pts)
    tangents = []
    centers = []
    for i in range(n):
        vp = pts[(i - 1) % n]
        v = pts[i]
        vn = pts[(i + 1) % n]
        e_in = _v2_norm(_v2_sub(v, vp))
        e_out = _v2_norm(_v2_sub(vn, v))
        cross = e_in[0] * e_out[1] - e_in[1] * e_out[0]
        dot = e_in[0] * e_out[0] + e_in[1] * e_out[1]
        beta = math.atan2(abs(cross), dot)
        r = radii[i]
        if r <= 1e-9:
            tangents.append((v, v))
            centers.append(v)
            continue
        l_tan = r * math.tan(beta / 2.0)
        pa = _v2_sub(v, _v2_mul(e_in, l_tan))
        pb = _v2_add(v, _v2_mul(e_out, l_tan))
        bis = _v2_norm((e_out[0] - e_in[0], e_out[1] - e_in[1]))
        dist_c = r / math.cos(beta / 2.0)
        c = _v2_add(v, _v2_mul(bis, dist_c))
        tangents.append((pa, pb))
        centers.append(c)
    edges = []
    for i in range(n):
        pa, pb = tangents[i]
        r = radii[i]
        if r > 1e-9:
            c = centers[i]
            mid_chord = ((pa[0] + pb[0]) * 0.5, (pa[1] + pb[1]) * 0.5)
            d = _v2_norm(_v2_sub(mid_chord, c))
            pm = _v2_add(c, _v2_mul(d, r))
            edges.append(Part.Arc(_p3(pa[0], pa[1], y), _p3(pm[0], pm[1], y), _p3(pb[0], pb[1], y)).toShape())
        next_pa = tangents[(i + 1) % n][0]
        if math.hypot(next_pa[0] - pb[0], next_pa[1] - pb[1]) > 1e-7:
            edges.append(Part.makeLine(_p3(pb[0], pb[1], y), _p3(next_pa[0], next_pa[1], y)))
    return Part.Wire(edges)


def inner_cavity_base_points():
    # u along L-N line (L at -7, N at +7), v_off perpendicular toward earth pin (earth at +4).
    # Bottom flat v_off = -6.0 (L/N center 6 mm above bottom flat), top flat v_off = +10.0 (total height 16 mm).
    # 45 deg top chamfers on earth side from (u=-12, v=5) to (u=-7, v=10) and (7,10) to (12,5).
    return [
        (-12.0, -6.0),
        (-12.0, 5.0),
        (-7.0, 10.0),
        (7.0, 10.0),
        (12.0, 5.0),
        (12.0, -6.0),
    ]


def offset_hex_points(d):
    c = 17.0 + d * math.sqrt(2.0)
    vb = -6.0 - d
    vt = 10.0 + d
    ul = -12.0 - d
    ur = 12.0 + d
    return [
        (ul, vb),
        (ul, c + ul),
        (vt - c, vt),
        (c - vt, vt),
        (ur, c - ur),
        (ur, vb),
    ]


def profile_wire(d, y, ox=0.0, oz=0.0):
    base_pts = inner_cavity_base_points() if abs(d) < 1e-12 else offset_hex_points(d)
    pts = [(u + ox, v + oz) for u, v in base_pts]
    rb = 2.0 + d
    rc = 1.0 + d
    radii = [rb, rc, rc, rc, rc, rb]
    return rounded_poly_wire_uv(pts, radii, y)


def prism_from_wire(wire, dy):
    f = Part.Face(wire)
    return f.extrude(App.Vector(0.0, dy, 0.0))


def rounded_rect_wire_xz(x0, z0, x1, z1, r, y):
    pts = [(x0, z0), (x1, z0), (x1, z1), (x0, z1)]
    return rounded_poly_wire_uv(pts, [r, r, r, r], y)


def rect_pin_wire_u_v(center_u, center_v, size_u, size_v, y):
    hu = size_u * 0.5
    hv = size_v * 0.5
    pts = [
        (center_u - hu, center_v - hv),
        (center_u + hu, center_v - hv),
        (center_u + hu, center_v + hv),
        (center_u - hu, center_v + hv),
    ]
    return Part.makePolygon([_p3(u, v, y) for u, v in (pts + [pts[0]])])


def make_blade_canonical(center_u, center_v, y_floor, length, tip_chamfer, tip_flat_u, pin_w_v, ox=0.0, oz=0.0):
    cu = center_u + ox
    cv = center_v + oz
    y_tip = y_floor + length
    y_ch = y_tip - tip_chamfer
    w0 = rect_pin_wire_u_v(cu, cv, 2.0, pin_w_v, y_floor)
    w1 = rect_pin_wire_u_v(cu, cv, 2.0, pin_w_v, y_ch)
    body_prism = prism_from_wire(w0, y_ch - y_floor)
    wt = rect_pin_wire_u_v(cu, cv, tip_flat_u, pin_w_v - 2.0 * tip_chamfer, y_tip)
    loft = Part.makeLoft([w1, wt], True, True)
    s = body_prism.fuse(loft).removeSplitter()
    return s


def transform_canonical_to_world(shape, p):
    s = shape.copy()
    s.rotate(App.Vector(0, 0, 0), App.Vector(0, 1, 0), p["rotation_y_deg"])
    s.translate(App.Vector(p["ln_midpoint_world_x"], 0.0, p["cavity_u_mid_world_z"]))
    return s


def build_c14(p=None):
    p = dict(PARAMS, **(p or {}))
    y_front = p["y_front"]
    y_floor = y_front - p["cavity_depth_from_floor"] if "cavity_depth_from_floor" in p else y_front - p["cavity_depth_from_front"]
    y_back = p["body_back_y"]
    tw = p["shroud_wall_thickness"]

    outer_wire = profile_wire(tw, y_back)
    outer_prism = prism_from_wire(outer_wire, y_front - y_back)
    body_can = outer_prism

    cav_wire = profile_wire(0.0, y_floor)
    cav_prism = prism_from_wire(cav_wire, y_front + 2.0 - y_floor)
    body_can = body_can.cut(cav_prism)

    y_fun0 = y_front - p["funnel_axial"]
    fw0 = profile_wire(0.0, y_fun0)
    fw1 = profile_wire(p["funnel_radial"], y_front)
    funnel_loft = Part.makeLoft([fw0, fw1], True, True)
    body_can = body_can.cut(funnel_loft)

    body_world = transform_canonical_to_world(body_can, p)

    bezel_wire = rounded_rect_wire_xz(
        p["bezel_outer_x"][0], p["bezel_outer_z"][0],
        p["bezel_outer_x"][1], p["bezel_outer_z"][1],
        p["bezel_fillet_r"], p["bezel_y"][0],
    )
    bezel_solid = prism_from_wire(bezel_wire, p["bezel_y"][1] - p["bezel_y"][0])

    bezel_inner_can = prism_from_wire(profile_wire(p["bezel_inner_wall_offset_t"], p["bezel_y"][0] - 0.5), (p["bezel_y"][1] - p["bezel_y"][0]) + 1.0)
    bezel_inner_world = transform_canonical_to_world(bezel_inner_can, p)
    bezel_ring = bezel_solid.cut(bezel_inner_world)

    body_full = body_world.fuse(bezel_ring).removeSplitter()

    # Cut front funnel again after bezel fuse to guarantee clean mouth opening all the way through bezel Y range.
    funnel_world = transform_canonical_to_world(funnel_loft, p)
    funnel_top_prism = prism_from_wire(profile_wire(p["funnel_radial"], y_front), 1.0)
    funnel_top_world = transform_canonical_to_world(funnel_top_prism, p)
    body_full = body_full.cut(funnel_world.fuse(funnel_top_world)).removeSplitter()

    cut_t = tw + p["mount_hole_clearance"]
    cut_can = prism_from_wire(profile_wire(cut_t, 193.0), 196.0 - 193.0)
    mount_cut_world = transform_canonical_to_world(cut_can, p)

    ln_pitch = p["ln_pitch_u"]
    eo = p["earth_offset_v"]
    pin_w = p["pin_width_v"]
    ln_len = p["ln_pin_length_from_floor"]
    e_len = p["earth_pin_length_from_floor"]
    tc = p["tip_chamfer_axial"]
    tf = p["tip_chamfer_flat_thickness"]

    blade_l_can = make_blade_canonical(-ln_pitch * 0.5, 0.0, y_floor, ln_len, tc, tf, pin_w)
    blade_n_can = make_blade_canonical(ln_pitch * 0.5, 0.0, y_floor, ln_len, tc, tf, pin_w)
    blade_e_can = make_blade_canonical(0.0, eo, y_floor, e_len, tc, tf, pin_w)

    blades_world = [
        transform_canonical_to_world(blade_l_can, p),
        transform_canonical_to_world(blade_n_can, p),
        transform_canonical_to_world(blade_e_can, p),
    ]
    blades_comp = Part.makeCompound(blades_world)

    # World pin centerlines (u -> Z, v_off -> -X after -90 deg rotation about Y)
    x_ln = p["ln_midpoint_world_x"]
    z_c = p["cavity_u_mid_world_z"]
    pin_centers_world = {
        "L": [x_ln, y_floor + ln_len * 0.5, z_c - ln_pitch * 0.5],
        "N": [x_ln, y_floor + ln_len * 0.5, z_c + ln_pitch * 0.5],
        "E": [x_ln - eo, y_floor + e_len * 0.5, z_c],
    }
    pin_tips_y = {"L": y_floor + ln_len, "N": y_floor + ln_len, "E": y_floor + e_len}

    return {
        "body": body_full,
        "blades": blades_world,
        "blades_compound": blades_comp,
        "mount_cut": mount_cut_world,
        "pin_centers_world": pin_centers_world,
        "pin_tips_y": pin_tips_y,
        "y_floor": y_floor,
        "y_front": y_front,
        "params_used": p,
    }


UPRIGHT_PARAMS = {
    "x_c": 180.0,
    "z_c": 73.95,
    "y_lip": 195.10,
    "y_back": 174.0,
    "cavity_depth_from_front": 17.0,
    "shroud_wall_thickness": 2.0,
    "ln_pitch_u": 14.0,
    "earth_offset_v": 4.0,
    "pin_width_v": 4.0,
    "pin_thickness_u": 2.0,
    "ln_pin_length_from_floor": 12.0,
    "earth_pin_length_from_floor": 15.0,
    "tip_chamfer_axial": 0.5,
    "tip_chamfer_flat_thickness": 1.0,
    "funnel_radial": 0.5,
    "funnel_axial": 0.7,
    "mount_hole_clearance": 0.25,
}


def build_c14_upright(p_override=None):
    p = dict(UPRIGHT_PARAMS, **(p_override or {}))
    x_c = p["x_c"]
    z_c = p["z_c"]
    y_lip = p["y_lip"]
    y_floor = y_lip - p["cavity_depth_from_front"]
    y_back = p["y_back"]
    tw = p["shroud_wall_thickness"]

    # Canonical local axes here: u -> world +X, v_off -> world +Z (v_off = v_from_center + 2.0),
    # w -> world +Y. Pure translation only, no rotation.
    # Cavity bottom flat v_off=-6 -> Z = z_c - 8; top flat v_off=+10 -> Z = z_c + 8.
    # L/N at v_off=0 -> Z = z_c - 2; E at v_off=+4 -> Z = z_c + 2.
    tz = z_c - 2.0

    def _assert_id(s, tag):
        assert s.Placement.Base.Length < 1e-8 and abs(s.Placement.Rotation.Angle) < 1e-8, (tag, str(s.Placement))

    outer_prism = prism_from_wire(profile_wire(tw, y_back, x_c, tz), y_lip - y_back)
    cav_prism = prism_from_wire(profile_wire(0.0, y_floor, x_c, tz), y_lip + 2.0 - y_floor)
    body_can = outer_prism.cut(cav_prism)

    y_fun0 = y_lip - p["funnel_axial"]
    fw0 = profile_wire(0.0, y_fun0, x_c, tz)
    fw1 = profile_wire(p["funnel_radial"], y_lip, x_c, tz)
    funnel_loft = Part.makeLoft([fw0, fw1], True, True)
    funnel_top_prism = prism_from_wire(profile_wire(p["funnel_radial"], y_lip, x_c, tz), 1.0)
    body_world = body_can.cut(funnel_loft.fuse(funnel_top_prism)).removeSplitter()
    _assert_id(body_world, "body")

    mount_cut = prism_from_wire(profile_wire(tw + p["mount_hole_clearance"], y_back - 0.5, x_c, tz), (y_lip + 0.9) - (y_back - 0.5))
    _assert_id(mount_cut, "mount_cut")

    ln_pitch = p["ln_pitch_u"]
    eo = p["earth_offset_v"]
    pw_v = p["pin_width_v"]
    tc = p["tip_chamfer_axial"]
    tf = p["tip_chamfer_flat_thickness"]
    ln_len = p["ln_pin_length_from_floor"]
    e_len = p["earth_pin_length_from_floor"]

    blade_n_can = make_blade_canonical(-ln_pitch * 0.5, 0.0, y_floor, ln_len, tc, tf, pw_v, x_c, tz)
    blade_l_can = make_blade_canonical(ln_pitch * 0.5, 0.0, y_floor, ln_len, tc, tf, pw_v, x_c, tz)
    blade_e_can = make_blade_canonical(0.0, eo, y_floor, e_len, tc, tf, pw_v, x_c, tz)

    blades = {}
    for role, bc in (("N", blade_n_can), ("L", blade_l_can), ("E", blade_e_can)):
        _assert_id(bc, role)
        blades[role] = bc

    blades_list = [blades["N"], blades["L"], blades["E"]]
    blades_comp = Part.makeCompound(blades_list)

    return {
        "body": body_world,
        "blades_dict": blades,
        "blades": blades_list,
        "blades_compound": blades_comp,
        "mount_cut": mount_cut,
        "y_floor": y_floor,
        "y_lip": y_lip,
        "params_used": p,
    }
