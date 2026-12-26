# -*- coding: utf-8 -*-
"""Additional text and geometric logo helpers for the Colorful Mini W OC model.

Uses only fonts verified to produce valid BRep solids in FreeCAD (arialbd, segoeuib, impact).
bahnschrift.ttf is a variable font whose outlines produce invalid shapes in OCC - never use it here.
"""

from pathlib import Path
import FreeCAD as App
import Part
from FreeCAD import Vector as V

import common as C

FONT_LOGO = "C:/Windows/Fonts/segoeuib.ttf"
FONT_TEXT = "C:/Windows/Fonts/arialbd.ttf"
FONT_BOLD_ITAL = "C:/Windows/Fonts/arialbi.ttf"


def fit_text_local(txt, target_h=None, target_w=None, depth=0.2, font=FONT_TEXT, bold=True, stretch=False):
    """Text centered at local XY, local Z in [0, depth] (extruded along local +Z), scaled to target size."""
    font_path = font
    if font is None:
        font_path = FONT_TEXT if bold else "C:/Windows/Fonts/arial.ttf"
    s = C.text_local(txt, 10.0, depth, bold=bold, font=font_path, embed=0.0)
    bb = s.BoundBox
    if bb.XLength < 1e-6 or bb.YLength < 1e-6:
        return s
    sx = sy = 1.0
    if stretch and target_h is not None and target_w is not None:
        sx = float(target_w) / bb.XLength
        sy = float(target_h) / bb.YLength
    else:
        if target_h is not None:
            sy = float(target_h) / bb.YLength
        elif target_w is not None:
            sy = float(target_w) / bb.XLength
        sx = sy
    m = App.Matrix()
    m.A11 = sx
    m.A22 = sy
    m.A33 = 1.0
    # Bake scale on a shape whose placement is identity by applying rotation-free transform to geometry
    s = s.transformGeometry(m)
    # transformGeometry preserves original placement offset; compute bbox now and build fresh compound of moved copies via transformGeometry of pure translation
    bb2 = s.BoundBox
    mt = App.Matrix()
    mt.A14 = -bb2.Center.x
    mt.A24 = -bb2.Center.y
    mt.A34 = -bb2.ZMin
    s = s.transformGeometry(mt)
    return s


def fit_text_at(txt, target_h, depth, center, ux=(1, 0, 0), uy=(0, 1, 0), font=FONT_TEXT, embed=0.04, target_w=None, stretch=False):
    """Place text so it protrudes 'depth' outward along ux cross uy from 'center' and embeds 'embed' inward."""
    n = V(*ux).cross(V(*uy))
    n.normalize()
    total_d = float(depth) + float(embed)
    s = fit_text_local(txt, target_h=target_h, target_w=target_w, depth=total_d, font=font, stretch=stretch)
    c_vec = V(*center) - n * float(embed)
    return C.place_local(s, (c_vec.x, c_vec.y, c_vec.z), ux, uy)


def _prism_poly_mm(pts, depth, embed):
    # pts in local XY; extrude from -embed to depth using Part.Face
    wire = Part.makePolygon([V(x, y, -embed) for x, y in pts] + [V(pts[0][0], pts[0][1], -embed)])
    f = Part.Face(wire)
    return f.extrude(V(0, 0, depth + embed))


import json

_REF_DIR = Path(__file__).resolve().parents[2] / "references" / "gpu" / "colorful_rt5060ti_mini_w_oc_16gb"
_TRACE_GLYPH_CANDIDATES = [
    _REF_DIR / "measure" / "main_thread" / "front_logo_glyphs.json",
    _REF_DIR / "trace" / "front_logo_glyphs.json",
]
_TRACE_EMBLEM_CANDIDATES = [
    _REF_DIR / "measure" / "main_thread" / "igame_emblem_polys.json",
    _REF_DIR / "trace" / "igame_emblem_polys.json",
]

_GLYPH_CACHE = None
_EMBLEM_CACHE = None


def _load_glyph_table():
    global _GLYPH_CACHE
    if _GLYPH_CACHE is None:
        for p in _TRACE_GLYPH_CANDIDATES:
            if p.exists():
                _GLYPH_CACHE = json.loads(p.read_text(encoding="utf-8"))
                break
        else:
            _GLYPH_CACHE = {}
    return _GLYPH_CACHE


def _load_emblem_table():
    global _EMBLEM_CACHE
    if _EMBLEM_CACHE is None:
        for p in _TRACE_EMBLEM_CANDIDATES:
            if p.exists():
                _EMBLEM_CACHE = json.loads(p.read_text(encoding="utf-8"))
                break
        else:
            _EMBLEM_CACHE = {}
    return _EMBLEM_CACHE


