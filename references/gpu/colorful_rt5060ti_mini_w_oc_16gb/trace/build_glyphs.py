import sys
import json
import math
import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

BASE = "references/gpu/colorful_rt5060ti_mini_w_oc_16gb"
OUT = f"{BASE}/trace"

CAP = 10.0
# Vertical 30-grid rhythm: bar = 8/30*10 = 8/3, gap = 3/30*10 = 1.0
T = 8.0 / 3.0            # 2.666667 bar thickness
Y_TOP_BOT = 10.0 - T     # 7.333333 underside of top band
Y_MID_TOP = 10.0 - T - 1.0  # 6.333333 top of mid band / inner elements
Y_MID_BOT = Y_MID_TOP - T   # 3.666667 bottom of mid band
Y_BOT_TOP = T               # 2.666667 top of bottom band
S = 10.0 / 3.0           # 3.333333 vertical stroke width (10 grid units)


def r3(v):
    return round(float(v), 3)


def ccw(poly):
    area = 0.0
    n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        area += x1 * y2 - x2 * y1
    return [[r3(x), r3(y)] for x, y in (poly if area > 0 else poly[::-1])]


def rect(x0, y0, x1, y1):
    return ccw([(x0, y0), (x1, y0), (x1, y1), (x0, y1)])


def arch_poly(w, y_top, y_inner, s=S):
    # simple 8-vertex concave arch '∩' open at bottom (legs reach y=0)
    return ccw([
        (0, 0), (s, 0), (s, y_inner), (w - s, y_inner),
        (w - s, 0), (w, 0), (w, y_top), (0, y_top),
    ])


def make_arch_center_glyph(w):
    outer = arch_poly(w, 10.0, Y_TOP_BOT, S)
    x0 = w / 2.0 - S / 2.0
    x1 = w / 2.0 + S / 2.0
    stem = rect(x0, 0.0, x1, Y_MID_TOP)
    return [outer, stem]


# --- G (single 12-vertex simple polygon, no holes) ---
W_G = 14.0
g_poly = ccw([
    (0.0, 10.0),
    (W_G, 10.0),
    (W_G, Y_TOP_BOT),
    (S, Y_TOP_BOT),
    (S, Y_BOT_TOP),
    (W_G - S, Y_BOT_TOP),
    (W_G - S, Y_MID_BOT),
    (5.4, Y_MID_BOT),
    (5.4, Y_MID_TOP),
    (W_G, Y_MID_TOP),
    (W_G, 0.0),
    (0.0, 0.0),
])

# --- a (2 non-overlapping strokes: detached top bar + lower arch) ---
W_A = 13.8
a_top = rect(0.0, Y_TOP_BOT, W_A, 10.0)
a_arch = arch_poly(W_A, Y_MID_TOP, Y_MID_BOT, S)

# --- n (3 non-overlapping strokes: central 8-vertex zigzag + 2 vertical bars) ---
W_N = 14.0
n_zig = ccw([
    (0.0, 10.0),
    (6.16, 10.0),
    (10.23, Y_BOT_TOP),
    (W_N, Y_BOT_TOP),
    (W_N, 0.0),
    (7.94, 0.0),
    (3.87, Y_TOP_BOT),
    (0.0, Y_TOP_BOT),
])
n_left = rect(0.0, 0.0, S, Y_MID_TOP)
n_right = rect(W_N - S, Y_MID_BOT, W_N, 10.0)

# --- i dotted (2 strokes) and i_bar dotless full-height (1 stroke) ---
i_dot = rect(0.0, Y_TOP_BOT, S, 10.0)
i_stem = rect(0.0, 0.0, S, Y_MID_TOP)
i_bar_poly = rect(0.0, 0.0, S, 10.0)

# --- e (3 non-overlapping parallelogram bars, card-verified lengths) ---
e_b1 = ccw([(0.0, Y_TOP_BOT), (13.3, Y_TOP_BOT), (14.1, 10.0), (0.0, 10.0)])
e_b2 = ccw([(0.0, Y_MID_BOT), (8.5, Y_MID_BOT), (9.3, Y_MID_TOP), (0.0, Y_MID_TOP)])
e_b3 = ccw([(0.0, 0.0), (8.8, 0.0), (9.6, Y_BOT_TOP), (0.0, Y_BOT_TOP)])

