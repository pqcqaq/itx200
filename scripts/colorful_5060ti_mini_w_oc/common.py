# -*- coding: utf-8 -*-
"""Shared geometry and FreeCAD helpers for the Colorful iGame RTX 5060 Ti Mini W OC 16GB model.

Coordinate convention (all units mm):
  X: card length, X = 0 at PCB main rectangular left edge (I/O side), +X toward tail.
  Y: card height, Y = 0 at PCIe gold-finger bottom tip, +Y upward.
  Z: card thickness, Z = 0 at outer back surface of metal backplate, +Z toward fan/front face.
     Front face of white cast metal cage reaches Z = 39.8 (nominal).
"""

import math
from pathlib import Path

import FreeCAD as App
import Part
from FreeCAD import Vector as V

FONT_DIR = Path("C:/Windows/Fonts")
FONT_REG = str(FONT_DIR / "arial.ttf")
FONT_BOLD = str(FONT_DIR / "arialbd.ttf")
FONT_ITALIC = str(FONT_DIR / "arialbi.ttf")
FONT_BOLD_ITALIC = str(FONT_DIR / "arialbd.ttf")

# Color palette (RGB 0..1) for Colorful Mini W OC white edition
COL = {
    "white_cage": (0.92, 0.92, 0.91),
    "white_fan": (0.95, 0.95, 0.94),
    "white_metal": (0.88, 0.89, 0.90),
    "silver": (0.76, 0.78, 0.80),
    "chrome": (0.84, 0.86, 0.88),
    "nickel": (0.78, 0.80, 0.83),
    "aluminium": (0.80, 0.82, 0.85),
    "fin_silver": (0.84, 0.86, 0.88),
    "copper": (0.76, 0.48, 0.30),
    "copper_bright": (0.86, 0.78, 0.66),
    "pcb": (0.085, 0.11, 0.115),        # matte dark solder mask PCB (teardown dark charcoal-black)
    "pcb_trace": (0.15, 0.19, 0.20),
    "gold": (0.86, 0.68, 0.28),
    "gold_pad": (0.90, 0.74, 0.34),
    "substrate": (0.20, 0.30, 0.33),    # GB206 teal/blue-green package substrate (measured RGB 52,77,84)
    "die": (0.76, 0.79, 0.80),          # bare silicon mirror die (measured RGB ~193,200,202)
    "chip_black": (0.19, 0.20, 0.22),   # memory / MOSFET epoxy charcoal (distinct from PCB)
    "ic_black": (0.14, 0.15, 0.17),
    "inductor": (0.45, 0.49, 0.51),     # grey molded power inductor body (measured RGB ~98,108,110)
    "inductor_text": (0.30, 0.32, 0.34),
    "mlcc_tan": (0.72, 0.62, 0.46),
    "mlcc_silver": (0.58, 0.60, 0.62),
    "solder": (0.82, 0.84, 0.86),
    "cap_polymer": (0.23, 0.25, 0.26),
    "cap_yellow": (0.72, 0.58, 0.30),
    "thermal_pad": (0.60, 0.66, 0.71),  # grey-blue silicone thermal pads
    "thermal_pad_dark": (0.52, 0.58, 0.64),
    "conn_plastic": (0.14, 0.15, 0.16),
    "conn_8pin": (0.36, 0.39, 0.43),    # grey-blue 8pin housing observed on PCB
    "dp_tongue": (0.12, 0.12, 0.14),
    "hdmi_tongue": (0.16, 0.16, 0.18),
    "silk_white": (0.88, 0.89, 0.90),
    "ink_grey": (0.52, 0.54, 0.56),
    "badge_grey": (0.45, 0.47, 0.50),
    "brass": (0.76, 0.58, 0.26),
    "argb_cyan": (0.25, 0.95, 0.72),
    "argb_green": (0.45, 0.95, 0.20),
    "sticker_white": (0.95, 0.95, 0.95),
}

_FONT_CACHE = {}


def _rot(axis, deg):
    return App.Rotation(axis, deg)


def place_local(shape, origin=(0, 0, 0), ux=(1, 0, 0), uy=(0, 1, 0)):
    """Return a copy of shape placed so local X->ux, local Y->uy, local Z->ux cross uy, at origin."""
    ux_v = V(*ux) if not isinstance(ux, V) else ux
    uy_v = V(*uy) if not isinstance(uy, V) else uy
    ux_v.normalize()
    uy_v.normalize()
    s = shape.copy()
    s.Placement = App.Placement(V(*origin), App.Rotation(ux_v, uy_v, ux_v.cross(uy_v), "ZXY")).multiply(s.Placement)
    return s


