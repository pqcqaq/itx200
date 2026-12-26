import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import os, numpy as np
from PIL import Image, ImageDraw
from cs_util import load_rel, save_cs, font, grid_crop

im = load_rel("official/official_02.jpg")
g = np.asarray(im.convert("L"), dtype=float)
arr = np.asarray(im, dtype=float)

# First inspect official_02 structure: make grid crop of left-top and right-bottom and arrow regions to verify lines visually
grid_crop("official/official_02.jpg", (120, 60, 900, 730), 1, 50, "verify/o02_full_px_grid.png", grid=True)
# Higher res crops of left top (39.8 & 180L & bracket), right (123 & 180R)
grid_crop("official/official_02.jpg", (180, 100, 330, 260), 3, 10, "verify/o02_tl_arrows_grid.png")
grid_crop("official/official_02.jpg", (770, 230, 900, 680), 2, 20, "verify/o02_right_123_grid.png")

# Fit lines cleanly (from step11 logic, verified visually on o02_fitted_corners):
top_pts = []
for x in range(295, 815, 3):
    yexp = 146 + (x-280)*0.223
    ya, yb = int(yexp)-8, int(yexp)+10
    gr = np.diff(g[ya:yb, x])
    top_pts.append((x, ya+int(np.argmax(gr))+0.5))
top_pts = np.array(top_pts)
mt, bt = np.polyfit(top_pts[:,0], top_pts[:,1], 1)
top_pts = top_pts[np.abs(top_pts[:,1]-(mt*top_pts[:,0]+bt))<1.2]
mt, bt = np.polyfit(top_pts[:,0], top_pts[:,1], 1)

# Bottom of front white shroud face: let's find bright lip bottom / dark line and also lower silhouette
# Print vertical profile at x=500 to see all horizontal edges from top to bottom
col = g[130:680, 500]
print("o02 col x=500 edges (y: val->val):")
for i in range(len(col)-1):
    if abs(col[i+1]-col[i]) > 18:
        print(f"  y={130+i}->{130+i+1}: {col[i]:.0f}->{col[i+1]:.0f}")

# Fit bottom front outer line (bright shroud bottom outer edge): look around yexp=545+(x-275)*0.171 from step11 -> that fitted dark line; also find lowest bright shroud edge before PCB
# Let's print profiles at x=350, 500, 700 around y 530..640
for x in [320, 450, 600, 750]:
    print(f"o02 vertical profile x={x} y=530..635:")
    s = []
    for y in range(530, 636, 2):
        s.append(f"{y}:{g[y,x]:.0f}")
    print(" ".join(s))
