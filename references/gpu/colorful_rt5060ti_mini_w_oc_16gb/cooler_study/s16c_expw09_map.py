import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import os, json, numpy as np
from PIL import Image, ImageDraw
from cs_util import load_rel, save_cs, font, homography, apply_h

im9 = load_rel("extra/_work/exp_real_w/expw_09.jpg")
g9 = np.asarray(im9.convert("L"), dtype=float)
arr9 = np.asarray(im9, dtype=float)

# 1. Subpixel tongue top edge line (Y=0) via crossing at 135 from below
xs_line, ys_line = [], []
for x in list(range(440, 488)) + list(range(505, 832)):
    col = g9[108:146, x]
    for i in range(len(col)-1):
        if col[i] < 135 <= col[i+1]:
            ys_line.append(108 + i + (135-col[i])/(col[i+1]-col[i]))
            xs_line.append(x)
            break
m_top, b_top = np.polyfit(xs_line, ys_line, 1)
print(f"expw_09 tongue Y=0 top line: y = {m_top:.6f}x + {b_top:.3f}, n={len(xs_line)}, rms={np.std(np.array(ys_line)-(m_top*np.array(xs_line)+b_top)):.3f}px")
x_tl, x_tr = 437.5, 835.0
y_tl, y_tr = m_top*x_tl + b_top, m_top*x_tr + b_top
print(f"Tongue left endpoint ({x_tl},{y_tl:.2f}), right endpoint ({x_tr},{y_tr:.2f})")

# 4 spring screws from previous fit:
screw9 = np.array([[568.38, 296.0], [795.55, 307.79], [567.49, 533.89], [793.73, 543.43]])
# master targets: standard 48x48 around (95.6, 60.0)
# imgTL (568,296) -> master BL (71.6, 36.0); imgTR (795.5,307.8) -> master BR (119.6, 36.0); imgBL (567.5,533.9) -> master TL (71.6, 84.0); imgBR (793.7,543.4) -> master TR (119.6, 84.0)
pts_src = np.array([
    [x_tl, y_tl], [x_tr, y_tr],
    screw9[0], screw9[1], screw9[2], screw9[3]
])
pts_mm = np.array([
    [44.48, 0.0], [128.78, 0.0],
    [71.6, 36.0], [119.6, 36.0], [71.6, 84.0], [119.6, 84.0]
])
# Use 4-point exact homography? We have 6 points -> least squares homography (homography() in cs_util uses lstsq with 8 cols - works for >4 points!)
H_mm_from_9 = homography(pts_src, pts_mm)
H_9_from_mm = np.linalg.inv(H_mm_from_9)
res = apply_h(H_mm_from_9, pts_src) - pts_mm
print("Homography reprojection residuals (mm):", np.round(res, 2).tolist(), "max abs mm:", round(float(np.max(np.abs(res))), 3))

def mm_from_9(pts): return apply_h(H_mm_from_9, np.asarray(pts, dtype=float).reshape(-1,2))
def p9_of_mm(X, Y):
    q = H_9_from_mm @ np.array([X, Y, 1.0])
    return (q[0]/q[2], q[1]/q[2])

# Measure backplate outer edges in expw_09 (white plate bright >220 against darker shroud/bg? Let's inspect profiles!)
# Print horizontal profile across left/right backplate edges at several y_px:
for y in [250, 400, 550, 650]:
    # find left edge of white backplate (x around 205..230) and right edge (x around 1060..1085)
    lseg = g9[y, 195:240]
    rseg = g9[y, 1050:1090]
    print(f"row y={y}: left " + " ".join(f"{195+i}:{int(v)}" for i,v in enumerate(lseg[::3])) + " | right " + " ".join(f"{1050+i}:{int(v)}" for i,v in enumerate(rseg[::3])))

# Find precise left/right/top/bottom edges of backplate using gradients and map to mm:
# Left edge: strong positive gradient dark->bright white around x 210..225
left_xs = []
for y in range(200, 700, 5):
    xa, xb = 205, 232
    gr = np.diff(g9[y, xa:xb])
    # white backplate inner surface starts; avoid shadow gaps -> pick max positive grad
    left_xs.append((xa + np.argmax(gr) + 0.5, y))
left_xs = np.array(left_xs)
ml_x, bl_x = np.polyfit(left_xs[:,1], left_xs[:,0], 1)  # x = ml*y + bl
res_l = left_xs[:,0] - (ml_x*left_xs[:,1]+bl_x)
keep = np.abs(res_l) < 2.0
ml_x, bl_x = np.polyfit(left_xs[keep,1], left_xs[keep,0], 1)
print(f"Backplate left edge line x = {ml_x:.5f}*y + {bl_x:.2f} (n={keep.sum()})")

right_xs = []
for y in range(220, 720, 5):
    xa, xb = 1055, 1085
    gr = np.diff(g9[y, xa:xb])
    right_xs.append((xa + np.argmin(gr) + 0.5, y))  # bright->dark negative gradient
right_xs = np.array(right_xs)
mr_x, br_x = np.polyfit(right_xs[:,1], right_xs[:,0], 1)
res_r = right_xs[:,0] - (mr_x*right_xs[:,1]+br_x)
keep = np.abs(res_r) < 2.5
mr_x, br_x = np.polyfit(right_xs[keep,1], right_xs[keep,0], 1)
print(f"Backplate right edge line x = {mr_x:.5f}*y + {br_x:.2f} (n={keep.sum()})")

