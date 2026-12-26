import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import os, numpy as np
from PIL import Image, ImageDraw
from cs_util import load_rel, save_cs, font, grid_crop, blobs

im = load_rel("official/official_03.jpg")
g = np.asarray(im.convert("L"), dtype=float)
arr = np.asarray(im, dtype=float)
R, B = arr[:,:,0], arr[:,:,1] if arr.shape[2]>1 else arr[:,:,0]
B = arr[:,:,2]

# Find gold finger region in lower half y=1050..1800
gold = (R - B > 20) & (g > 110) & (R > 120)
reg = np.zeros_like(gold); reg[1050:1800, 200:900] = True
ys, xs = np.where(gold & reg)
print("o03 bottom gold bbox:", xs.min(), ys.min(), xs.max(), ys.max())
# row histogram of gold counts to find finger band y
for y in range(int(ys.min())-6, int(ys.max())+8, 2):
    print(f"y={y}: gold cnt={int(gold[y, xs.min()-5:xs.max()+5].sum())}, mean g={g[y, xs.min():xs.max()].mean():.1f}")

grid_crop("official/official_03.jpg", (int(xs.min())-30, int(ys.min())-20, int(xs.max())+30, int(ys.max())+25), 2, 20, "verify/o03_bot_fingers_grid.png")
# Also full bottom card with pixel grid coarse
grid_crop("official/official_03.jpg", (150, 1100, 1000, 1700), 1, 50, "verify/o03_bot_card_px_grid.png")