M_strokes = make_arch_center_glyph(14.0)
m_strokes = make_arch_center_glyph(14.0)

# Measured monospaced on-card pitch from measure_text_orient.png row 1:
# pitch = 103.0 px, cap height = 36 px -> adv = 103/36*10 = 28.61 (true card layout spacing)
ADV_CARD = 28.6
# Compact recommended tracking from box logo uniform letter gap (~9.5px / 47.5px cap * 10 = 2.0 units)
TRACK_COMPACT = 2.0

glyph_defs = [
    ("M", 14.0, M_strokes),
    ("i", 3.333, [i_dot, i_stem]),
    ("i_bar", 3.333, [i_bar_poly]),
    ("n", 14.0, [n_zig, n_left, n_right]),
    ("G", 14.0, [g_poly]),
    ("a", 13.8, [a_top, a_arch]),
    ("m", 14.0, m_strokes),
    ("e", 14.1, [e_b1, e_b2, e_b3]),
]

glyphs_json = {}
for key, w, strokes in glyph_defs:
    glyphs_json[key] = {
        "w": r3(w),
        "adv": ADV_CARD,
        "adv_compact": r3(w + TRACK_COMPACT),
        "strokes": [ccw(s) for s in strokes],
    }

notes = (
    "All glyph local coordinates are normalized to cap height cap_units = 10.0: baseline y=0 (bottom-left (0,0)), "
    "cap top y=10, glyph ink frame x in [0, w] (w = glyph max ink width). Y points up. Every stroke polygon is simple, "
    "CCW, and mutually non-overlapping within its glyph (inner strokes are separated by real physical gaps of 1.0 unit, "
    "so FreeCAD Part.Face extrusion + compound works without any boolean hole cutting). "
    "Vertical grid follows the measured 30-grid rhythm (bar thickness 2.667, inner gap 1.0, stroke width s=3.333): "
    "top band [7.333,10], mid band [3.667,6.333], bottom band [0,2.667]. "
    "IMPORTANT key mapping: on the real GPU front emboss, the two 'i' of 'Mini' are DOTLESS full-height rectangular bars "
    "(verified on measure_text_orient.png row 1, official_03.jpg, closeup2, front_view_w.jpg), whereas the 'i' of 'iGame' "
    "HAS a detached square dot above a shorter stem. Therefore 'Mini' references keys ['M','i_bar','n','i_bar'] and "
    "'iGame' references ['i','G','a','m','e']. 'M' and 'm' share the same arch+center-stem construction. "
    "'n' is the angular square-zigzag glyph (8-vertex diagonal arm-foot + two separated vertical bars), not a rounded arch. "
    "'a' is a detached top horizontal bar above a square arch (two separate strokes). 'G' is one 12-vertex concave square G. "
    "'e' on the front emboss has a full-length top bar and shorter mid/bottom bars with slanted right ends "
    "(verified on front_view_w.jpg and front_emboss_igame_mini_closeup1.jpg). "
    "advance widths: 'adv' = 28.6 is the measured uniform on-card center-to-center pitch (103px pitch / 36px cap height "
    "in measure_text_orient.png row 1 = 28.6 cap units) so advancing by 'adv' reproduces the real widely-spaced vertical card layout. "
    "'adv_compact' = w + 2.0 is the recommended compact word advance (2.0 units tracking, measured from uniform letter gaps "
    "in the printed iGAME Mini logo) for a tight horizontal word look."
)

data = {
    "cap_units": 10.0,
    "glyphs": glyphs_json,
    "spaces": {
        "Mini": ["M", "i_bar", "n", "i_bar"],
        "iGame": ["i", "G", "a", "m", "e"],
    },
    "notes": notes,
}

with open(f"{OUT}/front_logo_glyphs.json", "w", encoding="utf-8") as f:
    json.dump(data, f, ensure_ascii=False, indent=2)