# Top edge of backplate: y increases with x (top edge slopes down-right from y~153 at x=225 to y~212 at x=1065)
top_ys = []
for x in range(260, 1040, 8):
    # expected y from visual: yexp = 153 + (x-223)*(212-153)/(1068-223)
    yexp = int(round(153 + (x-223)*0.07))
    ya, yb = yexp-10, yexp+12
    gr = np.diff(g9[ya:yb, x])
    # white plate top edge: above is dark PCB (~50-70) -> below white plate (>200): max positive gradient
    top_ys.append((x, ya + np.argmax(gr) + 0.5))
top_ys = np.array(top_ys)
mt_y, bt_y = np.polyfit(top_ys[:,0], top_ys[:,1], 1)
keep = np.abs(top_ys[:,1] - (mt_y*top_ys[:,0]+bt_y)) < 2.5
mt_y, bt_y = np.polyfit(top_ys[keep,0], top_ys[keep,1], 1)
print(f"Backplate top edge line y = {mt_y:.5f}*x + {bt_y:.2f} (n={keep.sum()})")

bot_ys = []
for x in range(260, 1040, 8):
    yexp = int(round(713 + (x-212)*0.032))
    ya, yb = yexp-12, yexp+12
    gr = np.diff(g9[ya:yb, x])
    # white plate -> dark line/shadow below: negative gradient
    bot_ys.append((x, ya + np.argmin(gr) + 0.5))
bot_ys = np.array(bot_ys)
mb_y, bb_y = np.polyfit(bot_ys[:,0], bot_ys[:,1], 1)
keep = np.abs(bot_ys[:,1] - (mb_y*bot_ys[:,0]+bb_y)) < 3.0
mb_y, bb_y = np.polyfit(bot_ys[keep,0], bot_ys[keep,1], 1)
print(f"Backplate bottom edge line y = {mb_y:.5f}*x + {bb_y:.2f} (n={keep.sum()})")

def inter_mm_l(m_yx, b_yx, a_xy, c_xy):
    # y = m_yx*x + b_yx and x = a_xy*y + c_xy
    y = (m_yx*c_xy + b_yx)/(1 - m_yx*a_xy)
    x = a_xy*y + c_xy
    return np.array([x, y])

bp_px_corners = [
    inter_mm_l(mt_y, bt_y, ml_x, bl_x),
    inter_mm_l(mt_y, bt_y, mr_x, br_x),
    inter_mm_l(mb_y, bb_y, mr_x, br_x),
    inter_mm_l(mb_y, bb_y, ml_x, bl_x),
]
bp_mm = mm_from_9(bp_px_corners)
print("Backplate outer corners in master mm (TL_img, TR_img, BR_img, BL_img in expw_09):", np.round(bp_mm, 2).tolist())
Xmin_bp, Xmax_bp = bp_mm[:,0].min(), bp_mm[:,0].max()
Ymin_bp, Ymax_bp = bp_mm[:,1].min(), bp_mm[:,1].max()
print(f"Backplate outer XY bbox: X {Xmin_bp:.2f}..{Xmax_bp:.2f} (w={Xmax_bp-Xmin_bp:.2f}), Y {Ymin_bp:.2f}..{Ymax_bp:.2f} (h={Ymax_bp-Ymin_bp:.2f})")

# Also check PCB edges visible above backplate (between gold fingers and backplate top): PCB top edge (in master Y that's PCB main top edge Y~119? Wait in expw_09 fingers are at Y=0 and backplate top edge in master Y is HIGH Y or LOW Y? Let's print bp_mm Y values!)

# Draw master mm grid on expw_09 to verify!
vis = im9.copy()
sc = 1.2
vis = vis.resize((int(vis.width*sc), int(vis.height*sc)), Image.Resampling.LANCZOS)
d = ImageDraw.Draw(vis)
fnt = font(14)
def tr_mm(X, Y):
    x, y = p9_of_mm(X, Y)
    return (x*sc, y*sc)
for X in range(0, 185, 10):
    colr = (255, 50, 50) if X % 50 == 0 else (0, 220, 255)
    d.line([tr_mm(X, -5), tr_mm(X, 130)], fill=colr, width=1)
    d.text((tr_mm(X, 128)[0]-8, tr_mm(X, 128)[1]), f"{X}", fill=(255,255,0), font=fnt, stroke_width=2, stroke_fill=(0,0,0))
for Y in range(0, 135, 10):
    colr = (255, 50, 50) if Y % 50 == 0 else (0, 220, 255)
    d.line([tr_mm(-5, Y), tr_mm(185, Y)], fill=colr, width=1)
    d.text((2, tr_mm(0, Y)[1]-8), f"{Y}", fill=(255,255,0), font=fnt, stroke_width=2, stroke_fill=(0,0,0))
# draw backplate fitted lines in green
for P, Q in [(bp_px_corners[0], bp_px_corners[1]), (bp_px_corners[1], bp_px_corners[2]), (bp_px_corners[2], bp_px_corners[3]), (bp_px_corners[3], bp_px_corners[0])]:
    d.line([(P[0]*sc, P[1]*sc), (Q[0]*sc, Q[1]*sc)], fill=(0, 255, 0), width=2)
save_cs(vis, "verify/expw09_mm_grid_verify.png")
print("Saved expw09_mm_grid_verify.png")
