import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import numpy as np
from PIL import Image, ImageDraw
from imgutil import load, MEASURE, font, draw_annots, homography, apply_h

im = load("official/official_02.jpg")
arr = np.asarray(im, dtype=float)
g = np.asarray(im.convert("L"), dtype=float)

# Inspect corners and edges with fine grid crops first and compute gradient line fits
# Approximate edge segments (well away from corners):
# top front edge from (285,148) to (828,268)
# bottom front edge from (270,546) to (830,634)
# left front edge from (279,152) to (264,540)
# right front edge from (835,275) to (837,630)

def fit_edge_points(pts, color=(255,0,0)):
    pts = np.array(pts)
    A = np.vstack([pts[:,0], np.ones(len(pts))]).T
    m, b = np.polyfit(pts[:,0], pts[:,1], 1)
    res = pts[:,1] - (m*pts[:,0]+b)
    keep = np.abs(res) < max(1.5, 2.5*np.std(res))
    m, b = np.polyfit(pts[keep,0], pts[keep,1], 1)
    return m, b

# find top front edge y(x): sharpest transition around expected line
top_pts = []
for x in range(295, 820, 5):
    yexp = 146 + (x-280)*(269-146)/(835-280)
    ya, yb = int(yexp)-12, int(yexp)+12
    seg = g[ya:yb, x]
    gr = np.diff(seg)
    # top boundary is bg (grey ~170) -> bright white rim (>240): positive gradient near upper part
    # let's print mean for a few x to understand profile
    k = int(np.argmax(gr))
    top_pts.append((x, ya+k+0.5))
top_m, top_b = fit_edge_points(top_pts)
print("top edge y = m*x+b:", top_m, top_b, "resid std", np.std(np.array(top_pts)[:,1]-(top_m*np.array(top_pts)[:,0]+top_b)))

# bottom front edge: bright white -> darker grey bottom side face? inspect vertical profile at x=400,600,800
for x in [300, 450, 600, 780, 825]:
    yexp = 548 + (x-263)*(637-548)/(837-263)
    ya, yb = int(yexp)-20, int(yexp)+20
    print(f"x={x} bottom profile y={ya}..{yb-1}:", [int(v) for v in g[ya:yb, x]])

# vertical edges x(y) at clean ranges
for name, xr, y0, y1 in [("left", (250,295), 165, 535), ("right", (820,850), 285, 620)]:
    print(name, "samples:")
    for y in [y0+20, (y0+y1)//2, y1-20]:
        row = g[y, xr[0]:xr[1]]
        print(f"  y={y} x={xr[0]}..{xr[1]-1}:", [int(v) for v in row])