def _poly_prism_z(pts_xy, z0, z1):
    wire = Part.makePolygon([V(x, y, z0) for x, y in pts_xy] + [V(pts_xy[0][0], pts_xy[0][1], z0)])
    f = Part.Face(wire)
    return f.extrude(V(0, 0, z1 - z0))


def glyphs_block_local(keys, cap_h=None, target_w=None, z0=0.0, z1=0.3, adv_compact=True):
    """Lays out traced glyph keys on local XY centered at ink bbox center, local Z in [z0, z1].

    Uses cap height scaling (cap_units=10 -> cap_h mm), advances from JSON table. If target_w given,
    applies uniform word-width scaling factor independently in X (analytic coordinates, no transformGeometry).
    """
    tab = _load_glyph_table()
    if not tab or "glyphs" not in tab:
        raise RuntimeError("Traced glyph table not available")
    glyphs = tab["glyphs"]
    cap_u = float(tab.get("cap_units", 10.0))
    scale = (float(cap_h) / cap_u) if cap_h is not None else 1.0
    x_cursor = 0.0
    raw_polys = []
    for k in keys:
        g = glyphs[k]
        adv = float(g["adv_compact" if adv_compact else "adv"])
        for poly in g["strokes"]:
            raw_polys.append([(x * scale + x_cursor, y * scale) for x, y in poly])
        x_cursor += adv * scale
    # Compute exact bbox of polygons to center and optionally scale width to target_w
    xs = [x for p in raw_polys for x, _ in p]
    ys = [y for p in raw_polys for _, y in p]
    xmin, xmax, ymin, ymax = min(xs), max(xs), min(ys), max(ys)
    cx = 0.5 * (xmin + xmax)
    cy = 0.5 * (ymin + ymax)
    sx = 1.0
    if target_w is not None and (xmax - xmin) > 1e-6:
        sx = float(target_w) / (xmax - xmin)
    sy = 1.0 if cap_h is not None else (float(target_w) / (xmax - xmin) if target_w is not None and (xmax - xmin) > 0 else 1.0)
    solids = []
    for p in raw_polys:
        pts = [((x - cx) * sx, (y - cy) * sy) for x, y in p]
        solids.append(_poly_prism_z(pts, float(z0), float(z1)))
    return C.compound(solids)


def front_logo_word_local(word, cap_h, depth, embed=0.0, centers_y=None, strip_center_local_y=0.0):
    """Builds front embossed Mini or iGame using measured per-glyph positions when centers_y given.

    Local layout for direct placement via C.place_local(s, origin, ux, uy):
      - if centers_y given: letters are placed along local X? Instead returns shape in local XY where
        local X = advance direction (along strip), local Y = cap direction. Letter i ink bbox center x is at
        (centers_y[i] - mean_origin_y) and local Y centered at strip_center_local_y.
      - local Z in [-embed, depth].
    """
    tab = _load_glyph_table()
    glyphs = tab["glyphs"]
    keys = tab["spaces"][word]
    scale = float(cap_h) / float(tab.get("cap_units", 10.0))
    solids = []
    if centers_y is not None:
        y0_ref = float(min(centers_y))
        # keep positions relative to first letter center so caller can place at (0,0) origin conveniently
        # caller passes origin at first letter center on surface; we compute offsets relative to first center below
        base_y = float(centers_y[0])
        for k, cy_abs in zip(keys, centers_y):
            g = glyphs[k]
            xs_g = [x for poly in g["strokes"] for x, _ in poly]
            x_center_u = 0.5 * (min(xs_g) + max(xs_g))
            dx = (float(cy_abs) - base_y) - (x_center_u * scale)
            dy = -5.0 * scale
            for poly in g["strokes"]:
                pts = [(x * scale + dx, y * scale + dy) for x, y in poly]
                solids.append(_poly_prism_z(pts, -float(embed), float(depth)))
        return C.compound(solids), base_y
    # fallback compact layout centered at (0,0)
    adv_key = "adv_compact"
    x_cursor = 0.0
    raw = []
    for k in keys:
        g = glyphs[k]
        for poly in g["strokes"]:
            raw.append([(x * scale + x_cursor, y * scale) for x, y in poly])
        x_cursor += float(g[adv_key]) * scale
    xs = [x for p in raw for x, _ in p]
    ys = [y for p in raw for _, y in p]
    cx, cy = 0.5 * (min(xs) + max(xs)), 0.5 * (min(ys) + max(ys))
    for p in raw:
        solids.append(_poly_prism_z([(x - cx, y - cy) for x, y in p], -float(embed), float(depth)))
    return C.compound(solids), 0.0


