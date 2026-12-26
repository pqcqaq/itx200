import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import numpy as np
from cs_util import load_rel, grid_crop

g7 = np.asarray(load_rel('expreview_w_1000/img_07.jpg').convert('L'), dtype=float)
go = np.asarray(load_rel('official/official_03.jpg').convert('L'), dtype=float)

# img_07 x of pin1 = 347.23, m7=4.2154. Pick x range away from white ears and notch: X from 65 to 120 mm -> n from ~20 to ~75
# in img_07 px: x = 347.23 + (X-45.13)*4.2154 -> for X=62..122: x = 418..671
x7a, x7b = 418, 671
# corresponding o03 x range from our comb m=4.3172, b=400.32: x_o = 400.32 + (X-45.13)*4.3172
m_o, b_o = 4.3172, 400.32
xo_a = int(round(b_o + (62-45.13)*m_o))
xo_b = int(round(b_o + (122-45.13)*m_o))
print(f"x ranges: img07 {x7a}..{x7b}, o03 {xo_a}..{xo_b}")

# vertical mean profiles averaged over these x columns (both have same physical features: contacts, bevel, PCB edge, bracket/bg below)
p7 = g7[565:612, x7a:x7b].mean(axis=1)
po = go[880:932, xo_a:xo_b].mean(axis=1)
y7s = np.arange(565, 612, dtype=float)
yos = np.arange(880, 932, dtype=float)

# ref at y7 in 574..604 (covers contacts top, bevel, bottom edge y=597, below)
ref_ys = np.linspace(575.0, 603.0, 280)
ref_v = np.interp(ref_ys, y7s, p7)
ref_v = ref_v - ref_v.mean()

best = None
for sy in np.linspace(1.00, 1.05, 101):
    for y_ref0 in np.linspace(898.0, 906.0, 161):  # target o03 y corresponding to img07 y=575
        # target y = y_ref0 + (y7 - 575)*sy
        ypos = y_ref0 + (ref_ys - 575.0)*sy
        vals = np.interp(ypos, yos, po)
        v = vals - vals.mean()
        ncc = float(np.dot(v, ref_v)/(np.linalg.norm(v)*np.linalg.norm(ref_v) + 1e-9))
        if best is None or ncc > best[0]:
            best = (ncc, sy, y_ref0)
ncc, sy, y_ref0 = best
print(f"Best vertical NCC={ncc:.5f}: sy={sy:.5f} (sx={m_o/4.2154:.5f}), o03 y for img07 y=575 is {y_ref0:.3f}")
# compute o03 y for img07 y=597.0 (Y=0 datum):
y0_o_from_7 = y_ref0 + (597.0 - 575.0)*sy
print(f"=> o03 pixel y corresponding to master Y=0 (img07 y=597) = {y0_o_from_7:.3f}")
# Also vertical positions in mm under y0_o_from_7 with m_y = 4.2154*sy:
my = 4.2154*sy
print(f"=> m_y from sy = {my:.5f} (vs m_x={m_o:.5f})")
# Also test constrained sy = sx = m_o/4.2154:
sx = m_o/4.2154
best_c = None
for y_ref0_c in np.linspace(898.0, 906.0, 801):
    ypos = y_ref0_c + (ref_ys - 575.0)*sx
    vals = np.interp(ypos, yos, po)
    v = vals - vals.mean()
    ncc_c = float(np.dot(v, ref_v)/(np.linalg.norm(v)*np.linalg.norm(ref_v) + 1e-9))
    if best_c is None or ncc_c > best_c[0]:
        best_c = (ncc_c, y_ref0_c)
ncc_c, yr_c = best_c
y0_c = yr_c + 22.0*sx
print(f"Constrained sy=sx={sx:.5f}: NCC={ncc_c:.5f}, y0_o(Y=0)={y0_c:.3f}")

# Under y0_c, compute shroud top Y (y=381.5..382.5) and bottom dark line Y (y=857.0) and shroud outer height:
for y0_use, label in [(y0_c, "constrained"), (y0_o_from_7, "free-sy")]:
    Y_top_rim = (y0_use - 382.0)/m_o
    Y_bot_dark = (y0_use - 857.0)/m_o
    print(f"{label}: Y_shroud_top(y=382) = {Y_top_rim:.2f}, Y_dark_line(y=857) = {Y_bot_dark:.2f}, diff = {Y_top_rim-Y_bot_dark:.2f} mm; Y of y=850 = {(y0_use-850)/m_o:.2f}")

grid_crop('official/official_03.jpg', (380, 840, 500, 930), 4, 5, 'verify/o03_bot_shroud_zoom.png')
grid_crop('expreview_w_1000/img_07.jpg', (400, 575, 530, 608), 4, 5, 'verify/img07_tongue_bot_zoom.png')