# ---------------- Validation: vertex counts, simplicity, non-overlap, bounds ----------------
def orient(a, b, c):
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def seg_intersect(p1, p2, p3, p4):
    # proper or touching intersection test excluding shared adjacent vertices (caller handles non-adjacent pairs)
    d1 = orient(p1, p2, p3)
    d2 = orient(p1, p2, p4)
    d3 = orient(p3, p4, p1)
    d4 = orient(p3, p4, p2)
    if ((d1 > 1e-9 and d2 < -1e-9) or (d1 < -1e-9 and d2 > 1e-9)) and \
       ((d3 > 1e-9 and d4 < -1e-9) or (d3 < -1e-9 and d4 > 1e-9)):
        return True
    # collinear overlap check
    def on_seg(a, b, c):
        return abs(orient(a, b, c)) < 1e-9 and min(a[0], b[0]) - 1e-9 <= c[0] <= max(a[0], b[0]) + 1e-9 and min(a[1], b[1]) - 1e-9 <= c[1] <= max(a[1], b[1]) + 1e-9
    return on_seg(p1, p2, p3) or on_seg(p1, p2, p4) or on_seg(p3, p4, p1) or on_seg(p3, p4, p2)


def is_simple(poly):
    n = len(poly)
    for i in range(n):
        a1, a2 = poly[i], poly[(i + 1) % n]
        for j in range(i + 1, n):
            b1, b2 = poly[j], poly[(j + 1) % n]
            if j == i or (j == (i + 1) % n) or (i == (j + 1) % n):
                continue
            if seg_intersect(a1, a2, b1, b2):
                return False
    return True


def poly_mask(poly, scale=10, offset=(0, 0)):
    # rasterize in a common canvas for overlap testing
    im = Image.new("L", (300, 300), 0)
    d = ImageDraw.Draw(im)
    pp = [((x + offset[0]) * scale + 20, (10.5 - y) * scale + offset[1] * scale) for x, y in poly]
    d.polygon(pp, fill=255)
    return np.asarray(im, dtype=np.uint8) > 127


print("\n=== Glyph validation ===")
all_ok = True
for key, g in glyphs_json.items():
    strokes = g["strokes"]
    for si, s in enumerate(strokes):
        ys = [p[1] for p in s]
        simple = is_simple(s)
        if not simple or len(s) < 3:
            all_ok = False
        if min(ys) < -1e-6 or max(ys) > 10.0 + 1e-6:
            all_ok = False
            print(f"  BOUNDS ISSUE {key}[{si}]")
    # pairwise overlap check via raster masks
    masks = [poly_mask(s) for s in strokes]
    overlap_px = 0
    for i in range(len(masks)):
        for j in range(i + 1, len(masks)):
            overlap_px += int(np.logical_and(masks[i], masks[j]).sum())
    gmin_y = min(p[1] for s in strokes for p in s)
    gmax_y = max(p[1] for s in strokes for p in s)
    print(f"{key:6s}: strokes={len(strokes)} verts={[len(s) for s in strokes]} simple={[is_simple(s) for s in strokes]} overlap_px={overlap_px} y_range=[{gmin_y},{gmax_y}] w={g['w']} adv={g['adv']} adv_compact={g['adv_compact']}")
    if overlap_px > 20:
        all_ok = False
        print(f"  OVERLAP WARNING in {key}: {overlap_px} px")

print("ALL SIMPLE/BOUNDS/OVERLAP OK:", all_ok)

# Also validate Task A JSON polygons simplicity & vertex counts
with open(f"{OUT}/igame_emblem_polys.json", encoding="utf-8") as f:
    em = json.load(f)
em_simple = [is_simple(p) for p in em["polygons"]]
em_counts = [len(p) for p in em["polygons"]]
print("\n=== Emblem validation ===")
print("counts:", em_counts, "all 4..10:", all(4 <= c <= 10 for c in em_counts), "all simple:", all(em_simple), em_simple)
xs_e = [p[0] for poly in em["polygons"] for p in poly]
print("emblem X range:", min(xs_e), max(xs_e))