def _rounded_rect_wire_local(w, h, r):
    """Closed rounded rectangle wire centered at (0,0) in XY plane."""
    r = max(0.0, min(float(r), min(w, h) * 0.4999))
    hw, hh = w * 0.5, h * 0.5
    if r < 1e-4:
        pts = [V(-hw, -hh, 0), V(hw, -hh, 0), V(hw, hh, 0), V(-hw, hh, 0)]
        return Part.makePolygon(pts + [pts[0]])
    edges = []
    # corners in CCW order
    corners = [
        (hw - r, hh - r, 0.0, 90.0),
        (-hw + r, hh - r, 90.0, 180.0),
        (-hw + r, -hh + r, 180.0, 270.0),
        (hw - r, -hh + r, 270.0, 360.0),
    ]
    # Build CCW starting at bottom edge left point
    p0 = V(-hw + r, -hh, 0)
    p1 = V(hw - r, -hh, 0)
    edges.append(Part.LineSegment(p0, p1).toShape())
    c_br = V(hw - r, -hh + r, 0)
    a0, a1 = -90.0, 0.0
    amid = math.radians((a0 + a1) * 0.5)
    pmid = c_br + V(r * math.cos(amid), r * math.sin(amid), 0)
    pend = V(hw, -hh + r, 0)
    edges.append(Part.Arc(p1, pmid, pend).toShape())
    edges.append(Part.LineSegment(pend, V(hw, hh - r, 0)).toShape())
    c_tr = V(hw - r, hh - r, 0)
    pmid = c_tr + V(r * math.cos(math.radians(45)), r * math.sin(math.radians(45)), 0)
    pend2 = V(hw - r, hh, 0)
    edges.append(Part.Arc(V(hw, hh - r, 0), pmid, pend2).toShape())
    edges.append(Part.LineSegment(pend2, V(-hw + r, hh, 0)).toShape())
    c_tl = V(-hw + r, hh - r, 0)
    pmid = c_tl + V(r * math.cos(math.radians(135)), r * math.sin(math.radians(135)), 0)
    pend3 = V(-hw, hh - r, 0)
    edges.append(Part.Arc(V(-hw + r, hh, 0), pmid, pend3).toShape())
    edges.append(Part.LineSegment(pend3, V(-hw, -hh + r, 0)).toShape())
    c_bl = V(-hw + r, -hh + r, 0)
    pmid = c_bl + V(r * math.cos(math.radians(225)), r * math.sin(math.radians(225)), 0)
    edges.append(Part.Arc(V(-hw, -hh + r, 0), pmid, p0).toShape())
    return Part.Wire(edges)


def rounded_prism_local(w, h, length, r):
    """Rounded rectangle in local XY centered at (0,0), extruded along +Z from 0..length (identity placement)."""
    wire = _rounded_rect_wire_local(w, h, r)
    face = Part.Face(wire)
    return face.extrude(V(0, 0, length))


def _axis_rot(axis):
    if axis == "Z":
        return App.Rotation()
    if axis == "Y":
        return _rot(V(1, 0, 0), -90)  # local X->X, local Y->-Z, local Z->Y
    if axis == "X":
        return _rot(V(1, 1, 1), 120)  # local X->Y, local Y->Z, local Z->X
    raise ValueError("axis must be X, Y or Z")


def rbox(cx, cy, cz, dx, dy, dz, r, axis="Z"):
    """Rounded box centered at (cx,cy,cz) with full XYZ extents dx,dy,dz.

    axis specifies which axis the rounded profile is extruded along:
      axis='Z': profile dims (dx, dy), extrude dz along Z
      axis='Y': profile dims (dx, dz), extrude dy along Y
      axis='X': profile dims (dy, dz), extrude dx along X
    """
    rot = _axis_rot(axis)
    if axis == "Z":
        w, h, length = dx, dy, dz
    elif axis == "Y":
        w, h, length = dx, dz, dy
    else:
        w, h, length = dy, dz, dx
    s = rounded_prism_local(w, h, length, r)
    base = V(cx, cy, cz) + rot.multVec(V(0, 0, -length * 0.5))
    s.Placement = App.Placement(base, rot)
    return s


