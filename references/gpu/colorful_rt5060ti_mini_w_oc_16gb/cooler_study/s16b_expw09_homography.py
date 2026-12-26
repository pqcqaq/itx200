import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import os, json, numpy as np
from PIL import Image, ImageDraw
from cs_util import load_rel, save_cs, font, homography, apply_h

S7 = 4.2154
def mm2px7(X, Y): return np.array([(X - 45.13)*S7 + 347.23, 597.0 - Y*S7])
def px2mm7(x, y): return np.array([(x - 347.23)/S7 + 45.13, (597.0 - y)/S7])

# 1. Fit spring hole circles on img_07 via dark core + symmetry: use threshold min+18, filter compact, iterate twice recentering
g7 = np.asarray(load_rel('expreview_w_1000/img_07.jpg').convert('L'), dtype=float)
holes7 = []
for Xe, Ye in [(72.0, 84.0), (119.4, 84.0), (72.0, 36.0), (119.4, 36.0)]:
    p = mm2px7(Xe, Ye)
    for _ in range(3):
        xc, yc = int(round(p[0])), int(round(p[1]))
        sub = g7[yc-9:yc+10, xc-9:xc+10]
        m = sub < (sub.min() + 22)
        ys, xs = np.where(m)
        p = np.array([xc-9 + xs.mean(), yc-9 + ys.mean()])
    holes7.append(p)
holes7 = np.array(holes7)
holes7_mm = np.array([px2mm7(x, y) for x, y in holes7])
print("Refined img_07 spring holes mm (TL,TR,BL,BR):", np.round(holes7_mm, 2).tolist())
# Also fit ideal square to reduce single-photo noise:
cx0, cy0 = holes7_mm.mean(axis=0)
dxs = np.array([holes7_mm[1,0]-holes7_mm[0,0], holes7_mm[3,0]-holes7_mm[2,0]]).mean()
dys = np.array([holes7_mm[0,1]-holes7_mm[2,1], holes7_mm[1,1]-holes7_mm[3,1]]).mean()
print(f"Hole spacings: dx_top={holes7_mm[1,0]-holes7_mm[0,0]:.2f}, dx_bot={holes7_mm[3,0]-holes7_mm[2,0]:.2f}, dy_left={holes7_mm[0,1]-holes7_mm[2,1]:.2f}, dy_right={holes7_mm[1,1]-holes7_mm[3,1]:.2f}, center=({cx0:.2f},{cy0:.2f})")

# 2. expw_09: 4 spring screw dark outer ring centers via algebraic circle fit on dark ring pixels (annulus)
im9 = load_rel("extra/_work/exp_real_w/expw_09.jpg")
g9 = np.asarray(im9.convert("L"), dtype=float)
arr9 = np.asarray(im9, dtype=float)
approx9 = [(568, 297), (795, 308), (568, 535), (792, 545)]  # image TL, TR, BL, BR -> master BL, BR, TL, BR? map below!
screw9 = []
for ax, ay in approx9:
    # dark ring pixels in annulus radius 14..24 around approx center: outer black ring of screw hole (g < 55)
    yy, xx = np.mgrid[ay-26:ay+27, ax-26:ax+27]
    rr = np.hypot(xx - ax, yy - ay)
    sub = g9[ay-26:ay+27, ax-26:ax+27]
    m = (rr > 13) & (rr < 24) & (sub < 65)
    x = xx[m].astype(float); y = yy[m].astype(float)
    # iterative circle fit with outlier rejection
    for _ in range(4):
        A = np.column_stack([2*x, 2*y, np.ones_like(x)])
        b = x**2 + y**2
        sol, _, _, _ = np.linalg.lstsq(A, b, rcond=None)
        cx, cy = sol[0], sol[1]
        r = np.sqrt(sol[2] + cx**2 + cy**2)
        rr2 = np.hypot(x - cx, y - cy)
        keep = np.abs(rr2 - r) < 2.5
        x, y = x[keep], y[keep]
    screw9.append((cx, cy))
screw9 = np.array(screw9)
print("expw_09 fitted spring screw circle centers px (imgTL,imgTR,imgBL,imgBR):", np.round(screw9, 2).tolist(), "radius~", round(float(r),2))

# Mapping: expw_09 image left = I/O (X small), image down = +Y_mm (away from fingers)
# master holes7 order: [TL=(small X, large Y), TR=(large X, large Y), BL=(small X, small Y), BR=(large X, small Y)]
# expw_09 imgTL (small x, small y) -> master BL (small X, small Y); imgTR -> master BR; imgBL -> master TL; imgBR -> master TR.
master_targets = np.array([
    holes7_mm[2],  # imgTL -> master BL
    holes7_mm[3],  # imgTR -> master BR
    holes7_mm[0],  # imgBL -> master TL
    holes7_mm[1],  # imgBR -> master TR
])

# Tongue Y=0 endpoints: measure exact pixel positions on expw_09
# Left edge of tongue: scan x=432..446 for vertical edge of gold at y around 114..130 (gold bright)
for y in [116, 120, 124]:
    print(f"expw_09 tongue left row y={y}: " + " ".join(f"{x}:{int(g9[y,x])}" for x in range(434, 445)))
# Right edge of tongue at y=140..150:
for y in [138, 142, 146]:
    print(f"expw_09 tongue right row y={y}: " + " ".join(f"{x}:{int(g9[y,x])}" for x in range(830, 841)))
# Top edge of tongue (Y=0): scan y for x=450, 550, 700, 825
for x in [445, 550, 700, 828]:
    print(f"expw_09 tongue top col x={x}: " + " ".join(f"{y}:{int(g9[y,x])}" for y in range(110, 143, 2)))
