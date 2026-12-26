import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import json, numpy as np
from PIL import Image
from cs_util import load_rel, homography, apply_h

im9 = load_rel("extra/_work/exp_real_w/expw_09.jpg")
g9 = np.asarray(im9.convert("L"), dtype=float)

# Recompute H_mm_from_9 identically to s16c:
m_top, b_top = 0.071491, 80.198
x_tl, x_tr = 437.5, 835.0
pts_src = np.array([
    [x_tl, m_top*x_tl+b_top], [x_tr, m_top*x_tr+b_top],
    [568.38, 296.0], [795.55, 307.79], [567.49, 533.89], [793.73, 543.43]
])
pts_mm = np.array([
    [44.48, 0.0], [128.78, 0.0],
    [71.6, 36.0], [119.6, 36.0], [71.6, 84.0], [119.6, 84.0]
])
H_mm_from_9 = homography(pts_src, pts_mm)
def mm_from_9(pts): return apply_h(H_mm_from_9, np.asarray(pts, dtype=float).reshape(-1,2))

# Clean white backplate left/right edges via subpixel half-crossing between dark gap (<80) and white plate (>215)
lx_list, ly_list = [], []
for y in range(180, 700, 5):
    # left edge near x ~ 202..206 (linear approx x = 205.5 - 0.006*(y-180))
    xe = int(round(205.5 - 0.006*(y-180)))
    seg = g9[y, xe-6:xe+7]
    for i in range(len(seg)-1):
        if seg[i] < 140 <= seg[i+1]:
            lx_list.append(xe-6 + i + (140-seg[i])/(seg[i+1]-seg[i]))
            ly_list.append(y)
            break
ml_x, bl_x = np.polyfit(ly_list, lx_list, 1)
print(f"White backplate left edge: x = {ml_x:.5f}*y + {bl_x:.3f}, rms={np.std(np.array(lx_list)-(ml_x*np.array(ly_list)+bl_x)):.3f}px, n={len(lx_list)}")

rx_list, ry_list = [], []
for y in range(220, 720, 5):
    seg = g9[y, 1050:1064]
    # find last white (>200) before dark (<100) -> crossing at 160 downward
    for i in range(len(seg)-1):
        if seg[i] > 200 and seg[i+1] < 150:
            rx_list.append(1050 + i + (seg[i]-160)/(seg[i]-seg[i+1]))
            ry_list.append(y)
            break
mr_x, br_x = np.polyfit(ry_list, rx_list, 1)
print(f"White backplate right edge: x = {mr_x:.5f}*y + {br_x:.3f}, rms={np.std(np.array(rx_list)-(mr_x*np.array(ry_list)+br_x)):.3f}px, n={len(rx_list)}")

# Top & bottom edges recompute cleanly via crossing at 150
ty_list, tx_list = [], []
for x in range(240, 1040, 5):
    yexp = 152.4 + (x-203.5)*0.067
    ya = int(round(yexp)) - 8
    seg = g9[ya:ya+20, x]
    for i in range(len(seg)-1):
        if seg[i] < 150 <= seg[i+1]:
            ty_list.append(ya + i + (150-seg[i])/(seg[i+1]-seg[i]))
            tx_list.append(x)
            break
mt_y, bt_y = np.polyfit(tx_list, ty_list, 1)
print(f"Backplate top line: y = {mt_y:.5f}*x + {bt_y:.2f}, rms={np.std(np.array(ty_list)-(mt_y*np.array(tx_list)+bt_y)):.2f}px, n={len(tx_list)}")

by_list, bx_list = [], []
for x in range(240, 1040, 5):
    yexp = 714.6 + (x-203.5)*0.0267
    ya = int(round(yexp)) - 10
    seg = g9[ya:ya+24, x]
    for i in range(len(seg)-1):
        if seg[i] > 180 and seg[i+1] < 150:
            by_list.append(ya + i + (seg[i]-165)/(seg[i]-seg[i+1]))
            bx_list.append(x)
            break
mb_y, bb_y = np.polyfit(bx_list, by_list, 1)
print(f"Backplate bottom line: y = {mb_y:.5f}*x + {bb_y:.2f}, rms={np.std(np.array(by_list)-(mb_y*np.array(by_list)+bb_y)):.2f}px, n={len(by_list)}")

def inter_yx(m, b, a, c):
    y = (m*c + b)/(1 - m*a)
    return np.array([a*y + c, y])
# corners in master coords: note image top = low Y_mm, image bottom = high Y_mm
p_img_top_left = inter_yx(mt_y, bt_y, ml_x, bl_x)
p_img_top_right = inter_yx(mt_y, bt_y, mr_x, br_x)
p_img_bot_right = inter_yx(mb_y, bb_y, mr_x, br_x)
p_img_bot_left = inter_yx(mb_y, bb_y, ml_x, bl_x)
mm_c = mm_from_9([p_img_top_left, p_img_top_right, p_img_bot_right, p_img_bot_left])
print("Backplate outer corners mm (imgTL->master BL, imgTR->master BR, imgBR->master TR, imgBL->master TL):")
for lbl, p in zip(["master BL", "master BR", "master TR", "master TL"], mm_c):
    print(f"  {lbl}: X={p[0]:.2f}, Y={p[1]:.2f}")
Xmin, Xmax = mm_c[:,0].min(), mm_c[:,0].max()
Ymin, Ymax = mm_c[:,1].min(), mm_c[:,1].max()
print(f"=> Backplate outer bbox: X {Xmin:.2f}..{Xmax:.2f} (w={Xmax-Xmin:.2f}), Y {Ymin:.2f}..{Ymax:.2f} (h={Ymax-Ymin:.2f})")

# Also backplate outer bevel inner recessed panel & outer shroud right edge:
print("\nRight of backplate profile x=1050..1090 at y=400,550:")
for y in [350, 450, 550, 650]:
    print(f"y={y}: " + " ".join(f"{x}:{int(g9[y,x])}" for x in range(1052, 1086)))
# Map outer shroud right edge (find edge after backplate where grey->brown bg) to master mm:
for y in [350, 450, 550, 650]:
    # find rightmost pixel with gray g>95 before brown bg (brown bg has R~110,G~75,B~50 -> R-B ~ 60! Use B channel: white/grey has B>110, brown bg has B<90)
    arr9 = np.asarray(im9, dtype=float)
    Bcol = arr9[y, 1050:1100, 2]
    xs_b = np.where(Bcol > 100)[0]
    if len(xs_b):
        xr = 1050 + xs_b.max()
        mmx = mm_from_9([(xr, y)])[0]
        print(f"  y={y}: last grey/white pixel (B>100) x={xr} -> master mm {np.round(mmx,2).tolist()}")

# Shroud/backplate left outer edge (left of white plate, grey metal frame before bracket):
arr9 = np.asarray(im9, dtype=float)
for y in [250, 350, 450, 550]:
    Bcol = arr9[y, 175:210, 2]
    # print B values to find frame left edge
    print(f"left B profile y={y}: " + " ".join(f"{175+i}:{int(v)}" for i,v in enumerate(Bcol[::2])))