def rbox_min(x, y, z, dx, dy, dz, r, axis="Z"):
    return rbox(x + dx * 0.5, y + dy * 0.5, z + dz * 0.5, dx, dy, dz, r, axis)


def box_c(cx, cy, cz, dx, dy, dz, rot=None):
    s = Part.makeBox(dx, dy, dz, V(-dx * 0.5, -dy * 0.5, -dz * 0.5))
    s.Placement = App.Placement(V(cx, cy, cz), rot if rot is not None else App.Rotation())
    return s


def box_min(x, y, z, dx, dy, dz):
    return Part.makeBox(dx, dy, dz, V(x, y, z))


def cyl_z(cx, cy, z0, r, h):
    return Part.makeCylinder(r, h, V(cx, cy, z0), V(0, 0, 1))


def cyl_dir(base_pt, direction, r, length):
    d = V(*direction) if not isinstance(direction, V) else direction
    d.normalize()
    return Part.makeCylinder(r, length, V(*base_pt) if not isinstance(base_pt, V) else base_pt, d)


def annulus_z(cx, cy, z0, r_out, r_in, h):
    out = Part.makeCylinder(r_out, h, V(cx, cy, z0))
    inn = Part.makeCylinder(r_in, h + 0.4, V(cx, cy, z0 - 0.2))
    return out.cut(inn)


def annulus_dir(base_pt, direction, r_out, r_in, length):
    d = V(*direction) if not isinstance(direction, V) else direction
    d.normalize()
    b = V(*base_pt) if not isinstance(base_pt, V) else base_pt
    out = Part.makeCylinder(r_out, length, b, d)
    inn = Part.makeCylinder(r_in, length + 0.4, b - d * 0.2, d)
    return out.cut(inn)


def rounded_ring_min(x, y, z, w, h, thick, wall, r_out, axis="Z"):
    """Rounded rectangular ring with bbox min corner (x,y,z).

    Profile plane dimensions (w, h), thickness along axis:
      axis='Z': bbox size (w, h, thick), profile (w, h)
      axis='Y': bbox size (w, thick, h), profile (w along X, h along Z)
      axis='X': bbox size (thick, w, h), profile (w along Y, h along Z)
    """
    rot = _axis_rot(axis)
    outer = rounded_prism_local(w, h, thick, r_out)
    inner0 = rounded_prism_local(w - 2 * wall, h - 2 * wall, thick + 2.0, max(0.1, r_out - wall))
    inner0.Placement = App.Placement(V(0, 0, -1.0), App.Rotation())
    ring = outer.cut(inner0)
    if axis == "Z":
        center = V(x + w * 0.5, y + h * 0.5, z + thick * 0.5)
    elif axis == "Y":
        center = V(x + w * 0.5, y + thick * 0.5, z + h * 0.5)
    else:
        center = V(x + thick * 0.5, y + w * 0.5, z + h * 0.5)
    ring.Placement = App.Placement(center, rot).multiply(ring.Placement)
    return ring


def poly_prism(pts_xy, z0, h):
    pts = [V(float(x), float(y), float(z0)) for x, y in pts_xy]
    wire = Part.makePolygon(pts + [pts[0]])
    return Part.Face(wire).extrude(V(0, 0, h))


def poly_prism_plane(pts_2d, origin, ux, uy, depth):
    """Polygon defined in 2D local coords extruded along local Z (ux cross uy) by depth, placed at origin."""
    s = poly_prism(pts_2d, 0.0, depth)
    return place_local(s, origin, ux, uy)


