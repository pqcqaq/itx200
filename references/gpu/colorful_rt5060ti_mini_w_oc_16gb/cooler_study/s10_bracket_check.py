import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import json, numpy as np
from cs_util import load_rel, grid_crop

c = json.load(open('references/gpu/colorful_rt5060ti_mini_w_oc_16gb/cooler_study/o03_calib.json'))
m, b, yb = c['m'], c['b'], c['y_bot']
def x2mm(x): return (x-b)/m + 45.13
def y2mm(y): return (yb-y)/m
def mm2x(X): return b + (X-45.13)*m
def mm2y(Y): return yb - Y*m

im = load_rel('official/official_03.jpg')
g = np.asarray(im.convert('L'), dtype=float)

print('Bracket bottom per column:')
for x in range(180, 202, 2):
    col = g[940:1015, x]
    ys = np.where(col < 175)[0]
    if len(ys):
        ym = int(940 + ys.max())
        print(f"  x={x} (X={x2mm(x):.2f}): last y={ym} -> Y={y2mm(ym):.2f}")
    else:
        print(f"  x={x} (X={x2mm(x):.2f}): none <175")

print('bg samples:', [(x, round(float(g[600,x]),1), round(float(g[900,x]),1), round(float(g[990,x]),1)) for x in [110,120,130,140,145,150,155,160,170]])
for y in [385, 400, 410, 420, 500, 600, 800, 900, 950, 975]:
    row = g[y, 110:215]
    xs = np.where(row < 195)[0] + 110
    if len(xs):
        print(f"y={y} (Y={y2mm(y):.2f}): x with g<195 in 110..215: ({xs.min()}, {xs.max()}) -> Xmin={x2mm(xs.min()):.2f}")

grid_crop('official/official_03.jpg', (105, 365, 225, 1010), 2, 10, 'verify/o03_bracket_full_grid.png')

g7 = np.asarray(load_rel('expreview_w_1000/img_07.jpg').convert('L'), dtype=float)
for y in range(590, 604):
    print(f"img_07 y={y}: mean={g7[y,420:690].mean():.1f}, std={g7[y,420:690].std():.1f}, Y_if_597={(597.0-y)/4.2154:.2f}")
