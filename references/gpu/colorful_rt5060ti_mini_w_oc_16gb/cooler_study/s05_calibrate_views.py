import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import os
import numpy as np
from PIL import Image, ImageDraw, ImageFont

BASE = "references/gpu/colorful_rt5060ti_mini_w_oc_16gb"
CS = os.path.join(BASE, "cooler_study")
FONT = r"C:\Windows\Fonts\arial.ttf"
def font(sz=15): return ImageFont.truetype(FONT, sz)

def find_gold_bbox(arr, region=None):
    R, G, B = arr[:,:,0], arr[:,:,1], arr[:,:,2]
    m = (R > 110) & (R - B > 40) & (G > 80) & (G - B > 20)
    if region is not None:
        x0, y0, x1, y1 = region
        mm = np.zeros_like(m); mm[y0:y1, x0:x1] = m[y0:y1, x0:x1]
        m = mm
    ys, xs = np.where(m)
    return xs.min(), ys.min(), xs.max(), ys.max(), len(xs)

paths = {
    "USER": os.path.join(CS, "sheets", "user_img_copy.jpg"),
    "o03": os.path.join(BASE, "official/official_03.jpg"),
    "expw09": os.path.join(BASE, "extra/_work/exp_real_w/expw_09.jpg"),
}
for k, p in paths.items():
    im = Image.open(p).convert("RGB")
    arr = np.asarray(im, dtype=float)
    print(k, im.size, "gold bbox:", find_gold_bbox(arr))

# Detailed finger analysis on USER_IMG around gold bbox
for k, p, reg in [
    ("USER", paths["USER"], (350, 770, 900, 830)),
    ("o03", paths["o03"], (320, 875, 800, 935)),
    ("expw09", paths["expw09"], (350, 325, 800, 375)),
]:
    im = Image.open(p).convert("RGB")
    arr = np.asarray(im, dtype=float)
    g = np.asarray(im.convert("L"), dtype=float)
    x0, y0, x1, y1 = reg
    sub = g[y0:y1, x0:x1]
    # print row means to find finger strip vertically
    rm = sub.mean(axis=1)
    print(f"\n{k} row means in {reg}:")
    print(" ".join(f"{y0+i}:{v:.0f}" for i, v in enumerate(rm[::2])))