def rounded_path_wire(points, bend_radius=8.0):
    """Create a smooth open wire from 3D waypoints with circular fillets at corners."""
    pts = [V(*p) for p in points]
    # remove near-duplicate points
    clean = [pts[0]]
    for p in pts[1:]:
        if (p - clean[-1]).Length > 1e-3:
            clean.append(p)
    pts = clean
    if len(pts) < 2:
        raise ValueError("need at least 2 distinct points")
    if len(pts) == 2:
        return Part.Wire([Part.makeLine(pts[0], pts[1])])
    edges = []
    cur = pts[0]
    for i in range(1, len(pts) - 1):
        a = pts[i - 1]
        b = pts[i]
        c = pts[i + 1]
        v1 = a - b
        v2 = c - b
        l1 = v1.Length
        l2 = v2.Length
        if l1 < 1e-4 or l2 < 1e-4:
            continue
        u1 = v1 * (1.0 / l1)
        u2 = v2 * (1.0 / l2)
        dot = max(-0.999999, min(0.999999, u1.dot(u2)))
        ang = math.acos(dot)  # angle between incoming reversed and outgoing
        if ang > math.radians(179.0) or ang < math.radians(1.0):
            continue
        # tangent distance from corner
        half = ang * 0.5
        t = bend_radius / math.tan(half)
        t_max = min(l1, l2) * 0.46
        r_eff = bend_radius
        if t > t_max:
            t = t_max
            r_eff = t * math.tan(half)
        p_in = b + u1 * t
        p_out = b + u2 * t
        if (p_in - cur).Length > 1e-3:
            edges.append(Part.makeLine(cur, p_in))
        # arc mid point on angle bisector
        bis = (u1 + u2)
        bis.normalize()
        # center lies along bisector from corner at distance r_eff / sin(half)
        d_center = r_eff / math.sin(half)
        center = b + bis * d_center
        mid_dir = (b - center)
        mid_dir.normalize()
        p_mid = center + mid_dir * r_eff
        try:
            arc = Part.Arc(p_in, p_mid, p_out).toShape()
            edges.append(arc)
            cur = p_out
        except Exception:
            edges.append(Part.makeLine(p_in, p_out))
            cur = p_out
    if (pts[-1] - cur).Length > 1e-3:
        edges.append(Part.makeLine(cur, pts[-1]))
    return Part.Wire(edges)


def pipe_from_points(points, diameter=6.0, bend_radius=8.0):
    """Sweep a circular profile of diameter along a filleted polyline path; returns solid."""
    wire = rounded_path_wire(points, bend_radius)
    start = V(*points[0])
    tan = V(*points[1]) - start
    tan.normalize()
    prof = Part.Wire([Part.makeCircle(diameter * 0.5, start, tan)])
    ps = wire.makePipeShell([prof], True, False)
    return ps


def text_local(txt, size, depth, bold=True, italic=False, font=None, embed=0.0):
    """Text centered at local (0,0) in XY, extruded along +Z from -embed to depth.

    Returns a compound of glyph solids (holes preserved via Bullseye face maker).
    """
    if font is None:
        if bold and italic:
            font = FONT_ITALIC if Path(FONT_BOLD_ITALIC).exists() else FONT_BOLD
        elif bold:
            font = FONT_BOLD
        elif italic:
            font = FONT_ITALIC
        else:
            font = FONT_REG
    key = (txt, round(float(size), 3), round(float(depth), 3), font, round(float(embed), 3))
    if key in _FONT_CACHE:
        return _FONT_CACHE[key].copy()
    chars = Part.makeWireString(str(txt), font, float(size), 0.0)
    glyphs = []
    for w in chars:
        if not w:
            continue
        try:
            f = Part.makeFace(w, "Part::FaceMakerBullseye")
            if f.Area < 1e-4:
                continue
            g = f.extrude(V(0, 0, depth + embed))
            if embed:
                g.translate(V(0, 0, -embed))
            glyphs.append(g)
        except Exception:
            continue
    if not glyphs:
        comp = Part.Compound([])
        _FONT_CACHE[key] = comp
        return comp
    comp = Part.makeCompound(glyphs)
    bb = comp.BoundBox
    comp.translate(V(-bb.Center.x, -bb.Center.y, 0))
    _FONT_CACHE[key] = comp
    return comp.copy()


def text_at(txt, size, depth, center, ux=(1, 0, 0), uy=(0, 1, 0), bold=True, italic=False, font=None, embed=0.04):
    comp = text_local(txt, size, depth, bold=bold, italic=italic, font=font, embed=embed)
    return place_local(comp, center, ux, uy)


