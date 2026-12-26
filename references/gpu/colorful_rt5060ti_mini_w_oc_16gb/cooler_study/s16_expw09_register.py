import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import os, json, numpy as np
from PIL import Image, ImageDraw
from cs_util import load_rel, save_cs, font, grid_crop, blobs, homography, apply_h

S7 = 4.2154
def mm_to_img07(X, Y):
    return ((X - 45.13)*S7 + 347.23, 597.0 - Y*S7)

# 1. Measure 4 spring hole centers on img_07 precisely via dark inner circle threshold local min window
g7 = np.asarray(load_rel('expreview_w_1000/img_07.jpg').convert('L'), dtype=float)
holes7 = []
for Xe, Ye in [(72.0, 84.0), (119.4, 83.8), (72.0, 36.0), (119.4, 36.0)]:
    xc, yc = mm_to_img07(Xe, Ye)
    xc, yc = int(round(xc)), int(round(yc))
    sub = g7[yc-10:yc+11, xc-10:xc+11]
    # hole interior is darkest pixels; use threshold = min + 18
    m = sub < sub.min() + 20
    ys, xs = np.where(m)
    hx, hy = xc-10 + xs.mean(), yc-10 + ys.mean()
    holes7.append((hx, hy))
holes7 = np.array(holes7)
print("img_07 4 spring holes px (TL,TR,BL,BR order by window):", np.round(holes7, 2).tolist())
print("in mm:", np.round([((x-347.23)/S7+45.13, (597-y)/S7) for x,y in holes7], 2).tolist())

# 2. expw_09: gold fingers at top. Inspect vertical band location via profile
im9 = load_rel("extra/_work/exp_real_w/expw_09.jpg")
g9 = np.asarray(im9.convert("L"), dtype=float)
arr9 = np.asarray(im9, dtype=float)
for y in range(108, 156, 3):
    print(f"expw_09 y={y}: mean g[520..820]={g9[y,520:820].mean():.1f}, std={g9[y,520:820].std():.1f}")

# Find gold contact band: gold color R-B > 25 and bright
R, B = arr9[:,:,0], arr9[:,:,2]
gm = (R - B > 25) & (g9 > 110)
for y in range(110, 155, 2):
    cnt = gm[y, 430:840].sum()
    print(f"gold count y={y}: {cnt}", end=" | ")
print()

grid_crop("extra/_work/exp_real_w/expw_09.jpg", (420, 105, 860, 158), 2, 20, "verify/expw09_fingers_grid.png")
# Spring screws on expw_09: find their centers via dark ring / screw head circle around approximate (568,297), (795,308), (568,535), (792,545)
grid_crop("extra/_work/exp_real_w/expw_09.jpg", (535, 265, 830, 575), 1, 20, "verify/expw09_screws_grid.png")
