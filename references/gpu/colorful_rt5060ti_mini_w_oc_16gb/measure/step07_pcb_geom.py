import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import os, math
import numpy as np
from PIL import Image, ImageDraw
from imgutil import ROOT, MEASURE, load, grid_crop, draw_annots, font

im = load("expreview_w_1000/img_07.jpg")
arr = np.asarray(im, dtype=float)
g = np.asarray(im.convert("L"), dtype=float)

# 1) Finger contacts using exact lattice indices n=0..10 and n=13..83
prof = g[582:588, :].mean(axis=0)
n_list = list(range(0, 11)) + list(range(13, 84))
# initial estimate x = 349.05 + n*4.2227
xs_meas = []
for n in n_list:
    cx = 349.05 + n * 4.2227
    lo, hi = int(round(cx)) - 2, int(round(cx)) + 3
    sub = prof[lo:hi]
    k = int(np.argmax(sub))
    mx = lo + k
    d0, d1, d2 = prof[mx-1], prof[mx], prof[mx+1]
    den = d0 - 2*d1 + d2
    off = 0.5*(d0-d2)/den if abs(den) > 1e-6 else 0.0
    xs_meas.append(mx + max(-0.5, min(0.5, off)))
xs_meas = np.array(xs_meas)
ns = np.array(n_list, dtype=float)
A = np.vstack([ns, np.ones_like(ns)]).T
m, b = np.linalg.lstsq(A, xs_meas, rcond=None)[0]
resid = xs_meas - (m*ns + b)
print(f"PCB scale X from 82 contacts (n=0..10,13..83): pitch = {m:.5f} px/mm, x(n=0) = {b:.3f} px")
print(f"residual RMS = {np.sqrt(np.mean(resid**2)):.3f} px ({np.sqrt(np.mean(resid**2))/m:.3f} mm), max abs = {np.max(np.abs(resid)):.3f} px")
x_seg1_first, x_seg1_last = xs_meas[0], xs_meas[10]
x_seg2_first, x_seg2_last = xs_meas[11], xs_meas[-1]
print(f"seg1 centers x: {x_seg1_first:.2f}..{x_seg1_last:.2f} (span {(x_seg1_last-x_seg1_first)/m:.3f} mm, count 11)")
print(f"seg2 centers x: {x_seg2_first:.2f}..{x_seg2_last:.2f} (span {(x_seg2_last-x_seg2_first)/m:.3f} mm, count 71)")
print(f"notch center-to-center gap mm: {(x_seg2_first-x_seg1_last)/m:.3f}")
print(f"total first-to-last center span mm: {(x_seg2_last-x_seg1_first)/m:.3f}")

# 2) bottom edge y(x) of gold/PCB (transition bright gold ~170 to dark bg ~35) for x in 348..701
ys_bot = []
xs_bot = []
for x in list(range(348, 394)) + list(range(404, 701)):
    col = g[590:608, x]
    # threshold mid between 160 and 40 -> 100 crossing downward
    for i in range(len(col)-1):
        if col[i] >= 100 and col[i+1] < 100:
            frac = (col[i]-100)/(col[i]-col[i+1])
            ys_bot.append(590 + i + frac)
            xs_bot.append(x)
            break
xs_bot = np.array(xs_bot); ys_bot = np.array(ys_bot)
mb, bb = np.polyfit(xs_bot, ys_bot, 1)
print(f"PCB bottom (finger tip) line: y = {mb:.6f}*x + {bb:.3f}, angle deg = {math.degrees(math.atan(mb)):.4f}, y@x=525 -> {mb*525+bb:.2f}")

# top edge of PCB y(x): find first transition from dark carpet (~40) to PCB (~60-80) around y=88..108
for x0,x1 in [(215,285),(420,490),(675,710),(205,240)]:
    yy = []
    xx = []
    for x in range(x0,x1):
        col = g[85:115, x]
        grad = np.diff(col)
        i = int(np.argmax(grad))
        if grad[i] > 8:
            yy.append(85+i+0.5)
            xx.append(x)
    if len(xx)>5:
        mt, bt = np.polyfit(xx, yy, 1)
        print(f"PCB top edge segment x={x0}..{x1}: n={len(xx)} slope={mt:.5f}, mean y={np.mean(yy):.2f}, angle={math.degrees(math.atan(mt)):.3f}")

# left edge x(y) around x=150..165 for y=100..520 (avoid metal ports y=180..520, use y=98..180 and y=520..535)
for y0,y1 in [(98,178),(520,540)]:
    xx=[]
    for y in range(y0,y1):
        row = g[y, 148:170]
        i = int(np.argmax(np.diff(row)))
        xx.append(148+i+0.5)
    print(f"PCB left edge y={y0}..{y1}: mean x={np.mean(xx):.2f}, std={np.std(xx):.2f}")

# save high-zoom crops of PCB features with fine grids
crops = [
    ((145, 85, 375, 195), 4, 10, "pcb_top_left.png"),
    ((695, 85, 875, 220), 4, 10, "pcb_top_right_8pin.png"),
    ((145, 165, 225, 540), 3, 10, "pcb_left_ports.png"),
    ((145, 485, 350, 605), 4, 10, "pcb_bot_left.png"),
    ((680, 420, 875, 555), 4, 10, "pcb_bot_right_cutout.png"),
    ((470, 185, 725, 470), 3, 10, "pcb_core_mem_holes.png"),
    ((280, 175, 450, 535), 3, 10, "pcb_vrm_left.png"),
    ((725, 200, 800, 430), 4, 10, "pcb_vrm_right.png"),
    ((145, 90, 875, 555), 2, 50, "pcb_full_grid.png"),
]
for box, sc, st, name in crops:
    grid_crop("expreview_w_1000/img_07.jpg", box, sc, st, name, True)

# draw finger lattice overlay with green dots at fitted centers
ann_pts = [(float(b + n*m), mb*(b+n*m)+bb) for n in n_list]
draw_annots("expreview_w_1000/img_07.jpg", "pcb_fingers_verified.png", points=[(x,y,(0,255,0)) for x,y in ann_pts],
            lines=[(b, mb*b+bb, b+83*m, mb*(b+83*m)+bb, (255,0,0))], crop=(330,560,720,610), scale=4)
print("saved pcb crops")