def screw_local(head_r=1.8, head_h=1.0, washer_r=0.0, washer_h=0.4, shank_r=0.9, shank_l=3.0, cross=True):
    """Screw in local frame: head top at Z = 0 (flat top), head extends to -head_h, shank goes further -Z."""
    parts = []
    if washer_r > 0:
        parts.append(Part.makeCylinder(washer_r, washer_h, V(0, 0, -head_h - washer_h)))
    head = Part.makeCylinder(head_r, head_h, V(0, 0, -head_h))
    if cross:
        s1 = Part.makeBox(head_r * 1.5, head_r * 0.28, head_h * 0.55, V(-head_r * 0.75, -head_r * 0.14, -head_h * 0.55))
        s2 = Part.makeBox(head_r * 0.28, head_r * 1.5, head_h * 0.55, V(-head_r * 0.14, -head_r * 0.75, -head_h * 0.55))
        head = head.cut(s1).cut(s2)
    parts.append(head)
    if shank_l > 0:
        parts.append(Part.makeCylinder(shank_r, shank_l, V(0, 0, -head_h - washer_h - shank_l)))
    return parts[0].fuse(parts[1:]).removeSplitter() if len(parts) > 1 else parts[0]


def screw_at(pos, normal=(0, 0, 1), head_r=1.8, head_h=1.0, washer_r=0.0, washer_h=0.4, shank_r=0.9, shank_l=3.0, cross=True):
    """Place screw so its flat head top sits at pos and outward direction is normal."""
    s = screw_local(head_r, head_h, washer_r, washer_h, shank_r, shank_l, cross)
    n = V(*normal) if not isinstance(normal, V) else normal
    n.normalize()
    ref = V(1, 0, 0) if abs(n.x) < 0.9 else V(0, 1, 0)
    ux = ref - n * ref.dot(n)
    ux.normalize()
    uy = n.cross(ux)
    return place_local(s, pos, ux, uy)


def compound(shapes):
    flat = []
    for s in shapes:
        if s is None:
            continue
        if isinstance(s, (list, tuple)):
            flat.extend(s)
        else:
            flat.append(s)
    return Part.makeCompound(flat)


def add_feature(doc, group, name, label, shape, color, spec="", lines=False, transparency=0, visibility=True):
    """Add a Part::Feature with color and metadata, replacing an existing object of same Name."""
    old = doc.getObject(name)
    if old is not None:
        doc.removeObject(old.Name)
    if isinstance(shape, (list, tuple)):
        shape = compound(shape)
    obj = doc.addObject("Part::Feature", name)
    obj.Label = label
    obj.Shape = shape
    if obj.ViewObject is not None:
        obj.ViewObject.ShapeColor = tuple(float(c) for c in color)
        obj.ViewObject.LineColor = tuple(max(0.0, c * 0.35) for c in color)
        obj.ViewObject.DisplayMode = "Flat Lines" if lines else "Shaded"
        obj.ViewObject.LineWidth = 1.0
        obj.ViewObject.Transparency = int(transparency)
        obj.ViewObject.Visibility = bool(visibility)
    if spec:
        if not hasattr(obj, "Specification"):
            obj.addProperty("App::PropertyString", "Specification", "Reference")
        obj.Specification = str(spec)
    if group is not None:
        group.addObject(obj)
    return obj


def make_group(doc, name, label, parent=None, props=None):
    old = doc.getObject(name)
    if old is not None:
        for ch in list(old.Group) if hasattr(old, "Group") else []:
            doc.removeObject(ch.Name)
        doc.removeObject(old.Name)
    g = doc.addObject("App::DocumentObjectGroup", name)
    g.Label = label
    if parent is not None:
        parent.addObject(g)
    if props:
        for k, v in props.items():
            if not hasattr(g, k):
                g.addProperty("App::PropertyString", k, "Reference")
            setattr(g, k, str(v))
    return g


def igame_logo_local(size, depth=0.15):
    """Approximate geometric iGame angular emblem in local XY, centered at origin.

    Built from crisp polygonal outline strokes (triangular mountain + diagonal bars) and ring accent.
    """
    s = float(size)
    # Base unit = s (overall width)
    # Outer angular chevron/diamond outline formed by 4 polygons
    u = s / 20.0
    polys = [
        # left outer slant bar
        [(-9.5*u, -3.0*u), (-4.0*u, 6.5*u), (-1.8*u, 6.5*u), (-7.3*u, -3.0*u)],
        # inner left small facet
        [(-6.2*u, -4.6*u), (-2.8*u, 1.2*u), (-0.9*u, 0.0*u), (-4.3*u, -6.2*u)],
        # right upper bar
        [(1.0*u, 6.5*u), (9.5*u, 6.5*u), (7.4*u, 4.0*u), (3.4*u, 4.0*u)],
        # right lower chevron
        [(2.6*u, 2.6*u), (7.4*u, 2.6*u), (4.2*u, -2.8*u), (0.6*u, -2.8*u), (2.0*u, -0.4*u)],
        # bottom accent bar
        [(-6.8*u, -7.6*u), (4.4*u, -7.6*u), (5.6*u, -6.0*u), (-5.6*u, -6.0*u)],
    ]
    shapes = [poly_prism(p, 0.0, depth) for p in polys]
    return compound(shapes)