def igame_emblem_local(width_mm, depth=0.1, embed=0.0, include_inner_ring=True, include_outer_ring=False):
    """Traced iGame hub emblem (12 stroke polygons + 2 inner open decorative ring arcs).

    Overall stroke polygon width is normalized to width_mm. Local XY centered at polygon bbox center,
    local Z in [-embed, depth] (same convention as mini_logo_local).
    """
    tab = _load_emblem_table()
    if not tab or "polygons" not in tab:
        return C.igame_logo_local(width_mm, depth=depth)
    s = float(width_mm) / 20.0
    z0, z1 = -float(embed), float(depth)
    solids = []
    for poly in tab["polygons"]:
        pts = [(x * s, y * s) for x, y in poly]
        solids.append(_poly_prism_z(pts, z0, z1))
    if include_inner_ring or include_outer_ring:
        for r in tab.get("rings", []):
            span = float(r["end_deg"]) - float(r["start_deg"])
            if span >= 359.0 and not include_outer_ring:
                continue
            cx, cy = float(r["cx"]) * s, float(r["cy"]) * s
            ro, ri = float(r["r_out"]) * s, float(r["r_in"]) * s
            a1 = math.radians(float(r["start_deg"]))
            a2 = math.radians(float(r["end_deg"]))
            am = 0.5 * (a1 + a2)

            def pt(rad, ang):
                return V(cx + rad * math.cos(ang), cy + rad * math.sin(ang), z0)

            if span >= 359.0:
                co_cyl = Part.makeCylinder(ro, z1 - z0, V(cx, cy, z0))
                ci_cyl = Part.makeCylinder(ri, (z1 - z0) + 1.0, V(cx, cy, z0 - 0.5))
                solids.append(co_cyl.cut(ci_cyl))
                continue
            p_o1, p_om, p_o2 = pt(ro, a1), pt(ro, am), pt(ro, a2)
            p_i1, p_im, p_i2 = pt(ri, a1), pt(ri, am), pt(ri, a2)
            e1 = Part.Arc(p_o1, p_om, p_o2).toShape()
            e2 = Part.makeLine(p_o2, p_i2)
            e3 = Part.Arc(p_i2, p_im, p_i1).toShape()
            e4 = Part.makeLine(p_i1, p_o1)
            wire = Part.Wire([e1, e2, e3, e4])
            f = Part.Face(wire)
            solids.append(f.extrude(V(0, 0, z1 - z0)))
    return C.compound(solids)


import math


def mini_logo_local(cap_h, depth=0.3, embed=0.03):
    """Exact geometric MINI wordmark (M, I-bar, slanted N, I-bar) from traced glyph polygons.

    Local Z spans [-embed, depth], centered at local (0,0). Compact advance matching card logo.
    Falls back to clean parametric M-I-N-I if traced JSON missing.
    """
    tab = _load_glyph_table()
    if tab and "spaces" in tab:
        return glyphs_block_local(tab["spaces"]["Mini"], cap_h=cap_h, z0=-float(embed), z1=float(depth), adv_compact=True)
    h = float(cap_h)
    t = 0.22 * h
    wM, wI, wN = 1.05 * h, 0.22 * h, 1.0 * h
    gap = 0.32 * h
    total_w = wM + wI + wN + wI + 3 * gap
    M = [(0.0, 0.0), (t, 0.0), (t, 0.72 * h), (0.5 * wM, 0.42 * h), (wM - t, 0.72 * h), (wM - t, 0.0), (wM, 0.0), (wM, h), (0.0, h)]
    I1 = [(0.0, 0.0), (wI, 0.0), (wI, h), (0.0, h)]
    N = [(0.0, 0.0), (t, 0.0), (wN - t, 0.62 * h), (wN - t, 0.0), (wN, 0.0), (wN, h), (wN - t, h), (t, 0.38 * h), (t, h), (0.0, h)]
    I2 = [(0.0, 0.0), (wI, 0.0), (wI, h), (0.0, h)]
    x_cursor = -total_w * 0.5
    solids = []
    for pts, w in zip([M, I1, N, I2], [wM, wI, wN, wI]):
        shifted = [(x + x_cursor, y - h * 0.5) for x, y in pts]
        solids.append(_poly_prism_z(shifted, -float(embed), float(depth)))
        x_cursor += w + gap
    return C.compound(solids)


def mini_logo_at(cap_h, depth, center, ux=(1, 0, 0), uy=(0, 1, 0), embed=0.03, target_w=None):
    if target_w is not None and _load_glyph_table():
        tab = _load_glyph_table()
        s = glyphs_block_local(tab["spaces"]["Mini"], cap_h=cap_h, target_w=target_w, z0=-float(embed), z1=float(depth), adv_compact=True)
    else:
        s = mini_logo_local(cap_h, depth=depth, embed=embed)
    return C.place_local(s, center, ux, uy)
