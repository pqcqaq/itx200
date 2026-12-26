import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import os, json, numpy as np
from PIL import Image, ImageDraw
from cs_util import load_rel, save_cs, font

im = load_rel("official/official_02.jpg")
g = np.asarray(im.convert("L"), dtype=float)
arr = np.asarray(im, dtype=float)

# --- Fit clean front-plane outer lines ---
# Top front edge: positive gradient bg->bright rim around y=146..260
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

# Bottom front edge: what line is y=0.176x+497.8? At x=280 y=547, at x=835 y=645.
# From col minima at x=300: dark line 583 (val 8 -> that's PCB bottom!). At x=550 minima 564, 591, 598, 628(PCB bottom).
# Let's find the bottom outer edge of WHITE shroud: at x=450 col had bright 255 at y=544..552, then 228..232 at 556..564, then darker ~90 at 572..610.
# So bottom outer edge of white front face is the transition from bright white (~240-255) to darker bottom bevel/PCB (~90) around yexp = 546 + (x-280)*0.176? At x=450 that gives 546+30=576 (too low, bright ended at 552!).
# Let's print vertical profiles at x=290, 320, 700, 820 for y=510..660 step 1 (clean, no slicing label bug)
for x in [285, 295, 700, 815]:
    print(f"o02 col x={x}:")
    print(" ".join(f"{y}:{int(g[y,x])}" for y in range(515, 655, 3)))

right_pts = []
for y in range(285, 625, 3):
    xexp = 832 + (y-285)*0.019
    xa, xb = int(xexp)-7, int(xexp)+7
    gr = np.diff(g[y, xa:xb])
    right_pts.append((xa+int(np.argmin(gr))+0.5, y))
right_pts = np.array(right_pts)
ar, cr = np.polyfit(right_pts[:,1], right_pts[:,0], 1)
right_pts = right_pts[np.abs(right_pts[:,0]-(ar*right_pts[:,1]+cr))<1.2]
ar, cr = np.polyfit(right_pts[:,1], right_pts[:,0], 1)

left_pts = []
for y in range(160, 530, 3):
    xexp = 278.5 - 0.025*(y-150)
    xa, xb = int(xexp)-5, int(xexp)+6
    seg = g[y, xa:xb]
    left_pts.append((xa+int(np.argmax(seg)), y))
left_pts = np.array(left_pts)
al, cl = np.polyfit(left_pts[:,1], left_pts[:,0], 1)
left_pts = left_pts[np.abs(left_pts[:,0]-(al*left_pts[:,1]+cl))<1.5]
al, cl = np.polyfit(left_pts[:,1], left_pts[:,0], 1)
print(f"Lines: top y={mt:.5f}x+{bt:.2f}; left x={al:.5f}y+{cl:.2f}; right x={ar:.5f}y+{cr:.2f}")