def fan_blade_local(r_root, r_tip, chord_root, chord_tip, sweep_span_deg=38.0, thickness=1.2, z_center=0.0, pitch_root_deg=20.0, pitch_tip_deg=32.0, n_sec=5, camber=0.6):
    """Canonical 3D swept & twisted fan blade in local coords, root on +X axis.

    Blade root section center is at polar angle 0 (on +X axis), tip section swept by
    -sweep_span_deg (clockwise in XY when viewed from +Z). Section chord lies mostly in
    tangential direction and is pitched by angle around radial direction.
    """
    wires = []
    for i in range(n_sec):
        t = i / float(n_sec - 1)
        # smooth non-linear radial stations
        tt = t
        r = r_root + (r_tip - r_root) * tt
        chord = chord_root + (chord_tip - chord_root) * tt
        theta = -math.radians(sweep_span_deg) * (tt ** 1.25)
        pitch = math.radians(pitch_root_deg + (pitch_tip_deg - pitch_root_deg) * tt)
        er = V(math.cos(theta), math.sin(theta), 0)
        et = V(-math.sin(theta), math.cos(theta), 0)
        ez = V(0, 0, 1)
        ec = et * math.cos(pitch) + ez * math.sin(pitch)   # chord direction
        en = ez * math.cos(pitch) - et * math.sin(pitch)   # thickness normal
        cen = er * r + ez * z_center
        # 6-point cambered airfoil-ish outline in (s along chord, n along thickness)
        s_vals = [-0.5, -0.28, 0.0, 0.28, 0.5]
        top_pts = []
        bot_pts = []
        for sv in s_vals:
            u_coord = sv * chord
            cam = camber * (1.0 - 4.0 * sv * sv) * (1.0 if chord > 0 else -1.0)
            # taper thickness slightly toward trailing edge
            t_loc = thickness * (1.0 - 0.35 * abs(sv) * 2.0 * 0.5)
            p_top = cen + ec * u_coord + en * (cam * 0.4 + t_loc * 0.5)
            p_bot = cen + ec * u_coord + en * (cam * 0.4 - t_loc * 0.5)
            top_pts.append(p_top)
            bot_pts.append(p_bot)
        # build closed wire with BSpline top, line at trailing edge, BSpline bottom reversed, line at leading edge
        e1 = Part.BSplineCurve()
        e1.interpolate(top_pts)
        e2 = Part.makeLine(top_pts[-1], bot_pts[-1])
        e3 = Part.BSplineCurve()
        e3.interpolate(list(reversed(bot_pts)))
        e4 = Part.makeLine(bot_pts[0], top_pts[0])
        w = Part.Wire([e1.toShape(), e2, e3.toShape(), e4])
        wires.append(w)
    try:
        blade = Part.makeLoft(wires, True, False)
        if not blade.isValid() or blade.Volume <= 0:
            blade = Part.makeLoft(wires, True, True)
    except Exception:
        blade = Part.makeLoft(wires, True, True)
    return blade


def fan_rotor_blades_compound(center, z_center, n_blades=7, r_root=12.5, r_tip=41.0, chord_root=12.0, chord_tip=18.0, sweep_span_deg=42.0, thickness=1.25, phase_deg=0.0, pitch_root_deg=18.0, pitch_tip_deg=30.0, camber=0.8):
    b0 = fan_blade_local(r_root, r_tip, chord_root, chord_tip, sweep_span_deg, thickness, z_center, pitch_root_deg, pitch_tip_deg, camber=camber)
    blades = []
    cx, cy = center[0], center[1]
    for k in range(n_blades):
        b = b0.copy()
        b.rotate(V(0, 0, 0), V(0, 0, 1), phase_deg + k * 360.0 / n_blades)
        b.translate(V(cx, cy, 0))
        blades.append(b)
    return compound(blades)
